from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from kontext.agentic.chat import sessions
from kontext.agentic.chat.sessions import load_chat_session
from kontext.schema import ChatSessionModel

SESSION_ID = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
PROJECT_ID = "c1658a20-3558-4f89-b719-9573ef5e271b"


@pytest.mark.asyncio
async def test_load_chat_session_uses_service_when_available():
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.get_session.return_value = session
    fallback = AsyncMock()

    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        project_id=PROJECT_ID,
        chat_session_service=service,
    )

    assert result is session
    service.get_session.assert_awaited_once_with(SESSION_ID)
    fallback.assert_not_awaited()


@pytest.mark.asyncio
async def test_load_chat_session_falls_back_to_storage_when_service_fails(monkeypatch):
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.get_session.side_effect = RuntimeError("service unavailable")
    fallback = AsyncMock(return_value=session)
    monkeypatch.setattr(sessions, "get_chat_session_resource", fallback)

    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        project_id=PROJECT_ID,
        chat_session_service=service,
    )

    assert result is session
    fallback.assert_awaited_once_with(
        project_id=UUID(PROJECT_ID),
        chat_session_id=UUID(SESSION_ID),
    )


@pytest.mark.asyncio
async def test_load_chat_session_without_service_uses_storage(monkeypatch):
    session = cast(ChatSessionModel, object())
    fallback = AsyncMock(return_value=session)
    monkeypatch.setattr(sessions, "get_chat_session_resource", fallback)

    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        project_id=PROJECT_ID,
        chat_session_service=None,
    )

    assert result is session
    fallback.assert_awaited_once()
