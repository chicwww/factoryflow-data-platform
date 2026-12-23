"""Tests des règles de qualité et de la quarantaine (tables synthétiques, valeurs inventées)."""

from datetime import date

import pytest

from lakehouse.quality import (
    ALERTE,
    MOTIFS,
    REJET,
    TABLE_RULES,
    apply_rules,
    keys_present,
    rules_for,
)
from lakehouse.silver import SILVER_COLUMNS, silver_keys
from lakehouse.spark import build_session


@pytest.fixture(scope="module")
def spark():
    session = build_session("quality-tests", "local[2]")
    yield session
    session.stop()


def accidents(spark, rows):
    schema = (
        "num_acc string, an int, hrmn string, heure int, lat double, long double, "
        "date_accident date, annee string"
    )
    return spark.createDataFrame(rows, schema)


GOOD = ("1", 2019, "08:30", 8, 47.09, 5.49, date(2019, 3, 1), "2019")


def motifs_by_id(split):
    return {row["num_acc"]: sorted(row[MOTIFS]) for row in split.quarantine.collect()}


def test_every_table_has_rules_with_unique_names_and_known_levels():
    assert set(TABLE_RULES) == set(SILVER_COLUMNS)
    for table in TABLE_RULES:
        names = [r.name for r in rules_for(table, silver_keys(table))]
        assert len(names) == len(set(names))
        assert {r.level for r in rules_for(table, ["num_acc"])} <= {REJET, ALERTE}


def test_correct_rows_stay_in_silver(spark):
    split = apply_rules(accidents(spark, [GOOD]), rules_for("caracteristiques", ["num_acc"]))
    assert split.valid.count() == 1
    assert split.quarantine.count() == 0
    assert split.counts == {}
    assert split.valid.columns == accidents(spark, [GOOD]).columns


def test_null_key_goes_to_quarantine_with_its_reason(spark):
    split = apply_rules(accidents(spark, [(None, *GOOD[1:])]), [keys_present(["num_acc"])])
    assert split.valid.count() == 0
    assert split.quarantine.first()[MOTIFS] == ["cle_manquante"]


def test_a_row_can_violate_several_rules_and_each_is_counted(spark):
    bad = ("2", 2020, "8h", None, 147.0, 5.49, None, "2019")
    df = accidents(spark, [GOOD, bad])
    split = apply_rules(df, rules_for("caracteristiques", ["num_acc"]))
    expected = ["annee_incoherente", "date_invalide", "heure_illisible", "latitude_hors_bornes"]
    assert motifs_by_id(split) == {"2": expected}
    assert split.counts == dict.fromkeys(expected, 1)
    assert split.valid.count() == 1


def test_missing_optional_values_are_not_errors(spark):
    unknown = ("3", 2019, None, None, None, None, date(2019, 3, 1), "2019")
    split = apply_rules(accidents(spark, [unknown]), rules_for("caracteristiques", ["num_acc"]))
    assert split.quarantine.count() == 0


def test_alerts_are_counted_but_rows_stay_in_silver(spark):
    df = spark.createDataFrame(
        [("1", 2, 50, "2019"), ("2", 2, 300, "2019"), ("3", -2, 50, "2019")],
        "num_acc string, nbv int, vma int, annee string",
    )
    split = apply_rules(df, rules_for("lieux", ["num_acc"]))
    assert sorted(r["num_acc"] for r in split.valid.collect()) == ["1", "2"]
    assert motifs_by_id(split) == {"3": ["nbv_negatif"]}
    assert split.counts == {"vma_inhabituelle": 1, "nbv_negatif": 1}


def test_usager_codes_outside_the_documented_values_are_rejected(spark):
    df = spark.createDataFrame(
        [("1", 1, 2, 1990, "2019"), ("2", 7, 2, 1990, "2019"), ("3", 4, 1, 2030, "2019")],
        "num_acc string, grav int, sexe int, an_nais int, annee string",
    )
    split = apply_rules(df, rules_for("usagers", ["num_acc"]))
    assert motifs_by_id(split) == {"2": ["gravite_inconnue"]}
    assert split.counts == {"gravite_inconnue": 1, "naissance_inhabituelle": 1}


def test_unknown_table_is_refused():
    with pytest.raises(ValueError, match="table inconnue"):
        rules_for("meteo", ["num_acc"])
