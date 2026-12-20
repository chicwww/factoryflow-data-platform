"""Copie les CSV téléchargés (data/raw) dans la couche bronze (data/lake/bronze).

Exemples :
    python scripts/ingest_bronze.py                         # 2019 à 2025, 4 tables
    python scripts/ingest_bronze.py --years 2025 --tables lieux
    python scripts/ingest_bronze.py --encoding ISO-8859-1   # si un fichier n'est pas en UTF-8

Code de sortie : 0 si tous les fichiers demandés sont chargés, 1 sinon.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.bronze import BronzeIngestError, ingest_file, raw_csv_path  # noqa: E402
from lakehouse.source import SELECTED_YEARS, TABLE_KEYS, attribution  # noqa: E402
from lakehouse.spark import build_session  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--lake", type=Path, default=ROOT / "data" / "lake")
    parser.add_argument("--years", type=int, nargs="*", default=list(SELECTED_YEARS))
    parser.add_argument("--tables", nargs="*", default=list(TABLE_KEYS))
    parser.add_argument("--encoding", help="encodage des CSV (défaut : UTF-8)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    options = {"encoding": args.encoding} if args.encoding else None
    print(attribution())
    # Un seul instant pour tout le lot : on retrouve ensemble ce qui a été chargé ensemble.
    run_at = datetime.now(UTC).replace(microsecond=0)
    print(f"Lot du {run_at.isoformat()}")

    failures = 0
    spark = build_session("lakehouse-bronze")
    try:
        for year in args.years:
            for table in args.tables:
                path = raw_csv_path(args.raw, year, table)
                start = time.perf_counter()
                try:
                    result = ingest_file(spark, path, args.lake, table, year, options, run_at)
                except (BronzeIngestError, FileNotFoundError, ValueError) as error:
                    failures += 1
                    print(f"ÉCHEC  {year}/{table} : {error}", file=sys.stderr)
                    continue
                seconds = time.perf_counter() - start
                print(
                    f"OK     {year}/{table}  {result.rows} lignes, "
                    f"{result.columns} colonnes, sha1 {result.sha1[:12]}, {seconds:.1f} s"
                )
    finally:
        spark.stop()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
