"""Télécharge les archives Java de Delta Lake dans le cache Ivy, puis s'arrête.

Utilisé par le Dockerfile pendant la construction de l'image. Sur un poste,
le premier `make bronze` ou `make test` fait la même chose automatiquement.
Code de sortie : 0 si une table Delta a pu être écrite puis relue, 1 sinon.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.spark import build_session  # noqa: E402


def main() -> int:
    spark = build_session("lakehouse-fetch-delta", "local[1]")
    try:
        with tempfile.TemporaryDirectory() as workdir:
            target = str(Path(workdir) / "probe")
            spark.range(3).write.format("delta").save(target)
            rows = spark.read.format("delta").load(target).count()
    finally:
        spark.stop()
    print(f"Delta Lake prêt : {rows} lignes relues")
    return 0 if rows == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
