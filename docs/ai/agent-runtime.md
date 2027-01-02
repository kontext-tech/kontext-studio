# Agent runtime architecture

Kontext's agent runtime is owned in-repo. `kontext-agentic/core` contains the
model loop, agent specs, tool primitives, streaming, client policy, and the
runtime state document; `kontext-llm/model_clients` contains the provider
clients behind the neutral `ModelClientProtocol` port. There is no third-party agent
framework and no adapter-plugin layer.

## Boundary rules

1. **Provider SDKs stay in model clients.** `openai`, `anthropic`,
   `google.genai`, and `boto3` may only be imported under
   `py/kontext-llm/src/kontext/llm/model_clients/` (and its tests). Enforced by
   `test_only_model_clients_import_provider_sdks` and
   `test_only_model_client_tests_import_provider_sdks` in
   `py/kontext-common/tests/test_architecture_boundaries.py`.
2. **The runtime core depends only on shared leaves.** Files under
   `py/kontext-agentic/src/kontext/agentic/core/` may import only the standard
   library, pydantic/docstring-parser, `kontext-schema`, `kontext-common`, and
   sibling core modules — never `kontext-llm`, `kontext-data`, or the
   application layer (blueprints, chat workflows, domain tools). Enforced by
   `test_core_modules_depend_only_on_shared_leaves`.
3. **One agent package.** Blueprints, domain tools, chat workflows, and the
   runtime core all live in `kontext-agentic`, split by module: `core/` vs the
   application layer.

## Layers

```mermaid
flowchart BT
    subgraph leaves["Shared contract leaves"]
        schema["kontext-schema<br/>wire events + tool-result models"]
        common["kontext-common<br/>ModelClientProtocol + SessionPersistenceProtocol ports"]
    end

    subgraph agentic["kontext-agentic"]
        core["core/: AgentSpec, runtime loop, tools, streaming, client policy"]
        app["blueprints · chat workflows · domain tools"]
        app --> core
    end

    subgraph llm["kontext-llm"]
        resolution["provider catalog + resolution"]
        clients["model_clients/: OpenAI-compatible, Anthropic, Gemini, Bedrock"]
        resolution --> clients
    end

    data["kontext-data<br/>agent_run_messages + agent_runtime_states"]
    api["kontext-api / kontext-studio"]

    core --> schema
    core --> common
    clients --> common
    app --> llm
    core -. "ModelClientProtocol port" .-> common
    core -. "SessionPersistenceProtocol port" .-> common
    clients --> providers[("Provider APIs")]
    api --> app
```

## Composition is a field, not a type

`AgentSpec` (`py/kontext-agentic/src/kontext/agentic/core/spec.py`) describes an
agent declaratively and carries its members:

- `members == ()` -> leaf agent
- `members != ()` -> coordinating agent that delegates to its members through
  the runtime's explicit `delegate_task_to_member(member_id, task)` tool

`AgentKind.COORDINATOR` is a blueprint selector only; `AgentRuntime` is the one
runtime type for leaves and coordinators. `kontext-agentic/composition.py` builds
the coordinator `AgentSpec` through `build_coordinator_spec` (whose member
builders remain available per kind), `create_agentic_system` builds the provider
client with `kontext.llm.create_model_client`, and returns an `AgentRuntime`.
Composition also supplies `context_window` (connection override, then curated
catalog lookup) on `AgentCreationContext`; the runtime core never imports
`kontext-llm`.

## Runtime loop

The async-native loop (`core/runtime/`) owns:

- model calls through the `ModelClientProtocol` port (streamed `TextDelta`,
  `ReasoningDelta`, `ToolCallCompleted`, `ModelUsage`, `ModelCompleted`,
  `ModelFailed`);
- tool argument validation (`Missing required arguments ...` becomes a
  structured tool error result), invocation, result parsing, the
  `AgentConfig.tool_call_limit` budget, and repeated-call loop detection
  (warn/nudge at 3 identical calls, stop with `run_error` at 5 before executing
  the repeated call);
- explicit delegation, HITL pauses/resumes, compaction, history windows, and the
  wire conversation snapshot;
- a mutable per-run `session_state` mapping carried on the runtime state
  document and passed to each tool call as a `RuntimeToolContextProtocol`
  (`run_context`); `SharedSessionStore` wraps it for artifact descriptors and
  aliases.

Provider-native continuation data (Anthropic thinking blocks with signatures,
Gemini parts with thought signatures) round-trips in an opaque `provider_state`
blob on the assistant message; the loop persists it without interpreting it.

## Wire event vocabulary

Run events use lower_snake_case values from the `RunEvent` enum in
`ts/schema/src/ai/streaming.ts`:

| Event | Payload |
| --- | --- |
| `content_delta` | text in `content`, reasoning in `reasoning` |
| `tool_call_started` / `tool_call_completed` | `ToolCallStartedEventData` / `ToolCallCompletedEventData` |
| `run_paused` | `RunPausedEventData` (run id + pending external tool calls) |
| `run_usage` / `run_completed` | shared `RunUsageEventData` (per-call deltas vs run totals + context tokens, member attribution, and the authoritative `sessionUsage` snapshot) |
| `session_title_changed` | `SessionTitleChangedEventData` (generated title, title-call usage, and the authoritative `sessionUsage` snapshot) |
| `run_error` | failure details |
| `artifact_changed` | `ArtifactChangedEventData` (derived by the chat workflow from tool results) |

