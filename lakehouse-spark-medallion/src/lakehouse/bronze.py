"""Couche bronze : copie brute des fichiers CSV en Parquet.

Règles de la couche :
- aucune conversion de type : toutes les colonnes restent des chaînes, comme
  dans le fichier (un code commune « 01001 » garde son zéro, un département
  « 2A » reste « 2A ») ; le typage est le travail de la couche argent ;
- noms de colonnes d'origine, sans renommage ;
- une ligne mal formée arrête l'ingestion (mode FAILFAST) au lieu d'être
  remplie de valeurs nulles sans prévenir ;
- une table par source, partitionnée par année : réingérer une année
  remplace seulement cette année (écrasement dynamique des partitions).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from py4j.protocol import Py4JJavaError
from pyspark.errors import PySparkException
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from lakehouse.layers import table_path
from lakehouse.source import TABLE_KEYS, check_year

PARTITION_COLUMN = "annee"

# Options de lecture (documentation Spark 4.3.0, « CSV Files »).
# Séparateur et encodage des fichiers BAAC : à confirmer au premier vrai téléchargement.
CSV_OPTIONS: dict[str, str] = {
    "header": "true",
    "sep": ";",
    "encoding": "UTF-8",
    "quote": '"',
    "inferSchema": "false",
    "mode": "FAILFAST",
}


class BronzeIngestError(RuntimeError):
    """Le fichier n'a pas pu être copié (ligne mal formée, encodage, etc.)."""


@dataclass(frozen=True)
class IngestResult:
    """Ce qui a été chargé pour un fichier : de quoi vérifier et journaliser."""

    table: str
    year: int
    rows: int
    columns: int
    source: Path


def raw_csv_path(raw_dir: str | Path, year: int, table: str) -> Path:
    """Emplacement d'un fichier téléchargé : <raw_dir>/<année>/<table>.csv."""
    return Path(raw_dir) / str(year) / f"{table}.csv"


def read_raw_csv(
    spark: SparkSession, path: str | Path, options: dict[str, str] | None = None
) -> DataFrame:
    """Lit un CSV en gardant toutes les colonnes en chaînes de caractères."""
    reader = spark.read
    for key, value in {**CSV_OPTIONS, **(options or {})}.items():
        reader = reader.option(key, value)
    return reader.csv(str(path))


def ingest_file(
    spark: SparkSession,
    csv_path: str | Path,
    lake_root: str | Path,
    table: str,
    year: int,
    options: dict[str, str] | None = None,
) -> IngestResult:
    """Copie un fichier dans bronze/<table>/annee=<année>/ et renvoie le bilan."""
    if table not in TABLE_KEYS:
        raise ValueError(f"table inconnue : {table!r}")
    check_year(year)
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"fichier source absent : {csv_path}")

    df = read_raw_csv(spark, csv_path, options)
    if PARTITION_COLUMN in df.columns:
        raise ValueError(f"la source contient déjà une colonne {PARTITION_COLUMN!r}")

    try:
        (
            df.withColumn(PARTITION_COLUMN, F.lit(year))
            .write.mode("overwrite")
            .option("partitionOverwriteMode", "dynamic")
            .partitionBy(PARTITION_COLUMN)
            .parquet(str(table_path(lake_root, "bronze", table)))
        )
        rows = df.count()
    except (Py4JJavaError, PySparkException) as exc:
        raise BronzeIngestError(f"ingestion impossible : {csv_path} ({table}, {year})") from exc
    return IngestResult(table, year, rows, len(df.columns), csv_path)


def ingest_all(
    spark: SparkSession,
    raw_dir: str | Path,
    lake_root: str | Path,
    years: Iterable[int],
    tables: Iterable[str] = tuple(TABLE_KEYS),
) -> list[IngestResult]:
    """Ingère chaque couple (année, table) ; s'arrête au premier fichier absent ou invalide."""
    tables = tuple(tables)
    return [
        ingest_file(spark, raw_csv_path(raw_dir, year, table), lake_root, table, year)
        for year in years
        for table in tables
    ]
