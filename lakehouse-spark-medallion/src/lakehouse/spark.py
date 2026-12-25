"""Session Spark du projet et test de fumée.

Une seule fonction crée la session : les réglages (mode local, fuseau UTC,
peu de partitions de shuffle, Delta Lake) sont les mêmes sur le poste, dans
Docker et en CI.

Delta Lake (jour 36) : le paquet pip `delta-spark` ne contient que l'API Python.
`configure_spark_with_delta_pip` ajoute à `spark.jars.packages` l'archive Java
`io.delta:delta-spark_<spark>_2.13` de la même version, téléchargée depuis Maven
Central au premier démarrage puis gardée dans le cache Ivy (~/.ivy2…). L'image
Docker la télécharge pendant sa construction : le conteneur démarre ensuite sans réseau.
Source : https://docs.delta.io/quick-start/ (configuration de la session).
"""

from __future__ import annotations

from pathlib import Path

from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# Réglages communs. 4 partitions de shuffle au lieu de 200 par défaut :
# sur un seul poste, 200 petites tâches coûtent plus qu'elles ne rapportent.
DEFAULT_CONF: dict[str, str] = {
    "spark.sql.session.timeZone": "UTC",
    "spark.sql.shuffle.partitions": "4",
    "spark.ui.enabled": "false",
}

# Les deux réglages de la page « Quick Start » de Delta Lake : l'extension SQL
# (MERGE, DESCRIBE HISTORY…) et le catalogue qui reconnaît les tables Delta.
DELTA_CONF: dict[str, str] = {
    "spark.sql.extensions": "io.delta.sql.DeltaSparkSessionExtension",
    "spark.sql.catalog.spark_catalog": "org.apache.spark.sql.delta.catalog.DeltaCatalog",
}


def build_session(app_name: str = "lakehouse", master: str = "local[*]") -> SparkSession:
    """Crée (ou réutilise) la session Spark locale avec les réglages du projet et Delta Lake.

    Delta est toujours activé : les archives Java sont chargées au lancement de la JVM,
    une session ouverte sans elles ne peut plus les ajouter dans le même processus.
    """
    builder = SparkSession.builder.appName(app_name).master(master)
    for key, value in {**DEFAULT_CONF, **DELTA_CONF}.items():
        builder = builder.config(key, value)
    return configure_spark_with_delta_pip(builder).getOrCreate()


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
