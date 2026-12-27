"""Explicit coordinator -> member delegation on plain Agno Agents.

A coordinating spec materializes as a normal Agno ``Agent`` whose tools include
``delegate_task_to_member(member_id, task)``. The tool runs the selected member
``Agent`` inside the coordinator's run:

- member stream events are stamped with ``parent_run_id`` / agent identity and
  forwarded onto the coordinator's event queue (so the wire event stream nests
  under the open delegation call);
- the coordinator's mutable ``session_state`` is shared with the member, so
  artifacts and handles written by one specialist are visible to the others;
- a member that pauses for external execution raises ``ToolInputRequired``,
  which pauses the coordinator run mid-call. On ``acontinue_run`` the delegation
  tool resumes the member with the client's result and returns its final answer;
- each delegation's trace (nested segments + usage) is stored in the session
  blob sidecar and embedded under its delegation call when the snapshot is
  written.

Agno has no in-process "agent as tool" primitive (``Agent.as_tool()`` is an
AgentOS/MCP publication marker rejected in ``Agent(tools=[...])``), so the
delegation tool is adapter code. The pause bridge relies on
``ToolInputRequired`` / ``ToolResume``: it is async-only (the adapter never
uses the sync Agno path), is not yet a documented public API, and is the same
mechanism Agno's own MCP tools use for mid-call pauses.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import uuid4

from agno.agent import (
    Agent,
    RunCancelledEvent,
    RunErrorEvent,
    RunPausedEvent,
    RunStartedEvent,
)
from agno.run.agent import RunOutput
from agno.run.base import RunContext
from agno.tools.function import Function, UserInputField
from agno.tools.input_required import ToolInputRequired, ToolResume, tool_resume
from kontext.agent.tools import ToolRegistry
from kontext.common.constants.tool_names import DELEGATE_TASK_TO_MEMBER_TOOL_NAME

from .history import serialize_sub_agent_trace, sub_agent_trace_from_member_run
from .pauses import (
    DELEGATION_PAUSE_SOURCE,
    DELEGATION_PAUSE_STATE_KIND,
    recover_paused_run,
)
from .storage import NeutralBackedDb

__all__ = [
    "DelegationMember",
    "DelegationRuntime",
    "build_delegation_tool",
]

_logger = logging.getLogger(__name__)

#: Member lifecycle events the coordinator owns: a member pause is bridged as
#: a coordinator pause, so forwarding the member's own would duplicate the
#: pause and let a client execute pending tools twice.
_MEMBER_LIFECYCLE_EVENTS = (RunStartedEvent, RunPausedEvent, RunCancelledEvent, RunErrorEvent)


def _is_delegation_pause(state: Any) -> bool:
    return isinstance(state, dict) and state.get("kind") == DELEGATION_PAUSE_STATE_KIND


@dataclass
class DelegationMember:
    """A materialized member agent the coordinator may delegate to."""

    member_id: str
    name: str
    description: str
    agent: Agent


@dataclass
class DelegationRuntime:
    """Per-system runtime backing the coordinator's delegation tool."""

    members: list[DelegationMember]
    db: NeutralBackedDb | None = None
    tool_registry: ToolRegistry | None = None
    stream_member_events: bool = True
    share_session_state: bool = True
    persist_traces: bool = True
    member_history: Literal["none", "session"] = "none"
    _emit: Callable[[Any], None] | None = field(default=None, init=False, repr=False)
    _by_id: dict[str, DelegationMember] = field(init=False, default_factory=dict, repr=False)
    _lock: asyncio.Lock = field(init=False, default_factory=asyncio.Lock, repr=False)

    def __post_init__(self) -> None:
        self._by_id = {member.member_id: member for member in self.members}

    def set_emitter(self, emit: Callable[[Any], None] | None) -> None:
        self._emit = emit

    # ------------------------------------------------------------------
    # Delegation tool entry point
    # ------------------------------------------------------------------

    async def delegate(self, *, member_id: str, task: str, run_context: RunContext) -> str:
        # Serialized: a model may emit several delegation calls in one turn,
        # and member events/traces/shared state assume one active member.
        async with self._lock:
            return await self._delegate_locked(
                member_id=member_id, task=task, run_context=run_context
            )

    async def _delegate_locked(self, *, member_id: str, task: str, run_context: RunContext) -> str:
        member = self._by_id.get(member_id)
        if member is None:
            self._record_missing_trace(
                parent_session_id=run_context.session_id,
                agent_name=None,
                member_session_id=None,
                delegation_id=None,
            )
            available = ", ".join(self._by_id)
            return f"Member with ID {member_id!r} was not found. Available member IDs: {available}"

        resume = tool_resume.get()
        if resume is not None and _is_delegation_pause(resume.state):
            return await self._continue_member(member, resume, run_context)
        return await self._run_member(member, task=task, run_context=run_context)

    async def _run_member(
        self,
        member: DelegationMember,
        *,
        task: str,
        run_context: RunContext,
    ) -> str:
        delegation_id = uuid4().hex
        member_session_id = self._new_member_session_id(run_context.session_id, member)
        session_state = self._member_session_state(run_context)
        final = await self._drain_member_stream(
            member.agent.arun(
                task,
                session_id=member_session_id,
                user_id=run_context.user_id,
                session_state=session_state,
                stream=True,
                stream_events=True,
                yield_run_output=True,
            ),
            member=member,
            run_context=run_context,
        )

        return await self._finish_run(
            member,
            final,
            run_context=run_context,
            member_session_id=member_session_id,
            delegation_id=delegation_id,
        )

    async def _continue_member(
        self,
        member: DelegationMember,
        resume: ToolResume,
        run_context: RunContext,
    ) -> str:
        state: dict[str, Any] = dict(resume.state or {})
        answers: dict[str, Any] = dict(resume.answers or {})
        member_session_id = str(state.get("member_session_id") or "")
        member_run_id = str(state.get("member_run_id") or "")
        delegation_id = str(state.get("delegation_id") or member_session_id)
        if not member_session_id or not member_run_id:
            return "Delegated member run could not be resumed: missing checkpoint."
        if resume.declined:
            self._drop_member_session(member_session_id)
            return "Delegation was declined."

        recovered = await recover_paused_run(
            member.agent,
            session_id=member_session_id,
            tool_outputs=None,
            run_id=member_run_id,
            logger=_logger,
        )
        if recovered is None or not recovered.requirements:
            self._drop_member_session(member_session_id)
            return "Delegated member run could not be resumed: no paused run found."

        for requirement in recovered.requirements:
            tool_execution = getattr(requirement, "tool_execution", None)
            if tool_execution is None or not requirement.needs_external_execution:
                continue
            tool_call_id = str(tool_execution.tool_call_id)
            if tool_call_id in answers:
                requirement.set_external_execution_result(_answer_text(answers[tool_call_id]))

        if self.share_session_state:
            member.agent.session_state = run_context.session_state
        final = await self._drain_member_stream(
            member.agent.acontinue_run(
                run_id=recovered.run_id,
                requirements=recovered.requirements,
                session_id=member_session_id,
                user_id=run_context.user_id,
                stream=True,
                stream_events=True,
                yield_run_output=True,
            ),
            member=member,
            run_context=run_context,
        )

        return await self._finish_run(
            member,
            final,
            run_context=run_context,
            member_session_id=member_session_id,
            delegation_id=delegation_id,
        )

    async def _drain_member_stream(
        self,
        events: AsyncIterator[Any],
        *,
        member: DelegationMember,
        run_context: RunContext,
    ) -> RunOutput | None:
        final: RunOutput | None = None
        async for event in events:
            if isinstance(event, RunOutput):
                final = event
                continue
            self._forward_member_event(event, member, run_context)
        return final

    # ------------------------------------------------------------------
    # Result handling
    # ------------------------------------------------------------------

    async def _finish_run(
        self,
        member: DelegationMember,
        final: RunOutput | None,
        *,
        run_context: RunContext,
        member_session_id: str,
        delegation_id: str,
    ) -> str:
        if final is None:
            self._record_missing_trace(
                parent_session_id=run_context.session_id,
                agent_name=member.name,
                member_session_id=member_session_id,
                delegation_id=delegation_id,
            )
            self._drop_member_session(member_session_id)
            return "Member finished without a response."

        self._record_trace(
            parent_session_id=run_context.session_id,
            member_run=final,
            member_session_id=member_session_id,
            delegation_id=delegation_id,
        )

        pending = _pending_external_requirements(final)
        if pending:
            raise _delegation_pause(
                member_run=final,
                member_session_id=member_session_id,
                delegation_id=delegation_id,
                pending=pending,
            )
        if getattr(final, "is_paused", False):
            self._drop_member_session(member_session_id)
            return "Member paused for input that delegation cannot bridge."

        content = _run_content_string(final)
        self._drop_member_session(member_session_id)
        return content or "Member completed the task."

    def _record_missing_trace(
        self,
        *,
        parent_session_id: str,
        agent_name: str | None,
        member_session_id: str | None,
        delegation_id: str | None,
    ) -> None:
        """Keep trace records aligned with delegation calls when a run produced none."""
        if self.db is None or not self.persist_traces:
            return
        self.db.append_delegation_trace(
            parent_session_id,
            {
                "delegation_id": delegation_id,
                "member_session_id": member_session_id,
                "agent_name": agent_name,
                "usage": None,
                "segments": [],
            },
            replace_key=delegation_id,
        )

    def _record_trace(
        self,
        *,
        parent_session_id: str,
        member_run: RunOutput,
        member_session_id: str,
        delegation_id: str,
    ) -> None:
        if self.db is None or not self.persist_traces:
            return
        trace = sub_agent_trace_from_member_run(
            member_run,
            registry=self.tool_registry,
            session_id=member_session_id,
        )
        record = serialize_sub_agent_trace(trace, member_session_id=member_session_id)
        record["delegation_id"] = delegation_id
        self.db.append_delegation_trace(
            parent_session_id,
            record,
            replace_key=delegation_id,
        )

    # ------------------------------------------------------------------
    # Events, state, sessions
    # ------------------------------------------------------------------

    def _forward_member_event(
        self, event: Any, member: DelegationMember, run_context: RunContext
    ) -> None:
        if isinstance(event, _MEMBER_LIFECYCLE_EVENTS):
            return
        try:
            if not getattr(event, "parent_run_id", None):
                event.parent_run_id = run_context.run_id
            if hasattr(event, "agent_id") and not getattr(event, "agent_id", None):
                event.agent_id = member.agent.id
            if hasattr(event, "agent_name") and not getattr(event, "agent_name", None):
                event.agent_name = member.agent.name
        except Exception:
            pass
        if self.stream_member_events and self._emit is not None:
            self._emit(event)

    def _member_session_state(self, run_context: RunContext) -> dict[str, Any] | None:
        if not self.share_session_state:
            return None
        if run_context.session_state is None:
            run_context.session_state = {}
        return run_context.session_state

    def _new_member_session_id(self, parent_session_id: str, member: DelegationMember) -> str:
        suffix = f"{member.member_id}-{uuid4().hex}"
        if self.member_history == "session":
            suffix = f"{member.member_id}-history"
        return NeutralBackedDb.child_session_key(parent_session_id, suffix)

    def _drop_member_session(self, member_session_id: str) -> None:
        if self.member_history == "session":
            return
        if self.db is not None and member_session_id:
            self.db.drop_child_session(member_session_id)


