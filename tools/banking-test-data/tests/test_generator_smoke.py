from __future__ import annotations

import duckdb
from banking_test_data.generator import generate_dataset
from banking_test_data.manifest import logical_hash
from banking_test_data.profiles import SMOKE
from banking_test_data.schema import apply_schema
from banking_test_data.validation import validate_dataset


def _generate(seed: int):
    connection = duckdb.connect()
    apply_schema(connection)
    summary = generate_dataset(connection, SMOKE, seed)
    invariants = validate_dataset(connection)
    return connection, summary, invariants


def test_smoke_dataset_generates_and_reconciles() -> None:
    connection, summary, invariants = _generate(20261130)
    assert summary["customers"] == 300
    assert summary["accounts"] == 450
    assert 25_000 <= summary["transactions"] <= 50_000
    assert summary["daily_balances"] > 0
    assert summary["monthly_balances"] > 0
    assert all(value == 0 for value in invariants.values())
    assert connection.execute("SELECT COUNT(*) FROM account").fetchone()[0] == 450
    assert connection.execute("SELECT COUNT(*) FROM loan_repayment_allocation").fetchone()[0] > 0
    assert connection.execute("SELECT COUNT(*) FROM card_statement").fetchone()[0] > 0
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM payment WHERE payment_type = 'SALARY' AND from_account_id IS NULL"
        ).fetchone()[0]
        > 0
    )


def test_smoke_status_and_enum_distributions() -> None:
    connection, _, _ = _generate(20261130)

    def values(sql: str) -> set[str]:
        return {str(row[0]) for row in connection.execute(sql).fetchall()}

    assert values("SELECT DISTINCT status FROM party") >= {
        "ACTIVE",
        "INACTIVE",
        "DECEASED",
        "DISSOLVED",
    }
    assert values("SELECT DISTINCT status FROM customer") == {
        "ACTIVE",
        "DORMANT",
        "SUSPENDED",
        "CLOSED",
    }
    assert values("SELECT DISTINCT status FROM account") == {
        "OPEN",
        "CLOSED",
        "SUSPENDED",
        "PENDING",
    }
    assert values("SELECT DISTINCT status FROM card") >= {"ACTIVE", "BLOCKED", "CANCELLED"}
    assert values("SELECT DISTINCT status FROM payment") == {
        "SCHEDULED",
        "PROCESSING",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "REVERSED",
    }
    assert values("SELECT DISTINCT status FROM scheduled_payment") == {
        "ACTIVE",
        "INACTIVE",
        "SKIP",
        "COMPLETED",
        "CANCELLED",
    }
    assert values("SELECT DISTINCT recurrence_type FROM scheduled_payment") == {
        "WEEKLY",
        "FORTNIGHTLY",
        "MONTHLY",
        "QUARTERLY",
        "ANNUALLY",
    }
    assert values("SELECT DISTINCT payment_type FROM scheduled_payment") == {
        "BPAY",
        "INTERNAL_TRANSFER",
    }
    assert values("SELECT DISTINCT status FROM direct_debit_mandate") == {
        "ACTIVE",
        "CANCELLED",
    }
    assert values("SELECT DISTINCT status FROM payee") == {"ACTIVE", "INACTIVE"}
    assert values("SELECT DISTINCT contact_type FROM party_contact") == {
        "MOBILE",
        "PHONE",
        "EMAIL",
    }
    assert values("SELECT DISTINCT premium_frequency FROM insurance_policy") == {
        "MONTHLY",
        "QUARTERLY",
        "ANNUALLY",
    }
    assert values("SELECT DISTINCT status FROM transaction") == {
        "POSTED",
        "PENDING",
        "CANCELLED",
    }


def test_smoke_hash_is_deterministic_and_seed_sensitive() -> None:
    first, _, first_invariants = _generate(20261130)
    second, _, second_invariants = _generate(20261130)
    other, _, other_invariants = _generate(20261131)
    assert all(
        value == 0
        for value in (
            *first_invariants.values(),
            *second_invariants.values(),
            *other_invariants.values(),
        )
    )
    assert logical_hash(first) == logical_hash(second)
    assert logical_hash(first) != logical_hash(other)
