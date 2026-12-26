"""Contrôle des empreintes de la couche bronze contre le manifeste.

Les fichiers sont synthétiques ; les empreintes « attendues » sont calculées
sur ces fichiers ou volontairement fausses.
"""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

import pytest

from lakehouse.bronze import ingest_file, raw_csv_path
from lakehouse.download import SourceFile, sha1_of
from lakehouse.hashcheck import DIFFERENT, SEVERAL, UNKNOWN, bronze_hashes, compare_hashes
from lakehouse.spark import build_session

ROOT = Path(__file__).resolve().parents[1]
A, B = "a" * 40, "b" * 40
RUN_AT = datetime(2026, 12, 26, 20, 0, tzinfo=UTC)


def entry(year, table, sha1):
    return SourceFile(year, table, "id", "https://example.invalid", 1, sha1)


def test_matching_hash_is_verified():
    report = compare_hashes({"2019/lieux.csv": {A}}, [entry(2019, "lieux", A)])
    assert report.ok and report.verified == ("2019/lieux.csv",)


def test_different_hash_is_a_mismatch():
    report = compare_hashes({"2019/lieux.csv": {B}}, [entry(2019, "lieux", A)])
    assert not report.ok
    [m] = report.mismatches
    assert (m.reason, m.expected, m.observed) == (DIFFERENT, A, (B,))


def test_two_hashes_for_one_file_is_a_mismatch_even_if_one_is_right():
    report = compare_hashes({"2019/lieux.csv": {A, B}}, [entry(2019, "lieux", A)])
    assert [m.reason for m in report.mismatches] == [SEVERAL]


def test_file_outside_the_manifest_is_a_mismatch():
    report = compare_hashes({"2018/lieux.csv": {A}}, [entry(2019, "lieux", A)])
    assert [m.reason for m in report.mismatches] == [UNKNOWN]
    assert report.not_ingested == ("2019/lieux.csv",)


def test_unpublished_hash_is_counted_apart_without_failing():
    report = compare_hashes({"2024/lieux.csv": {A}}, [entry(2024, "lieux", None)])
    assert report.ok and report.unverifiable == ("2024/lieux.csv",)
    assert report.verified == ()


def test_file_not_yet_ingested_is_listed_but_not_an_error():
    report = compare_hashes({}, [entry(2019, "lieux", A)])
    assert report.ok and report.not_ingested == ("2019/lieux.csv",)


@pytest.fixture(scope="module")
def spark():
    session = build_session("hashcheck-tests", "local[2]")
    yield session
    session.stop()


def ingest(spark, tmp_path, year, text):
    path = raw_csv_path(tmp_path / "raw", year, "lieux")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    ingest_file(spark, path, tmp_path / "lake", "lieux", year, ingested_at=RUN_AT)
    return path


def test_bronze_hashes_read_back_the_ingested_file_hash(spark, tmp_path):
    path = ingest(spark, tmp_path, 2019, '"Num_Acc";"catr"\n"201900000001";"3"\n')
    found = bronze_hashes(spark, tmp_path / "lake", ["lieux", "usagers"])
    assert found == {"2019/lieux.csv": {sha1_of(path)}}
    report = compare_hashes(found, [entry(2019, "lieux", sha1_of(path))])
    assert report.ok and report.verified == ("2019/lieux.csv",)


def test_file_replaced_after_download_is_detected(spark, tmp_path):
    original = ingest(spark, tmp_path, 2019, '"Num_Acc";"catr"\n"201900000001";"3"\n')
    expected = sha1_of(original)
    # Le fichier est modifié à la main dans data/raw puis rechargé en bronze.
    ingest(spark, tmp_path, 2019, '"Num_Acc";"catr"\n"201900000001";"4"\n')
    found = bronze_hashes(spark, tmp_path / "lake", ["lieux"])
    report = compare_hashes(found, [entry(2019, "lieux", expected)])
    assert [m.reason for m in report.mismatches] == [DIFFERENT]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_exits_with_1_on_a_mismatch_and_0_when_it_matches(tmp_path, capsys):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "2019").mkdir(parents=True)
    csv_file = raw / "2019" / "lieux.csv"
    csv_file.write_text('"Num_Acc";"catr"\n"201900000001";"3"\n', encoding="utf-8")
    bronze_args = ["--raw", str(raw), "--lake", str(lake), "--years", "2019", "--tables", "lieux"]
    assert load("ingest_bronze").main(bronze_args) == 0

    manifest = tmp_path / "manifest.csv"
    header = "year,table,resource_id,url,size,sha1\n"
    line = "2019,lieux,id,https://example.invalid/lieux-2019.csv,10,{}\n"
    args = ["--lake", str(lake), "--manifest", str(manifest), "--tables", "lieux"]
    script = load("check_bronze_hashes")

    manifest.write_text(header + line.format(A), encoding="utf-8")
    assert script.main(args) == 1
    assert "ÉCART  2019/lieux.csv : empreinte_differente" in capsys.readouterr().out

    manifest.write_text(header + line.format(sha1_of(csv_file)), encoding="utf-8")
    assert script.main(args) == 0
    assert "vérifiés : 1 fichier(s)" in capsys.readouterr().out
