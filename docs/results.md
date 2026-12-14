# Measured results

Numbers below are from actual runs, not estimates.

## Test suite (2026-12-14)

After adding the dashboard cache tests, commit 50afc94, Python 3.13.18,
PostgreSQL 16.15, marts built in `factoryflow_test` with `make dbt-build`
before the run: `pytest --cov` gives 133 tests, 131 passed, 2 skipped, 0
failure. Skipped: the Airflow DAG test (no Airflow in this environment)
and one scoring test that only runs on a database without marts. Branch
coverage of `src/factoryflow`: 97.1 %. The pipeline was not re-timed.

## Latest rerun (2026-12-13)

Same command as below, `python scripts/measure_pipeline.py --reset
--pytest`, on an emptied database. Environment: commit 205311d, Python
3.13.18, PostgreSQL 16.15 (Ubuntu package, not Docker), Linux x86_64.

| Step | Seconds |
|---|---|
| ingest_sample_data | 0.2 |
| freshness raw | 4.1 |
| dbt build | 6.2 |
| score_anomalies | 0.1 |
| freshness scores | 2.6 |
| dbt build scores+ | 2.8 |
| **Total** | **16.0** |

dbt: 17 models built, 78 data tests passed, 0 warning, 0 error. Row counts
identical to the 2026-12-09 table below (290 production events, 250
quality checks, 19 quarantined rows, 15 anomaly scores, 7 marts).

pytest: 89 tests, 86 passed, 3 skipped, 0 failure (the suite grew by the
ADR tests added on 2026-12-12). Coverage of `src/factoryflow` with
`pytest --cov` (lines and branches): 94.7 %, `scoring.py` 73.8 %.

Same day, after adding `tests/test_readme.py` (39 tests that check the
README against the repository and this file): 128 tests, 125 passed, 3
skipped, 0 failure; coverage unchanged at 94.7 % (the new tests read
Markdown files only).

The total is 2 s slower than on 2026-12-09 (14.0 s), mostly in the first
`dbt source freshness` (4.1 s against 2.6 s). During this run dbt tried
four times to send its anonymous usage statistics to a host that the
session's network refuses, which may explain part of the gap; this was
not measured separately. Still one run, so no spread.

## Current reproducible measures (2026-12-09)

These figures replace the older counts below when they disagree. Anyone can
reproduce them with one command once PostgreSQL is running:

```bash
make measure            # rerun the pipeline, print durations, dbt nodes, volumes, pytest
python scripts/measure_pipeline.py --reset --pytest   # same, on an emptied database
```

`scripts/measure_pipeline.py` runs the six steps of `make dbt-build` in
order and times each one (wall clock). dbt node counts come from
`dbt/target/run_results.json`, read after each of the two `dbt build`
calls, because the second call rewrites that file (observed locally: it
then holds only the 8 nodes of `stg_anomaly_scores+`). pytest totals come
from a JUnit XML report (`--junit-xml`). The CI `demo` job runs the same
script after `make demo` and writes the tables to the job summary of each
run.

### Local runs

Environment: commit 170deff, Python 3.13.18, PostgreSQL 16.15 (Ubuntu
package, not Docker), Linux x86_64, 2 CPUs, `data/sample` (seed 42).

| Step | Run 1, empty database (s) | Run 2, rerun (s) |
|---|---|---|
| ingest_sample_data | 0.2 | 0.1 |
| freshness raw | 2.6 | 2.6 |
| dbt build | 5.4 | 5.0 |
| score_anomalies | 0.1 | 0.1 |
| freshness scores | 2.6 | 2.4 |
| dbt build scores+ | 3.1 | 2.7 |
| **Total** | **14.0** | **12.9** |

dbt nodes, both builds added together, identical in both runs: 17 models
built (`success`), 78 data tests passed (`pass`), 0 warning, 0 error. The
second build only rebuilds `stg_anomaly_scores` and `mart_anomaly_review`
and their 6 tests, so they are counted twice.

Row counts after each run (identical in run 1 and run 2, so the rerun adds
nothing: ingestion is idempotent and the marts are rebuilt, not appended):

