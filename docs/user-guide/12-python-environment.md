# Python environment

Notebook and chat Python blocks do not run in the server process. They run in a
managed runtime that Kontext inspects and can prepare for you.

## Runtime details

Open **Settings → Python Environment** from the sidebar, the account menu, or
the **Prepare** action in the Home setup checklist. **Python Environment**
describes the runtime that executes Python blocks in a single **Runtime
Details** card: runtime identity, backend, Python version, profile, package
count, and whether the environment has been prepared.

The local runtime ships with a configured profile but is not prepared until you
ask: **Prepare Environment** bootstraps the managed runtime, and **Refresh**
re-reads its state. Prepare once after installation, and again after changing the
Python environment configuration. You can also install extra packages from the
same page.

<!-- docs:capture 12-python-environment hash=d7d66b38cb22 -->
1. **Python Environment** reports the runtime identity, backend, Python version, profile, package count, and preparation status, with actions to prepare or refresh the runtime and install extra packages.
   ![Python Environment reports the runtime identity, backend, Python version, profile, package count, and preparation status, with actions to prepare or refresh the runtime and install extra packages.](assets/12-python-environment/python-environment.png)
<!-- /docs:capture -->
