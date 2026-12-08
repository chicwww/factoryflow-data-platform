"""Tests de chargement du DAG Airflow (aucune base Airflow ni PostgreSQL requis).

Ignorés si Airflow n'est pas installé : le job CI « airflow » installe
requirements-airflow.txt avec le fichier de contraintes officiel.
"""

from __future__ import annotations

import csv
import importlib.util
import warnings
from datetime import timedelta
from pathlib import Path

import pytest

# On vise un sous-module réel : le dossier airflow/ du dépôt est importable
# comme paquet d'espace de noms, donc importorskip("airflow") ne sauterait pas.
DagBag = pytest.importorskip("airflow.dag_processing.dagbag").DagBag

DAG_FOLDER = Path(__file__).resolve().parents[1] / "airflow" / "dags"
DAG_ID = "factoryflow_pipeline"
FRESHNESS_TASKS = {"check_raw_freshness", "check_scores_freshness"}
EXPECTED_ORDER = [
    "generate_or_detect_file",
    "ingest_to_postgres",
    "check_raw_freshness",
    "dbt_run",
    "dbt_test",
    "score_anomalies",
    "check_scores_freshness",
    "dbt_build_anomaly_review",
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


def test_anomaly_models_are_built_only_after_scoring(dagbag):
    dag = dagbag.dags[DAG_ID]
    assert dag.get_task("dbt_run").params["dbt_args"] == "run --exclude stg_anomaly_scores+"
    assert dag.get_task("dbt_test").params["dbt_args"] == "test --exclude stg_anomaly_scores+"
    rebuild = dag.get_task("dbt_build_anomaly_review")
    assert rebuild.params["dbt_args"] == "build --select stg_anomaly_scores+"
    for task_id in ("dbt_run", "dbt_test", "dbt_build_anomaly_review"):
        assert "dbt {{ params.dbt_args }}" in dag.get_task(task_id).bash_command


def test_freshness_is_checked_like_in_ci(dagbag):
    """Mêmes sélecteurs que la CI et make dbt-build : tables brutes après
    l'ingestion, scores d'anomalies après la notation."""
    dag = dagbag.dags[DAG_ID]
    raw = dag.get_task("check_raw_freshness").params["dbt_args"]
    scores = dag.get_task("check_scores_freshness").params["dbt_args"]
    assert raw == "source freshness --select source:raw --exclude source:raw.anomaly_scores"
    assert scores == "source freshness --select source:raw.anomaly_scores"
    makefile = (DAG_FOLDER.parents[1] / "Makefile").read_text()
    assert "--select source:raw --exclude source:raw.anomaly_scores" in makefile
    assert "--select source:raw.anomaly_scores" in makefile


def test_schedule_and_resilience_settings(dagbag):
    dag = dagbag.dags[DAG_ID]  # get_dag() interrogerait la base Airflow
    assert dag.catchup is False
    for task in dag.tasks:
        # Relancer un contrôle de fraîcheur cinq minutes plus tard ne rend
        # pas les données plus récentes : ces deux tâches ne sont pas relancées.
        expected_retries = 0 if task.task_id in FRESHNESS_TASKS else 2
        assert task.retries == expected_retries, task.task_id
        assert task.retry_delay == timedelta(minutes=5)
        assert task.execution_timeout == timedelta(minutes=15)


def _load_dag_module():
    spec = importlib.util.spec_from_file_location("ff_dag", DAG_FOLDER / f"{DAG_ID}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generated_batch_is_dated_with_the_run_date(tmp_path, monkeypatch):
    """Chaque exécution doit produire des événements datés du jour {{ ds }}.

    Le générateur vieillit volontairement environ 3 % des horodatages en
    l'an 1900 (défaut de qualité simulé) : ils sont exclus de la vérification.
    """
    module = _load_dag_module()
    monkeypatch.setattr(module, "PROJECT_ROOT", tmp_path)

    data_dir = module.generate_or_detect_file(ds="2026-02-03")

    with open(Path(data_dir) / "production_events.csv", newline="") as f:
        dates = {row["timestamp"][:10] for row in csv.DictReader(f)}
    assert {d for d in dates if not d.startswith("1900")} == {"2026-02-03"}
