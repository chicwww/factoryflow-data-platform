"""Test de `make history` (scripts/delta_history.py) sur une table argent synthétique."""

import importlib.util
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CSV = (
    '"Num_Acc";"id_vehicule";"num_veh";"senc";"catv";"obs";"obsm";"choc";"manv";"motor";"occutc"\n'
    '"201900000001";"100 001";"A01";"1";"07";"0";"2";"1";"1";"1";""\n'
    '"201900000001";"100 002";"B01";"1";"33";"0";"2";"8";"15";"1";""\n'
)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_prints_history_compares_versions_and_flags_missing_tables(tmp_path, capsys):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "2019").mkdir(parents=True)
    (raw / "2019" / "vehicules.csv").write_text(CSV)
    common = ["--lake", str(lake), "--tables", "vehicules"]
    assert load("ingest_bronze").main(["--raw", str(raw), "--years", "2019", *common]) == 0
    assert load("build_silver").main(common) == 0
    assert load("build_silver").main(common) == 0  # seconde construction : version 1
    capsys.readouterr()

    script = load("delta_history")
    assert script.main([*common, "--compare", "0", "1", "--vacuum"]) == 0
    out = capsys.readouterr().out
    assert "  v0  " in out and "  v1  " in out and "WRITE" in out
    assert "v0 -> v1 : 0 ajoutée(s), 0 retirée(s), 0 modifiée(s)" in out
    assert "VACUUM fait (rétention 168 h)" in out

    assert script.main(["--lake", str(lake), "--tables", "lieux"]) == 1
    assert "ABSENT lieux" in capsys.readouterr().out
