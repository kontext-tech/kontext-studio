"""Context and tool-execution scope tests."""

from __future__ import annotations

from kontext.agentic.core import (
    AgentContext,
    ToolExecutionContext,
    agent_context_scope,
)


def test_runtime_tool_context_can_be_used_with_validate_call():
    from pydantic import validate_call

    from kontext.agentic.core import RuntimeToolContext

    @validate_call
    def entrypoint(run_context: RuntimeToolContext | None = None) -> bool:
        return run_context is None

    assert entrypoint() is True


def test_agent_context_scope_sets_and_resets_current_execution_context() -> None:
    from kontext.agentic.core.context import get_tool_context

    with agent_context_scope(
        AgentContext(project_id="project-id", session_id="session-id"),
        ToolExecutionContext(project_id="project-id", session_id="session-id"),
    ):
        context = get_tool_context()
        assert context is not None
        assert context.project_id == "project-id"
        assert context.session_id == "session-id"

    assert get_tool_context() is None
