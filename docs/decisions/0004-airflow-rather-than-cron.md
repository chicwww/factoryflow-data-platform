# ADR 0004: Airflow rather than cron for the daily pipeline

## Status
Accepted (records a choice made in Phase 4; written down on 2026-12-12)

## Context
The pipeline runs once per simulated day and has nine ordered steps:
detect or generate the day's file, ingest it, check raw freshness,
`dbt run`, `dbt test`, score anomalies, check score freshness, build the
anomaly review mart, publish (see `airflow/dags/factoryflow_pipeline.py`).
A step must not start when the previous one failed, a transient failure
(database briefly unreachable) should be retried, and it must be possible
to re-run one given day without touching the others.

## Options considered
1. **cron + a shell script**: one crontab line calling `make dbt-build`
   every day. No extra service, nothing to install.
2. **Apache Airflow 3** (chosen): a DAG with one task per step, scheduled
   `@daily`.
3. **Only `make` targets, run by hand**: kept for local use and CI
   (`make demo`), but it is not a scheduler.

## Decision
Orchestrate the daily run with an Airflow 3 DAG (`factoryflow_pipeline`),
and keep `make demo` / `make dbt-build` as the scheduler-free way to run
the same steps in the same order.

## Reasons
- **Dependencies are explicit**: the nine tasks are chained with `>>`, so a
  failed `dbt_test` stops `score_anomalies` and everything after it. With
  cron, the script itself must stop on the first error (`set -e`), and
  nothing shows which step failed without reading the logs.
- **Retries per task, not per script**: `default_args` sets `retries=2`
  with a 5-minute delay and a 15-minute `execution_timeout`. The two
  freshness checks override it with `retries=0`, because waiting does not
  make the data fresher. cron has no retry: a failed run waits for the next
  day.
- **One run per day, re-playable**: every DAG run has a data interval and
  a logical date (`{{ ds }}`); the generation task seeds the synthetic
  batch from that date and writes it under `data/raw/{ds}/`, and the raw
  inserts are idempotent (ADR 0002). Re-running or backfilling a past date
  therefore rebuilds that day only. A cron job only knows "now".
- **Missed days are a visible choice**: the DAG sets `catchup=False`
  (also the Airflow 3 default), so missed dates are not run automatically;
  they can be run on purpose with a backfill (`airflow backfill create`
  from the CLI, or from the UI). The cron daemon does not run jobs missed
  while the machine was off; that is what anacron is for.
- **Status and logs per task** in the Airflow UI, instead of output mailed
  to the crontab owner (`MAILTO`) or written to syslog.
- **Portfolio relevance**: the project is meant to show orchestration
  concepts (DAG, retries, backfill, idempotence), and the later
  `cloud-iac-data-platform` project of this portfolio plans to reuse Airflow.

## Consequences
- Airflow is heavy for nine tasks a day: it needs its own virtual
  environment (`.venv-airflow`), installed with the official constraints
  file, because Airflow pins other versions of `psycopg2-binary` and
  scikit-learn than `requirements.txt` (see `requirements-airflow.txt`).
  dbt runs from `.venv-dbt` when it exists, for the same reason.
- To keep the project runnable in one command without Airflow, `make demo`
  runs the same steps in the same order, and the CI runs both: the `demo`
  job (the pipeline) and the `airflow` job (the DAG loads under Airflow
  3.4.0, with the expected task order and retry settings,
  `tests/test_airflow_dag.py`).
- The CI does not start an Airflow scheduler: a full scheduled run inside
  Airflow is not tested automatically. To confirm by running
  `airflow standalone` locally.
- `publish_results` is still a placeholder: the dashboard reads the marts
  directly (ADR 0005), so the last task only logs a message.
- No measurement compares Airflow and cron (overhead, reliability). The
  reasons above are about guarantees and visibility, not speed.

## Sources
Read on 2026-12-12. The project pins Airflow 3.4.0; the stable docs were at
3.4.1 at the time of reading.
- [Airflow documentation, Dag Runs (catchup, data interval, logical date)](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
- [Airflow documentation, Backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html)
- [Airflow documentation, Dags (task dependencies, default_args)](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html)
- [Airflow documentation, Installation from PyPI (constraints file)](https://airflow.apache.org/docs/stable/installation/installing-from-pypi.html)
- [cron(8), Linux manual page (output by mail, anacron)](https://man7.org/linux/man-pages/man8/cron.8.html)
