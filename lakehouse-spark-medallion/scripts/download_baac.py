"""Télécharge les fichiers BAAC listés dans sources/baac-manifest.csv.

Exemples :
    python scripts/download_baac.py                       # 2019 à 2025, 4 tables
    python scripts/download_baac.py --years 2025 --tables lieux
    python scripts/download_baac.py --dry-run             # affiche ce qui serait fait

Code de sortie : 0 si tout est vérifié, 1 si un fichier n'a pas pu l'être.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.download import ChecksumError, fetch, load_manifest, write_sums  # noqa: E402
from lakehouse.source import attribution  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=ROOT / "sources" / "baac-manifest.csv")
    parser.add_argument("--dest", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--years", type=int, nargs="*", help="années (défaut : toutes)")
    parser.add_argument("--tables", nargs="*", help="tables (défaut : toutes)")
    parser.add_argument("--dry-run", action="store_true", help="n'écrit rien")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    entries = [
        e
        for e in load_manifest(args.manifest)
        if (not args.years or e.year in args.years) and (not args.tables or e.table in args.tables)
    ]
    print(attribution())
    if args.dry_run:
        for e in entries:
            print(f"{e.relative_path}  {e.size} octets  sha1={e.sha1 or 'absente'}  {e.url}")
        return 0

    sums, failures = [], 0
    for e in entries:
        try:
            path, digest, downloaded = fetch(e, args.dest)
        except (ChecksumError, OSError) as error:
            failures += 1
            print(f"ÉCHEC  {e.relative_path} : {error}", file=sys.stderr)
            continue
        sums.append((digest, path))
        state = "téléchargé" if downloaded else "déjà présent"
        note = "" if e.sha1 else "  (pas d'empreinte dans le manifeste : calculée, à confirmer)"
        print(f"OK     {e.relative_path}  {state}{note}")
    if sums:
        print(f"Empreintes écrites dans {write_sums(args.dest, sums)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
