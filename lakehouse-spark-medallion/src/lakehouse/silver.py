"""Couche argent : colonnes typées et nettoyées à partir de la couche bronze.

Règles de la couche (jour 32) :
- noms de colonnes en minuscules (« Num_Acc » devient « num_acc ») ;
- texte : espaces retirés en début et fin, chaîne vide transformée en NULL ;
- identifiants et codes géographiques (num_acc, dep, com…) restent du texte :
  « 2A » ou « 01001 » ne sont pas des nombres ;
- codes et quantités : conversion avec `try_cast`, jamais `cast`. Spark 4 active
  le mode ANSI par défaut, et `cast` arrête tout le traitement à la première
  valeur illisible ; `try_cast` rend NULL et on compte ces échecs ;
- « -1 » signifie « non renseigné » pour les codes (description ONISR) : NULL ;
- nombres à virgule décimale (« 47,0920 ») : la virgule devient un point ;
- caracteristiques : date de l'accident (`date_accident`) et heure (`heure`,
  `minute`) construites à partir de jour, mois, an et hrmn.

Les colonnes de traçabilité de la couche bronze et la partition `annee` sont
gardées telles quelles. `build_silver` applique ensuite les règles de qualité
(module `quality`, jour 34) : les lignes rejetées et les lignes écartées d'un
conflit de clé vont dans quarantine/<table> avec leur motif ; les lignes
correctes sont dédoublonnées sur leur clé métier (module `dedup`, jour 33).
"""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from lakehouse.bronze import LINEAGE_COLUMNS, PARTITION_COLUMN
from lakehouse.dedup import DedupReport, conflict_losers, deduplicate, duplicate_report
from lakehouse.layers import quarantine_path, table_path
from lakehouse.quality import MOTIFS, apply_rules, rules_for
from lakehouse.source import TABLE_KEYS

TEXT, CODE, INT, DECIMAL = "text", "code", "int", "decimal"

# Type de chaque colonne en argent, d'après la description ONISR des bases
# (édition du 23 oct. 2024, variables 2019 et suivantes). Noms déjà en minuscules.
SILVER_COLUMNS: dict[str, dict[str, str]] = {
    "caracteristiques": {
        "num_acc": TEXT, "jour": INT, "mois": INT, "an": INT, "hrmn": TEXT,
        "lum": CODE, "dep": TEXT, "com": TEXT, "agg": CODE, "int": CODE,
        "atm": CODE, "col": CODE, "adr": TEXT, "lat": DECIMAL, "long": DECIMAL,
    },
    "lieux": {
        "num_acc": TEXT, "catr": CODE, "voie": TEXT, "v1": TEXT, "v2": TEXT,
        "circ": CODE, "nbv": INT, "vosp": CODE, "prof": CODE, "pr": CODE,
        "pr1": CODE, "plan": CODE, "lartpc": DECIMAL, "larrout": DECIMAL,
        "surf": CODE, "infra": CODE, "situ": CODE, "vma": INT,
    },
    "vehicules": {
        "num_acc": TEXT, "id_vehicule": TEXT, "num_veh": TEXT, "senc": CODE,
        "catv": CODE, "obs": CODE, "obsm": CODE, "choc": CODE, "manv": CODE,
        "motor": CODE, "occutc": INT,
    },
    "usagers": {
        "num_acc": TEXT, "id_usager": TEXT, "id_vehicule": TEXT, "num_veh": TEXT,
        "place": CODE, "catu": CODE, "grav": CODE, "sexe": CODE, "an_nais": INT,
        "trajet": CODE, "secu1": CODE, "secu2": CODE, "secu3": CODE,
        "locp": CODE, "actp": TEXT, "etatp": CODE,
    },
}  # fmt: skip

# Nom d'identifiant qui pourrait remplacer Num_Acc dans certains fichiers récents :
# absent de la description ONISR 2005-2023, à confirmer au premier vrai téléchargement.
COLUMN_ALIASES = {"accident_id": "num_acc"}

# Valeurs « non renseigné » : -1 pour tous les codes ; pour trajet, 0 aussi (ONISR).
MISSING_CODES: dict[str, tuple[int, ...]] = {"trajet": (-1, 0)}
DEFAULT_MISSING = (-1,)


