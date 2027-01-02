"""Execution and construction context for Kontext agents."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence

    from kontext.common.catalog.catalog_aliases import DataSourceScope
    from kontext.common.contracts import AgentConfig, ModelRuntime
    from kontext.common.protocols import AgentRuntimeProviderProtocol, SessionPersistenceProtocol
    from kontext.schema import AttachedDataSource, ProjectModel, ToolCall

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentCreationContext:
    """Context required to construct an agent runtime."""

    config: AgentConfig
    project: ProjectModel
    runtime_provider: AgentRuntimeProviderProtocol
    # Binding plus run-scoped credentials, resolved by composition.
    model: ModelRuntime
    # Platform-owned run-state store receiving snapshots and the state document.
    session_persistence: SessionPersistenceProtocol
    session_id: str | None = None
    user_id: str | None = None
    query_session_id: str | None = None
    data_sources: list[DataSourceScope] | None = None
    attached_data_sources: list[AttachedDataSource] | None = None
    attached_data_summary: str | None = None
    working_tables_summary: str | None = None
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
class RuntimeToolContextProtocol(Protocol):
    """Runtime context passed to tool methods."""

    session_state: dict[str, Any] | None

    @classmethod
    def __get_pydantic_core_schema__(cls, _source_type: Any, _handler: Any) -> Any:
        """Treat runtime tool context as an arbitrary object for call validation."""
        from pydantic_core import core_schema

        return core_schema.any_schema()


def get_session_state(context: RuntimeToolContextProtocol | None) -> dict[str, Any] | None:
    """Resolve a mutable session-state mapping from a runtime tool context."""
    if context is None:
        return None
    return getattr(context, "session_state", None)
