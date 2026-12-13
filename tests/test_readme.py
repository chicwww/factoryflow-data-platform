"""Keep README.md honest and in sync with the repository.

Reads text files only: no database, a few milliseconds. Catches a README
that loses one of its key sections, links to a file that was renamed,
names a `make` target that does not exist, shows a version that is no
longer the pinned one, or quotes a result that docs/results.md does not
contain.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()
RESULTS = (ROOT / "docs" / "results.md").read_text()
REQUIRED_SECTIONS = (
    "Problem",
    "Architecture",
    "Run it in one command",
    "Measured results",
    "Limitations",
)
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
MAKE_RE = re.compile(r"(?:^|`)make ([a-z][a-z-]*)", re.M)
VERSION_ROW_RE = re.compile(r"^\| `([A-Za-z0-9_.-]+)` \| `?([0-9][0-9A-Za-z.]*)`? \|", re.M)
NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")


def section(markdown: str, title: str) -> str:
    """Return the body of the level-2 section `title`, up to the next one."""
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", markdown, re.M | re.S)
    return match.group(1) if match else ""


def relative_links(markdown: str) -> list[str]:
    targets = (t.split("#")[0] for t in LINK_RE.findall(markdown))
    return [t for t in targets if t and not t.startswith(("http://", "https://", "mailto:"))]


def pinned_versions() -> dict[str, str]:
    pins = {}
    for name in ("requirements.txt", "requirements-airflow.txt"):
        for line in (ROOT / name).read_text().splitlines():
            if "==" in line and not line.lstrip().startswith("#"):
                package, version = line.split("==")
                pins[package.strip().lower()] = version.strip()
    return pins


def make_targets() -> set[str]:
    makefile = (ROOT / "Makefile").read_text()
    return set(re.findall(r"^([a-z][a-z-]*):", makefile, re.M))


def test_helpers_on_a_tiny_example():
    md = "## A\nx [l](f.md#y) [w](https://x)\n## B\ny"
    assert section(md, "A") == "x [l](f.md#y) [w](https://x)\n"
    assert relative_links(md) == ["f.md"]
    assert NUMBER_RE.findall("16.0 s, 94.7 %, v2 and 1,5") == ["16.0", "94.7", "1,5"]


@pytest.mark.parametrize("title", REQUIRED_SECTIONS)
def test_readme_has_required_section(title):
    assert section(README, title).strip(), f"README lacks a '## {title}' section"


def test_readme_has_no_stale_phase_status():
    assert not re.search(r"^>+ *Status: Phase", README, re.M)


def test_architecture_section_has_a_mermaid_diagram():
    assert "```mermaid" in section(README, "Architecture")


@pytest.mark.parametrize("target", relative_links(README))
def test_relative_link_exists(target):
    assert (ROOT / target).exists(), f"README links to missing {target}"


@pytest.mark.parametrize("target", sorted(set(MAKE_RE.findall(README))))
def test_make_target_exists(target):
    assert target in make_targets()


def test_version_table_matches_pinned_requirements():
    rows = VERSION_ROW_RE.findall(README)
    assert len(rows) >= 5, "version table not found"
    pins = pinned_versions()
    for package, version in rows:
        assert pins.get(package.lower()) == version, f"{package}: README {version}"


def test_every_number_in_results_section_comes_from_results_md():
    numbers = set(NUMBER_RE.findall(section(README, "Measured results")))
    assert numbers, "no number found in the results section"
    missing = sorted(
        n for n in numbers if not re.search(rf"(?<![\w.]){re.escape(n)}(?!\w)", RESULTS)
    )
    assert not missing, f"not found in docs/results.md: {missing}"
