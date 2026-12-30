# Open or create a project

Everything in Kontext lives inside a project. A project owns its data sources,
files, notebooks, chats, and settings, and every screen is scoped to one
project at a time.

## Open a project

The home page lists the projects you can access. Select a project name to open
the project workspace, starting on **New Chat**. Use the sidebar to open chats,
files, data sources, and knowledge. Edit project settings from the gear icon on
a project card or in the project switcher.

Fresh installations also create a **Synthetic Banking Test Dataset sample**
project once local setup is complete. It opens like any other project and
includes a read-only DuckDB source, a guided overview notebook, and sample
knowledge concepts. If you delete it, restore it from **Settings → Sample Data**
or run `kontext sample restore` from a terminal. See
[Install and start Kontext Studio](01-install-and-start.md) for the bundled
data and downloads.

## Find a project

The search box matches project names. **Clear** resets the search.

## Create another project

<!-- docs:capture 02-create-a-project hash=c28b7ea72749 -->
1. Select **Create Project** on the home page.
   ![Select Create Project on the home page.](assets/02-create-a-project/open-create.png)
2. Give the project a name. Kontext derives the project code from it, and the code appears in the project URL.
   ![Give the project a name. Kontext derives the project code from it, and the code appears in the project URL.](assets/02-create-a-project/name-project.png)
3. Select **Create Project** in the dialog to open the new project.
   ![Select Create Project in the dialog to open the new project.](assets/02-create-a-project/confirm.png)
<!-- /docs:capture -->
