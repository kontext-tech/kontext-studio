from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock

import pytest

from kontext.agentic.chat.sessions import load_chat_session
from kontext.schema import ChatSessionModel

SESSION_ID = "c5dcdeff-aba0-43e0-95a4-b60074a01381"


@pytest.mark.asyncio
async def test_load_chat_session_uses_provider_service():
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.get_session.return_value = session

    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        chat_session_service=service,
    )

    assert result is session
    service.get_session.assert_awaited_once_with(SESSION_ID)


@pytest.mark.asyncio
async def test_load_chat_session_propagates_provider_errors():
    service = AsyncMock()
    service.get_session.side_effect = RuntimeError("service unavailable")

    with pytest.raises(RuntimeError, match="service unavailable"):
        await load_chat_session(
            chat_session_id=SESSION_ID,
            chat_session_service=service,
        )


@pytest.mark.asyncio
async def test_load_chat_session_returns_none_without_provider_capability():
    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        chat_session_service=None,
    )

    assert result is None
