"""Chemins des couches du lakehouse (bronze, argent, or).

Toutes les écritures du projet passent par ces fonctions : une seule règle
de rangement, testée, au lieu de chaînes de caractères dispersées dans le code.
"""

from __future__ import annotations

import re
from pathlib import Path

# Ordre du flux : une donnée ne remonte jamais vers une couche précédente.
LAYERS: tuple[str, ...] = ("bronze", "silver", "gold")

_TABLE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def check_layer(layer: str) -> str:
    """Renvoie la couche si elle existe, sinon lève ValueError."""
    if layer not in LAYERS:
        raise ValueError(f"couche inconnue : {layer!r} (attendu : {', '.join(LAYERS)})")
    return layer


def check_table_name(table: str) -> str:
    """Accepte seulement un nom en snake_case, sans séparateur de chemin."""
    if not _TABLE_NAME.match(table):
        raise ValueError(f"nom de table invalide : {table!r} (snake_case attendu)")
    return table


def table_path(root: str | Path, layer: str, table: str) -> Path:
    """Chemin d'une table : <root>/<couche>/<table>."""
    return Path(root) / check_layer(layer) / check_table_name(table)


def quarantine_path(root: str | Path, table: str) -> Path:
    """Lignes rejetées d'une table : <root>/quarantine/<table>, hors du flux des couches."""
    return Path(root) / "quarantine" / check_table_name(table)


def next_layer(layer: str) -> str | None:
    """Couche suivante dans le flux, ou None après la couche or."""
    index = LAYERS.index(check_layer(layer))
    return LAYERS[index + 1] if index + 1 < len(LAYERS) else None
