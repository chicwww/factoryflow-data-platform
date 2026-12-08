"""FactoryFlow daily batch pipeline.

Steps: detect or generate the day's raw data -> ingest into PostgreSQL ->
check raw source freshness -> dbt run -> dbt test -> score anomalies
(baseline + IsolationForest) -> check score freshness -> dbt build of the
anomaly review mart -> publish.

Why freshness checks inside the DAG: a run can be green while serving old
data if the ingestion silently received nothing. `dbt source freshness`
compares the newest ingested_at (scored_at for the scores) with the
thresholds declared in the dbt sources (warn 26 h, error 48 h) and fails
the task past the error threshold. Same two checks, same order as CI and
`make dbt-build`. These two tasks are not retried: waiting five minutes
does not make the data any fresher.

Why two dbt steps: mart_anomaly_review reads raw.anomaly_scores, which is
written by the scoring step, which itself reads mart_production_daily. The
first dbt steps therefore exclude stg_anomaly_scores and everything
downstream of it (a stale score would fail its test before it could be
refreshed); the second step builds and tests that part once the scores are
up to date.

Status note (kept honest on purpose): score_anomalies now runs the real
Phase 5 scoring (see src/factoryflow/scoring.py) and writes to
raw.anomaly_scores. publish_results is still a placeholder until Phase 6
(dashboard) lands.

Requires Airflow 3 (imports from airflow.sdk and the standard provider, the
paths recommended since Airflow 3.0; the old airflow.operators.* paths only
work through a deprecation shim). Version tested: see requirements-airflow.txt.
"""

from __future__ import annotations

import hashlib
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

logger = logging.getLogger("factoryflow.airflow")

# dbt selector: the staging view of raw.anomaly_scores and every model and
# test downstream of it (the trailing + is dbt's descendant operator).
ANOMALY_MODELS = "stg_anomaly_scores+"
DBT_DIR = PROJECT_ROOT / "dbt"
DBT_VENV = PROJECT_ROOT / ".venv-dbt"

default_args = {
    "owner": "factoryflow",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=15),
}


def generate_or_detect_file(ds: str, **_context) -> str:
    """Use an already-arrived file if present, otherwise generate one.

    In a real factory this task would poll a drop folder / SFTP / object
    store. Here we simulate that: each run date gets its own deterministic
    synthetic batch (seeded from the date), written under data/raw/{ds}/,
    so re-running the same date always produces the same file.
    """
    from factoryflow.generator import generate_dataset, write_dataset_to_csv

    data_dir = PROJECT_ROOT / "data" / "raw" / ds
    marker = data_dir / "production_events.csv"

    if marker.exists():
        logger.info("File already present for %s, skipping generation", ds)
        return str(data_dir)

    seed = int(hashlib.sha256(ds.encode()).hexdigest(), 16) % (2**31)
    dataset = generate_dataset(
        seed=seed,
        days=1,
        n_machines=5,
        events_per_day_per_machine=20,
        start_date=datetime.strptime(ds, "%Y-%m-%d"),
        id_prefix=f"{ds}-",
    )
    write_dataset_to_csv(dataset, data_dir)
    logger.info("Generated new batch for %s (seed=%s) at %s", ds, seed, data_dir)
    return str(data_dir)


def ingest_to_postgres(ds: str, **context) -> dict:
    from factoryflow.ingest import apply_schema, get_connection, ingest_dataset

    data_dir = Path(context["ti"].xcom_pull(task_ids="generate_or_detect_file"))
    conn = get_connection()
    try:
        apply_schema(conn)
        results = ingest_dataset(conn, data_dir, source_file=f"airflow/{ds}")
        logger.info("Ingestion results for %s: %s", ds, results)
        return results
    finally:
        conn.close()


def score_anomalies(**_context) -> dict:
    from factoryflow.ingest import apply_schema, get_connection
    from factoryflow.scoring import score_anomalies as run_scoring

    conn = get_connection()
    try:
        apply_schema(conn)
        summary = run_scoring(conn)
        logger.info("score_anomalies_finished %s", summary)
        return summary
    finally:
        conn.close()


def dbt_task(task_id: str, dbt_args: str, **kwargs) -> BashOperator:
    """BashOperator running one dbt command from the project's dbt folder.

    Activates .venv-dbt when it exists (dbt and Airflow pin conflicting
    dependencies, so they can live in separate virtual environments).
    """
    return BashOperator(
        task_id=task_id,
        bash_command=(
            "if [ -f {{ params.dbt_venv }}/bin/activate ]; then "
            "source {{ params.dbt_venv }}/bin/activate; fi && "
            "cd {{ params.dbt_dir }} && "
            "DBT_PROFILES_DIR={{ params.dbt_dir }} dbt {{ params.dbt_args }}"
        ),
        params={"dbt_dir": str(DBT_DIR), "dbt_venv": str(DBT_VENV), "dbt_args": dbt_args},
        **kwargs,
    )


def publish_results(**_context) -> None:
    logger.info(
        "publish_results: placeholder task. The Streamlit dashboard (Phase 6) will "
        "read from the dbt marts built by this DAG. Nothing published yet."
    )


with DAG(
    dag_id="factoryflow_pipeline",
    description="Detect/generate data, ingest, transform with dbt, score, publish.",
    default_args=default_args,
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["factoryflow"],
) as dag:
    generate_or_detect = PythonOperator(
        task_id="generate_or_detect_file",
        python_callable=generate_or_detect_file,
        op_kwargs={"ds": "{{ ds }}"},
    )

    ingest = PythonOperator(
        task_id="ingest_to_postgres",
        python_callable=ingest_to_postgres,
        op_kwargs={"ds": "{{ ds }}"},
    )

    check_raw_freshness = dbt_task(
        "check_raw_freshness",
        "source freshness --select source:raw --exclude source:raw.anomaly_scores",
        retries=0,
    )
    dbt_run = dbt_task("dbt_run", f"run --exclude {ANOMALY_MODELS}")
    dbt_test = dbt_task("dbt_test", f"test --exclude {ANOMALY_MODELS}")
    check_scores_freshness = dbt_task(
        "check_scores_freshness",
        "source freshness --select source:raw.anomaly_scores",
        retries=0,
    )
    dbt_build_anomaly_review = dbt_task(
        "dbt_build_anomaly_review", f"build --select {ANOMALY_MODELS}"
    )

    score = PythonOperator(task_id="score_anomalies", python_callable=score_anomalies)
    publish = PythonOperator(task_id="publish_results", python_callable=publish_results)

    (
        generate_or_detect
        >> ingest
        >> check_raw_freshness
        >> dbt_run
        >> dbt_test
        >> score
        >> check_scores_freshness
        >> dbt_build_anomaly_review
        >> publish
    )
