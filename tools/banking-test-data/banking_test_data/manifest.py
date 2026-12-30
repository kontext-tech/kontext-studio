"""Deterministic logical hashing and manifest helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from duckdb import DuckDBPyConnection

from .profiles import GEOGRAPHY_EDITION
from .schema import SCHEMA_VERSION, schema_sql


def _table_columns(connection: DuckDBPyConnection, table: str) -> list[str]:
    rows = connection.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'main' AND table_name = ? ORDER BY ordinal_position",
        [table],
    ).fetchall()
    return [str(row[0]) for row in rows]


def _primary_key_columns(connection: DuckDBPyConnection, table: str) -> list[str]:
    rows = connection.execute(
        "SELECT unnest(constraint_column_names) FROM duckdb_constraints() "
        "WHERE schema_name = 'main' AND table_name = ? AND constraint_type = 'PRIMARY KEY'",
        [table],
    ).fetchall()
    return [str(row[0]) for row in rows]


def logical_hash(connection: DuckDBPyConnection) -> str:
    digest = hashlib.sha256()
    digest.update(schema_sql().encode())
    tables = [
        str(row[0])
        for row in connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY table_name"
        ).fetchall()
    ]
    for table in tables:
        columns = _table_columns(connection, table)
        if not columns:
            continue
        order_columns = _primary_key_columns(connection, table) or columns
        order_by = ", ".join(f'"{column}"' for column in order_columns)
        select_sql = ", ".join(f'"{column}"' for column in columns)
        digest.update(table.encode())
        cursor = connection.execute(f'SELECT {select_sql} FROM "{table}" ORDER BY {order_by}')
        while True:
            rows = cursor.fetchmany(10_000)
            if not rows:
                break
            for row in rows:
                digest.update(repr(row).encode())
    return digest.hexdigest()


def build_manifest(
    connection: DuckDBPyConnection,
    *,
    profile: str,
    seed: int,
    as_of_date: str,
    history_start: str,
    duckdb_version: str,
    reference_counts: dict[str, int],
    invariant_results: dict[str, int],
    calibration_targets_sha256: str = "",
) -> dict[str, Any]:
    return {
        "dataset": "kontext-synthetic-banking-test-dataset",
        "schema_version": SCHEMA_VERSION,
        "generator_version": "0.1.0",
        "profile": profile,
        "seed": seed,
        "as_of_date": as_of_date,
        "history_start": history_start,
        "geography_edition": GEOGRAPHY_EDITION,
        "duckdb_version": duckdb_version,
        "logical_hash": logical_hash(connection),
        "calibration_targets_sha256": calibration_targets_sha256,
        "row_counts": reference_counts,
        "invariants": invariant_results,
    }


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
