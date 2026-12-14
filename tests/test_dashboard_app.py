"""Runs the Streamlit dashboard headlessly with Streamlit's AppTest.

Three situations: database unreachable, marts not built, marts built.
The last one needs `dbt build` against factoryflow_test (done in the CI
`dbt` job) and is skipped otherwise.
"""

import os
import sys
from pathlib import Path

import psycopg2
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import factoryflow.ingest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")
DB_ENV = {
    "POSTGRES_HOST": os.environ.get("POSTGRES_HOST", "localhost"),
    "POSTGRES_PORT": os.environ.get("POSTGRES_PORT", "5432"),
    "POSTGRES_USER": os.environ.get("POSTGRES_USER", "factoryflow"),
    "POSTGRES_PASSWORD": os.environ.get("POSTGRES_PASSWORD", "change_me_locally"),
    "POSTGRES_DB": "factoryflow_test",
}


def _marts_built() -> bool:
    try:
        conn = psycopg2.connect(
            host=DB_ENV["POSTGRES_HOST"],
            port=DB_ENV["POSTGRES_PORT"],
            user=DB_ENV["POSTGRES_USER"],
            password=DB_ENV["POSTGRES_PASSWORD"],
            dbname=DB_ENV["POSTGRES_DB"],
        )
    except psycopg2.OperationalError:
        return False
    with conn, conn.cursor() as cur:
        cur.execute("SELECT to_regclass('public_marts.mart_production_daily') IS NOT NULL")
        built = cur.fetchone()[0]
    conn.close()
    return built


def _run_app(monkeypatch, **env) -> AppTest:
    for key, value in {**DB_ENV, **env}.items():
        monkeypatch.setenv(key, value)
    return AppTest.from_file(APP, default_timeout=30).run()


def test_dashboard_shows_an_error_when_postgres_is_unreachable(monkeypatch):
    at = _run_app(monkeypatch, POSTGRES_PORT="1")  # nothing listens on port 1
    assert not at.exception
    assert "injoignable" in at.error[0].value
    assert len(at.dataframe) == 0


def test_dashboard_asks_for_dbt_build_when_the_marts_are_missing(monkeypatch):
    # The default "postgres" database exists on every server and has no marts.
    at = _run_app(monkeypatch, POSTGRES_DB="postgres")
    assert not at.exception
    assert "make dbt-build" in at.warning[0].value
    assert len(at.dataframe) == 0


def test_dashboard_shows_the_marts_when_they_are_built(monkeypatch):
    if not _marts_built():
        pytest.skip("run `make dbt-build` against factoryflow_test to build the marts first")
    at = _run_app(monkeypatch)
    assert not at.exception
    assert not at.error and not at.warning
    assert [m.label for m in at.metric][:2] == ["Machines", "Événements de production"]
    assert int(at.metric[0].value) > 0
    assert len(at.dataframe) == 6  # 5 marts shown as tables + the flagged machine-days
    labels = [m.label for m in at.metric]
    assert "Lignes en quarantaine" in labels
    # The sample data contains rows built to be rejected (see ingest.py).
    assert int(at.metric[labels.index("Lignes en quarantaine")].value) > 0
    # make dbt-build and the CI dbt job score the anomalies before this test.
    assert "Journées-machines signalées" in labels


def _count_connections(monkeypatch) -> list[int]:
    """Replace get_connection by a wrapper that records each call, after emptying the cache."""
    calls: list[int] = []
    real = factoryflow.ingest.get_connection

    def counting():
        calls.append(1)
        return real()

    monkeypatch.setattr(factoryflow.ingest, "get_connection", counting)
    st.cache_data.clear()
    return calls


def test_dashboard_reads_the_marts_once_then_serves_them_from_the_cache(monkeypatch):
    if not _marts_built():
        pytest.skip("run `make dbt-build` against factoryflow_test to build the marts first")
    calls = _count_connections(monkeypatch)
    first = _run_app(monkeypatch)
    second = first.run()  # a rerun, as when the user clicks or reloads
    assert not second.exception and not second.error
    assert len(calls) == 1
    assert [m.value for m in second.metric] == [m.value for m in first.metric]


def test_dashboard_does_not_cache_a_failed_read(monkeypatch):
    calls = _count_connections(monkeypatch)
    at = _run_app(monkeypatch, POSTGRES_PORT="1")
    at.run()
    assert "injoignable" in at.error[0].value
    assert len(calls) == 2  # the second run tried again instead of reusing the failure
