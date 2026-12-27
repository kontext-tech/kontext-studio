"""Internal agent metadata models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AgentKind(StrEnum):
    SQL = "sql"
    CHART = "chart"
    NOTEBOOK = "notebook"
    PYTHON = "python"
    # A coordinating agent that delegates to member agents. The persisted string
    # value stays "team" for compatibility with existing agent-type data;
    # `TEAM` is kept as an alias so old call sites keep resolving.
    COORDINATOR = "team"
    TEAM = "team"


@dataclass(frozen=True)
class AgentDescriptor:
    id: AgentKind | str
    name: str
    icon: str
    description: str
