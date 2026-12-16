from pathlib import Path

import pytest

from lakehouse.source import (
    DATASET_URL,
    LICENCE,
    PUBLISHED_YEARS,
    SELECTED_YEARS,
    TABLE_KEYS,
    attribution,
    check_year,
    join_keys,
)

ROOT = Path(__file__).resolve().parents[1]
ADR = ROOT / "docs" / "decisions" / "0001-jeu-de-donnees-accidents-routiers.md"


def test_selected_years_are_published_and_start_in_2019():
    assert set(SELECTED_YEARS) <= set(PUBLISHED_YEARS)
    assert (SELECTED_YEARS.start, SELECTED_YEARS.stop - 1) == (2019, 2025)


@pytest.mark.parametrize("year", [2019, 2025])
def test_years_in_scope_are_accepted(year):
    assert check_year(year) == year


@pytest.mark.parametrize("year", [2005, 2018, 2026])
def test_years_out_of_scope_are_rejected(year):
    with pytest.raises(ValueError, match="hors périmètre"):
        check_year(year)


def test_every_table_carries_the_accident_key():
    assert set(TABLE_KEYS) == {"caracteristiques", "lieux", "vehicules", "usagers"}
    assert all(keys[0] == "Num_Acc" for keys in TABLE_KEYS.values())


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("caracteristiques", "lieux", ("Num_Acc",)),
        ("vehicules", "usagers", ("Num_Acc", "id_vehicule")),
        ("usagers", "caracteristiques", ("Num_Acc",)),
    ],
)
def test_join_keys_are_the_shared_columns(left, right, expected):
    assert join_keys(left, right) == expected


def test_unknown_table_is_rejected():
    with pytest.raises(ValueError, match="table inconnue"):
        join_keys("vehicules", "radars")


def test_attribution_names_source_and_licence():
    text = attribution()
    assert "data.gouv.fr" in text and LICENCE in text


def test_adr_and_readme_agree_with_the_module():
    """Le code, l'ADR et le README doivent citer la même source et la même période."""
    for doc in (ADR, ROOT / "README.md"):
        text = doc.read_text(encoding="utf-8")
        assert DATASET_URL in text, doc.name
        assert "2019 à 2025" in text, doc.name
        assert "Licence Ouverte" in text, doc.name
