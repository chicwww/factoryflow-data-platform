import hashlib
import shutil
import subprocess

import pytest

from lakehouse.download import (
    MANIFEST_COLUMNS,
    SUMS_FILE,
    ChecksumError,
    SourceFile,
    fetch,
    load_manifest,
    write_sums,
)

CONTENT = b"Num_Acc;jour;mois;an\n201900000001;30;11;2019\n"


@pytest.fixture
def source(tmp_path):
    """Un faux fichier source servi par une URL file:// (aucun accès réseau)."""
    path = tmp_path / "serveur" / "caract-2019.csv"
    path.parent.mkdir()
    path.write_bytes(CONTENT)
    return path


def entry_for(path, **overrides):
    values = dict(
        year=2019,
        table="caracteristiques",
        resource_id="test",
        url=path.as_uri(),
        size=len(CONTENT),
        sha1=hashlib.sha1(CONTENT).hexdigest(),
    )
    values.update(overrides)
    return SourceFile(**values)


def test_fetch_writes_verified_file(source, tmp_path):
    dest = tmp_path / "raw"
    path, digest, downloaded = fetch(entry_for(source), dest)
    assert downloaded
    assert path == dest / "2019" / "caracteristiques.csv"
    assert path.read_bytes() == CONTENT
    assert digest == hashlib.sha1(CONTENT).hexdigest()


def test_second_fetch_does_not_open_the_url(source, tmp_path):
    entry = entry_for(source)
    fetch(entry, tmp_path / "raw")

    def opener_must_not_be_called(url):
        raise AssertionError("le fichier valide aurait dû être réutilisé")

    _, _, downloaded = fetch(entry, tmp_path / "raw", opener=opener_must_not_be_called)
    assert not downloaded


def test_corrupted_local_file_is_downloaded_again(source, tmp_path):
    entry = entry_for(source)
    path, _, _ = fetch(entry, tmp_path / "raw")
    path.write_bytes(CONTENT.replace(b"30", b"31"))  # même taille, contenu différent
    _, _, downloaded = fetch(entry, tmp_path / "raw")
    assert downloaded
    assert path.read_bytes() == CONTENT


@pytest.mark.parametrize(
    "override",
    [{"sha1": "0" * 40}, {"size": len(CONTENT) + 1}],
    ids=["mauvaise-empreinte", "mauvaise-taille"],
)
def test_mismatch_raises_and_leaves_no_file(source, tmp_path, override):
    dest = tmp_path / "raw"
    with pytest.raises(ChecksumError):
        fetch(entry_for(source, **override), dest)
    assert list((dest / "2019").iterdir()) == []


def test_unknown_checksum_is_computed_and_returned(source, tmp_path):
    _, digest, downloaded = fetch(entry_for(source, sha1=None), tmp_path / "raw")
    assert downloaded
    assert digest == hashlib.sha1(CONTENT).hexdigest()


@pytest.mark.skipif(shutil.which("sha1sum") is None, reason="sha1sum absent")
def test_sums_file_is_readable_by_sha1sum(source, tmp_path):
    dest = tmp_path / "raw"
    path, digest, _ = fetch(entry_for(source), dest)
    write_sums(dest, [(digest, path)])
    result = subprocess.run(["sha1sum", "-c", SUMS_FILE], cwd=dest, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def write_manifest(tmp_path, rows):
    path = tmp_path / "manifest.csv"
    lines = [",".join(MANIFEST_COLUMNS)] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


GOOD_ROW = ("2019", "lieux", "id", "https://exemple.invalid/l.csv", "10", "a" * 40)


def test_manifest_accepts_empty_checksum(tmp_path):
    row = GOOD_ROW[:5] + ("",)
    [entry] = load_manifest(write_manifest(tmp_path, [row]))
    assert entry.sha1 is None


@pytest.mark.parametrize(
    "row",
    [
        ("2018",) + GOOD_ROW[1:],
        GOOD_ROW[:1] + ("routes",) + GOOD_ROW[2:],
        GOOD_ROW[:5] + ("xyz",),
        GOOD_ROW[:4] + ("0",) + GOOD_ROW[5:],
    ],
    ids=["annee-hors-perimetre", "table-inconnue", "empreinte-invalide", "taille-nulle"],
)
def test_manifest_rejects_invalid_rows(tmp_path, row):
    with pytest.raises(ValueError):
        load_manifest(write_manifest(tmp_path, [row]))


def test_manifest_rejects_duplicates(tmp_path):
    with pytest.raises(ValueError, match="doublon"):
        load_manifest(write_manifest(tmp_path, [GOOD_ROW, GOOD_ROW]))


def test_sums_keep_lines_of_files_not_downloaded_this_time(tmp_path):
    dest = tmp_path / "raw"
    (dest / "2019").mkdir(parents=True)
    (dest / "2020").mkdir()
    write_sums(dest, [("a" * 40, dest / "2019" / "lieux.csv")])
    write_sums(dest, [("b" * 40, dest / "2020" / "lieux.csv")])
    lines = (dest / SUMS_FILE).read_text().splitlines()
    assert lines == [f"{'a' * 40}  2019/lieux.csv", f"{'b' * 40}  2020/lieux.csv"]
