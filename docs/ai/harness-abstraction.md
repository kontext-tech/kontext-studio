# Agent runtime architecture

Kontext's agent runtime is owned in-repo. `kontext-agentic/core` contains the
model loop, agent specs, tool primitives, streaming, client policy, and the
runtime state document; `kontext-llm/model_clients` contains the provider
clients behind the neutral `ModelClient` port. There is no third-party agent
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
        common["kontext-common<br/>ModelClient + SessionPersistence ports"]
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
    core -. "ModelClient port" .-> common
    core -. "SessionPersistence port" .-> common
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
runtime type for leaves and coordinators. `kontext-agentic/adapters.py` maps
each `AgentKind` to a blueprint builder in a static dictionary, and
`create_agentic_system` resolves blueprint -> `AgentSpec`, builds the provider
client with `kontext.llm.create_model_client`, and returns an `AgentRuntime`.
Composition also supplies `context_window` (curated catalog lookup) on
`AgentCreationContext`; the runtime core never imports `kontext-llm`.

## Runtime loop

The async-native loop (`core/runtime/`) owns:

- model calls through the `ModelClient` port (streamed `TextDelta`,
  `ReasoningDelta`, `ToolCallCompleted`, `ModelUsage`, `ModelCompleted`,
  `ModelFailed`);
- tool argument validation (`Missing required arguments ...` becomes a
  structured tool error result), invocation, result parsing, and the
  `AgentConfig.tool_call_limit` budget;
- explicit delegation, HITL pauses/resumes, compaction, history windows, and the
  wire conversation snapshot;
- a fresh `ToolExecutionContext`/sidecar per streaming turn, installed via
  `agent_context_scope` so tools resolve the sidecar and session state through
  contextvars.

Provider-native continuation data (Anthropic thinking blocks with signatures,
Gemini parts with thought signatures) round-trips in an opaque `provider_state`
blob on the assistant message; the loop persists it without interpreting it.

## Wire event vocabulary

Run events use lower_snake_case values from the `RunEvent` enum in
`ts/schema/src/ai/streaming.ts`:

| Event | Payload |
| --- | --- |
| `run_started` | `RunStartedEventData` (model metadata) |
| `content_delta` | `ContentDeltaEventData`; text in `content`, reasoning in `reasoning` |
| `tool_call_started` / `tool_call_completed` | `ToolCallStartedEventData` / `ToolCallCompletedEventData` |
| `run_paused` | `RunPausedEventData` (run id + pending external tool calls) |
| `run_usage` | `RunUsageEventData` (per model call, with member attribution) |
| `run_completed` | `RunCompletedEventData` (run usage + context tokens + member attribution) |
| `run_error` / `run_cancelled` | failure details |
| `artifact_changed` | `ArtifactChangedEventData` (derived by `chat_handler` from tool results) |

Reasoning streams on `content_delta.reasoning` (no separate reasoning events).
Persisted execution-run logs from before this vocabulary are parsed through
`kontext.schema.parse_run_event_json`, which maps legacy PascalCase names and
returns `None` for retired event types.

`EventBuffer` and `BoundedEventQueue` (`core/streaming.py`) merge small content
chunks at markdown-safe line boundaries and bound memory for abandoned
consumers without evicting pause/error events. Client-visibility policy
(`core/client_policy.py`) gates tool-call and reasoning output.

## Session state and persistence

The runtime is stateless compute; all state persists through the
`SessionPersistence` port (`kontext-common/protocols/persistence.py`),
implemented by `kontext-data`'s `AgentRunStateDataService`:

| Port method | Table | Shape |
| --- | --- | --- |
| `replace_session_messages` / `list_messages` | `agent_run_messages` | wire `ChatMessage` JSON snapshot |
| `save_runtime_state` / `load_runtime_state` | `agent_runtime_states` | versioned runtime state document |

The state document carries canonical messages (with opaque provider
continuation), pause state (flat agent or delegation checkpoint), delegation
traces, the shared session state (`SharedSessionStore`), usage snapshot, and
compaction/summary state. Writes follow the persist-before-surface rule: the
state document is durable before `run_paused` is yielded, and the snapshot plus
state document are written after every terminal event (including paused partial
conversations). History reads use the wire snapshot only.

Old Agno session blobs (`agent_harness_states`) are not migrated; the local
SQLite migration drops that table and `create_all` creates
`agent_runtime_states`. Deleting a chat session cascades both tables in the
session-delete transaction (`ChatSessionDataService`).

## Model provider clients

`kontext-common/contracts/model_client.py` defines the neutral request and
stream-event DTOs; `kontext-common/protocols/model_client.py` defines the
`ModelClient` protocol. `kontext-llm/model_clients/` implements one client per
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
records session token usage from these completion events.

`AgentConfig.compaction` (`CompactionSettings` in `kontext-common`) controls
proactive folding at `trigger_ratio` of the curated `contextWindow` (supplied
as `AgentCreationContext.context_window`), keeping `retain_turns` verbatim and
summarizing older turns with a one-shot model call; overflow failures fold and
retry once when `recover_on_overflow` is enabled. When compaction is disabled,
`AgentConfig.summary` enables rolling summaries. Stored messages are never
mutated.

## Tests

The runtime conformance suite lives in
`py/kontext-agentic/tests/core/runtime/` and drives `AgentRuntime` through a
scripted `ModelClient` (streaming, tool-call roundtrip, missing arguments,
budget, HITL pause/resume, persistence reflection, delegation, delegation HITL,
restart recovery). Provider clients have translation/fixture tests in
`py/kontext-llm/tests/model_clients/`, and tool schemas have a snapshot test.
