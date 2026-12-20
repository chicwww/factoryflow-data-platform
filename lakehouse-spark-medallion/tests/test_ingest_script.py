"""Test de la commande `make bronze` (scripts/ingest_bronze.py) sur des fichiers synthétiques."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest_bronze.py"


def load_script():
    spec = importlib.util.spec_from_file_location("ingest_bronze", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_loads_present_files_and_fails_on_missing_ones(tmp_path, capsys):
    raw = tmp_path / "raw"
    (raw / "2019").mkdir(parents=True)
    (raw / "2019" / "lieux.csv").write_text('"Num_Acc";"catr"\n"201900000001";"3"\n')
    args = ["--raw", str(raw), "--lake", str(tmp_path / "lake"), "--years", "2019"]

    script = load_script()
    assert script.main([*args, "--tables", "lieux"]) == 0
    out = capsys.readouterr().out
    assert "OK     2019/lieux  1 lignes, 2 colonnes, sha1 " in out
    assert "Lot du " in out
    assert list((tmp_path / "lake/bronze/lieux/annee=2019").glob("*.parquet"))

    assert script.main([*args, "--tables", "lieux", "usagers"]) == 1
    assert "ÉCHEC  2019/usagers" in capsys.readouterr().err


def test_every_file_of_a_run_gets_the_same_ingestion_instant(tmp_path):
    from pyspark.sql import SparkSession

    raw = tmp_path / "raw"
    for table in ("lieux", "usagers"):
        (raw / "2019").mkdir(parents=True, exist_ok=True)
        (raw / "2019" / f"{table}.csv").write_text('"Num_Acc";"x"\n"201900000001";"1"\n')
    lake = tmp_path / "lake"
    args = ["--raw", str(raw), "--lake", str(lake), "--years", "2019"]
    assert load_script().main([*args, "--tables", "lieux", "usagers"]) == 0

    spark = SparkSession.builder.master("local[1]").getOrCreate()
    try:
        instants = {
            spark.read.parquet(str(lake / "bronze" / t)).select("_ingested_at").first()[0]
            for t in ("lieux", "usagers")
        }
    finally:
        spark.stop()
    assert len(instants) == 1
