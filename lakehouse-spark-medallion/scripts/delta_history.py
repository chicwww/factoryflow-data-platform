"""Affiche l'historique des tables Delta de la couche argent, et peut lancer VACUUM.

Exemples :
    python scripts/delta_history.py                       # 4 tables argent
    python scripts/delta_history.py --tables lieux --compare 0 1
    python scripts/delta_history.py --vacuum              # rétention par défaut : 168 h

Code de sortie : 0 si tout s'est bien passé, 1 si une table demandée n'est pas une table Delta.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from delta.tables import DeltaTable  # noqa: E402

from lakehouse.history import (  # noqa: E402
    DEFAULT_RETENTION_HOURS,
    compare_versions,
    table_history,
    vacuum,
)
from lakehouse.layers import table_path  # noqa: E402
from lakehouse.silver import silver_keys  # noqa: E402
from lakehouse.source import TABLE_KEYS  # noqa: E402
from lakehouse.spark import build_session  # noqa: E402

SHOWN_METRICS = ("numOutputRows", "numTargetRowsInserted", "numTargetRowsUpdated")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lake", type=Path, default=ROOT / "data" / "lake")
    parser.add_argument("--tables", nargs="*", default=list(TABLE_KEYS))
    parser.add_argument("--compare", nargs=2, type=int, metavar=("ANCIENNE", "NOUVELLE"))
    parser.add_argument("--vacuum", action="store_true", help="supprime les fichiers inutiles")
    parser.add_argument("--retention-hours", type=float, default=DEFAULT_RETENTION_HOURS)
    return parser.parse_args(argv)


def describe(commit) -> str:
    shown = [f"{k}={commit.metrics[k]}" for k in SHOWN_METRICS if k in commit.metrics]
    return f"  v{commit.version}  {commit.timestamp}  {commit.operation:<8} {' '.join(shown)}"


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    spark = build_session("lakehouse-history")
    status = 0
    try:
        for table in args.tables:
            path = table_path(args.lake, "silver", table)
            if not DeltaTable.isDeltaTable(spark, str(path)):
                print(f"ABSENT {table} : pas de table Delta dans {path}")
                status = 1
                continue
            print(f"{table}")
            for commit in table_history(spark, path):
                print(describe(commit))
            if args.compare:
                diff = compare_versions(spark, path, *args.compare, silver_keys(table))
                old, new = args.compare
                print(
                    f"  v{old} -> v{new} : {diff.added} ajoutée(s), "
                    f"{diff.removed} retirée(s), {diff.changed} modifiée(s)"
                )
            if args.vacuum:
                vacuum(spark, path, args.retention_hours)
                print(f"  VACUUM fait (rétention {args.retention_hours:g} h)")
    finally:
        spark.stop()
    return status


if __name__ == "__main__":
    sys.exit(main())
