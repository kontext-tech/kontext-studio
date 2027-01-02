"""Generate the notebook fixtures from the synthetic banking test dataset.

Run once after changing the banking SQL or the notebook structure:

    uv run python tools/docs-capture/fixtures/generate_notebooks.py

The output is committed. Aggregates are deterministic because the generator
builds the smoke profile from the committed reference extracts and a fixed
seed.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import uuid
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "banking-test-data"))

from banking_test_data import (  # noqa: E402
    DEFAULT_SEED,
    apply_schema,
    generate_dataset,
    get_profile,
)

OUT_FILE = Path(__file__).resolve().parent / "notebooks.mjs"
EPOCH = int(datetime(2026, 2, 16, 9, 0, tzinfo=UTC).timestamp() * 1000)
CARD_SPEND_WHERE = "t.type_code = 'CARD_PURCHASE'\n  and t.status = 'POSTED'"
STATE_SPEND_SQL = (
    "select g.state_name as state,\n"
    "       round(sum(-t.amount_cents) / 100.0, 2) as spend\n"
    "from banking.main.transaction t\n"
    "join banking.main.account a on a.account_id = t.account_id\n"
    "join banking.main.branch b on b.branch_id = a.branch_id\n"
    "join banking.main.geo_sa3 g on g.sa3_code = b.sa3_code\n"
    f"where {CARD_SPEND_WHERE}\n"
    "group by 1\n"
    "order by 2 desc\n"
    "limit 5;"
)


def build_db() -> tuple[duckdb.DuckDBPyConnection, tempfile.TemporaryDirectory]:
    handle = tempfile.TemporaryDirectory()
    path = Path(handle.name) / "banking.duckdb"
    connection = duckdb.connect(str(path))
    apply_schema(connection)
    generate_dataset(connection, get_profile("smoke"), DEFAULT_SEED)
    return connection, handle


def table(columns: list[tuple[str, str]], rows: list[list[object]]) -> dict:
    return {
        "columns": [{"name": name, "type": kind} for name, kind in columns],
        "rows": rows,
        "rowCount": len(rows),
    }


def inline(title: str, columns, rows) -> dict:
    return {"title": title, "table": table(columns, rows)}


def code(block_id: str, text: str, language: str = "python", outputs=None) -> dict:
    return {
        "id": block_id,
        "type": "code",
        "data": {
            "code": text,
            "language": language,
            "runtimePreference": "server",
            "showCode": True,
            "outputs": outputs or [],
        },
    }


def chart(block_id: str, config: dict, data: dict) -> dict:
    inline_data = data if "table" in data else {"title": config["title"], "table": data}
    return {
        "id": block_id,
        "type": "chart",
        "data": {"config": config, "inlineData": inline_data},
    }


def uid(n: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"kontext-docs-block-{n}"))


def column_widths(
    headers: list[str], columns: list[list[object]], decimals: list[int]
) -> list[int]:
    widths = []
    for header, values, places in zip(headers, columns, decimals, strict=True):
        formatted = (
            [header, *(str(value) for value in values)]
            if places < 0
            else [header, *(f"{value:.{places}f}" for value in values)]
        )
        widths.append(max(len(cell) for cell in formatted))
    return widths


def format_rows(
    headers: list[str],
    columns: list[list[object]],
    decimals: list[int],
    row_indexes: list[int] | None = None,
) -> str:
    widths = column_widths(headers, columns, decimals)

    def render(cells: list[str]) -> str:
        return "  ".join(cell.rjust(width) for cell, width in zip(cells, widths, strict=True))

    lines = [render(headers)]
    indexes = range(len(columns[0])) if row_indexes is None else row_indexes
    for index in indexes:
        cells = []
        for values, places in zip(columns, decimals, strict=True):
            value = values[index]
            cells.append(str(value) if places < 0 else f"{value:.{places}f}")
        lines.append(render(cells))
    return "\n".join(lines)


def main() -> None:
    db, handle = build_db()
    try:
        cur = db.cursor()

        monthly = cur.execute(
            f"""
            select strftime(t.posting_date, '%Y-%m') as month,
                   round(sum(-t.amount_cents) / 100.0, 2) as spend,
                   count(*) as purchases
            from transaction t
            where {CARD_SPEND_WHERE}
            group by 1 order by 1
            """
        ).fetchall()

        cumulative = []
        running = 0.0
        for month, spend, _ in monthly:
            running = round(running + spend, 2)
            cumulative.append([month, running])

        by_state = cur.execute(STATE_SPEND_SQL).fetchall()

        by_category = cur.execute(
            f"""
            select m.category_name as category,
                   round(sum(-t.amount_cents) / 100.0, 2) as spend
            from transaction t
            join merchant m on m.merchant_id = t.merchant_id
            where {CARD_SPEND_WHERE}
            group by 1 order by 2 desc limit 6
            """
        ).fetchall()

        state_names = ", ".join(f"'{row[0]}'" for row in by_state[:5])
        category_names = ", ".join(f"'{row[0]}'" for row in by_category[:5])
        state_category = cur.execute(
            f"""
            select g.state_name as state, m.category_name as category,
                   round(sum(-t.amount_cents) / 100.0, 2) as spend
            from transaction t
            join merchant m on m.merchant_id = t.merchant_id
            join account a on a.account_id = t.account_id
            join branch b on b.branch_id = a.branch_id
            join geo_sa3 g on g.sa3_code = b.sa3_code
            where {CARD_SPEND_WHERE}
              and g.state_name in ({state_names})
              and m.category_name in ({category_names})
            group by 1, 2 order by 1, 2
            """
        ).fetchall()

        scatter = cur.execute(
            f"""
            select count(*) as purchases,
                   round(sum(-t.amount_cents) / 100.0, 2) as spend
            from transaction t
            where {CARD_SPEND_WHERE}
            group by t.account_id order by t.account_id limit 40
            """
        ).fetchall()

        segment_category = cur.execute(
            f"""
            with segment_customers as (
                select segment, count(*) as customers
                from customer
                group by 1
            )
            select c.segment as segment, m.category_name as category,
                   round(
                       sum(-t.amount_cents) / 100.0 / sc.customers, 2
                   ) as spend_per_customer
            from transaction t
            join merchant m on m.merchant_id = t.merchant_id
            join account_party_role apr on apr.account_id = t.account_id
              and apr.is_primary
              and t.posting_date between apr.valid_from
                and coalesce(apr.valid_to, date '9999-12-31')
            join customer c on c.party_id = apr.party_id
            join segment_customers sc on sc.segment = c.segment
            where {CARD_SPEND_WHERE}
              and m.category_name in ({category_names})
            group by 1, 2, sc.customers order by 2, 1
            """
        ).fetchall()

        application_funnel = cur.execute(
            """
            with stages as (
                select 'Submitted' as stage, 1 as stage_order,
                       count(distinct application_id) as applications
                from application_event
                where event_type = 'SUBMITTED'
                union all
                select 'Assessed', 2, count(distinct application_id)
                from application_assessment
                union all
                select 'Approved', 3, count(*)
                from application
                where approved_amount_cents is not null
                union all
                select 'Funded', 4, count(distinct application_id)
                from application_event
                where event_type = 'FUNDED'
            )
            select stage, applications from stages order by stage_order
            """
        ).fetchall()

        customers_by_state = cur.execute(
            """
            select g.state_code as state_code, g.state_name as state_name,
                   count(distinct c.customer_id) as customers
            from customer c
            join party_address pa on pa.party_id = c.party_id and pa.is_primary
            join address ad on ad.address_id = pa.address_id
            join (
                select distinct state_code, state_name from geo_sa3
            ) g on g.state_code = ad.state_code
            group by 1, 2 order by 3 desc, 1
            """
        ).fetchall()

        totals = [
            row[0]
            for row in cur.execute(
                f"""
                select round(-t.amount_cents / 100.0, 2) as amount
                from transaction t
                where {CARD_SPEND_WHERE}
                order by t.transaction_id limit 500
                """
            ).fetchall()
        ]
    finally:
        db.close()
        handle.cleanup()

    # ---------------------------------------------------------------- gallery
    monthly_data = table(
        [("month", "varchar"), ("spend", "decimal"), ("purchases", "int")],
        [list(row) for row in monthly],
    )
    cumulative_data = table([("month", "varchar"), ("cumulative", "decimal")], cumulative)
    state_data = table(
        [("state", "varchar"), ("spend", "decimal")],
        [list(row) for row in by_state],
    )
    category_data = table(
        [("category", "varchar"), ("spend", "decimal")],
        [list(row) for row in by_category],
    )
    state_category_data = table(
        [("state", "varchar"), ("category", "varchar"), ("spend", "decimal")],
        [list(row) for row in state_category],
    )
    scatter_data = table(
        [("purchases", "int"), ("spend", "decimal")], [list(row) for row in scatter]
    )
    segment_category_data = table(
        [
            ("segment", "varchar"),
            ("category", "varchar"),
            ("spend_per_customer", "decimal"),
        ],
        [list(row) for row in segment_category],
    )
    funnel_data = table(
        [("stage", "varchar"), ("applications", "int")],
        [list(row) for row in application_funnel],
    )
    customers_state_data = table(
        [("state_code", "varchar"), ("state_name", "varchar"), ("customers", "int")],
        [list(row) for row in customers_by_state],
    )
    totals_data = table([("amount", "decimal")], [[value] for value in totals])

    gallery_charts = [
        (
            "line",
            {
                "chartType": "line",
                "title": "Monthly card spend",
                "height": 320,
                "xField": "month",
                "yField": "spend",
                "colorPalette": "kontext",
            },
            monthly_data,
        ),
        (
            "bar",
            {
                "chartType": "bar",
                "title": "Card spend by state",
                "height": 320,
                "xField": "state",
                "yField": "spend",
                "colorPalette": "kontext",
            },
            state_data,
        ),
        (
            "column",
            {
                "chartType": "column",
                "title": "Card spend by category",
                "height": 320,
                "xField": "category",
                "yField": "spend",
                "colorPalette": "kontext",
            },
            category_data,
        ),
        (
            "area",
            {
                "chartType": "area",
                "title": "Cumulative card spend",
                "height": 320,
                "xField": "month",
                "yField": "cumulative",
                "colorPalette": "kontext",
            },
            cumulative_data,
        ),
        (
            "pie",
            {
                "chartType": "pie",
                "title": "Category share of card spend",
                "height": 320,
                "angleField": "spend",
                "colorField": "category",
                "colorPalette": "kontext",
            },
            category_data,
        ),
        (
            "scatter",
            {
                "chartType": "scatter",
                "title": "Account card spend and purchases",
                "height": 320,
                "xField": "purchases",
                "yField": "spend",
                "colorPalette": "kontext",
            },
            scatter_data,
        ),
        (
            "dualAxes",
            {
                "chartType": "dualAxes",
                "title": "Card spend and purchase count",
                "height": 320,
                "xField": "month",
                "leftYField": "spend",
                "leftChartType": "interval",
                "rightYField": "purchases",
                "rightChartType": "line",
                "colorPalette": "kontext",
            },
            monthly_data,
        ),
        (
            "funnel",
            {
                "chartType": "funnel",
                "title": "Application pipeline",
                "height": 320,
                "xField": "stage",
                "yField": "applications",
                "colorPalette": "kontext",
            },
            funnel_data,
        ),
        (
            "heatmap",
            {
                "chartType": "heatmap",
                "title": "Category spend by state",
                "height": 320,
                "xField": "category",
                "yField": "state",
                "colorField": "spend",
                "mark": "cell",
                "colorPalette": "blues",
            },
            state_category_data,
        ),
        (
            "histogram",
            {
                "chartType": "histogram",
                "title": "Distribution of card purchase amounts",
                "height": 320,
                "binField": "amount",
                "colorPalette": "kontext",
            },
            totals_data,
        ),
        (
            "radar",
            {
                "chartType": "radar",
                "title": "Card spend per customer by segment",
                "height": 320,
                "xField": "category",
                "yField": "spend_per_customer",
                "colorField": "segment",
                "colorPalette": "kontext",
            },
            segment_category_data,
        ),
        (
            "map",
            {
                "chartType": "map",
                "title": "Customers by state",
                "height": 320,
                "sourceCode": "au",
                "levelCode": "ste",
                "regionIdField": "state_code",
                "valueField": "customers",
                "colorPalette": "kontext",
            },
            customers_state_data,
        ),
    ]

    gallery_blocks = [
        {
            "id": uid(1),
            "type": "header",
            "data": {"text": "Chart gallery", "level": 2},
        },
        {
            "id": uid(2),
            "type": "paragraph",
            "data": {
                "text": "Every chart type is a notebook block. Each block keeps its "
                "configuration and data together, so the chart reopens exactly as it was saved."
            },
        },
    ]
    for index, (_, config, data) in enumerate(gallery_charts, start=10):
        gallery_blocks.append(chart(uid(index), config, data))

    # ------------------------------------------------------------ feature tour
    state_alias_data = inline(
        "Card spend by state",
        [("state", "varchar"), ("spend", "decimal")],
        [list(row) for row in by_state],
    )

    states = [row[0] for row in by_state]
    spends = [row[1] for row in by_state]
    feature_output = format_rows(["state", "spend"], [states, spends], [-1, 2], [0, 1, 2])

    feature_blocks = [
        {
            "id": uid(100),
            "type": "header",
            "data": {"text": "Block types", "level": 2},
        },
        {
            "id": uid(101),
            "type": "paragraph",
            "data": {
                "text": "A notebook is an ordered list of typed blocks. Every block "
                "below is rendered by the same editor, and the document is saved as JSON."
            },
        },
        {
            "id": uid(102),
            "type": "list",
            "data": {
                "style": "unordered",
                "meta": {},
                "items": [
                    {
                        "content": "Text blocks for prose, lists, and quotes",
                        "meta": {},
                        "items": [],
                    },
                    {"content": "Data blocks for SQL, tables, and charts", "meta": {}, "items": []},
                    {"content": "Code blocks for Python", "meta": {}, "items": []},
                ],
            },
        },
        {"id": uid(104), "type": "delimiter", "data": {}},
        {
            "id": uid(105),
            "type": "table",
            "data": {
                "withHeadings": True,
                "content": [
                    ["Block", "Use it for"],
                    ["SQL", "Query a data source and keep the result"],
                    ["Chart", "Visualise a result table"],
                    ["Python", "Transform or inspect data"],
                ],
            },
        },
        {
            "id": uid(106),
            "type": "sql",
            "data": {
                "title": "Card spend by state",
                "alias": "spend_by_state",
                "code": STATE_SPEND_SQL,
                "showResults": True,
                "lastExecuted": EPOCH,
                "inlineData": state_alias_data,
            },
        },
        {
            "id": uid(1065),
            "type": "paragraph",
            "data": {
                "text": "The result keeps the alias <code>spend_by_state</code>, so a "
                "Python block can load it without running the query again."
            },
        },
        code(
            uid(107),
            'spend = await kontext.load_data("spend_by_state")\n'
            "print(spend.head(3).to_string(index=False))",
            outputs=[
                {
                    "type": "text",
                    "mimeType": "text/plain",
                    "content": feature_output,
                }
            ],
        ),
        chart(
            uid(108),
            {
                "chartType": "column",
                "title": "Card spend by state",
                "height": 320,
                "xField": "state",
                "yField": "spend",
                "colorPalette": "kontext",
            },
            state_alias_data,
        ),
        {
            "id": uid(109),
            "type": "mermaid",
            "data": {
                "title": "How a notebook flows",
                "code": "flowchart LR\n  Q[SQL block] --> R[Result table]\n  R --> P[Python block]\n  R --> C[Chart block]",
            },
        },
        {
            "id": uid(110),
            "type": "image",
            "data": {
                "file": {"url": "/icons/favicon.svg", "name": "kontext.svg"},
                "caption": "Image blocks embed a file and an optional caption.",
                "withBorder": True,
                "withBackground": False,
                "stretched": False,
            },
        },
        {
            "id": uid(111),
            "type": "list",
            "data": {
                "style": "checklist",
                "meta": {},
                "items": [
                    {"content": "Query the data", "meta": {"checked": True}, "items": []},
                    {"content": "Chart the result", "meta": {"checked": True}, "items": []},
                    {"content": "Explain the finding", "meta": {"checked": False}, "items": []},
                ],
            },
        },
    ]

    feature_by_id = {block["id"]: block for block in feature_blocks}
    spend_notebook = {
        "title": "Spend by state notebook",
        "created": EPOCH,
        "modified": EPOCH,
        "blocks": [
            {
                "id": "a3f1c2d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
                "type": "header",
                "data": {"text": "Card spend by state", "level": 2},
            },
            {
                "id": "b4e2d3c5-6f70-4b8c-9d0e-1f2a3b4c5d6e",
                "type": "paragraph",
                "data": {
                    "text": "The query, the chart, and the Python share calculation live in one document. Reopen it and rerun any block."
                },
            },
            feature_by_id[uid(106)],
            feature_by_id[uid(108)],
            feature_by_id[uid(107)],
        ],
    }

    # ---------------------------------------------------------- python workflow
    total_spend = sum(spends)
    shares = [round(spend / total_spend * 100, 1) for spend in spends]
    python_text = format_rows(
        ["state", "spend", "share_pct"],
        [states, spends, shares],
        [-1, 2, 1],
    )

    python_blocks = [
        {
            "id": uid(200),
            "type": "header",
            "data": {"text": "SQL and Python share data", "level": 2},
        },
        {
            "id": uid(201),
            "type": "paragraph",
            "data": {
                "text": "Give a SQL block an alias, then load its saved result from a Python "
                'block with <code>await kontext.load_data("spend_by_state")</code>. '
                "No re-query and no export step."
            },
        },
        {
            "id": uid(202),
            "type": "sql",
            "data": {
                "title": "Card spend by state",
                "alias": "spend_by_state",
                "code": STATE_SPEND_SQL,
                "showResults": True,
                "lastExecuted": EPOCH,
                "inlineData": state_alias_data,
            },
        },
        code(
            uid(203),
            'spend = await kontext.load_data("spend_by_state")\n'
            'spend["share_pct"] = (spend["spend"] / spend["spend"].sum() * 100).round(1)\n'
            "spend",
            outputs=[
                {
                    "type": "text",
                    "mimeType": "text/plain",
                    "content": python_text,
                }
            ],
        ),
        {
            "id": uid(204),
            "type": "paragraph",
            "data": {
                "text": "The Python block receives a dataframe, and its output is saved with the "
                "notebook. Python runs in the project runtime, so the same code works after a restart."
            },
        },
    ]

    execution_rows = list(zip(states[:4], spends[:4], strict=True))
    execution_lines = [
        "rows = [" + ", ".join(f'("{state}", {spend:.2f})' for state, spend in execution_rows) + "]"
    ]
    execution_code = "\n".join(
        [
            "# Card spend share by state",
            *execution_lines,
            "total = sum(spend for _, spend in rows)",
            "print(f\"{'state':>15}  {'spend':>8}  {'share_pct':>9}\")",
            "for state, spend in rows:",
            '    print(f"{state:>15}  {spend:>8.2f}  {spend / total * 100:>9.1f}")',
            "",
        ]
    )
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        exec(execution_code, {})
    execution_text = buffer.getvalue().rstrip("\n")

    python_execution_blocks = [
        {
            "id": uid(300),
            "type": "header",
            "data": {"text": "Python execution", "level": 2},
        },
        {
            "id": uid(301),
            "type": "paragraph",
            "data": {
                "text": "A Python block runs server-side and keeps its output with the "
                "notebook. Select Run to execute it again."
            },
        },
        code(
            uid(302),
            execution_code,
            outputs=[
                {
                    "type": "text",
                    "mimeType": "text/plain",
                    "content": execution_text,
                }
            ],
        ),
    ]

    data_table = {
        "title": "Monthly card spend",
        "table": table(
            [("month", "varchar"), ("spend", "decimal"), ("purchases", "int")],
            [list(row) for row in monthly],
        ),
    }

    iso_stamp = datetime.fromtimestamp(EPOCH / 1000, UTC).isoformat()
    chart_document = {
        "name": "Spend by state",
        "metadata": {
            "description": "Card spend by state in the synthetic banking dataset.",
            "createdAt": iso_stamp,
            "modifiedAt": iso_stamp,
        },
        "config": {
            "chartType": "bar",
            "title": "Spend by state",
            "height": 420,
            "xField": "state",
            "yField": "spend",
            "colorPalette": "kontext",
        },
        "inlineData": {
            "title": "Spend by state",
            "table": {
                "columns": [
                    {"name": "state", "type": "varchar"},
                    {"name": "spend", "type": "decimal"},
                ],
                "rows": [list(row) for row in by_state],
                "rowCount": len(by_state),
            },
        },
    }

    documents = {
        "chartDocument": chart_document,
        "featureTourNotebook": {
            "title": "Notebook block types",
            "created": EPOCH,
            "modified": EPOCH,
            "blocks": feature_blocks,
        },
        "spendNotebook": spend_notebook,
        "chartsGalleryNotebook": {
            "title": "Chart gallery",
            "created": EPOCH,
            "modified": EPOCH,
            "blocks": gallery_blocks,
        },
        "pythonWorkflowNotebook": {
            "title": "SQL and Python",
            "created": EPOCH,
            "modified": EPOCH,
            "blocks": python_blocks,
        },
        "pythonExecutionNotebook": {
            "title": "Python execution",
            "created": EPOCH,
            "modified": EPOCH,
            "blocks": python_execution_blocks,
        },
        "dataTableDocument": data_table,
    }

    gallery_ids = {kind: uid(10 + index) for index, (kind, _, _) in enumerate(gallery_charts)}

    lines = [
        "// Generated by fixtures/generate_notebooks.py from the synthetic banking test dataset.",
        "// Do not edit by hand; re-run the generator instead.",
        "",
        f"export const FIXTURE_EPOCH = {EPOCH};",
        "",
        "export const blockIds = {",
        "   featureTour: {",
        f'      header: "{uid(100)}",',
        f'      table: "{uid(105)}",',
        f'      sql: "{uid(106)}",',
        f'      aliasNote: "{uid(1065)}",',
        f'      code: "{uid(107)}",',
        f'      chart: "{uid(108)}",',
        f'      mermaid: "{uid(109)}",',
        f'      image: "{uid(110)}",',
        "   },",
        "   gallery: {",
        *[f'      {kind}: "{gallery_ids[kind]}",' for kind in gallery_ids],
        "   },",
        "   python: {",
        f'      header: "{uid(200)}",',
        f'      sql: "{uid(202)}",',
        f'      code: "{uid(203)}",',
        "   },",
        "   pythonExecution: {",
        f'      code: "{uid(302)}",',
        "   },",
        "};",
        "",
    ]
    for name, document in documents.items():
        lines.append(f"export const {name} = {json.dumps(document, indent=3)};")
        lines.append("")

    OUT_FILE.write_text("\n".join(lines))
    print(f"wrote {OUT_FILE}")


if __name__ == "__main__":
    main()
