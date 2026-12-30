from __future__ import annotations

import duckdb
from banking_test_data.generator import generate_dataset
from banking_test_data.profiles import SMOKE
from banking_test_data.schema import apply_schema
from banking_test_data.validation import validate_dataset


def test_phase3_service_consent_and_instalments() -> None:
    connection = duckdb.connect()
    apply_schema(connection)
    summary = generate_dataset(connection, SMOKE, 20261130)
    invariants = validate_dataset(connection)
    assert all(value == 0 for value in invariants.values())
    counts = summary["logical_counts"]
    assert counts["complaint"] > 0
    assert counts["transaction_dispute"] > 0
    assert counts["consent"] > 0
    assert counts["consent_account"] > 0
    assert counts["instalment_plan"] > 0
    assert counts["instalment_schedule"] > 0
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM consent_account WHERE external_account_ref IS NOT NULL"
        ).fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM transaction_dispute WHERE transaction_id IS NOT NULL"
        ).fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            """
            SELECT COUNT(*)
            FROM consent
            WHERE status = 'ACTIVE'
              AND expires_at < (
                  SELECT CAST(value AS TIMESTAMP) FROM dataset_metadata WHERE key = 'as_of_date'
              )
            """
        ).fetchone()[0]
        == 0
    )
