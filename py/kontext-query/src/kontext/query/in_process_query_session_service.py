"""In-process query-session adapter.

This is the local/direct-access implementation of
:class:`~kontext.common.protocols.QuerySessionServiceProtocol`. It lives in
``kontext-query`` (the orchestration layer) rather than ``kontext-engine`` so
that the engine package stays pure compute: the engine depends only on the
``QueryExecutionEngineProtocol`` port and orchestration depends on the engine resolver,
never the other way around.

A future cloud deployment can provide a different
``QuerySessionServiceProtocol`` implementation (for example one backed by a
remote query service) without touching either layer.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from typing import cast
from uuid import UUID

from kontext.common.artifacts.provenance import build_data_identity_key
from kontext.common.catalog.connector_specs import resolve_query_engine_type_for_connection
from kontext.common.constants import QueryConstants
from kontext.common.protocols import RuntimeProviderProtocol
from kontext.common.query.engine import QueryEngineRequest, WorkingTable
from kontext.common.query.result_materialization import should_persist_result
from kontext.common.query.session_locks import session_execution_lock
from kontext.data import CatalogDataService
from kontext.jobs.working_table_hydration import load_chat_working_tables
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    CreateQuerySessionRequest,
    QueryEngineType,
    QueryResponse,
    QuerySessionModel,
    QuerySessionStatus,
    TriggerActorModel,
)

from .engine_factory import resolve_engine_for_session
from .query_session_base import BaseQuerySessionService
from .query_session_service import QuerySessionService

logger = logging.getLogger(__name__)


class InProcessQuerySessionService(BaseQuerySessionService):
    """Direct-access query-session service for in-process (local) execution."""

    def __init__(self, project_id: str, *, runtime_provider: RuntimeProviderProtocol) -> None:
        from kontext.data import QuerySessionDataService

        self._project_id = str(project_id)
        self._runtime_provider = runtime_provider
        self._service = QuerySessionService(self._project_id)
        self._data_service = QuerySessionDataService(self._project_id)
        self._catalog_data_service = CatalogDataService(self._project_id)

    async def get_query_session(
        self, session_id: UUID | str, project_id: UUID | str
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        return await self._service.get_query_session(session_id, project_id)

    async def create_query_session(
        self,
        project_id: UUID | str,
        session_name: str | None = None,
    ) -> tuple[str, str | None]:
        self._validate_project_id(project_id)
        request = CreateQuerySessionRequest(
            project_id=str(project_id),
            session_name=session_name,
        )
        session = await self._service.create_session_async(request, user_id=None)
        return str(session.id), None

    async def close_query_session(self, session_id: UUID | str, project_id: UUID | str) -> bool:
        self._validate_project_id(project_id)
        closed = await asyncio.to_thread(self._data_service.delete_session, str(session_id), None)
        return bool(closed)

    async def _load_working_tables(
        self,
        chat_session_id: UUID | str | None,
        working_table_ids: Sequence[str] | None = None,
    ) -> tuple[WorkingTable, ...]:
        return await load_chat_working_tables(
            project_id=self._project_id,
            chat_session_id=str(chat_session_id) if chat_session_id else None,
            chat_session_service=self._runtime_provider.get_chat_session_service(),
            file_service=self._runtime_provider.get_file_service(),
            working_table_ids=working_table_ids,
        )

    async def execute_sql_with_session_management(
        self,
        project_id: UUID | str,
        sql_query: str,
        session_id: UUID | str | None = None,
        target_connection_id: UUID | str | None = None,
        query_timeout_seconds: int | None = None,
        triggered_by: TriggerActorModel | None = None,
        chat_session_id: UUID | str | None = None,
        parent_run_id: UUID | str | None = None,
        store_result_as_resource: bool = False,
        store_result_threshold_rows: int | None = None,
        store_result_name: str | None = None,
        working_table_ids: Sequence[str] | None = None,
    ) -> QueryResponse:
        self._validate_project_id(project_id)
        # ``parent_run_id`` chains job-routed executions only. This in-process
        # implementation runs synchronously inside the request (no managed run
        # to link) and accepts the parameter purely for protocol parity with
        # the queued-job implementation of ``execute_sql_with_session_management``.
        if target_connection_id:
            connection = await self._catalog_data_service.get_connection_async(
                str(target_connection_id)
            )
            if connection is None:
                return QueryResponse(
                    result=None,
                    total_execution_time_ms=0,
                    success=False,
                    error_message=f"Data source {target_connection_id} was not found.",
                    data_id=None,
                    sql=sql_query,
                )
            if not connection.enabled or not connection.is_query_ready:
                reason = (
                    "disabled"
                    if not connection.enabled
                    else connection.readiness_reason or "not ready"
                )
                return QueryResponse(
                    result=None,
                    total_execution_time_ms=0,
                    success=False,
                    error_message=(
                        f"Data source '{connection.display_name}' is unavailable: {reason}."
                    ),
                    data_id=None,
                    sql=sql_query,
                )
            target_engine_type = resolve_query_engine_type_for_connection(connection)
            if target_engine_type != QueryEngineType.DUCKDB:
                return await self._execute_query(
                    project_id=project_id,
                    sql_query=sql_query,
                    engine_type=target_engine_type,
                    request=QueryEngineRequest(
                        project_id=str(project_id),
                        target_connection_id=str(target_connection_id),
                    ),
                    session_id=None,
                    target_connection_id=str(target_connection_id),
                    query_timeout_seconds=query_timeout_seconds,
                    triggered_by=triggered_by,
                    chat_session_id=chat_session_id,
                    store_result_as_resource=store_result_as_resource,
                    store_result_threshold_rows=store_result_threshold_rows,
                    store_result_name=store_result_name,
                )

        effective_session_id = await self.get_or_create_session(
            project_id=project_id,
            session_id=session_id,
            session_name="Agent Session",
        )
        working_tables = await self._load_working_tables(chat_session_id, working_table_ids)
        return await self._execute_query(
            project_id=project_id,
            sql_query=sql_query,
            engine_type=QueryEngineType("DuckDB"),
            request=QueryEngineRequest(
                project_id=str(project_id),
                session_id=effective_session_id,
                working_tables=working_tables,
            ),
            session_id=effective_session_id,
            target_connection_id=None,
            query_timeout_seconds=query_timeout_seconds,
            triggered_by=triggered_by,
            chat_session_id=chat_session_id,
            store_result_as_resource=store_result_as_resource,
            store_result_threshold_rows=store_result_threshold_rows,
            store_result_name=store_result_name,
        )

    async def _execute_query(
        self,
        *,
        project_id: UUID | str,
        sql_query: str,
        engine_type: QueryEngineType,
        request: QueryEngineRequest,
        session_id: str | None,
        target_connection_id: str | None,
        query_timeout_seconds: int | None,
        triggered_by: TriggerActorModel | None,
        chat_session_id: UUID | str | None,
        store_result_as_resource: bool,
        store_result_threshold_rows: int | None,
        store_result_name: str | None,
    ) -> QueryResponse:
        engine = None
        query_timed_out = False
        start_time = time.time()
        try:
            # Serialize per-session bookkeeping; native targets lock per
            # connection so unrelated sessions never block each other.
            lock_key = (
                str(session_id)
                if session_id
                else f"__ephemeral__{project_id}__{target_connection_id or 'federated'}"
            )
            async with session_execution_lock(lock_key):
                # Stop/dispose the engine before releasing the lock: a timed-out
                # query's executor thread can still be running, and the next
                # query on this session must not race it.
                try:
                    engine = await resolve_engine_for_session(
                        engine_type=engine_type,
                        runtime_provider=self._runtime_provider,
                        request=request,
                    )
                    await engine.connect()

                    # Always bound the query: an unbounded query would block
                    # every later query on this session. An explicit
                    # caller-provided timeout wins; None gets the default guard.
                    effective_timeout = (
                        query_timeout_seconds
                        if query_timeout_seconds
                        else QueryConstants.DEFAULT_QUERY_TIMEOUT_SECONDS
                    )
                    try:
                        table = await asyncio.wait_for(
                            engine.fetch_data_table(
                                sql_query, max_rows=QueryConstants.MAX_FETCH_ROWS
                            ),
                            timeout=effective_timeout,
                        )
                    except TimeoutError:
                        # Stop the orphaned query thread so disposal can close
                        # the connection without racing it. Re-raise with a
                        # message so callers (and the agent) can act on it.
                        query_timed_out = True
                        raise TimeoutError(
                            f"SQL query timed out after {effective_timeout} seconds"
                        ) from None

                    total_execution_time_ms = int((time.time() - start_time) * 1000)
                    identity_key = (
                        build_data_identity_key(
                            sql_query,
                            target_connection_id=target_connection_id,
                            engine_type=engine_type,
                        )
                        if table and (table.row_count or 0) > 0
                        else None
                    )
                    response = QueryResponse(
                        result=table,
                        total_execution_time_ms=total_execution_time_ms,
                        success=True,
                        error_message=None,
                        data_id=None,
                        sql=sql_query,
                        provenance=ArtifactProvenance(
                            origin=ArtifactOrigin.SQLQUERY,
                            created_by=triggered_by,
                            chat_session_id=(str(chat_session_id) if chat_session_id else None),
                            identity_key=identity_key,
                        ),
                    )

                    persist_result = bool(table) and should_persist_result(
                        row_count=(table.row_count or 0) if table else 0,
                        store_as_resource=store_result_as_resource,
                        threshold_rows=store_result_threshold_rows,
                    )

                    if persist_result and table:
                        file_service = self._runtime_provider.get_file_service()
                        if file_service is None:
                            logger.warning("File service unavailable; skipping result storage.")
                        else:
                            file_id = await file_service.store_query_results_as_file(
                                project_id=project_id,
                                query_response=response,
                                session_id=session_id,
                                name=store_result_name,
                                chat_session_id=chat_session_id,
                            )
                            if file_id:
                                response.data_id = file_id
                                if response.result and response.result.rows:
                                    response.result.rows = response.result.rows[
                                        : QueryConstants.PREVIEW_ROW_LIMIT
                                    ]

                    if session_id:
                        await self._service.update_query_session(
                            session_id=session_id,
                            project_id=project_id,
                            status=QuerySessionStatus.ACTIVE,
                        )
                    return response
                finally:
                    if engine:
                        if query_timed_out:
                            # Best-effort: engines that support it stop the
                            # orphaned query thread so disposal never races it.
                            interrupt = cast(
                                "Callable[[], Awaitable[None]] | None",
                                getattr(engine, "interrupt", None),
                            )
                            if callable(interrupt):
                                with suppress(Exception):
                                    await interrupt()
                        await engine.dispose()

        except Exception as exc:
            logger.exception("Failed to execute SQL with in-process session")
            if session_id:
                await self._service.update_query_session(
                    session_id=session_id,
                    project_id=project_id,
                    status=QuerySessionStatus.ERROR,
                    metadata=str(exc),
                )
            total_execution_time_ms = int((time.time() - start_time) * 1000)
            return QueryResponse(
                result=None,
                total_execution_time_ms=total_execution_time_ms,
                success=False,
                error_message=f"SQL execution failed: {exc}",
                data_id=None,
                sql=sql_query,
            )

    async def update_query_session(
        self,
        session_id: UUID | str,
        project_id: UUID | str,
        session_name: str | None = None,
        status: QuerySessionStatus | None = None,
        metadata: str | None = None,
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        return await self._service.update_query_session(
            session_id=session_id,
            project_id=project_id,
            session_name=session_name,
            status=status,
            metadata=metadata,
        )
