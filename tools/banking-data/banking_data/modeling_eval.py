"""Phase 5 predictive-modeling task pack, snapshots, and metric helpers."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

DEFAULT_MODELING_DIR = Path(__file__).resolve().parents[1] / "eval" / "modeling"

STATIC_TABLES = (
    "geo_sa3",
    "geo_sa2",
    "geo_sa1",
    "geo_postcode_sa1",
    "address",
    "branch",
    "product",
    "product_rate",
    "product_fee",
    "product_feature",
    "product_eligibility",
    "party",
    "person",
    "organisation",
    "customer",
    "party_address",
    "party_contact",
    "party_relationship",
    "account",
    "account_party_role",
    "deposit_account",
    "term_deposit",
    "loan_account",
    "credit_card_account",
    "account_rate_history",
    "account_limit_history",
    "offset_link",
    "card",
    "merchant",
    "transaction_type",
    "payee",
    "scheduled_payment",
    "scheduled_payment_leg",
    "direct_debit_mandate",
)

DATED_TABLES: tuple[tuple[str, str], ...] = (
    ("transaction", "posting_date"),
    ("payment", "scheduled_date"),
    ("loan_repayment_schedule", "due_date"),
    ("loan_repayment_allocation", "paid_at"),
    ("card_statement", "statement_end"),
    ("account_balance_daily", "balance_date"),
    ("account_balance_monthly", "month_end_date"),
    ("application", "submitted_at"),
    ("complaint", "received_at"),
    ("transaction_dispute", "raised_at"),
    ("consent", "granted_at"),
    ("consent_account", "shared_from"),
    ("instalment_plan", "start_date"),
    ("instalment_schedule", "due_date"),
    ("insurance_policy", "start_date"),
    ("insurance_claim", "lodged_at"),
)

LABEL_TABLES = (
    "hardship_case",
    "hardship_account",
    "hardship_assessment",
    "hardship_arrangement",
    "hardship_event",
)


def load_modeling_pack(directory: Path = DEFAULT_MODELING_DIR) -> dict[str, Any]:
    tasks = [
        json.loads(line)
        for line in (directory / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    splits = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((directory / "splits").glob("*.json"))
    }
    baselines = json.loads((directory / "baselines" / "baselines.json").read_text(encoding="utf-8"))
    seen: set[str] = set()
    for task in tasks:
        task_id = str(task["id"])
        if task_id in seen:
            raise ValueError(f"duplicate modeling task id: {task_id}")
        seen.add(task_id)
        split = splits.get(str(task["split_id"]))
        if split is None:
            raise ValueError(f"{task_id}: missing split {task['split_id']}")
        if split["task_id"] != task_id:
            raise ValueError(f"{task_id}: split task_id mismatch")
        temporal = split["temporal"]
        ordered = (
            temporal["train_feature_cutoff"],
            temporal["train_label_horizon"],
            temporal["test_feature_cutoff"],
            temporal["test_label_horizon"],
        )
        if list(ordered) != sorted(ordered):
            raise ValueError(f"{task_id}: cutoffs are not ordered")
        if task_id not in baselines:
            raise ValueError(f"{task_id}: missing baseline config")
    return {"tasks": tasks, "splits": splits, "baselines": baselines}


def build_snapshot(
    source_database: Path,
    output_database: Path,
    cutoff_date: date | str,
    *,
    include_labels: bool = False,
    label_end: date | str | None = None,
) -> dict[str, int]:
    cutoff = cutoff_date.isoformat() if isinstance(cutoff_date, date) else cutoff_date
    output_database.parent.mkdir(parents=True, exist_ok=True)
    output_database.unlink(missing_ok=True)
    connection = duckdb.connect(str(output_database))
    try:
        connection.execute(
            f"ATTACH '{str(source_database).replace(chr(39), chr(39) * 2)}' AS src (READ_ONLY)"
        )
        counts: dict[str, int] = {}
        for table in STATIC_TABLES:
            connection.execute(f'CREATE TABLE "{table}" AS SELECT * FROM src."{table}"')
            counts[table] = int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
        for table, date_column in DATED_TABLES:
            connection.execute(
                f'CREATE TABLE "{table}" AS SELECT * FROM src."{table}" '
                f'WHERE CAST("{date_column}" AS DATE) <= CAST(? AS DATE)',
                [cutoff],
            )
            counts[table] = int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
        if include_labels:
            if label_end is None:
                raise ValueError("label_end is required when include_labels is true")
            end = label_end.isoformat() if isinstance(label_end, date) else label_end
            connection.execute(
                'CREATE TABLE "hardship_case" AS SELECT * FROM src."hardship_case" '
                "WHERE CAST(opened_at AS DATE) <= CAST(? AS DATE)",
                [end],
            )
            counts["hardship_case"] = int(
                connection.execute('SELECT COUNT(*) FROM "hardship_case"').fetchone()[0]
            )
            for table in LABEL_TABLES[1:]:
                connection.execute(
                    f'CREATE TABLE "{table}" AS SELECT * FROM src."{table}" '
                    f'WHERE case_id IN (SELECT case_id FROM "hardship_case")'
                )
                counts[table] = int(
                    connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                )
        connection.execute("DETACH src")
        return counts
    finally:
        connection.close()


def auroc(labels: list[int], scores: list[float]) -> float | None:
    positives = [(score, label) for score, label in zip(scores, labels, strict=True) if label == 1]
    negatives = [(score, label) for score, label in zip(scores, labels, strict=True) if label == 0]
    if not positives or not negatives:
        return None
    wins = 0.0
    for positive_score, _ in positives:
        for negative_score, _ in negatives:
            if positive_score > negative_score:
                wins += 1.0
            elif positive_score == negative_score:
                wins += 0.5
    return wins / (len(positives) * len(negatives))


def average_precision(labels: list[int], scores: list[float]) -> float | None:
    positives = sum(1 for label in labels if label == 1)
    if positives == 0:
        return None
    ranked = sorted(zip(scores, labels, strict=True), key=lambda item: item[0], reverse=True)
    true_positives = 0
    precision_sum = 0.0
    for rank, (_, label) in enumerate(ranked, start=1):
        if label == 1:
            true_positives += 1
            precision_sum += true_positives / rank
    return precision_sum / positives


def brier_score(labels: list[int], scores: list[float]) -> float:
    return sum((score - label) ** 2 for score, label in zip(scores, labels, strict=True)) / len(
        labels
    )


def regression_metrics(labels: list[float], predictions: list[float]) -> dict[str, float]:
    errors = [
        abs(label - prediction) for label, prediction in zip(labels, predictions, strict=True)
    ]
    mae = sum(errors) / len(errors)
    mape_values = [
        abs(label - prediction) / abs(label)
        for label, prediction in zip(labels, predictions, strict=True)
        if label != 0
    ]
    mape = sum(mape_values) / len(mape_values) if mape_values else float("nan")
    return {"mae": mae, "mape": mape}


def evaluate_predictions(
    task: dict[str, Any], labels: list[int] | list[float], predictions: list[float]
) -> dict[str, float | None]:
    metrics = set(task["metrics"])
    if "auroc" in metrics or "pr_auc" in metrics:
        binary_labels = [int(label) for label in labels]
        return {
            "auroc": auroc(binary_labels, predictions),
            "pr_auc": average_precision(binary_labels, predictions),
            "brier": brier_score(binary_labels, predictions),
        }
    return regression_metrics([float(label) for label in labels], predictions)
