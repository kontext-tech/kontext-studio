"""Deterministic Python analytics (Track B) task pack."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PYTHON_EVAL_DIR = Path(__file__).resolve().parents[1] / "eval" / "python"

METRICS: tuple[tuple[str, str, str, str], ...] = (
    ("account balance", "account_balance_daily", "closing_balance_cents", "1 = 1"),
    ("absolute transaction amount", "transaction", "ABS(amount_cents)", "1 = 1"),
    ("card purchase amount", "transaction", "ABS(amount_cents)", "type_code = 'CARD_PURCHASE'"),
    ("available balance", "account_balance_daily", "available_balance_cents", "1 = 1"),
    ("scheduled loan instalment", "loan_repayment_schedule", "scheduled_instalment_cents", "1 = 1"),
    (
        "requested application amount",
        "application",
        "requested_amount_cents",
        "requested_amount_cents IS NOT NULL",
    ),
    ("monthly average balance", "account_balance_monthly", "average_daily_balance_cents", "1 = 1"),
    (
        "reduced hardship payment",
        "hardship_arrangement",
        "reduced_payment_cents",
        "reduced_payment_cents IS NOT NULL",
    ),
    ("insurance premium", "insurance_policy", "premium_cents", "1 = 1"),
    (
        "approved insurance claim",
        "insurance_claim",
        "approved_amount_cents",
        "approved_amount_cents IS NOT NULL",
    ),
)
STATS: tuple[tuple[str, str, str], ...] = (
    ("mean", "AVG", "mean"),
    ("median", "MEDIAN", "median"),
    ("maximum", "MAX", "maximum"),
)


def build_python_tasks() -> list[dict[str, object]]:
    tasks: list[dict[str, object]] = []
    for metric_name, table, expression, where in METRICS:
        for stat_name, sql_function, stat_key in STATS:
            tasks.append(
                {
                    "id": f"py-{len(tasks) + 1:03d}",
                    "category": "descriptive",
                    "difficulty": "easy",
                    "split": "dev",
                    "question": f"Using Python, compute the {stat_name} {metric_name}.",
                    "reference_sql": f"SELECT {sql_function}({expression}) FROM {table} WHERE {where}",
                    "expected_kind": stat_key,
                    "tolerance": {"kind": "relative", "value": 1e-6},
                    "tags": ["python", "descriptive", table],
                }
            )
    return tasks


def write_python_pack(directory: Path = DEFAULT_PYTHON_EVAL_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "tasks.jsonl"
    lines = [json.dumps(task, sort_keys=True) for task in build_python_tasks()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
