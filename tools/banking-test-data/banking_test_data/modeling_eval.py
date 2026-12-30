"""Predictive-modeling task pack, snapshot builder, and metric helpers."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from .db import fetch_scalar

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
    "merchant",
    "transaction_type",
    "dataset_metadata",
)

APPLICATION_PREDICATE = "CAST(submitted_at AS DATE) <= {c}"

SNAPSHOT_FILTERS: dict[str, str] = {
    "party": "WHERE created_at <= {c}",
    "person": "WHERE party_id IN (SELECT party_id FROM src.party WHERE created_at <= {c})",
    "organisation": "WHERE incorporation_date <= {c}",
    "customer": "WHERE customer_since <= {c}",
    "party_address": "WHERE valid_from <= {c}",
    "party_contact": ("WHERE party_id IN (SELECT party_id FROM src.party WHERE created_at <= {c})"),
    "party_relationship": "WHERE valid_from <= {c}",
    "account": "WHERE open_date <= {c}",
    "account_party_role": (
        "WHERE valid_from <= {c} "
        "AND account_id IN (SELECT account_id FROM src.account WHERE open_date <= {c})"
    ),
    "deposit_account": (
        "WHERE account_id IN (SELECT account_id FROM src.account WHERE open_date <= {c})"
    ),
    "term_deposit": "WHERE start_date <= {c}",
    "loan_account": (
        "WHERE account_id IN (SELECT account_id FROM src.account WHERE open_date <= {c})"
    ),
    "credit_card_account": (
        "WHERE account_id IN (SELECT account_id FROM src.account WHERE open_date <= {c})"
    ),
    "account_rate_history": "WHERE effective_from <= {c}",
    "account_limit_history": "WHERE effective_from <= {c}",
    "offset_link": "WHERE linked_from <= {c}",
    "card": "WHERE issued_at <= {c}",
    "payee": "WHERE created_at <= {c}",
    "scheduled_payment": "WHERE start_date <= {c}",
    "scheduled_payment_leg": (
        "WHERE schedule_id IN ("
        "SELECT schedule_id FROM src.scheduled_payment WHERE start_date <= {c})"
    ),
    "direct_debit_mandate": "WHERE created_at <= {c}",
    "transaction": "WHERE posting_date <= {c}",
    "transaction_component": (
        "WHERE transaction_id IN ("
        "SELECT transaction_id FROM src.transaction WHERE posting_date <= {c})"
    ),
    "payment": "WHERE scheduled_date <= {c}",
    "loan_repayment_schedule": "WHERE due_date <= {c}",
    "loan_repayment_allocation": "WHERE paid_at <= {c}",
    "card_statement": "WHERE statement_end <= {c}",
    "account_balance_daily": "WHERE balance_date <= {c}",
    "account_balance_monthly": "WHERE month_end_date <= {c}",
    "application": f"WHERE {APPLICATION_PREDICATE}",
    "application_party": (
        "WHERE application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "application_assessment": (
        "WHERE CAST(assessed_at AS DATE) <= {c} AND application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "application_offer": (
        "WHERE application_id IN ("
        "SELECT application_id FROM src.application "
        "WHERE CAST(submitted_at AS DATE) <= {c} "
        "AND decision_at IS NOT NULL AND CAST(decision_at AS DATE) <= {c})"
    ),
    "application_event": (
        "WHERE CAST(event_at AS DATE) <= {c} AND application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "home_loan_application": (
        "WHERE application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "personal_loan_application": (
        "WHERE application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "credit_card_application": (
        "WHERE application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "business_loan_application": (
        "WHERE application_id IN ("
        f"SELECT application_id FROM src.application WHERE {APPLICATION_PREDICATE})"
    ),
    "collateral": "WHERE purchase_date <= {c}",
    "collateral_valuation": "WHERE valued_at <= {c}",
    "security_interest": "WHERE created_at <= {c}",
    "guarantee": "WHERE created_at <= {c}",
    "insurance_policy": "WHERE start_date <= {c}",
    "policy_covered_party": (
        "WHERE policy_id IN (SELECT policy_id FROM src.insurance_policy WHERE start_date <= {c})"
    ),
    "insurance_claim": "WHERE lodged_at <= {c} AND event_date <= {c}",
    "complaint": "WHERE CAST(received_at AS DATE) <= {c}",
    "transaction_dispute": "WHERE raised_at <= {c}",
    "consent": "WHERE CAST(granted_at AS DATE) <= {c}",
    "consent_account": (
        "WHERE shared_from <= {c} AND consent_id IN ("
        "SELECT consent_id FROM src.consent WHERE CAST(granted_at AS DATE) <= {c})"
    ),
    "instalment_plan": "WHERE start_date <= {c}",
    "instalment_schedule": (
        "WHERE due_date <= {c} AND plan_id IN ("
        "SELECT plan_id FROM src.instalment_plan WHERE start_date <= {c})"
    ),
}

SNAPSHOT_OVERRIDES: dict[str, str] = {
    "application": (
        "* REPLACE ("
        "CASE WHEN decision_at IS NOT NULL AND CAST(decision_at AS DATE) <= {c} "
        "THEN status ELSE 'ASSESSING' END AS status, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN decision_at ELSE NULL END AS decision_at, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN approved_amount_cents ELSE NULL END AS approved_amount_cents, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN approved_term_months ELSE NULL END AS approved_term_months, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN approved_rate_bps ELSE NULL END AS approved_rate_bps, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN resulting_account_id ELSE NULL END AS resulting_account_id, "
        "CASE WHEN CAST(decision_at AS DATE) <= {c} THEN replaces_account_id ELSE NULL END AS replaces_account_id)"
    ),
    "application_offer": (
        "* REPLACE ("
        "CASE WHEN accepted_at <= {c} THEN accepted_at ELSE NULL END AS accepted_at, "
        "CASE WHEN accepted_at <= {c} THEN status ELSE 'OFFERED' END AS status)"
    ),
    "account": (
        "* REPLACE ("
        "CASE WHEN close_date <= {c} THEN close_date ELSE NULL END AS close_date, "
        "CASE WHEN close_date IS NOT NULL AND close_date <= {c} THEN status ELSE 'OPEN' END AS status)"
    ),
    "card": (
        "* REPLACE ("
        "CASE WHEN cancelled_at <= {c} THEN cancelled_at ELSE NULL END AS cancelled_at, "
        "CASE WHEN cancelled_at IS NOT NULL AND cancelled_at <= {c} THEN status ELSE 'ACTIVE' END AS status)"
    ),
    "party_address": (
        "* REPLACE (CASE WHEN valid_to <= {c} THEN valid_to ELSE NULL END AS valid_to)"
    ),
    "party_relationship": (
        "* REPLACE (CASE WHEN valid_to <= {c} THEN valid_to ELSE NULL END AS valid_to)"
    ),
    "account_party_role": (
        "* REPLACE (CASE WHEN valid_to <= {c} THEN valid_to ELSE NULL END AS valid_to)"
    ),
    "offset_link": (
        "* REPLACE (CASE WHEN linked_to <= {c} THEN linked_to ELSE NULL END AS linked_to)"
    ),
    "direct_debit_mandate": (
        "* REPLACE ("
        "CASE WHEN CAST(last_debit_at AS DATE) <= {c} THEN last_debit_at ELSE NULL END AS last_debit_at, "
        "CASE WHEN CAST(last_debit_at AS DATE) <= {c} THEN last_debit_amount_cents ELSE NULL END AS last_debit_amount_cents, "
        "CASE WHEN cancelled_at <= {c} THEN cancelled_at ELSE NULL END AS cancelled_at, "
        "CASE WHEN cancelled_at IS NOT NULL AND cancelled_at <= {c} THEN status ELSE 'ACTIVE' END AS status)"
    ),
    "payment": (
        "* REPLACE ("
        "CASE WHEN CAST(executed_at AS DATE) <= {c} THEN executed_at ELSE NULL END AS executed_at, "
        "CASE WHEN CAST(completed_at AS DATE) <= {c} THEN completed_at ELSE NULL END AS completed_at, "
        "CASE WHEN status = 'COMPLETED' AND CAST(completed_at AS DATE) > {c} THEN 'SCHEDULED' ELSE status END AS status, "
        "CASE WHEN CAST(completed_at AS DATE) <= {c} THEN failure_code ELSE NULL END AS failure_code, "
        "CASE WHEN CAST(completed_at AS DATE) <= {c} THEN failure_reason ELSE NULL END AS failure_reason)"
    ),
    "insurance_policy": (
        "* REPLACE (CASE WHEN end_date <= {c} THEN 'EXPIRED' ELSE 'ACTIVE' END AS status)"
    ),
    "insurance_claim": (
        "* REPLACE ("
        "CASE WHEN settled_at <= {c} THEN settled_at ELSE NULL END AS settled_at, "
        "CASE WHEN settled_at <= {c} THEN status ELSE 'OPEN' END AS status, "
        "CASE WHEN settled_at <= {c} THEN approved_amount_cents ELSE NULL END AS approved_amount_cents)"
    ),
    "guarantee": (
        "* REPLACE ("
        "CASE WHEN released_at <= {c} THEN released_at ELSE NULL END AS released_at, "
        "CASE WHEN released_at IS NOT NULL AND released_at <= {c} THEN status ELSE 'ACTIVE' END AS status)"
    ),
    "security_interest": (
        "* REPLACE ("
        "CASE WHEN released_at <= {c} THEN released_at ELSE NULL END AS released_at, "
        "CASE WHEN released_at IS NOT NULL AND released_at <= {c} THEN status ELSE 'ACTIVE' END AS status)"
    ),
    "complaint": (
        "* REPLACE ("
        "CASE WHEN CAST(closed_at AS DATE) <= {c} THEN closed_at ELSE NULL END AS closed_at, "
        "CASE WHEN CAST(closed_at AS DATE) <= {c} THEN status ELSE 'OPEN' END AS status, "
        "CASE WHEN CAST(closed_at AS DATE) <= {c} THEN outcome_code ELSE NULL END AS outcome_code, "
        "CASE WHEN CAST(closed_at AS DATE) <= {c} THEN compensation_cents ELSE 0 END AS compensation_cents)"
    ),
    "transaction_dispute": (
        "* REPLACE ("
        "CASE WHEN resolved_at <= {c} THEN resolved_at ELSE NULL END AS resolved_at, "
        "CASE WHEN resolved_at <= {c} THEN status ELSE 'OPEN' END AS status, "
        "CASE WHEN resolved_at <= {c} THEN outcome_code ELSE NULL END AS outcome_code, "
        "CASE WHEN resolved_at <= {c} THEN provisional_credit_cents ELSE 0 END AS provisional_credit_cents)"
    ),
    "consent": (
        "* REPLACE ("
        "CASE WHEN CAST(revoked_at AS DATE) <= {c} THEN revoked_at ELSE NULL END AS revoked_at, "
        "CASE WHEN CAST(revoked_at AS DATE) <= {c} THEN 'REVOKED' "
        "WHEN CAST(expires_at AS DATE) <= {c} THEN 'EXPIRED' ELSE 'ACTIVE' END AS status)"
    ),
    "instalment_plan": (
        "* REPLACE ("
        "CASE WHEN start_date + CAST(instalment_count * instalment_interval_days AS INTEGER) < {c} "
        "THEN 'COMPLETED' ELSE 'ACTIVE' END AS status)"
    ),
    "instalment_schedule": (
        "* REPLACE ("
        "CASE WHEN paid_at <= {c} THEN paid_at ELSE NULL END AS paid_at, "
        "CASE WHEN paid_at <= {c} THEN status ELSE 'SCHEDULED' END AS status, "
        "CASE WHEN paid_at <= {c} THEN transaction_id ELSE NULL END AS transaction_id)"
    ),
}

LABEL_CASE_PREDICATE = "CAST(opened_at AS DATE) <= {l}"

LABEL_FILTERS: dict[str, str] = {
    "hardship_case": f"WHERE {LABEL_CASE_PREDICATE}",
    "hardship_account": (
        f"WHERE case_id IN (SELECT case_id FROM src.hardship_case WHERE {LABEL_CASE_PREDICATE})"
    ),
    "hardship_assessment": (
        "WHERE CAST(assessed_at AS DATE) <= {l} AND case_id IN ("
        f"SELECT case_id FROM src.hardship_case WHERE {LABEL_CASE_PREDICATE})"
    ),
    "hardship_arrangement": (
        "WHERE CAST(created_at AS DATE) <= {l} AND case_id IN ("
        f"SELECT case_id FROM src.hardship_case WHERE {LABEL_CASE_PREDICATE})"
    ),
    "hardship_event": (
        "WHERE CAST(event_at AS DATE) <= {l} AND case_id IN ("
        f"SELECT case_id FROM src.hardship_case WHERE {LABEL_CASE_PREDICATE})"
    ),
}

LABEL_TABLES = tuple(LABEL_FILTERS)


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
        task_cutoffs = {
            "train_feature_cutoff": task["feature_cutoff_train"],
            "train_label_horizon": task["label_horizon_train"],
            "test_feature_cutoff": task["feature_cutoff_test"],
            "test_label_horizon": task["label_horizon_test"],
        }
        if any(str(task_cutoffs[key]) != str(temporal[key]) for key in task_cutoffs):
            raise ValueError(f"{task_id}: task cutoffs do not match split")
        if str(task["group_key"]) != str(split["group_key"]):
            raise ValueError(f"{task_id}: task group key does not match split")
        if task_id not in baselines:
            raise ValueError(f"{task_id}: missing baseline config")
    return {"tasks": tasks, "splits": splits, "baselines": baselines}


def _date_sql(value: date | str) -> str:
    parsed = value if isinstance(value, date) else date.fromisoformat(value)
    return f"DATE '{parsed.isoformat()}'"


def build_snapshot(
    source_database: Path,
    output_database: Path,
    cutoff_date: date | str,
    *,
    include_labels: bool = False,
    label_end: date | str | None = None,
) -> dict[str, int]:
    source_path = source_database.resolve()
    output_path = output_database.resolve()
    if source_path == output_path:
        raise ValueError("snapshot output must not overwrite the source database")
    cutoff_value = cutoff_date if isinstance(cutoff_date, date) else date.fromisoformat(cutoff_date)
    cutoff = _date_sql(cutoff_value)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)
    connection = duckdb.connect(str(output_path))
    try:
        connection.execute(
            f"ATTACH '{str(source_path).replace(chr(39), chr(39) * 2)}' AS src (READ_ONLY)"
        )
        counts: dict[str, int] = {}
        statements: list[tuple[str, str, str]] = [(table, "*", "") for table in STATIC_TABLES] + [
            (
                table,
                SNAPSHOT_OVERRIDES.get(table, "*").format(c=cutoff),
                where.format(c=cutoff),
            )
            for table, where in SNAPSHOT_FILTERS.items()
        ]
        if include_labels:
            if label_end is None:
                raise ValueError("label_end is required when include_labels is true")
            label_value = (
                label_end if isinstance(label_end, date) else date.fromisoformat(label_end)
            )
            if label_value <= cutoff_value:
                raise ValueError("label_end must be after the feature cutoff")
            end = _date_sql(label_value)
            statements.extend(
                (table, "*", where.format(l=end)) for table, where in LABEL_FILTERS.items()
            )
        for table, select_sql, where in statements:
            connection.execute(
                f'CREATE TABLE "{table}" AS SELECT {select_sql} FROM src."{table}" {where}'
            )
            counts[table] = int(fetch_scalar(connection, f'SELECT COUNT(*) FROM "{table}"'))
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
    false_positives = 0
    precision_sum = 0.0
    index = 0
    while index < len(ranked):
        score = ranked[index][0]
        group_size = 0
        group_positives = 0
        while index < len(ranked) and ranked[index][0] == score:
            if ranked[index][1] == 1:
                group_positives += 1
            group_size += 1
            index += 1
        true_positives += group_positives
        false_positives += group_size - group_positives
        precision_sum += (true_positives / (true_positives + false_positives)) * group_positives
    return precision_sum / positives


def brier_score(labels: list[int], scores: list[float]) -> float | None:
    if not labels:
        return None
    return sum((score - label) ** 2 for score, label in zip(scores, labels, strict=True)) / len(
        labels
    )


def regression_metrics(labels: list[float], predictions: list[float]) -> dict[str, float | None]:
    if not labels:
        return {"mae": None, "mape": None, "rmse": None}
    errors = [label - prediction for label, prediction in zip(labels, predictions, strict=True)]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = (sum(error * error for error in errors) / len(errors)) ** 0.5
    mape_values = [
        abs(error) / abs(label) for error, label in zip(errors, labels, strict=True) if label != 0
    ]
    mape = sum(mape_values) / len(mape_values) if mape_values else None
    return {"mae": mae, "mape": mape, "rmse": rmse}


def evaluate_predictions(
    task: dict[str, Any], labels: list[int] | list[float], predictions: list[float]
) -> dict[str, float | None]:
    metrics = set(task["metrics"])
    if not metrics:
        raise ValueError("task metrics must not be empty")
    classification = {"auroc", "pr_auc", "brier"}
    regression = {"mae", "mape", "rmse"}
    if metrics <= classification:
        binary_labels = [int(label) for label in labels]
        computed = {
            "auroc": auroc(binary_labels, predictions),
            "pr_auc": average_precision(binary_labels, predictions),
            "brier": brier_score(binary_labels, predictions),
        }
        return {key: value for key, value in computed.items() if key in metrics}
    if metrics <= regression:
        computed = regression_metrics(
            [float(label) for label in labels],
            [float(prediction) for prediction in predictions],
        )
        return {key: value for key, value in computed.items() if key in metrics}
    raise ValueError(f"unsupported metric mix: {sorted(metrics)}")
