"""FactoryFlow monitoring dashboard (skeleton).

Reads only the dbt marts, through factoryflow.dashboard_data. Run with:
    make dashboard
Portfolio project on synthetic data: the figures describe the generated
sample, not a real factory.
"""

import sys
from pathlib import Path

import psycopg2
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.dashboard_data import (  # noqa: E402
    MART_QUERIES,
    MartsNotBuiltError,
    load_mart,
    summarize_production,
)
from factoryflow.ingest import get_connection  # noqa: E402

st.set_page_config(page_title="FactoryFlow", layout="wide")
st.title("FactoryFlow — suivi de production")
st.caption(
    "Projet de portfolio. Données synthétiques générées par le dépôt, lues dans les marts dbt."
)

try:
    conn = get_connection()
except psycopg2.OperationalError:
    st.error("PostgreSQL est injoignable. Lancez `make start` puis rechargez la page.")
    st.stop()

try:
    marts = {name: load_mart(conn, name) for name in MART_QUERIES}
except MartsNotBuiltError:
    st.warning("Les marts ne sont pas encore construits. Lancez `make dbt-build`.")
    st.stop()
finally:
    conn.close()

summary = summarize_production(marts["mart_production_daily"])
kpis = st.columns(4)
kpis[0].metric("Machines", summary.machine_count)
kpis[1].metric("Événements de production", summary.event_count)
kpis[2].metric(
    "Taux de défauts global",
    "n/d" if summary.defect_rate is None else f"{summary.defect_rate:.1%}",
)
kpis[3].metric("Jours couverts", summary.day_count)
st.caption(f"Période des marts : du {summary.first_day} au {summary.last_day}.")

st.subheader("Production par machine et par jour")
st.dataframe(marts["mart_production_daily"], hide_index=True)
st.subheader("Qualité par produit")
st.dataframe(marts["mart_quality_summary"], hide_index=True)
st.subheader("Arrêts de maintenance par machine")
st.dataframe(marts["mart_machine_downtime"], hide_index=True)
