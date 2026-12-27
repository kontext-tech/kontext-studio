# Agent Harness Abstraction

Kontext's agent runtime is built on an abstraction layer so the AI framework
("harness") is a swappable implementation detail. Agno is the current default.
The seam is proven by the fact that no neutral package imports a harness SDK, so
a future adapter (e.g. Google ADK) can be added without touching domain code.

## The one rule

Only an adapter directory may import a harness SDK. Today that is:

- `py/kontext-harness-agno/src/kontext/harness/agno/` (Agno)

Every other package talks to the neutral contracts in `kontext-agent` and the
neutral wire schema in `kontext-schema`. This is enforced by
`py/kontext-common/tests/test_architecture_boundaries.py`
(`test_only_the_harness_adapter_imports_a_harness_sdk`).

## Layers

```mermaid
flowchart BT
    subgraph neutral["Neutral packages — no harness imports"]
        agentic["kontext-agentic<br/>blueprints + domain tools"]
        llm["kontext-llm<br/>model catalog + resolution"]
        agent["kontext-agent<br/>core contracts + harness SPI"]
        schema["kontext-schema<br/>neutral wire events"]
    end

    subgraph harness["Harness adapter"]
        agno["kontext-harness-agno<br/>Agno adapter: spec → Agent + delegation tools"]
    end

    runtime["kontext-runtime / entry points<br/>select the default harness"]

    agentic --> agent
    agentic --> llm
    agent --> schema
    agno --> agent
    runtime --> agno
```

## Composition is a field, not a type

`AgentSpec` (`py/kontext-agent/src/kontext/agent/spec.py`) describes an agent
declaratively and carries its members:

- `members == ()` -> leaf agent
- `members != ()` -> coordinating agent that delegates to its members according
  to its `DelegationPolicy`

There is no neutral "team" type. `AgentKind.COORDINATOR` is a *blueprint
selector* only; it does not imply a distinct runtime type. The Agno adapter
materializes the coordinator as a plain `Agent` whose tools include an explicit
delegation tool that runs each member `Agent`; another harness (e.g. Google ADK)
can map the same policy to its own sub-agent mechanism.

## Registries

Two registries, deliberately in different packages:

- **Harnesses** (`kontext.agent.harness`): `AgentFrameworkAdapter` implementations
  materialize an `AgentSpec` into a `BaseAgenticSystem`. They register through
  the `kontext.agent_harnesses` entry-point group. This is the plugin boundary:
  an adapter imports `kontext-agent`, never `kontext-agentic`.
- **Blueprints** (`py/kontext-agentic/src/kontext/agentic/adapters.py`):
  `AgentKind -> Callable[[AgentCreationContext], AgentSpec]`, registered in
  `py/kontext-agentic/src/kontext/agentic/blueprints/`. This is application
  policy (instructions and tools), so it stays in the application layer.

`create_agentic_system` (application layer) resolves harness -> blueprint ->
spec -> materialize. Swapping harnesses therefore changes no blueprint, tool,
chat, execution, or API code.

## Selecting a harness

- `KONTEXT_AGENT_FRAMEWORK` names the default harness (`agno`).
- Out-of-repo harness distributions register through the
  `kontext.agent_harnesses` entry-point group.
- Composition roots call `seed_harness_logger_env()` before
  `configure_structured_logging()` so harness-owned loggers (e.g. `agno`) are
  normalized without hardcoding a framework in `kontext-common`.

## Composition contract (coordinator & members)

`AgentSpec` intents must produce the same *observable* behavior regardless of
the harness's internal primitive (delegation tools, sub-agent hierarchies, or
plain loops):

- **`members == ()`** — leaf agent. **`members != ()`** — coordinating agent
  exposing a delegation tool `delegate_task_to_member(member_id, task)`
  (display metadata is pre-registered in the `ToolRegistry`).
- **`delegation.stream_member_events=True`** — member tool calls and text reach
  the client stream inline (in run order); the coordinator's UI shows member
  activity as it happens. This is a presentation intent only.
- **`delegation.member_history="none"`** — every delegation starts from the task
  plus shared session state. `"session"` gives a member its own prior messages
  for the session. Coordinator history is never implicitly copied into member
  tasks; the coordinator carries what it puts in the delegation.
