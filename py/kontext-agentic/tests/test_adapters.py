"""Tests for the application composition layer (blueprints + runtime creation)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from kontext.agentic import adapters
from kontext.agentic.core import AgentDescriptor, AgentKind, AgentSpec
from kontext.agentic.core.runtime import AgentCreationContext, AgentRuntime
from kontext.common.contracts import AgentConfig, ModelRuntime, ResolvedModelConfig
from kontext.common.protocols import AgentRuntimeProviderProtocol, InMemorySessionPersistence
from kontext.schema import ModelReasoningEffort

if TYPE_CHECKING:
    from kontext.schema import ProjectModel


def _build_context(context_window: int | None = 1234) -> AgentCreationContext:
    return AgentCreationContext(
        config=AgentConfig(summary=False),
        project=cast("ProjectModel", SimpleNamespace(id="project-id")),
        runtime_provider=cast("AgentRuntimeProviderProtocol", SimpleNamespace()),
        model=ModelRuntime(
            binding=ResolvedModelConfig(
                canonical_model_id="openai/gpt-4o-mini",
                source_type="app_default",
                adapter_type="openai_native",
                connection_kind="openai",
                display_name="OpenAI",
                provider_model_name="gpt-4o-mini",
            ),
            credentials={"apiKey": "secret-key"},
        ),
        session_persistence=InMemorySessionPersistence(),
        context_window=context_window,
    )


def _build_spec(*, kind: AgentKind = AgentKind.SQL, instructions: str = "do things") -> AgentSpec:
    return AgentSpec(
        descriptor=AgentDescriptor(id=kind, name="Stub", icon="StubIcon", description="stub"),
        instructions=instructions,
    )


@pytest.fixture()
def empty_blueprints(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate the module-global blueprint registry from the real catalogue."""
    monkeypatch.setattr(adapters, "_BLUEPRINTS", {})
    monkeypatch.setattr(adapters, "_BLUEPRINTS_LOADED", True)


def test_blueprint_registry_normalizes_coordinating_kinds(empty_blueprints: None) -> None:
    async def blueprint(_context: AgentCreationContext) -> AgentSpec:
        return _build_spec(kind=AgentKind.COORDINATOR)

    adapters.register_agent_blueprint("sql", blueprint)
    adapters.register_agent_blueprint("coordinator", blueprint)

    assert adapters.get_agent_blueprint("sql") is blueprint
    # Unknown agent-type strings normalize onto the coordinator blueprint.
    assert adapters.get_agent_blueprint("unified") is blueprint


def test_blueprint_registry_raises_for_unknown_kind(empty_blueprints: None) -> None:
    with pytest.raises(LookupError, match="No agent blueprint registered"):
        adapters.get_agent_blueprint("sql")


async def test_create_agentic_system_builds_runtime_with_resolved_model_client(
    monkeypatch: pytest.MonkeyPatch, empty_blueprints: None
) -> None:
    async def blueprint(_context: AgentCreationContext) -> AgentSpec:
        return _build_spec(kind=AgentKind.COORDINATOR, instructions="coordinator instructions")

    adapters.register_agent_blueprint("coordinator", blueprint)
    sentinel_client = object()
    captured: dict[str, Any] = {}

    def fake_create_model_client(**kwargs: Any) -> object:
        captured.update(kwargs)
        return sentinel_client

    monkeypatch.setattr(adapters, "create_model_client", fake_create_model_client)
    context = _build_context()

    result = await adapters.create_agentic_system(context=context, agent_type=None)

    assert isinstance(result, AgentRuntime)
    assert result.spec.instructions == "coordinator instructions"
    assert result.model_client is sentinel_client
    assert result.context is context
    assert result.context.context_window == 1234
    assert captured["resolved_config"] is context.model.binding
    assert captured["credentials"] == {"apiKey": "secret-key"}
    assert captured["reasoning_effort"] is None


async def test_create_agentic_system_forwards_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch, empty_blueprints: None
) -> None:
    async def blueprint(_context: AgentCreationContext) -> AgentSpec:
        return _build_spec(kind=AgentKind.SQL)

    adapters.register_agent_blueprint("sql", blueprint)
    captured: list[dict[str, Any]] = []

    def fake_create_model_client(**kwargs: Any) -> object:
        captured.append(kwargs)
        return object()

    monkeypatch.setattr(adapters, "create_model_client", fake_create_model_client)
    context = _build_context()
    context = AgentCreationContext(
        **{
            **context.__dict__,
            "config": AgentConfig(summary=False, reasoning_effort=ModelReasoningEffort.HIGH),
        }
    )

    await adapters.create_agentic_system(context=context, agent_type="sql")

    assert captured[0]["reasoning_effort"] is ModelReasoningEffort.HIGH
