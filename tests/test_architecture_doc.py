"""Keep the ER diagram in docs/architecture.md in sync with schema.sql.

The test reads both files as text: it needs no database, so it runs in a
few milliseconds and catches a diagram that silently drifts from the code.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_SQL = ROOT / "src" / "factoryflow" / "schema.sql"
ARCHITECTURE_MD = ROOT / "docs" / "architecture.md"

TABLE_RE = re.compile(r"CREATE TABLE IF NOT EXISTS raw\.(\w+) \((.*?)\n\);", re.S)
ER_BLOCK_RE = re.compile(r"```mermaid\nerDiagram\n(.*?)```", re.S)
ENTITY_RE = re.compile(r"^\s*(\w+) \{\n(.*?)^\s*\}", re.S | re.M)


def tables_from_sql(sql: str) -> dict[str, set[str]]:
    """Return {table: {column, ...}} for every raw.* table in the SQL."""
    tables = {}
    for name, body in TABLE_RE.findall(sql):
        columns = set()
        for line in body.splitlines():
            line = line.strip()
            if line and not line.startswith(("UNIQUE", "--")):
                columns.add(line.split()[0])
        tables[name] = columns
    return tables


def tables_from_diagram(markdown: str) -> dict[str, set[str]]:
    """Return {entity: {attribute, ...}} from the single erDiagram block."""
    blocks = ER_BLOCK_RE.findall(markdown)
    assert len(blocks) == 1, "expected exactly one erDiagram in architecture.md"
    entities = {}
    for name, body in ENTITY_RE.findall(blocks[0]):
        # Each attribute line is "type name [PK|FK]": the name is 2nd token.
        entities[name] = {line.split()[1] for line in body.splitlines() if line.strip()}
    return entities


def test_parsers_on_a_tiny_example():
    sql = "CREATE TABLE IF NOT EXISTS raw.t (\n    a TEXT PRIMARY KEY,\n    b INTEGER\n);"
    md = "```mermaid\nerDiagram\n    t {\n        text a PK\n        integer b\n    }\n```"
    assert tables_from_sql(sql) == {"t": {"a", "b"}}
    assert tables_from_diagram(md) == {"t": {"a", "b"}}


def test_diagram_has_the_same_tables_as_schema_sql():
    sql_tables = tables_from_sql(SCHEMA_SQL.read_text())
    diagram_tables = tables_from_diagram(ARCHITECTURE_MD.read_text())
    assert set(diagram_tables) == set(sql_tables)


def test_diagram_has_the_same_columns_as_schema_sql():
    sql_tables = tables_from_sql(SCHEMA_SQL.read_text())
    diagram_tables = tables_from_diagram(ARCHITECTURE_MD.read_text())
    for table, columns in sql_tables.items():
        assert diagram_tables[table] == columns, f"columns differ for raw.{table}"
