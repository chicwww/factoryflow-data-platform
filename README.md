# FactoryFlow Data Platform

A portfolio project demonstrating an industrial batch data platform: synthetic
data generation, idempotent ingestion, dbt transformations, data quality
checks, anomaly detection, orchestration, and a monitoring dashboard.

> Status: Phase 1 complete (synthetic generator + reproducibility tests). Ingestion, dbt, Airflow, anomaly detection, and dashboard land in later phases.
> No part of this project is described as "production-ready"; see [Limitations](#limitations).
> > Status: Phase 2 complete (synthetic generator + idempotent PostgreSQL ingestion with quarantine).

## Context

Factories generate daily files describing production, quality checks, machine
status, and maintenance. Real-world files are messy: duplicates, nulls,
inconsistent units, invalid timestamps, late-arriving data. This project
simulates that environment with synthetic data only, and builds the platform
needed to turn messy inputs into trustworthy indicators.

## Problem

How do you build a batch pipeline that stays correct under duplicate reruns,
late data, and partial failures — and that surfaces anomalies without
overstating what a model actually knows?

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full diagram and
trade-off table.
The technical choices and their trade-offs are recorded as ADRs in
[`docs/decisions/`](docs/decisions/README.md) (PostgreSQL, anomaly
baseline, Airflow, Streamlit).

## Technologies

Python, PostgreSQL, dbt Core (dbt-postgres), Apache Airflow, scikit-learn
(IsolationForest), Streamlit, pytest, Ruff, GitHub Actions, Docker Compose.

Exact pinned versions will appear here once verified against official
documentation, phase by phase.

## Data model

- `machines`
- `production_events`
- `quality_checks`
- `maintenance_events`
- `anomaly_scores`

See [`docs/architecture.md`](docs/architecture.md) for details, and
[`docs/data-dictionary.md`](docs/data-dictionary.md) for every column of the
dbt sources and models (type and meaning), generated from the dbt artifacts
with `make data-dictionary` and checked in CI.

## Run the demo in one command

Requirements: Docker (with Compose v2), Python 3.12 or later, `make`.

```bash
git clone https://github.com/chicwww/factoryflow-data-platform.git
cd factoryflow-data-platform
make demo
```

`make demo` starts PostgreSQL 16 with `docker compose up --wait`, waits
until the project's credentials are accepted
(`scripts/wait_for_postgres.py`), installs the Python dependencies in
`.venv` if `requirements.txt` changed, then runs the same steps as the CI:
ingestion of the sample data, source freshness, `dbt build` (models, tests
and contracts), anomaly scoring, freshness of the scores, rebuild of the
anomaly mart. Running it twice is safe: ingestion is idempotent and the
dependencies are not reinstalled. Default credentials come from
`docker-compose.yml` (local use only); override them with the `POSTGRES_*`
environment variables. Already running PostgreSQL yourself? Use
`make demo NO_DOCKER=1`.

## Other commands

```bash
make dashboard                      # Streamlit dashboard on http://localhost:8501 (after make demo)
make test                           # run the test suite
make coverage                       # same suite with branch coverage of src/factoryflow (fails under 92 %)
make lint                           # Ruff checks
make airflow-test                   # install Airflow 3.4.0 in .venv-airflow and test the DAG
make data-dictionary                # regenerate docs/data-dictionary.md
make measure                        # rerun the pipeline and print measured durations and volumes
make stop                           # stop PostgreSQL
python scripts/generate_sample_data.py   # (re)generate data/sample/*.csv, seed=42
```

## Tests

Run with `make test`. Measured on 2026-12-11: 71 tests, 68 passed and 3
skipped outside CI (the Airflow DAG test needs its own environment, two
tests need the marts built in the test database), 0 failure. dbt adds 78
data tests on the marts (`make dbt-build`).

Coverage (`make coverage`, pytest-cov, lines and branches of
`src/factoryflow`): 94.7 % measured locally on 2026-12-11. The CI `tests`
job fails under 92 % and adds the coverage table to the run summary.
`scoring.py` is the least covered module (73.8 %) because its database
path is tested in the `dbt` job, which does not measure coverage.

## Results

Measured with `make measure` on the synthetic sample (seed 42, 3 days,
5 machines); details, CI figures and limits in
[docs/results.md](docs/results.md):

- Full pipeline (ingestion, freshness checks, two dbt builds, scoring):
  about 13 to 14 s, locally and in CI. About 10 s of it is dbt start-up,
  the data work itself takes well under a second at this volume.
- Volumes: 305 production events in the file, 290 loaded, 5 duplicates
  skipped, 10 quarantined; 259 quality checks, 250 loaded, 9 quarantined.
- A rerun on the same database changes no row count (idempotent ingestion).

## Screenshots

Dashboard skeleton (synthetic sample data, `make dashboard` after `make dbt-build`):

![FactoryFlow dashboard skeleton](docs/img/dashboard-squelette.png)

More screenshots will follow as the dashboard gains charts (Phase 6) and in
the final documentation pass (Phase 7).

## Limitations

- Portfolio project: all data is synthetic or public.
- Nothing in this repository is production-ready; this README will always
  name current gaps explicitly rather than implying completeness.
- Anomaly detection is illustrative and not validated against real incidents.

## Next steps

See [`docs/backlog.md`](docs/backlog.md) for the full phase-by-phase plan.
Immediate next step: Phase 2 — idempotent ingestion of the generated data
into PostgreSQL, with a quarantine table for rejected rows.

## License

MIT — see [LICENSE](LICENSE).
