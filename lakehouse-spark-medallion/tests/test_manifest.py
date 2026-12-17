"""Vérifie le manifeste réel et le script de téléchargement, sans réseau."""

import csv
import hashlib
import importlib.util
from pathlib import Path

from lakehouse.download import SUMS_FILE, load_manifest
from lakehouse.source import SELECTED_YEARS, TABLE_KEYS

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "sources" / "baac-manifest.csv"
# Sans empreinte : 2024 (champ checksum vide sur data.gouv.fr au 2026-12-17)
# et usagers 2022 (empreinte non relevée, à confirmer).
WITHOUT_SHA1 = {(2022, "usagers")} | {(2024, table) for table in TABLE_KEYS}


def load_script():
    spec = importlib.util.spec_from_file_location(
        "download_baac", ROOT / "scripts" / "download_baac.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifest_covers_every_year_and_table_once():
    entries = load_manifest(MANIFEST)
    expected = {(year, table) for year in SELECTED_YEARS for table in TABLE_KEYS}
    assert {(e.year, e.table) for e in entries} == expected
    assert len({e.resource_id for e in entries}) == len(entries)


def test_manifest_points_to_dated_static_files_of_the_right_year():
    for e in load_manifest(MANIFEST):
        assert e.url.startswith("https://static.data.gouv.fr/resources/"), e.url
        assert e.url.endswith(f"-{e.year}.csv"), e.url


def test_missing_checksums_are_exactly_the_documented_ones():
    missing = {(e.year, e.table) for e in load_manifest(MANIFEST) if e.sha1 is None}
    assert missing == WITHOUT_SHA1


def make_local_manifest(tmp_path, content, sha1):
    served = tmp_path / "serveur" / "lieux-2025.csv"
    served.parent.mkdir()
    served.write_bytes(content)
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "table", "resource_id", "url", "size", "sha1"])
        writer.writerow([2025, "lieux", "id", served.as_uri(), len(content), sha1])
    return manifest


def test_script_downloads_and_writes_sums(tmp_path):
    content = b"Num_Acc;catr\n202500000001;3\n"
    manifest = make_local_manifest(tmp_path, content, hashlib.sha1(content).hexdigest())
    dest = tmp_path / "raw"
    assert load_script().main(["--manifest", str(manifest), "--dest", str(dest)]) == 0
    assert (dest / "2025" / "lieux.csv").read_bytes() == content
    assert "2025/lieux.csv" in (dest / SUMS_FILE).read_text()


def test_script_fails_on_bad_checksum(tmp_path):
    manifest = make_local_manifest(tmp_path, b"abc", "0" * 40)
    dest = tmp_path / "raw"
    assert load_script().main(["--manifest", str(manifest), "--dest", str(dest)]) == 1
    assert not (dest / "2025" / "lieux.csv").exists()


def test_dry_run_writes_nothing(tmp_path):
    dest = tmp_path / "raw"
    assert load_script().main(["--dry-run", "--years", "2025", "--dest", str(dest)]) == 0
    assert not dest.exists()
