# AI architecture

Kontext's AI features run through an in-repo agent stack. Domain code builds an
`AgentSpec`, the runtime in `kontext-agentic/core` executes it, and every
capability reaches the model as a typed tool. Provider clients sit behind the
neutral `ModelClientProtocol` port; see [Agent runtime architecture](agent-runtime.md).

## Layer map

```mermaid
flowchart LR
    app["app (React)"] --> api["kontext-api"] --> agentic["kontext-agentic"]

    agentic --> core["kontext.agentic.core<br/>runtime loop + specs + tools"]
    agentic --> llm["kontext-llm<br/>provider catalog + model clients"]
    agentic --> query["kontext-query<br/>SQL sessions"]
    query --> engine["kontext-engine"]
    agentic --> catalog["kontext-catalog / okf<br/>catalog + knowledge retrieval"]
    agentic --> file["kontext-file / data<br/>artifacts + run state"]
```

- `kontext-agentic/core` is the runtime core: `AgentSpec`, `AgentKind`,
  `AgentRuntime` (model loop, tool execution, delegation, compaction, HITL
  pause/resume), tool metadata/streaming primitives, and client policy. It
  imports only `kontext-common`, `kontext-schema`, and shared dependencies —
  never `kontext-llm`, `kontext-data`, or the application layer.
- `kontext-agentic` is the application layer around that core: blueprints,
  domain tools, chat handling (sessions, streaming, Python execution), and
  `create_agentic_system`.
- `kontext-llm` owns provider metadata, selection resolution, and the provider
  `ModelClientProtocol` implementations (`kontext.llm.model_clients`). The runtime
  receives a `ModelRuntime` binding plus run-scoped credentials; it never reads
  the process-global credential store.
- `kontext-schema` owns the wire contracts, including run events and
  tool-result schemas shared with the TypeScript client.
- `kontext-common` owns the cross-package ports and DTOs: `ModelClientProtocol`,
  `SessionPersistenceProtocol`, and their request/state types.

Boundaries are enforced by
`py/kontext-common/tests/test_architecture_boundaries.py` (provider SDKs only in
`kontext-llm/model_clients`; runtime core only on shared leaves).

## Coordinator composition

The coordinator blueprint composes four specialist blueprints: SQL, Chart,
Notebook, and Python. `AgentKind.COORDINATOR` is a blueprint selector, not a
runtime type; a spec with `members` is executed by the same `AgentRuntime` with
an explicit `delegate_task_to_member(member_id, task)` tool that runs each
member inside the coordinator's run. Members share session state, so table and
artifact handles written by one specialist are visible to the others. Member
activity streams live, per-model-call `run_usage` events update token totals as
the run progresses, a member's external-execution pause propagates through the
delegation call, and the persisted snapshot embeds nested member tool calls and
usage under the delegation call.

Ownership is by artifact, not by language:

- **SQL Agent** discovers catalog metadata, writes and executes read-only SQL,
  and returns reusable `data_table_id` handles and previews.
- **Chart Agent** turns an existing data table into a chart artifact. It does
  not aggregate; grouped requests are routed through SQL first.
- **Notebook Agent** owns a notebook end to end, including the Python blocks it
  creates, edits, and executes. A notebook has one writer.
- **Python Agent** owns standalone, session-scoped analysis and does not mutate
  notebooks.
- **Coordinator** routes work, enforces ownership, verifies that required
  execution happened, and synthesizes the response.

Blueprints live in
`py/kontext-agentic/src/kontext/agentic/blueprints/`. They contain instructions
and tool composition only.

## Tools

Tools are typed methods on toolkit classes in
`py/kontext-agentic/src/kontext/agentic/tools/`:

