"""Tests du dédoublonnage argent sur de petites tables synthétiques (valeurs inventées)."""

from datetime import datetime

import pytest
from pyspark.sql import functions as F

from lakehouse.dedup import business_columns, conflict_losers, deduplicate, duplicate_report
from lakehouse.spark import build_session

COLUMNS = ["num_acc", "lum", "dep", "_ingested_at", "_source_file", "_source_sha1"]
OLD = datetime(2026, 12, 20, 10, 0)
NEW = datetime(2026, 12, 22, 10, 0)


@pytest.fixture(scope="module")
def spark():
    session = build_session("dedup-tests", "local[2]")
    yield session
    session.stop()


def frame(spark, rows):
    schema = (
        "num_acc string, lum int, dep string, _ingested_at timestamp, "
        "_source_file string, _source_sha1 string"
    )
    return spark.createDataFrame(rows, schema)


def lum_by_id(df):
    return {row["num_acc"]: row["lum"] for row in df.collect()}


def test_lineage_columns_are_not_compared(spark):
    df = frame(spark, [("1", 1, "39", OLD, "2019/c.csv", "aa")])
    assert business_columns(df) == ["num_acc", "lum", "dep"]


def test_exact_duplicates_are_reduced_to_one_row(spark):
    rows = [("1", 1, "39", OLD, "2019/c.csv", "aa")] * 3 + [("2", 2, "2A", OLD, "2019/c.csv", "aa")]
    df = frame(spark, rows)
    report = duplicate_report(df, ["num_acc"])
    assert (report.exact_duplicates, report.key_conflicts, report.null_keys) == (2, 0, 0)
    assert deduplicate(df, ["num_acc"]).count() == report.rows_out == 2


def test_rows_differing_only_by_lineage_are_exact_duplicates(spark):
    df = frame(spark, [("1", 1, "39", OLD, "2019/c.csv", "aa"), ("1", 1, "39", NEW, "x.csv", "bb")])
    assert duplicate_report(df, ["num_acc"]).exact_duplicates == 1


def test_key_conflict_keeps_the_latest_ingestion_and_is_counted(spark):
    df = frame(
        spark, [("1", 1, "39", OLD, "2019/c.csv", "aa"), ("1", 5, "39", NEW, "2019/c.csv", "bb")]
    )
    report = duplicate_report(df, ["num_acc"])
    assert (report.exact_duplicates, report.key_conflicts) == (0, 1)
    assert lum_by_id(deduplicate(df, ["num_acc"])) == {"1": 5}


def test_same_instant_conflict_is_resolved_the_same_way_every_time(spark):
    rows = [("1", 9, "39", OLD, "2019/c.csv", "aa"), ("1", 3, "39", OLD, "2019/c.csv", "aa")]
    for ordering in (rows, rows[::-1]):
        df = frame(spark, ordering).repartition(2)
        assert lum_by_id(deduplicate(df, ["num_acc"])) == {"1": 3}


def test_null_inside_business_columns_still_counts_as_duplicate(spark):
    rows = [("1", None, "39", OLD, "f", "aa"), ("1", None, "39", OLD, "f", "aa")]
    df = frame(spark, rows)
    assert duplicate_report(df, ["num_acc"]).exact_duplicates == 1
    assert deduplicate(df, ["num_acc"]).count() == 1


def test_rows_with_a_null_key_are_kept_and_counted(spark):
    rows = [
        (None, 1, "39", OLD, "f", "aa"),
        (None, 1, "39", OLD, "f", "aa"),
        ("1", 1, "39", OLD, "f", "aa"),
    ]
    df = frame(spark, rows)
    report = duplicate_report(df, ["num_acc"])
    assert (report.null_keys, report.exact_duplicates, report.rows_out) == (2, 0, 3)
    assert deduplicate(df, ["num_acc"]).where(F.col("num_acc").isNull()).count() == 2


def test_composite_key(spark):
    df = spark.createDataFrame(
        [("1", "100 001", "A01"), ("1", "100 002", "B01"), ("1", "100 001", "A01")],
        "num_acc string, id_vehicule string, num_veh string",
    )
    assert deduplicate(df, ["num_acc", "id_vehicule"]).count() == 2
    assert duplicate_report(df, ["num_acc"]).key_conflicts == 1


def test_schema_and_columns_are_unchanged(spark):
    df = frame(spark, [("1", 1, "39", OLD, "f", "aa")])
    assert deduplicate(df, ["num_acc"]).schema == df.schema


def test_missing_or_empty_key_is_refused(spark):
    df = frame(spark, [("1", 1, "39", OLD, "f", "aa")])
    with pytest.raises(ValueError, match="absentes"):
        deduplicate(df, ["id_usager"])
    with pytest.raises(ValueError, match="au moins"):
        duplicate_report(df, [])


def test_conflict_losers_are_the_discarded_contents_counted_once(spark):
    rows = [
        ("1", 1, "39", OLD, "2019/c.csv", "aa"),
        ("1", 1, "39", OLD, "2019/c.csv", "aa"),
        ("1", 5, "39", NEW, "2019/c.csv", "bb"),
        ("1", None, "39", OLD, "2019/c.csv", "aa"),
        ("2", 2, "2A", OLD, "2019/c.csv", "aa"),
        ("2", 2, "2A", NEW, "2019/c.csv", "bb"),
    ]
    df = frame(spark, rows).repartition(3)
    losers = conflict_losers(df, ["num_acc"])
    assert sorted((r["num_acc"], str(r["lum"])) for r in losers.collect()) == [
        ("1", "1"),
        ("1", "None"),
    ]
    assert losers.count() == duplicate_report(df, ["num_acc"]).key_conflicts
    assert losers.columns == df.columns
