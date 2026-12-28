# Kontext Studio Privacy Notice

Kontext Studio is local-first. The application, its API, job worker, and Python
kernels run on your machine, and workspace data is stored in the local workspace
directory you choose (by default `.kontext/`).

## What stays local

- Projects, files, notebooks, chats, query results, and profiles.
- Model-provider credentials, stored in the local workspace.
- Application logs and job history.

When you use a local model provider (for example Ollama or LM Studio on your
machine), prompts and included data stay on your machine and are not sent to a
model provider or used for training.

## When data leaves your machine

Kontext Studio contacts an external service only when you configure or use one:

- **Model providers** receive the prompts, conversation context, schema and
  attachment metadata, query-result previews, code, and tool results needed to
  answer your request. These payloads can contain data rows from your sources.
  Their handling is governed by the provider or endpoint operator's own terms
  and privacy policies.
- **Package and model catalogs** are shipped with the application; no catalog
  telemetry is collected.
- **Update and installation** traffic goes to PyPI or GitHub only when you run
  an install or upgrade command.

Kontext Studio does not include analytics or telemetry by default.

## Your choices

- Disconnect or remove a model provider at any time in **Model providers**.
- Delete a project or workspace using the application or your file manager.
- Configure only local providers (for example Ollama or LM Studio) to keep
  prompts on your machine.

## Contact

Privacy questions: [hello@kontext.tech](mailto:hello@kontext.tech).
