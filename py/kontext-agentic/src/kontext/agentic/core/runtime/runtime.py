"""In-repo agent runtime: the model loop, tools, delegation and persistence.

One async-native loop owns model calls, tool execution, delegation, compaction,
and the neutral run-event stream. State persists through the platform
``SessionPersistence`` port: the wire ``ChatMessage`` snapshot and the runtime's
own versioned state document.
"""

from __future__ import annotations

import copy
import logging
from collections.abc import AsyncGenerator
from typing import Any

from kontext.agentic.core.shared_session_store import (
    SharedSessionStore,
    create_kontext_session_state,
)
from kontext.common.protocols import MessageRecord, ModelClient, SessionPersistence
from kontext.schema import RunEvent, SimpleRunEvent

from ..context import AgentContext, ToolExecutionContext, agent_context_scope
from ..spec import AgentSpec, AgentTool
from ..system import StreamOptions
from ..tool_results import InMemoryToolResultSidecar
from ..tools import (
    ToolResultParser,
    create_tool_registry_from_callables,
)
from . import events
from .context import AgentCreationContext
from .conversation import Conversation
from .history import build_snapshot_messages
from .state import RuntimeState, UsageSnapshot
from .tool_execution import collect_tool_callables, process_tool_output_artifacts

logger = logging.getLogger(__name__)

__all__ = ["AgentRuntime"]

_UNSET = object()


def _collect_spec_tools(spec: AgentSpec) -> list[AgentTool]:
    """Flatten tools across a spec and its members (breadth-first)."""
    tools: list[AgentTool] = []
    queue: list[AgentSpec] = [spec]
    while queue:
        current = queue.pop(0)
        tools.extend(current.tools)
        queue.extend(current.members)
    return tools


_STALE_PAUSE_MESSAGE = (
    "Received tool outputs but no paused run state was found for this session. "
    "The run may have already completed, or it predates the runtime upgrade; "
    "resend your message."
)
_PAUSED_RUN_MISMATCH_MESSAGE = (
    "Received tool outputs for a different run than the paused run; resend your message."
)


