"""Backfilling latest-turn and context usage on historical chat sessions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from kontext.agent.harness import SessionUsageSnapshot
from kontext.agentic.chat import sessions as chat_sessions
from kontext.agentic.chat.sessions import _backfill_session_usage, get_chat_session_resource
from kontext.schema import ChatSessionModel, PythonExecutionApprovalMode

PROJECT_ID = uuid4()


def _session(**overrides: Any) -> ChatSessionModel:
    return ChatSessionModel(
        id=str(uuid4()),
        project_id=str(PROJECT_ID),
        session_name="Session",
        date_created=datetime(2026, 5, 8, tzinfo=UTC),
        python_execution_approval_mode=PythonExecutionApprovalMode.ALWAYSASK,
        is_deleted=False,
        **overrides,
    )


def _service() -> MagicMock:
    service = MagicMock()
    service.update_token_usage_async = AsyncMock()
    return service


def _state_service(state_json: str | None) -> MagicMock:
    state_service = MagicMock()
    state_service.load_harness_state = AsyncMock(return_value=state_json)
    return state_service


@pytest.mark.asyncio
async def test_backfills_missing_usage_from_harness_state() -> None:
    session = _session(tokens_inbound=112_101, tokens_outbound=10_479)
    service = _service()
    snapshot = SessionUsageSnapshot(
        last_turn_input_tokens=14_372,
        last_turn_output_tokens=1_999,
        context_tokens=7_250,
    )

    with (
        patch.object(
            chat_sessions, "AgentRunStateDataService", return_value=_state_service("blob")
        ),
        patch.object(chat_sessions, "extract_session_usage", return_value=snapshot),
    ):
        updated = await _backfill_session_usage(
            service=service, project_id=PROJECT_ID, session=session
        )

    assert updated.context_tokens == 7_250
    assert updated.last_turn_tokens_inbound == 14_372
    assert updated.last_turn_tokens_outbound == 1_999
    assert updated.tokens_inbound == 112_101
    service.update_token_usage_async.assert_awaited_once_with(
        session_id=session.id,
        tokens_inbound=112_101,
        tokens_outbound=10_479,
        context_tokens=7_250,
        last_turn_tokens_inbound=14_372,
        last_turn_tokens_outbound=1_999,
    )


@pytest.mark.asyncio
async def test_skips_backfill_when_usage_already_recorded() -> None:
    session = _session(
        tokens_inbound=1000,
        tokens_outbound=200,
        context_tokens=800,
        last_turn_tokens_inbound=600,
        last_turn_tokens_outbound=100,
    )
    service = _service()
    state_service = _state_service("blob")

    with (
        patch.object(chat_sessions, "AgentRunStateDataService", return_value=state_service),
        patch.object(chat_sessions, "extract_session_usage") as extract,
    ):
        updated = await _backfill_session_usage(
            service=service, project_id=PROJECT_ID, session=session
        )

    assert updated is session
    state_service.load_harness_state.assert_not_awaited()
    extract.assert_not_called()
    service.update_token_usage_async.assert_not_awaited()


@pytest.mark.asyncio
async def test_skips_backfill_when_session_has_no_reported_tokens() -> None:
    session = _session()
    service = _service()
    state_service = _state_service("blob")

    with (
        patch.object(chat_sessions, "AgentRunStateDataService", return_value=state_service),
        patch.object(chat_sessions, "extract_session_usage") as extract,
    ):
        updated = await _backfill_session_usage(
            service=service, project_id=PROJECT_ID, session=session
        )

    assert updated is session
    state_service.load_harness_state.assert_not_awaited()
    extract.assert_not_called()


@pytest.mark.asyncio
async def test_backfill_leaves_session_unchanged_without_usable_state() -> None:
    session = _session(tokens_inbound=1000, tokens_outbound=200)
    service = _service()

    with (
        patch.object(chat_sessions, "AgentRunStateDataService", return_value=_state_service(None)),
        patch.object(chat_sessions, "extract_session_usage") as extract,
    ):
        updated = await _backfill_session_usage(
            service=service, project_id=PROJECT_ID, session=session
        )

    assert updated is session
    extract.assert_not_called()
    service.update_token_usage_async.assert_not_awaited()


@pytest.mark.asyncio
async def test_backfill_survives_extraction_failure() -> None:
    session = _session(tokens_inbound=1000, tokens_outbound=200)
    service = _service()

    with (
        patch.object(
            chat_sessions, "AgentRunStateDataService", return_value=_state_service("blob")
        ),
        patch.object(chat_sessions, "extract_session_usage", side_effect=RuntimeError("boom")),
    ):
        updated = await _backfill_session_usage(
            service=service, project_id=PROJECT_ID, session=session
        )

    assert updated is session
    service.update_token_usage_async.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_chat_session_resource_returns_backfilled_usage() -> None:
    session = _session(tokens_inbound=1000, tokens_outbound=200)
    service = _service()
    service.get_session_by_id_async = AsyncMock(return_value=session)
    snapshot = SessionUsageSnapshot(
        last_turn_input_tokens=600,
        last_turn_output_tokens=100,
        context_tokens=800,
    )

    with (
        patch.object(
            chat_sessions, "AgentRunStateDataService", return_value=_state_service("blob")
        ),
        patch.object(chat_sessions, "extract_session_usage", return_value=snapshot),
    ):
        result = await get_chat_session_resource(
            project_id=PROJECT_ID,
            chat_session_id=uuid4(),
            chat_session_data_service=service,
        )

    assert result is not None
    assert result.context_tokens == 800
    assert result.last_turn_tokens_inbound == 600
    assert result.last_turn_tokens_outbound == 100
