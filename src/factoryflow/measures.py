"""Turn one pipeline run into measured numbers: durations, volumes, tests.

The script scripts/measure_pipeline.py runs the steps; this module only
reads what the tools already write (dbt's run_results.json, pytest's JUnit
XML, row counts) and renders them as a Markdown report. Keeping the parsing
here, without subprocesses or a database, makes it testable on its own.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field

RAW_TABLES = (
    "machines",
    "production_events",
    "quality_checks",
    "maintenance_events",
    "quarantine",
    "anomaly_scores",
)


@dataclass
class StepTiming:
    name: str
    seconds: float


@dataclass
class Report:
    environment: dict[str, str]
    steps: list[StepTiming]
    dbt: dict[str, Counter] = field(default_factory=dict)
    raw_rows: dict[str, int] = field(default_factory=dict)
    mart_rows: dict[str, int] = field(default_factory=dict)
    pytest: dict[str, int] | None = None


def summarize_dbt_results(run_results: dict) -> dict[str, Counter]:
    """Count dbt nodes by type and status, e.g. {"model": {"success": 15}}.

    The node type is the first part of unique_id ("model.factoryflow.x").
    """
    summary: dict[str, Counter] = {}
    for result in run_results.get("results", []):
        node_type = result["unique_id"].split(".", 1)[0]
        summary.setdefault(node_type, Counter())[result["status"]] += 1
    return summary


def merge_dbt_summaries(*summaries: dict[str, Counter]) -> dict[str, Counter]:
    """Add the counts of several dbt invocations (the pipeline runs two builds)."""
    merged: dict[str, Counter] = {}
    for summary in summaries:
        for node_type, counts in summary.items():
            merged.setdefault(node_type, Counter()).update(counts)
    return merged


def summarize_junit(xml_text: str) -> dict[str, int]:
    """Read the totals of a pytest --junit-xml file."""
    root = ET.fromstring(xml_text)
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    counts = {key: int(suite.get(key, 0)) for key in ("tests", "failures", "errors", "skipped")}
    counts["passed"] = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    return counts


def _table(header: tuple[str, ...], rows: list[tuple]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def _dbt_rows(dbt: dict[str, Counter]) -> list[tuple]:
    return [
        (node_type, ", ".join(f"{status} = {n}" for status, n in sorted(counts.items())))
        for node_type, counts in sorted(dbt.items())
    ]


def render_markdown(report: Report, title: str) -> str:
    """Render the report as a Markdown section ready to paste in results.md."""
    total = sum(step.seconds for step in report.steps)
    lines = [f"### {title}", ""]
    lines += [f"- {key}: {value}" for key, value in report.environment.items()]
    lines += ["", "Durations (wall clock, seconds):", ""]
    rows = [(step.name, f"{step.seconds:.1f}") for step in report.steps]
    lines += _table(("Step", "Seconds"), rows + [("**Total**", f"**{total:.1f}**")])
    lines += ["", "dbt nodes by status (both builds added together):", ""]
    lines += _table(("Node type", "Status counts"), _dbt_rows(report.dbt))
    lines += ["", "Row counts after the run:", ""]
    volume_rows = [(f"raw.{t}", n) for t, n in report.raw_rows.items()]
    volume_rows += [(f"public_marts.{t}", n) for t, n in report.mart_rows.items()]
    lines += _table(("Table", "Rows"), volume_rows)
    if report.pytest is not None:
        lines += ["", "pytest:", ""]
        lines += _table(tuple(report.pytest), [tuple(report.pytest.values())])
    return "\n".join(lines) + "\n"
