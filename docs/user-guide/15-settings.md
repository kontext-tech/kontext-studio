# Settings and file access

**Settings** manages this Kontext Studio installation rather than a single
project. Open it from the sidebar or the account menu. Its sections are:

- **AI Models** — the model connections used for chat and other AI features.
  Adding, editing, and troubleshooting connections is covered in
  [Connect an AI model](10-connect-a-model-provider.md).
- **Python Environment** — the managed runtime for notebook and chat Python,
  and the default code execution mode for new chats. See
  [Python environment](12-python-environment.md).
- **File Access** — the local files and folders outside Kontext's managed
  storage that Kontext may read and write (available in the local app).

Project details such as the project name and description stay in
[Project settings](13-project-settings.md).

## File Access

Kontext confines local file access to its managed storage folder and to the
files and folders you allow. **Settings → File Access** shows:

- **Managed storage** — the folder Kontext manages for you. It is always
  accessible.
- **Allowed files and folders** — the grants you added. A folder entry allows
  everything inside it; a file entry allows only that exact file. Use
  **Add Path** with an absolute path to grant access, and **Remove** to revoke
  it. Some databases create sibling files (for example SQLite WAL files), so a
  folder grant may be needed for databases you write to.
- **From KONTEXT_ALLOWED_PATHS** — paths added through the environment
  variable. They are read-only here.

Granting a folder that contains Kontext's own data (the parent of managed
storage) asks for confirmation, because it exposes Kontext's configuration,
database, and credentials.

<!-- docs:capture 15-settings hash=69b035292f8c -->
1. **Settings → File Access** lists the managed storage folder, the files and folders you have allowed, and any paths added through the environment. Use **Add Path** to allow a file or folder, and **Remove** to revoke it.
   ![Settings → File Access lists the managed storage folder, the files and folders you have allowed, and any paths added through the environment. Use Add Path to allow a file or folder, and Remove to revoke it.](assets/15-settings/file-access.png)
<!-- /docs:capture -->

## Granting access while connecting a data source

When you connect a SQLite or DuckDB data source whose database path is outside
the allowed locations, the connection form reports the blocked path and offers
**Allow this file** or **Allow folder**. **Validate** and **Sync Now** offer to
allow the file the same way. Once access is granted, the action retries on its
own.

Grants apply immediately, without restarting the app. A Python kernel reads the
grant list when it starts, so an existing chat picks up a new grant when its
kernel restarts, such as in a new chat or after the server restarts.
