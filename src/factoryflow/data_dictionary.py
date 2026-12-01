"""Build docs/data-dictionary.md from the dbt artifacts.

Two files written by `dbt docs generate` are combined:
- manifest.json: what the YAML files say (descriptions, layer);
- catalog.json: what PostgreSQL really holds (column names, types, order).

Joining both means the dictionary can never describe a column that does not
exist, and every real column must have a description.
"""

from __future__ import annotations

LAYERS = [
    ("Sources (schéma raw)", "source"),
    ("Staging", "staging"),
    ("Intermediate", "intermediate"),
    ("Marts", "marts"),
]
HEADER = (
    "# Dictionnaire de données\n\n"
    "Fichier généré par `make data-dictionary` à partir des artefacts dbt "
    "(`manifest.json` pour les descriptions, `catalog.json` pour les types réels "
    "dans PostgreSQL). Ne pas le modifier à la main : modifier les fichiers YAML "
    "de `dbt/models/` puis relancer la commande.\n"
)


def _layer(manifest_node: dict) -> str:
    if manifest_node["resource_type"] == "source":
        return "source"
    return manifest_node["fqn"][1]  # ["factoryflow", "marts", "mart_x"]


def collect_relations(manifest: dict, catalog: dict) -> list[dict]:
    """Return one dict per relation, with its columns in database order."""
    documented = {**manifest["nodes"], **manifest["sources"]}
    relations = []
    for unique_id, entry in {**catalog["nodes"], **catalog["sources"]}.items():
        node = documented[unique_id]
        yaml_columns = node["columns"]
        db_columns = sorted(entry["columns"].values(), key=lambda c: c["index"])
        relations.append(
            {
                "name": f"{entry['metadata']['schema']}.{entry['metadata']['name']}",
                "layer": _layer(node),
                "kind": entry["metadata"]["type"],
                "description": " ".join(node["description"].split()),
                "columns": [
                    {
                        "name": col["name"],
                        "type": col["type"],
                        "description": " ".join(
                            yaml_columns.get(col["name"], {}).get("description", "").split()
                        ),
                    }
                    for col in db_columns
                ],
                "yaml_only": sorted(set(yaml_columns) - {c["name"] for c in db_columns}),
            }
        )
    return sorted(relations, key=lambda r: r["name"])


def find_problems(relations: list[dict]) -> list[str]:
    """List undocumented columns and YAML columns missing from the database."""
    problems = []
    for rel in relations:
        for col in rel["columns"]:
            if not col["description"]:
                problems.append(f"{rel['name']}.{col['name']} : description manquante")
        for name in rel["yaml_only"]:
            problems.append(f"{rel['name']}.{name} : décrite dans le YAML mais absente de la base")
    return problems


def render(relations: list[dict]) -> str:
    """Render the relations as Markdown, grouped by layer."""
    lines = [HEADER]
    for title, layer in LAYERS:
        lines.append(f"## {title}\n")
        for rel in (r for r in relations if r["layer"] == layer):
            lines.append(f"### `{rel['name']}` ({rel['kind'].lower()})\n")
            lines.append(f"{rel['description']}\n")
            lines.append("| Colonne | Type | Description |")
            lines.append("| --- | --- | --- |")
            for col in rel["columns"]:
                text = col["description"].replace("|", "\\|")
                lines.append(f"| `{col['name']}` | {col['type']} | {text} |")
            lines.append("")
    return "\n".join(lines)
