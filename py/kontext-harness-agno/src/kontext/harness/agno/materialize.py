"""Agno materialization: neutral `AgentSpec` -> Agno `Agent`/`Team`.

Modules in this package are the only runtime modules allowed to import Agno;
composition is a field, not a type: a spec with members becomes a `Team`, a
leaf spec becomes an `Agent`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from agno.agent import Agent
from agno.db.base import BaseDb
from agno.session import SessionSummaryManager
from agno.team import Team
from agno.tools import Toolkit
from kontext.agent import (
    AgentSpec,
    BaseAgenticSystem,
    FrameworkToolkit,
    collect_tools,
    create_kontext_session_state,
)
from kontext.agent.harness import AgentCreationContext
from kontext.agent.tools import (
    ToolRegistry,
    create_tool_registry,
    register_tools_from_callables,
)
from kontext.common.contracts import AgentConfig, ModelRuntime

from .agent_types import AgnoAgentOrTeam
from .models import create_model, resolve_context_window
from .storage import NeutralBackedDb
from .system import AgnoAgenticSystem
from .toolkits import adapt_tools_for_agno

# Agno's default session-summary prompt names the response keys with
# capitalized words ("Summary (str)", "Topics (Optional[List[str]])"), and
# models without native structured outputs echo those exact keys back, which
# fails pydantic validation (``summary Field required``) and logs
# "Failed to parse session summary response" on every summarized session.
# This prompt pins the exact lowercase keys the parser expects.
SESSION_SUMMARY_PROMPT = """\
Analyze the conversation between the user and the assistant, then return a \
JSON object with exactly these keys:
- "summary" (str): A concise summary of the session. Focus on important \
information that would be helpful for future interactions. Do not make \
anything up.
- "topics" (list of str, optional): The topics discussed in the session.

