"""MERGE incrémental d'une table argent (Delta Lake), sur de petites tables synthétiques."""

import pytest
from pyspark.sql import functions as F

from lakehouse.merge import (
    business_columns,
    changed_condition,
    check_batch_keys,
    match_condition,
    merge_into,
)
from lakehouse.spark import build_session

SCHEMA = "num_acc string, catr int, voie string, _source_file string, annee int"
KEYS = ["num_acc"]
FIRST = [("A1", 3, "RD 5", "2019/lieux.csv", 2019), ("A2", 4, None, "2019/lieux.csv", 2019)]


@pytest.fixture(scope="module")
def spark():
    session = build_session("merge-tests", "local[2]")
    yield session
    session.stop()


def rows(spark, data):
    return spark.createDataFrame(data, SCHEMA)


def content(spark, path):
    df = spark.read.format("delta").load(str(path))
    return {r["num_acc"]: (r["catr"], r["voie"], r["_source_file"]) for r in df.collect()}


def test_match_condition_uses_the_partition_then_the_key():
    assert match_condition(["num_acc", "id_vehicule"]) == (
        "cible.`annee` = lot.`annee` AND cible.`num_acc` = lot.`num_acc`"
        " AND cible.`id_vehicule` = lot.`id_vehicule`"
    )
    with pytest.raises(ValueError, match="clé métier vide"):
        match_condition([])


def test_only_business_columns_are_compared_null_safely():
    columns = ["num_acc", "catr", "voie", "_ingested_at", "_source_file", "_source_sha1", "annee"]
    assert business_columns(columns, KEYS) == ["catr", "voie"]
    assert changed_condition(["catr"]) == "NOT (cible.`catr` <=> lot.`catr`)"
    with pytest.raises(ValueError):
        changed_condition([])


def test_batch_with_a_repeated_or_empty_key_is_refused(spark):
    repeated = rows(spark, [*FIRST, ("A1", 9, None, "2019/lieux.csv", 2019)])
    with pytest.raises(ValueError, match="1 clé"):
        check_batch_keys(repeated, KEYS)
    empty = rows(spark, [(None, 1, None, "2019/lieux.csv", 2019)])
    with pytest.raises(ValueError, match="sans clé complète"):
        check_batch_keys(empty, KEYS)
    # Même num_acc dans deux années différentes : deux lignes distinctes, accepté.
    check_batch_keys(rows(spark, [FIRST[0], ("A1", 3, "RD 5", "2020/lieux.csv", 2020)]), KEYS)


def test_first_merge_creates_a_partitioned_table(spark, tmp_path):
    result = merge_into(spark, rows(spark, FIRST), tmp_path / "t", KEYS)
    assert (result.inserted, result.updated, result.unchanged, result.version) == (2, 0, 0, 0)
    assert (tmp_path / "t" / "annee=2019").is_dir()


def test_merge_updates_changed_rows_inserts_new_ones_and_deletes_nothing(spark, tmp_path):
    path = tmp_path / "t"
    merge_into(spark, rows(spark, FIRST), path, KEYS)
    batch = rows(
        spark,
        [
            ("A1", 3, "RD 5", "2019/lieux-v2.csv", 2019),  # identique : laissée telle quelle
            ("A3", 1, "A 39", "2019/lieux-v2.csv", 2019),  # nouvelle : insérée
        ],
    )
    corrected = rows(spark, [("A2", 4, "RN 83", "2019/lieux-v2.csv", 2019)])  # corrigée
    result = merge_into(spark, batch.unionByName(corrected), path, KEYS)
    assert (result.inserted, result.updated, result.unchanged, result.version) == (1, 1, 1, 1)
    assert content(spark, path) == {
        "A1": (3, "RD 5", "2019/lieux.csv"),  # traçabilité d'origine gardée
        "A2": (4, "RN 83", "2019/lieux-v2.csv"),
        "A3": (1, "A 39", "2019/lieux-v2.csv"),
    }


def test_null_to_null_is_not_a_change(spark, tmp_path):
    path = tmp_path / "t"
    merge_into(spark, rows(spark, FIRST), path, KEYS)
    result = merge_into(spark, rows(spark, [FIRST[1]]), path, KEYS)
    assert (result.inserted, result.updated, result.unchanged) == (0, 0, 1)


def test_same_key_in_another_year_is_inserted_not_updated(spark, tmp_path):
    path = tmp_path / "t"
    merge_into(spark, rows(spark, FIRST), path, KEYS)
    result = merge_into(spark, rows(spark, [("A1", 9, None, "2020/lieux.csv", 2020)]), path, KEYS)
    assert (result.inserted, result.updated) == (1, 0)
    df = spark.read.format("delta").load(str(path))
    assert df.where(F.col("num_acc") == "A1").count() == 2


def test_refused_batch_leaves_the_table_untouched(spark, tmp_path):
    path = tmp_path / "t"
    merge_into(spark, rows(spark, FIRST), path, KEYS)
    repeated = rows(spark, [("A1", 7, None, "x", 2019), ("A1", 8, None, "y", 2019)])
    with pytest.raises(ValueError):
        merge_into(spark, repeated, path, KEYS)
    assert content(spark, path)["A1"] == (3, "RD 5", "2019/lieux.csv")