Reasoning streams on `content_delta.reasoning` (no separate reasoning events).

`EventBuffer` (`core/streaming.py`) merges small content chunks at
markdown-safe line boundaries and flushes on text/reasoning switches so event
order is preserved. Client-visibility policy (`core/client_policy.py`) gates
tool-call and reasoning output.

## Session state and persistence

The runtime is stateless compute; all state persists through the
`SessionPersistenceProtocol` port (`kontext-common/protocols/persistence.py`),
implemented by `kontext-data`'s `AgentRunStateDataService`:

| Port method | Table | Shape |
| --- | --- | --- |
| `replace_session_messages` / `list_messages` | `agent_run_messages` | wire `ChatMessage` JSON snapshot |
| `save_runtime_state` / `load_runtime_state` | `agent_runtime_states` | versioned runtime state document |

The state document carries canonical messages (with opaque provider
continuation), pause state (flat agent or delegation checkpoint), delegation
traces, the shared session state (`SharedSessionStore`), usage snapshot, and
compaction/summary state. A checkpoint writes the state document and snapshot
after each completed tool turn (including incrementally updated delegated member
traces); the state document is durable before `run_paused` is yielded, and the
snapshot plus state document are written after every terminal event. Snapshot
writes update only changed message rows. History reads use the wire snapshot
only.

Legacy session-state blobs (the retired `agent_harness_states` table) are not
migrated; the local SQLite migration drops that table and `create_all` creates
`agent_runtime_states`. Deleting a chat session cascades both tables in the
session-delete transaction (`ChatSessionDataService`).

## Model provider clients

`kontext-common/contracts/model_messages.py` defines the neutral request and
stream-event DTOs; `kontext-common/protocols/model_client.py` defines the
`ModelClientProtocol` protocol. `kontext-llm/model_clients/` implements one client per
`adapterType`:

- OpenAI-compatible chat completions (`openai` SDK): `openai_native`,
  `azure_native`, `openai_compatible` (OpenRouter, DeepSeek, Mistral, Ollama,
  LM Studio, custom endpoints), and `ollama_native` (Ollama Cloud `/v1`);
- Anthropic Messages (`anthropic` SDK): thinking blocks, signatures, cache
  usage, native content-block replay in `provider_state`;
- Google GenAI (`google-genai` SDK, extra): Gemini and Vertex AI;
- AWS Bedrock Converse streaming (`boto3`, extra).

Clients normalize finish reasons and usage, classify failures (including a
distinguishable `context_overflow` kind) as a terminal `ModelFailed` event, and
own retries/timeouts (model calls only, never tool execution). Provider SDKs
for Gemini and Bedrock are optional extras on `kontext-llm` (forwarded by
`kontext-studio` extras). Provider configuration is documented in
[Model provider configuration](model-provider-configuration.md).

## Delegation contract

- The coordinator exposes `delegate_task_to_member(member_id, task)`; the
  runtime builds member ids as `<project_id>-<AgentKind>`.
- Member events stream inline while the delegation tool call is open (the UI's
  delegation stack relies on that order); member usage/completion events carry
  `agentId`, `agentName`, and `parentRunId`.
- Members receive the task plus the coordinator's live shared session state
  (`SharedSessionStore`); coordinator history is not copied into the member.
- A member's external-execution pause propagates as one coordinator pause
  carrying the member's pending call; resume continues the member and then the
  coordinator, including across process restarts.
- The persisted snapshot embeds nested member tool calls and usage under the
  delegation call (`parentId` = delegation call id).

## Usage and compaction

Per-model-call `run_usage` events update live totals; `run_completed` carries
the run's aggregated `RunTokenUsage` with `context_tokens` from the last root
model call (input + output). Missing provider usage is omitted. The platform
records session token usage from `run_completed`, falling back to `run_usage`
totals when a run ends without a completion (for example after `run_error`).

`AgentConfig.compaction` (`CompactionSettings` in `kontext-common`) controls
proactive folding at `trigger_ratio` of the effective `contextWindow` (connection
override, then curated catalog, supplied as `AgentCreationContext.context_window`),
keeping `retain_turns` verbatim and summarizing older turns with a one-shot model
call. Occupancy is the provider-reported context token count from the latest root
model call; when the provider reports no usage or the effective window is unknown,
proactive folding is skipped. Provider prompt-overflow failures fold and retry
once when `recover_on_overflow` is enabled. When compaction is disabled,
`AgentConfig.summary` enables rolling summaries. Stored messages are never mutated.

Repeated identical tool calls are tracked per conversation in a sliding window
of the last 10 calls: the 3rd occurrence injects a transient steering notice
into the next request only, and the 5th stops the run with `run_error` without
executing the call.

## Tests

The runtime conformance suite lives in
`py/kontext-agentic/tests/core/runtime/` and drives `AgentRuntime` through a
scripted `ModelClientProtocol` (streaming, tool-call roundtrip, missing arguments,
budget, HITL pause/resume, persistence reflection, delegation, delegation HITL,
restart recovery). Provider clients have translation/fixture tests in
`py/kontext-llm/tests/model_clients/`, and tool schemas have a snapshot test.
