"""Tests for the application composition layer (blueprints + runtime creation)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from kontext.agentic import composition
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


def test_blueprint_map_resolves_kinds() -> None:
    from kontext.agentic.blueprints import build_coordinator_spec, build_sql_spec

    assert composition.get_agent_blueprint("sql") is build_sql_spec
    assert composition.get_agent_blueprint(AgentKind.COORDINATOR) is build_coordinator_spec
    # Unknown agent-type strings normalize onto the coordinator blueprint.
    assert composition.get_agent_blueprint("unified") is build_coordinator_spec
    assert composition.get_agent_blueprint(None) is build_coordinator_spec


def test_blueprint_lookup_raises_when_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(composition, "_BLUEPRINTS", {})

    with pytest.raises(LookupError, match="No agent blueprint registered"):
        composition.get_agent_blueprint("sql")


async def test_create_agentic_system_builds_runtime_with_resolved_model_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def blueprint(_context: AgentCreationContext) -> AgentSpec:
        return _build_spec(kind=AgentKind.COORDINATOR, instructions="coordinator instructions")

    monkeypatch.setattr(composition, "_BLUEPRINTS", {AgentKind.COORDINATOR: blueprint})
    sentinel_client = object()
    captured: dict[str, Any] = {}

    def fake_create_model_client(**kwargs: Any) -> object:
        captured.update(kwargs)
        return sentinel_client

    monkeypatch.setattr(composition, "create_model_client", fake_create_model_client)
    context = _build_context()

    result = await composition.create_agentic_system(context=context, agent_type=None)

    assert isinstance(result, AgentRuntime)
    assert result.spec.instructions == "coordinator instructions"
    assert result.model_client is sentinel_client
    assert result.context is context
    assert result.context.context_window == 1234
    assert captured["resolved_config"] is context.model.binding
    assert captured["credentials"] == {"apiKey": "secret-key"}
    assert captured["reasoning_effort"] is None


async def test_create_agentic_system_forwards_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def blueprint(_context: AgentCreationContext) -> AgentSpec:
        return _build_spec(kind=AgentKind.SQL)

    monkeypatch.setattr(composition, "_BLUEPRINTS", {AgentKind.SQL: blueprint})
    captured: list[dict[str, Any]] = []

    def fake_create_model_client(**kwargs: Any) -> object:
        captured.append(kwargs)
        return object()

    monkeypatch.setattr(composition, "create_model_client", fake_create_model_client)
    context = _build_context()
    context = AgentCreationContext(
        **{
            **context.__dict__,
            "config": AgentConfig(summary=False, reasoning_effort=ModelReasoningEffort.HIGH),
        }
    )

    await composition.create_agentic_system(context=context, agent_type="sql")

    assert captured[0]["reasoning_effort"] is ModelReasoningEffort.HIGH
