"""Execute the deterministic SQL evaluation pack against a DuckDB dataset."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb


def canonical_result(connection: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    cursor = connection.execute(sql)
    columns = [str(item[0]) for item in cursor.description]
    rows = cursor.fetchall()
    serialised = sorted(repr(tuple(row)) for row in rows)
    payload = "\n".join(["\t".join(columns), *serialised])
    result_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return {
        "columns": columns,
        "row_count": len(rows),
        "result_hash": result_hash,
        "rows": rows,
    }


def load_questions(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def run_sql_pack(
    database: Path,
    questions_path: Path,
    expected_path: Path | None = None,
    write_expected: Path | None = None,
) -> dict[str, Any]:
    if expected_path is not None and not expected_path.exists():
        raise FileNotFoundError(f"expected results file not found: {expected_path}")
    connection = duckdb.connect(str(database), read_only=True)
    try:
        questions = load_questions(questions_path)
        expected = (
            json.loads(expected_path.read_text(encoding="utf-8"))
            if expected_path is not None
            else None
        )
        results: dict[str, dict[str, Any]] = {}
        failures: list[str] = []
        execution_failures: list[str] = []
        for question in questions:
            question_id = str(question["id"])
            try:
                outcome = canonical_result(connection, str(question["sql"]))
                results[question_id] = outcome
                if expected is not None:
                    expected_hash = expected.get(question_id, {}).get("result_hash")
                    if expected_hash != outcome["result_hash"]:
                        failures.append(question_id)
            except Exception as exc:
                failures.append(question_id)
                execution_failures.append(question_id)
                results[question_id] = {"error": str(exc)}
        if write_expected is not None:
            if execution_failures:
                raise ValueError(
                    "cannot write expected results when queries fail: "
                    + ", ".join(execution_failures)
                )
            write_expected.parent.mkdir(parents=True, exist_ok=True)
            serialisable = {
                question_id: {
                    "columns": outcome["columns"],
                    "row_count": outcome["row_count"],
                    "result_hash": outcome["result_hash"],
                    "rows": [
                        [str(value) if value is not None else None for value in row]
                        for row in outcome["rows"]
                    ],
                }
                for question_id, outcome in results.items()
            }
            write_expected.write_text(
                json.dumps(serialisable, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        return {
            "questions": len(questions),
            "failures": failures,
            "passed": len(questions) - len(failures),
            "results": results,
        }
    finally:
        connection.close()
