# Settings and file access

**Settings** holds both personal display preferences and this Kontext Studio
installation's configuration. Open it from the sidebar or the account menu.
Its sections are:

- **Appearance** — the theme and interface language, saved in this browser.
  This section is always available, even when the other sections are hidden.
- **AI Models** — the model connections used for chat and other AI features.
  Adding, editing, and troubleshooting connections is covered in
  [Connect an AI model](10-connect-a-model-provider.md).
- **Python Environment** — the managed runtime for notebook and chat Python,
  and the default code execution mode for new chats. See
  [Python environment](12-python-environment.md).
- **File Access** — the local files and folders outside Kontext's managed
  storage that Kontext may read and write (available in the local app).
- **Sample Data** — the Synthetic Banking Test Dataset sample project and
  optional dataset downloads (available in the local app).

Project details such as the project name and description stay in
[Project settings](13-project-settings.md).

## Appearance

**Settings → Appearance** changes how Kontext Studio looks and the language it
uses. Choose **System**, **Light**, or **Dark** for the theme, and choose the
interface language from the available languages (currently **English** and
**简体中文**). The interface, menus, messages, and dates update immediately, and
both preferences are remembered in this browser for future visits.

## File Access

Kontext confines local file access to its managed storage folder and to the
files and folders you allow. **Settings → File Access** shows:

- **Managed storage** — the folder Kontext manages for you. It is always
  accessible.
- **Allowed files and folders** — the grants you added. A folder entry allows
  everything inside it; a file entry allows only that exact file. Use
  **Add Path** with an absolute path to grant access, and **Remove** to revoke
  it. Some databases create sibling files (for example SQLite WAL files), so
  they may need a folder grant.
- **From KONTEXT_ALLOWED_PATHS** — paths added through the environment
  variable. They are read-only here.

Granting a folder that contains Kontext's own data (the parent of managed
storage) asks for confirmation, because it exposes Kontext's configuration,
database, and credentials.

<!-- docs:capture 15-settings hash=69b035292f8c -->
1. **Settings → File Access** lists the managed storage folder, the files and folders you have allowed, and any paths added through the environment. Use **Add Path** to allow a file or folder, and **Remove** to revoke it.
   ![Settings → File Access lists the managed storage folder, the files and folders you have allowed, and any paths added through the environment. Use Add Path to allow a file or folder, and Remove to revoke it.](assets/15-settings/file-access.png)
<!-- /docs:capture -->

## Sample Data

**Settings → Sample Data** manages the synthetic banking sample project and
dataset downloads in the local app. It shows whether the sample project exists
and whether the `smoke` and `standard` dataset profiles are installed, with
their local paths, versions, and sizes.

- **Open Sample Project** opens the sample project when it exists.
- **Restore Sample Project** (or **Create Sample Project** when it is missing)
  uses the dataset profile selected in **Dataset profile**—`smoke` when bundled
  or installed, or `standard` after you download it—and ensures the sample
  project's catalog, files, and sample knowledge concepts are present without
  overwriting existing project files. Unavailable profiles are disabled. The
  sample project exposes one read-only DuckDB catalog for the chosen profile;
  downloading `standard` does not attach a second catalog to an existing sample
  project.
- **Download** fetches the larger `standard` profile from the dataset release
  pinned to your Kontext Studio version. Progress and verification are shown in
  place, and the download verifies its chunks and database hash before use.

The CLI commands `kontext sample restore` and `kontext dataset download` remain
available for automation. See the
[Synthetic Banking Test Dataset](../reference/synthetic-banking-test-dataset/overview.md)
reference for dataset details.

## Granting access while connecting a data source

When you connect a SQLite or DuckDB data source whose database path is outside
the allowed locations, the connection form reports the blocked path and offers
**Allow this file** or **Allow folder**. **Validate** and **Sync Now** offer to
allow the file the same way. Once access is granted, the action retries on its
own.

Grants apply immediately, without restarting the app. A Python kernel reads
grants when it starts, so an existing chat picks up a new grant after its
kernel restarts (for example, in a new chat or after a server restart).
