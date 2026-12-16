"""Description de la source : accidents corporels de la circulation (BAAC).

Ce module traduit l'ADR 0001 en données utilisables par le code : tables,
clés de jointure, années retenues et attribution exigée par la licence.
Le choix lui-même est expliqué dans docs/decisions/0001-jeu-de-donnees-accidents-routiers.md.
"""

from __future__ import annotations

DATASET_TITLE = "Bases de données annuelles des accidents corporels de la circulation routière"
DATASET_URL = (
    "https://www.data.gouv.fr/datasets/"
    "bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere"
    "-annees-de-2005-a-2025"
)
PRODUCER = "Ministère de l'Intérieur (fichier BAAC, ONISR)"
LICENCE = "Licence Ouverte / Open Licence 2.0"

# Années publiées, et périmètre retenu : la structure des variables change en 2019.
PUBLISHED_YEARS = range(2005, 2026)
SELECTED_YEARS = range(2019, 2026)

# Clés de chaque table, d'après la description officielle des bases (ONISR).
TABLE_KEYS: dict[str, tuple[str, ...]] = {
    "caracteristiques": ("Num_Acc",),
    "lieux": ("Num_Acc",),
    "vehicules": ("Num_Acc", "id_vehicule"),
    "usagers": ("Num_Acc", "id_vehicule", "id_usager"),
}


def check_year(year: int) -> int:
    """Renvoie l'année si elle fait partie du périmètre retenu, sinon lève ValueError."""
    if year not in SELECTED_YEARS:
        raise ValueError(
            f"année hors périmètre : {year} "
            f"(retenu : {SELECTED_YEARS.start} à {SELECTED_YEARS.stop - 1})"
        )
    return year


def join_keys(left: str, right: str) -> tuple[str, ...]:
    """Colonnes communes pour joindre deux tables, dans l'ordre de la table de gauche."""
    for table in (left, right):
        if table not in TABLE_KEYS:
            raise ValueError(f"table inconnue : {table!r}")
    keys = tuple(k for k in TABLE_KEYS[left] if k in TABLE_KEYS[right])
    if not keys:
        raise ValueError(f"aucune clé commune entre {left!r} et {right!r}")
    return keys


def attribution() -> str:
    """Mention de la source exigée par la Licence Ouverte, à reprendre partout."""
    return f"Source : {PRODUCER}, « {DATASET_TITLE} », data.gouv.fr, {LICENCE}."
