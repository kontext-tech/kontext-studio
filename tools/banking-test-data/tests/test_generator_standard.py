from __future__ import annotations

from dataclasses import replace
from datetime import date

import duckdb
from banking_test_data.generator import generate_dataset
from banking_test_data.profiles import STANDARD
from banking_test_data.schema import apply_schema
from banking_test_data.validation import validate_dataset

SMALL_STANDARD = replace(
    STANDARD,
    customers=60,
    accounts=90,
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
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM scheduled_payment_leg WHERE amount_cents <= 0"
        ).fetchone()[0]
        == 0
    )
    assert (
        connection.execute("SELECT COUNT(*) FROM consent WHERE status = 'ACTIVE'").fetchone()[0] > 0
    )
    assert (
        connection.execute(
            """
            SELECT COUNT(*)
            FROM account_limit_history h
            JOIN account a USING (account_id)
            WHERE h.effective_from < a.open_date
            """
        ).fetchone()[0]
        == 0
    )
    dispute_statuses = {
        row[0]
        for row in connection.execute("SELECT DISTINCT status FROM transaction_dispute").fetchall()
    }
    assert {"OPEN", "CLOSED"} <= dispute_statuses
    assert summary["profile"] == "standard"


def test_standard_profile_clamps_mid_month_balances_and_statements() -> None:
    as_of = date(2026, 11, 15)
    mid_month = replace(SMALL_STANDARD, as_of_date=as_of)
    connection = duckdb.connect()
    apply_schema(connection)
    generate_dataset(connection, mid_month, 20261130)
    assert all(value == 0 for value in validate_dataset(connection).values())
    assert (
        connection.execute("SELECT MAX(month_end_date) FROM account_balance_monthly").fetchone()[0]
        <= as_of
    )
    assert (
        connection.execute("SELECT MAX(statement_end) FROM card_statement").fetchone()[0] <= as_of
    )