| Toolkit | Responsibility |
| --- | --- |
| `ProjectTools` | Project overview and attached-data mapping |
| `CatalogTools` | Schema discovery and catalog search |
| `SqlTools` | Query execution, sampling, and result previews |
| `ChartTools` | Standalone chart creation, update, and import |
| `NotebookTools` | Block mutation, data tables, embedded charts, notebook persistence |
| `NotebookPythonTools` | Execution and persistence of notebook Python blocks |
| `PythonTools` | Standalone managed Python execution |
| `KnowledgeTools` | OKF concept search and concept saving |

Tool results cross the HTTP boundary, so their shapes are defined once in
`ts/schema/src/ai/tool-results.ts` and generated into Pydantic models.
`ToolResultParser` in `kontext.agentic.core.tools` validates payloads against the
registered result type. See [Tool result schemas](tool-results-schema.md).

## Request flow

1. The app sends a prompt with project, attachment, and chat context to
   `kontext-api`; the chat context includes the lakehouse and every enabled data
   source with its catalog alias.
2. `kontext-agentic` (chat workflows) creates or continues the session and calls
   `create_agentic_system`, which builds the coordinator `AgentSpec` and an
   `AgentRuntime` with a provider `ModelClientProtocol`.
3. The runtime executes the spec with the resolved model runtime, tools, and
   platform-owned run-state store.
4. The agent calls tools. SQL goes through the `kontext-query` port to the
   active engine; artifacts persist through the owning domain service.
5. The runtime streams neutral `SimpleRunEvent`s to the API, which forwards
   them over SSE. Per-model-call `run_usage` events update token totals live
   while the run streams; root and sub-agent completions carry neutral
   `RunTokenUsage` (with sub-agent attribution) that reconciles the final
   totals. A client-side tool pauses the run and resumes it when the result
   returns.
6. `SessionPersistenceProtocol` stores the platform-facing `ChatMessage` snapshot and
   the runtime state document (messages, pause state, delegation traces, shared
   session state, usage, compaction). Post-run usage is accumulated from the
   neutral completion events and persisted to the chat session, including
   latest-turn and context figures. The runtime owns neither database nor
   deletion.

## Notebook generation

A notebook request becomes a durable artifact rather than a chat-only answer:

1. The coordinator gathers project context and routes to the Notebook Agent,
   with SQL or Chart help when the request needs data or visuals.
2. SQL produces reusable data handles; the Notebook Agent assembles markdown,
   data-table, SQL, chart, and Python blocks.
3. The Notebook Agent executes the Python blocks it creates and verifies the
   result before presenting the `notebook_id`.

Notebooks are persisted through `kontext-file`; the document model is described
in [Notebook system](../notebook/notebook-system.md).

## SQL validation

Agents can validate SQL before touching data. A shadow session is a normal
`DuckDBQueryEngine` session with `SessionConfig(shadow=True)`, which validates
against the project's catalog views without setting up storage access:

```python
import asyncio

from kontext.engine.session.duckdb import DuckDBQueryEngine, SessionConfig


async def validate() -> None:
    engine = DuckDBQueryEngine(SessionConfig(project_id="your-project-id", shadow=True))
    await engine.create_session()
    is_valid, error = await engine.validate_sql("SELECT * FROM lakehouse.bronze.dataset1")
    print(is_valid, error)
    engine.close_session()


asyncio.run(validate())
```

A shadow session attaches the same catalog views as a live session but skips
session registration, storage access, and catalog-revision stamping. Validation
catches syntax, missing-table, missing-column, and cross-source join errors
without executing the query. The same session API serves live execution.

## Related documentation

- [Agent runtime architecture](agent-runtime.md) — the runtime
  boundary, streaming contract, and storage rules.
- [Model provider configuration](model-provider-configuration.md) — how users
  configure providers and how a selection becomes a model binding.
- [Tool result schemas](tool-results-schema.md) — transport and domain layers
  for tool results.
- [Notebook system](../notebook/notebook-system.md) — the block document model
  and host integration.
- [Python package boundaries](../development/python-package-boundaries.md) —
  the enforced import graph across these packages.
