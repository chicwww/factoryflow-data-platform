"""Historique, time travel, RESTORE et VACUUM d'une table Delta, sur une table synthétique."""

import pytest

from lakehouse.history import (
    DEFAULT_RETENTION_HOURS,
    RETENTION_CHECK,
    VersionDiff,
    as_of_option,
    check_retention,
    compare_versions,
    read_as_of,
    restore_version,
    table_history,
    vacuum,
)
from lakehouse.merge import merge_into

SCHEMA = "num_acc string, catr int, _source_file string, annee int"
KEYS = ["num_acc"]
V0 = [("A1", 3, "2019/lieux.csv", 2019), ("A2", 4, "2019/lieux.csv", 2019)]
# Lot du MERGE : A1 rechargé à l'identique, A2 corrigé, A3 nouveau.
V1 = [("A1", 3, "v2.csv", 2019), ("A2", 1, "v2.csv", 2019), ("A3", 2, "v2.csv", 2019)]


@pytest.fixture(scope="module")
def spark():
    from lakehouse.spark import build_session

    session = build_session("history-tests", "local[2]")
    yield session
    session.stop()


@pytest.fixture
def table(spark, tmp_path):
    """Table à deux versions : 0 (création) et 1 (MERGE)."""
    path = tmp_path / "lieux"
    merge_into(spark, spark.createDataFrame(V0, SCHEMA), path, KEYS)
    merge_into(spark, spark.createDataFrame(V1, SCHEMA), path, KEYS)
    return path


def catr(df):
    return {r["num_acc"]: r["catr"] for r in df.collect()}


# Contrôles sans Spark : ils tournent aussi sans les archives Delta.


def test_as_of_option_needs_exactly_one_reference():
    assert as_of_option(version=2) == ("versionAsOf", "2")
    assert as_of_option(timestamp="2026-12-27") == ("timestampAsOf", "2026-12-27")
    for bad in ({}, {"version": 1, "timestamp": "2026-12-27"}):
        with pytest.raises(ValueError, match="soit une version"):
            as_of_option(**bad)
    with pytest.raises(ValueError, match="négative"):
        as_of_option(version=-1)


def test_short_retention_is_refused_unless_forced():
    assert check_retention(DEFAULT_RETENTION_HOURS) == 168
    with pytest.raises(ValueError, match="inférieure à 168 h"):
        check_retention(0)
    assert check_retention(0, allow_short=True) == 0
    with pytest.raises(ValueError, match="négative"):
        check_retention(-1, allow_short=True)


# Tests sur une vraie table Delta.


def test_history_lists_commits_oldest_first(spark, table):
    commits = table_history(spark, table)
    assert [c.version for c in commits] == [0, 1]
    assert [c.operation for c in commits] == ["WRITE", "MERGE"]
    assert commits[1].metrics["numTargetRowsInserted"] == "1"


def test_time_travel_reads_the_table_as_it_was(spark, table):
    assert catr(read_as_of(spark, table, version=0)) == {"A1": 3, "A2": 4}
    assert catr(read_as_of(spark, table, version=1)) == {"A1": 3, "A2": 1, "A3": 2}
    first, second = (c.timestamp for c in table_history(spark, table))
    assert catr(read_as_of(spark, table, timestamp=first)) == {"A1": 3, "A2": 4}
    assert catr(read_as_of(spark, table, timestamp=second)) == {"A1": 3, "A2": 1, "A3": 2}


def test_compare_versions_ignores_lineage_columns(spark, table):
    # A2 a changé de catr, A3 est nouveau, rien n'a été retiré ; A1 rechargé à l'identique
    # ne compte pas même si sa traçabilité différait.
    assert compare_versions(spark, table, 0, 1, KEYS) == VersionDiff(1, 0, 1)
    assert compare_versions(spark, table, 1, 0, KEYS) == VersionDiff(0, 1, 1)
    assert compare_versions(spark, table, 1, 1, KEYS) == VersionDiff(0, 0, 0)


def test_restore_adds_a_commit_and_keeps_the_history(spark, table):
    new_version = restore_version(spark, table, 0)
    assert new_version == 2
    assert catr(spark.read.format("delta").load(str(table))) == {"A1": 3, "A2": 4}
    assert [c.operation for c in table_history(spark, table)] == ["WRITE", "MERGE", "RESTORE"]
    assert catr(read_as_of(spark, table, version=1)) == {"A1": 3, "A2": 1, "A3": 2}
    with pytest.raises(ValueError, match="absente de l'historique"):
        restore_version(spark, table, 9)


def test_default_vacuum_keeps_recent_versions_readable(spark, table):
    vacuum(spark, table)
    assert catr(read_as_of(spark, table, version=0)) == {"A1": 3, "A2": 4}


def test_forced_short_vacuum_breaks_time_travel_and_restores_the_check(spark, tmp_path):
    # Écrasement complet : la version 1 n'utilise plus aucun fichier de la version 0.
    path = str(tmp_path / "t")
    spark.createDataFrame(V0, SCHEMA).write.format("delta").save(path)
    spark.createDataFrame(V1, SCHEMA).write.format("delta").mode("overwrite").save(path)
    with pytest.raises(ValueError):
        vacuum(spark, path, 0)
    vacuum(spark, path, 0, allow_short=True)
    assert spark.conf.get(RETENTION_CHECK, "true") == "true"
    assert catr(spark.read.format("delta").load(path)) == {"A1": 3, "A2": 1, "A3": 2}
    with pytest.raises(Exception):  # fichiers de la version 0 supprimés
        read_as_of(spark, path, version=0).collect()
