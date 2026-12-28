"""In-repo agent runtime implementing ``BaseAgenticSystem``.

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
from kontext.agentic.core.spec import collect_tools
from kontext.agentic.core.system import BaseAgenticSystem, StreamOptions
from kontext.agentic.core.tools import (
    ToolRegistry,
    ToolResultParser,
    create_tool_registry,
    register_tools_from_callables,
)
from kontext.common.protocols import MessageRecord, ModelClient
from kontext.schema import RunEvent, SimpleRunEvent

from . import events
from .context import AgentCreationContext
from .conversation import Conversation
from .history import build_snapshot_messages
from .state import RuntimeState, UsageSnapshot
from .tool_execution import collect_tool_callables, process_tool_output_artifacts

logger = logging.getLogger(__name__)

__all__ = ["AgentRuntime"]

_UNSET = object()
_STALE_PAUSE_MESSAGE = (
    "Received tool outputs but no paused run state was found for this session. "
    "The run may have already completed, or it predates the runtime upgrade; "
    "resend your message."
)


class AgentRuntime(BaseAgenticSystem):
    """In-repo runtime materialized from an ``AgentSpec``."""

    def __init__(
        self,
        spec: Any,
        context: AgentCreationContext,
        model_client: ModelClient,
        *,
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        definition = spec.descriptor
        super().__init__(
            name=definition.name,
            description=definition.description,
            icon=definition.icon,
        )
        self.spec = spec
        self.context = context
        self.model_client = model_client
        self.agent_definition = definition

        callables = collect_tool_callables(collect_tools([spec]))
        registry = tool_registry or create_tool_registry(namespace="runtime")
        if callables:
            register_tools_from_callables(callables, registry=registry)
        self.tool_registry = registry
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
        if resume_outputs is not None and resume_pause is None:
            yield events.run_error_event(_STALE_PAUSE_MESSAGE)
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

        try:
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
            await self._persist_state(effective_session, store, state)
            await self._persist_snapshot(effective_session, store, state, conversation)
            yield failure
            return

        if conversation.paused:
            return

        if conversation.status == "completed":
            await conversation._update_rolling_summary()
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
            await self._persist_state(effective_session, store, state)
            await self._persist_snapshot(effective_session, store, state, conversation)
            yield events.run_error_event(
                conversation.error_message or "Agent run failed unexpectedly."
            )
            return

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    async def _load_state(self, session_id: str, store: Any) -> RuntimeState:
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

    async def _persist_state(self, session_id: str, store: Any, state: RuntimeState) -> None:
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
        store: Any,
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