- **`delegation.persist_traces=True`** — the persisted wire snapshot contains
  the coordinator's delegation call, the member's final output (the delegation
  tool result), and the nested member tool calls and usage under the delegation
  segment (`parentId` = delegation tool call id).
- **`delegation.share_session_state=True`** / **`session_state`
  (`SharedSessionStore`)** — the same mutable store is observable across the
  coordinator and all members within a session: artifacts and aliases written
  by a member are visible to the coordinator's subsequent tool calls.

External-execution pauses raised inside a member run propagate through the
delegation call: the paused wire event carries the member's pending external
tool call (with its own `toolCallId`), and resuming with the client result
continues the member and then the coordinator.

Harnesses realize these intents however they like; conformance scenarios pin
the observable outcomes above (see `assert_coordinator_delegation_contract` and
`assert_coordinator_delegation_hitl_contract`: delegation on the wire, real
member tool execution and live visibility, cross-member shared state, member
output in history, delegated pause/resume).

## Streaming contract

Adapters stream `SimpleRunEvent`s to the client with neutral, adapter-shared
primitives:

- `EventBuffer` (`kontext.agent.streaming`) merges small content chunks
  (markdown-table-safe line-boundary flushes) before they reach the client.
- `BoundedEventQueue` (`kontext.agent.streaming`) bounds memory for abandoned
  consumers, appends the end-of-stream sentinel last so it is never evicted,
  and never evicts critical events (a pause or an error) — a pause can never
  be lost behind a burst of stream events. Overflow is reported once per
  drain.
- Adapters are expected to produce events asynchronously (thread-offloaded
  producers bridge via `call_soon_threadsafe` into `offer`); the consumer-side
  policy is identical for every harness.
- Tool-call and reasoning event visibility is additionally governed by the
  client-policy layer (`kontext.agent.client_policy`).

## Session usage and history capabilities

Live runs report neutral `RunTokenUsage` on the `RunCompleted` event. The
platform treats those completion events as the source of truth for session
totals rather than reading harness session metrics. The coordinator completion
carries `contextTokens` for the latest model call; sub-agent completions carry
`agentId`, `agentName`, and `parentRunId` so the client attaches their usage
to the open delegation step while session totals include every agent and call.

Two optional, runtime-checkable capabilities let application code recover
detail from the opaque harness state without interpreting it:

- `SessionUsageExtractor.extract_session_usage(state_json)` returns a
  `SessionUsageSnapshot` (`last_turn_input_tokens`, `last_turn_output_tokens`,
  `context_tokens`) for sessions recorded before usage fields were stored.
- `SessionHistoryEnricher.enrich_session_messages(state_json, messages)`
  returns an enriched wire history snapshot (or `None` when unchanged), used to
  restore sub-agent nested tool calls and per-call usage for sessions recorded
  before traces were written into the wire snapshot (the legacy Agno `Team`
  blob format). New snapshots carry the nested traces directly.

Adapters that do not implement either capability still stream and persist
history; the platform simply has fewer recovered details. The platform calls
both through the active adapter (never through a harness SDK) and persists
enriched history back to `agent_run_messages`.

## Context compaction

`AgentConfig.compaction` (`CompactionSettings` in `kontext-common`) is the
harness-neutral policy: `enabled` (default true), proactive `trigger_ratio`
(default 0.8), `retain_turns` (default 3), and `recover_on_overflow` (default
true). Harnesses that support compaction summarize older turns in the replayed
context when the model approaches its context window, leave the stored
conversation untouched, and prefer compaction over rolling session summaries
(`AgentConfig.summary`) so the context carries one summary. Harnesses without
compaction ignore the settings.

The Agno adapter derives the proactive threshold from the curated
`contextWindow` of the resolved model and relies on overflow recovery when the
window is unknown. Compaction records are harness-internal and live in the
opaque session blob (a sidecar in `NeutralBackedDb`), not in platform tables.

## Adding a harness

