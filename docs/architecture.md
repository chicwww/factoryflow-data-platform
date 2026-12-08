# Architecture — FactoryFlow Data Platform

## Problem

A synthetic factory produces daily files describing production events, quality
checks, machine status, and maintenance events. Files may contain duplicates,
nulls, inconsistent units, invalid timestamps, and late arrivals. The platform
must ingest, validate, transform, and expose reliable indicators, then flag
anomalies — without ever presenting a model's output as ground truth.

## Architecture (batch, local-first)

The diagrams below are written in [Mermaid](https://mermaid.js.org/), which
GitHub renders natively inside Markdown files
([GitHub Docs, "Creating diagrams"](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams)).
Syntax follows the official
[flowchart reference](https://mermaid.js.org/syntax/flowchart.html)
(checked on 2026-11-28); each diagram was rendered locally with
`@mermaid-js/mermaid-cli` 11.16.0 to make sure it parses.

Legend: solid boxes exist in the repository today; dashed boxes are planned
and not built yet.

### Data flow

```mermaid
flowchart LR
    subgraph SRC["Sources (synthetic)"]
        GEN["generator.py<br/>seeded synthetic batches"]
        CSV[("CSV files<br/>data/sample, data/raw/&lt;ds&gt;")]
    end

    subgraph PG["PostgreSQL 16 (docker-compose)"]
        subgraph RAW["schema raw"]
            RT[("machines, production_events,<br/>quality_checks, maintenance_events")]
            Q[("quarantine")]
            AS[("anomaly_scores")]
        end
        subgraph DBT["dbt Core (dbt-postgres)"]
            STG["staging (views)<br/>5 stg_ models"]
            INT["intermediate (views)<br/>int_production_enriched<br/>int_daily_machine_summary"]
            MART["marts (tables)<br/>mart_production_daily<br/>mart_quality_summary<br/>mart_machine_downtime<br/>mart_ingestion_health<br/>mart_quarantine_reasons<br/>mart_defect_trend<br/>mart_anomaly_review"]
        end
    end

    ING["ingest.py<br/>validation + ON CONFLICT DO NOTHING"]
    SCORE["scoring.py<br/>z-score baseline + IsolationForest"]
    DASH["Streamlit dashboard<br/>dashboard/app.py (skeleton, marts only)"]

    GEN --> CSV --> ING
    ING -->|valid rows| RT
    ING -->|invalid rows + reason| Q
    RT --> STG --> INT --> MART
    Q --> STG
    MART -->|mart_production_daily| SCORE --> AS
    AS -->|stg_anomaly_scores| MART
    MART -.-> DASH

    classDef planned stroke-dasharray: 5 5
    class DASH planned
```

Two design rules are visible in the diagram:

- Invalid rows never reach the raw tables: they are routed to
  `raw.quarantine` with a reason, so nothing is silently dropped. Since
  2026-12-04, `raw.quarantine` is also a dbt source: `stg_quarantine` feeds
  `mart_ingestion_health` and `mart_quarantine_reasons`, so the dashboard can
  show rejections while still reading marts only.
- Anomaly scores are written to their own table and never merged into the
  production marts: a model output is a candidate for review, not a business
  fact (see [ADR 0003](decisions/0003-statistical-baseline-before-isolation-forest.md)).
  Since 2026-12-05 they reach the dashboard through `stg_anomaly_scores` and
  their own mart, `mart_anomaly_review`, which sets each flag next to the
  production figures of that machine-day.

### Orchestration (Airflow DAG `factoryflow_pipeline`)

Task order as declared in `airflow/dags/factoryflow_pipeline.py`
(`@daily`, 15 min timeout per task, 2 retries except for the two freshness
checks, which are not retried):

```mermaid
flowchart LR
    T1["generate_or_detect_file"] --> T2["ingest_to_postgres"]
    T2 --> F1["check_raw_freshness"] --> T3["dbt_run"] --> T4["dbt_test"]
    T4 --> T5["score_anomalies"] --> F2["check_scores_freshness"]
    F2 --> T6["dbt_build_anomaly_review"]
    T6 --> T7["publish_results<br/>(placeholder)"]

    classDef planned stroke-dasharray: 5 5
    class T7 planned
```

`check_raw_freshness` and `check_scores_freshness` run
`dbt source freshness` with the same selectors as CI and `make dbt-build`
(thresholds declared in the dbt sources: warn after 26 h, error after
48 h). Past the error threshold the task fails and the marts are not
rebuilt from stale data.

`publish_results` only logs a message for now. The dashboard
(`dashboard/app.py`, skeleton since 2026-12-02) reads the marts only,
through the allow-list in `src/factoryflow/dashboard_data.py`.

dbt runs twice. `dbt_run` and `dbt_test` exclude `stg_anomaly_scores+`
(the staging view of the scores and everything downstream of it), because
the scores of the day do not exist yet and a stale score would fail its
test before scoring could refresh it. Once `score_anomalies` has written
`raw.anomaly_scores`, `dbt_build_anomaly_review` builds and tests that part
of the graph.

### Continuous integration

Every push to `main` and every pull request runs
`.github/workflows/ci.yml`: a `lint` job (Ruff) then a `tests` job that runs
pytest against a PostgreSQL 16 service container, plus a `dbt` job (full
build on an empty database) and an `airflow` job (DAG loading tests).

## Key trade-offs

| Decision | Alternative considered | Reason for choice |
|---|---|---|
| PostgreSQL over SQLite | SQLite | Matches production-like RDBMS behavior (constraints, concurrent writes), still fully local via Docker |
| dbt Core over raw SQL scripts | Hand-written SQL pipeline | dbt gives testable, documented, versioned transformations — closer to real DE practice |
| IsolationForest only after a statistical baseline | ML-first anomaly detection | Avoids presenting an unvalidated model as truth; baseline gives an interpretable reference point |
| Airflow over cron | Cron scripts, Dagster | Airflow is the most commonly expected orchestrator in DE job postings; added in Phase 4 once the pipeline logic is proven without it |
| Streamlit over a BI tool for the demo | Power BI only | Streamlit is free, scriptable, and reproducible in CI; a CSV export keeps Power BI compatibility as a secondary view |

## Data model (minimal)

- `machines` — machine reference data
- `production_events` — one row per production event
- `quality_checks` — quality control results linked to production events
- `maintenance_events` — maintenance interventions per machine
- `anomaly_scores` — output of the anomaly detection layer, kept separate from marts used for reporting

### Physical model (schema `raw`)

Tables created by `src/factoryflow/schema.sql`, drawn with the Mermaid
[entity relationship syntax](https://mermaid.js.org/syntax/entityRelationshipDiagram.html)
(checked on 2026-11-28). `tests/test_architecture_doc.py` fails if a table or
a column is added to the SQL schema without updating this diagram.

```mermaid
erDiagram
    machines ||--o{ production_events : "produces"
    production_events ||--o{ quality_checks : "is checked by"
    machines ||--o{ maintenance_events : "is maintained by"
    machines {
        text machine_id PK
        text machine_name
        text machine_type
        date install_date
        timestamptz ingested_at
        text source_file
        text batch_id
    }
    production_events {
        text event_id PK
        text machine_id FK
        timestamp event_timestamp
        text product_code
        integer quantity_produced
        text unit
        text shift
        timestamptz ingested_at
        text source_file
        text batch_id
    }
    quality_checks {
        text check_id PK
        text production_event_id FK
        timestamp check_timestamp
        text result
        text defect_type
        text inspector_id
        timestamptz ingested_at
        text source_file
        text batch_id
    }
    maintenance_events {
        text maintenance_id PK
        text machine_id FK
        timestamp start_time
        timestamp end_time
        text maintenance_type
        text technician_id
        timestamptz ingested_at
        text source_file
        text batch_id
    }
    quarantine {
        bigserial id PK
        text table_name
        text row_reference
        text reason
        jsonb raw_data
        text source_file
        text batch_id
        timestamptz quarantined_at
    }
    anomaly_scores {
        text machine_day_key PK
        text machine_id
        date production_date
        integer total_quantity
        double_precision baseline_mean
        double_precision baseline_stddev
        double_precision baseline_z_score
        boolean is_baseline_anomaly
        double_precision isolation_forest_score
        boolean is_isolation_forest_anomaly
        timestamptz scored_at
    }
```

`quarantine` and `anomaly_scores` have no foreign key on purpose:
`quarantine` stores rows that failed validation, so their references may be
broken, and `anomaly_scores` is rebuilt from the marts at every scoring run.

## Known limitations (to be kept honest throughout)

- This is a portfolio project: data is synthetic, and no claim of "production-ready" is made anywhere in this repository.
- Anomaly detection results are illustrative, not validated against real incidents.
- Airflow, dbt, and Streamlit versions will be pinned only after checking their official compatibility documentation, phase by phase.
