# Backlog — FactoryFlow Data Platform

Status (2026-12-14): Phases 1 to 5 complete; Phase 6 (dashboard) complete; Phase 7 (CI, documentation, demo) complete except the wiki publication, which waits for the GitHub wiki to be initialised.

## Phase 1 — Initialization & synthetic data — COMPLETE
**Acceptance criteria**
- [x] Git repo initialized locally with standard structure
- [x] README, LICENSE (MIT), .gitignore, .env.example, Makefile in place
- [x] Deterministic synthetic data generator (seeded) — `src/factoryflow/generator.py`
- [x] Small example dataset committed under `data/sample/` (seed=42, 3 days, 5 machines)
- [x] Reproducibility verified: same seed → identical output, checked by 8 pytest tests (all passing)

## Phase 2 — Idempotent ingestion into PostgreSQL — COMPLETE
- [x] Raw tables created with primary/foreign keys
- [x] ingested_at, source_file, batch_id columns present
- [x] Re-running ingestion on the same file does not duplicate rows (verified against real PostgreSQL 16, see docs/results.md)
- [x] Rejected rows land in a quarantine table, not silently dropped
- [x] Structured logging in place (JSON lines via log_event)
- [x] Python tests covering ingestion logic (6 tests, all passing, against real Postgres)

## Phase 3 — dbt staging / intermediate / marts — COMPLETE
- [x] Sources declared with descriptions
- [x] At least 15 relevant dbt tests across layers (46 tests, all passing)
- [x] dbt docs generate without errors
      
## Phase 4 — Airflow orchestration — COMPLETE
- [x] DAG covers: detect/generate file → ingest → dbt run → dbt test → scoring → publish
- [x] Retries and timeouts configured (2 retries, 5 min delay, 15 min execution timeout)
- [x] DAG survives a mid-run failure without duplicating data (verified via idempotent re-run of the same date)

Note: scoring now runs real logic (see Phase 5 below). publish remains a
placeholder until Phase 6 (dashboard) lands.

A real bug was found and fixed while building this phase: the synthetic
generator reused event/check/maintenance IDs starting from 1 on every call,
so a second day's batch collided with the first day's already-ingested rows
and was silently treated as duplicates (data loss, not an error). Fixed with
an id_prefix parameter (dated per DAG run); machine_id is deliberately NOT
prefixed since machines are stable equipment referenced identically every day.

## Phase 5 - Quality rules, statistical baseline, IsolationForest - COMPLETE
- [x] Statistical baseline implemented and documented before any ML model (leave-one-out, per machine)
- [x] IsolationForest added on top of the baseline, with explicit limitations stated (skipped below MIN_ROWS_FOR_ISOLATION_FOREST)
- [x] Quality errors block or quarantine data depending on declared severity (critical: quantity <= 0 quarantined at ingestion + DB CHECK constraint; dbt tests: 2 new singular quality-rule tests, severity=error)

Two real bugs found and fixed while building this phase:
- The baseline originally included each day in its own mean/stddev, diluting real outliers. Fixed with leave-one-out computation.
- The Phase 4 DAG never passed the actual run date to the generator, so every simulated day's events were timestamped 2026-01-01 regardless of the DAG's execution date. Fixed by passing start_date explicitly.

## Phase 6 — Dashboard
- [x] Streamlit dashboard reads only from marts (not raw tables) — skeleton on 2026-12-02, enforced by `tests/test_dashboard_data.py`
- [x] Shows freshness, volumes, rejects, defect rate, trends, anomalies (2026-12-04 and 2026-12-05)
- [x] Cache the mart queries with `st.cache_data` and a `ttl` of ten minutes, keyed by database; failed reads are not cached (2026-12-14, see ADR 0005)

## Phase 7 — CI, documentation, demo
- [x] GitHub Actions CI passes on a clean environment (five jobs, green since 2026-11-27)
- [x] Architecture diagram, data dictionary, ADRs, screenshots added
- [x] All numbers in the README trace back to `docs/results.md` (enforced by `tests/test_readme.py` since 2026-12-13)
- [ ] Wiki published from `docs/wiki/` (workflow ready; the GitHub wiki must be initialised by creating a first page)

## Global final criteria
- A single documented command starts the platform
- A full run is reproducible
- Duplicates are never re-inserted
- The dashboard reflects marts only
- CI is green
- No metric in the README is unmeasured
