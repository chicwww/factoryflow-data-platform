"""Tests for src/factoryflow/dashboard_data.py (no database needed)."""

import re
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import factoryflow.dashboard_data as dashboard_data  # noqa: E402
from factoryflow.dashboard_data import (  # noqa: E402
    MART_QUERIES,
    MARTS_CACHE_TTL,
    MARTS_SCHEMA,
    MAX_DATA_AGE,
    add_freshness,
    cache_key,
    defect_trend_series,
    flagged_for_review,
    freshness_status,
    load_mart,
    load_marts,
    summarize_production,
)


def _daily(rows):
    columns = ["production_date", "machine_id", "event_count", "checked_count", "fail_count"]
    return pd.DataFrame(rows, columns=columns)


def test_every_query_reads_only_from_the_marts_schema():
    for name, sql in MART_QUERIES.items():
        relations = re.findall(r"\bFROM\s+([\w.]+)", sql, flags=re.IGNORECASE)
        assert relations == [f"{MARTS_SCHEMA}.{name}"], name


def test_load_mart_refuses_a_table_outside_the_list():
    with pytest.raises(KeyError):
        load_mart(conn=None, name="raw.production_events")


def test_summary_weights_the_defect_rate_by_number_of_checks():
    daily = _daily(
        [
            (date(2026, 1, 1), "M1", 10, 2, 2),  # 100 % on 2 checks
            (date(2026, 1, 2), "M2", 10, 198, 0),  # 0 % on 198 checks
        ]
    )
    summary = summarize_production(daily)
    assert summary.defect_rate == 0.01  # 2 / 200, not the mean of 1.0 and 0.0
    assert summary.machine_count == 2
    assert summary.day_count == 2
    assert summary.event_count == 20
    assert (summary.first_day, summary.last_day) == (date(2026, 1, 1), date(2026, 1, 2))


def test_summary_defect_rate_is_none_without_any_check():
    summary = summarize_production(_daily([(date(2026, 1, 1), "M1", 5, 0, 0)]))
    assert summary.defect_rate is None


def test_summary_of_an_empty_mart():
    summary = summarize_production(_daily([]))
    assert summary.machine_count == 0
    assert summary.day_count == 0
    assert summary.defect_rate is None


NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def test_freshness_labels_recent_late_and_empty_tables():
    assert freshness_status(NOW - timedelta(hours=1), NOW) == "à jour"
    assert freshness_status(NOW - timedelta(hours=26), NOW) == "à jour"  # limit included
    assert freshness_status(NOW - timedelta(hours=27), NOW) == "en retard"
    assert freshness_status(None, NOW) == "vide"


def test_add_freshness_keeps_the_mart_and_adds_two_columns():
    health = pd.DataFrame(
        {
            "table_name": ["machines", "quality_checks"],
            "last_loaded_at": [NOW - timedelta(hours=3), pd.NaT],
        }
    )
    out = add_freshness(health, NOW)
    assert out["age_hours"].iloc[0] == 3.0
    assert pd.isna(out["age_hours"].iloc[1])
    assert out["freshness"].tolist() == ["à jour", "vide"]
    assert "freshness" not in health.columns  # the input is not modified


def test_defect_trend_series_converts_decimals_and_keeps_missing_rates():
    trend = pd.DataFrame(
        {
            "production_date": [date(2026, 1, 1), date(2026, 1, 2)],
            "defect_rate": [Decimal("0.0471"), None],
            "defect_rate_7d": [Decimal("0.0471"), Decimal("0.0359")],
        }
    )
    series = defect_trend_series(trend)
    assert list(series.columns) == ["Taux du jour (%)", "Taux sur 7 jours (%)"]
    assert series.iloc[0, 0] == pytest.approx(4.71)
    assert pd.isna(series.iloc[1, 0])  # no check that day: missing, not 0 %
    assert series.iloc[1, 1] == pytest.approx(3.59)
    assert series.index[1] == pd.Timestamp("2026-01-02")


def test_flagged_for_review_keeps_flags_only_furthest_first():
    review = pd.DataFrame(
        {
            "machine_id": ["M1", "M2", "M3", "M4"],
            "baseline_z_score": [Decimal("3.1"), Decimal("-9.8"), Decimal("0.4"), None],
            "flagged_by": ["baseline", "both", None, "isolation_forest"],
        }
    )
    flagged = flagged_for_review(review)
    assert flagged["machine_id"].tolist() == ["M2", "M1", "M4"]  # |-9.8| > 3.1, None last


def test_flagged_for_review_of_an_unscored_mart():
    empty = pd.DataFrame(columns=["machine_id", "baseline_z_score", "flagged_by"])
    assert flagged_for_review(empty).empty


def test_load_marts_reads_every_mart_in_the_declared_order(monkeypatch):
    monkeypatch.setattr(dashboard_data, "load_mart", lambda conn, name: f"{conn}:{name}")
    marts = load_marts("conn")
    assert list(marts) == list(MART_QUERIES)
    assert marts["mart_defect_trend"] == "conn:mart_defect_trend"


def test_cache_key_separates_databases_and_uses_the_connection_defaults():
    assert cache_key({}) == "localhost:5432/factoryflow"
    test_db = {"POSTGRES_HOST": "db", "POSTGRES_PORT": "5433", "POSTGRES_DB": "factoryflow_test"}
    assert cache_key(test_db) == "db:5433/factoryflow_test"
    assert cache_key({"POSTGRES_DB": "a"}) != cache_key({"POSTGRES_DB": "b"})


def test_cache_ttl_is_shorter_than_the_daily_schedule():
    # A cache longer than the freshness limit would hide a late load.
    assert timedelta(0) < MARTS_CACHE_TTL < MAX_DATA_AGE
