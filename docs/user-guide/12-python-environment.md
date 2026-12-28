# Python environment

Notebook and chat Python blocks run in a managed runtime, not the server
process. Kontext can inspect and prepare it for you.

## Runtime details

Open **Settings → Python Environment** from the sidebar, the account menu, or
the **Prepare** action in the Home setup checklist. **Python Environment**
describes the runtime that executes Python blocks in a single **Runtime
Details** card: runtime identity, status, backend, Python version, profile,
package source, and package count.

## Default code execution

**Code execution** sets the default for new chats:

- **Ask first** asks before running Python.
- **Auto execution** runs Python without asking.

Each chat can change this in the composer. Existing chats keep their own mode.
The default is **Ask first**.

The runtime starts with a configured profile but is not prepared until you
select **Prepare Environment**. **Refresh** re-reads its state. Install extra
packages from the same page; re-preparing removes them.

<!-- docs:capture 12-python-environment hash=d7d66b38cb22 -->
1. **Python Environment** reports the runtime identity, backend, Python version, profile, package count, and preparation status, with actions to prepare or refresh the runtime and install extra packages.
   ![Python Environment reports the runtime identity, backend, Python version, profile, package count, and preparation status, with actions to prepare or refresh the runtime and install extra packages.](assets/12-python-environment/python-environment.png)
<!-- /docs:capture -->
