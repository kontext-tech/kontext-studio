"""Execution and construction context for Kontext agents."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from .tool_result_sidecar import InMemoryToolResultSidecar, ToolResultSidecar

if TYPE_CHECKING:
    from collections.abc import Generator, Sequence

    from kontext.common.contracts import AgentConfig, ModelRuntime
    from kontext.common.protocols import AgentRuntimeProviderProtocol, SessionPersistence
    from kontext.schema import AttachedDataSource, ProjectModel, ToolCall

logger = logging.getLogger(__name__)


@dataclass
class ToolExecutionContext:
    """Context for tool execution state within a streaming turn.

    ``tool_results`` holds typed payloads keyed by explicit result identity
    (transient/durable artifact ids), shared across tool calls of the same
    session, typed by the :class:`ToolResultSidecar` port. The runtime owns
    the concrete store and injects it at scope creation; the in-memory default
    exists for scope helpers and tests.
    """

    project_id: str
    session_id: str | None = None
    tool_results: ToolResultSidecar = field(default_factory=InMemoryToolResultSidecar)


@dataclass
class AgentContext:
    """Context for an agent run/action."""

    project_id: str
    session_id: str


@dataclass(frozen=True)
class AgentCreationContext:
    """Context required to construct an agent runtime."""

    config: AgentConfig
    project: ProjectModel
    runtime_provider: AgentRuntimeProviderProtocol
    # Binding plus run-scoped credentials, resolved by composition.
    model: ModelRuntime
    # Platform-owned run-state store receiving snapshots and the state document.
    session_persistence: SessionPersistence
    session_id: str | None = None
    user_id: str | None = None
    query_session_id: str | None = None
    catalog_connection_id: str | None = None
    default_namespace: str | None = None
    default_entity_id: str | None = None
    engine_type: str | None = None
    attached_data_sources: list[AttachedDataSource] | None = None
    attached_data_summary: str | None = None
    # Curated context-window size for the resolved model, resolved by composition
    # through `kontext-llm` so the runtime never imports that package.
    context_window: int | None = None


@dataclass(frozen=True)
class StreamOptions:
    """Options for streaming an agent run.

    ``tool_outputs`` resume a paused run whose required tools were executed
    externally (HITL); ``run_id`` optionally identifies the paused run so stale
    outputs cannot resume a different pause. ``emit_tool_call_events`` is the
    client-visibility policy for tool-call events.
    """

    tool_outputs: Sequence[ToolCall] | None = None
    run_id: str | None = None
    emit_tool_call_events: bool = True


@runtime_checkable
class RuntimeToolContext(Protocol):
    """Runtime context passed to tool methods."""

    session_state: dict[str, Any] | None

    @classmethod
    def __get_pydantic_core_schema__(cls, _source_type: Any, _handler: Any) -> Any:
        """Treat runtime tool context as an arbitrary object for call validation."""
        from pydantic_core import core_schema

        return core_schema.any_schema()


# Loop-local contextvars installed for the duration of one streaming turn by
# `agent_context_scope`; tools resolve the current execution context and sidecar
# through them (awaited tool calls inherit the context).
_agent_context_var: ContextVar[AgentContext | None] = ContextVar("agent_context", default=None)
_tool_context_var: ContextVar[ToolExecutionContext | None] = ContextVar(
    "tool_context", default=None
)


def get_tool_context(session_id: str | None = None) -> ToolExecutionContext | None:
    """Get the current tool execution context."""
    _ = session_id
    return _tool_context_var.get()


def get_tool_sidecar(session_id: str | None = None) -> ToolResultSidecar | None:
    """Get the current turn's tool-result sidecar, if a tool context exists."""
    ctx = get_tool_context(session_id)
    return ctx.tool_results if ctx is not None else None


@contextmanager
def agent_context_scope(
    ctx: AgentContext,
    tool_ctx: ToolExecutionContext | None = None,
) -> Generator[AgentContext, None, None]:
    """Scope both agent and tool execution context for one streaming turn."""
    token = _agent_context_var.set(ctx)

    if tool_ctx is None:
        tool_ctx = ToolExecutionContext(project_id=ctx.project_id, session_id=ctx.session_id)

    tool_token = _tool_context_var.set(tool_ctx)
    try:
        yield ctx
    finally:
        _agent_context_var.reset(token)
        _tool_context_var.reset(tool_token)


def get_session_state(context: RuntimeToolContext | None) -> dict[str, Any] | None:
    """Resolve a mutable session-state mapping from a runtime tool context."""
    if context is None:
        return None
    return getattr(context, "session_state", None)
