"""Static checks on the dbt YAML: contracts on the marts, freshness on sources.

These tests need no database. They make sure that nobody removes a contract
or a freshness rule by accident; dbt itself enforces them at build time.
"""

from pathlib import Path

import yaml

DBT_DIR = Path(__file__).resolve().parents[1] / "dbt"
MARTS_YML = DBT_DIR / "models" / "marts" / "_factoryflow__marts_models.yml"
SOURCES_YML = DBT_DIR / "models" / "staging" / "_factoryflow__sources.yml"
MARTS_DIR = DBT_DIR / "models" / "marts"


def _marts():
    return yaml.safe_load(MARTS_YML.read_text(encoding="utf-8"))["models"]


def _raw_source():
    sources = yaml.safe_load(SOURCES_YML.read_text(encoding="utf-8"))["sources"]
    return next(s for s in sources if s["name"] == "raw")


def test_every_mart_sql_file_is_described_in_the_yaml():
    sql_names = {p.stem for p in MARTS_DIR.glob("mart_*.sql")}
    assert sql_names == {m["name"] for m in _marts()}


def test_every_mart_enforces_a_contract_with_typed_columns():
    for mart in _marts():
        assert mart["config"]["contract"]["enforced"] is True, mart["name"]
        untyped = [c["name"] for c in mart["columns"] if not c.get("data_type")]
        assert untyped == [], f"{mart['name']}: columns without data_type {untyped}"


def test_every_mart_declares_a_primary_key_on_existing_columns():
    for mart in _marts():
        keys = [c for c in mart.get("constraints", []) if c["type"] == "primary_key"]
        assert len(keys) == 1, mart["name"]
        column_names = {c["name"] for c in mart["columns"]}
        assert set(keys[0]["columns"]) <= column_names, mart["name"]


def test_source_freshness_thresholds_match_the_dashboard():
    config = _raw_source()["config"]
    assert config["loaded_at_field"] == "ingested_at"
    assert config["freshness"]["warn_after"] == {"count": 26, "period": "hour"}
    assert config["freshness"]["error_after"] == {"count": 48, "period": "hour"}


def test_only_reference_and_quarantine_tables_skip_freshness():
    skipped = {
        t["name"]
        for t in _raw_source()["tables"]
        if "freshness" in t.get("config", {}) and t["config"]["freshness"] is None
    }
    assert skipped == {"machines", "quarantine"}
