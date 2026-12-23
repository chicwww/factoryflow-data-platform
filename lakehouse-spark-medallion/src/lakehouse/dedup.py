"""Dédoublonnage de la couche argent : une seule ligne par clé métier.

Deux sortes de doublons sont distinguées et comptées séparément :
- doublon exact : toutes les colonnes métier sont identiques (seule la
  traçabilité peut changer) ; on garde une ligne, rien n'est perdu ;
- conflit de clé : même clé (par ex. même num_acc) mais contenu différent ;
  on garde la ligne ingérée le plus récemment, et on compte ces cas car ils
  signalent un problème de source à examiner.

Le choix de la ligne gardée est déterministe : `dropDuplicates` ne dit pas
laquelle il garde (docstring PySpark 4.3.0), on utilise donc `row_number`
sur une fenêtre ordonnée par `_ingested_at`, `_source_file`, puis le contenu.

Une ligne dont une colonne de clé est NULL n'est pas dédoublonnée : elle est
laissée telle quelle et comptée. Depuis le jour 34, la règle de qualité
« cle_manquante » l'envoie en quarantaine avant le dédoublonnage, et
`conflict_losers` rend les lignes écartées d'un conflit de clé pour qu'elles
soient conservées en quarantaine au lieu d'être perdues.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

from lakehouse.bronze import INGESTED_AT, LINEAGE_COLUMNS, SOURCE_FILE


@dataclass(frozen=True)
class DedupReport:
    """Bilan du dédoublonnage d'une table."""

    rows_in: int
    exact_duplicates: int
    key_conflicts: int
    null_keys: int

    @property
    def rows_out(self) -> int:
        return self.rows_in - self.exact_duplicates - self.key_conflicts


def business_columns(df: DataFrame) -> list[str]:
    """Colonnes comparées pour décider qu'une ligne est un doublon exact."""
    return [c for c in df.columns if c not in LINEAGE_COLUMNS]


def _keys_present(keys: Sequence[str]) -> Column:
    condition = F.lit(True)
    for key in keys:
        condition = condition & F.col(key).isNotNull()
    return condition


def _check_keys(df: DataFrame, keys: Sequence[str]) -> None:
    if not keys:
        raise ValueError("au moins une colonne de clé est nécessaire")
    absent = [k for k in keys if k not in df.columns]
    if absent:
        raise ValueError(f"colonnes de clé absentes : {absent}")


def _latest_first(df: DataFrame, keys: Sequence[str]) -> Window:
    """Fenêtre par clé : la ligne la plus récente d'abord, puis un ordre fixe."""
    order: list[Column] = [
        F.col(c).desc_nulls_last() for c in (INGESTED_AT, SOURCE_FILE) if c in df.columns
    ]
    order += [F.col(c).asc_nulls_last() for c in business_columns(df)]
    return Window.partitionBy(*keys).orderBy(*order)


def deduplicate(df: DataFrame, keys: Sequence[str]) -> DataFrame:
    """Une ligne par clé (la plus récente) ; les lignes à clé NULL passent sans changement."""
    _check_keys(df, keys)
    with_key = df.where(_keys_present(keys))
    without_key = df.where(~_keys_present(keys))
    kept = (
        with_key.withColumn("_rang", F.row_number().over(_latest_first(df, keys)))
        .where(F.col("_rang") == 1)
        .drop("_rang")
    )
    return kept.unionByName(without_key)


def duplicate_report(df: DataFrame, keys: Sequence[str]) -> DedupReport:
    """Compte les doublons exacts, les conflits de clé et les clés NULL.

    `distinct()` considère deux NULL comme égaux ; `count_distinct` ignorerait
    les lignes contenant un NULL : on compte donc avec `distinct().count()`.
    """
    _check_keys(df, keys)
    with_key = df.where(_keys_present(keys))
    rows_in, keyed = df.count(), with_key.count()
    distinct_rows = with_key.select(*business_columns(df)).distinct().count()
    distinct_keys = with_key.select(*keys).distinct().count()
    return DedupReport(
        rows_in=rows_in,
        exact_duplicates=keyed - distinct_rows,
        key_conflicts=distinct_rows - distinct_keys,
        null_keys=rows_in - keyed,
    )


def conflict_losers(df: DataFrame, keys: Sequence[str]) -> DataFrame:
    """Lignes écartées par `deduplicate` dont le contenu diffère de la ligne gardée.

    Un contenu écarté plusieurs fois n'apparaît qu'une fois (la version ingérée
    le plus récemment) : le nombre de lignes rendues est égal à `key_conflicts`.
    """
    _check_keys(df, keys)
    content = F.struct(*business_columns(df))
    by_key = _latest_first(df, keys)
    by_content = _latest_first(df, business_columns(df))
    ranked = df.where(_keys_present(keys)).withColumns(
        {
            "_rang": F.row_number().over(by_key),
            "_gagnant": F.first(content).over(by_key),
            "_copie": F.row_number().over(by_content),
        }
    )
    losers = ranked.where(
        (F.col("_rang") > 1) & ~content.eqNullSafe(F.col("_gagnant")) & (F.col("_copie") == 1)
    )
    return losers.drop("_rang", "_gagnant", "_copie")
