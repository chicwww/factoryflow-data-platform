"""FactoryFlow monitoring dashboard (skeleton).

Reads only the dbt marts, through factoryflow.dashboard_data. Run with:
    make dashboard
Portfolio project on synthetic data: the figures describe the generated
sample, not a real factory.
"""

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import psycopg2
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.dashboard_data import (  # noqa: E402
    MARTS_CACHE_TTL,
    MAX_DATA_AGE,
    MartsNotBuiltError,
    add_freshness,
    cache_key,
    defect_trend_series,
    flagged_for_review,
    load_marts,
    summarize_production,
)
from factoryflow.ingest import get_connection  # noqa: E402

st.set_page_config(page_title="FactoryFlow", layout="wide")
st.title("FactoryFlow — suivi de production")
st.caption(
    "Projet de portfolio. Données synthétiques générées par le dépôt, lues dans les marts dbt."
)


@st.cache_data(ttl=MARTS_CACHE_TTL, show_spinner="Lecture des marts…")
def read_marts(database: str) -> dict[str, pd.DataFrame]:
    """Read the marts at most once per MARTS_CACHE_TTL; `database` only keys the cache."""
    conn = get_connection()
    try:
        return load_marts(conn)
    finally:
        conn.close()


try:
    marts = read_marts(cache_key(os.environ))
except psycopg2.OperationalError:
    st.error("PostgreSQL est injoignable. Lancez `make start` puis rechargez la page.")
    st.stop()
except MartsNotBuiltError:
    st.warning("Les marts ne sont pas encore construits. Lancez `make dbt-build`.")
    st.stop()

minutes = MARTS_CACHE_TTL.total_seconds() / 60
st.caption(f"Marts relus au plus toutes les {minutes:.0f} minutes (cache du tableau de bord).")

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

st.subheader("Taux de défauts : tendance")
trend = marts["mart_defect_trend"]
st.line_chart(defect_trend_series(trend))
st.caption(
    "Taux pondérés par le nombre de contrôles (défauts / contrôles). "
    f"{len(trend)} jour(s) de données : tant qu'il y en a moins de 7, "
    "le taux sur 7 jours couvre seulement les jours disponibles."
)

st.subheader("Anomalies à examiner")
review = marts["mart_anomaly_review"]
if review.empty:
    st.info("Aucun score d'anomalie : lancez `make dbt-build`, qui note puis reconstruit ce mart.")
else:
    flagged = flagged_for_review(review)
    st.metric("Journées-machines signalées", f"{len(flagged)} sur {len(review)}")
    st.dataframe(flagged, hide_index=True)
    st.caption(
        "Candidats à vérifier, pas des pannes confirmées. Avec peu de jours par machine, "
        "la moyenne de référence est instable et le z-score peut être très élevé "
        "(voir ADR 0003)."
    )

st.subheader("Production par machine et par jour")
st.dataframe(marts["mart_production_daily"], hide_index=True)
st.subheader("Qualité par produit")
st.dataframe(marts["mart_quality_summary"], hide_index=True)
st.subheader("Arrêts de maintenance par machine")
st.dataframe(marts["mart_machine_downtime"], hide_index=True)

st.subheader("Fraîcheur, volumes et rejets de l'ingestion")
health = add_freshness(marts["mart_ingestion_health"], datetime.now(UTC))
late = health.loc[health["freshness"] != "à jour", "table_name"].tolist()
if late:
    max_hours = MAX_DATA_AGE.total_seconds() / 3600
    st.warning(
        f"Tables vides ou non chargées depuis plus de {max_hours:.0f} h : " + ", ".join(late)
    )
volumes = st.columns(2)
volumes[0].metric("Lignes chargées", int(health["loaded_row_count"].sum()))
volumes[1].metric("Lignes en quarantaine", int(health["quarantined_row_count"].sum()))
st.dataframe(health, hide_index=True)
st.caption("Rejets par motif (les lignes écartées comme doublons ne sont pas stockées).")
st.dataframe(marts["mart_quarantine_reasons"], hide_index=True)
