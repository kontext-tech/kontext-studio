"""Runtime construction context passed from composition."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kontext.common.contracts import AgentConfig, ModelRuntime
    from kontext.common.protocols import AgentRuntimeProviderProtocol
    from kontext.schema import AttachedDataSource, ProjectModel

    from ..persistence import SessionPersistence


@dataclass(frozen=True)
class AgentCreationContext:
    """Framework-neutral context required to construct an agent runtime."""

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
