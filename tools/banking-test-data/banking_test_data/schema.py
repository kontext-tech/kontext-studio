"""Load the canonical P0 DuckDB schema."""

from __future__ import annotations

from pathlib import Path

from duckdb import DuckDBPyConnection

SCHEMA_VERSION = "1.0.0"
SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.sql"


def schema_sql() -> str:
    return SCHEMA_PATH.read_text(encoding="utf-8")


def apply_schema(connection: DuckDBPyConnection) -> None:
    connection.execute(schema_sql())


def table_names(connection: DuckDBPyConnection) -> list[str]:
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY table_name"
    ).fetchall()
    return [str(row[0]) for row in rows]
