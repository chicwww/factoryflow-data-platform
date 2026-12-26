"""Mise à jour incrémentale d'une table argent avec MERGE (Delta Lake).

Le jour 36 remplace des années entières (`replaceWhere`). Quand data.gouv.fr
republie un fichier corrigé, il est plus juste de ne toucher que les lignes
qui ont changé : c'est le rôle de MERGE (« upsert »).

Règles choisies pour le projet :
- les lignes sont rapprochées sur la clé métier et la partition `annee`
  (la partition dans la condition permet à Delta de ne lire que ces années) ;
- une ligne trouvée n'est mise à jour que si une colonne métier a changé ;
  la comparaison `<=>` traite NULL = NULL comme égal. Une ligne identique
  garde sa traçabilité d'origine (`_ingested_at`, `_source_file`…) ;
- une clé absente de la table est insérée ;
- une ligne de la table absente du lot n'est pas supprimée : un lot partiel
  ne doit rien effacer. La suppression reste le travail de `write_years`.

Delta refuse un MERGE où plusieurs lignes du lot correspondent à la même
ligne de la table (doc Delta Lake, « Table deletes, updates, and merges »).
On vérifie donc avant l'écriture que le lot n'a ni clé en double ni clé vide,
pour donner un message clair au lieu de l'erreur Spark.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from lakehouse.bronze import LINEAGE_COLUMNS, PARTITION_COLUMN

TARGET, SOURCE = "cible", "lot"


@dataclass(frozen=True)
class MergeResult:
    """Bilan d'un MERGE : lignes insérées, mises à jour, laissées telles quelles."""

    inserted: int
    updated: int
    unchanged: int
    version: int


def _quoted(column: str) -> str:
    return f"`{column}`"


def match_condition(keys: Sequence[str]) -> str:
    """Condition de rapprochement : partition puis colonnes de la clé."""
    if not keys:
        raise ValueError("clé métier vide")
    columns = [PARTITION_COLUMN, *keys]
    return " AND ".join(f"{TARGET}.{_quoted(c)} = {SOURCE}.{_quoted(c)}" for c in columns)


def business_columns(columns: Sequence[str], keys: Sequence[str]) -> list[str]:
    """Colonnes comparées pour savoir si une ligne a changé (hors clé, partition, traçabilité)."""
    ignored = {*keys, PARTITION_COLUMN, *LINEAGE_COLUMNS}
    return [c for c in columns if c not in ignored]


def changed_condition(columns: Sequence[str]) -> str:
    """Vrai si au moins une colonne diffère ; NULL et NULL sont considérés égaux."""
    if not columns:
        raise ValueError("aucune colonne métier à comparer")
    return " OR ".join(f"NOT ({TARGET}.{_quoted(c)} <=> {SOURCE}.{_quoted(c)})" for c in columns)


def check_batch_keys(batch: DataFrame, keys: Sequence[str]) -> None:
    """Refuse un lot avec une clé vide ou une clé présente deux fois dans la même année."""
    group = [PARTITION_COLUMN, *keys]
    any_null = reduce(lambda a, b: a | b, (F.col(k).isNull() for k in keys))
    null_keys = batch.where(any_null).count()
    if null_keys:
        raise ValueError(f"{null_keys} ligne(s) du lot sans clé complète")
    repeated = batch.groupBy(*group).count().where(F.col("count") > 1).count()
    if repeated:
        raise ValueError(f"{repeated} clé(s) en double dans le lot : dédoublonner avant le MERGE")


def _merge_metrics(table: DeltaTable) -> tuple[int, dict[str, str]]:
    last = table.history(1).select("version", "operation", "operationMetrics").first()
    if last["operation"] != "MERGE":
        raise RuntimeError(f"dernière opération inattendue : {last['operation']}")
    return last["version"], last["operationMetrics"]


def merge_into(
    spark: SparkSession, batch: DataFrame, path: Path, keys: Sequence[str]
) -> MergeResult:
    """Applique le lot `batch` à la table Delta `path` : insère, met à jour, ne supprime rien.

    Si la table n'existe pas encore, elle est créée (partitionnée par `annee`).
    """
    check_batch_keys(batch, keys)
    total = batch.count()
    if not DeltaTable.isDeltaTable(spark, str(path)):
        batch.write.format("delta").partitionBy(PARTITION_COLUMN).save(str(path))
        version = DeltaTable.forPath(spark, str(path)).history(1).first()["version"]
        return MergeResult(total, 0, 0, version)
    table = DeltaTable.forPath(spark, str(path))
    changed = changed_condition(business_columns(batch.columns, keys))
    (
        table.alias(TARGET)
        .merge(batch.alias(SOURCE), match_condition(keys))
        .whenMatchedUpdateAll(condition=changed)
        .whenNotMatchedInsertAll()
        .execute()
    )
    version, metrics = _merge_metrics(table)
    inserted = int(metrics.get("numTargetRowsInserted", 0))
    updated = int(metrics.get("numTargetRowsUpdated", 0))
    return MergeResult(inserted, updated, total - inserted - updated, version)
