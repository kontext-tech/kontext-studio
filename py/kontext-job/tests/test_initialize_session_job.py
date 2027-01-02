from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from kontext.jobs.job_context import JobContext
from kontext.query.jobs.initialize_session_job import InitializeSessionJob
from kontext.schema import QueryEngineType, QuerySessionModel, QuerySessionStatus


@pytest.mark.asyncio
async def test_initialize_session_connects_federated_duckdb_session() -> None:
    session_id = str(uuid.uuid4())
    project_id = str(uuid.uuid4())
    session = QuerySessionModel.model_construct(
        id=session_id,
        project_id=project_id,
        session_name="Agent Session",
        status=QuerySessionStatus.INITIALIZING,
    )
    query_session_service = MagicMock()
    query_session_service.get_query_session = AsyncMock(return_value=session)
    query_session_service.update_query_session = AsyncMock(return_value=session)

    context = MagicMock(spec=JobContext)
    context.project_id = project_id
    context.job_run_id = str(uuid.uuid4())
    context.log_info = AsyncMock()
    context.log_error = AsyncMock()
    context.get_runtime_provider = MagicMock(return_value=MagicMock())
    context.get_query_session_service = MagicMock(return_value=query_session_service)

    engine = SimpleNamespace(connect=AsyncMock(), dispose=AsyncMock())

    with patch(
        "kontext.query.jobs.initialize_session_job.resolve_engine_for_session",
        new=AsyncMock(return_value=engine),
    ) as resolve_engine:
        result = await InitializeSessionJob().execute(
            context,
            {"session_id": session_id, "project_id": project_id},
        )

    assert result.success is True
    assert resolve_engine.await_args is not None
    resolve_kwargs = resolve_engine.await_args.kwargs
    assert resolve_kwargs["engine_type"] == QueryEngineType.DUCKDB
    request = resolve_kwargs["request"]
    assert request.project_id == project_id
    assert request.session_id == session_id
    assert request.target_connection_id is None
    query_session_service.update_query_session.assert_awaited_once()
    update_kwargs = query_session_service.update_query_session.await_args.kwargs
    assert update_kwargs["status"] == QuerySessionStatus.ACTIVE
    engine.dispose.assert_awaited_once()
