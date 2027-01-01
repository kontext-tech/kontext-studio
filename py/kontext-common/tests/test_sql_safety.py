from __future__ import annotations

import pytest

from kontext.common.query.sql_safety import reject_filesystem_sql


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
