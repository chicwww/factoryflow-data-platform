"""Compare les empreintes SHA-1 gardées en bronze (_source_sha1) au manifeste des sources.

Exemples :
    python scripts/check_bronze_hashes.py                  # 4 tables
    python scripts/check_bronze_hashes.py --tables lieux

Code de sortie : 0 si aucun écart, 1 si un fichier chargé ne correspond pas au manifeste.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.download import load_manifest  # noqa: E402
from lakehouse.hashcheck import bronze_hashes, compare_hashes  # noqa: E402
from lakehouse.source import TABLE_KEYS  # noqa: E402
from lakehouse.spark import build_session  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lake", type=Path, default=ROOT / "data" / "lake")
    parser.add_argument("--manifest", type=Path, default=ROOT / "sources" / "baac-manifest.csv")
    parser.add_argument("--tables", nargs="*", default=list(TABLE_KEYS))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    entries = [e for e in load_manifest(args.manifest) if e.table in args.tables]
    spark = build_session("lakehouse-hashcheck")
    try:
        report = compare_hashes(bronze_hashes(spark, args.lake, args.tables), entries)
    finally:
        spark.stop()
    print(f"vérifiés : {len(report.verified)} fichier(s)")
    print(f"sans empreinte publiée : {len(report.unverifiable)} fichier(s)")
    print(f"pas encore chargés : {len(report.not_ingested)} fichier(s)")
    for m in report.mismatches:
        print(f"ÉCART  {m.source_file} : {m.reason}, attendu {m.expected}, vu {list(m.observed)}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
