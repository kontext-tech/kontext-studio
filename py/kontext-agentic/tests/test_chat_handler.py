from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from kontext.agentic.chat.context import resolve_run_state_store
from kontext.agentic.chat.workflow import load_session_messages
from kontext.agentic.core import (
    KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY,
    KONTEXT_SESSION_NAMESPACE,
    SharedSessionStore,
    create_kontext_session_state,
)
from kontext.common.protocols import MessageRecord
from kontext.common.testing import InMemorySessionPersistence
from kontext.schema import (
    ChatMessage,
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatRequest,
    ChatTextSegment,
)


def test_shared_session_store_bind_sets_current_execution_run_id() -> None:
    session_state = create_kontext_session_state()

    SharedSessionStore(session_state).bind_current_execution_run_id("run-123")

    assert (
        session_state[KONTEXT_SESSION_NAMESPACE][KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY]
        == "run-123"
    )


def test_shared_session_store_bind_clears_current_execution_run_id() -> None:
    session_state = create_kontext_session_state()
    session_state[KONTEXT_SESSION_NAMESPACE][KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY] = (
        "stale-run"
    )

    SharedSessionStore(session_state).bind_current_execution_run_id(None)

    assert (
        KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY not in session_state[KONTEXT_SESSION_NAMESPACE]
    )


def test_resolve_run_state_store_requires_provider_capability() -> None:
    provider = MagicMock()
    provider.get_agent_run_state_service.return_value = None

    with pytest.raises(RuntimeError, match="run-state persistence is not available"):
        resolve_run_state_store(provider)


@pytest.mark.asyncio
async def test_load_session_messages_uses_provider_run_state_store() -> None:
    from uuid import uuid4

    session_id = str(uuid4())
    store = InMemorySessionPersistence()
    user_message = ChatMessage(
        id="message-1",
        type=ChatMessageType.USER,
        status=ChatMessageStatus.COMPLETED,
        segments=[ChatMessageSegment(ChatTextSegment(content="hello"))],
    )
    await store.replace_session_messages(
        session_id,
        [MessageRecord(session_id=session_id, message_json=user_message.model_dump_json())],
    )
    provider = MagicMock()
    provider.get_agent_run_state_service.return_value = store

    messages = await load_session_messages(
        ChatRequest(project_id=str(uuid4()), session_id=session_id, message=""),
        provider,
    )

    assert [message.id for message in messages] == ["message-1"]
