from __future__ import annotations

from unittest.mock import MagicMock

from kontext.query.in_process_query_session_service import (
    InProcessQuerySessionService,
)
from kontext.runtime.providers.local import LocalRuntimeProvider


def test_get_query_session_service_returns_explicit_override() -> None:
    query_session_service = MagicMock()

    provider = LocalRuntimeProvider(
        "550e8400-e29b-41d4-a716-446655440000",
        query_session_service=query_session_service,
    )

    service = provider.get_query_session_service()

    assert service is query_session_service


def test_get_query_session_service_falls_back_to_local_service() -> None:
    provider = LocalRuntimeProvider("550e8400-e29b-41d4-a716-446655440000")

    service = provider.get_query_session_service()

    assert isinstance(service, InProcessQuerySessionService)


def test_get_agent_run_state_service_returns_local_persistence() -> None:
    from kontext.data import AgentRunStateDataService

    provider = LocalRuntimeProvider("550e8400-e29b-41d4-a716-446655440000")

    service = provider.get_agent_run_state_service()

    assert isinstance(service, AgentRunStateDataService)
    assert provider.get_agent_run_state_service() is service


def test_get_query_execution_engine_returns_live_sql_for_restored_engines() -> None:
    from kontext.common.query.engine import QueryEngineRequest
    from kontext.engine.session.live_sql import LiveSqlQueryEngine
    from kontext.schema import QueryEngineType

    project_id = "550e8400-e29b-41d4-a716-446655440000"
    provider = LocalRuntimeProvider(project_id)

    for engine_type in (QueryEngineType.SQLSERVER, QueryEngineType.ORACLE):
        engine = provider.get_query_execution_engine(
            engine_type,
            request=QueryEngineRequest(
                project_id=project_id,
                catalog_connection_id="550e8400-e29b-41d4-a716-446655440001",
            ),
        )

        assert isinstance(engine, LiveSqlQueryEngine)


def test_get_query_execution_engine_requires_catalog_connection_for_live_sql() -> None:
    import pytest

    from kontext.common.query.engine import QueryEngineRequest
    from kontext.schema import QueryEngineType

    project_id = "550e8400-e29b-41d4-a716-446655440000"
    provider = LocalRuntimeProvider(project_id)

    with pytest.raises(ValueError, match="must carry catalog_connection_id"):
        provider.get_query_execution_engine(
            QueryEngineType.SQLSERVER,
            request=QueryEngineRequest(project_id=project_id),
        )
