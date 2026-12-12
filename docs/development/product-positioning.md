# Product positioning

Internal reference. This document is deliberately not published to the docs
site; it exists so surface copy, onboarding, and roadmap decisions share one
source of truth.

## Primary persona

**The privacy-first independent analyst or consultant.** They work with
sensitive client or company data, already know SQL, and can use Python when a
question needs it. They want AI help without copying a dataset into another
vendor's workspace, and they need to show where an answer came from.

Secondary audiences: analytics engineers and technical business analysts who
are comfortable with SQL, plus data engineers evaluating an open-source
analytics workspace. Small teams can use Studio individually, but Studio does
not yet offer shared workspaces or collaboration.

Not the audience: non-technical users without a model account, teams that need
shared workspaces and permissions, and organizations looking for a
dashboard-first BI tool.

## Message architecture

- **Category:** a local-first AI analyst for sensitive data.
- **Job:** ask questions of your data and get the SQL, Python, charts, and
  notebooks behind every answer — on your machine, with the model you choose.
- **One-liner:** "Ask your data. Keep the proof."

Do not lead with "conversational analytics workspace". It names the category
but not the job, and it makes the product sound like a chat toy.

## Value propositions

| Proposition | Proof the product can make |
| --- | --- |
| **Local workspace, explicit model data sharing** | The workspace, app, SQL, and Python kernels run on your machine. Cloud models receive the prompt, schema, samples, query-result previews, and tool outputs; a local model keeps processing local. |
| **Inspectable and re-runnable** | Answers carry the SQL or Python that produced them, the source table, the execution run, and a saved result. Saved queries and notebooks can be re-executed. |
| **Your model, your sources** | Ollama and LM Studio locally, or OpenAI, Anthropic, Gemini, Bedrock, and compatible endpoints. DuckDB, SQLite, PostgreSQL, MySQL, and the managed local lakehouse. |

## Message variants for testing

1. **Outcome-led:** "AI analysis for sensitive data. Ask a question, get the
   SQL, chart, or notebook behind the answer."
2. **Job-led:** "Chat with your data. Every answer keeps the proof."

Measure qualified installs and first-artifact completion, not clicks.

## Glossary

Use the left column on first-run and marketing surfaces. The right column stays
available on expert surfaces and inside technical docs.

| Surface term | Replace |
| --- | --- |
| AI model | LLM provider, foundation model |
| Data source | connection, catalog connection (on first-run surfaces) |
| Definition | concept, OKF concept, OKF bundle |
| Suggested definition | agent-drafted concept, proposal |
| Schema | namespace, default namespace |
| Analysis tools | Python runtime, kernel environment |
| Result / output | artifact (in user-facing copy) |
| Step | run sub agent, sub-agent invocation |
| Re-run | re-execute, replay |

Keep product-specific technical terms that signal credibility to this persona:
SQL, DuckDB, Parquet, PostgreSQL, MySQL, Iceberg, notebook, pandas.

## Privacy-claim rules

- Never say "your data never leaves your machine" or "everything runs on your
  machine" when a cloud model provider is configured. The accurate claim is:
  "Your workspace, SQL, and Python execution stay local. The model provider
  receives the prompt and included schema, samples, query results, and tool
  outputs."
- Say "model processing stays on your machine" only when the resolved model
  endpoint is local. An Ollama or LM Studio connection can also point at a
  remote server, so provider type alone does not prove locality.
- Do not promise that model output is deterministic. The conversation is not;
  the saved SQL, code, data, and notebook are.

## Success metrics

Measured locally and through research, not third-party analytics:

- setup completion: model-ready and data-ready workspaces;
- time to first artifact (TTFA), median minutes from first launch;
- first-session artifact rate;
- 7-day return rate;
- model connection success: setups reaching a verified ready state;
- artifact reuse: re-run, export, or open in a notebook.

Any future instrumentation must be local-only, opt-in, off by default, and must
never transmit workspace content.

## Implications

- Python is the escape hatch, not the entry point. It must not gate first run.
- Trust is a feature: evidence, provenance, and re-run belong in the product,
  not only in the docs.
- Breadth is not the differentiator. Depth on the analyst workflow is.
