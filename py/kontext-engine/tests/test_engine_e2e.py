"""
Engine end-to-end tests.

Validates the runtime ``LocalRuntimeProvider`` and job run adapters
integration against a real local storage back-end (temporary directory).
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from kontext.common.query.engine import WorkingTable
from kontext.schema import (
    CatalogEntityDetail,
    CatalogEntitySummary,
    CatalogEntityType,
    DataColumn,
)


class TestJobRegistry:
    """Verify the job registry discovers built-in jobs correctly."""

    def test_discovers_document_indexing_job(self):
        from kontext.jobs.job_registry import PythonJobRegistry

        registry = PythonJobRegistry()
        assert registry.is_job_registered("python.jobs.DocumentIndexingJob")

    def test_discovers_execute_notebook_python_job(self):
        from kontext.jobs.job_registry import PythonJobRegistry

        registry = PythonJobRegistry()
        assert registry.is_job_registered("python.jobs.ExecuteNotebookPythonJob")


@pytest.mark.asyncio
async def test_duckdb_engine_dispose_does_not_close_query_session() -> None:
    from kontext.engine.session.duckdb import DuckDBQueryEngine, SessionConfig

    query_session_service = AsyncMock()
    engine = DuckDBQueryEngine(
        SessionConfig(
            project_id=str(uuid4()),
            session_id=str(uuid4()),
        ),
        query_session_service=query_session_service,
    )
    connection = MagicMock()
    engine.connection = connection
    engine.is_initialized = True

    await engine.dispose()

    query_session_service.close_query_session.assert_not_awaited()
    connection.close.assert_called_once()
    assert engine.connection is None
    assert engine.is_initialized is False


def _build_duckdb_engine(working_tables: tuple[WorkingTable, ...] = ()):
    import duckdb

    from kontext.engine.session.duckdb import DuckDBQueryEngine, SessionConfig

    engine = DuckDBQueryEngine(
        SessionConfig(
            project_id=str(uuid4()),
            session_id=str(uuid4()),
        ),
        query_session_service=AsyncMock(),
        working_tables=working_tables,
    )
    engine.connection = duckdb.connect()
    engine.is_initialized = True
    return engine


@pytest.mark.asyncio
async def test_duckdb_fetch_data_table_is_bounded_in_the_query_plan() -> None:
    engine = _build_duckdb_engine()
    assert engine.connection is not None
    engine.connection.execute("CREATE TABLE numbers AS SELECT range AS i FROM range(1000)")

    table = await engine.fetch_data_table("SELECT * FROM numbers", max_rows=10)

    assert table is not None
    assert table.row_count == 10
    assert len(table.rows or []) == 10


@pytest.mark.asyncio
async def test_duckdb_validate_sql_rejects_writes_but_allows_reads() -> None:
    engine = _build_duckdb_engine()
    assert engine.connection is not None
    engine.connection.execute("CREATE TABLE widgets (id INTEGER)")

    ok, error = await engine.validate_sql("SELECT * FROM widgets")
    assert ok is True
    assert error is None

    ok, error = await engine.validate_sql("CREATE TABLE injected (id INTEGER)")
    assert ok is False
    assert error is not None

    # The rejected statement must not have been executed.
    assert engine.connection.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'injected'"
    ).fetchone() == (0,)

    # Prefixed write-plan variants (BATCH_INSERT, CREATE_TABLE_AS in 1.x; the
    # title-case renderings of DuckDB 2.0) must be recognized as writes too.
    for statement in (
        "CREATE TABLE injected AS SELECT 1",
        "INSERT INTO widgets VALUES (1)",
        "DELETE FROM widgets",
        "UPDATE widgets SET id = 2",
    ):
        ok, error = await engine.validate_sql(statement)
        assert ok is False, statement
        assert error is not None

    assert engine.connection.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'injected'"
    ).fetchone() == (0,)

    # Unknown columns must still be reported as invalid.
    ok, error = await engine.validate_sql("SELECT missing_column FROM widgets")
    assert ok is False
    assert error is not None


@pytest.mark.asyncio
async def test_duckdb_execution_serializes_on_single_connection() -> None:
    engine = _build_duckdb_engine()
    assert engine.connection is not None
    engine.connection.execute("CREATE TABLE t AS SELECT range AS i FROM range(100)")

    results = await asyncio.gather(
        engine.fetch_data_table("SELECT * FROM t", max_rows=5),
        engine.fetch_data_table("SELECT * FROM t", max_rows=5),
    )

    assert all(result.row_count == 5 for result in results)


@pytest.mark.asyncio
async def test_duckdb_lakehouse_catalog_uses_metadata_location() -> None:
    from kontext.engine.session.catalog_loader import LoadedCatalog
    from kontext.engine.session.duckdb import DuckDBQueryEngine, SessionConfig

    connection_id = str(uuid4())
    entity_id = str(uuid4())
    metadata_location = "file:///tmp/lakehouse/project/bronze/orders/metadata/v1.metadata.json"
    engine = DuckDBQueryEngine(
        SessionConfig(project_id=str(uuid4()), session_id=str(uuid4())),
        query_session_service=AsyncMock(),
    )
    recorded_sql: list[str] = []

    class _RecordingConnection:
        def execute(self, sql, *args, **kwargs):
            recorded_sql.append(sql)
            result = MagicMock()
            result.fetchall.return_value = []
            return result

    engine.connection = _RecordingConnection()  # type: ignore[assignment]
    scope = LoadedCatalog(
        connection=MagicMock(),
        alias="lakehouse",
        entities_by_namespace={
            "bronze": [
                CatalogEntityDetail(
                    entity=CatalogEntitySummary(
                        id=entity_id,
                        connection_id=connection_id,
                        namespace_name="bronze",
                        entity_name="orders",
                        entity_type=CatalogEntityType.TABLE,
                        column_count=0,
                        metadata={"metadataLocation": metadata_location},
                    ),
                    columns=[],
                )
            ]
        },
        is_lakehouse=True,
        total_entities=1,
    )

    await engine._attach_lakehouse_catalog(scope)

    assert "ATTACH ':memory:' AS \"lakehouse\"" in recorded_sql
    assert 'CREATE OR REPLACE VIEW "lakehouse"."bronze"."orders" AS ' in recorded_sql[-1]
    assert f"iceberg_scan('{metadata_location}')" in recorded_sql[-1]


@pytest.mark.asyncio
async def test_duckdb_workspace_registers_working_tables() -> None:
    working_tables = (
        WorkingTable(
            name="dt_abc123",
            columns=[
                DataColumn(name="id", type="BIGINT"),
                DataColumn(name="name", type="VARCHAR"),
            ],
            rows=[[1, "alpha"], [2, "beta"]],
        ),
    )
    engine = _build_duckdb_engine(working_tables=working_tables)
    assert engine.connection is not None

    await engine._attach_workspace_catalog()

    rows = engine.connection.execute(
        "SELECT id, name FROM workspace.main.dt_abc123 ORDER BY id"
    ).fetchall()
    assert rows == [(1, "alpha"), (2, "beta")]


@pytest.mark.asyncio
async def test_duckdb_fetch_data_table_rejects_non_read_only_sql() -> None:
    engine = _build_duckdb_engine()
    assert engine.connection is not None
    engine.connection.execute("CREATE TABLE widgets (id INTEGER)")
    engine.connection.execute("INSERT INTO widgets VALUES (1)")

    for statement in (
        "INSERT INTO widgets VALUES (2)",
        "UPDATE widgets SET id = 3",
        "DELETE FROM widgets",
        "CREATE TABLE injected (id INTEGER)",
        "DROP TABLE widgets",
        "PRAGMA show_tables",
        "SELECT 1; DELETE FROM widgets",
    ):
        with pytest.raises(ValueError, match="read-only"):
            await engine.fetch_data_table(statement)

    assert engine.connection.execute("SELECT id FROM widgets").fetchall() == [(1,)]
    assert engine.connection.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'injected'"
    ).fetchall() == [(0,)]

    table = await engine.fetch_data_table("WITH x AS (SELECT 1 AS v) SELECT * FROM x")
    assert table.rows == [[1]]