| Table | Rows |
|---|---|
| raw.machines | 5 |
| raw.production_events | 290 |
| raw.quality_checks | 250 |
| raw.maintenance_events | 5 |
| raw.quarantine | 19 |
| raw.anomaly_scores | 15 |
| public_marts.mart_anomaly_review | 15 |
| public_marts.mart_defect_trend | 3 |
| public_marts.mart_ingestion_health | 4 |
| public_marts.mart_machine_downtime | 5 |
| public_marts.mart_production_daily | 15 |
| public_marts.mart_quality_summary | 4 |
| public_marts.mart_quarantine_reasons | 3 |

Reconciliation with the source files: `production_events.csv` has 305
rows = 290 inserted + 5 resent duplicates skipped + 10 quarantined (9
corrupted timestamps, 1 quantity <= 0). `quality_checks.csv` has 259 rows
= 250 inserted + 9 quarantined (unknown `production_event_id`). The Phase 2
table further down was measured on an earlier version of the sample, before
it was regenerated on 2026-11-27 and before the quantity rule existed,
which is why its counts differ.

pytest (full suite, run 1 and run 2): 65 tests, 62 passed, 3 skipped, 0
failure. The 3 skips are expected outside CI: the Airflow DAG test needs
the separate Airflow environment, and two tests need the marts built in the
`factoryflow_test` database.

### Where the time goes

About 10 of the 13 seconds are dbt start-up, not data work. Measured on
the same machine: `dbt parse` alone takes 2.3 to 2.4 s (three runs), and
`run_results.json` reports `elapsed_time` = 2.6 s for a full `dbt build`
whose wall clock is about 5 s. The pipeline calls dbt four times. Ingestion
and scoring take 0.1 to 0.2 s each at this volume (about 600 rows). These
numbers say nothing about larger volumes: the sample is small on purpose,
and scaling is the subject of the Spark project planned next.

### CI run

CI run no. 24 (commit 170deff, GitHub-hosted `ubuntu-latest`, Python
3.12.16, PostgreSQL 16.16 in Docker), `demo` job, third run on the same
database after two `make demo`: total 14.0 s (ingest 0.2, freshness raw
2.9, dbt build 4.9, scoring 0.1, freshness scores 2.8, dbt build scores+
3.2). Same dbt counts (17 models, 78 tests passed) and exactly the same row
counts as the local runs. All five CI jobs passed:
https://github.com/chicwww/factoryflow-data-platform/actions/runs/48396818911

Limits: one run per environment, so no spread or median yet; wall clock
includes Python and dbt start-up; the CI machine is shared and its timing
varies from run to run.

## Phase 1 — Synthetic data generator

- `pytest tests/test_generator.py`: 8/8 passed.
- Sample dataset (seed=42, 3 days, 5 machines, 20 events/machine/day):
  5 machines, 305 production events, 261 quality checks, 5 maintenance events.

## Phase 2 — Ingestion (first run against data/sample, local PostgreSQL 16)

Command: `python scripts/ingest_sample_data.py`

| Table | Inserted | Skipped (duplicate) | Quarantined |
|---|---|---|---|
| machines | 5 | 0 | 0 |
| production_events | 294 | 5 | 6 |
| quality_checks | 255 | 0 | 6 |
| maintenance_events | 5 | 0 | 0 |

- The 5 duplicate `production_events` on the first run are the ~2% resend
  duplicates from the generator, caught even within the same batch.
- The 6 quarantined `production_events` are the corrupted (year-1900) timestamps.
- The 6 quarantined `quality_checks` reference a non-existent `production_event_id`.

## Phase 2 — Idempotency check (second run, same file, same database)

| Table | Inserted | Skipped (duplicate) | Quarantined |
|---|---|---|---|
| machines | 0 | 5 | 0 |
| production_events | 0 | 299 | 0 |
| quality_checks | 0 | 255 | 0 |
| maintenance_events | 0 | 5 | 0 |

