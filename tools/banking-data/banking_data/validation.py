"""Invariant checks for the generated banking dataset."""

from __future__ import annotations

from duckdb import DuckDBPyConnection

LEDGER_DAILY_RECONCILIATION = """
WITH posted AS (
    SELECT account_id, posting_date AS balance_date, SUM(amount_cents) AS net
    FROM transaction
    WHERE status = 'POSTED'
    GROUP BY account_id, posting_date
)
SELECT COUNT(*)
FROM account_balance_daily b
LEFT JOIN posted p ON p.account_id = b.account_id AND p.balance_date = b.balance_date
WHERE b.closing_balance_cents <> b.opening_balance_cents + COALESCE(p.net, 0)
"""

DAILY_CONTINUITY = """
SELECT COUNT(*)
FROM (
    SELECT
        account_id,
        opening_balance_cents,
        LAG(closing_balance_cents) OVER (PARTITION BY account_id ORDER BY balance_date) AS previous_closing
    FROM account_balance_daily
) t
WHERE previous_closing IS NOT NULL AND opening_balance_cents <> previous_closing
"""

AVAILABLE_BALANCE = """
SELECT COUNT(*) FROM account_balance_daily WHERE available_balance_cents < 0
"""

ACCOUNT_HOLDERS = """
SELECT COUNT(*)
FROM account a
LEFT JOIN account_party_role r ON r.account_id = a.account_id AND r.role = 'PRIMARY_HOLDER' AND r.is_primary
WHERE r.account_id IS NULL
"""

PAYMENT_SOURCES = """
SELECT COUNT(*)
FROM payment
WHERE payment_type IN (
    'INTERNAL_TRANSFER', 'DIRECT_DEBIT', 'CARD_PAYMENT', 'LOAN_REPAYMENT', 'LOAN_DRAWDOWN'
)
AND from_account_id IS NULL
"""

PAID_SCHEDULE_ALLOCATIONS = """
SELECT COUNT(*)
FROM loan_repayment_schedule s
LEFT JOIN loan_repayment_allocation a ON a.schedule_id = s.schedule_id
WHERE s.status = 'PAID' AND a.allocation_id IS NULL
"""

ALLOCATION_TOTALS = """
SELECT COUNT(*)
FROM loan_repayment_allocation
WHERE total_cents <> principal_cents + interest_cents + fees_cents + extra_cents
"""

PAYMENT_DESTINATIONS = """
SELECT COUNT(*)
FROM payment
WHERE (to_account_id IS NOT NULL AND payee_id IS NOT NULL)
   OR (to_account_id IS NULL AND payee_id IS NULL)
"""

CHECKS: tuple[tuple[str, str], ...] = (
    ("ledger_daily_reconciliation", LEDGER_DAILY_RECONCILIATION),
    ("daily_continuity", DAILY_CONTINUITY),
    ("available_balance_non_negative", AVAILABLE_BALANCE),
    ("account_primary_holder", ACCOUNT_HOLDERS),
    ("payment_sources", PAYMENT_SOURCES),
    ("payment_destinations", PAYMENT_DESTINATIONS),
    ("paid_schedule_allocations", PAID_SCHEDULE_ALLOCATIONS),
    ("allocation_totals", ALLOCATION_TOTALS),
)


def validate_dataset(connection: DuckDBPyConnection) -> dict[str, int]:
    results: dict[str, int] = {}
    failures: list[str] = []
    for name, sql in CHECKS:
        count = int(connection.execute(sql).fetchone()[0])
        results[name] = count
        if count:
            failures.append(f"{name}={count}")
    if failures:
        raise ValueError("dataset invariants failed: " + ", ".join(failures))
    return results
