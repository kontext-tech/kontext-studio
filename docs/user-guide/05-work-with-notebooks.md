# Work with notebooks

A notebook is an ordered list of typed blocks saved as a single JSON document.
It can mix prose, tables, SQL, Python, charts, diagrams, and images, and the
results you see are stored with the document rather than recomputed on open.

## Block types

| Block | Use it for |
| --- | --- |
| Heading | Section titles, levels 2 to 5 |
| Paragraph | Rich text with bold, links, and inline code |
| List | Ordered, unordered, and checklist lists, including nested items |
| Quote | A highlighted statement with an optional attribution |
| Delimiter | A visual break between sections |
| Table | A small static table with an optional header row |
| SQL | A query, its result, and a notebook-scoped alias |
| Python | Executable code with saved text, image, or JSON output |
| Chart | A visualization with its configuration and data |
| Mermaid | A diagram written as text |
| Image | An embedded file with a caption and border option |

## Insert and arrange blocks

Hover a block to reveal its toolbar. **+** inserts a new block after it, and the
settings button changes the block type or level, or moves and deletes the block.
The eye icon previews the notebook without editing controls; the pencil
returns to editing.

<!-- docs:capture 05-work-with-notebooks#5 hash=40bc50662f3e -->
1. Hover a block and select **+** to insert another block, such as text, a table, SQL, Python code, a chart, a diagram, or an image.
   ![Hover a block and select + to insert another block, such as text, a table, SQL, Python code, a chart, a diagram, or an image.](assets/05-work-with-notebooks/insert-menu.png)
2. The block settings menu changes the block type and heading level, and moves it within the notebook.
   ![The block settings menu changes the block type and heading level, and moves it within the notebook.](assets/05-work-with-notebooks/block-actions.png)
3. Select the eye icon to preview the notebook without editing controls; select the pencil to return to editing.
   ![Select the eye icon to preview the notebook without editing controls; select the pencil to return to editing.](assets/05-work-with-notebooks/preview-mode.png)
<!-- /docs:capture -->

## Text and structure

Headings, paragraphs, lists, quotes, delimiters, and tables need no data
connection, and they are the fastest way to make a notebook readable.

## Data and code

A **SQL** block keeps the query text, the result table, and an optional alias.
The alias makes the result available to Python blocks without running the query
again. Queries use catalog-qualified table names such as `banking.main.transaction`
(see [Connect a data source](03-connect-a-data-source.md)). A **Python** block runs in the project runtime and stores its outputs. A
**chart** block holds its configuration and the data it visualizes.

Saved results stay in the document. Re-running a SQL, Python, or chart block
runs on your machine and does not call the model.

<!-- docs:capture 05-work-with-notebooks hash=c3ce347cacb1 -->
1. A notebook is an ordered list of typed blocks. Text blocks cover headings, paragraphs, lists, and quotes.
   ![A notebook is an ordered list of typed blocks. Text blocks cover headings, paragraphs, lists, and quotes.](assets/05-work-with-notebooks/structure.png)
2. Table blocks hold static rows with an optional header row. They are useful for short reference tables that do not need a query.
   ![Table blocks hold static rows with an optional header row. They are useful for short reference tables that do not need a query.](assets/05-work-with-notebooks/table.png)
3. A SQL block keeps its query, its result, and a notebook-scoped alias in the document.
   ![A SQL block keeps its query, its result, and a notebook-scoped alias in the document.](assets/05-work-with-notebooks/sql.png)
4. A Python block runs code and keeps its output. The SQL alias from the previous block is available without re-running the query.
   ![A Python block runs code and keeps its output. The SQL alias from the previous block is available without re-running the query.](assets/05-work-with-notebooks/python.png)
5. Mermaid blocks render diagrams from text, so architecture notes stay editable.
   ![Mermaid blocks render diagrams from text, so architecture notes stay editable.](assets/05-work-with-notebooks/diagram.png)
6. Image blocks embed a file with an optional caption and border.
   ![Image blocks embed a file with an optional caption and border.](assets/05-work-with-notebooks/image.png)
<!-- /docs:capture -->

## The full SQL editor

Select **Open in full editor** on a SQL block to expand it. The editor shows the
query, an **Execute** action, and an **Output** tab with the result grid and
column types. It is the place to iterate on a query before saving the block.

<!-- docs:capture 05-work-with-notebooks#2 hash=8964635689b4 -->
1. Select **Open in full editor** on a SQL block to expand it. It shows the query, the **Execute** action, and an **Output** tab with the result grid and column types.
   ![Select Open in full editor on a SQL block to expand it. It shows the query, the Execute action, and an Output tab with the result grid and column types.](assets/05-work-with-notebooks/sql-drawer.png)
<!-- /docs:capture -->

<!-- docs:capture 05-work-with-notebooks#4 hash=f9bd97ecbbee -->
1. Open a SQL block in the full editor, run the query, and inspect the result without leaving the notebook.
   ![Open a SQL block in the full editor, run the query, and inspect the result without leaving the notebook.](assets/05-work-with-notebooks/sql-run.gif)
<!-- /docs:capture -->

## Saved data tables

A result can also be stored as a standalone `.dt` data table in the project
files. Opening one shows a read-only grid with its column names and row count.

<!-- docs:capture 05-work-with-notebooks#3 hash=c240ad626d8b -->
1. A saved **.dt** data table opens in a read-only grid with its column names and row count.
   ![A saved .dt data table opens in a read-only grid with its column names and row count.](assets/05-work-with-notebooks/data-table.png)
<!-- /docs:capture -->
