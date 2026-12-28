"""Neutral run-event builders and streaming helpers for the runtime.

The runtime's internal events (text delta, reasoning delta, tool call, usage,
completion, failure, pause) are mapped to wire ``SimpleRunEvent``s here through
one place, so a wire-vocabulary change touches only this module.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from kontext.agentic.core.client_policy import (
    should_emit_reasoning_to_client,
    should_emit_tool_call_to_client,
    should_include_tool_call_details_for_client,
)
from kontext.agentic.core.streaming import EventBuffer
from kontext.agentic.core.tools import ToolResultParser
from kontext.schema import (
    ContentDeltaEventData,
    EventData,
    RunCompletedEventData,
    RunEvent,
    RunPausedEventData,
    RunStartedEventData,
    RunTokenUsage,
    RunUsageEventData,
    SimpleRunEvent,
    ToolCall,
    ToolCallCompletedEventData,
    ToolCallResult,
    ToolCallStartedEventData,
)

if TYPE_CHECKING:
    from kontext.agentic.core.runtime.context import AgentCreationContext

__all__ = [
    "RunAttribution",
    "buffer_events",
    "content_event",
    "run_cancelled_event",
    "run_completed_event",
    "run_error_event",
    "run_paused_event",
    "run_started_event",
    "run_usage_event",
    "tool_call_completed_event",
    "tool_call_for_wire",
    "tool_call_started_event",
]


RunAttribution = dict[str, str]


def attribution_fields(attribution: RunAttribution | None) -> dict[str, str]:
    """Wire attribution fields for delegated member usage/completion events."""
    if not attribution:
        return {}
    agent_id = attribution.get("agent_id")
    parent_run_id = attribution.get("parent_run_id")
    if not agent_id or not parent_run_id:
        return {}
    fields: dict[str, str] = {"agent_id": agent_id, "parent_run_id": parent_run_id}
    agent_name = attribution.get("agent_name")
    if agent_name:
        fields["agent_name"] = agent_name
    return fields


def run_started_event(*, context: AgentCreationContext, session_id: str | None) -> SimpleRunEvent:
    binding = context.model.binding
    return SimpleRunEvent(
        event_type=RunEvent.RUNSTARTED,
        content="Agent started processing",
        event_data=EventData(
            root=RunStartedEventData(
                model=binding.provider_model_name or binding.canonical_model_id,
                model_selection_id=binding.selection_id,
                canonical_model_id=binding.canonical_model_id,
                adapter_type=binding.adapter_type,
                connection_kind=binding.connection_kind,
                session_id=session_id,
            )
        ),
    )


def content_event(*, content: str | None = None, reasoning: str | None = None) -> SimpleRunEvent:
    """Incremental assistant output (text and/or reasoning)."""
    if reasoning is not None and content is None:
        return SimpleRunEvent(
            event_type=RunEvent.CONTENTDELTA,
            content="",
            reasoning=reasoning if should_emit_reasoning_to_client() else None,
            event_data=EventData(root=ContentDeltaEventData(content_type="str")),
        )
    return SimpleRunEvent(
        event_type=RunEvent.CONTENTDELTA,
        content=content,
        reasoning=reasoning if should_emit_reasoning_to_client() else None,
        event_data=EventData(root=ContentDeltaEventData(content_type="str")),
    )


def tool_call_for_wire(
    *,
    tool_parser: ToolResultParser,
    tool_name: str,
    tool_args: dict[str, Any] | None,
    tool_call_id: str,
    result_text: str | None = None,
    tool_call_error: str | None = None,
) -> ToolCall:
    """Build a wire ``ToolCall`` with display name, parsed result and policy gating."""
    include_details = should_include_tool_call_details_for_client()
    meta = _tool_meta(tool_parser, tool_name)
    is_external = bool(meta and meta.external_execution)
    explicit_emit_result = bool(meta and meta.emit_result)
    display_name = tool_parser.get_display_name(tool_name)

    parsed_result: ToolCallResult | None = None
    if tool_name and result_text is not None:
        try:
            parsed_result = tool_parser.parse_tool_result(tool_name, result_text)
        except Exception:
            parsed_result = None

    error_message = tool_call_error
    if (
        not error_message
        and parsed_result is not None
        and getattr(parsed_result.root, "success", True) is False
    ):
        error_message = (
            getattr(parsed_result.root, "message", None)
            or getattr(parsed_result.root, "error", None)
            or "Tool call failed"
        )

    include_result = (include_details or is_external or explicit_emit_result) and (
        not error_message or include_details
    )
    final_result: ToolCallResult | None = None
    if include_result:
        if parsed_result is not None:
            final_result = parsed_result
        elif result_text is not None:
            final_result = ToolCallResult(root=result_text)

    include_args = (include_details or is_external) and (not error_message or include_details)
    return ToolCall(
        tool_call_id=tool_call_id,
        tool_name=display_name,
        tool_args=tool_args if include_args else None,
        tool_call_error=error_message,
        result=final_result,
    )


def _tool_meta(tool_parser: ToolResultParser, tool_name: str) -> Any:
    from kontext.agentic.core.tools import get_tool_meta, get_tool_meta_by_display_name

    return get_tool_meta(tool_name) or get_tool_meta_by_display_name(tool_name)


def should_emit_tool_name(tool_name: str) -> bool:
    return should_emit_tool_call_to_client(tool_name)


def tool_call_started_event(tool_call: ToolCall) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.TOOLCALLSTARTED,
        event_data=EventData(root=ToolCallStartedEventData(tool=tool_call)),
    )


def tool_call_completed_event(
    tool_call: ToolCall, *, error_details: str | None = None
) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.TOOLCALLCOMPLETED,
        event_data=EventData(root=ToolCallCompletedEventData(tool=tool_call)),
        error_details=error_details,
    )


def run_usage_event(
    usage: RunTokenUsage, *, attribution: RunAttribution | None = None
) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.RUNUSAGE,
        event_data=EventData(
            root=RunUsageEventData(usage=usage, **attribution_fields(attribution))
        ),
    )


def run_completed_event(
    *,
    content: str | None,
    usage: RunTokenUsage | None,
    attribution: RunAttribution | None = None,
    reasoning: str | None = None,
) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.RUNCOMPLETED,
        content=content,
        reasoning=reasoning if should_emit_reasoning_to_client() else None,
        done=True,
        event_data=EventData(
            root=RunCompletedEventData(
                content_type="str",
                usage=usage,
                **attribution_fields(attribution),
            )
        ),
    )


def run_error_event(message: str) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.RUNERROR,
        content=message,
        error_details=message,
        done=True,
    )


def run_cancelled_event(reason: str | None = None) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.RUNCANCELLED,
        content="Run was cancelled",
        error_details=reason,
        done=True,
    )


def run_paused_event(*, run_id: str, tool_calls: list[ToolCall]) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=RunEvent.RUNPAUSED,
        content="Run paused for external execution",
        done=False,
        event_data=EventData(root=RunPausedEventData(run_id=run_id, tool_calls=tool_calls)),
    )


def paused_tool_call(
    *, tool_call_id: str, tool_name: str, tool_args: dict[str, Any] | None
) -> ToolCall:
    """Pending external-execution tool call as carried by ``RunPaused``."""
    return ToolCall(
        tool_call_id=tool_call_id,
        tool_name=tool_name,
        tool_args=tool_args,
    )


async def buffer_events(
    events: AsyncIterator[SimpleRunEvent], *, max_buffer_size: int = 128
) -> AsyncIterator[SimpleRunEvent]:
    """Merge small content chunks at markdown-safe boundaries (neutral policy)."""
    event_buffer = EventBuffer(max_buffer_size=max_buffer_size)
    async for event in events:
        flushed = event_buffer.flush_on_event_type_change(event.event_type)
        if flushed is not None:
            yield flushed
        buffered = event_buffer.add_event(event)
        if buffered is not None:
            yield buffered
    final = event_buffer.flush()
    if final is not None:
        yield final
