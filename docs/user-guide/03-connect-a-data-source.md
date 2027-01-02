# Connect a data source

A project reads data through data sources. Every project has one default
lakehouse, and you can add external databases beside it.

## The default lakehouse

**Default Lakehouse** is an Iceberg catalog that Kontext Studio manages for the
project. It needs no credentials, is always present, and stores imported files
and generated artifacts. Agents and the query editor can read it with no extra
setup, so a new project can answer questions before you connect anything else.

The **Synthetic Banking Test Dataset sample** project also includes a read-only
DuckDB source named **Synthetic Banking Test Dataset**. It points at the bundled
`smoke` database and can be queried like any other external source.

## Supported sources

| Source | Type | Notes |
| --- | --- | --- |
| Default Lakehouse | Lakehouse | Managed Iceberg catalog; always present |
| DuckDB | SQL, file-based | Point it at a `.duckdb` file |
| SQLite | SQL, file-based | Point it at a `.db` file |
| PostgreSQL | SQL, server | Host, port, database, credentials |
| MySQL | SQL, server | Host, port, database, credentials |
| SQL Server | SQL, server | Host, port, database, credentials; requires ODBC Driver 18 |
| Oracle | SQL, server | Host, port, service name, credentials |

## What the page shows

**Data Sources** lists every connection with its provider, readiness, and
connection details. Each card also shows the **SQL alias** — the name agents and
SQL queries use for its tables, for example `banking.main.transaction`. External
sources can be validated, synced, edited, or removed. Syncing reads the source's
schema so the query editor and agents know which tables and columns exist.

Every chat and notebook can query the lakehouse and every enabled source using
catalog-qualified names: `lakehouse.<namespace>.<table>` for the lakehouse,
`<alias>.<schema>.<table>` for an external source (for example
`banking.main.transaction`), and `workspace.main.<name>` for chat working tables.

## Add an external source

<!-- docs:capture 03-connect-a-data-source hash=b18239577730 -->
1. Each connected source shows its provider, readiness, SQL alias, and connection details. **Sync Now** refreshes its schema.
   ![Each connected source shows its provider, readiness, SQL alias, and connection details. Sync Now refreshes its schema.](assets/03-connect-a-data-source/connection-list.png)
2. Select **New Data Source** to add another connection.
   ![Select New Data Source to add another connection.](assets/03-connect-a-data-source/open-wizard.png)
3. Choose a provider and enter its connection settings in the same form.
   ![Choose a provider and enter its connection settings in the same form.](assets/03-connect-a-data-source/choose-provider.png)
4. **Edit** reopens the connection form with its saved values. Leave a stored secret blank to keep it.
   ![Edit reopens the connection form with its saved values. Leave a stored secret blank to keep it.](assets/03-connect-a-data-source/edit-source.png)
5. **Delete** removes the saved connection and its synced metadata after a confirmation, without touching the database itself.
   ![Delete removes the saved connection and its synced metadata after a confirmation, without touching the database itself.](assets/03-connect-a-data-source/delete-source.png)
<!-- /docs:capture -->

## Allow a local database file

Kontext can read local files only inside its managed storage folder and the
files and folders you allow. If you point a SQLite or DuckDB source at a
database elsewhere on disk, the form reports the blocked path and offers
**Allow this file** or **Allow folder**. Granting the file allows only that
database; granting the folder also allows its sibling files. See
[Settings and file access](15-settings.md) for the full list of grants and how
to manage them.
