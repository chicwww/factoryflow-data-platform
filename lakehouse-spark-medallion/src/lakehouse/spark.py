"""Session Spark du projet et test de fumée.

Une seule fonction crée la session : les réglages (mode local, fuseau UTC,
peu de partitions de shuffle) sont les mêmes sur le poste, dans Docker et en CI.
"""

from __future__ import annotations

from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# Réglages communs. 4 partitions de shuffle au lieu de 200 par défaut :
# sur un seul poste, 200 petites tâches coûtent plus qu'elles ne rapportent.
DEFAULT_CONF: dict[str, str] = {
    "spark.sql.session.timeZone": "UTC",
    "spark.sql.shuffle.partitions": "4",
    "spark.ui.enabled": "false",
}


def build_session(app_name: str = "lakehouse", master: str = "local[*]") -> SparkSession:
    """Crée (ou réutilise) la session Spark locale avec les réglages du projet."""
    builder = SparkSession.builder.appName(app_name).master(master)
    for key, value in DEFAULT_CONF.items():
        builder = builder.config(key, value)
    return builder.getOrCreate()


def smoke_check(spark: SparkSession, workdir: str | Path) -> dict[str, object]:
    """Petit aller-retour complet : DataFrame, agrégat, écriture puis relecture Parquet.

    Renvoie ce qui a été mesuré pour que l'appelant (test ou script) le vérifie.
    """
    rows = [("2019", "lyon", 3), ("2019", "dole", 1), ("2020", "lyon", 2)]
    df = spark.createDataFrame(rows, "annee string, commune string, accidents int")
    by_year = df.groupBy("annee").agg(F.sum("accidents").alias("total"))
    totals = {row["annee"]: row["total"] for row in by_year.collect()}

    target = Path(workdir) / "smoke_parquet"
    df.write.mode("overwrite").parquet(str(target))
    reread = spark.read.parquet(str(target))

    return {
        "spark_version": spark.version,
        "totals": totals,
        "rows_reread": reread.count(),
        "columns_reread": reread.columns,
    }
