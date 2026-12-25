"""Test de fumée : Spark démarre, calcule et écrit du Parquet.

Ces tests lancent une vraie JVM (quelques secondes). Ils échouent si Java
est absent ou trop ancien : c'est exactement ce qu'un test de fumée doit révéler.
"""

import pytest
from delta.tables import DeltaTable

from lakehouse.spark import DEFAULT_CONF, DELTA_CONF, build_session, smoke_check


@pytest.fixture(scope="module")
def spark():
    session = build_session("lakehouse-tests", "local[2]")
    yield session
    session.stop()


def test_session_uses_project_settings(spark):
    for key, value in {**DEFAULT_CONF, **DELTA_CONF}.items():
        assert spark.conf.get(key) == value


def test_session_writes_and_versions_a_delta_table(spark, tmp_path):
    target = str(tmp_path / "delta_probe")
    spark.range(3).write.format("delta").save(target)
    spark.range(5).write.format("delta").mode("overwrite").save(target)
    assert DeltaTable.isDeltaTable(spark, target)
    assert (tmp_path / "delta_probe" / "_delta_log").is_dir()
    assert spark.read.format("delta").load(target).count() == 5
    # Deux écritures, deux versions : l'ancienne reste lisible (time travel, jour 38).
    assert DeltaTable.forPath(spark, target).history().count() == 2
    assert spark.read.format("delta").option("versionAsOf", 0).load(target).count() == 3


def test_session_runs_the_pinned_spark_version(spark):
    # Même version que requirements.txt : le poste, Docker et la CI exécutent le même Spark.
    assert spark.version == "4.3.0"


def test_smoke_check_aggregates_and_round_trips_parquet(spark, tmp_path):
    result = smoke_check(spark, tmp_path)

    assert result["totals"] == {"2019": 4, "2020": 2}
    assert result["rows_reread"] == 3
    assert result["columns_reread"] == ["annee", "commune", "accidents"]
    assert list((tmp_path / "smoke_parquet").glob("*.parquet"))
