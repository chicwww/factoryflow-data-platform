"""Tests for the docs/wiki/ to GitHub wiki conversion (no network needed)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from factoryflow.wiki import build, rewrite_link  # noqa: E402

REPO = "owner/repo"
NAMES = {"2026-12-01-b"}


def link(target: str, image: bool = False) -> str:
    return rewrite_link(target, image, REPO, "main", NAMES)


def test_external_urls_and_anchors_are_kept():
    assert link("https://dbt.com/x") == "https://dbt.com/x"
    assert link("#limites") == "#limites"


def test_repository_files_become_absolute_urls():
    assert (
        link("../architecture.md") == "https://github.com/owner/repo/blob/main/docs/architecture.md"
    )
    assert (
        link("../img/a.png", image=True) == "https://github.com/owner/repo/raw/main/docs/img/a.png"
    )
    assert link("../../Makefile#L3") == "https://github.com/owner/repo/blob/main/Makefile#L3"


def test_links_to_other_wiki_pages_become_page_names():
    assert link("2026-12-01-b.md") == "2026-12-01-b"
    assert link("./2026-12-01-b.md#sources") == "2026-12-01-b#sources"


def test_link_leaving_the_repository_is_refused():
    with pytest.raises(ValueError):
        link("../../../secret.md")


def test_build_adds_home_sidebar_and_footer(tmp_path):
    (tmp_path / "2026-12-01-b.md").write_text("# Page B\n\n![x](../img/b.png)\n")
    (tmp_path / "2026-11-30-a.md").write_text("# Page A\n\nVoir [B](2026-12-01-b.md).\n")

    files = build(tmp_path, REPO, "abc123")

    assert set(files) == {"2026-12-01-b.md", "2026-11-30-a.md", "Home.md", "_Sidebar.md"}
    assert "Voir [B](2026-12-01-b)." in files["2026-11-30-a.md"]
    assert "](https://github.com/owner/repo/raw/abc123/docs/img/b.png)" in files["2026-12-01-b.md"]
    assert "blob/abc123/docs/wiki/2026-11-30-a.md" in files["2026-11-30-a.md"]
    home = files["Home.md"]
    assert home.index("[Page B](2026-12-01-b)") < home.index("[Page A](2026-11-30-a)")


def test_real_pages_have_no_relative_link_left():
    """Every link of the real docs/wiki/ pages must work once in the wiki."""
    files = build(ROOT / "docs" / "wiki", "chicwww/factoryflow-data-platform", "main")
    names = {name.removesuffix(".md") for name in files}
    for name, text in files.items():
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            ok = target.startswith(("https://", "#")) or target.split("#")[0] in names
            assert ok, f"{name} : lien non résolu {target}"


def test_real_linked_repository_files_exist():
    files = build(ROOT / "docs" / "wiki", "o/r", "main")
    prefix = re.compile(r"https://github\.com/o/r/(?:blob|raw)/main/([^)#\s]+)")
    for text in files.values():
        for path in prefix.findall(text):
            assert (ROOT / path).exists(), f"fichier cité absent : {path}"


def test_script_writes_files_and_removes_stale_pages(tmp_path):
    (tmp_path / "ancienne-page.md").write_text("supprimée de docs/wiki")
    (tmp_path / ".git").mkdir()
    script = ROOT / "scripts" / "build_wiki.py"
    subprocess.run([sys.executable, str(script), str(tmp_path), "--repo", REPO], check=True)

    assert not (tmp_path / "ancienne-page.md").exists()
    assert (tmp_path / ".git").is_dir()
    assert (tmp_path / "Home.md").exists()
    assert len(list(tmp_path.glob("*.md"))) == len(list((ROOT / "docs" / "wiki").glob("*.md"))) + 2
