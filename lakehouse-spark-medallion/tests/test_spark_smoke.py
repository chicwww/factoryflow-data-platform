"""Test de fumée : Spark démarre, calcule et écrit du Parquet.

Ces tests lancent une vraie JVM (quelques secondes). Ils échouent si Java
est absent ou trop ancien : c'est exactement ce qu'un test de fumée doit révéler.
"""

import pytest

from lakehouse.spark import DEFAULT_CONF, build_session, smoke_check


@pytest.fixture(scope="module")
def spark():
    session = build_session("lakehouse-tests", "local[2]")
    yield session
    session.stop()


def test_session_uses_project_settings(spark):
    for key, value in DEFAULT_CONF.items():
        assert spark.conf.get(key) == value


def test_session_runs_the_pinned_spark_version(spark):
    # Même version que requirements.txt : le poste, Docker et la CI exécutent le même Spark.
    assert spark.version == "4.3.0"


def test_smoke_check_aggregates_and_round_trips_parquet(spark, tmp_path):
    result = smoke_check(spark, tmp_path)

    assert result["totals"] == {"2019": 4, "2020": 2}
    assert result["rows_reread"] == 3
    assert result["columns_reread"] == ["annee", "commune", "accidents"]
    assert list((tmp_path / "smoke_parquet").glob("*.parquet"))