Test suite: `pytest tests/test_ingest.py` — 6/6 passed (real local PostgreSQL 16, database `factoryflow_test`).
Full suite (`pytest`): 14/14 passed.

## Phase 4 — Airflow orchestration

Command: airflow dags test factoryflow_pipeline <date>, run for three
consecutive dates (2026-02-01, 2026-02-02, 2026-02-03) against the same
local PostgreSQL 16 instance.

- All three DAG runs finished in state=success, each executing all 6
  tasks in order: generate_or_detect_file -> ingest_to_postgres -> dbt_run
  (9 models) -> dbt_test (46/46) -> score_anomalies (placeholder) ->
  publish_results (placeholder).
- Re-running the same date a second time: ingest_to_postgres reports
  0 new inserts everywhere (idempotent), and generate_or_detect_file
  detects the existing file and skips regeneration.

A genuine bug was found and fixed here, not assumed in advance: the
generator's event/check/maintenance IDs restarted from 1 on every call, so
a second day's ~100 events collided with the first day's IDs and were
silently discarded as duplicates during ingestion -- only 4 of ~100 events
were actually inserted for the second day before the fix. Root-caused and
fixed with a per-run id_prefix; re-verified afterwards:

| Date | production_events inserted |
|---|---|
| data/sample (Phase 1-3 baseline) | 294 |
| airflow/2026-02-01 | 96 |
| airflow/2026-02-02 | 95 |

machines stayed at exactly 5 rows throughout -- confirming the fix keeps
machine_id stable across days while making event-level IDs unique per day.

## Phase 5 -- Quality rules, statistical baseline, IsolationForest

Command: airflow dags test factoryflow_pipeline <date> (score_anomalies now
runs real scoring), against local PostgreSQL 16 with 13 days of data.

- dbt: 48/48 tests pass (46 from Phase 3 + 2 new quality-rule singular tests).
- Ingestion: critical rule quarantines quantity_produced <= 0, backed by a
  database CHECK constraint as defense in depth.
- Scoring (real run, 70 machine-days): 3 flagged by the statistical
  baseline, 20 flagged by IsolationForest, isolation_forest_ran: true.

Two real bugs found and fixed here:
1. The baseline included each day in its own mean/stddev, masking real
   outliers (a 4x-normal test day scored z=2.0 before the fix). Fixed with
   leave-one-out computation.
2. The Phase 4 DAG never passed the actual run date to the generator, so
   every simulated day collapsed onto the same production_date. Fixed by
   passing start_date explicitly in generate_or_detect_file.
   Correction (2026-11-30): this fix was described here but was not in the
   committed DAG; every run still produced events dated 2026-01-01. It is
   now in airflow/dags/factoryflow_pipeline.py, covered by
   tests/test_airflow_dag.py::test_generated_batch_is_dated_with_the_run_date.

Limitations (also documented next to the code in scoring.py):
- Anomaly scores are illustrative signals for human review, kept in a
  separate raw.anomaly_scores table, never blended into the dbt marts.
- The baseline has no held-out validation period and is unstable with few
  days per machine.
- IsolationForest's contamination estimate is not validated against real
  incidents.

## Airflow 3.4.0 — DAG loading test and end-to-end run (2026-11-30)

Environment: Python 3.13, Airflow 3.4.0 installed with the official
constraints file, local PostgreSQL 16 (database `factoryflow_test`),
SQLite Airflow metadata database (`airflow db migrate`).

- `pytest tests/test_airflow_dag.py`: 5/5 passed (no import error, no
  deprecation warning, six-task linear chain, retries and timeouts, run date
  applied to the generated batch).
- `airflow dags test factoryflow_pipeline 2026-02-03`: state=success, run
  duration 21.3 s; dbt run PASS=9, dbt test PASS=48.
- `raw.production_events` for `airflow/2026-02-03`: 98 rows, all valid
  timestamps on 2026-02-03 (before the fix, a batch was always dated
  2026-01-01).
- Full suite without Airflow (`pytest`): 26 passed, 2 skipped (the Airflow
  test file and the scoring test that needs the marts).

