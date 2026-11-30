"""Tests de chargement du DAG Airflow (aucune base Airflow ni PostgreSQL requis).

Ignorés si Airflow n'est pas installé : le job CI « airflow » installe
requirements-airflow.txt avec le fichier de contraintes officiel.
"""

from __future__ import annotations

import warnings
from datetime import timedelta
from pathlib import Path

import pytest

# On vise un sous-module réel : le dossier airflow/ du dépôt est importable
# comme paquet d'espace de noms, donc importorskip("airflow") ne sauterait pas.
DagBag = pytest.importorskip("airflow.dag_processing.dagbag").DagBag

DAG_FOLDER = Path(__file__).resolve().parents[1] / "airflow" / "dags"
DAG_ID = "factoryflow_pipeline"
EXPECTED_ORDER = [
    "generate_or_detect_file",
    "ingest_to_postgres",
    "dbt_run",
    "dbt_test",
    "score_anomalies",
    "publish_results",
]


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=str(DAG_FOLDER))


def test_dag_folder_has_no_import_errors(dagbag):
    assert dagbag.import_errors == {}
    assert list(dagbag.dags) == [DAG_ID]


def test_dag_file_raises_no_deprecation_warning():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        DagBag(dag_folder=str(DAG_FOLDER))
    ours = [w for w in caught if "factoryflow_pipeline" in str(w.filename)]
    assert ours == [], [str(w.message) for w in ours]


def test_tasks_form_the_expected_linear_chain(dagbag):
    dag = dagbag.dags[DAG_ID]  # get_dag() interrogerait la base Airflow
    assert sorted(dag.task_ids) == sorted(EXPECTED_ORDER)
    for upstream, downstream in zip(EXPECTED_ORDER, EXPECTED_ORDER[1:]):
        assert dag.get_task(upstream).downstream_task_ids == {downstream}
    assert dag.get_task(EXPECTED_ORDER[-1]).downstream_task_ids == set()


def test_schedule_and_resilience_settings(dagbag):
    dag = dagbag.dags[DAG_ID]  # get_dag() interrogerait la base Airflow
    assert dag.catchup is False
    for task in dag.tasks:
        assert task.retries == 2
        assert task.retry_delay == timedelta(minutes=5)
        assert task.execution_timeout == timedelta(minutes=15)