Keep the summary concise and to the point. Only include relevant information.
Return only the JSON object. The keys must be exactly "summary" and "topics" \
- lowercase, with no additional keys.
"""


def _session_summary_manager(config: AgentConfig) -> SessionSummaryManager | None:
    """Provide a summary manager whose prompt survives lenient JSON models."""
    if not config.summary:
        return None
    return SessionSummaryManager(session_summary_prompt=SESSION_SUMMARY_PROMPT)


def _build_compaction(config: AgentConfig, *, model: ModelRuntime) -> Any | None:
    """Translate the neutral compaction policy into Agno's compaction manager.

    The proactive threshold is derived from the curated context window of the
    resolved model; when the window is unknown, overflow recovery is the only
    trigger. Returns ``None`` when compaction is disabled or has no trigger.
    """
    settings = config.compaction
    if not settings.enabled:
        return None

    from agno.compaction import Compaction

    context_window = resolve_context_window(model.binding)
    compact_at_tokens = (
        max(1, int(context_window * settings.trigger_ratio)) if context_window else None
    )
    if compact_at_tokens is None and not settings.recover_on_overflow:
        return None

    return Compaction(
        compact_at_tokens=compact_at_tokens,
        uncompacted_runs=settings.retain_turns,
        on_context_overflow=settings.recover_on_overflow,
    )


def _build_agno_model(
    config: AgentConfig,
    *,
    model: ModelRuntime,
) -> Any:
    """Build the Agno model client from the resolved runtime and behaviour config."""
    return create_model(
        resolved_config=model.binding,
        credentials=model.credentials,
        reasoning_effort=config.reasoning_effort,
    )


def _context_management(config: AgentConfig, *, model: ModelRuntime) -> tuple[Any, bool]:
    """Return (compaction, use_summaries); compaction supersedes rolling summaries."""
    compaction = _build_compaction(config, model=model)
    # Both put a summary of the same history in context; keep only one (agno
    # warns when both are on). Summaries remain the fallback when compaction is off.
    use_summaries = config.summary and compaction is None
    return compaction, use_summaries


def create_agno_agent(
    agent_id: str,
    name: str,
    tools: list[Any],
    instructions: str,
    config: AgentConfig,
    db: BaseDb,
    *,
    model: ModelRuntime,
    session_id: str | None = None,
    user_id: str | None = None,
    description: str | None = None,
    role: str | None = None,
    session_state: dict[str, Any] | None = None,
    add_session_state_to_context: bool = False,
) -> Agent:
    """Create a configured Agno Agent instance."""
    agno_model = _build_agno_model(config, model=model)
    compaction, use_summaries = _context_management(config, model=model)

    return Agent(
        id=agent_id,
        name=name,
        description=description,
        session_id=session_id,
        user_id=user_id,
        model=agno_model,
        tools=adapt_tools_for_agno(tools),
        instructions=instructions,
        markdown=config.markdown,
        tool_call_limit=config.tool_call_limit,
        db=db,
        add_history_to_context=config.add_history_to_context,
        num_history_runs=config.num_history_runs,
        max_tool_calls_from_history=config.max_tool_calls_from_history,
        enable_session_summaries=use_summaries,
        session_summary_manager=_session_summary_manager(config) if use_summaries else None,
        add_session_summary_to_context=use_summaries,
        compaction=compaction,
        compress_tool_results=True,
        telemetry=config.telemetry,
        debug_mode=config.debug_mode,
        role=role,
        session_state=session_state,
        add_session_state_to_context=add_session_state_to_context,
    )


def create_agno_team(
    team_id: str,
    name: str,
    members: list[AgnoAgentOrTeam],
    instructions: str,
    config: AgentConfig,
    db: BaseDb,
    *,
    model: ModelRuntime,
    session_id: str | None = None,
    user_id: str | None = None,
    description: str | None = None,
    stream_member_events: bool = True,
    share_member_context: bool = False,
    add_team_history_to_members: bool = False,
    persist_member_responses: bool = True,
    add_session_state_to_context: bool = True,
    tools: list[Any] | None = None,
    role: str | None = None,
    session_state: dict[str, Any] | None = None,
) -> Team:
    """Create a configured Agno Team instance."""
    agno_model = _build_agno_model(config, model=model)
    compaction, use_summaries = _context_management(config, model=model)

    return Team(
        id=team_id,
        name=name,
        members=members,
        model=agno_model,
        instructions=instructions,
        description=description,
        session_id=session_id,
        user_id=user_id,
        db=db,
        tools=adapt_tools_for_agno(tools) if tools else None,
        # Session state configuration
        session_state=(
            session_state if session_state is not None else create_kontext_session_state()
        ),
        add_session_state_to_context=add_session_state_to_context,
        # Team specific configs
        add_history_to_context=config.add_history_to_context,
        add_team_history_to_members=add_team_history_to_members,
        num_history_runs=config.num_history_runs,
        max_tool_calls_from_history=config.max_tool_calls_from_history,
        enable_session_summaries=use_summaries,
        session_summary_manager=_session_summary_manager(config) if use_summaries else None,
        add_session_summary_to_context=use_summaries,
        compaction=compaction,
        compress_tool_results=True,
        # Member context sharing is opt-in: forwarding prior member
        # interactions into later delegated tasks duplicates context across
        # every delegation. Live member streaming is tracked separately.
        share_member_interactions=share_member_context,
        # Persisted member responses keep member HITL resumes working after
        # API round-trips: Agno otherwise falls back to member_run_id lookups,
        # which are brittle when the paused event surfaced a member run.
        store_member_responses=persist_member_responses,
        stream_member_events=stream_member_events,
        debug_mode=config.debug_mode,
        telemetry=config.telemetry,
        role=role,
    )


def build_agno_tool_registry(spec: AgentSpec) -> ToolRegistry:
    """Build a deterministic Agno tool registry from a spec and its members."""
    registry = create_tool_registry(namespace="agno")
    callables: list[Callable[..., Any]] = []
    for tool in collect_tools([spec]):
        if isinstance(tool, FrameworkToolkit):
            callables.extend(tool.get_tool_callables())
        elif isinstance(tool, Toolkit):
            continue
        else:
            callables.append(tool)
    return register_tools_from_callables(callables, registry=registry)


def _materialize_spec(
    spec: AgentSpec,
    *,
    context: AgentCreationContext,
    project_id: str,
    db: BaseDb,
    allow_member_history: bool = True,
) -> AgnoAgentOrTeam:
    """Materialize a neutral spec (and any members) into Agno Agent/Team objects."""
    effective_config = spec.config or context.config
    if spec.members:
        members = [
            _materialize_spec(
                member,
                context=context,
                project_id=project_id,
                db=db,
                allow_member_history=spec.add_member_history,
            )
            for member in spec.members
        ]
        return create_agno_team(
            team_id=f"{project_id}-{spec.descriptor.id}",
            name=spec.descriptor.name,
            members=members,
            instructions=spec.instructions,
            config=effective_config,
            db=db,
            model=context.model,
            session_id=context.session_id,
            user_id=context.user_id,
            description=spec.descriptor.description,
            stream_member_events=spec.stream_member_events,
            share_member_context=spec.share_member_context,
            # Team history is never copied into member tasks; the coordinator
            # carries only what it puts in the delegation task.
            add_team_history_to_members=False,
            persist_member_responses=spec.persist_member_responses,
            add_session_state_to_context=spec.add_session_state_to_context,
            tools=list(spec.tools) or None,
            role=spec.role,
            session_state=spec.session_state,
        )

    if not allow_member_history and effective_config.add_history_to_context:
        effective_config = effective_config.model_copy(update={"add_history_to_context": False})

    return create_agno_agent(
        agent_id=f"{project_id}-{spec.descriptor.id}",
        name=spec.descriptor.name,
        description=spec.descriptor.description,
        tools=list(spec.tools),
        instructions=spec.instructions,
        config=effective_config,
        db=db,
        model=context.model,
        session_id=context.session_id,
        user_id=context.user_id,
        role=spec.role,
        session_state=spec.session_state,
        add_session_state_to_context=spec.add_session_state_to_context,
    )


def materialize_agno_system(
    spec: AgentSpec,
    context: AgentCreationContext,
) -> BaseAgenticSystem:
    """Materialize a neutral spec into an Agno-backed agentic system.

    The Agno session store is neutral-backed (`NeutralBackedDb` over the
    platform persistence port): no per-project harness-owned file is created.
    """
    runtime_provider = context.runtime_provider
    project_id = context.project.id
    persistence = context.session_persistence
    db = NeutralBackedDb(persistence, label=f"{project_id}-agno")
    agno_agent = _materialize_spec(spec, context=context, project_id=project_id, db=db)
    return AgnoAgenticSystem(
        agno_agent,
        runtime_provider=runtime_provider,
        project_id=project_id,
        tool_registry=build_agno_tool_registry(spec),
        descriptor=spec.descriptor,
        persistence=persistence,
        session_db=db,
    )
