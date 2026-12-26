"""Contrôle de la couche bronze : l'empreinte des fichiers chargés est-elle celle du manifeste ?

Le téléchargement (module `download`) vérifie déjà le SHA-1 publié par data.gouv.fr.
Mais rien n'empêchait jusqu'ici de charger en bronze un fichier remplacé à la main
dans data/raw après le téléchargement. La couche bronze garde, ligne par ligne,
`_source_file` et `_source_sha1` (jour 31) : on les compare ici au manifeste.

Quatre cas sont distingués :
- `empreinte_differente` : le fichier chargé n'est pas celui du manifeste (erreur) ;
- `plusieurs_empreintes` : un même fichier apparaît en bronze avec deux empreintes,
  signe d'un mélange de lots dans une partition (erreur) ;
- `hors_manifeste` : un fichier chargé qui ne figure pas dans le manifeste (erreur) ;
- empreinte non publiée (sha1 vide dans le manifeste) : impossible à vérifier,
  compté à part sans être une erreur. Un fichier du manifeste pas encore chargé
  n'est pas une erreur non plus, il est seulement listé.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from pyspark.sql import SparkSession

from lakehouse.bronze import SOURCE_FILE, SOURCE_SHA1
from lakehouse.download import SourceFile
from lakehouse.layers import table_path

DIFFERENT, SEVERAL, UNKNOWN = "empreinte_differente", "plusieurs_empreintes", "hors_manifeste"


@dataclass(frozen=True)
class HashMismatch:
    """Un fichier de la couche bronze qui ne correspond pas au manifeste."""

    source_file: str
    reason: str
    expected: str | None
    observed: tuple[str, ...]


@dataclass(frozen=True)
class HashReport:
    """Bilan du contrôle : fichiers vérifiés, écarts, fichiers invérifiables ou absents."""

    verified: tuple[str, ...] = ()
    mismatches: tuple[HashMismatch, ...] = ()
    unverifiable: tuple[str, ...] = ()
    not_ingested: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.mismatches


def compare_hashes(
    observed: Mapping[str, Iterable[str]], entries: Iterable[SourceFile]
) -> HashReport:
    """Compare les empreintes vues en bronze (fichier -> empreintes) au manifeste."""
    expected = {e.relative_path.as_posix(): e.sha1 for e in entries}
    seen = {name: tuple(sorted(set(hashes))) for name, hashes in observed.items()}
    verified, mismatches, unverifiable = [], [], []
    for name, hashes in sorted(seen.items()):
        if name not in expected:
            mismatches.append(HashMismatch(name, UNKNOWN, None, hashes))
        elif len(hashes) > 1:
            mismatches.append(HashMismatch(name, SEVERAL, expected[name], hashes))
        elif expected[name] is None:
            unverifiable.append(name)
        elif hashes[0] != expected[name]:
            mismatches.append(HashMismatch(name, DIFFERENT, expected[name], hashes))
        else:
            verified.append(name)
    missing = tuple(sorted(set(expected) - set(seen)))
    return HashReport(tuple(verified), tuple(mismatches), tuple(unverifiable), missing)


def bronze_hashes(
    spark: SparkSession, lake_root: str | Path, tables: Iterable[str]
) -> dict[str, set[str]]:
    """Empreintes distinctes par fichier source, lues dans bronze/<table> (Parquet).

    Une table absente de la couche bronze est ignorée : ses fichiers apparaîtront
    comme « pas encore chargés » dans le bilan.
    """
    found: dict[str, set[str]] = {}
    for table in tables:
        path = table_path(lake_root, "bronze", table)
        if not path.is_dir():
            continue
        pairs = spark.read.parquet(str(path)).select(SOURCE_FILE, SOURCE_SHA1).distinct()
        for row in pairs.collect():
            found.setdefault(row[SOURCE_FILE], set()).add(row[SOURCE_SHA1])
    return found
