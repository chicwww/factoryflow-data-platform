#!/usr/bin/env python3
"""Write the GitHub wiki pages generated from docs/wiki/ into a folder.

Usage:
    python scripts/build_wiki.py OUTPUT_DIR --repo owner/name [--ref main]

Every *.md file already in OUTPUT_DIR is removed first, so a page deleted
from docs/wiki/ also disappears from the wiki. Other files (.git) are kept.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from factoryflow.wiki import build  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="folder of the cloned wiki")
    parser.add_argument("--repo", required=True, help="owner/name of the main repository")
    parser.add_argument("--ref", default="main", help="branch or commit used in the links")
    args = parser.parse_args()

    files = build(ROOT / "docs" / "wiki", args.repo, args.ref)
    args.output.mkdir(parents=True, exist_ok=True)
    for old in args.output.glob("*.md"):
        old.unlink()
    for name, text in files.items():
        (args.output / name).write_text(text, encoding="utf-8")
    print(f"{len(files)} fichiers écrits dans {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
