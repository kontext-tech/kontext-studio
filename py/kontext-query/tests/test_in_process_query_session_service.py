"""Regression tests for the in-process query session service.

Concurrency contract: the service holds the process-wide session lock while a
query runs, so the query must stay bounded (an unbounded query would silently
block every later query on the same session, e.g. parallel agent tool calls),
and disposal must stop the orphaned query before closing the connection.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, patch

import pytest

from kontext.common.constants import QueryConstants
from kontext.query.in_process_query_session_service import InProcessQuerySessionService
from kontext.schema import (
    DataTable,
    QueryEngineType,
    QuerySessionStatus,
)

_PROJECT_ID = str(uuid.uuid4())


class _HangingEngine:
    """Engine whose fetch never returns until it is interrupted."""

    def __init__(self) -> None:
        self.interrupted = False
        self.disposed = False
        self._released = asyncio.Event()

    async def connect(self) -> None:
        return None

    async def fetch_data_table(self, sql: str, max_rows: int):
        del sql, max_rows
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._released.wait(), timeout=60)

    async def interrupt(self) -> None:
        self.interrupted = True
        self._released.set()

    async def dispose(self) -> None:
        self.disposed = True


def _resolve_engine_side_effect(engine: Any) -> Any:
    async def _resolve(**kwargs: Any) -> Any:
        del kwargs
        return engine

    return _resolve


def _make_service(*, session_update: AsyncMock) -> InProcessQuerySessionService:
    runtime_provider = SimpleNamespace(
        get_chat_session_service=lambda: None,
        get_file_service=lambda: None,
    )
    service = InProcessQuerySessionService(
        _PROJECT_ID, runtime_provider=cast(Any, runtime_provider)
    )
    service._service = cast(
        Any,
        SimpleNamespace(
            get_query_session=AsyncMock(return_value=None),
            create_session_async=AsyncMock(return_value=SimpleNamespace(id=str(uuid.uuid4()))),
            update_query_session=session_update,
        ),
    )
    service._data_service = cast(
        Any, SimpleNamespace(list_sessions_by_status=lambda *args, **kwargs: ([], None))
    )
    service._catalog_data_service = cast(
        Any, SimpleNamespace(get_connection_async=AsyncMock(return_value=None))
    )
    service._resolve_expected_catalog_revision = AsyncMock(return_value=None)  # type: ignore[method-assign]
    return service


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_query_timeout_stops_in_flight_query_and_releases_lock(resolve_engine: Any) -> None:
    engine = _HangingEngine()
    resolve_engine.side_effect = _resolve_engine_side_effect(engine)

    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
        query_timeout_seconds=1,
    )

    assert response.success is False
    assert "timed out" in (response.error_message or "")
    assert engine.interrupted is True
    assert engine.disposed is True
    # The failed execution is surfaced on the session record.
    error_call = session_update.await_args
    assert error_call is not None
    assert error_call.kwargs["status"] == QuerySessionStatus.ERROR


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_query_without_explicit_timeout_uses_default_guard(
    resolve_engine: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = _HangingEngine()
    resolve_engine.side_effect = _resolve_engine_side_effect(engine)

    monkeypatch.setattr(QueryConstants, "DEFAULT_QUERY_TIMEOUT_SECONDS", 1, raising=True)

    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
    )

    assert response.success is False
    assert engine.interrupted is True
    assert engine.disposed is True


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_happy_path_does_not_call_interrupt(resolve_engine: Any) -> None:
    table = DataTable(columns=[], rows=[], row_count=0)
    engine_interrupt = AsyncMock(return_value=None)
    engine = SimpleNamespace(
        connect=AsyncMock(),
        fetch_data_table=AsyncMock(return_value=table),
        interrupt=engine_interrupt,
        dispose=AsyncMock(),
    )
    resolve_engine.side_effect = _resolve_engine_side_effect(engine)

    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
        query_timeout_seconds=5,
    )

    assert response.success is True
    engine.dispose.assert_awaited_once()
    engine_interrupt.assert_not_awaited()
    success_call = session_update.await_args
    assert success_call is not None
    assert success_call.kwargs["status"] == QuerySessionStatus.ACTIVE


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_session_execution_reuses_resolved_query_session(
    resolve_engine: Any,
) -> None:
    table = DataTable(columns=[], rows=[], row_count=0)
    engine = SimpleNamespace(
        connect=AsyncMock(),
        fetch_data_table=AsyncMock(return_value=table),
        dispose=AsyncMock(),
    )
    resolve_engine.side_effect = _resolve_engine_side_effect(engine)

    session_id = str(uuid.uuid4())
    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    service.get_or_create_session = AsyncMock(return_value=session_id)  # type: ignore[method-assign]

    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
        session_id=session_id,
    )

    assert response.success is True
    assert resolve_engine.await_args is not None
    resolve_kwargs = resolve_engine.await_args.kwargs
    assert resolve_kwargs["engine_type"] == QueryEngineType.DUCKDB
    request = resolve_kwargs["request"]
    assert request.session_id == session_id
    assert request.target_connection_id is None


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_native_target_routes_to_live_sql_engine(resolve_engine: Any) -> None:
    from kontext.schema import (
        CatalogConnection,
        CatalogConnectionCapabilities,
        CatalogConnectionConfig,
        CatalogConnectionKind,
        CatalogSourceKind,
    )

    table = DataTable(columns=[], rows=[], row_count=0)
    engine = SimpleNamespace(
        connect=AsyncMock(),
        fetch_data_table=AsyncMock(return_value=table),
        dispose=AsyncMock(),
    )
    resolve_engine.side_effect = _resolve_engine_side_effect(engine)

    connection_id = str(uuid.uuid4())
    connection = CatalogConnection.model_construct(
        id=connection_id,
        provider_kind=CatalogSourceKind.SQLSERVEREXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name="SQL Server",
        enabled=True,
        is_query_ready=True,
        config=CatalogConnectionConfig(database_name="warehouse"),
        capabilities=CatalogConnectionCapabilities(),
    )
    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    service._catalog_data_service = cast(
        Any, SimpleNamespace(get_connection_async=AsyncMock(return_value=connection))
    )

    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
        target_connection_id=connection_id,
    )

    assert response.success is True
    assert resolve_engine.await_args is not None
    resolve_kwargs = resolve_engine.await_args.kwargs
    assert resolve_kwargs["engine_type"] == QueryEngineType.SQLSERVER
    request = resolve_kwargs["request"]
    assert request.target_connection_id == connection_id
    assert request.session_id is None
    session_update.assert_not_awaited()


@pytest.mark.asyncio
@patch("kontext.query.in_process_query_session_service.resolve_engine_for_session")
async def test_disabled_native_target_is_rejected(resolve_engine: Any) -> None:
    from kontext.schema import (
        CatalogConnection,
        CatalogConnectionCapabilities,
        CatalogConnectionConfig,
        CatalogConnectionKind,
        CatalogSourceKind,
    )

    connection_id = str(uuid.uuid4())
    connection = CatalogConnection.model_construct(
        id=connection_id,
        provider_kind=CatalogSourceKind.SQLSERVEREXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name="SQL Server",
        enabled=False,
        is_query_ready=True,
        config=CatalogConnectionConfig(database_name="warehouse"),
        capabilities=CatalogConnectionCapabilities(),
    )
    session_update = AsyncMock(return_value=None)
    service = _make_service(session_update=session_update)
    service._catalog_data_service = cast(
        Any, SimpleNamespace(get_connection_async=AsyncMock(return_value=connection))
    )

    response = await service.execute_sql_with_session_management(
        project_id=_PROJECT_ID,
        sql_query="SELECT 1",
        target_connection_id=connection_id,
    )

    assert response.success is False
    assert "unavailable: disabled" in (response.error_message or "")
    resolve_engine.assert_not_called()
