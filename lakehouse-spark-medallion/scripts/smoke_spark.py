"""Test de fumée en ligne de commande : `make smoke` (sur le poste ou dans Docker).

Code de sortie 0 si Spark démarre, agrège et relit son Parquet ; 1 sinon.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.spark import build_session, smoke_check  # noqa: E402

EXPECTED_TOTALS = {"2019": 4, "2020": 2}


def main() -> int:
    spark = build_session("lakehouse-smoke")
    try:
        with tempfile.TemporaryDirectory() as workdir:
            result = smoke_check(spark, workdir)
    finally:
        spark.stop()

    ok = result["totals"] == EXPECTED_TOTALS and result["rows_reread"] == 3
    print(
        f"Spark {result['spark_version']} : totaux {result['totals']}, "
        f"{result['rows_reread']} lignes relues en Parquet -> {'OK' if ok else 'ÉCHEC'}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
