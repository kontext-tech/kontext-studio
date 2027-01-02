"""Safety guards for SQL submitted to query engines."""

from __future__ import annotations

import re

_FILESYSTEM_SQL_FUNCTION_PATTERN = re.compile(
    r"\b("
    r"glob|read_parquet|read_csv|read_csv_auto|read_json|read_json_auto|"
    r"read_ndjson|read_ndjson_auto|read_xlsx|read_text|read_blob|"
    r"parquet_scan|csv_scan|json_scan|iceberg_scan|parquet_metadata|"
    r"parquet_schema|sqlite_scan|postgres_scan|mysql_scan|httpfs"
    r")\s*\(",
    re.IGNORECASE,
)
_DIRECT_FILE_PATH_PATTERN = re.compile(
    r"\b(?:from|join)\s*['\"][^'\"]+\.(?:parquet|csv|tsv|json|jsonl|ndjson|xlsx|db|sqlite)['\"]",
    re.IGNORECASE,
)
_LINE_COMMENT_PATTERN = re.compile(r"--[^\n]*")
_BLOCK_COMMENT_PATTERN = re.compile(r"/\*.*?\*/", re.DOTALL)
_READ_ONLY_SQL_PATTERN = re.compile(
    r"\b("
    r"insert|update|delete|alter|create|drop|truncate|merge|replace|copy|"
    r"call|attach|detach|grant|revoke|use|set|pragma|vacuum"
    r")\b",
    re.IGNORECASE,
)


def reject_filesystem_sql(sql: str) -> None:
    """Reject SQL that reads host files directly instead of catalog relations."""
    text = sql or ""
    match = _FILESYSTEM_SQL_FUNCTION_PATTERN.search(text)
    if match:
        raise ValueError(
            f"SQL access to host files is not allowed (found `{match.group(1).lower()}`). "
            "Query catalog tables and views instead."
        )
    if _DIRECT_FILE_PATH_PATTERN.search(text):
        raise ValueError(
            "SQL access to host files is not allowed (direct file path). "
            "Query catalog tables and views instead."
        )


def normalize_read_only_sql(sql: str) -> str:
    """Validate that ``sql`` is a single read-only statement and normalize it."""
    normalized = _BLOCK_COMMENT_PATTERN.sub(" ", sql or "")
    normalized = _LINE_COMMENT_PATTERN.sub(" ", normalized)
    normalized = normalized.strip()
    if not normalized:
        raise ValueError("SQL execution requires a non-empty read-only query.")

    normalized = normalized.rstrip(";").strip()
    if ";" in normalized:
        raise ValueError("SQL execution only supports a single read-only SQL statement.")

    lowered = normalized.lower()
    if not lowered.startswith(("select", "with")):
        raise ValueError("SQL execution only supports read-only SELECT / WITH queries.")

    match = _READ_ONLY_SQL_PATTERN.search(lowered)
    if match:
        raise ValueError(
            "SQL execution rejected a non-read-only statement "
            f"containing `{match.group(0).lower()}`."
        )

    reject_filesystem_sql(normalized)
    return normalized
