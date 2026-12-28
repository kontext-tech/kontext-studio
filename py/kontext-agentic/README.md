# Kontext Agentic

Agent runtime and application layer for Kontext: the in-repo runtime loop,
agent blueprints, domain tools, and chat workflows.

## Package layout

- `kontext.agentic.core` — runtime core: `AgentSpec`/`AgentKind`, `AgentRuntime`
  (model loop, tool execution, delegation, compaction, HITL pause/resume),
  runtime state document, tool metadata/result parsing/schema rendering,
  toolkits, execution context and tool-result sidecar, shared session store,
  client visibility policy, streaming primitives
- `kontext.agentic.blueprints` — domain blueprint builders (SQL, chart,
  notebook, Python, coordinator)
- `kontext.agentic.tools` — Kontext data/artifact tools built on the core tool
  contracts
- `kontext.agentic.chat` — chat-session orchestration, streaming, and Python
  execution
- `kontext.agentic.chat_handler` / `kontext.agentic.chat_context` — chat
  workflow functions and agent-creation context assembly
- `kontext.agentic.adapters` — static `AgentKind -> blueprint` map and
  `create_agentic_system`
- `kontext.agentic.utils` — configuration and small AI-specific helpers

## Dependencies and boundaries

`kontext-agentic` depends on the shared leaves (`kontext-common`,
`kontext-schema`) and the domain packages it composes. The runtime core
(`kontext.agentic.core`) may import only the standard library,
pydantic/docstring-parser, `kontext-common`, `kontext-schema`, and sibling core
modules — never `kontext-llm`, `kontext-data`, or the application layer.
Provider model clients live in `kontext-llm` (`kontext.llm.model_clients`) behind
the `ModelClient` port in `kontext-common` and are the only code importing
provider SDKs. Both rules are enforced by
`py/kontext-common/tests/test_architecture_boundaries.py`.

## Agent runtime configuration

Use `AgentConfigBuilder` for runtime defaults:

```python
from kontext.agentic import AgentConfigBuilder

config = AgentConfigBuilder.from_runtime_provider(
    runtime_provider=runtime_provider,
    task_profile="chat_planning",
    reasoning_effort="high",  # optional; a persisted selection still wins
)
```

`AgentConfig` is behaviour-only. Model identity lives in a `ModelRuntime`
(`ResolvedModelConfig` binding + run credentials) resolved by composition and
carried on `AgentCreationContext.model`; `create_agentic_system` builds the
provider client with `kontext.llm.create_model_client`. Provider metadata and
resolution live in `kontext-llm`.

See `docs/ai/harness-abstraction.md` for the runtime architecture, wire event
vocabulary, delegation contract, and persistence rules.

## Development

```bash
uv sync --group dev
uv run pytest
```
