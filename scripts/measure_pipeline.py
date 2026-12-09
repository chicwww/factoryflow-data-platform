#!/usr/bin/env python3
"""Run the pipeline (same steps as make dbt-build) and measure it.

Sources checked on 2026-12-09:
https://docs.getdbt.com/reference/artifacts/run-results-json (results[].unique_id, status)
https://docs.pytest.org/en/stable/how-to/output.html (--junit-xml=path)
https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands
(job summary: Markdown appended to the file named by GITHUB_STEP_SUMMARY)

Prints a Markdown report: duration of each step, dbt nodes by status,
row counts of the raw tables and the marts, and optionally the pytest
totals. Numbers come from the run itself, nothing is estimated.

Usage:
    python scripts/measure_pipeline.py [--reset] [--pytest] [--title TEXT]
        [--output FILE] [--github-summary]

--reset drops the raw and dbt schemas first, to measure a run on an empty
database. It deletes data: use it only on a local or CI database.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from factoryflow.ingest import get_connection  # noqa: E402
from factoryflow.measures import (  # noqa: E402
    RAW_TABLES,
    Report,
    StepTiming,
    merge_dbt_summaries,
    render_markdown,
    summarize_dbt_results,
    summarize_junit,
)

DBT = ["dbt"]
DBT_DIRS = ["--project-dir", "dbt", "--profiles-dir", "dbt"]
RAW_FRESHNESS = ["--select", "source:raw", "--exclude", "source:raw.anomaly_scores"]
SCORES_FRESHNESS = ["--select", "source:raw.anomaly_scores"]

# Same order as the dbt-build target of the Makefile and the dbt CI job.
STEPS = [
    ("ingest_sample_data", [sys.executable, "scripts/ingest_sample_data.py"]),
    ("freshness raw", DBT + ["source", "freshness", *DBT_DIRS, *RAW_FRESHNESS]),
    ("dbt build", DBT + ["build", *DBT_DIRS]),
    ("score_anomalies", [sys.executable, "scripts/score_anomalies.py"]),
    ("freshness scores", DBT + ["source", "freshness", *DBT_DIRS, *SCORES_FRESHNESS]),
    ("dbt build scores+", DBT + ["build", *DBT_DIRS, "--select", "stg_anomaly_scores+"]),
]
DBT_SCHEMAS = ("raw", "public_staging", "public_intermediate", "public_marts")


def reset_database() -> None:
    conn = get_connection()
    with conn, conn.cursor() as cur:
        for schema in DBT_SCHEMAS:
            cur.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    conn.close()


def run_step(command: list[str]) -> float:
    """Run one step, stop the measure if it fails, return its duration."""
    start = time.perf_counter()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    seconds = time.perf_counter() - start
    if completed.returncode != 0:
        sys.stderr.write(completed.stdout + completed.stderr)
        raise SystemExit(f"Step failed: {' '.join(command)}")
    return seconds


def run_pipeline() -> tuple[list[StepTiming], dict]:
    timings, dbt_summaries = [], []
    for name, command in STEPS:
        timings.append(StepTiming(name, run_step(command)))
        if name.startswith("dbt build"):
            results = json.loads((ROOT / "dbt/target/run_results.json").read_text())
            dbt_summaries.append(summarize_dbt_results(results))
    return timings, merge_dbt_summaries(*dbt_summaries)


def count_rows() -> tuple[dict[str, int], dict[str, int], str]:
    """Row counts of the raw tables and of every mart, plus the server version."""
    conn = get_connection()
    with conn.cursor() as cur:
        raw = {}
        for table in RAW_TABLES:
            cur.execute(f"SELECT count(*) FROM raw.{table}")
            raw[table] = cur.fetchone()[0]
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public_marts' ORDER BY table_name"
        )
        marts = {}
        for (table,) in cur.fetchall():
            cur.execute(f"SELECT count(*) FROM public_marts.{table}")
            marts[table] = cur.fetchone()[0]
        cur.execute("SHOW server_version")
        version = cur.fetchone()[0]
    conn.close()
    return raw, marts, version


def run_pytest() -> dict[str, int]:
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        command = [sys.executable, "-m", "pytest", "-q", f"--junit-xml={junit}"]
        subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        return summarize_junit(junit.read_text())


def environment(postgres_version: str) -> dict[str, str]:
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    return {
        "Date (UTC)": datetime.now(UTC).strftime("%Y-%m-%d %H:%M"),
        "Commit": commit or "unknown",
        "Python": platform.python_version(),
        "PostgreSQL": postgres_version,
        "OS": f"{platform.system()} {platform.machine()}",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--pytest", action="store_true")
    parser.add_argument("--title", default="Pipeline run")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--github-summary", action="store_true")
    args = parser.parse_args()

    if args.reset:
        reset_database()
    steps, dbt = run_pipeline()
    raw, marts, version = count_rows()
    pytest_counts = run_pytest() if args.pytest else None
    report = Report(environment(version), steps, dbt, raw, marts, pytest_counts)
    text = render_markdown(report, args.title)

    print(text)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    if pytest_counts and (pytest_counts["failures"] or pytest_counts["errors"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
