"""Historique d'une table Delta : versions, lecture dans le passé, retour arrière, nettoyage.

Chaque écriture Delta (création, `replaceWhere`, MERGE…) ajoute un commit au
journal `_delta_log` et crée une nouvelle version numérotée. Ce module sert à :
- lister les commits (`table_history`), du plus ancien au plus récent ;
- relire la table telle qu'elle était (`read_as_of`, options `versionAsOf`
  ou `timestampAsOf` de la doc Delta « Table batch reads and writes ») ;
- dire ce qui a changé entre deux versions, clé par clé (`compare_versions`) ;
- revenir à une version (`restore_version`) : RESTORE ajoute un commit, il
  n'efface pas l'historique ;
- supprimer les fichiers que plus aucune version récente n'utilise (`vacuum`).

VACUUM est la seule opération qui supprime des fichiers de données. Après lui,
une version plus ancienne que la durée de rétention ne se relit plus. Delta
refuse par défaut une rétention de moins de 7 jours (168 heures) ; on garde ce
garde-fou et on ne le lève que si l'appelant le demande explicitement.
Source : https://docs.delta.io/delta-utility/ (VACUUM, history, RESTORE).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from lakehouse.bronze import PARTITION_COLUMN
from lakehouse.merge import business_columns

DEFAULT_RETENTION_HOURS = 168  # 7 jours, valeur par défaut de Delta
RETENTION_CHECK = "spark.databricks.delta.retentionDurationCheck.enabled"


@dataclass(frozen=True)
class Commit:
    """Un commit du journal Delta, réduit à ce qu'on affiche (instant en UTC, à la milliseconde)."""

    version: int
    timestamp: str
    operation: str
    metrics: dict[str, str]


@dataclass(frozen=True)
class VersionDiff:
    """Différence entre deux versions, comptée en clés (partition comprise)."""

    added: int
    removed: int
    changed: int


def table_history(spark: SparkSession, path: Path, limit: int | None = None) -> list[Commit]:
    """Commits de la table, du plus ancien au plus récent (Delta les rend à l'envers)."""
    rows = (
        DeltaTable.forPath(spark, str(path))
        .history(limit)
        .select(
            "version",
            F.date_format("timestamp", "yyyy-MM-dd HH:mm:ss.SSS").alias("ts"),
            "operation",
            "operationMetrics",
        )
    )
    commits = [
        Commit(r["version"], r["ts"], r["operation"], dict(r["operationMetrics"] or {}))
        for r in rows.collect()
    ]
    return sorted(commits, key=lambda c: c.version)


def as_of_option(version: int | None = None, timestamp: str | None = None) -> tuple[str, str]:
    """Option de lecture Delta : exactement une version ou un instant, pas les deux."""
    if (version is None) == (timestamp is None):
        raise ValueError("donner soit une version, soit un instant (timestamp)")
    if version is not None:
        if version < 0:
            raise ValueError(f"version négative : {version}")
        return "versionAsOf", str(version)
    return "timestampAsOf", timestamp


def read_as_of(
    spark: SparkSession, path: Path, version: int | None = None, timestamp: str | None = None
) -> DataFrame:
    """La table telle qu'elle était à une version ou à un instant donné."""
    key, value = as_of_option(version, timestamp)
    return spark.read.format("delta").option(key, value).load(str(path))


def compare_versions(
    spark: SparkSession, path: Path, old: int, new: int, keys: Sequence[str]
) -> VersionDiff:
    """Clés ajoutées, retirées, et clés présentes des deux côtés dont une colonne métier a changé.

    Les colonnes de traçabilité ne comptent pas : un même contenu rechargé n'est pas un changement.
    """
    group = [PARTITION_COLUMN, *keys]
    before, after = read_as_of(spark, path, old), read_as_of(spark, path, new)
    added = after.join(before, group, "left_anti").count()
    removed = before.join(after, group, "left_anti").count()
    columns = business_columns(after.columns, keys)
    if not columns:
        return VersionDiff(added, removed, 0)
    differs = reduce(
        lambda a, b: a | b, (~F.col(f"a.{c}").eqNullSafe(F.col(f"b.{c}")) for c in columns)
    )
    both = before.alias("b").join(after.alias("a"), group, "inner")
    return VersionDiff(added, removed, both.where(differs).count())


def restore_version(spark: SparkSession, path: Path, version: int) -> int:
    """Remet la table dans l'état de `version` et renvoie le numéro du commit RESTORE créé."""
    table = DeltaTable.forPath(spark, str(path))
    known = {c.version for c in table_history(spark, path)}
    if version not in known:
        raise ValueError(f"version {version} absente de l'historique ({sorted(known)})")
    table.restoreToVersion(version)
    return table.history(1).first()["version"]


def check_retention(hours: float, allow_short: bool = False) -> float:
    """Refuse une rétention négative, ou de moins de 7 jours sauf demande explicite."""
    if hours < 0:
        raise ValueError(f"rétention négative : {hours}")
    if hours < DEFAULT_RETENTION_HOURS and not allow_short:
        raise ValueError(
            f"rétention de {hours} h inférieure à {DEFAULT_RETENTION_HOURS} h : "
            "les versions plus anciennes ne seraient plus relisibles (allow_short=True pour forcer)"
        )
    return hours


def vacuum(
    spark: SparkSession,
    path: Path,
    retention_hours: float = DEFAULT_RETENTION_HOURS,
    allow_short: bool = False,
) -> None:
    """Supprime les fichiers inutiles aux versions plus récentes que `retention_hours`.

    Avec `allow_short`, le contrôle de Delta est levé le temps de l'appel seulement,
    puis remis à sa valeur précédente.
    """
    hours = check_retention(retention_hours, allow_short)
    table = DeltaTable.forPath(spark, str(path))
    if hours >= DEFAULT_RETENTION_HOURS:
        table.vacuum(hours)
        return
    previous = spark.conf.get(RETENTION_CHECK, "true")
    spark.conf.set(RETENTION_CHECK, "false")
    try:
        table.vacuum(hours)
    finally:
        spark.conf.set(RETENTION_CHECK, previous)
