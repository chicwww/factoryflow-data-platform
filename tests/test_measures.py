"""Tests du module de mesures (sans base ni sous-processus)."""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.measures import (
    Report,
    StepTiming,
    merge_dbt_summaries,
    render_markdown,
    summarize_dbt_results,
    summarize_junit,
)

RUN_RESULTS = {
    "results": [
        {"unique_id": "model.factoryflow.stg_machines", "status": "success"},
        {"unique_id": "model.factoryflow.mart_quality_summary", "status": "success"},
        {"unique_id": "test.factoryflow.not_null_x", "status": "pass"},
        {"unique_id": "test.factoryflow.unique_x", "status": "fail"},
    ]
}


def test_dbt_results_are_counted_by_node_type_and_status():
    summary = summarize_dbt_results(RUN_RESULTS)
    assert summary == {
        "model": Counter(success=2),
        "test": Counter({"pass": 1, "fail": 1}),
    }


def test_two_dbt_builds_are_added_together():
    first = summarize_dbt_results(RUN_RESULTS)
    second = {"model": Counter(success=1)}
    merged = merge_dbt_summaries(first, second)
    assert merged["model"]["success"] == 3
    assert merged["test"]["pass"] == 1


def test_junit_totals_give_the_number_of_passed_tests():
    xml = (
        '<testsuites><testsuite name="pytest" tests="10" failures="1" '
        'errors="0" skipped="2"></testsuite></testsuites>'
    )
    assert summarize_junit(xml) == {
        "tests": 10,
        "failures": 1,
        "errors": 0,
        "skipped": 2,
        "passed": 7,
    }


def test_markdown_report_contains_total_duration_and_volumes():
    report = Report(
        environment={"PostgreSQL": "16.4"},
        steps=[StepTiming("ingest", 1.3), StepTiming("dbt build", 4.0)],
        dbt={"model": Counter(success=15)},
        raw_rows={"machines": 5},
        mart_rows={"mart_quality_summary": 15},
        pytest={"tests": 3, "failures": 0, "errors": 0, "skipped": 0, "passed": 3},
    )
    text = render_markdown(report, "Run 1")
    assert text.startswith("### Run 1")
    assert "| ingest | 1.3 |" in text
    assert "| **Total** | **5.3** |" in text
    assert "| model | success = 15 |" in text
    assert "| raw.machines | 5 |" in text
    assert "| public_marts.mart_quality_summary | 15 |" in text
    assert "| 3 | 0 | 0 | 0 | 3 |" in text


def test_markdown_report_without_pytest_has_no_pytest_table():
    report = Report(environment={}, steps=[StepTiming("ingest", 1.0)])
    assert "pytest" not in render_markdown(report, "Run")
