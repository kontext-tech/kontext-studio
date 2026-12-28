"""Shared builders for runtime tests."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock

from kontext.agentic.core import AgentDescriptor, AgentKind, AgentSpec
from kontext.agentic.core.runtime import AgentCreationContext, AgentRuntime
from kontext.agentic.core.spec import AgentTool
from kontext.common.contracts import AgentConfig, ModelRuntime, ModelUsage, ResolvedModelConfig
from kontext.common.protocols import (
    AgentRuntimeProviderProtocol,
    InMemorySessionPersistence,
)

from .scenarios import ModelStep, Scenario
from .scripted_model import ScriptedModelClient

PROJECT_ID = "agent-1"

__all__ = [
    "PROJECT_ID",
    "build_context",
    "build_runtime",
    "build_spec",
    "model_runtime",
    "scripts_for",
]


def model_runtime(*, canonical_model_id: str = "scripted/model") -> ModelRuntime:
    return ModelRuntime(
        binding=ResolvedModelConfig(
            canonical_model_id=canonical_model_id,
            source_type="user_managed",
            adapter_type="scripted",
            connection_kind="scripted",
            display_name="Scripted",
            provider_model_name="model",
        )
    )


def build_spec(scenario: Scenario) -> AgentSpec:
    if scenario.members:
        members = tuple(
            AgentSpec(
                descriptor=AgentDescriptor(
                    id=member.name,
                    name=member.name,
                    description="conformance member",
                    icon="Conformance",
                ),
                instructions=member.instruction,
                tools=tuple(cast("AgentTool", tool.callable) for tool in member.tools),
            )
            for member in scenario.members
        )
        return AgentSpec(
            descriptor=AgentDescriptor(
                id=AgentKind.COORDINATOR,
                name="Coordinator",
                description="conformance coordinator",
                icon="Conformance",
            ),
            instructions=scenario.instruction,
            tools=tuple(cast("AgentTool", tool.callable) for tool in scenario.tools),
            members=members,
        )
    return AgentSpec(
        descriptor=AgentDescriptor(
            id=AgentKind.SQL,
            name="Conformance System",
            description="System under conformance test",
            icon="Conformance",
        ),
        instructions=scenario.instruction,
        tools=tuple(cast("AgentTool", tool.callable) for tool in scenario.tools),
    )


def scripts_for(
    scenario: Scenario, *, coordinator_script: tuple[ModelStep, ...] | None = None
) -> dict[str, list[ModelStep]]:
    scripts: dict[str, list[ModelStep]] = {
        scenario.instruction: list(
            coordinator_script if coordinator_script is not None else scenario.script
        )
    }
    for member in scenario.members:
        scripts[member.instruction] = list(member.script)
    return scripts


def build_context(
    *,
    store: InMemorySessionPersistence,
    config: AgentConfig | None = None,
    session_id: str | None = "conformance-session",
    user_id: str | None = "conformance-user",
    context_window: int | None = None,
    project_id: str = PROJECT_ID,
) -> AgentCreationContext:
    project = cast("Any", SimpleNamespace(id=project_id))
    return AgentCreationContext(
        config=config or AgentConfig(summary=False),
        project=project,
        runtime_provider=cast(AgentRuntimeProviderProtocol, MagicMock()),
        model=model_runtime(),
        session_persistence=store,
        session_id=session_id,
        user_id=user_id,
        context_window=context_window,
    )


def build_runtime(
    scenario: Scenario,
    *,
    store: InMemorySessionPersistence | None = None,
    scripts: dict[str, list[ModelStep]] | None = None,
    config: AgentConfig | None = None,
    default_usage: ModelUsage | None = None,
    summary_text: str | None = "Earlier conversation summary.",
    context_window: int | None = None,
    project_id: str = PROJECT_ID,
    client: ScriptedModelClient | None = None,
) -> AgentRuntime:
    shared_store = store if store is not None else InMemorySessionPersistence()
    if config is None:
        config_kwargs: dict[str, Any] = {"summary": False}
        if scenario.tool_call_limit is not None:
            config_kwargs["tool_call_limit"] = scenario.tool_call_limit
        config = AgentConfig(**config_kwargs)
    context = build_context(
        store=shared_store,
        config=config,
        session_id=scenario.session_id,
        user_id=scenario.user_id,
        context_window=context_window,
        project_id=project_id,
    )
    scripted_client = client or ScriptedModelClient(
        scripts if scripts is not None else scripts_for(scenario),
        default_usage=default_usage,
        summary_text=summary_text,
    )
    return AgentRuntime(build_spec(scenario), context, scripted_client)
