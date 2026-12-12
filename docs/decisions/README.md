# Architecture decision records

One file per non-trivial technical choice (see ADR 0001). Each record has
the same sections: Status, Context, Decision, Consequences, plus the
options considered and the sources read when they apply.
`tests/test_decisions.py` checks that every record is listed below, is
numbered without gaps, has these sections and that its relative links
point to files that exist.

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-postgresql-over-sqlite.md) | PostgreSQL rather than SQLite for the raw and modelled layers | Accepted |
| [0003](0003-statistical-baseline-before-isolation-forest.md) | Statistical baseline first, IsolationForest only on top of it | Accepted |
| [0004](0004-airflow-rather-than-cron.md) | Airflow rather than cron for the daily pipeline | Accepted |
| [0005](0005-streamlit-for-the-demo-dashboard.md) | Streamlit for the demo dashboard | Accepted |
