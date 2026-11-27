# ADR 0002: PostgreSQL rather than SQLite for the raw and modelled layers

## Status
Accepted (records a choice made in Phase 2; written down on 2026-11-27)

## Context
The ingestion layer must stay correct when the same daily file is loaded
twice, when rows reference unknown machines or events, and when a sensor
reports an impossible quantity. These guarantees must hold in the database
itself, not only in Python code, and must behave the same way locally, in
Airflow runs and in CI.

## Options considered
1. **SQLite**: zero setup, a single file, enough for a few thousand rows.
2. **PostgreSQL 16 in Docker** (chosen): a server to run, but the same
   engine locally (`docker-compose.yml`) and in CI (service container).

## Decision
Use PostgreSQL 16 for the `raw` schema and for the dbt models.

## Reasons
- **Idempotent inserts**: every raw insert uses
  `INSERT ... ON CONFLICT (primary_key) DO NOTHING`, so a re-run counts the
  row as a duplicate instead of inserting it again
  (see `src/factoryflow/ingest.py`).
- **Constraints always on**: foreign keys and the
  `CHECK (quantity_produced > 0)` constraint in `src/factoryflow/schema.sql`
  are enforced by the server. In SQLite, foreign key enforcement is disabled
  by default and has to be enabled on each connection with
  `PRAGMA foreign_keys = ON`; forgetting it once would silently accept
  orphan rows.
- **dbt and Airflow**: `dbt-postgres` is the adapter already pinned in
  `requirements.txt`, and a server database can be reached by several
  processes (Airflow tasks, dbt, the scoring script) at the same time.
- **Closer to real platforms**: schemas, roles and a client/server model
  are concepts reused later in the portfolio (warehouse, cloud projects).

## Consequences
- A container must run before tests or the pipeline (`make start`), and the
  CI starts PostgreSQL as a service container (see `.github/workflows/ci.yml`).
- The development credentials in `docker-compose.yml` are local defaults,
  not secrets, and must never be reused elsewhere.
- For this data volume (a few hundred rows per simulated day), SQLite would
  have been fast enough: the choice is driven by correctness guarantees and
  tooling, not by performance. No performance comparison was measured.

## Sources
- [PostgreSQL 16 documentation, INSERT (ON CONFLICT)](https://www.postgresql.org/docs/16//sql-insert.html)
- [SQLite Foreign Key Support](https://www.sqlite.org/foreignkeys.html)
