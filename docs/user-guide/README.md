# Kontext Studio user guide

Kontext Studio is an open-source, local-first AI analyst that keeps data under your control.
Connect your files and databases, bring your own model, and ask questions.
Every answer includes the SQL, charts, Python code, or notebooks behind it,
ready to inspect and re-run.

For product features and the local-first design, see the
[Kontext Studio overview](https://kontext.tech/).

Each page covers one workflow and the screens and controls you need. Start
with installation if you are new, or jump to the task you need.

## Get started

- [Install and start Kontext Studio](01-install-and-start.md) — Install the released wheel, start the local server, and create your local profile.
- [Open or create a project](02-create-a-project.md) — Projects hold data sources, files, chats, and settings.
- [Use the desktop app](16-desktop-app.md) — Download, install, and update the desktop app with a bundled Python runtime.

## Data

- [Connect a data source](03-connect-a-data-source.md) — Connect an external database or inspect the default lakehouse.
- [Browse and manage files](04-browse-and-open-files.md) — Upload, organize, search, and open project files.

## Notebooks

- [Work with notebooks](05-work-with-notebooks.md) — Use text, table, SQL, code, chart, diagram, and image blocks in one document.
- [Chart query results](06-chart-results.md) — Chart types, with the data and configuration saved in the document.
- [Python and data frames](07-python-and-data-frames.md) — Run Python blocks and load SQL results with kontext.load_data, without re-querying.

## Chat and models

- [Chat with an agent](08-chat-with-an-agent.md) — Start a conversation and revisit previous sessions.
- [Ground an agent in knowledge](09-ground-an-agent-in-knowledge.md) — Curate the business definitions the analyst cites, including concepts agents save during chat.
- [Connect an AI model](10-connect-a-model-provider.md) — Add a local or cloud model and choose the default.

## Workspace settings

- [Python environment](12-python-environment.md) — Inspect the runtime that executes notebook and chat Python blocks, and prepare it.
- [Project settings](13-project-settings.md) — Edit the project name and description.
- [Jobs and run details](14-jobs.md) — Inspect background run details, parameters, logs, and timing from notebooks and chat.
- [Settings and file access](15-settings.md) — Manage AI models, the Python runtime, and the files and folders Kontext may read and write.
