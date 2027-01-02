"""Agent runtime storage contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AgentRuntimeStorageConfig:
    scratchboard_dir: str
    semantic_index_dir: str


class AgentRuntimeStorageProtocol(Protocol):
    """Protocol defining the interface for agent runtime storage."""

    def get_storage_config(self, project_id: str) -> AgentRuntimeStorageConfig: ...
