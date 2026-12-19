# Python execution decision record

Internal reference. Records why Kontext Studio owns a small Python execution
stack instead of embedding Jupyter, and what scope that stack is allowed to
grow into.

## Context

Notebook cells and the Python specialist agent execute code that a model wrote.
That code needs a pinned environment, bounded resources, a way to call back into
the platform (SQL, table materialization), and a namespace that persists across
cells. The desktop app must bundle the whole stack for macOS arm64 and Windows
x64.

## Decision

Keep the bespoke kernel and the managed virtualenv, and keep the kernel scope
capped.

- The kernel is a small stdlib-only child process with a newline-framed JSON
  protocol over four loopback sockets, modelled on the Jupyter connection-file
  shape but without ZeroMQ. See `py/kontext-kernel`.
- Code runs in a per-profile managed virtualenv built from a pinned, offline
  wheelhouse. See `py/kontext-runtime/src/kontext/runtime/python_environment.py`.
- Submitted code is validated against an import whitelist and a blacklist
  before execution. See `py/kontext-common/src/kontext/common/python_execution/policy.py`.
- Two lifetimes share one core: a fresh one-shot kernel for a single request,
  and a long-lived session kernel keyed by chat, query, or notebook id.
- Named sessions use the session kernel. Every other run uses the one-shot
  backend; a run must not be routed through a throwaway session.

## Alternatives considered

**ipykernel + jupyter_client.** Mature, familiar, and well tested. Rejected for
this program because it adds `pyzmq`, a native dependency to bundle per
platform; it still requires a custom comm layer for the typed notebook blocks,
the host bridge, and the import policy; and it assumes a trusted user rather
than model-written code. It is a reasonable future migration only if the
bespoke protocol becomes a recurring source of bugs.

**Subprocess per execution with stdin/stdout JSON.** Simpler than sockets, but
interrupt, streaming output, and display messages end up rebuilding the same
protocol. The current harness already implements them and has tests.

**Embedding a full Jupyter server.** Adds a second HTTP surface, authentication,
and extension points for behavior the product already owns. Rejected.

## Consequences and budget

- The subsystem is roughly 4.9k lines. Treat that as the ceiling, not a
  starting point: no new MIME types, execution backends, or protocol channels
  in this program without retiring something else.
- Session kernels fix their resource limits at creation. They carry a default
  memory cap and file-size cap, but no cumulative CPU cap, because one process
  serves every cell; per-cell wall timeouts plus interrupt escalation bound
  runaway cells instead. One-shot kernels apply the per-request memory, CPU,
  and workspace limits.
- Add a golden-cell parity test that runs the same cells through both runners
  and compares outputs, imports, and error shape.
- The default package set stays small: `numpy`, `pandas`, `pyarrow`, `duckdb`,
  `pytz`, `matplotlib`. Statistical packages (`scipy`, `statsmodels`, `patsy`)
  and `scikit-learn` are opt-in installs through the existing
  `/host/account/python-environment/install` endpoint.
- Do not move kernel ownership into the API process. The worker supervisor owns
  session kernels; the API never holds one.