class AgentRuntime:
    """In-repo runtime materialized from an ``AgentSpec``."""

    def __init__(
        self,
        spec: AgentSpec,
        context: AgentCreationContext,
        model_client: ModelClient,
    ) -> None:
        definition = spec.descriptor
        self.spec = spec
        self.context = context
        self.model_client = model_client
        self.agent_definition = definition
        self.name = definition.name
        self.description = definition.description
        self.icon = definition.icon

        callables = collect_tool_callables(_collect_spec_tools(spec))
        self.tool_registry = create_tool_registry_from_callables(callables, namespace="runtime")
        registry = self.tool_registry
        # Live wire events resolve display names / policy through the global
        # registry (same as the previous event converter); snapshots and
        # delegation traces use the per-system registry built from the spec.
        self.wire_parser = ToolResultParser()
        self.snapshot_parser = ToolResultParser(registry=registry)

        self._bound_execution_run_id: object = _UNSET
        self._bound_session_state: dict[str, Any] | None = None

    def bind_current_execution_run_id(self, current_execution_run_id: str | None) -> None:
        self._bound_execution_run_id = current_execution_run_id
        if self._bound_session_state is None:
            base = self.spec.session_state
            self._bound_session_state = (
                copy.deepcopy(base) if isinstance(base, dict) else create_kontext_session_state()
            )
        SharedSessionStore(self._bound_session_state).bind_current_execution_run_id(
            current_execution_run_id
        )

    # ------------------------------------------------------------------
    # Streaming
    # ------------------------------------------------------------------

    async def stream_response(
        self,
        message: str,
        *,
        session_id: str | None = None,
        user_id: str | None = None,
        options: StreamOptions | None = None,
    ) -> AsyncGenerator[SimpleRunEvent, None]:
        opts = options or StreamOptions()
        effective_session = session_id or self.context.session_id or ""
        store = self.context.session_persistence
        state = await self._load_state(effective_session, store)
        self._apply_execution_binding(state)

        resume_outputs = list(opts.tool_outputs) if opts.tool_outputs else None
        resume_pause = state.pause if resume_outputs is not None else None
        if resume_outputs is None:
            state.pause = None
        if resume_outputs is not None and resume_pause is None:
            yield events.run_error_event(_STALE_PAUSE_MESSAGE)
            return
        if resume_outputs is not None and resume_pause is not None and opts.run_id:
            paused_run_id = resume_pause.get("run_id")
            if paused_run_id and str(paused_run_id) != opts.run_id:
                yield events.run_error_event(_PAUSED_RUN_MISMATCH_MESSAGE)
                return
        if resume_outputs is not None and resume_pause is not None:
            await process_tool_output_artifacts(
                project_id=str(self.context.project.id),
                runtime_provider=self.context.runtime_provider,
                session_id=effective_session or None,
                session_state=state.session_state,
                tool_outputs=resume_outputs,
            )

        conversation = Conversation(
            spec=self.spec,
            context=self.context,
            model_client=self.model_client,
            tool_parser=self.wire_parser,
            snapshot_parser=self.snapshot_parser,
            messages=state.messages,
            session_state=state.session_state,
            state=state,
            session_id=effective_session or None,
            emit_tool_call_events=opts.emit_tool_call_events,
            run_id=(
                str(resume_pause.get("run_id"))
                if isinstance(resume_pause, dict) and resume_pause.get("run_id")
                else None
            ),
        )

        action_ctx = AgentContext(
            project_id=str(self.context.project.id),
            session_id=effective_session,
        )
        tool_ctx = ToolExecutionContext(
            project_id=action_ctx.project_id,
            session_id=action_ctx.session_id,
            tool_results=InMemoryToolResultSidecar(),
        )
        try:
            with agent_context_scope(action_ctx, tool_ctx):
                async for event in events.buffer_events(
                    conversation.run(
                        message=None if resume_outputs is not None else message,
                        resume_outputs=resume_outputs,
                        resume_pause=resume_pause,
                    )
                ):
                    if event.event_type == RunEvent.RUNPAUSED:
                        await self._persist_state(effective_session, store, state)
                        await self._persist_snapshot(effective_session, store, state, conversation)
                    yield event
        except Exception as exc:
            logger.exception("Agent runtime stream failed")
            failure = events.run_error_event(str(exc) or type(exc).__name__)
            conversation.repair_unanswered_tool_calls(
                "The agent run failed before this tool returned a result."
            )
            await self._persist_state(effective_session, store, state)
            await self._persist_snapshot(effective_session, store, state, conversation)
            yield failure
            return

        if conversation.paused:
            return

        if conversation.status == "completed":
            usage = conversation.usage.aggregated()
            if usage is not None:
                state.usage = UsageSnapshot(
                    last_turn_input_tokens=usage.input_tokens,
                    last_turn_output_tokens=usage.output_tokens,
                    context_tokens=usage.context_tokens,
                )
            state.pause = None
            await self._persist_state(effective_session, store, state)
            await self._persist_snapshot(effective_session, store, state, conversation)
            yield events.run_completed_event(
                content=conversation.final_text or None,
                usage=usage,
                reasoning=conversation.final_reasoning,
            )
            return

        if conversation.status == "error":
            state.pause = None if resume_outputs is not None else state.pause
            conversation.repair_unanswered_tool_calls(
                conversation.error_message
                or "The agent run failed before this tool returned a result."
            )
            await self._persist_state(effective_session, store, state)
            await self._persist_snapshot(effective_session, store, state, conversation)
            yield events.run_error_event(
                conversation.error_message or "Agent run failed unexpectedly."
            )
            return

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    async def _load_state(self, session_id: str, store: SessionPersistence | None) -> RuntimeState:
        raw: str | None = None
        if store is not None and session_id:
            try:
                raw = await store.load_runtime_state(session_id)
            except Exception:
                logger.warning(
                    "Failed to load runtime state for session %s", session_id, exc_info=True
                )
        state = RuntimeState.from_json(raw)
        if state is not None:
            if not state.session_state and isinstance(self.spec.session_state, dict):
                state.session_state = copy.deepcopy(self.spec.session_state)
            return state
        if raw:
            logger.info("Ignoring legacy or invalid runtime state for session %s", session_id)
        if self._bound_session_state is not None:
            session_state = copy.deepcopy(self._bound_session_state)
        elif isinstance(self.spec.session_state, dict):
            session_state = copy.deepcopy(self.spec.session_state)
        else:
            session_state = {}
        return RuntimeState(session_state=session_state)

    def _apply_execution_binding(self, state: RuntimeState) -> None:
        if self._bound_execution_run_id is _UNSET:
            return
        run_id = (
            self._bound_execution_run_id if isinstance(self._bound_execution_run_id, str) else None
        )
        SharedSessionStore(state.session_state).bind_current_execution_run_id(run_id)

    async def _persist_state(
        self, session_id: str, store: SessionPersistence | None, state: RuntimeState
    ) -> None:
        if store is None or not session_id:
            return
        try:
            await store.save_runtime_state(session_id, state.to_json())
        except Exception:
            logger.warning(
                "Failed to persist runtime state for session %s", session_id, exc_info=True
            )

    async def _persist_snapshot(
        self,
        session_id: str,
        store: SessionPersistence | None,
        state: RuntimeState,
        conversation: Conversation,
    ) -> None:
        if store is None or not session_id:
            return
        try:
            messages = build_snapshot_messages(
                state_messages=state.messages,
                traces=state.traces,
                system_instructions=conversation.snapshot_instructions(),
                tool_parser=self.snapshot_parser,
                session_id=session_id,
            )
            records = [
                MessageRecord(
                    session_id=session_id,
                    message_json=message.model_dump_json(),
                    seq=index,
                )
                for index, message in enumerate(messages)
            ]
            await store.replace_session_messages(session_id, records)
        except Exception:
            logger.warning(
                "Failed to persist conversation snapshot for session %s",
                session_id,
                exc_info=True,
            )