def normalize_name(name: str) -> str:
    """Nom de colonne en minuscules, avec l'alias éventuel appliqué."""
    lowered = name.strip().lower()
    return COLUMN_ALIASES.get(lowered, lowered)


def clean_text(col: Column) -> Column:
    """Espaces retirés ; une chaîne vide devient NULL."""
    trimmed = F.trim(col)
    return F.when(trimmed == "", None).otherwise(trimmed)


def to_decimal(col: Column) -> Column:
    """« 47,0920 » devient 47.092 ; une valeur illisible devient NULL."""
    return F.regexp_replace(clean_text(col), ",", ".").try_cast("double")


def to_code(col: Column, missing: Iterable[int] = DEFAULT_MISSING) -> Column:
    """Code entier ; les valeurs « non renseigné » deviennent NULL."""
    value = clean_text(col).try_cast("int")
    return F.when(value.isin(*missing), None).otherwise(value)


def typed(name: str, kind: str, col: Column) -> Column:
    """Applique à une colonne la conversion de son type argent."""
    if kind == TEXT:
        return clean_text(col)
    if kind == INT:
        return clean_text(col).try_cast("int")
    if kind == DECIMAL:
        return to_decimal(col)
    if kind == CODE:
        return to_code(col, MISSING_CODES.get(name, DEFAULT_MISSING))
    raise ValueError(f"type inconnu : {kind!r}")


def _renamed(bronze: DataFrame) -> DataFrame:
    """Bronze avec des noms normalisés ; deux colonnes au même nom sont refusées."""
    names = [
        c if c in (*LINEAGE_COLUMNS, PARTITION_COLUMN) else normalize_name(c)
        for c in bronze.columns
    ]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise ValueError(f"colonnes en double après normalisation : {duplicates}")
    return bronze.toDF(*names)


def _schema(table: str) -> dict[str, str]:
    if table not in SILVER_COLUMNS:
        raise ValueError(f"table inconnue : {table!r}")
    return SILVER_COLUMNS[table]


def missing_columns(bronze: DataFrame, table: str) -> list[str]:
    """Colonnes attendues absentes du fichier (après normalisation des noms)."""
    present = set(_renamed(bronze).columns)
    return [c for c in _schema(table) if c not in present]


def _time_columns(df: DataFrame) -> DataFrame:
    """Date et heure de l'accident ; une date impossible (30 février) donne NULL."""
    date_text = F.format_string("%04d-%02d-%02d", "an", "mois", "jour")
    hrmn = F.regexp_extract("hrmn", r"^(\d{1,2}):?(\d{2})$", 0)
    hour = F.regexp_extract("hrmn", r"^(\d{1,2}):?(\d{2})$", 1).try_cast("int")
    minute = F.regexp_extract("hrmn", r"^(\d{1,2}):?(\d{2})$", 2).try_cast("int")
    valid = (hrmn != "") & hour.between(0, 23) & minute.between(0, 59)
    return df.withColumns(
        {
            "date_accident": F.try_to_date(date_text, "yyyy-MM-dd"),
            "heure": F.when(valid, hour),
            "minute": F.when(valid, minute),
        }
    )


def to_silver(bronze: DataFrame, table: str) -> DataFrame:
    """Transforme un DataFrame bronze en DataFrame argent (colonnes typées, ordre fixe)."""
    schema = _schema(table)
    missing = missing_columns(bronze, table)
    if missing:
        raise ValueError(f"{table} : colonnes absentes de la source : {missing}")
    df = _renamed(bronze)
    kept = [c for c in (*LINEAGE_COLUMNS, PARTITION_COLUMN) if c in df.columns]
    silver = df.select(
        *(typed(name, kind, F.col(name)).alias(name) for name, kind in schema.items()),
        *kept,
    )
    return _time_columns(silver) if table == "caracteristiques" else silver


