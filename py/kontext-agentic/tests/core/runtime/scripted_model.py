"""Deterministic scripted ``ModelClientProtocol`` for runtime tests."""

from __future__ import annotations

from collections.abc import AsyncIterator

from kontext.agentic.core.runtime.compaction import SUMMARY_SYSTEM_PROMPT
from kontext.common.contracts import (
    ModelCompleted,
    ModelFailed,
    ModelRequest,
    ModelStreamEvent,
    ModelUsage,
    ReasoningDelta,
    TextDelta,
    ToolCallCompleted,
)

from .scenarios import ModelStep

__all__ = ["ScriptedModelClient"]


class ScriptedModelClient:
    """Replays per-instruction scripts; summary requests get a fixed summary.

    Scripts are keyed by the start of the request system prompt (each agent's
    instructions), since the neutral ``ModelRequest`` carries no agent id.
    """

    def __init__(
        self,
        scripts: dict[str, list[ModelStep]],
        *,
        default_usage: ModelUsage | None = None,
        summary_usage: ModelUsage | None = None,
        summary_text: str | None = "Earlier conversation summary.",
        summary_failure: bool = False,
    ) -> None:
        self._scripts = {key: list(steps) for key, steps in scripts.items()}
        self._keys = sorted(self._scripts, key=len, reverse=True)
        self._indices: dict[str, int] = dict.fromkeys(self._scripts, 0)
        self.default_usage = default_usage
        self.summary_usage = summary_usage
        self.summary_text = summary_text
        self.summary_failure = summary_failure
        self.requests: list[ModelRequest] = []
        self.summary_requests: list[ModelRequest] = []
        self._tool_call_counter = 0

    def _script_key_for(self, request: ModelRequest) -> str | None:
        system = request.system or ""
        for key in self._keys:
            if key and system.startswith(key):
                return key
        return None

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        if request.system == SUMMARY_SYSTEM_PROMPT:
            self.summary_requests.append(request)
            if self.summary_failure:
                yield ModelFailed(message="summary failed", kind="invalid_request")
                return
            yield TextDelta(text=self.summary_text or "")
            if self.summary_usage is not None:
                yield self.summary_usage
            yield ModelCompleted(stop_reason="stop")
            return

        self.requests.append(request)
        key = self._script_key_for(request)
        if key is None:
            yield ModelFailed(
                message=f"No scripted response for system prompt: {(request.system or '')[:80]}",
                kind="invalid_request",
            )
            return
        index = self._indices[key]
        steps = self._scripts[key]
        if index < len(steps):
            step = steps[index]
            self._indices[key] = index + 1
        else:
            step = ModelStep.done("Done.")
        for event in self._events_for_step(step):
            yield event

    def _events_for_step(self, step: ModelStep) -> list[ModelStreamEvent]:
        usage = step.usage if step.usage is not None else self.default_usage
        if step.fail_kind is not None:
            return [
                ModelFailed(
                    message=step.fail_message or "Scripted model failure",
                    kind=step.fail_kind,
                )
            ]
        events: list[ModelStreamEvent] = []
        if step.reasoning:
            events.append(ReasoningDelta(text=step.reasoning))
        if step.final_text is not None:
            if step.final_text:
                events.append(TextDelta(text=step.final_text))
            if usage is not None:
                events.append(usage)
            events.append(ModelCompleted(stop_reason="stop"))
            return events
        calls = step.tool_calls or ((step.tool_name or "unknown_tool", step.arguments or {}),)
        for tool_name, arguments in calls:
            self._tool_call_counter += 1
            events.append(
                ToolCallCompleted(
                    tool_call_id=f"call-{self._tool_call_counter}",
                    tool_name=tool_name,
                    arguments=dict(arguments),
                )
            )
        if usage is not None:
            events.append(usage)
        events.append(ModelCompleted(stop_reason="tool_calls"))
        return events
