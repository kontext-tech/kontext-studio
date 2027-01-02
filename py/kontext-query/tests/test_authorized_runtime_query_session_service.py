from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from kontext.query.authorized_runtime_query_session_service import (
    AuthorizedRuntimeQuerySessionService,
)
from kontext.query.context import QueryAccessContext
from kontext.schema import (
    QueryResponse,
    QuerySessionModel,
    QuerySessionStatus,
)


def _access_context() -> QueryAccessContext:
    return QueryAccessContext(
        project_id=uuid4(),
        user_id=uuid4(),
        actor_label="User:test",
        effective_owner_id=uuid4(),
        project_scope=False,
    )


def _session(
    *,
    project_id: str,
    session_id: str | None = None,
    status: QuerySessionStatus = QuerySessionStatus.ACTIVE,
) -> QuerySessionModel:
    return QuerySessionModel.model_construct(
        id=session_id or str(uuid4()),
        project_id=project_id,
        owner_id=str(uuid4()),
        session_name="Session",
        status=status,
        created_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
async def test_get_or_create_session_reuses_compatible_session() -> None:
    access_context = _access_context()
    session_id = str(uuid4())
    session = _session(
        project_id=str(access_context.project_id),
        session_id=session_id,
    )
    data_service = MagicMock()
    data_service.get_session.return_value = session
    catalog_data_service = MagicMock()
    catalog_data_service.list_connections_async = AsyncMock(return_value=[])

    with patch(
        "kontext.query.authorized_runtime_query_session_service.QuerySessionDataService",
        return_value=data_service,
    ):
        service = AuthorizedRuntimeQuerySessionService(access_context=access_context)

    with (
        patch(
            "kontext.query.query_session_base.CatalogDataService",
            return_value=catalog_data_service,
        ),
        patch(
            "kontext.query.authorized_runtime_query_session_service.create_query_session",
            new=AsyncMock(),
        ) as create_session_mock,
        patch(
            "kontext.query.authorized_runtime_query_session_service.initialize_session_sync",
            new=AsyncMock(),
        ) as init_mock,
    ):
        result = await service.get_or_create_session(
            project_id=access_context.project_id,
            session_id=session_id,
        )

    assert result == session_id
    create_session_mock.assert_not_awaited()
    init_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_execute_sql_with_session_management_uses_canonical_execution_path() -> None:
    access_context = _access_context()
    data_service = MagicMock()

    with patch(
        "kontext.query.authorized_runtime_query_session_service.QuerySessionDataService",
        return_value=data_service,
    ):
        service = AuthorizedRuntimeQuerySessionService(access_context=access_context)

    expected_response = QueryResponse(
        success=True,
        data_id="550e8400-e29b-41d4-a716-446655440099",
    )

    with (
        patch.object(
            service,
            "get_or_create_session",
            new=AsyncMock(return_value="550e8400-e29b-41d4-a716-446655440000"),
        ),
        patch(
            "kontext.query.authorized_runtime_query_session_service.execute_query_sync",
            new=AsyncMock(return_value=expected_response),
        ) as execute_mock,
    ):
        response = await service.execute_sql_with_session_management(
            project_id=access_context.project_id,
            sql_query="SELECT 1",
            chat_session_id="550e8400-e29b-41d4-a716-446655440001",
            parent_run_id="550e8400-e29b-41d4-a716-446655440002",
            store_result_as_resource=True,
        )

    assert response is expected_response
    assert execute_mock.await_args is not None
    execute_request = execute_mock.await_args.kwargs["request"]
    assert execute_request.chat_session_id == "550e8400-e29b-41d4-a716-446655440001"
    assert execute_request.parent_run_id == "550e8400-e29b-41d4-a716-446655440002"
    assert execute_request.session_id == "550e8400-e29b-41d4-a716-446655440000"


@pytest.mark.asyncio
async def test_execute_sql_targets_native_connection_via_targeted_path() -> None:
    access_context = _access_context()
    data_service = MagicMock()

    with patch(
        "kontext.query.authorized_runtime_query_session_service.QuerySessionDataService",
        return_value=data_service,
    ):
        service = AuthorizedRuntimeQuerySessionService(access_context=access_context)

    expected_response = QueryResponse(success=True, data_id="550e8400-e29b-41d4-a716-446655440099")
    target_connection_id = str(uuid4())

    with (
        patch.object(
            service,
            "get_or_create_session",
            new=AsyncMock(),
        ) as get_or_create_mock,
        patch(
            "kontext.query.authorized_runtime_query_session_service.execute_targeted_query_sync",
            new=AsyncMock(return_value=expected_response),
        ) as targeted_mock,
    ):
        response = await service.execute_sql_with_session_management(
            project_id=access_context.project_id,
            sql_query="SELECT 1",
            target_connection_id=target_connection_id,
        )

    assert response is expected_response
    get_or_create_mock.assert_not_awaited()
    assert targeted_mock.await_args is not None
    assert targeted_mock.await_args.kwargs["target_connection_id"] == target_connection_id
