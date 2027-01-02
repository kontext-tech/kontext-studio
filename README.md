<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="app/public/resources/logo-dark.svg">
    <img src="app/public/resources/logo-small.svg" alt="Kontext Studio logo" width="72" height="72">
  </picture>
</p>

<h1 align="center">Kontext Studio</h1>

**Kontext Studio is an open-source, local-first AI analyst that keeps data under your control.**
Ask questions of your data — on your machine, with the model you choose — and
get the SQL, Python, charts, and notebooks behind every answer, ready to
inspect and re-run.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<p align="center">
  <a href="https://docs.kontext.tech/user-guide/">
    <img src=".github/assets/chat-notebook-demo.gif" alt="A chat answer beside the SQL, chart, and Python notebook it produced" width="900">
  </a>
</p>

<p align="center"><sub>Ask a question. Keep the proof: the SQL, chart, Python code, or reproducible notebook behind the answer. The demo runs on the bundled Synthetic Banking Test Dataset.</sub></p>

## Core features

- **Open source, local-first** — the app, API, job worker, SQL, and Python
  kernels run on your machine, and workspace data stays in your local workspace.
- **Local models for private data** — connect Ollama or LM Studio to keep
  prompts and included data on your machine; data is not sent to a model
  provider or used for training. Cloud providers are optional and receive the
  prompt and included data under their terms.
- **Inspect and re-run** — a coordinator routes work to SQL, chart, notebook,
  and Python specialists, and every tool call stays visible. Answers keep their
  SQL, Python, chart configuration, and saved results; re-run saved work locally
  without new model calls or tokens.
- **Curated knowledge graph (OKF)** — define metrics, entities, joins, and
  golden queries as linked concepts in the Open Knowledge Format (OKF), the open
  specification introduced by Google. Agents use verified, fresh concepts only.
- **Your sources** — a managed local lakehouse plus DuckDB, SQLite, PostgreSQL,
  and MySQL connections over data you already have.

## Install

### Desktop app

Download the latest installer from
[GitHub Releases](https://github.com/kontext-tech/kontext-studio/releases/latest)
for your machine:

- macOS Apple Silicon: `Kontext-Studio-<version>-macOS-arm64.dmg`
- Windows x64: `Kontext-Studio-<version>-Windows-x64.exe`

Intel Macs can use the command-line install below. The app bundles Python and
the analysis packages, so no toolchain is required. First-launch notes for the
unsigned beta (macOS) and Windows are in the
[desktop guide](docs/user-guide/16-desktop-app.md).

### Command-line install

Kontext Studio is published to PyPI as the `kontext-studio` package. Each GitHub
Release also carries the matching wheel.

#### With `uv`

```bash
uv tool install kontext-studio
```

#### With `pip` in a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install kontext-studio
```

Then start the local server:

```bash
kontext serve
```

This starts the local API server, serves the web app, and runs the embedded
local worker.

> Requires Python 3.12–3.14; 3.15 is not yet supported. Create the virtual
> environment with an explicit version (`python3.13 -m venv .venv`), because
> a bare `python3` may point at an unsupported release. `uv` picks a supported
> interpreter on its own. [Install `uv`](https://docs.astral.sh/uv/) if you
> prefer it.

Continue with the [user guide](https://docs.kontext.tech/user-guide/) to create
a project, connect data, and start a notebook.

## Documentation

- [Product overview](https://kontext.tech/) — what Kontext Studio is, what stays
  local, and how models receive data.
- [User guide](https://docs.kontext.tech/user-guide/) — install, projects, data
  sources, notebooks, charts, Python, agents, and settings.
- [Developer guide](https://docs.kontext.tech/develop/) — architecture, package
  boundaries, and the generation and release workflows.
- [Synthetic Banking Test Dataset](docs/reference/synthetic-banking-test-dataset/overview.md) —
  deterministic synthetic Australian banking data for docs artifacts, testing, and
  data-agent evaluation.
- [docs/](docs/README.md) — the Markdown sources published as
  [docs.kontext.tech](https://docs.kontext.tech).

## Development

This repository is a `pnpm` + `uv` workspace containing the app, TypeScript
packages, Python packages, and the committed generated API types and Pydantic
models.

```bash
pnpm install          # Node/TypeScript workspace dependencies
uv sync               # Python environment
pnpm run dev:local    # local API server and web app
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow and
[AGENTS.md](AGENTS.md) for the canonical architecture and conventions.

## Repository layout

- `app/`: React + Vite web application (Ant Design v6).
- `ts/`: TypeScript packages published as `@kontext-tech/*`; `ts/schema` is the
  contract hub and `ts/schema/src/generated/` holds the committed API types.
- `py/`: Python packages built as `kontext-*`.
- `tools/`: repo-level validators and local development helpers.
- `docs/`: user guide and developer reference sources published to
  [docs.kontext.tech](https://docs.kontext.tech).
- `docs-site/`: Astro Starlight site built from `docs/`; see
  [docs-site/README.md](docs-site/README.md).
- `scripts/`: build, test, and release helpers.

## License

Kontext Studio is released under the [MIT License](LICENSE). Third-party
dependencies and their licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). See [TERMS.md](TERMS.md) for
the AI usage terms and [PRIVACY.md](PRIVACY.md) for the privacy notice.
