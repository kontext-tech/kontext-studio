"""Unit tests for attaching DuckDB-federated catalogs to a query session."""

from __future__ import annotations

import duckdb
import pytest

from kontext.engine.session.catalog_loader import LoadedCatalog
from kontext.engine.session.duckdb import DuckDBQueryEngine, SessionConfig
from kontext.schema import (
    CatalogConnection,
    CatalogConnectionCapabilities,
    CatalogConnectionConfig,
    CatalogConnectionKind,
    CatalogExecutionMode,
    CatalogSourceKind,
)


class _FakeQuerySessionService:
    async def get_query_session(self, session_id, project_id):
        return None

    async def set_catalog_revision(self, session_id, revision):
        return True


class _RecordingConnection:
    """Wraps a DuckDB connection, recording SQL and optionally failing ATTACH."""

    def __init__(self, *, fail_attach: bool = False) -> None:
        self._inner = duckdb.connect(":memory:")
        self.calls: list[str] = []
        self._fail_attach = fail_attach

    def execute(self, sql, *args, **kwargs):
        self.calls.append(sql)
        if self._fail_attach and sql.strip().startswith("ATTACH"):
            raise RuntimeError("stop before real connection")
        return self._inner.execute(sql, *args, **kwargs)


def _engine(connection: _RecordingConnection | None = None) -> DuckDBQueryEngine:
    config = SessionConfig(
        project_id="c1658a20-3558-4f89-b719-9573ef5e271b",
        session_id="c5dcdeff-aba0-43e0-95a4-b60074a01381",
    )
    engine = DuckDBQueryEngine(config, query_session_service=_FakeQuerySessionService())  # type: ignore[arg-type]
    engine.connection = connection or _RecordingConnection()  # type: ignore[assignment]
    return engine


def _scope(connection: CatalogConnection | None = None) -> LoadedCatalog:
    return LoadedCatalog(
        connection=connection or _postgres_connection(),
        alias="analytics",
        entities_by_namespace={},
        is_lakehouse=False,
        total_entities=0,
    )


def _postgres_connection() -> CatalogConnection:
    return CatalogConnection(
        id="c5dcdeff-aba0-43e0-95a4-b60074a01381",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name="Postgres",
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        config=CatalogConnectionConfig(
            host="127.0.0.1",
            port=1,
            database_name="analytics",
            username="reader",
        ),
        capabilities=CatalogConnectionCapabilities(),
    )


@pytest.mark.asyncio
async def test_attach_postgres_uses_secret_without_interpolating_password(monkeypatch) -> None:
    recording = _RecordingConnection(fail_attach=True)
    engine = _engine(recording)

    async def _secret(_connection_id):
        return "s3cr3t-password"

    monkeypatch.setattr(engine._catalog_data_service, "get_connection_secret_async", _secret)

    with pytest.raises(RuntimeError, match="stop before real connection"):
        await engine._attach_federated_catalog(_scope())

    secret_sql = next(sql for sql in recording.calls if "CREATE OR REPLACE SECRET" in sql)
    assert "s3cr3t-password" in secret_sql
    assert "TYPE postgres" in secret_sql
    assert "HOST '127.0.0.1'" in secret_sql
    attach_sql = next(sql for sql in recording.calls if sql.strip().startswith("ATTACH"))
    assert "s3cr3t-password" not in attach_sql
    assert "SECRET" in attach_sql
    assert 'AS "analytics"' in attach_sql


@pytest.mark.asyncio
async def test_attach_uses_catalog_alias_scoped_secret_name(monkeypatch) -> None:
    recording = _RecordingConnection(fail_attach=True)
    engine = _engine(recording)

    async def _secret(_connection_id):
        return "pw"

    monkeypatch.setattr(engine._catalog_data_service, "get_connection_secret_async", _secret)

    with pytest.raises(RuntimeError, match="stop before real connection"):
        await engine._attach_federated_catalog(_scope())

    secret_sql = next(sql for sql in recording.calls if "CREATE OR REPLACE SECRET" in sql)
    assert 'CREATE OR REPLACE SECRET "kontext_analytics"' in secret_sql
    attach_sql = next(sql for sql in recording.calls if sql.strip().startswith("ATTACH"))
    assert 'SECRET "kontext_analytics"' in attach_sql
