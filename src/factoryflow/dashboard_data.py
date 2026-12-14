"""Read-only data access for the Streamlit dashboard.

Rule enforced here: the dashboard reads the dbt marts and nothing else.
Every query lives in MART_QUERIES, every query targets the public_marts
schema, and load_mart refuses any name that is not in that list. A test
checks both properties, so a query on raw.* cannot slip in unnoticed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pandas as pd
import psycopg2.errors

MARTS_SCHEMA = "public_marts"

MART_QUERIES: dict[str, str] = {
    "mart_production_daily": f"""
        SELECT production_date, machine_id, machine_type, event_count, total_quantity,
               checked_count, fail_count, defect_rate, unit_inconsistency_count
        FROM {MARTS_SCHEMA}.mart_production_daily
        ORDER BY production_date, machine_id
    """,
    "mart_quality_summary": f"""
        SELECT product_code, total_checks, pass_count, fail_count, defect_rate
        FROM {MARTS_SCHEMA}.mart_quality_summary
        ORDER BY product_code
    """,
    "mart_machine_downtime": f"""
        SELECT machine_id, machine_name, machine_type, maintenance_event_count,
               total_downtime_hours, last_maintenance_end
        FROM {MARTS_SCHEMA}.mart_machine_downtime
        ORDER BY machine_id
    """,
    "mart_ingestion_health": f"""
        SELECT table_name, loaded_row_count, quarantined_row_count, rejection_rate,
               last_loaded_at, last_quarantined_at
        FROM {MARTS_SCHEMA}.mart_ingestion_health
        ORDER BY table_name
    """,
    "mart_quarantine_reasons": f"""
        SELECT table_name, reason, quarantined_row_count, last_quarantined_at
        FROM {MARTS_SCHEMA}.mart_quarantine_reasons
        ORDER BY quarantined_row_count DESC, table_name, reason
    """,
    "mart_defect_trend": f"""
        SELECT production_date, machine_count, checked_count, fail_count,
               defect_rate, defect_rate_7d
        FROM {MARTS_SCHEMA}.mart_defect_trend
        ORDER BY production_date
    """,
    "mart_anomaly_review": f"""
        SELECT production_date, machine_id, machine_type, total_quantity, baseline_mean,
               baseline_z_score, isolation_forest_score, defect_rate,
               unit_inconsistency_count, flagged_by
        FROM {MARTS_SCHEMA}.mart_anomaly_review
        ORDER BY production_date, machine_id
    """,
}

# The Airflow DAG runs @daily: a table not loaded for more than a day plus a
# two-hour margin has missed at least one run.
MAX_DATA_AGE = timedelta(hours=26)

# The marts change once a day (DAG @daily). The dashboard caches them for ten
# minutes: a reload or a click no longer re-reads the seven marts, and a new
# DAG run shows up at most ten minutes late. See ADR 0005.
MARTS_CACHE_TTL = timedelta(minutes=10)


class MartsNotBuiltError(RuntimeError):
    """Raised when a mart table does not exist yet (dbt build has not run)."""


def load_mart(conn, name: str) -> pd.DataFrame:
    """Return one mart as a DataFrame. Only names listed in MART_QUERIES are allowed."""
    if name not in MART_QUERIES:
        raise KeyError(f"{name!r} is not a mart the dashboard may read")
    with conn.cursor() as cur:
        try:
            cur.execute(MART_QUERIES[name])
        except psycopg2.errors.UndefinedTable as exc:
            conn.rollback()
            raise MartsNotBuiltError(f"{MARTS_SCHEMA}.{name} is missing: run dbt build") from exc
        columns = [col.name for col in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=columns)


def load_marts(conn) -> dict[str, pd.DataFrame]:
    """Read every mart listed in MART_QUERIES, in the same order, over one connection."""
    return {name: load_mart(conn, name) for name in MART_QUERIES}


def cache_key(env: dict[str, str]) -> str:
    """Identify the database the dashboard reads, so two databases never share a cache entry."""
    host = env.get("POSTGRES_HOST", "localhost")
    port = env.get("POSTGRES_PORT", "5432")
    return f"{host}:{port}/{env.get('POSTGRES_DB', 'factoryflow')}"


@dataclass(frozen=True)
class ProductionSummary:
    machine_count: int
    day_count: int
    first_day: date | None
    last_day: date | None
    event_count: int
    defect_rate: float | None


def summarize_production(daily: pd.DataFrame) -> ProductionSummary:
    """Headline figures for the top of the dashboard.

    The overall defect rate is total failures / total checks, not the mean of
    the daily rates (a day with 2 checks must not weigh as much as a day with
    200). It is None when no check exists at all, never 0.
    """
    if daily.empty:
        return ProductionSummary(0, 0, None, None, 0, None)
    checked = int(daily["checked_count"].sum())
    failed = int(daily["fail_count"].sum())
    return ProductionSummary(
        machine_count=int(daily["machine_id"].nunique()),
        day_count=int(daily["production_date"].nunique()),
        first_day=daily["production_date"].min(),
        last_day=daily["production_date"].max(),
        event_count=int(daily["event_count"].sum()),
        defect_rate=round(failed / checked, 4) if checked else None,
    )


def freshness_status(last_loaded_at, now: datetime, max_age: timedelta = MAX_DATA_AGE) -> str:
    """Label one table: "vide" (never loaded), "en retard" or "à jour".

    Both datetimes must carry a time zone: last_loaded_at comes from a
    TIMESTAMPTZ column, and comparing it with a naive "now" would be wrong.
    """
    if last_loaded_at is None or pd.isna(last_loaded_at):
        return "vide"
    return "en retard" if now - last_loaded_at > max_age else "à jour"


def add_freshness(health: pd.DataFrame, now: datetime) -> pd.DataFrame:
    """Return a copy of mart_ingestion_health with age_hours and freshness columns."""
    out = health.copy()
    out["age_hours"] = [
        None if pd.isna(ts) else round((now - ts).total_seconds() / 3600, 1)
        for ts in out["last_loaded_at"]
    ]
    out["freshness"] = [freshness_status(ts, now) for ts in out["last_loaded_at"]]
    return out


def defect_trend_series(trend: pd.DataFrame) -> pd.DataFrame:
    """Daily and 7-day defect rates in percent, indexed by day, ready to plot.

    PostgreSQL NUMERIC values arrive as Decimal objects: they are converted
    to floats here, and a null rate (no check that day) stays missing rather
    than becoming 0.
    """
    series = pd.DataFrame(
        {
            "Taux du jour (%)": pd.to_numeric(trend["defect_rate"]) * 100,
            "Taux sur 7 jours (%)": pd.to_numeric(trend["defect_rate_7d"]) * 100,
        }
    )
    series.index = pd.to_datetime(trend["production_date"])
    series.index.name = "Jour"
    return series


def flagged_for_review(review: pd.DataFrame) -> pd.DataFrame:
    """Machine-days flagged by at least one method, furthest from the baseline first.

    A missing z-score (baseline not computable) sorts last; IsolationForest
    flags keep their place in that order.
    """
    flagged = review[review["flagged_by"].notna()].copy()
    distance = pd.to_numeric(flagged["baseline_z_score"]).abs()
    order = distance.sort_values(ascending=False, na_position="last").index
    return flagged.loc[order].reset_index(drop=True)
