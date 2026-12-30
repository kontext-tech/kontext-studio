"""Deterministic CSV exports for docs and notebook fixtures."""

from __future__ import annotations

from pathlib import Path

from duckdb import DuckDBPyConnection

DEFAULT_EXPORT_TABLES = (
    "customer",
    "account",
    "transaction",
    "account_balance_daily",
    "account_balance_monthly",
)


def export_csv(
    connection: DuckDBPyConnection,
    directory: Path,
    tables: tuple[str, ...] = DEFAULT_EXPORT_TABLES,
) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for table in tables:
        path = directory / f"{table}.csv"
        escaped = str(path).replace("'", "''")
        connection.execute(
            f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{escaped}' (HEADER, DELIMITER ',')"
        )
        outputs.append(path)
    return outputs
