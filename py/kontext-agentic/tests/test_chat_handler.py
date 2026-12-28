from __future__ import annotations

from typing import Any, cast
from unittest.mock import MagicMock

from kontext.agentic.chat_handler import ChatHandler
from kontext.agentic.core import (
    KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY,
    KONTEXT_SESSION_NAMESPACE,
    SharedSessionStore,
    create_kontext_session_state,
)


def test_bind_current_execution_run_id_delegates_to_agent() -> None:
    handler = ChatHandler()
    agent = MagicMock()

    handler._bind_current_execution_run_id(
        agent=cast("Any", agent),
        current_execution_run_id="run-123",
    )

    agent.bind_current_execution_run_id.assert_called_once_with("run-123")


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
