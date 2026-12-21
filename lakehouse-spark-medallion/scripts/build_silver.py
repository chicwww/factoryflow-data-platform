"""Construit la couche argent (data/lake/silver) à partir de la couche bronze.

Exemples :
    python scripts/build_silver.py                          # 4 tables, toutes les années
    python scripts/build_silver.py --tables lieux --years 2025

Code de sortie : 0 si toutes les tables demandées sont écrites, 1 sinon.
Les valeurs illisibles (devenues NULL) sont affichées par colonne, sans arrêter le lot.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyspark.errors import PySparkException  # noqa: E402

from lakehouse.silver import build_silver  # noqa: E402
from lakehouse.source import TABLE_KEYS, attribution  # noqa: E402
from lakehouse.spark import build_session  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lake", type=Path, default=ROOT / "data" / "lake")
    parser.add_argument("--tables", nargs="*", default=list(TABLE_KEYS))
    parser.add_argument("--years", type=int, nargs="*", help="défaut : toutes les années en bronze")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    print(attribution())
    failures = 0
    spark = build_session("lakehouse-silver")
    try:
        for table in args.tables:
            start = time.perf_counter()
            try:
                result = build_silver(spark, args.lake, table, args.years)
            except (PySparkException, ValueError) as error:
                failures += 1
                print(f"ÉCHEC  {table} : {error}".splitlines()[0], file=sys.stderr)
                continue
            seconds = time.perf_counter() - start
            print(f"OK     {table}  {result.rows} lignes, {seconds:.1f} s")
            for column, count in sorted(result.failures.items()):
                print(f"       {column} : {count} valeur(s) illisible(s) devenue(s) NULL")
    finally:
        spark.stop()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
