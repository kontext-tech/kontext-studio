"""Conversation loop: model calls, tool execution, delegation, compaction."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from kontext.agentic.core.client_policy import should_emit_reasoning_to_client
from kontext.agentic.core.tools import (
    ToolResultParser,
    get_tool_meta,
    get_tool_meta_by_display_name,
)
from kontext.common.constants.tool_names import DELEGATE_TASK_TO_MEMBER_TOOL_NAME
from kontext.common.contracts import (
    ModelCompleted,
    ModelContentPart,
    ModelFailed,
    ModelMessage,
    ModelRequest,
    ModelUsage,
    ReasoningDelta,
    TextDelta,
    TextPart,
    ToolCallCompleted,
    ToolCallPart,
    ToolResultPart,
)
from kontext.schema import SimpleRunEvent, ToolCall

from . import events
from .compaction import build_summary_request, compaction_threshold, plan_compaction
from .delegation import DelegationMember, build_delegation_binding, resolve_member
from .history import build_model_messages, build_trace_record, last_user_message_index
from .loop_detection import LoopDetector
from .state import (
    RuntimeState,
    StateMessage,
    UsageSnapshot,
    deserialize_messages,
    new_message_id,
    serialize_messages,
    state_message_from_parts,
)
from .tokens import estimate_request_tokens, is_silently_truncated
from .tool_execution import (
    RuntimeToolContextImpl,
    ToolBinding,
    ToolExecutionRecord,
    build_tool_bindings,
    execute_tool_call,
    model_tool_schemas,
    resume_tool_result_parts,
)
from .usage import UsageAccumulator

if TYPE_CHECKING:
    from kontext.common.contracts import AgentConfig
    from kontext.common.protocols import ModelClient

    from ..context import AgentCreationContext
    from ..spec import AgentSpec

logger = logging.getLogger(__name__)

MAX_TURNS = 200

__all__ = ["Conversation"]


def _new_tool_call_id() -> str:
    return f"call_{uuid4().hex}"


def _error_tool_result_content(message: str) -> str:
    return json.dumps({"success": False, "error": message}, ensure_ascii=False)


class Conversation:
    """One agent conversation: a root run or a delegated member run."""

    def __init__(
        self,
        *,
        spec: AgentSpec,
        context: AgentCreationContext,
        model_client: ModelClient,
        tool_parser: ToolResultParser,
        messages: list[StateMessage],
        session_state: dict[str, Any],
        state: RuntimeState | None,
        session_id: str | None,
        emit_tool_call_events: bool = True,
        snapshot_parser: ToolResultParser | None = None,
        attribution: dict[str, str] | None = None,
        run_id: str | None = None,
        is_member: bool = False,
        checkpoint: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self.spec = spec
        self.context = context
        self.config: AgentConfig = spec.config or context.config
        self.model_client = model_client
        self.tool_parser = tool_parser
        self.snapshot_parser = snapshot_parser or tool_parser
        self.messages = messages
        self.session_state = session_state
        self.state = state
        self.session_id = session_id
        self.emit_tool_call_events = emit_tool_call_events
        self.attribution = attribution
        self.run_id = run_id or uuid4().hex
        self.is_member = is_member
        self._checkpoint_callback = checkpoint
        self._loop_detector = LoopDetector()
        self._loop_nudge: str | None = None

        self.members: list[DelegationMember] = []
        from .delegation import build_members

        if spec.members:
            self.members = build_members(spec, project_id=str(context.project.id))
        bindings: list[ToolBinding] = build_tool_bindings(list(spec.tools))
        if self.members:
            bindings.append(build_delegation_binding(self.members))
        self.bindings: dict[str, ToolBinding] = {binding.name: binding for binding in bindings}
        self.model_tools = model_tool_schemas(bindings)

        self.usage = UsageAccumulator()
        self.status = "running"
        self.final_text = ""
        self.final_reasoning: str | None = None
        self.error_message: str | None = None
        self.pause_payload: dict[str, Any] | None = None
        self.paused = False
        # Delegated member conversations run without a shared RuntimeState;
        # keep their compaction/rolling-summary bookkeeping locally so long
        # member runs can compact too.
        self._local_compaction: dict[str, Any] | None = None
        self._local_rolling_summary: dict[str, Any] | None = None

    def set_checkpoint(self, checkpoint: Callable[[], Awaitable[None]] | None) -> None:
        self._checkpoint_callback = checkpoint

    async def _checkpoint(self) -> None:
        if self._checkpoint_callback is not None:
            await self._checkpoint_callback()

    def repair_unanswered_tool_calls(self, message: str) -> None:
        """Append error tool results for any assistant tool calls without results."""
        result_ids = {
            part.tool_call_id
            for state_message in self.messages
            if state_message.message.role == "tool"
            for part in state_message.message.parts
            if isinstance(part, ToolResultPart)
        }
        index = 0
        while index < len(self.messages):
            state_message = self.messages[index]
            index += 1
            if state_message.message.role != "assistant":
                continue
            missing = [
                part
                for part in state_message.message.parts
                if isinstance(part, ToolCallPart) and part.tool_call_id not in result_ids
            ]
            if not missing:
                continue
            insert_at = index
            while (
                insert_at < len(self.messages) and self.messages[insert_at].message.role == "tool"
            ):
                insert_at += 1
            self.messages.insert(
                insert_at,
                state_message_from_parts(
                    "tool",
                    tuple(
                        ToolResultPart(
                            tool_call_id=part.tool_call_id,
                            tool_name=part.tool_name,
                            content=_error_tool_result_content(message),
                            is_error=True,
                        )
                        for part in missing
                    ),
                ),
            )
            result_ids.update(part.tool_call_id for part in missing)
            index = insert_at + 1

    # ------------------------------------------------------------------
    # Prompt + model helpers
    # ------------------------------------------------------------------

    def _base_instructions(self) -> str:
        parts: list[str] = []
        if self.spec.instructions:
            parts.append(str(self.spec.instructions).strip())
        if self.spec.role and self.spec.role not in (self.spec.instructions or ""):
            parts.append(f"Role: {self.spec.role}")
        return "\n\n".join(part for part in parts if part)

    def snapshot_instructions(self) -> str:
        """System-message text persisted in the wire conversation snapshot."""
        return self._base_instructions()

    def _system_prompt(self) -> str:
        instructions = self._base_instructions()
        if self.spec.add_session_state_to_context and self.session_state:
            session_state = json.dumps(self.session_state, ensure_ascii=False, default=str)
            if instructions:
                return f"{instructions}\n\nCurrent session state (JSON):\n{session_state}"
            return f"Current session state (JSON):\n{session_state}"
        return instructions

    def _build_model_request(self) -> ModelRequest:
        system = self._system_prompt()
        nudge = self._loop_nudge
        self._loop_nudge = None
        if nudge:
            system = f"{system}\n\nRuntime guard notice:\n{nudge}" if system else nudge
        return ModelRequest(
            system=system,
            messages=build_model_messages(
                self.messages,
                config=self.config,
                compaction=self._compaction_state(),
                rolling_summary=self._rolling_summary_state(),
            ),
            tools=self.model_tools,
            reasoning_effort=self.config.reasoning_effort,
        )

    def _apply_state_usage(self, usage: ModelUsage) -> None:
        if self.state is None or self.is_member:
            return
        context_tokens = (
            usage.input_tokens + usage.output_tokens
            if usage.input_tokens or usage.output_tokens
            else None
        )
        self.state.usage = UsageSnapshot(
            last_turn_input_tokens=usage.input_tokens or None,
            last_turn_output_tokens=usage.output_tokens or None,
            context_tokens=context_tokens,
        )

    def _occupied_tokens(self) -> int | None:
        if self.usage.last_context_tokens is not None:
            return self.usage.last_context_tokens
        if self.state is not None:
            return self.state.usage.context_tokens
        return None

    async def _summarize(
        self, messages_to_fold: Sequence[StateMessage], *, existing_summary: str | None = None
    ) -> str | None:
        if not messages_to_fold:
            return None
        request = build_summary_request(messages_to_fold, existing_summary=existing_summary)
        chunks: list[str] = []
        async for event in self.model_client.stream(request):
            if isinstance(event, TextDelta):
                chunks.append(event.text)
            elif isinstance(event, ModelUsage):
                self.usage.add(event, track_context=False)
            elif isinstance(event, ModelFailed):
                return None
        summary = "".join(chunks).strip()
        return summary or None

    def _compaction_state(self) -> dict[str, Any] | None:
        if self.state is not None:
            return self.state.compaction if isinstance(self.state.compaction, dict) else None
        return self._local_compaction

    def _set_compaction_state(self, value: dict[str, Any]) -> None:
        if self.state is not None:
            self.state.compaction = value
        else:
            self._local_compaction = value

    def _rolling_summary_state(self) -> dict[str, Any] | None:
        if self.state is not None:
            return (
                self.state.rolling_summary if isinstance(self.state.rolling_summary, dict) else None
            )
        return self._local_rolling_summary

    def _set_rolling_summary_state(self, value: dict[str, Any]) -> None:
        if self.state is not None:
            self.state.rolling_summary = value
        else:
            self._local_rolling_summary = value

    async def _fold_older_turns(self, *, retain_turns: int, force: bool = False) -> bool:
        existing_count = 0
        existing_summary: str | None = None
        compaction = self._compaction_state()
        if isinstance(compaction, dict):
            raw_count = compaction.get("folded_message_count")
            if isinstance(raw_count, int) and raw_count > 0:
                existing_count = raw_count
            raw_summary = compaction.get("summary")
            if isinstance(raw_summary, str) and raw_summary:
                existing_summary = raw_summary
        plan = plan_compaction(
            self.messages, retain_turns=retain_turns, already_folded=existing_count
        )
        if plan is None and force and existing_count > 0 and retain_turns > 0:
            plan = plan_compaction(self.messages, retain_turns=0, already_folded=existing_count)
        if plan is None:
            return False
        summary = await self._summarize(plan.messages_to_fold, existing_summary=existing_summary)
        if not summary:
            return False
        self._set_compaction_state(
            {
                "folded_message_count": plan.fold_until,
                "summary": summary,
            }
        )
        return True

    async def _maybe_compact_proactive(self, estimated_prompt_tokens: int = 0) -> bool:
        settings = self.config.compaction
        if not settings.enabled:
            return False
        threshold = compaction_threshold(
            context_window=self.context.context_window,
            trigger_ratio=settings.trigger_ratio,
        )
        if threshold is None:
            return False
        provider_occupancy = self._occupied_tokens() or 0
        occupancy = max(provider_occupancy, estimated_prompt_tokens)
        if occupancy < threshold:
            return False
        return await self._fold_older_turns(retain_turns=settings.retain_turns)

    async def _update_rolling_summary(self) -> None:
        if not self.config.summary or self.config.compaction.enabled:
            return
        current_start = last_user_message_index(self.messages)
        if current_start <= 0:
            return
        covered = 0
        existing_summary: str | None = None
        rolling_summary = self._rolling_summary_state()
        if isinstance(rolling_summary, dict):
            raw_covered = rolling_summary.get("covered_message_count")
            if isinstance(raw_covered, int) and raw_covered > 0:
                covered = min(raw_covered, current_start)
            raw_summary = rolling_summary.get("summary")
            if isinstance(raw_summary, str) and raw_summary:
                existing_summary = raw_summary
        if current_start <= covered:
            return
        messages_to_fold = self.messages[covered:current_start]
        summary = await self._summarize(messages_to_fold, existing_summary=existing_summary)
        if summary:
            self._set_rolling_summary_state(
                {
                    "covered_message_count": current_start,
                    "summary": summary,
                }
            )

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    async def run(
        self,
        *,
        message: str | None = None,
        resume_outputs: Sequence[ToolCall] | None = None,
        resume_pause: dict[str, Any] | None = None,
    ) -> AsyncIterator[SimpleRunEvent]:
        if resume_outputs is not None:
            if isinstance(resume_pause, dict):
                self.usage = UsageAccumulator.from_dict(resume_pause.get("usage"))
            async for event in self._resume(resume_outputs, resume_pause or {}):
                yield event
            if self.paused or self.status == "error":
                return
        elif message is not None:
            self.repair_unanswered_tool_calls(
                "The previous run did not finish this tool call; retry it if still needed."
            )
            self.messages.append(state_message_from_parts("user", (TextPart(text=message),)))

        retried_overflow = False
        turns = 0
        while True:
            turns += 1
            if turns > MAX_TURNS:
                self.status = "error"
                self.error_message = "Agent exceeded the maximum number of turns."
                return

            request = self._build_model_request()
            estimated_prompt_tokens = estimate_request_tokens(request)
            if await self._maybe_compact_proactive(estimated_prompt_tokens):
                request = self._build_model_request()
                estimated_prompt_tokens = estimate_request_tokens(request)

            text_parts: list[str] = []
            reasoning_parts: list[str] = []
            tool_call_events: list[ToolCallCompleted] = []
            provider_state: dict[str, Any] | None = None
            failure: ModelFailed | None = None
            model_usage: ModelUsage | None = None

            async for model_event in self.model_client.stream(request):
                if isinstance(model_event, TextDelta):
                    if model_event.text:
                        text_parts.append(model_event.text)
                        yield events.content_event(content=model_event.text)
                elif isinstance(model_event, ReasoningDelta):
                    if model_event.text:
                        reasoning_parts.append(model_event.text)
                        if should_emit_reasoning_to_client():
                            yield events.content_event(content=None, reasoning=model_event.text)
                elif isinstance(model_event, ToolCallCompleted):
                    tool_call_events.append(model_event)
                elif isinstance(model_event, ModelUsage):
                    model_usage = model_event
                    call_usage = self.usage.add(model_event)
                    self._apply_state_usage(model_event)
                    yield events.run_usage_event(call_usage, attribution=self.attribution)
                elif isinstance(model_event, ModelCompleted):
                    provider_state = model_event.provider_state
                elif isinstance(model_event, ModelFailed):
                    failure = model_event

            if failure is not None:
                if (
                    failure.kind == "context_overflow"
                    and not retried_overflow
                    and self.config.compaction.enabled
                    and self.config.compaction.recover_on_overflow
                ):
                    recovered = await self._fold_older_turns(
                        retain_turns=self.config.compaction.retain_turns, force=True
                    )
                    if recovered:
                        retried_overflow = True
                        continue
                self.status = "error"
                self.error_message = failure.message
                return

            if model_usage is not None and is_silently_truncated(
                estimated_prompt_tokens=estimated_prompt_tokens,
                reported_input_tokens=model_usage.input_tokens,
                context_window=self.context.context_window,
            ):
                if (
                    not retried_overflow
                    and self.config.compaction.enabled
                    and self.config.compaction.recover_on_overflow
                ):
                    recovered = await self._fold_older_turns(
                        retain_turns=self.config.compaction.retain_turns, force=True
                    )
                    if recovered:
                        retried_overflow = True
                        continue
                window_hint = (
                    f" Effective context window: {self.context.context_window} tokens."
                    if self.context.context_window
                    else ""
                )
                self.status = "error"
                self.error_message = (
                    f"Provider truncated the prompt: reported {model_usage.input_tokens} input "
                    f"tokens for an estimated {estimated_prompt_tokens} token request."
                    f"{window_hint} Set the model connection's context window to match the "
                    "provider's loaded context length, or reduce history."
                )
                return

            text = "".join(text_parts)
            reasoning = "".join(reasoning_parts)
            tool_call_parts = [
                ToolCallPart(
                    tool_call_id=call.tool_call_id or _new_tool_call_id(),
                    tool_name=call.tool_name,
                    arguments=call.arguments,
                )
                for call in tool_call_events
            ]
            if text or tool_call_parts:
                assistant_parts: list[ModelContentPart] = []
                if text:
                    assistant_parts.append(TextPart(text=text))
                assistant_parts.extend(tool_call_parts)
                self.messages.append(
                    StateMessage(
                        id=new_message_id(),
                        message=ModelMessage(
                            role="assistant",
                            parts=tuple(assistant_parts),
                            provider_state=provider_state,
                        ),
                    )
                )
                await self._checkpoint()
            if not tool_call_parts:
                self.status = "completed"
                self.final_text = text
                self.final_reasoning = reasoning or None
                await self._update_rolling_summary()
                if self.is_member:
                    yield events.run_completed_event(
                        content=self.final_text,
                        usage=self.usage.aggregated(),
                        attribution=self.attribution,
                        reasoning=self.final_reasoning,
                    )
                return

            async for event in self._execute_tool_turn(tool_call_parts):
                yield event
            if self.paused or self.status == "error":
                return

    # ------------------------------------------------------------------
    # Resume
    # ------------------------------------------------------------------

    async def _resume(
        self, resume_outputs: Sequence[ToolCall], resume_pause: dict[str, Any]
    ) -> AsyncIterator[SimpleRunEvent]:
        kind = resume_pause.get("kind")
        if kind == "delegation":
            async for event in self._resume_delegation(resume_outputs, resume_pause):
                yield event
            return
        if kind != "agent":
            self.status = "error"
            self.error_message = "Paused run state is missing or invalid."
            return
        async for event in self._apply_flat_resume(resume_outputs, resume_pause):
            yield event

    async def _apply_flat_resume(
        self, resume_outputs: Sequence[ToolCall], resume_pause: dict[str, Any]
    ) -> AsyncIterator[SimpleRunEvent]:
        pending_records = [
            entry
            for entry in (resume_pause.get("pending_tool_calls") or [])
            if isinstance(entry, dict)
        ]
        parts_by_id = {
            part.tool_call_id: part
            for part in resume_tool_result_parts(resume_outputs)
            if part.tool_call_id
        }
        if not pending_records or not parts_by_id:
            self.status = "error"
            self.error_message = (
                "Received tool outputs but no paused run state was found for this session. "
                "The run may have already completed, or this run predates the runtime upgrade; "
                "resend your message."
            )
            return

        matched_parts: list[ToolResultPart] = []
        remaining: list[dict[str, Any]] = []
        for pending_call in pending_records:
            call_id = str(pending_call.get("tool_call_id") or "")
            internal_name = str(pending_call.get("tool_name") or "")
            part = parts_by_id.get(call_id)
            if part is None:
                remaining.append(pending_call)
                continue
            resolved_part = ToolResultPart(
                tool_call_id=call_id,
                tool_name=internal_name or part.tool_name,
                content=part.content,
                is_error=part.is_error,
            )
            matched_parts.append(resolved_part)
            wire_tool = events.tool_call_for_wire(
                tool_parser=self.tool_parser,
                tool_name=internal_name or part.tool_name,
                tool_args=(
                    pending_call.get("tool_args")
                    if isinstance(pending_call.get("tool_args"), dict)
                    else None
                ),
                tool_call_id=call_id,
                result_text=None if resolved_part.is_error else resolved_part.content,
                tool_call_error=resolved_part.content if resolved_part.is_error else None,
            )
            if self.emit_tool_call_events and events.should_emit_tool_name(
                internal_name or part.tool_name
            ):
                yield events.tool_call_completed_event(wire_tool)

        if not matched_parts:
            self.status = "error"
            self.error_message = (
                "Received tool outputs that do not match the paused run's pending tool calls."
            )
            return
        self.messages.append(state_message_from_parts("tool", tuple(matched_parts)))
        await self._checkpoint()
        if remaining:
            pause_payload = {
                "kind": "agent",
                "run_id": self.run_id,
                "pending_tool_calls": remaining,
                "usage": self.usage.to_dict(),
            }
            if self.state is not None:
                self.state.pause = pause_payload
            self.pause_payload = pause_payload
            self.paused = True
            paused_event = self._paused_wire_event(pause_payload)
            if paused_event is not None:
                yield paused_event
            return
        if self.state is not None:
            self.state.pause = None
        self.pause_payload = None

    def _make_member_conversation(
        self,
        member: DelegationMember,
        *,
        messages: list[StateMessage],
        delegation_call_id: str,
        member_run_id: str | None = None,
    ) -> Conversation:
        attribution = {
            "parent_run_id": self.run_id,
            "agent_id": member.member_id,
            "agent_name": member.name,
        }
        member_conv = Conversation(
            spec=member.spec,
            context=self.context,
            model_client=self.model_client,
            tool_parser=self.tool_parser,
            messages=messages,
            snapshot_parser=self.snapshot_parser,
            session_state=self.session_state,
            state=None,
            session_id=self.session_id,
            emit_tool_call_events=self.emit_tool_call_events,
            attribution=attribution,
            run_id=member_run_id,
            is_member=True,
        )

        async def checkpoint_member() -> None:
            self._store_member_trace(member, member_conv, delegation_call_id)
            await self._checkpoint()

        member_conv.set_checkpoint(checkpoint_member)
        return member_conv

    def _store_member_trace(
        self,
        member: DelegationMember,
        member_conv: Conversation,
        delegation_call_id: str,
    ) -> None:
        if self.state is None:
            return
        self.state.traces[delegation_call_id] = build_trace_record(
            agent_name=member.name,
            agent_id=member.member_id,
            usage=member_conv.usage.aggregated(),
            messages=member_conv.messages,
            tool_parser=self.snapshot_parser,
            parent_id=delegation_call_id,
        )

    async def _finish_member(
        self,
        *,
        member: DelegationMember,
        member_conv: Conversation,
        delegation_call_id: str,
        call_arguments: dict[str, Any] | None,
    ) -> AsyncIterator[SimpleRunEvent]:
        self._store_member_trace(member, member_conv, delegation_call_id)
        if member_conv.status == "error":
            error_message = member_conv.error_message or "Delegated member run failed."
            self.status = "error"
            self.error_message = error_message
            self.messages.append(
                state_message_from_parts(
                    "tool",
                    (
                        ToolResultPart(
                            tool_call_id=delegation_call_id,
                            tool_name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME,
                            content=_error_tool_result_content(error_message),
                            is_error=True,
                        ),
                    ),
                )
            )
            if self.state is not None:
                self.state.pause = None
            await self._checkpoint()
            if self.emit_tool_call_events and events.should_emit_tool_name(
                DELEGATE_TASK_TO_MEMBER_TOOL_NAME
            ):
                wire_tool = events.tool_call_for_wire(
                    tool_parser=self.tool_parser,
                    tool_name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME,
                    tool_args=call_arguments,
                    tool_call_id=delegation_call_id,
                    tool_call_error=error_message,
                )
                yield events.tool_call_completed_event(wire_tool, error_details=error_message)
            return
        result_text = member_conv.final_text or "Member completed the task."
        self.messages.append(
            state_message_from_parts(
                "tool",
                (
                    ToolResultPart(
                        tool_call_id=delegation_call_id,
                        tool_name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME,
                        content=result_text,
                        is_error=False,
                    ),
                ),
            )
        )
        if self.state is not None:
            self.state.pause = None
        await self._checkpoint()
        if self.emit_tool_call_events and events.should_emit_tool_name(
            DELEGATE_TASK_TO_MEMBER_TOOL_NAME
        ):
            wire_tool = events.tool_call_for_wire(
                tool_parser=self.tool_parser,
                tool_name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME,
                tool_args=call_arguments,
                tool_call_id=delegation_call_id,
                result_text=result_text,
            )
            yield events.tool_call_completed_event(wire_tool)

    def _member_pause_payload(
        self,
        *,
        member: DelegationMember,
        member_conv: Conversation,
        delegation_call_id: str,
        call_arguments: dict[str, Any] | None,
    ) -> dict[str, Any]:
        pending = list((member_conv.pause_payload or {}).get("pending_tool_calls") or [])
        self._store_member_trace(member, member_conv, delegation_call_id)
        return {
            "kind": "delegation",
            "run_id": self.run_id,
            "pending_tool_calls": pending,
            "usage": self.usage.to_dict(),
            "delegation": {
                "member_id": member.member_id,
                "delegation_call_id": delegation_call_id,
                "tool_call_arguments": call_arguments,
                "member_run_id": member_conv.run_id,
                "messages": serialize_messages(member_conv.messages),
                "usage": member_conv.usage.to_dict(),
                "compaction": member_conv._compaction_state(),
            },
        }

    async def _resume_delegation(
        self, resume_outputs: Sequence[ToolCall], resume_pause: dict[str, Any]
    ) -> AsyncIterator[SimpleRunEvent]:
        delegation = resume_pause.get("delegation")
        if not isinstance(delegation, dict):
            self.status = "error"
            self.error_message = "Paused delegation state is missing or invalid."
            return
        member = resolve_member(self.members, str(delegation.get("member_id") or ""))
        if member is None:
            self.status = "error"
            self.error_message = "Paused delegation references an unknown member."
            return
        delegation_call_id = str(delegation.get("delegation_call_id") or "")
        call_arguments = (
            delegation.get("tool_call_arguments")
            if isinstance(delegation.get("tool_call_arguments"), dict)
            else {}
        )
        member_conv = self._make_member_conversation(
            member,
            messages=deserialize_messages(delegation.get("messages")),
            delegation_call_id=delegation_call_id,
            member_run_id=(str(delegation.get("member_run_id") or "") or None),
        )
        compaction = delegation.get("compaction")
        if isinstance(compaction, dict):
            member_conv._set_compaction_state(compaction)
        member_resume_pause = {
            "kind": "agent",
            "run_id": member_conv.run_id,
            "pending_tool_calls": resume_pause.get("pending_tool_calls") or [],
            "usage": delegation.get("usage"),
        }
        async for event in member_conv.run(
            resume_outputs=resume_outputs, resume_pause=member_resume_pause
        ):
            yield event
        if member_conv.paused:
            pause_payload = self._member_pause_payload(
                member=member,
                member_conv=member_conv,
                delegation_call_id=delegation_call_id,
                call_arguments=call_arguments or {},
            )
            if self.state is not None:
                self.state.pause = pause_payload
            self.pause_payload = pause_payload
            self.paused = True
            paused_event = self._paused_wire_event(pause_payload)
            if paused_event is not None:
                yield paused_event
            return
        async for event in self._finish_member(
            member=member,
            member_conv=member_conv,
            delegation_call_id=delegation_call_id,
            call_arguments=call_arguments,
        ):
            yield event
        if self.status == "error":
            return

    # ------------------------------------------------------------------
    # Tool execution
    # ------------------------------------------------------------------

    def _count_current_run_tool_calls(self) -> int:
        current_start = last_user_message_index(self.messages)
        scope = self.messages[current_start:] if current_start >= 0 else list(self.messages)
        count = 0
        for state_message in scope[:-1]:
            if state_message.message.role == "assistant":
                count += sum(
                    1 for part in state_message.message.parts if isinstance(part, ToolCallPart)
                )
        return count

    async def _execute_tool_turn(
        self, tool_call_parts: list[ToolCallPart]
    ) -> AsyncIterator[SimpleRunEvent]:
        executed = self._count_current_run_tool_calls()
        limit = self.config.tool_call_limit
        pending_external: list[ToolCallPart] = []

        for part_index, part in enumerate(tool_call_parts):
            binding = self.bindings.get(part.tool_name)
            is_delegation = part.tool_name == DELEGATE_TASK_TO_MEMBER_TOOL_NAME and bool(
                self.members
            )
            meta = get_tool_meta(part.tool_name) or get_tool_meta_by_display_name(part.tool_name)
            is_external = bool(meta and meta.external_execution) and not is_delegation

            if limit is not None and executed >= limit and not is_external:
                record = self._plain_record(part, "Tool call limit reached; tool was not executed.")
                if self.emit_tool_call_events and events.should_emit_tool_name(part.tool_name):
                    started_tool = events.tool_call_for_wire(
                        tool_parser=self.tool_parser,
                        tool_name=part.tool_name,
                        tool_args=part.arguments,
                        tool_call_id=part.tool_call_id,
                    )
                    yield events.tool_call_started_event(started_tool)
                async for event in self._finish_internal_tool(part, record):
                    yield event
                continue

            if limit is not None and executed >= limit:
                # External calls still pause so the client can satisfy them.
                pending_external.append(part)
                continue

            if self.emit_tool_call_events and events.should_emit_tool_name(part.tool_name):
                started_tool = events.tool_call_for_wire(
                    tool_parser=self.tool_parser,
                    tool_name=part.tool_name,
                    tool_args=part.arguments,
                    tool_call_id=part.tool_call_id,
                )
                yield events.tool_call_started_event(started_tool)

            if is_external:
                pending_external.append(part)
                continue

            loop_check = self._loop_detector.observe(part.tool_name, part.arguments)
            if loop_check.verdict == "stop":
                self.status = "error"
                self.error_message = (
                    f"Stopped: repeated identical tool call '{part.tool_name}' "
                    f"{loop_check.count} times; the tool was not executed."
                )
                record = self._plain_record(part, self.error_message)
                async for event in self._finish_internal_tool(part, record):
                    yield event
                return
            if loop_check.verdict == "warn":
                self._loop_nudge = (
                    f"The tool '{part.tool_name}' has been called with the same arguments "
                    f"{loop_check.count} times. Do not repeat that call; use the previous "
                    "result or finish the task."
                )

            executed += 1

            if is_delegation:
                member_id = part.arguments.get("member_id")
                member = resolve_member(self.members, str(member_id) if member_id else None)
                if member is None:
                    available = ", ".join(member.member_id for member in self.members)
                    not_found = (
                        f"Member with ID {member_id!r} was not found. "
                        f"Available member IDs: {available}"
                    )
                    record = self._plain_record(part, not_found)
                    async for event in self._finish_internal_tool(part, record):
                        yield event
                    continue
                task = str(part.arguments.get("task") or "")
                member_conv = self._make_member_conversation(
                    member, messages=[], delegation_call_id=part.tool_call_id
                )
                async for event in member_conv.run(message=task):
                    yield event
                if member_conv.paused:
                    skipped_message = (
                        "Tool call was not executed because a delegated member paused "
                        "for external input; retry after the pause resumes."
                    )
                    if pending_external:
                        skipped_external = list(pending_external)
                        pending_external.clear()
                        for skipped in skipped_external:
                            record = self._plain_record(skipped, skipped_message)
                            async for skipped_event in self._finish_internal_tool(skipped, record):
                                yield skipped_event
                    remaining_parts = tool_call_parts[part_index + 1 :]
                    if remaining_parts:
                        self.messages.append(
                            state_message_from_parts(
                                "tool",
                                tuple(
                                    ToolResultPart(
                                        tool_call_id=remaining.tool_call_id,
                                        tool_name=remaining.tool_name,
                                        content=_error_tool_result_content(skipped_message),
                                        is_error=True,
                                    )
                                    for remaining in remaining_parts
                                ),
                            )
                        )
                    pause_payload = self._member_pause_payload(
                        member=member,
                        member_conv=member_conv,
                        delegation_call_id=part.tool_call_id,
                        call_arguments=part.arguments,
                    )
                    if self.state is not None:
                        self.state.pause = pause_payload
                    self.pause_payload = pause_payload
                    self.paused = True
                    paused_event = self._paused_wire_event(pause_payload)
                    if paused_event is not None:
                        yield paused_event
                    return
                async for event in self._finish_member(
                    member=member,
                    member_conv=member_conv,
                    delegation_call_id=part.tool_call_id,
                    call_arguments=part.arguments,
                ):
                    yield event
                if self.status == "error":
                    return
                continue

            if binding is None or binding.callable is None:
                record = self._plain_record(part, f"Tool '{part.tool_name}' not found")
                async for event in self._finish_internal_tool(part, record):
                    yield event
                continue

            runtime_ctx = RuntimeToolContextImpl(session_state=self.session_state)
            record = await execute_tool_call(
                binding=binding,
                tool_call_id=part.tool_call_id,
                arguments=part.arguments,
                runtime_ctx=runtime_ctx,
            )
            async for event in self._finish_internal_tool(part, record):
                yield event

        if pending_external:
            pending_records = [
                {
                    "tool_call_id": part.tool_call_id,
                    "tool_name": part.tool_name,
                    "tool_args": part.arguments,
                }
                for part in pending_external
            ]
            pause_payload = {
                "kind": "agent",
                "run_id": self.run_id,
                "pending_tool_calls": pending_records,
                "usage": self.usage.to_dict(),
            }
            if self.state is not None:
                self.state.pause = pause_payload
            self.pause_payload = pause_payload
            self.paused = True
            paused_event = self._paused_wire_event(pause_payload)
            if paused_event is not None:
                yield paused_event

    def _paused_wire_event(self, pause_payload: dict[str, Any]) -> SimpleRunEvent | None:
        if self.is_member:
            return None
        tool_calls = [
            events.paused_tool_call(
                tool_call_id=str(entry.get("tool_call_id") or ""),
                tool_name=str(entry.get("tool_name") or ""),
                tool_args=(
                    entry.get("tool_args") if isinstance(entry.get("tool_args"), dict) else None
                ),
            )
            for entry in pause_payload.get("pending_tool_calls") or []
            if isinstance(entry, dict)
        ]
        return events.run_paused_event(run_id=self.run_id, tool_calls=tool_calls)

    def _plain_record(self, part: ToolCallPart, message: str) -> ToolExecutionRecord:
        return ToolExecutionRecord(
            tool_call_id=part.tool_call_id,
            tool_name=part.tool_name,
            tool_args=part.arguments,
            tool_call_error=message,
        )

    async def _finish_internal_tool(
        self, part: ToolCallPart, record: ToolExecutionRecord
    ) -> AsyncIterator[SimpleRunEvent]:
        if record.tool_call_error:
            result_content = record.tool_call_error
            is_error = True
        else:
            result_content = record.result or ""
            is_error = record.result_is_error
        self.messages.append(
            state_message_from_parts(
                "tool",
                (
                    ToolResultPart(
                        tool_call_id=part.tool_call_id,
                        tool_name=part.tool_name,
                        content=result_content,
                        is_error=is_error,
                    ),
                ),
            )
        )
        await self._checkpoint()
        if self.emit_tool_call_events and events.should_emit_tool_name(part.tool_name):
            wire_tool = events.tool_call_for_wire(
                tool_parser=self.tool_parser,
                tool_name=part.tool_name,
                tool_args=part.arguments,
                tool_call_id=part.tool_call_id,
                result_text=None if record.tool_call_error else record.result,
                tool_call_error=record.tool_call_error,
            )
            error_details = record.tool_call_error or (
                wire_tool.tool_call_error if record.result_is_error else None
            )
            yield events.tool_call_completed_event(wire_tool, error_details=error_details)
