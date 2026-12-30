from __future__ import annotations

import duckdb
import pytest
from banking_test_data.eval_runner import run_sql_pack
from banking_test_data.generator import generate_dataset
from banking_test_data.profiles import SMOKE
from banking_test_data.python_eval_pack import build_python_tasks
from banking_test_data.schema import apply_schema
from banking_test_data.sql_eval_pack import build_sql_questions, write_sql_pack


def test_sql_eval_pack_is_unique_and_executes_on_smoke(tmp_path) -> None:
    questions = build_sql_questions()
    assert len(questions) >= 100
    assert len({question["id"] for question in questions}) == len(questions)
    assert all(question["sql"] for question in questions)

    database = tmp_path / "smoke.duckdb"
    connection = duckdb.connect(str(database))
    try:
        apply_schema(connection)
        generate_dataset(connection, SMOKE, 20261130)
    finally:
        connection.close()
    pack_dir = tmp_path / "eval"
    questions_path = write_sql_pack(pack_dir)
    outcome = run_sql_pack(database, questions_path, write_expected=pack_dir / "expected.json")
    assert outcome["questions"] == len(questions)
    assert outcome["failures"] == []
    assert (pack_dir / "expected.json").exists()
    verified = run_sql_pack(
        database,
        questions_path,
        expected_path=pack_dir / "expected.json",
    )
    assert verified["failures"] == []
    with pytest.raises(FileNotFoundError):
        run_sql_pack(database, questions_path, expected_path=pack_dir / "missing.json")

    python_tasks = build_python_tasks()
    assert len(python_tasks) == 30
    assert len({task["id"] for task in python_tasks}) == 30
    assert all(task["reference_sql"] for task in python_tasks)