def cast_failures(bronze: DataFrame, table: str) -> dict[str, int]:
    """Nombre de valeurs non vides que la conversion a rendues NULL, par colonne.

    Les « non renseigné » volontaires (-1) ne sont pas des échecs : seule une
    valeur illisible (« x », « 4,5 » attendu entier…) est comptée.
    """
    df = _renamed(bronze)
    checks = []
    for name, kind in _schema(table).items():
        if kind == TEXT:
            continue
        raw = clean_text(F.col(name))
        converted = to_decimal(F.col(name)) if kind == DECIMAL else raw.try_cast("int")
        failed = raw.isNotNull() & converted.isNull()
        checks.append(F.sum(F.when(failed, 1).otherwise(0)).alias(name))
    row = df.agg(*checks).first()
    return {name: int(row[name] or 0) for name in row.asDict() if row[name]}


CONFLICT = "conflit_de_cle"


@dataclass(frozen=True)
class SilverResult:
    """Bilan d'une table argent : lignes écrites, conversions ratées, doublons, quarantaine."""

    table: str
    rows: int
    failures: dict[str, int]
    duplicates: DedupReport
    quarantined: int = 0
    rule_counts: dict[str, int] | None = None


def silver_keys(table: str) -> list[str]:
    """Clé métier de la table, avec les noms de colonnes de la couche argent."""
    return [normalize_name(k) for k in TABLE_KEYS[table]]


def clear_partitions(path: Path, years: Iterable[object]) -> None:
    """Supprime les partitions annee=<année> avant leur réécriture.

    L'écrasement dynamique ne remplace que les partitions qui reçoivent des
    lignes : une année sans aucune ligne en quarantaine (ou entièrement rejetée)
    garderait sinon les fichiers d'un ancien traitement. Chemin local seulement.
    """
    for year in years:
        shutil.rmtree(path / f"{PARTITION_COLUMN}={year}", ignore_errors=True)


def _write(df: DataFrame, path: Path) -> None:
    (
        df.write.mode("overwrite")
        .option("partitionOverwriteMode", "dynamic")
        .partitionBy(PARTITION_COLUMN)
        .parquet(str(path))
    )


def _count(spark: SparkSession, path: Path, years: Iterable[object] | None) -> int:
    if not any(path.rglob("*.parquet")):  # table vide : Spark ne peut pas lire son schéma
        return 0
    df = spark.read.parquet(str(path))
    return (df.where(F.col(PARTITION_COLUMN).isin(*years)) if years is not None else df).count()


def build_silver(
    spark: SparkSession, lake_root: str | Path, table: str, years: Iterable[int] | None = None
) -> SilverResult:
    """Lit bronze/<table>, écrit silver/<table> (lignes correctes, dédoublonnées)
    et quarantine/<table> (lignes rejetées avec `_motifs`), en Parquet partitionné.

    Avec `years`, seules ces années sont relues et remplacées.
    """
    if table not in TABLE_KEYS:
        raise ValueError(f"table inconnue : {table!r}")
    bronze = spark.read.parquet(str(table_path(lake_root, "bronze", table)))
    if years is not None:
        bronze = bronze.where(F.col(PARTITION_COLUMN).isin(*years))
    processed = [r[0] for r in bronze.select(PARTITION_COLUMN).distinct().collect()]
    keys = silver_keys(table)
    failures = cast_failures(bronze, table)
    # Les règles, le bilan des doublons et les deux écritures relisent la même table
    # typée : on la garde en mémoire au lieu de refaire lecture et conversions.
    typed_rows = to_silver(bronze, table).persist()
    try:
        split = apply_rules(typed_rows, rules_for(table, keys))
        duplicates = duplicate_report(split.valid, keys)
        losers = conflict_losers(split.valid, keys).withColumn(MOTIFS, F.array(F.lit(CONFLICT)))
        silver_path = table_path(lake_root, "silver", table)
        rejected_path = quarantine_path(lake_root, table)
        clear_partitions(silver_path, processed)
        clear_partitions(rejected_path, processed)
        _write(deduplicate(split.valid, keys), silver_path)
        _write(split.quarantine.unionByName(losers), rejected_path)
    finally:
        typed_rows.unpersist()
    counts = dict(split.counts)
    if duplicates.key_conflicts:
        counts[CONFLICT] = duplicates.key_conflicts
    return SilverResult(
        table,
        _count(spark, silver_path, processed),
        failures,
        duplicates,
        _count(spark, rejected_path, processed),
        counts,
    )
