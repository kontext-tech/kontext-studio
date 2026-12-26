"""Application composition: agent blueprints + harness resolution.

Two things are deliberately separate:

- **Harness SPI** (:mod:`kontext.agent.harness`) — the plugin contract an
  adapter implements. It lives in the neutral contract package so a harness
  distribution never depends on this application layer.
- **Blueprints** (this module) — how an :class:`~kontext.agent.AgentKind` maps
  to a neutral :class:`~kontext.agent.AgentSpec`. Blueprints own instructions
  and tools and never touch a harness SDK.

``create_agentic_system`` glues them: resolve harness -> resolve blueprint ->
build spec -> materialize. Swapping harnesses is therefore a registry/composition
change, not a change to any blueprint.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from importlib import import_module
from typing import TYPE_CHECKING

from kontext.agent import (
    AgentKind,
    AgentSpec,
    BaseAgenticSystem,
    normalize_agent_kind,
)
from kontext.agent.harness import (
    AgentCreationContext,
    SessionHistoryEnricher,
    SessionUsageExtractor,
    SessionUsageSnapshot,
    get_framework_adapter,
)

if TYPE_CHECKING:
    from kontext.schema import ChatMessage

__all__ = [
    "AgentBlueprint",
    "AgentCreationContext",
    "create_agentic_system",
    "enrich_session_messages",
    "extract_session_usage",
    "get_agent_blueprint",
    "register_agent_blueprint",
]

logger = logging.getLogger(__name__)

AgentBlueprint = Callable[[AgentCreationContext], Awaitable[AgentSpec]]

_BLUEPRINTS: dict[AgentKind, AgentBlueprint] = {}


def register_agent_blueprint(kind: AgentKind | str, blueprint: AgentBlueprint) -> None:
    """Register a neutral blueprint that builds an :class:`AgentSpec` for a kind."""

    _BLUEPRINTS[normalize_agent_kind(kind)] = blueprint


_BLUEPRINTS_LOADED = False


def _ensure_blueprints_loaded() -> None:
    global _BLUEPRINTS_LOADED
    if not _BLUEPRINTS_LOADED:
        _BLUEPRINTS_LOADED = True
        import_module("kontext.agentic.blueprints")


def get_agent_blueprint(kind: AgentKind | str | None) -> AgentBlueprint:
    """Return the registered blueprint for an agent kind."""

    _ensure_blueprints_loaded()
    normalized = normalize_agent_kind(kind)
    try:
        return _BLUEPRINTS[normalized]
    except KeyError as exc:
        raise LookupError(f"No agent blueprint registered for kind: {normalized!r}") from exc


async def create_agentic_system(
    *,
    context: AgentCreationContext,
    agent_type: AgentKind | str | None,
    framework: str | None = None,
) -> BaseAgenticSystem:
    """Create an agentic system using the selected framework harness."""

    harness = get_framework_adapter(framework)
    blueprint = get_agent_blueprint(agent_type)
    spec = await blueprint(context)
    return await harness.create_agentic_system(spec=spec, context=context)


def extract_session_usage(state_json: str | None) -> SessionUsageSnapshot | None:
    """Read usage back out of opaque harness state via the active adapter.

    The harness adapter owns the blob format; adapters that do not implement
    the optional :class:`SessionUsageExtractor` capability return ``None``.
    """
    if not state_json:
        return None
    try:
        harness = get_framework_adapter()
    except LookupError:
        return None
    if not isinstance(harness, SessionUsageExtractor):
        return None
    try:
        return harness.extract_session_usage(state_json)
    except Exception:
        logger.warning("Harness adapter failed to extract session usage", exc_info=True)
        return None


def enrich_session_messages(
    state_json: str | None, messages: list[ChatMessage]
) -> list[ChatMessage] | None:
    """Add harness-only detail to a message snapshot via the active adapter.

    Adapters that do not implement the optional
    :class:`SessionHistoryEnricher` capability return ``None``.
    """
    if not state_json:
        return None
    try:
        harness = get_framework_adapter()
    except LookupError:
        return None
    if not isinstance(harness, SessionHistoryEnricher):
        return None
    try:
        return harness.enrich_session_messages(state_json, messages)
    except Exception:
        logger.warning("Harness adapter failed to enrich session history", exc_info=True)
        return None
