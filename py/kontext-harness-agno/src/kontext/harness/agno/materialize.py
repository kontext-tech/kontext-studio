"""Agno materialization: neutral `AgentSpec` -> Agno `Agent`.

Modules in this package are the only runtime modules allowed to import Agno.
A leaf spec becomes one Agent; a coordinating spec becomes an Agent whose tools
include an explicit delegation tool that runs each member Agent.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from agno.agent import Agent
from agno.db.base import BaseDb
from agno.session import SessionSummaryManager
from agno.tools import Toolkit
from kontext.agent import (
    AgentSpec,
    BaseAgenticSystem,
    FrameworkToolkit,
    collect_tools,
)
from kontext.agent.harness import AgentCreationContext
from kontext.agent.tools import (
    ToolRegistry,
    create_tool_registry,
    register_tools_from_callables,
)
from kontext.common.contracts import AgentConfig, ModelRuntime

from .delegation import DelegationMember, DelegationRuntime, build_delegation_tool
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


def _materialize_leaf_agent(
    spec: AgentSpec,
    *,
    context: AgentCreationContext,
    project_id: str,
    db: BaseDb,
    session_id: str | None,
    allow_history: bool = True,
) -> Agent:
    """Materialize one leaf spec as a configured Agno Agent."""
    effective_config = spec.config or context.config
    if not allow_history and effective_config.add_history_to_context:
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
        session_id=session_id,
        user_id=context.user_id,
        role=spec.role,
        session_state=spec.session_state,
        add_session_state_to_context=spec.add_session_state_to_context,
    )


def _materialize_explicit_coordinator(
    spec: AgentSpec,
    *,
    context: AgentCreationContext,
    project_id: str,
    db: BaseDb,
    tool_registry: ToolRegistry,
) -> tuple[Agent, DelegationRuntime]:
    """Materialize a coordinating spec as an Agent with explicit delegation tools."""
    delegation = spec.delegation
    allow_member_history = delegation.member_history == "session"
    members = [
        DelegationMember(
            member_id=f"{project_id}-{member_spec.descriptor.id}",
            name=member_spec.descriptor.name,
            description=member_spec.descriptor.description,
            agent=_materialize_leaf_agent(
                member_spec,
                context=context,
                project_id=project_id,
                db=db,
                session_id=None,
                allow_history=allow_member_history,
            ),
        )
        for member_spec in spec.members
    ]
    runtime = DelegationRuntime(
        members=members,
        db=db if isinstance(db, NeutralBackedDb) else None,
        tool_registry=tool_registry,
        stream_member_events=delegation.stream_member_events,
        share_session_state=delegation.share_session_state,
        persist_traces=delegation.persist_traces,
        member_history=delegation.member_history,
    )
    delegation_tool = build_delegation_tool(runtime)
    effective_config = spec.config or context.config
    session_state = spec.session_state
    if session_state is None and delegation.share_session_state:
        session_state = {}
    coordinator = create_agno_agent(
        agent_id=f"{project_id}-{spec.descriptor.id}",
        name=spec.descriptor.name,
        description=spec.descriptor.description,
        tools=[*spec.tools, delegation_tool],
        instructions=spec.instructions,
        config=effective_config,
        db=db,
        model=context.model,
        session_id=context.session_id,
        user_id=context.user_id,
        role=spec.role,
        session_state=session_state,
        add_session_state_to_context=spec.add_session_state_to_context,
    )
    return coordinator, runtime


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
    tool_registry = build_agno_tool_registry(spec)
    delegation: DelegationRuntime | None = None
    if spec.members:
        agno_agent, delegation = _materialize_explicit_coordinator(
            spec,
            context=context,
            project_id=project_id,
            db=db,
            tool_registry=tool_registry,
        )
    else:
        agno_agent = _materialize_leaf_agent(
            spec,
            context=context,
            project_id=project_id,
            db=db,
            session_id=context.session_id,
        )
    return AgnoAgenticSystem(
        agno_agent,
        runtime_provider=runtime_provider,
        project_id=project_id,
        tool_registry=tool_registry,
        descriptor=spec.descriptor,
        persistence=persistence,
        session_db=db,
        delegation=delegation,
    )
