"""Neutral conversation-compaction policy wired into the Agno harness."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from agno.compaction import Compaction
from agno.metrics import MessageMetrics
from agno.models.base import Model
from agno.models.response import ModelResponse

from kontext.agent import AgentDescriptor, AgentKind, InMemorySessionPersistence
from kontext.common.contracts import (
    AgentConfig,
    CompactionSettings,
    ModelRuntime,
    ResolvedModelConfig,
)
from kontext.harness.agno import materialize
from kontext.harness.agno.materialize import (
    _build_compaction,
    create_agno_agent,
    create_agno_team,
)
from kontext.harness.agno.storage import NeutralBackedDb
from kontext.harness.agno.system import AgnoAgenticSystem
from kontext.schema import RunCompletedEventData, RunEvent


def _model_runtime(canonical_model_id: str = "openai/gpt-4.1-mini") -> ModelRuntime:
    return ModelRuntime(
        binding=ResolvedModelConfig(
            canonical_model_id=canonical_model_id,
            source_type="user_managed",
            adapter_type="openai_native",
            connection_kind="openai",
            display_name="Test",
            provider_model_name=canonical_model_id.rsplit("/", 1)[-1],
        )
    )


def test_build_compaction_disabled_returns_none() -> None:
    config = AgentConfig(compaction=CompactionSettings(enabled=False))

    assert _build_compaction(config, model=_model_runtime()) is None


def test_build_compaction_scales_threshold_from_context_window() -> None:
    config = AgentConfig(compaction=CompactionSettings(trigger_ratio=0.8, retain_turns=3))

    compaction = _build_compaction(config, model=_model_runtime("openai/gpt-4.1-mini"))

    assert isinstance(compaction, Compaction)
    # openai/gpt-4.1-mini has a curated context window of 1,047,576 tokens.
    assert compaction.compact_at_tokens == int(1_047_576 * 0.8)
    assert compaction.uncompacted_runs == 3
    assert compaction.on_context_overflow is True


def test_build_compaction_without_context_window_only_recovers_overflow() -> None:
    config = AgentConfig(compaction=CompactionSettings())

    compaction = _build_compaction(config, model=_model_runtime("scripted/model"))

    assert isinstance(compaction, Compaction)
    assert compaction.compact_at_tokens is None
    assert compaction.on_context_overflow is True


def test_build_compaction_without_any_trigger_is_none() -> None:
    config = AgentConfig(compaction=CompactionSettings(recover_on_overflow=False))

    assert _build_compaction(config, model=_model_runtime("scripted/model")) is None


def _capture_agent_kwargs(monkeypatch: pytest.MonkeyPatch, config: AgentConfig) -> dict[str, Any]:
    captured: dict[str, Any] = {}
    monkeypatch.setattr(materialize, "create_model", lambda **_kwargs: object())

    def fake_agent(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return MagicMock()

    monkeypatch.setattr(materialize, "Agent", fake_agent)
    create_agno_agent(
        agent_id="agent-1",
        name="Agent",
        tools=[],
        instructions="test",
        config=config,
        db=NeutralBackedDb(None),
        model=_model_runtime(),
    )
    return captured


def _capture_team_kwargs(monkeypatch: pytest.MonkeyPatch, config: AgentConfig) -> dict[str, Any]:
    captured: dict[str, Any] = {}
    monkeypatch.setattr(materialize, "create_model", lambda **_kwargs: object())

    def fake_team(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return MagicMock()

    monkeypatch.setattr(materialize, "Team", fake_team)
    create_agno_team(
        team_id="team-1",
        name="Team",
        members=[],
        instructions="test",
        config=config,
        db=NeutralBackedDb(None),
        model=_model_runtime(),
    )
    return captured


@pytest.mark.parametrize("build_kwargs", [_capture_agent_kwargs, _capture_team_kwargs])
def test_compaction_replaces_rolling_session_summaries(
    monkeypatch: pytest.MonkeyPatch, build_kwargs: Any
) -> None:
    captured = build_kwargs(monkeypatch, AgentConfig(summary=True))

    assert isinstance(captured["compaction"], Compaction)
    assert captured["enable_session_summaries"] is False
    assert captured["session_summary_manager"] is None
    assert captured["add_session_summary_to_context"] is False


@pytest.mark.parametrize("build_kwargs", [_capture_agent_kwargs, _capture_team_kwargs])
def test_disabled_compaction_keeps_session_summaries(
    monkeypatch: pytest.MonkeyPatch, build_kwargs: Any
) -> None:
    config = AgentConfig(summary=True, compaction=CompactionSettings(enabled=False))

    captured = build_kwargs(monkeypatch, config)

    assert captured["compaction"] is None
    assert captured["enable_session_summaries"] is True
    assert captured["session_summary_manager"] is not None
    assert captured["add_session_summary_to_context"] is True


@dataclass
class _UsageModel(Model):
    """Model whose responses report provider token usage."""

    input_tokens: int = 900
    output_tokens: int = 100

    def _response(self) -> ModelResponse:
        return ModelResponse(
            content="hello",
            response_usage=MessageMetrics(
                input_tokens=self.input_tokens,
                output_tokens=self.output_tokens,
                total_tokens=self.input_tokens + self.output_tokens,
            ),
        )

    def invoke(self, *args: Any, **kwargs: Any) -> ModelResponse:
        return self._response()

    async def ainvoke(self, *args: Any, **kwargs: Any) -> ModelResponse:
        return self._response()

    def invoke_stream(self, *args: Any, **kwargs: Any) -> Any:
        yield self._response()

    async def ainvoke_stream(self, *args: Any, **kwargs: Any) -> Any:
        yield self._response()

    def _parse_provider_response(self, response: Any, **kwargs: Any) -> ModelResponse:
        return response

    def _parse_provider_response_delta(self, response: Any) -> ModelResponse:
        return response


@pytest.fixture
def _isolated_stream_executor(monkeypatch: pytest.MonkeyPatch):
    """Use a per-test stream pool and reap its worker at teardown."""
    from concurrent.futures import ThreadPoolExecutor

    import kontext.harness.agno.run as run_module

    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agno-compaction")
    monkeypatch.setattr(run_module, "_agent_stream_executor", executor)
    yield executor
    executor.shutdown(wait=True, cancel_futures=True)


@pytest.mark.asyncio
async def test_stream_response_attaches_context_tokens_to_completed_event(
    monkeypatch: pytest.MonkeyPatch, _isolated_stream_executor: Any
) -> None:
    store = InMemorySessionPersistence()
    db = NeutralBackedDb(store, label="test")
    monkeypatch.setattr(materialize, "create_model", lambda **_: _UsageModel(id="usage-model"))

    agent = create_agno_agent(
        agent_id="agent-1",
        name="Agent",
        tools=[],
        instructions="test",
        config=AgentConfig(summary=False),
        db=db,
        model=_model_runtime(),
        session_id="session-1",
        user_id="user-1",
    )
    system = AgnoAgenticSystem(
        agent,
        runtime_provider=MagicMock(),
        project_id=str(uuid4()),
        descriptor=AgentDescriptor(
            id=AgentKind.COORDINATOR,
            name="Context usage agent",
            description="Test helper",
            icon="TestIcon",
        ),
        persistence=store,
        session_db=db,
    )

    events = [
        event
        async for event in system.stream_response("hello", session_id="session-1", user_id="user-1")
    ]

    usages = []
    for event in events:
        if event.event_type != RunEvent.RUNCOMPLETED or event.event_data is None:
            continue
        root = event.event_data.root
        if isinstance(root, RunCompletedEventData) and root.usage is not None:
            usages.append(root.usage)

    assert usages, "expected a completed event carrying token usage"
    latest = usages[-1]
    assert (latest.input_tokens, latest.output_tokens) == (900, 100)
    # Context occupancy after the turn: last assistant prompt + its reply.
    assert latest.context_tokens == 1000
