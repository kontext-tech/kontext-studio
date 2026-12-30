from __future__ import annotations

from dataclasses import replace

import duckdb
from banking_data.generator import generate_dataset
from banking_data.profiles import STANDARD
from banking_data.schema import apply_schema
from banking_data.validation import validate_dataset

SMALL_STANDARD = replace(
    STANDARD,
    customers=40,
    accounts=60,
    history_months=12,
    application_range=(10, 20),
    hardship_range=(2, 4),
)


def test_standard_path_populates_core_activity_and_auxiliary_tables() -> None:
    connection = duckdb.connect()
    apply_schema(connection)
    summary = generate_dataset(connection, SMALL_STANDARD, 20261130)
    invariants = validate_dataset(connection)
    assert all(value == 0 for value in invariants.values())
    expected_tables = {
        "payee",
        "direct_debit_mandate",
        "scheduled_payment",
        "scheduled_payment_leg",
        "payment",
        "card_statement",
        "loan_repayment_schedule",
        "loan_repayment_allocation",
        "transaction_component",
        "transaction_dispute",
    }
    empty = {
        table
        for table in expected_tables
        if connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] == 0
    }
    assert empty == set()
    assert (
        connection.execute("SELECT COUNT(*) FROM transaction WHERE status = 'PENDING'").fetchone()[
            0
        ]
        > 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM account_balance_daily WHERE pending_hold_cents > 0"
        ).fetchone()[0]
        > 0
    )
    assert summary["profile"] == "standard"
