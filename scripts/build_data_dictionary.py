#!/usr/bin/env python3
"""Write docs/data-dictionary.md from dbt/target/{manifest,catalog}.json.

Run `dbt docs generate --project-dir dbt --profiles-dir dbt` first.

Usage:
    python scripts/build_data_dictionary.py          # rewrite the file
    python scripts/build_data_dictionary.py --check  # fail if it is out of date
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from factoryflow.data_dictionary import collect_relations, find_problems, render  # noqa: E402

TARGET = ROOT / "dbt" / "target"
OUTPUT = ROOT / "docs" / "data-dictionary.md"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare instead of writing")
    args = parser.parse_args()

    manifest = json.loads((TARGET / "manifest.json").read_text())
    catalog = json.loads((TARGET / "catalog.json").read_text())
    relations = collect_relations(manifest, catalog)

    problems = find_problems(relations)
    for problem in problems:
        print(f"ERREUR {problem}")
    if problems:
        return 1

    text = render(relations)
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != text:
            print(f"{OUTPUT.relative_to(ROOT)} n'est pas à jour : lancer make data-dictionary")
            return 1
        print(f"{OUTPUT.relative_to(ROOT)} est à jour ({len(relations)} relations)")
        return 0

    OUTPUT.write_text(text)
    print(f"{OUTPUT.relative_to(ROOT)} écrit ({len(relations)} relations)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
