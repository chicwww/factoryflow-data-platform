"""Turn the pages of docs/wiki/ into pages for the GitHub wiki.

The wiki is a separate git repository (`<repo>.wiki.git`) where every page is
one Markdown file at the root. Links such as `../img/x.png` work in the main
repository but not there, so they are rewritten to absolute GitHub URLs.
Links between wiki pages become bare page names, which the wiki resolves.

`docs/wiki/` stays the single source of truth: the wiki is generated and
overwritten on every publication.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

# A Markdown link or image: ![alt](target) or [text](target).
LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")
TITLE = re.compile(r"^# (.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Page:
    name: str  # file stem, also the wiki page name
    title: str
    body: str


def read_pages(wiki_dir: Path) -> list[Page]:
    """Read every docs/wiki/*.md page, newest first (file names start with the date)."""
    pages = []
    for path in sorted(wiki_dir.glob("*.md"), reverse=True):
        body = path.read_text(encoding="utf-8")
        match = TITLE.search(body)
        title = match.group(1).strip() if match else path.stem
        pages.append(Page(name=path.stem, title=title, body=body))
    return pages


def rewrite_link(target: str, is_image: bool, repo: str, ref: str, page_names: set[str]) -> str:
    """Return the target a link must have once the page lives in the wiki."""
    if re.match(r"^[a-z]+:", target) or target.startswith("#"):
        return target  # absolute URL, mailto: or anchor in the same page
    path, _, anchor = target.partition("#")
    resolved = posixpath.normpath(posixpath.join("docs/wiki", path))
    stem = posixpath.splitext(posixpath.basename(resolved))[0]
    if posixpath.dirname(resolved) == "docs/wiki" and stem in page_names:
        return stem + (f"#{anchor}" if anchor else "")
    if resolved.startswith("../"):
        raise ValueError(f"lien hors du dépôt : {target}")
    kind = "raw" if is_image else "blob"
    url = f"https://github.com/{repo}/{kind}/{ref}/{resolved}"
    return url + (f"#{anchor}" if anchor else "")


def convert(page: Page, repo: str, ref: str, page_names: set[str]) -> str:
    """Rewrite the links of one page and add a footer pointing to its source."""

    def replace(match: re.Match) -> str:
        bang, text, target = match.groups()
        new = rewrite_link(target, bool(bang), repo, ref, page_names)
        return f"{bang}[{text}]({new})"

    body = LINK.sub(replace, page.body).rstrip("\n")
    source = f"https://github.com/{repo}/blob/{ref}/docs/wiki/{page.name}.md"
    return (
        f"{body}\n\n---\n\n"
        f"Page générée depuis [`docs/wiki/{page.name}.md`]({source}). "
        "Modifier le fichier dans le dépôt, pas dans le wiki.\n"
    )


def render_index(pages: list[Page]) -> str:
    lines = [f"- [{page.title}]({page.name})" for page in pages]
    return "\n".join(lines) + "\n"


def render_home(pages: list[Page], repo: str) -> str:
    return (
        "# Wiki FactoryFlow\n\n"
        "Journal technique du projet de portfolio "
        f"[{repo}](https://github.com/{repo}) : une page par étape, "
        "avec ce qui a été construit, pourquoi, les sources et les limites. "
        "Les pages sont publiées automatiquement depuis `docs/wiki/`.\n\n"
        "## Pages, de la plus récente à la plus ancienne\n\n" + render_index(pages)
    )


def build(wiki_dir: Path, repo: str, ref: str) -> dict[str, str]:
    """Return {file name: content} for every file the wiki must contain."""
    pages = read_pages(wiki_dir)
    names = {page.name for page in pages}
    files = {f"{page.name}.md": convert(page, repo, ref, names) for page in pages}
    files["Home.md"] = render_home(pages, repo)
    files["_Sidebar.md"] = "**Pages**\n\n" + render_index(pages)
    return files
