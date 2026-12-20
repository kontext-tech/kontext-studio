from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from kontext.jobs.job_context import JobContext
from kontext.query.jobs.initialize_session_job import InitializeSessionJob
from kontext.schema import QueryEngineType, QuerySessionModel, QuerySessionStatus


@pytest.mark.asyncio
async def test_initialize_session_hydrates_live_sql_scope_from_session() -> None:
    session_id = str(uuid.uuid4())
    project_id = str(uuid.uuid4())
    connection_id = str(uuid.uuid4())
    entity_id = str(uuid.uuid4())
    session = QuerySessionModel.model_construct(
        id=session_id,
        project_id=project_id,
        session_name="Live SQL",
        status=QuerySessionStatus.INITIALIZING,
        engine_type=QueryEngineType.SQLSERVER,
        catalog_connection_id=connection_id,
        default_namespace="dbo",
        default_entity_id=entity_id,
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

    engine = SimpleNamespace(connect=AsyncMock(), get_session_file_size=lambda: None)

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
    assert resolve_kwargs["engine_type"] == QueryEngineType.SQLSERVER
    request = resolve_kwargs["request"]
    assert request.catalog_connection_id == connection_id
    assert request.default_namespace == "dbo"
    assert request.default_entity_id == entity_id
