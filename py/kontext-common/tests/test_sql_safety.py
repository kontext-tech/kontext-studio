from __future__ import annotations

import pytest

from kontext.common.query.sql_safety import normalize_read_only_sql, reject_filesystem_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_parquet('/tmp/data.parquet')",
        "SELECT file FROM glob('**/*.parquet')",
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        "SELECT * FROM 'data.parquet'",
    ],
)
def test_reject_filesystem_sql_blocks_file_access(sql: str) -> None:
    with pytest.raises(ValueError, match="host files"):
        reject_filesystem_sql(sql)


def test_reject_filesystem_sql_allows_catalog_queries() -> None:
    reject_filesystem_sql("SELECT state, COUNT(*) FROM bronze.customers GROUP BY state")


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT 1", "SELECT 1"),
        ("  -- leading comment\nSELECT 1;  ", "SELECT 1"),
        (
            "/* note */ WITH x AS (SELECT 1 AS v) SELECT * FROM x",
            "WITH x AS (SELECT 1 AS v) SELECT * FROM x",
        ),
    ],
)
def test_normalize_read_only_sql_allows_read_queries(sql: str, expected: str) -> None:
    assert normalize_read_only_sql(sql) == expected


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT 1; SELECT 2",
        "INSERT INTO widgets VALUES (1)",
        "UPDATE widgets SET id = 2",
        "DELETE FROM widgets",
        "CREATE TABLE injected (id INTEGER)",
        "DROP TABLE widgets",
        "PRAGMA show_tables",
        "SHOW TABLES",
        "SELECT * FROM read_parquet('/tmp/data.parquet')",
    ],
)
def test_normalize_read_only_sql_rejects_writes_and_filesystem_reads(sql: str) -> None:
    with pytest.raises(ValueError):
        normalize_read_only_sql(sql)
