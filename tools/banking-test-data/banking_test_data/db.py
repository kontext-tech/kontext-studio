"""Small DuckDB query helpers shared by the dataset tooling."""

from __future__ import annotations

from typing import Any

from duckdb import DuckDBPyConnection


def fetch_scalar(
    connection: DuckDBPyConnection,
    sql: str,
    parameters: list[object] | None = None,
) -> Any:
    """Return the first column of the first row, failing on an empty result."""
    row = (
        connection.execute(sql, parameters).fetchone()
        if parameters is not None
        else connection.execute(sql).fetchone()
    )
    if row is None:
        raise ValueError("query returned no rows")
    return row[0]
