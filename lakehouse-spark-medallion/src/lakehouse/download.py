"""Téléchargement reproductible des fichiers sources, avec somme de contrôle.

Principe : on écrit d'abord dans un fichier temporaire `.part`, on calcule le
SHA-1 pendant l'écriture, on vérifie la taille et l'empreinte attendues, puis
on renomme avec os.replace (atomique sous POSIX). Un fichier final présent sur
le disque est donc toujours complet et vérifié.

Le SHA-1 est l'empreinte publiée par data.gouv.fr dans le champ `checksum` de
chaque ressource : on vérifie ce que le producteur annonce. Ce n'est pas une
protection contre un attaquant (SHA-1 n'est plus sûr pour cela), seulement
contre un fichier tronqué, corrompu ou remplacé sans prévenir.
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from lakehouse.source import TABLE_KEYS, check_year

CHUNK_SIZE = 1024 * 1024
SHA1_PATTERN = re.compile(r"[0-9a-f]{40}")
MANIFEST_COLUMNS = ("year", "table", "resource_id", "url", "size", "sha1")
SUMS_FILE = "SHA1SUMS"


class ChecksumError(RuntimeError):
    """Le fichier reçu ne correspond pas à la taille ou à l'empreinte attendues."""


@dataclass(frozen=True)
class SourceFile:
    """Une ligne du manifeste : un fichier CSV d'une table pour une année."""

    year: int
    table: str
    resource_id: str
    url: str
    size: int
    sha1: str | None  # None quand data.gouv.fr ne publie pas d'empreinte

    @property
    def relative_path(self) -> Path:
        return Path(str(self.year)) / f"{self.table}.csv"


def parse_row(row: dict[str, str]) -> SourceFile:
    """Valide une ligne du manifeste et la convertit."""
    year = check_year(int(row["year"]))
    table = row["table"]
    if table not in TABLE_KEYS:
        raise ValueError(f"table inconnue dans le manifeste : {table!r}")
    sha1 = row["sha1"].strip().lower() or None
    if sha1 is not None and not SHA1_PATTERN.fullmatch(sha1):
        raise ValueError(f"empreinte SHA-1 invalide pour {year}/{table} : {sha1!r}")
    size = int(row["size"])
    if size <= 0:
        raise ValueError(f"taille invalide pour {year}/{table} : {size}")
    return SourceFile(year, table, row["resource_id"], row["url"], size, sha1)


def load_manifest(path: Path) -> list[SourceFile]:
    """Lit le manifeste CSV et refuse les doublons (année, table)."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != MANIFEST_COLUMNS:
            raise ValueError(f"colonnes attendues : {', '.join(MANIFEST_COLUMNS)}")
        entries = [parse_row(row) for row in reader]
    seen = set()
    for entry in entries:
        key = (entry.year, entry.table)
        if key in seen:
            raise ValueError(f"doublon dans le manifeste : {key}")
        seen.add(key)
    return entries


def sha1_of(path: Path) -> str:
    """Empreinte SHA-1 d'un fichier, lue par blocs (hashlib.file_digest, Python 3.11+)."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha1").hexdigest()


def is_valid(path: Path, entry: SourceFile) -> bool:
    """Vrai si le fichier existe avec la bonne taille et, si elle est connue, la bonne empreinte."""
    if not path.is_file() or path.stat().st_size != entry.size:
        return False
    return entry.sha1 is None or sha1_of(path) == entry.sha1


def fetch(
    entry: SourceFile,
    dest_dir: Path,
    opener: Callable = urllib.request.urlopen,
) -> tuple[Path, str, bool]:
    """Télécharge un fichier s'il manque ou s'il est invalide.

    Renvoie (chemin, empreinte, téléchargé ?). Lève ChecksumError sans laisser
    de fichier partiel si la taille ou l'empreinte reçue ne correspond pas.
    """
    target = dest_dir / entry.relative_path
    if is_valid(target, entry):
        return target, entry.sha1 or sha1_of(target), False

    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".csv.part")
    digest = hashlib.sha1()
    size = 0
    try:
        with opener(entry.url) as response, partial.open("wb") as out:
            while chunk := response.read(CHUNK_SIZE):
                out.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        received = digest.hexdigest()
        if size != entry.size:
            raise ChecksumError(f"{entry.url} : {size} octets reçus, {entry.size} attendus")
        if entry.sha1 is not None and received != entry.sha1:
            raise ChecksumError(f"{entry.url} : SHA-1 {received}, attendu {entry.sha1}")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return target, received, True


def write_sums(dest_dir: Path, sums: Iterable[tuple[str, Path]]) -> Path:
    """Met à jour SHA1SUMS au format de `sha1sum -c` (chemins relatifs, triés).

    Les lignes des fichiers non concernés par cet appel sont conservées, pour
    qu'un téléchargement partiel (une seule année) n'efface pas les autres.
    """
    sums_path = dest_dir / SUMS_FILE
    known: dict[str, str] = {}
    if sums_path.is_file():
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            digest, _, name = line.partition("  ")
            known[name] = digest
    for digest, path in sums:
        known[path.relative_to(dest_dir).as_posix()] = digest
    lines = [f"{digest}  {name}" for name, digest in sorted(known.items())]
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sums_path