def _pending_external_requirements(run_output: Any) -> list[Any]:
    if not getattr(run_output, "is_paused", False):
        return []
    requirements = getattr(run_output, "active_requirements", None) or getattr(
        run_output, "requirements", None
    )
    pending: list[Any] = []
    for requirement in requirements or []:
        tool_execution = getattr(requirement, "tool_execution", None)
        if tool_execution is None:
            continue
        if getattr(requirement, "needs_external_execution", False):
            pending.append(requirement)
    return pending


def _delegation_pause(
    *,
    member_run: RunOutput,
    member_session_id: str,
    delegation_id: str,
    pending: list[Any],
) -> ToolInputRequired:
    fields: list[UserInputField] = []
    pending_records: list[dict[str, Any]] = []
    for requirement in pending:
        tool_execution = requirement.tool_execution
        tool_call_id = str(tool_execution.tool_call_id)
        fields.append(
            UserInputField(
                name=tool_call_id,
                field_type=str,
                description=f"External execution result for {tool_execution.tool_name}",
            )
        )
        pending_records.append(
            {
                "tool_call_id": tool_call_id,
                "tool_name": tool_execution.tool_name,
                "tool_args": tool_execution.tool_args,
            }
        )
    resume_state = {
        "kind": DELEGATION_PAUSE_STATE_KIND,
        "delegation_id": delegation_id,
        "member_session_id": member_session_id,
        "member_run_id": member_run.run_id,
        "pending": pending_records,
    }
    return ToolInputRequired(
        user_input_schema=fields,
        resume_state=resume_state,
        source=DELEGATION_PAUSE_SOURCE,
        pause_id=str(uuid4()),
    )


def _answer_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _run_content_string(run_output: Any) -> str:
    content = getattr(run_output, "content", None)
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if hasattr(content, "model_dump_json"):
        return content.model_dump_json(indent=2)
    if isinstance(content, (dict, list)):
        return json.dumps(content, indent=2, ensure_ascii=False)
    return str(content)


def build_delegation_tool(runtime: DelegationRuntime) -> Function:
    """Build the coordinator's `delegate_task_to_member` tool for this runtime."""
    member_lines = "\n".join(
        f"- {member.member_id}: {member.name} — {member.description}" for member in runtime.members
    )
    description = (
        "Delegate a task to one specialist member agent and return its final response. "
        "Write a clear, self-contained task with any ids, columns, or handles the member "
        "needs.\n\n"
        f"Available members:\n{member_lines}"
    )

    async def delegate_task_to_member(member_id: str, task: str, run_context: RunContext) -> str:
        return await runtime.delegate(member_id=member_id, task=task, run_context=run_context)

    delegate_task_to_member.__doc__ = description
    function = Function.from_callable(
        delegate_task_to_member, name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME
    )
    function.description = description
    return function
