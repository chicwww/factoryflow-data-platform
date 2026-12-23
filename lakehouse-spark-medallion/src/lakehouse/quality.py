"""Règles de qualité de la couche argent et séparation des lignes en quarantaine.

Une règle décrit ce qu'est une ligne correcte (condition vraie = ligne correcte).
Deux niveaux :
- REJET : la ligne part en quarantaine, elle n'entre pas dans la table argent ;
- ALERTE : la ligne reste en argent, mais on compte combien de lignes violent la règle.

Une condition qui vaut NULL (valeur « non renseigné ») est considérée comme
respectée : une donnée absente n'est pas une donnée fausse. Seules les règles
qui exigent explicitement une valeur (clé, date) refusent le NULL.

Chaque ligne en quarantaine garde toutes ses colonnes et reçoit `_motifs`, la
liste des règles qu'elle viole : on peut la corriger ou la rejouer plus tard.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from lakehouse.bronze import PARTITION_COLUMN

REJET, ALERTE = "rejet", "alerte"
MOTIFS = "_motifs"


@dataclass(frozen=True)
class Rule:
    """Règle nommée ; `check` construit la condition (vraie = ligne correcte)."""

    name: str
    level: str
    description: str
    check: Callable[[], Column]


def keys_present(keys: Sequence[str]) -> Rule:
    """Toutes les colonnes de la clé métier sont renseignées."""

    def check() -> Column:
        condition = F.lit(True)
        for key in keys:
            condition = condition & F.col(key).isNotNull()
        return condition

    return Rule("cle_manquante", REJET, f"clé {', '.join(keys)} renseignée", check)


def _between(column: str, low: float, high: float) -> Callable[[], Column]:
    return lambda: F.col(column).between(low, high)


# Règles propres à chaque table, en plus de la clé. Bornes d'après la description
# ONISR ; les seuils d'alerte (vitesse, âge) sont des choix du projet, à revoir
# sur les vrais fichiers.
TABLE_RULES: dict[str, tuple[Rule, ...]] = {
    "caracteristiques": (
        Rule("date_invalide", REJET, "date de l'accident lisible",
             lambda: F.col("date_accident").isNotNull()),
        Rule("annee_incoherente", REJET, "an égal à l'année du fichier",
             lambda: F.col("an") == F.col(PARTITION_COLUMN).cast("int")),
        Rule("heure_illisible", REJET, "hrmn lisible quand il est renseigné",
             lambda: F.col("hrmn").isNull() | F.col("heure").isNotNull()),
        Rule("latitude_hors_bornes", REJET, "lat entre -90 et 90", _between("lat", -90, 90)),
        Rule("longitude_hors_bornes", REJET, "long entre -180 et 180",
             _between("long", -180, 180)),
    ),
    "lieux": (
        Rule("nbv_negatif", REJET, "nombre de voies positif ou nul", lambda: F.col("nbv") >= 0),
        Rule("vma_inhabituelle", ALERTE, "vitesse maximale entre 10 et 130 km/h",
             _between("vma", 10, 130)),
    ),
    "vehicules": (
        Rule("occutc_negatif", REJET, "occupants positifs ou nuls", lambda: F.col("occutc") >= 0),
    ),
    "usagers": (
        Rule("gravite_inconnue", REJET, "grav parmi 1, 2, 3, 4",
             lambda: F.col("grav").isin(1, 2, 3, 4)),
        Rule("sexe_inconnu", REJET, "sexe parmi 1, 2", lambda: F.col("sexe").isin(1, 2)),
        Rule("naissance_inhabituelle", ALERTE, "an_nais entre 1900 et l'année du fichier",
             lambda: F.col("an_nais").between(F.lit(1900), F.col(PARTITION_COLUMN).cast("int"))),
    ),
}  # fmt: skip


def rules_for(table: str, keys: Sequence[str]) -> tuple[Rule, ...]:
    """Règle de clé puis règles propres à la table."""
    if table not in TABLE_RULES:
        raise ValueError(f"table inconnue : {table!r}")
    return (keys_present(keys), *TABLE_RULES[table])


def violated(rules: Sequence[Rule]) -> Column:
    """Tableau des noms de règles violées par la ligne (vide si la ligne est correcte).

    `coalesce(..., True)` rend explicite qu'une condition NULL est respectée :
    écrire `when(check, None).otherwise(nom)` enverrait au contraire chaque
    valeur non renseignée en quarantaine (erreur vue dans les tests).
    """
    flags = [F.when(~F.coalesce(r.check(), F.lit(True)), F.lit(r.name)) for r in rules]
    return F.array_compact(F.array(*flags)) if flags else F.array().cast("array<string>")


@dataclass(frozen=True)
class QualitySplit:
    """Résultat de l'application des règles à une table."""

    valid: DataFrame
    quarantine: DataFrame
    counts: dict[str, int]


def rule_counts(flagged: DataFrame, column: str = MOTIFS) -> dict[str, int]:
    """Nombre de lignes qui violent chaque règle (une ligne peut en violer plusieurs)."""
    rows = flagged.select(F.explode(column).alias("regle")).groupBy("regle").count().collect()
    return {row["regle"]: int(row["count"]) for row in rows}


def apply_rules(df: DataFrame, rules: Sequence[Rule]) -> QualitySplit:
    """Sépare les lignes correctes des lignes en quarantaine et compte chaque règle."""
    rejects = [r for r in rules if r.level == REJET]
    alerts = [r for r in rules if r.level == ALERTE]
    flagged = df.withColumns({MOTIFS: violated(rejects), "_alertes": violated(alerts)})
    counts = rule_counts(flagged) | rule_counts(flagged, "_alertes")
    valid = flagged.where(F.size(MOTIFS) == 0).drop(MOTIFS, "_alertes")
    quarantine = flagged.where(F.size(MOTIFS) > 0).drop("_alertes")
    return QualitySplit(valid, quarantine, counts)
