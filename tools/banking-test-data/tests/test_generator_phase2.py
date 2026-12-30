from __future__ import annotations

import duckdb
from banking_test_data.generator import generate_dataset
from banking_test_data.profiles import SMOKE
from banking_test_data.schema import apply_schema
from banking_test_data.validation import validate_dataset


def test_phase2_origination_hardship_and_insurance() -> None:
    connection = duckdb.connect()
    apply_schema(connection)
    summary = generate_dataset(connection, SMOKE, 20261130)
    invariants = validate_dataset(connection)
    assert all(value == 0 for value in invariants.values())
    counts = summary["logical_counts"]
    assert 40 <= counts["application"] <= 70
    assert counts["application_party"] > 0
    assert counts["application_assessment"] > 0
    assert counts["collateral"] > 0
    assert counts["security_interest"] > 0
    assert 8 <= counts["hardship_case"] <= 15
    assert counts["hardship_arrangement"] > 0
    assert counts["insurance_policy"] > 0
    assert counts["insurance_claim"] > 0
    assert (
        connection.execute("SELECT COUNT(*) FROM application WHERE status = 'FUNDED'").fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM account WHERE opened_by_application_id IS NOT NULL"
        ).fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM loan_repayment_schedule WHERE hardship_arrangement_id IS NOT NULL"
        ).fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM payment WHERE hardship_arrangement_id IS NOT NULL"
        ).fetchone()[0]
        > 0
    )
    assert (
        connection.execute(
            """
            SELECT COUNT(*)
            FROM application_assessment a
            JOIN application p USING (application_id)
            WHERE a.assessed_at < p.submitted_at
            """
        ).fetchone()[0]
        == 0
    )
    assert (
        connection.execute(
            """
            SELECT COUNT(*)
            FROM collateral c
            JOIN security_interest s ON s.collateral_id = c.collateral_id
            JOIN application a ON a.application_id = s.application_id
            WHERE a.application_type = 'PERSONAL_LOAN'
              AND NOT EXISTS (
                  SELECT 1
                  FROM personal_loan_application p
                  WHERE p.application_id = a.application_id AND p.is_secured
              )
            """
        ).fetchone()[0]
        == 0
    )
