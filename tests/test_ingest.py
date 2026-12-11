import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_USER", "factoryflow")
os.environ.setdefault("POSTGRES_PASSWORD", "change_me_locally")
os.environ["POSTGRES_DB"] = "factoryflow_test"

from factoryflow.ingest import (
    _row_reference,
    apply_schema,
    get_connection,
    ingest_dataset,
    ingest_machines,
    ingest_maintenance_events,
    parse_timestamp,
)

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "data" / "sample"


@pytest.fixture()
def conn():
    connection = get_connection()
    apply_schema(connection)
    with connection.cursor() as cur:
        cur.execute(
            "TRUNCATE raw.quarantine, raw.quality_checks, raw.maintenance_events, "
            "raw.production_events, raw.machines RESTART IDENTITY CASCADE"
        )
    connection.commit()
    yield connection
    connection.close()


def _count(conn, table: str) -> int:
    with conn.cursor() as cur:
        cur.execute(f"SELECT count(*) FROM raw.{table}")  # noqa: S608
        return cur.fetchone()[0]


def test_ingest_sample_dataset_inserts_machines_and_maintenance(conn):
    results = ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    assert results["machines"]["inserted"] == 5
    assert results["maintenance_events"]["inserted"] == 5
    assert _count(conn, "machines") == 5
    assert _count(conn, "maintenance_events") == 5


def test_ingest_sample_dataset_quarantines_invalid_timestamps(conn):
    results = ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    assert results["production_events"]["quarantined"] > 0


def test_ingest_sample_dataset_quarantines_orphan_quality_checks(conn):
    ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM raw.quarantine WHERE table_name = 'quality_checks' "
            "AND row_reference LIKE 'QC-ORPHAN%'"
        )
        orphans_in_quarantine = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM raw.quality_checks WHERE check_id LIKE 'QC-ORPHAN%'")
        orphans_inserted = cur.fetchone()[0]
    assert orphans_in_quarantine > 0
    assert orphans_inserted == 0


def test_reingesting_same_file_is_idempotent(conn):
    tables = ["machines", "production_events", "quality_checks", "maintenance_events"]

    ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    counts_after_first = {t: _count(conn, t) for t in tables}
    quarantine_after_first = _count(conn, "quarantine")

    second = ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    counts_after_second = {t: _count(conn, t) for t in tables}
    quarantine_after_second = _count(conn, "quarantine")

    assert counts_after_first == counts_after_second
    assert quarantine_after_first == quarantine_after_second
    for t in tables:
        assert second[t]["inserted"] == 0


def test_inserted_rows_carry_traceability_columns(conn):
    ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    with conn.cursor() as cur:
        cur.execute("SELECT source_file, batch_id, ingested_at FROM raw.machines LIMIT 1")
        source_file, batch_id, ingested_at = cur.fetchone()
    assert source_file == "data/sample"
    assert batch_id
    assert ingested_at is not None


def test_quarantined_rows_preserve_original_data_as_json(conn):
    ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT raw_data FROM raw.quarantine WHERE table_name = 'production_events' LIMIT 1"
        )
        row = cur.fetchone()
    assert row is not None
    assert "event_id" in row[0]
    assert "timestamp" in row[0]


def test_zero_or_negative_quantity_is_quarantined_not_inserted(conn):
    ingest_dataset(conn, SAMPLE_DIR, source_file="data/sample")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM raw.quarantine WHERE table_name = 'production_events' "
            "AND reason LIKE 'physically impossible quantity%'"
        )
        quarantined = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM raw.production_events WHERE quantity_produced <= 0")
        inserted = cur.fetchone()[0]
    assert quarantined >= 1
    assert inserted == 0


# Cas limites repérés grâce au rapport de couverture du 2026-12-11 : ces
# branches n'étaient exercées par aucun test.


def test_parse_timestamp_rejects_garbage_missing_and_too_old_values():
    assert parse_timestamp("not a date") is None
    assert parse_timestamp(None) is None
    assert parse_timestamp("1970-01-01T00:00:00") is None
    assert parse_timestamp("2026-03-02T08:15:00").hour == 8


def test_row_reference_falls_back_to_a_stable_hash_without_natural_id():
    row = {"machine_id": "", "machine_name": "Press 1"}
    same_row_other_order = {"machine_name": "Press 1", "machine_id": ""}
    ref = _row_reference(row, "machine_id")
    assert ref.startswith("hash:") and len(ref) == len("hash:") + 16
    assert ref == _row_reference(same_row_other_order, "machine_id")
    assert ref != _row_reference({"machine_id": "", "machine_name": "Press 2"}, "machine_id")
    assert _row_reference({"machine_id": "M-01"}, "machine_id") == "M-01"


def test_machine_missing_a_required_field_is_quarantined_once(conn):
    row = {
        "machine_id": "M-99",
        "machine_name": "",
        "machine_type": "press",
        "install_date": "2024-01-01",
    }
    first = ingest_machines(conn, [row], "machines_test.csv", "batch-test")
    again = ingest_machines(conn, [row], "machines_test.csv", "batch-test")
    assert first.as_dict() == {"inserted": 0, "skipped_duplicate": 0, "quarantined": 1}
    assert again.quarantined == 0  # same file, same row: not quarantined twice
    assert _count(conn, "machines") == 0
    with conn.cursor() as cur:
        cur.execute("SELECT row_reference, reason FROM raw.quarantine")
        assert cur.fetchall() == [("M-99", "missing required field")]


def test_maintenance_with_unknown_machine_or_bad_timestamp_is_quarantined(conn):
    rows = [
        {
            "maintenance_id": "MT-1",
            "machine_id": "M-404",
            "start_time": "2026-01-01T08:00:00",
            "end_time": "2026-01-01T09:00:00",
        },
        {
            "maintenance_id": "MT-2",
            "machine_id": "M-01",
            "start_time": "2026-01-01T08:00:00",
            "end_time": "garbage",
        },
    ]
    stats = ingest_maintenance_events(conn, rows, {"M-01"}, "maint_test.csv", "batch-test")
    assert stats.as_dict() == {"inserted": 0, "skipped_duplicate": 0, "quarantined": 2}
    with conn.cursor() as cur:
        cur.execute("SELECT row_reference, reason FROM raw.quarantine ORDER BY row_reference")
        assert cur.fetchall() == [
            ("MT-1", "unknown machine_id (foreign key would be violated)"),
            ("MT-2", "invalid or corrupted timestamp"),
        ]
