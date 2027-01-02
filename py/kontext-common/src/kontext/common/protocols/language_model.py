"""Language-model service contracts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from kontext.schema import CuratedModel, ModelReasoningEffort

    from ..contracts import AgentConfig


class LanguageModelServiceProtocol(Protocol):
    """Protocol defining the interface for model resolution."""

    def get_model_definition(
        self, model_id: str, provider: str | None = None
    ) -> CuratedModel | None: ...

    def list_model_definitions(self, provider: str | None = None) -> list[CuratedModel]: ...

    def get_agent_config(self) -> AgentConfig: ...

    def get_reasoning_effort(self, task_profile: str | None = None) -> ModelReasoningEffort: ...
