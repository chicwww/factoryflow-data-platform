"""Keep the architecture decision records in docs/decisions/ consistent.

Reads the Markdown files as text: no database, a few milliseconds. Catches
a record that is missing from the index, a gap in the numbering, a missing
section or a relative link to a file that was renamed or deleted.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

DECISIONS = Path(__file__).resolve().parents[1] / "docs" / "decisions"
ADR_FILE_RE = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")
REQUIRED_SECTIONS = ("Status", "Context", "Decision", "Consequences")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def adr_files() -> list[Path]:
    return sorted(p for p in DECISIONS.glob("*.md") if ADR_FILE_RE.match(p.name))


def sections(markdown: str) -> set[str]:
    """Return the level-2 headings ("## Title") of a Markdown text."""
    return {line[3:].strip() for line in markdown.splitlines() if line.startswith("## ")}


def relative_links(markdown: str) -> list[str]:
    """Return link targets that are not web URLs or in-page anchors."""
    targets = (t.split("#")[0] for t in LINK_RE.findall(markdown))
    return [t for t in targets if t and not t.startswith(("http://", "https://", "mailto:"))]


def test_helpers_on_a_tiny_example():
    md = "# T\n## Status\ntext\n## Context\n[a](b.md#x) [w](https://x.org) [s](#top)"
    assert sections(md) == {"Status", "Context"}
    assert relative_links(md) == ["b.md"]


def test_records_are_numbered_from_0001_without_gaps():
    numbers = [int(ADR_FILE_RE.match(p.name).group(1)) for p in adr_files()]
    assert numbers == list(range(1, len(numbers) + 1))


@pytest.mark.parametrize("path", adr_files(), ids=lambda p: p.name)
def test_record_title_matches_its_number(path):
    first_line = path.read_text().splitlines()[0]
    assert first_line.startswith(f"# ADR {path.name[:4]}: ")


@pytest.mark.parametrize("path", adr_files(), ids=lambda p: p.name)
def test_record_has_the_required_sections(path):
    missing = set(REQUIRED_SECTIONS) - sections(path.read_text())
    assert not missing, f"{path.name} lacks: {sorted(missing)}"


@pytest.mark.parametrize("path", adr_files(), ids=lambda p: p.name)
def test_record_relative_links_exist(path):
    # Markdown links are relative to the record itself; paths written in
    # backticks are not links and are not checked here.
    for target in relative_links(path.read_text()):
        assert (path.parent / target).exists(), f"{path.name}: broken link {target}"


def test_index_lists_every_record_and_nothing_else():
    index = (DECISIONS / "README.md").read_text()
    listed = {t for t in relative_links(index) if ADR_FILE_RE.match(t)}
    assert listed == {p.name for p in adr_files()}
