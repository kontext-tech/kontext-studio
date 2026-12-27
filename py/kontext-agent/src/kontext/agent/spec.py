"""Framework-neutral agent specifications.

An :class:`AgentSpec` is the declarative description of an agentic system: what
it is (descriptor + instructions), what it can do (tools), and how it composes
(``members``). It carries no harness objects.

The key modelling decision is that *composition is a field, not a type*. A
coordinator is simply an ``AgentSpec`` whose ``members`` is non-empty:

- ``members == ()``  -> a leaf agent
- ``members != ()``  -> a coordinating agent that delegates to its members
  according to its :class:`DelegationPolicy`
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

from .metadata import AgentDescriptor, AgentKind
from .toolkits import FrameworkToolkit

if TYPE_CHECKING:
    from kontext.common.contracts import AgentConfig

# A tool is either a neutral toolkit or a bare callable with runtime metadata.
AgentTool = FrameworkToolkit | Callable[..., Any]


@dataclass(frozen=True)
class DelegationPolicy:
    """How a coordinating spec delegates work to its members."""

    # Member tool calls and text reach the client stream inline.
    stream_member_events: bool = True
    # "none": every delegation starts from the task plus shared session state.
    # "session": a member receives its own prior messages for the session.
    member_history: Literal["none", "session"] = "none"
    # Delegated-run traces (nested calls, usage, attribution) are recorded in
    # the persisted conversation snapshot.
    persist_traces: bool = True
    # Members observe the coordinator's mutable shared session state.
    share_session_state: bool = True


@dataclass(frozen=True)
class AgentSpec:
    """Declarative, harness-neutral description of an agentic system."""

    descriptor: AgentDescriptor
    instructions: str
    role: str | None = None
    tools: tuple[AgentTool, ...] = ()
    members: tuple[AgentSpec, ...] = ()
    delegation: DelegationPolicy = field(default_factory=DelegationPolicy)
    session_state: dict[str, Any] | None = None
    add_session_state_to_context: bool = False
    # Per-spec runtime-config override (e.g. a member built with a different
    # task profile). ``None`` inherits the composing context's config.
    config: AgentConfig | None = None


def normalize_agent_kind(agent_type: AgentKind | str | None) -> AgentKind:
    """Normalize an agent-type input to a canonical :class:`AgentKind`.

    Coordinating kinds (the legacy ``team`` string) normalize to
    :class:`AgentKind.COORDINATOR`. ``None`` also means the coordinator, which
    is the default chat entrypoint.
    """
    if isinstance(agent_type, AgentKind):
        return agent_type
    if isinstance(agent_type, str) and agent_type:
        try:
            return AgentKind(agent_type)
        except ValueError:
            return AgentKind.COORDINATOR
    return AgentKind.COORDINATOR


def collect_tools(specs: Sequence[AgentSpec]) -> list[AgentTool]:
    """Flatten tools across a spec and its members (breadth-first)."""
    tools: list[AgentTool] = []
    queue: list[AgentSpec] = list(specs)
    while queue:
        spec = queue.pop(0)
        tools.extend(spec.tools)
        queue.extend(spec.members)
    return tools
