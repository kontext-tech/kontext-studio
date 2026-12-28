from __future__ import annotations

from kontext.agentic.core import (
    KONTEXT_SESSION_CURRENT_EXECUTION_RUN_ID_KEY,
    KONTEXT_SESSION_NAMESPACE,
    SharedSessionStore,
    create_kontext_session_state,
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
