"""Context and tool-execution scope tests."""

from __future__ import annotations


def test_runtime_tool_context_can_be_used_with_validate_call():
    from pydantic import validate_call

    from kontext.agentic.core import RuntimeToolContextProtocol

    @validate_call
    def entrypoint(run_context: RuntimeToolContextProtocol | None = None) -> bool:
        return run_context is None

    assert entrypoint() is True
