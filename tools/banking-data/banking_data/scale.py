"""Set-based activity and balance generation for the standard profile.

The detailed smoke generator keeps rows in Python for rich linkage. For the
25k-customer/60-month standard profile, transactions and daily balances are
generated with DuckDB set operations so the full profile can meet its volume
targets without holding every row in Python memory.
"""

from __future__ import annotations

from datetime import date

from duckdb import DuckDBPyConnection

from .profiles import Profile


def _date_literal(value: date) -> str:
    return f"DATE '{value.isoformat()}'"


def generate_standard_activity(connection: DuckDBPyConnection, profile: Profile) -> dict[str, int]:
    as_of = _date_literal(profile.as_of_date)
    history_start = _date_literal(profile.history_start)

    connection.execute(
        """
        INSERT INTO transaction (
            transaction_id, account_id, type_code, status, amount_cents, currency,
            description, reference, posting_date, value_date, execution_at,
            merchant_id, payee_id, counterparty_account_id, card_id, payment_id,
            instalment_plan_id, channel, category_code, fee_id, biller_code, crn,
            end_to_end_id, purpose_code, npp_service, reversal_of_transaction_id
        )
        SELECT
            'STXN-' || a.account_id || '-INIT',
            a.account_id,
            CASE WHEN p.category = 'TERM_DEPOSITS' THEN 'INTERNAL_TRANSFER_IN' ELSE 'LOAN_DRAWDOWN_OUT' END,
            'POSTED',
            CASE WHEN p.category = 'TERM_DEPOSITS' THEN td.principal_cents ELSE -la.original_principal_cents END,
            'AUD',
            CASE WHEN p.category = 'TERM_DEPOSITS' THEN 'Term deposit placement' ELSE 'Loan drawdown' END,
            'REF-' || a.account_id,
            a.open_date,
            a.open_date,
            NULL, NULL, NULL, NULL, NULL, NULL, NULL,
            'INTERNAL',
            CASE WHEN p.category = 'TERM_DEPOSITS' THEN 'TERM_DEPOSIT' ELSE 'LOAN' END,
            NULL, NULL, NULL, NULL, NULL, NULL, NULL
        FROM account a
        JOIN product p ON p.product_id = a.product_id
        LEFT JOIN term_deposit td ON td.account_id = a.account_id
        LEFT JOIN loan_account la ON la.account_id = a.account_id
        WHERE p.category IN ('TERM_DEPOSITS', 'PERS_LOANS', 'RESIDENTIAL_MORTGAGES', 'BUSINESS_LOANS')
          AND ((p.category = 'TERM_DEPOSITS' AND td.account_id IS NOT NULL)
            OR (p.category <> 'TERM_DEPOSITS' AND la.account_id IS NOT NULL))
        """
    )

    connection.execute(
        f"""
        INSERT INTO transaction (
            transaction_id, account_id, type_code, status, amount_cents, currency,
            description, reference, posting_date, value_date, execution_at,
            merchant_id, payee_id, counterparty_account_id, card_id, payment_id,
            instalment_plan_id, channel, category_code, fee_id, biller_code, crn,
            end_to_end_id, purpose_code, npp_service, reversal_of_transaction_id
        )
        WITH account_events AS (
            SELECT
                a.account_id,
                a.open_date,
                a.product_id,
                p.category,
                GREATEST(a.open_date, {history_start}) AS start_date,
                CASE a.product_id
                    WHEN 'PROD-TXN-01' THEN 8
                    WHEN 'PROD-SAV-01' THEN 2
                    WHEN 'PROD-CC-01' THEN 3
                    WHEN 'PROD-CC-02' THEN 3
                    WHEN 'PROD-OD-01' THEN 1
                    ELSE 0
                END AS events_per_month
            FROM account a
            JOIN product p ON p.product_id = a.product_id
            WHERE p.category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'CRED_AND_CHRG_CARDS', 'OVERDRAFTS')
        ),
        months AS (
            SELECT
                ae.*,
                CAST(date_trunc('month', start_date) + INTERVAL (m.month_no - 1) MONTH AS DATE) AS month_start,
                m.month_no
            FROM account_events ae
            CROSS JOIN generate_series(
                1,
                date_diff('month', date_trunc('month', start_date), {as_of}) + 1
            ) AS m(month_no)
            WHERE ae.events_per_month > 0
        ),
        events AS (
            SELECT
                months.*,
                e.event_no,
                hash(
                    account_id || '|' || CAST(month_no AS VARCHAR) || '|' || CAST(e.event_no AS VARCHAR)
                ) AS h
            FROM months
            CROSS JOIN generate_series(1, events_per_month) AS e(event_no)
        ),
        merchants AS (
            SELECT merchant_id, ROW_NUMBER() OVER (ORDER BY merchant_id) - 1 AS rn, COUNT(*) OVER () AS n
            FROM merchant
        ),
        typed AS (
            SELECT
                events.*,
                CASE
                    WHEN product_id = 'PROD-TXN-01' AND event_no = 1 THEN 'SALARY'
                    WHEN product_id = 'PROD-TXN-01' AND event_no BETWEEN 2 AND 5 THEN 'CARD_PURCHASE'
                    WHEN product_id = 'PROD-TXN-01' AND event_no BETWEEN 6 AND 8 THEN 'DIRECT_DEBIT'
                    WHEN product_id = 'PROD-SAV-01' AND event_no = 1 THEN 'INTEREST_PAID'
                    WHEN product_id = 'PROD-SAV-01' THEN 'INTERNAL_TRANSFER_IN'
                    WHEN product_id IN ('PROD-CC-01', 'PROD-CC-02') THEN 'CARD_PURCHASE'
                    WHEN product_id = 'PROD-OD-01' THEN 'CARD_PURCHASE'
                    ELSE 'OTHER'
                END AS type_code
            FROM events
        )
        SELECT
            'STXN-' || account_id || '-' || LPAD(CAST(month_no AS VARCHAR), 3, '0') || '-' || LPAD(CAST(event_no AS VARCHAR), 2, '0'),
            account_id,
            type_code,
            'POSTED',
            CASE
                WHEN product_id = 'PROD-TXN-01' AND event_no = 1 THEN 250000 + CAST(h % 600000 AS BIGINT)
                WHEN product_id = 'PROD-TXN-01' AND event_no BETWEEN 2 AND 5 THEN -(500 + CAST(h % 20000 AS BIGINT))
                WHEN product_id = 'PROD-TXN-01' THEN -(5000 + CAST(h % 45000 AS BIGINT))
                WHEN product_id = 'PROD-SAV-01' AND event_no = 1 THEN 100 + CAST(h % 5000 AS BIGINT)
                WHEN product_id = 'PROD-SAV-01' THEN 5000 + CAST(h % 50000 AS BIGINT)
                WHEN product_id IN ('PROD-CC-01', 'PROD-CC-02') THEN -(500 + CAST(h % 25000 AS BIGINT))
                WHEN product_id = 'PROD-OD-01' THEN -(1000 + CAST(h % 20000 AS BIGINT))
                ELSE 0
            END,
            'AUD',
            'Synthetic transaction',
            'REF-' || account_id || '-' || CAST(month_no AS VARCHAR) || '-' || CAST(event_no AS VARCHAR),
            LEAST({as_of}, GREATEST(start_date, month_start + CAST(event_no * 3 AS INTEGER))),
            LEAST({as_of}, GREATEST(start_date, month_start + CAST(event_no * 3 AS INTEGER))),
            NULL,
            CASE
                WHEN product_id IN ('PROD-CC-01', 'PROD-CC-02') OR (product_id = 'PROD-TXN-01' AND event_no BETWEEN 2 AND 5)
                    THEN m.merchant_id
                ELSE NULL
            END,
            NULL, NULL, NULL, NULL, NULL,
            CASE
                WHEN type_code = 'SALARY' THEN 'NPP'
                WHEN type_code = 'CARD_PURCHASE' THEN 'CARD'
                WHEN type_code = 'DIRECT_DEBIT' THEN 'DIRECT_DEBIT'
                ELSE 'INTERNAL'
            END,
            CASE
                WHEN type_code = 'SALARY' THEN 'SALARY'
                WHEN type_code = 'CARD_PURCHASE' THEN 'CARD_PURCHASE'
                WHEN type_code = 'DIRECT_DEBIT' THEN 'UTILITIES'
                WHEN type_code = 'INTEREST_PAID' THEN 'INTEREST'
                ELSE 'TRANSFER'
            END,
            NULL, NULL, NULL, NULL, NULL, NULL, NULL
        FROM typed
        LEFT JOIN merchants m ON m.rn = CAST(h % CAST(m.n AS UBIGINT) AS BIGINT)
        """
    )

    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_account_state AS
        SELECT
            a.account_id,
            a.product_id,
            p.category,
            GREATEST(a.open_date, {history_start}) AS first_day,
            CASE
                WHEN a.open_date < {history_start} AND p.product_id = 'PROD-TXN-01' THEN
                    CASE WHEN a.ownership_type = 'BUSINESS' THEN 1000000 + CAST(hash(a.account_id) % 20000000 AS BIGINT)
                         ELSE 200000 + CAST(hash(a.account_id) % 1500000 AS BIGINT) END
                ELSE 0
            END AS initial_balance_cents,
            COALESCE((
                SELECT alh.credit_limit_cents
                FROM account_limit_history alh
                WHERE alh.account_id = a.account_id
                ORDER BY alh.effective_from
                LIMIT 1
            ), 0) AS limit_cents
        FROM account a
        JOIN product p ON p.product_id = a.product_id
        """
    )

    connection.execute(
        f"""
        INSERT INTO account_balance_daily (
            account_id, balance_date, opening_balance_cents, closing_balance_cents,
            available_balance_cents, credit_limit_cents, redraw_available_cents,
            pending_hold_cents, accrued_interest_cents, arrears_amount_cents,
            days_past_due, is_overdrawn, is_over_limit
        )
        WITH calendar AS (
            SELECT
                s.account_id, s.category, s.initial_balance_cents, s.limit_cents,
                CAST(gs AS DATE) AS balance_date
            FROM std_account_state s
            CROSS JOIN generate_series(s.first_day, {as_of}, INTERVAL 1 DAY) AS t(gs)
        ),
        tx AS (
            SELECT account_id, posting_date, SUM(amount_cents) AS net
            FROM transaction
            WHERE status = 'POSTED'
            GROUP BY account_id, posting_date
        ),
        joined AS (
            SELECT c.*, COALESCE(tx.net, 0) AS net
            FROM calendar c
            LEFT JOIN tx ON tx.account_id = c.account_id AND tx.posting_date = c.balance_date
        ),
        closing AS (
            SELECT
                joined.*,
                initial_balance_cents + SUM(net) OVER (
                    PARTITION BY account_id ORDER BY balance_date
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS closing_balance_cents
            FROM joined
        ),
        with_opening AS (
            SELECT
                *,
                LAG(closing_balance_cents, 1, initial_balance_cents) OVER (
                    PARTITION BY account_id ORDER BY balance_date
                ) AS opening_balance_cents
            FROM closing
        )
        SELECT
            account_id,
            balance_date,
            opening_balance_cents,
            closing_balance_cents,
            CASE
                WHEN category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'TERM_DEPOSITS')
                    THEN GREATEST(closing_balance_cents, 0)
                ELSE GREATEST(0, limit_cents + closing_balance_cents)
            END,
            CASE WHEN category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS') THEN limit_cents ELSE 0 END,
            0, 0, 0, 0, 0,
            category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'TERM_DEPOSITS') AND closing_balance_cents < 0,
            category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS') AND -closing_balance_cents > limit_cents
        FROM with_opening
        """
    )

    connection.execute(
        """
        INSERT INTO account_balance_monthly (
            account_id, month_end_date, closing_balance_cents, average_daily_balance_cents,
            total_credits_cents, total_debits_cents, interest_charged_cents,
            interest_paid_cents, fees_cents, minimum_payment_cents, days_past_due,
            limit_utilization_bps
        )
        SELECT
            d.account_id,
            CAST(last_day(MIN(d.balance_date)) AS DATE) AS month_end_date,
            ARG_MAX(d.closing_balance_cents, d.balance_date),
            CAST(ROUND(AVG(d.closing_balance_cents)) AS BIGINT),
            COALESCE(SUM(GREATEST(d.closing_balance_cents - d.opening_balance_cents, 0)), 0),
            COALESCE(SUM(GREATEST(d.opening_balance_cents - d.closing_balance_cents, 0)), 0),
            0, 0, 0, 0, 0,
            CASE
                WHEN s.limit_cents > 0 AND s.category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS')
                    THEN CAST(ROUND(ABS(LEAST(ARG_MAX(d.closing_balance_cents, d.balance_date), 0)) / s.limit_cents * 10000) AS INTEGER)
                ELSE NULL
            END
        FROM account_balance_daily d
        JOIN std_account_state s ON s.account_id = d.account_id
        GROUP BY d.account_id, date_trunc('month', d.balance_date), s.limit_cents, s.category
        """
    )

    transaction_count = int(connection.execute("SELECT COUNT(*) FROM transaction").fetchone()[0])
    daily_count = int(
        connection.execute("SELECT COUNT(*) FROM account_balance_daily").fetchone()[0]
    )
    monthly_count = int(
        connection.execute("SELECT COUNT(*) FROM account_balance_monthly").fetchone()[0]
    )
    return {
        "transactions": transaction_count,
        "daily_balances": daily_count,
        "monthly_balances": monthly_count,
    }
