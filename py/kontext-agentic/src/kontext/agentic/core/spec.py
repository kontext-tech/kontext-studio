"""Declarative agent specifications.

An :class:`AgentSpec` is the declarative description of an agentic system: what
it is (descriptor + instructions), what it can do (tools), and how it composes
(``members``). It carries no runtime objects.

Composition is a field, not a type. A coordinator is simply an ``AgentSpec``
whose ``members`` is non-empty:

- ``members == ()``  -> a leaf agent
- ``members != ()``  -> a coordinating agent that delegates to its members
  through the runtime's explicit delegation tool
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .metadata import AgentDescriptor, AgentKind
from .toolkits import FrameworkToolkit

if TYPE_CHECKING:
    from kontext.common.contracts import AgentConfig

# A tool is either a neutral toolkit or a bare callable with runtime metadata.
AgentTool = FrameworkToolkit | Callable[..., Any]


@dataclass(frozen=True)
class AgentSpec:
    """Declarative description of an agentic system."""

    descriptor: AgentDescriptor
    instructions: str
    role: str | None = None
    tools: tuple[AgentTool, ...] = ()
    members: tuple[AgentSpec, ...] = ()
    session_state: dict[str, Any] | None = None
    add_session_state_to_context: bool = False
    # Per-spec runtime-config override (e.g. a member built with a different
    # task profile). ``None`` inherits the composing context's config.
    config: AgentConfig | None = None


def normalize_agent_kind(agent_type: AgentKind | str | None) -> AgentKind:
    """Normalize an agent-type input to a canonical :class:`AgentKind`.

    Unknown strings and ``None`` normalize to :class:`AgentKind.COORDINATOR`,
    which is the default chat entrypoint.
    """
    if isinstance(agent_type, AgentKind):
        return agent_type
    if isinstance(agent_type, str) and agent_type:
        try:
            return AgentKind(agent_type)
        except ValueError:
            return AgentKind.COORDINATOR
    return AgentKind.COORDINATOR