1. Create `<package-or-dir>/` that imports the harness SDK.
2. Implement `kontext.agent.harness.AgentFrameworkAdapter` (`name`, `loggers()`,
   `create_agentic_system(spec, context)`), mapping `spec.members` to the
   harness's composition primitive and emitting `SimpleRunEvent`s. Read the
   run-state store from `context.session_persistence` and build the model from
   `context.model.binding` + `context.model.credentials`; never read
   `MODEL_PROVIDER` or the process-global credential store, and do not import
   `kontext-data` or `kontext-agentic`. Implement the optional
   `SessionUsageExtractor` and `SessionHistoryEnricher` capabilities when the
   harness can recover usage or nested sub-agent traces from its state blob.
3. Register it via the `kontext.agent_harnesses` entry-point group (also used
   by the in-repo Agno adapter; no in-repo code hardcodes adapters).
4. Add the adapter directory to `_HARNESS_ADAPTER_DIRS` in the boundary test.
5. No changes to blueprints, tools, chat, execution, or API.

## Storage: adapters never own a database

The harness is stateless compute. All run state persists through the neutral
`SessionPersistence` port (`kontext.agent.persistence`), implemented by
platform storage (`kontext-data`, project-scoped tables):

| Port method | Table | Shape |
| --- | --- | --- |
| `replace_session_messages` / `list_messages` | `agent_run_messages` | wire `ChatMessage` JSON |
| `save_harness_state` / `load_harness_state` | `agent_harness_states` | opaque per-session harness blob |

Two payload shapes on purpose: **wire shape** (schema-stable across harness
swaps; serves the platform-facing read — UI history) and the
**harness-internal blob** (what the harness needs to run its own mechanics;
opaque to the platform). Agno mechanics — history windows, summaries, metrics,
pause-state rehydration — read the blob through `NeutralBackedDb`
(`py/kontext-harness-agno`), an `InMemoryDb` subclass that is write-through
(ordered, so a slow write can never overwrite a newer snapshot) and hydrates
on preload. The per-project harness-owned file (Agno SQLite) is retired;
nothing creates a database file for the agent.

Deleting a chat session cascades both tables in the session-delete
transaction (`ChatSessionDataService`), so history can never be resurrected
for a deleted chat. The harness facade deliberately does not own deletion: a
harness-side delete must never wipe platform history.

History reads are platform-owned end to end: `ChatHandler.load_session_messages`
reads `list_messages` without materializing an agent tree or loading
credentials. When the active adapter implements `SessionHistoryEnricher`, the
loaded snapshot is enriched from the opaque harness blob (restoring sub-agent
detail for older Team-era snapshots) and persisted back; the platform never
parses the blob itself. Paused turns snapshot their partial conversation
post-stream (`include_paused`), so a mid-pause history reload still returns the
run's messages. There is no harness-side fallback path and no second read
surface.

Explicit delegation keeps delegated member runs as child sessions inside the
coordinator's opaque blob (`__member_sessions__`), and the nested wire traces in
a sidecar list (`__delegation_traces__`). The member session exists only while a
delegation is in flight (needed for pause/resume) and is dropped once the
member completes; traces are written into the wire snapshot when the turn is
snapshotted.

Loop-safety rules the facade guarantees (see `storage.py`):

- `preload(session_id)` runs before each streaming turn → agno's sync db
  reads on the event loop serve warm memory and never block;
- sync reads on worker threads (`asyncio.to_thread`) load durably from the
  port via `asyncio.run`;
- writes are write-through; on the event loop the port write is scheduled
  (write-behind, non-blocking) — the pause seam additionally awaits
  `persist_now` so the persist-before-surface rule covers the harness blob.
- cold sync reads on the event loop (metrics-only callers) degrade to
  in-memory state; they never block and never write.

## What stayed neutral

- `kontext-llm` no longer depends on `agno`; provider resolution lives in
  `kontext.llm.provider_resolution` and model construction moved into the adapter
  (`kontext/harness/agno/models.py`). Provider/user configuration is documented in
  [Model Provider Configuration](model-provider-configuration.md).
- `BaseAgenticSystem` dropped the Agno-isms `arun` and `aprint_response`.
- `kontext-job` resolves the recorded engine name from
  `KONTEXT_AGENT_FRAMEWORK` rather than a hardcoded `"agno"`.
