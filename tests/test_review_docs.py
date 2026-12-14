"""Keep the project review and the interview sheet tied to the repository.

docs/bilan.md and docs/entretien.md quote measures and point to files. A
renamed file or a measure that docs/results.md does not contain makes
these tests fail, so the two pages cannot drift into claims nobody checked.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = (DOCS / "results.md").read_text()
PAGES = ("bilan.md", "entretien.md")
LINK_RE = re.compile(r"\]\(([^)\s#]+)")
# Measures written with a unit: "16,0 s", "97,1 %", "13 tables", "78 tests".
MEASURE_RE = re.compile(r"(\d+(?:,\d+)?) (?:s\b|%|tables\b|tests\b)")


def _links(page: str) -> list[str]:
    text = (DOCS / page).read_text()
    return [t for t in LINK_RE.findall(text) if not t.startswith(("http://", "https://"))]


@pytest.mark.parametrize("page", PAGES)
def test_every_relative_link_points_to_an_existing_file(page):
    missing = [t for t in _links(page) if not (DOCS / t).exists()]
    assert not missing, f"{page}: broken links {missing}"


@pytest.mark.parametrize("page", PAGES)
def test_every_measure_with_a_unit_comes_from_results(page):
    text = (DOCS / page).read_text()
    measures = {m.replace(",", ".") for m in MEASURE_RE.findall(text)}
    assert measures, f"{page}: no measure found, the pattern may be wrong"
    unknown = sorted(m for m in measures if m not in RESULTS)
    assert not unknown, f"{page}: measures not in docs/results.md {unknown}"


def test_the_readme_links_both_pages():
    readme = (DOCS.parent / "README.md").read_text()
    for page in PAGES:
        assert f"docs/{page}" in readme
