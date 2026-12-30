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

FUNDED_APPLICATIONS = """
SELECT COUNT(*)
FROM application
WHERE status = 'FUNDED' AND resulting_account_id IS NULL
"""

FUNDED_APPLICATION_LINKS = """
SELECT COUNT(*)
FROM application a
JOIN account ac ON ac.account_id = a.resulting_account_id
WHERE a.status = 'FUNDED'
  AND a.application_type <> 'CREDIT_LIMIT_INCREASE'
  AND (ac.opened_by_application_id IS NULL OR ac.opened_by_application_id <> a.application_id)
"""

HARDSHIP_ARRANGEMENT_LINKS = """
SELECT COUNT(*)
FROM hardship_arrangement a
LEFT JOIN hardship_account ha
  ON ha.case_id = a.case_id AND ha.account_id = a.account_id
WHERE ha.case_id IS NULL
"""

INSURANCE_POLICY_DOMAIN = """
SELECT COUNT(*)
FROM insurance_policy p
JOIN product pr ON pr.product_id = p.product_id
WHERE pr.domain <> 'INSURANCE'
"""

INSTALMENT_TOTALS = """
SELECT COUNT(*)
FROM (
    SELECT p.plan_id
    FROM instalment_plan p
    JOIN instalment_schedule s ON s.plan_id = p.plan_id
    GROUP BY p.plan_id, p.principal_cents, p.plan_charge_cents
    HAVING SUM(s.amount_due_cents) <> p.principal_cents + p.plan_charge_cents
)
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
    ("funded_applications", FUNDED_APPLICATIONS),
    ("funded_application_links", FUNDED_APPLICATION_LINKS),
    ("hardship_arrangement_links", HARDSHIP_ARRANGEMENT_LINKS),
    ("insurance_policy_domain", INSURANCE_POLICY_DOMAIN),
    ("instalment_totals", INSTALMENT_TOTALS),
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
