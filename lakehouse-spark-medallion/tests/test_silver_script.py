"""Test de la commande `make silver` (scripts/build_silver.py) sur un fichier synthétique."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_silver.py"
BRONZE = Path(__file__).resolve().parents[1] / "scripts" / "ingest_bronze.py"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_builds_present_tables_reports_failures_and_fails_on_missing(tmp_path, capsys):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "2019").mkdir(parents=True)
    (raw / "2019" / "vehicules.csv").write_text(
        '"Num_Acc";"id_vehicule";"num_veh";"senc";"catv";"obs";"obsm";"choc";"manv";"motor";"occutc"\n'
        '"201900000001";"100 001";"A01";"1";"07";"0";"2";"1";"1";"1";""\n'
        '"201900000001";"100 002";"B01";"-1";"33";"0";"2";"8";"15";"1";"deux"\n'
        '"201900000001";"100 001";"A01";"1";"07";"0";"2";"1";"1";"1";""\n'
        '"201900000001";"100 003";"C01";"1";"07";"0";"2";"1";"1";"1";"-3"\n'
    )
    bronze_args = ["--raw", str(raw), "--lake", str(lake), "--years", "2019"]
    assert load(BRONZE, "ingest_bronze").main([*bronze_args, "--tables", "vehicules"]) == 0
    capsys.readouterr()

    script = load(SCRIPT, "build_silver")
    assert script.main(["--lake", str(lake), "--tables", "vehicules"]) == 0
    out = capsys.readouterr().out
    assert "OK     vehicules  2 lignes" in out
    assert "occutc : 1 valeur(s) illisible(s) devenue(s) NULL" in out
    assert "doublons retirés : 1 exact(s), 0 conflit(s) de clé ; 0 ligne(s) à clé vide" in out
    assert "quarantaine : 1 ligne(s)" in out
    assert "règle occutc_negatif : 1 ligne(s)" in out
    assert list((lake / "silver/vehicules/annee=2019").glob("*.parquet"))
    assert (lake / "silver/vehicules/_delta_log").is_dir()
    assert (lake / "quarantine/vehicules/_delta_log").is_dir()

    assert script.main(["--lake", str(lake), "--tables", "vehicules", "usagers"]) == 1
    assert "ÉCHEC  usagers" in capsys.readouterr().err
