"""Unit tests for the data dictionary builder, on tiny fake dbt artifacts.

No database and no dbt run are needed: the real artifacts are checked in the
CI dbt job with `scripts/build_data_dictionary.py --check`.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.data_dictionary import collect_relations, find_problems, render  # noqa: E402

MODEL_ID = "model.factoryflow.mart_x"
SOURCE_ID = "source.factoryflow.raw.t"


def fake_artifacts(yaml_columns: dict) -> tuple[dict, dict]:
    manifest = {
        "nodes": {
            MODEL_ID: {
                "resource_type": "model",
                "fqn": ["factoryflow", "marts", "mart_x"],
                "description": "One row\n  per day.",
                "columns": yaml_columns,
            }
        },
        "sources": {
            SOURCE_ID: {
                "resource_type": "source",
                "fqn": ["factoryflow", "staging", "raw", "t"],
                "description": "Raw table.",
                "columns": {"id": {"description": "Key."}},
            }
        },
    }
    catalog = {
        "nodes": {
            MODEL_ID: {
                "metadata": {"schema": "public_marts", "name": "mart_x", "type": "BASE TABLE"},
                "columns": {
                    "rate": {"name": "rate", "type": "numeric", "index": 2},
                    "day": {"name": "day", "type": "date", "index": 1},
                },
            }
        },
        "sources": {
            SOURCE_ID: {
                "metadata": {"schema": "raw", "name": "t", "type": "BASE TABLE"},
                "columns": {"id": {"name": "id", "type": "text", "index": 1}},
            }
        },
    }
    return manifest, catalog


def test_columns_follow_database_order_and_get_yaml_descriptions():
    manifest, catalog = fake_artifacts(
        {"day": {"description": "Calendar day."}, "rate": {"description": "a | b"}}
    )
    mart = collect_relations(manifest, catalog)[0]
    assert mart["name"] == "public_marts.mart_x"
    assert mart["layer"] == "marts"
    assert mart["description"] == "One row per day."
    assert [c["name"] for c in mart["columns"]] == ["day", "rate"]
    assert find_problems(collect_relations(manifest, catalog)) == []


def test_undocumented_and_ghost_columns_are_reported():
    manifest, catalog = fake_artifacts(
        {"day": {"description": "Calendar day."}, "old_col": {"description": "Gone."}}
    )
    problems = find_problems(collect_relations(manifest, catalog))
    assert problems == [
        "public_marts.mart_x.rate : description manquante",
        "public_marts.mart_x.old_col : décrite dans le YAML mais absente de la base",
    ]


def test_render_groups_by_layer_and_escapes_pipes():
    manifest, catalog = fake_artifacts(
        {"day": {"description": "Calendar day."}, "rate": {"description": "a | b"}}
    )
    text = render(collect_relations(manifest, catalog))
    assert text.index("## Sources") < text.index("`raw.t`") < text.index("## Marts")
    assert "| `rate` | numeric | a \\| b |" in text
