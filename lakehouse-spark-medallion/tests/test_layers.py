from pathlib import Path

import pytest

from lakehouse.layers import LAYERS, next_layer, quarantine_path, table_path


def test_layers_are_in_flow_order():
    assert LAYERS == ("bronze", "silver", "gold")


def test_table_path_puts_each_table_under_its_layer(tmp_path):
    assert table_path(tmp_path, "bronze", "raw_events") == tmp_path / "bronze" / "raw_events"
    assert table_path("data", "gold", "daily_summary") == Path("data/gold/daily_summary")


@pytest.mark.parametrize("layer", ["Bronze", "platinum", ""])
def test_unknown_layer_is_rejected(layer):
    with pytest.raises(ValueError, match="couche inconnue"):
        table_path("data", layer, "events")


@pytest.mark.parametrize("table", ["../secret", "a/b", "Events", "1st", "", "with space"])
def test_unsafe_table_name_is_rejected(table):
    with pytest.raises(ValueError, match="nom de table invalide"):
        table_path("data", "silver", table)


def test_next_layer_follows_the_flow_and_stops_after_gold():
    assert next_layer("bronze") == "silver"
    assert next_layer("silver") == "gold"
    assert next_layer("gold") is None


def test_quarantine_is_kept_outside_the_layers(tmp_path):
    assert quarantine_path(tmp_path, "usagers") == tmp_path / "quarantine" / "usagers"
    assert "quarantine" not in LAYERS
    with pytest.raises(ValueError):
        quarantine_path(tmp_path, "../usagers")
