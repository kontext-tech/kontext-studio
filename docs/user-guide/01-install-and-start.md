# Install and start Kontext Studio

Kontext Studio runs on your own machine. The local server, the data engine, and
the web app all start together, and everything you create stays in a workspace
directory on disk.

## Before you start

You need Python 3.12–3.14; 3.15 is not yet supported. Install Kontext Studio
with `uv`, `pipx`, or `pip` in a virtual environment.
[Install `uv`](https://docs.astral.sh/uv/) first if you don't have it.

The interpreter name matters: a bare `python3` may point at a release outside
the supported range. Name the version when you create the environment.

| Platform      | Create the environment            |
| ------------- | --------------------------------- |
| macOS / Linux | `python3.13 -m venv .venv`        |
| Windows       | `py -3.13 -m venv .venv`          |
| uv            | `uv venv --python 3.13`           |

Any of `3.12`, `3.13`, or `3.14` works. Check the result before installing:

```bash
python -c "import sys; print(sys.version)"
```

`uv tool install` selects a supported interpreter for you, so it needs no
version argument.

You also need an AI model: a local runtime such as Ollama or LM Studio, or an
API key for a cloud provider. Kontext starts with no model connection and asks
you to add one the first time you chat. See
[Connect an AI model](10-connect-a-model-provider.md).

## Install

### With uv (recommended)

```bash
uv tool install kontext-studio
```

### With pipx

```bash
pipx install kontext-studio
```

### With pip in a virtual environment

```bash
python3.13 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install kontext-studio
```

To pin a specific release, add the version number to any install command:

```bash
uv tool install "kontext-studio==0.269.2"
pipx install "kontext-studio==0.269.2"
python -m pip install "kontext-studio==0.269.2"
```

To upgrade later:

```bash
uv tool upgrade kontext-studio
pipx upgrade kontext-studio
python -m pip install --upgrade kontext-studio
```

> Pip installs into the active Python environment; use a virtual environment.
> If the server refuses to start because of SQLite 3.51.0 or 3.51.1, use a
> Python build with another SQLite version, such as uv's managed Python.

## Start the server

```bash
kontext serve
```

The first start creates a workspace in `~/.kontext/` and prints the URL to open.
Opening it takes you to the setup page, where you create your local profile.
Kontext also creates a **Local Project**, so you can start working once you sign
in. If the server reports a missing launch token, a Host/Origin error, or a port
conflict, see
[local operations and troubleshooting](../development/local-operations.md).

To open the browser automatically:

```bash
kontext serve --open
```

Use `--host`, `--port`, or `--lake-path` to change the address, port, or
workspace folder.

## Create your local profile

On first launch, Kontext opens the setup page at `/setup` on the same address as
the app, for example <http://localhost:8000/setup>. Enter a name and email
address to create a local profile; it is stored on this machine and signs you
in on later launches.

<!-- docs:capture 01-install-and-start hash=ac19b9bbaf78 -->
1. On first launch, Kontext opens the setup page to create your local profile.
   ![On first launch, Kontext opens the setup page to create your local profile.](assets/01-install-and-start/setup-page.png)
2. Enter a first name, an optional last name, and an email address.
   ![Enter a first name, an optional last name, and an email address.](assets/01-install-and-start/profile.png)
3. Select **Create local profile**. Kontext stores the profile on this machine and signs you in.
   ![Select Create local profile. Kontext stores the profile on this machine and signs you in.](assets/01-install-and-start/finish.png)
4. Kontext opens your workspace with the Local Project already created.
   ![Kontext opens your workspace with the Local Project already created.](assets/01-install-and-start/landing.png)
<!-- /docs:capture -->

## Explore the sample project

After you create your local profile, Kontext adds a **Synthetic Banking Test
Dataset sample** project. It contains the bundled `smoke` database as a read-only
**Synthetic Banking Test Dataset** DuckDB source, a guided overview notebook, a
README, and sample knowledge concepts. The data is synthetic and is not real
customer data.

The sample project is created once per installation and local profile. Its data
is the same deterministic `smoke` profile used by CI and documentation.

Manage the sample project and dataset downloads from **Settings → Sample Data**.
It shows whether the sample project and each dataset profile are available, lets
you restore the sample project, and can download the larger `standard` profile
with progress and checksum verification. Deleting the sample project does not
recreate it on later starts.

From the terminal, the same actions are available as:

```bash
kontext sample restore
kontext dataset download --profile standard
```

The downloader uses the dataset release pinned to your installed Kontext
Studio version. Pass `--version <dataset-version>` to select another dataset
release explicitly.

See [Open or create a project](02-create-a-project.md) and [Connect a data source](03-connect-a-data-source.md) for where the sample appears in the workspace.

## Connect an AI model

Kontext Studio does not bundle a model. After signing in, open
**Settings → AI Models** (or select **Connect** in the Home setup checklist) and
add a local or cloud connection, then choose a default model. See
[Connect an AI model](10-connect-a-model-provider.md) for the supported
providers and settings.

## CLI commands

Most work happens in the browser, but `kontext` also exposes the local
workspace from the terminal:

| Command | Description |
| --- | --- |
| `kontext serve` | Start the local server and UI |
| `kontext project list` | List projects in the local workspace |
| `kontext project create <name>` | Create a project |
| `kontext project import <files…>` | Import data files into a project |
| `kontext job list` | List available job types |
| `kontext job run <type>` | Run a job synchronously |
| `kontext dataset download [--profile smoke\|standard]` | Download and verify a published dataset artifact |
| `kontext sample restore` | Restore the Synthetic Banking Test Dataset sample project |

`project import` accepts CSV, Parquet, JSON, and other data files. Pass
`--project` to target a project other than the first one, and `--subdir` to
choose where the files land under the project's data directory.

## Supported platforms

| Platform | Architecture |
| --- | --- |
| macOS | arm64, x86_64 |
| Linux | x86_64 |
| Windows | x86_64 |

Python 3.12–3.14 is required.
