"""Set-based activity and balance generation for the standard profile.

The detailed smoke generator keeps rows in Python for rich linkage. For the
25k-customer/60-month standard profile, transactions and daily balances are
generated with DuckDB set operations so the full profile can meet its volume
targets without holding every row in Python memory.
"""

from __future__ import annotations

from datetime import date, timedelta

from duckdb import DuckDBPyConnection

from .db import fetch_scalar
from .profiles import Profile


def _date_literal(value: date) -> str:
    return f"DATE '{value.isoformat()}'"


def _seed_hash_sql(seed: int, *parts: str) -> str:
    return f"abs(md5_number({seed}::VARCHAR || '|' || " + " || '|' || ".join(parts) + "))"


def generate_standard_activity(
    connection: DuckDBPyConnection, profile: Profile, seed: int
) -> dict[str, int]:
    as_of = _date_literal(profile.as_of_date)
    history_start = _date_literal(profile.history_start)
    _create_support_tables(connection, seed, as_of, history_start)
    _insert_initial_transactions(connection)
    _create_monthly_events(connection, seed, as_of, history_start)
    _insert_payment_setup(connection, seed, as_of)
    _insert_salary_and_direct_debit_payments(connection, seed)
    _insert_monthly_transactions(connection)
    _link_account_transfers(connection)
    _insert_card_payments(connection, as_of, history_start)
    _insert_exception_payments(connection, seed, as_of)
    delinquency_start, delinquency_span = _delinquency_window(profile)
    _insert_delinquency(
        connection,
        seed,
        as_of,
        _date_literal(delinquency_start),
        delinquency_span,
    )
    _insert_loan_repayments(connection, as_of)
    _insert_pending_transactions(connection, seed, as_of)
    _insert_cancelled_transactions(connection, seed, as_of)
    _insert_balances(connection, as_of)
    _insert_monthly_balances(connection, as_of)
    _insert_card_statements(connection)
    _insert_transaction_disputes(connection, seed, as_of)

    return {
        "transactions": _table_count(connection, "transaction"),
        "daily_balances": _table_count(connection, "account_balance_daily"),
        "monthly_balances": _table_count(connection, "account_balance_monthly"),
    }


def _table_count(connection: DuckDBPyConnection, table: str) -> int:
    return int(fetch_scalar(connection, f'SELECT COUNT(*) FROM "{table}"'))


def _delinquency_window(profile: Profile) -> tuple[date, int]:
    start = max(
        profile.history_start + timedelta(days=60),
        profile.as_of_date - timedelta(days=395),
    )
    latest_cutoff = profile.as_of_date - timedelta(days=120)
    span = max(1, (latest_cutoff - start).days)
    return start, span


def _create_support_tables(
    connection: DuckDBPyConnection, seed: int, as_of: str, history_start: str
) -> None:
    connection.execute(
        """
        CREATE OR REPLACE TEMP TABLE std_funding_accounts AS
        SELECT party_id, account_id AS funding_account_id
        FROM (
            SELECT
                r.party_id,
                r.account_id,
                ROW_NUMBER() OVER (PARTITION BY r.party_id ORDER BY r.account_id) AS rn
            FROM account_party_role r
            JOIN account a ON a.account_id = r.account_id
            WHERE r.role = 'PRIMARY_HOLDER'
              AND r.is_primary
              AND a.product_id = 'PROD-TXN-01'
              AND a.status = 'OPEN'
        )
        WHERE rn = 1
        """
    )
    initial_balance = _seed_hash_sql(seed, "'balance'", "a.account_id")
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_account_state AS
        SELECT
            a.account_id,
            a.product_id,
            p.category,
            a.open_date,
            a.close_date,
            a.status,
            a.ownership_type,
            r.party_id,
            fa.funding_account_id,
            GREATEST(a.open_date, {history_start}) AS first_day,
            LEAST({as_of}, COALESCE(a.close_date, {as_of})) AS last_day,
            CASE
                WHEN a.open_date < {history_start} AND p.product_id = 'PROD-TXN-01' THEN
                    CASE
                        WHEN a.ownership_type = 'BUSINESS'
                            THEN 1000000 + CAST({initial_balance} % 20000000 AS BIGINT)
                        ELSE 200000 + CAST({initial_balance} % 1500000 AS BIGINT)
                    END
                ELSE 0
            END AS initial_balance_cents,
            COALESCE((
                SELECT alh.credit_limit_cents
                FROM account_limit_history alh
                WHERE alh.account_id = a.account_id
                ORDER BY alh.effective_from DESC
                LIMIT 1
            ), 0) AS limit_cents
        FROM account a
        JOIN product p ON p.product_id = a.product_id
        LEFT JOIN account_party_role r
            ON r.account_id = a.account_id
           AND r.role = 'PRIMARY_HOLDER'
           AND r.is_primary
        LEFT JOIN std_funding_accounts fa ON fa.party_id = r.party_id
        WHERE a.status <> 'PENDING'
          AND GREATEST(a.open_date, {history_start}) <= LEAST(
              {as_of}, COALESCE(a.close_date, {as_of})
          )
        """
    )


def _insert_initial_transactions(connection: DuckDBPyConnection) -> None:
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
            CASE
                WHEN p.category = 'TERM_DEPOSITS' THEN 'INTERNAL_TRANSFER_IN'
                ELSE 'LOAN_DRAWDOWN_OUT'
            END,
            'POSTED',
            CASE
                WHEN p.category = 'TERM_DEPOSITS' THEN td.principal_cents
                ELSE -la.original_principal_cents
            END,
            'AUD',
            CASE
                WHEN p.category = 'TERM_DEPOSITS' THEN 'Term deposit placement'
                ELSE 'Loan drawdown'
            END,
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
        WHERE p.category IN (
            'TERM_DEPOSITS', 'PERS_LOANS', 'RESIDENTIAL_MORTGAGES', 'BUSINESS_LOANS'
        )
          AND (
              (p.category = 'TERM_DEPOSITS' AND td.account_id IS NOT NULL)
              OR (p.category <> 'TERM_DEPOSITS' AND la.account_id IS NOT NULL)
          )
        """
    )


def _create_monthly_events(
    connection: DuckDBPyConnection, seed: int, as_of: str, history_start: str
) -> None:
    event_hash = _seed_hash_sql(
        seed,
        "'transaction'",
        "account_id",
        "CAST(month_no AS VARCHAR)",
        "CAST(e.event_no AS VARCHAR)",
    )
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_monthly_events AS
        WITH account_events AS (
            SELECT
                a.account_id,
                a.open_date,
                a.product_id,
                p.category,
                s.first_day AS start_date,
                s.last_day AS end_date,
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
            JOIN std_account_state s ON s.account_id = a.account_id
            WHERE p.category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'CRED_AND_CHRG_CARDS', 'OVERDRAFTS')
        ),
        months AS (
            SELECT
                ae.*,
                CAST(
                    date_trunc('month', start_date) + INTERVAL (m.month_no - 1) MONTH AS DATE
                ) AS month_start,
                m.month_no
            FROM account_events ae
            CROSS JOIN generate_series(
                1,
                date_diff('month', date_trunc('month', start_date), end_date) + 1
            ) AS m(month_no)
            WHERE ae.events_per_month > 0
        ),
        events AS (
            SELECT
                months.*,
                e.event_no,
                {event_hash} AS h
            FROM months
            CROSS JOIN generate_series(1, events_per_month) AS e(event_no)
        ),
        merchants AS (
            SELECT
                merchant_id,
                ROW_NUMBER() OVER (ORDER BY merchant_id) - 1 AS rn,
                COUNT(*) OVER () AS n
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
            'STXN-' || account_id || '-' || LPAD(CAST(month_no AS VARCHAR), 3, '0') || '-'
                || LPAD(CAST(event_no AS VARCHAR), 2, '0') AS transaction_id,
            account_id,
            type_code,
            CASE
                WHEN product_id = 'PROD-TXN-01' AND event_no = 1
                    THEN 250000 + CAST(h % 600000 AS BIGINT)
                WHEN product_id = 'PROD-TXN-01' AND event_no BETWEEN 2 AND 5
                    THEN -(500 + CAST(h % 20000 AS BIGINT))
                WHEN product_id = 'PROD-TXN-01'
                    THEN -(5000 + CAST(h % 45000 AS BIGINT))
                WHEN product_id = 'PROD-SAV-01' AND event_no = 1
                    THEN 100 + CAST(h % 5000 AS BIGINT)
                WHEN product_id = 'PROD-SAV-01'
                    THEN 5000 + CAST(h % 50000 AS BIGINT)
                WHEN product_id IN ('PROD-CC-01', 'PROD-CC-02')
                    THEN -(500 + CAST(h % 25000 AS BIGINT))
                WHEN product_id = 'PROD-OD-01'
                    THEN -(1000 + CAST(h % 20000 AS BIGINT))
                ELSE 0
            END AS amount_cents,
            LEAST(
                end_date,
                GREATEST(start_date, month_start + CAST(event_no * 3 AS INTEGER))
            ) AS posting_date,
            CASE
                WHEN product_id IN ('PROD-CC-01', 'PROD-CC-02')
                    OR (product_id = 'PROD-TXN-01' AND event_no BETWEEN 2 AND 5)
                    THEN m.merchant_id
                ELSE NULL
            END AS merchant_id,
            'REF-' || account_id || '-' || CAST(month_no AS VARCHAR) || '-'
                || CAST(event_no AS VARCHAR) AS reference,
            CASE
                WHEN type_code = 'SALARY' THEN 'NPP'
                WHEN type_code = 'CARD_PURCHASE' THEN 'CARD'
                WHEN type_code = 'DIRECT_DEBIT' THEN 'DIRECT_DEBIT'
                ELSE 'INTERNAL'
            END AS channel,
            CASE
                WHEN type_code = 'SALARY' THEN 'SALARY'
                WHEN type_code = 'CARD_PURCHASE' THEN 'CARD_PURCHASE'
                WHEN type_code = 'DIRECT_DEBIT' THEN 'UTILITIES'
                WHEN type_code = 'INTEREST_PAID' THEN 'INTEREST'
                ELSE 'TRANSFER'
            END AS category_code
        FROM typed
        LEFT JOIN merchants m ON m.rn = CAST(h % CAST(m.n AS UBIGINT) AS BIGINT)
        """
    )


def _insert_monthly_transactions(connection: DuckDBPyConnection) -> None:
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
            transaction_id,
            account_id,
            type_code,
            'POSTED',
            amount_cents,
            'AUD',
            'Synthetic transaction',
            reference,
            posting_date,
            posting_date,
            NULL,
            merchant_id,
            CASE WHEN type_code = 'DIRECT_DEBIT' THEN 'PAYEE-' || account_id ELSE NULL END,
            NULL, NULL,
            CASE
                WHEN type_code IN ('SALARY', 'DIRECT_DEBIT')
                    THEN 'SPAY-' || transaction_id
                ELSE NULL
            END,
            NULL,
            channel,
            category_code,
            NULL, NULL, NULL,
            CASE
                WHEN type_code IN ('SALARY', 'DIRECT_DEBIT')
                    THEN 'E2E-' || transaction_id
                ELSE NULL
            END,
            NULL, NULL, NULL
        FROM std_monthly_events
        """
    )


def _insert_payment_setup(connection: DuckDBPyConnection, seed: int, as_of: str) -> None:
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_payee_seed AS
        SELECT
            a.account_id,
            r.party_id,
            a.open_date,
            a.close_date,
            a.status AS account_status,
            CASE CAST(
                {_seed_hash_sql(seed, "'payee'", "a.account_id")} % 5 AS INTEGER
            )
                WHEN 0 THEN 'Harbour Energy'
                WHEN 1 THEN 'Clearwater Utility'
                WHEN 2 THEN 'Connect Mobile'
                WHEN 3 THEN 'Riverside Rentals'
                ELSE 'Coastal Insurance'
            END AS payee_name
        FROM account a
        JOIN std_account_state s ON s.account_id = a.account_id
        JOIN account_party_role r
            ON r.account_id = a.account_id
           AND r.role = 'PRIMARY_HOLDER'
           AND r.is_primary
        WHERE a.product_id = 'PROD-TXN-01'
        """
    )
    connection.execute(
        f"""
        INSERT INTO payee (
            payee_id, owner_party_id, payee_type, nickname, payee_name, bsb,
            account_number_masked, biller_code, crn, status, created_at
        )
        SELECT
            'PAYEE-' || account_id,
            party_id,
            'BILLER',
            payee_name,
            payee_name,
            '999-' || LPAD(
                CAST({_seed_hash_sql(seed, "'payee-bsb'", "account_id")} % 1000 AS VARCHAR),
                3, '0'
            ),
            '****' || LPAD(
                CAST(1 + {_seed_hash_sql(seed, "'payee-acct'", "account_id")} % 9999 AS VARCHAR),
                4, '0'
            ),
            LPAD(
                CAST(
                    100000 + {_seed_hash_sql(seed, "'payee-biller'", "account_id")} % 900000
                    AS VARCHAR
                ),
                6, '0'
            ),
            NULL,
            CASE
                WHEN account_status = 'CLOSED'
                    OR {_seed_hash_sql(seed, "'payee-status'", "account_id")} % 50 = 0
                    THEN 'INACTIVE'
                ELSE 'ACTIVE'
            END,
            open_date
        FROM std_payee_seed
        """
    )
    connection.execute(
        f"""
        INSERT INTO direct_debit_mandate (
            mandate_id, account_id, authorised_entity_name, authorised_entity_abn,
            last_debit_at, last_debit_amount_cents, status, created_at, cancelled_at
        )
        SELECT
            'MAND-' || p.account_id,
            p.account_id,
            p.payee_name,
            LPAD(
                CAST(
                    10000000000
                    + {_seed_hash_sql(seed, "'mandate'", "p.account_id")} % 89999999999
                    AS VARCHAR
                ),
                11, '0'
            ),
            (
                SELECT MAX(CAST(e.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR)
                FROM std_monthly_events e
                WHERE e.account_id = p.account_id AND e.type_code = 'DIRECT_DEBIT'
            ),
            (
                SELECT arg_max(-e.amount_cents, e.posting_date)
                FROM std_monthly_events e
                WHERE e.account_id = p.account_id AND e.type_code = 'DIRECT_DEBIT'
            ),
            CASE
                WHEN p.account_status = 'CLOSED'
                    OR {_seed_hash_sql(seed, "'mandate-status'", "p.account_id")} % 25 = 0
                    THEN 'CANCELLED'
                ELSE 'ACTIVE'
            END,
            p.open_date,
            CASE
                WHEN p.account_status = 'CLOSED'
                    THEN COALESCE(p.close_date, {as_of})
                WHEN {_seed_hash_sql(seed, "'mandate-status'", "p.account_id")} % 25 = 0
                    THEN {as_of}
                ELSE NULL
            END
        FROM std_payee_seed p
        """
    )

    connection.execute(
        """
        CREATE OR REPLACE TEMP TABLE std_savings_schedules AS
        SELECT
            a.account_id,
            s.party_id,
            s.funding_account_id,
            s.first_day,
            s.last_day,
            s.status AS account_status,
            'SCHED-' || a.account_id AS schedule_id,
            CAST(ROUND(COALESCE((
                SELECT AVG(e.amount_cents)
                FROM std_monthly_events e
                WHERE e.account_id = a.account_id
                  AND e.type_code = 'INTERNAL_TRANSFER_IN'
            ), 20000)) AS BIGINT) AS amount_cents
        FROM account a
        JOIN std_account_state s ON s.account_id = a.account_id
        WHERE a.product_id = 'PROD-SAV-01'
          AND s.funding_account_id IS NOT NULL
        """
    )
    connection.execute(
        """
        INSERT INTO scheduled_payment (
            schedule_id, party_id, from_account_id, payment_type, recurrence_type,
            interval_count, day_of_month, start_date, end_date, next_payment_date,
            remaining_payments, non_business_day_treatment, status
        )
        SELECT
            schedule_id,
            party_id,
            funding_account_id,
            'INTERNAL_TRANSFER',
            'MONTHLY',
            1,
            1,
            first_day,
            CASE WHEN account_status = 'CLOSED' THEN last_day ELSE NULL END,
            NULL,
            NULL,
            'ON',
            CASE WHEN account_status = 'CLOSED' THEN 'COMPLETED' ELSE 'ACTIVE' END
        FROM std_savings_schedules
        """
    )
    connection.execute(
        """
        INSERT INTO scheduled_payment_leg (
            schedule_id, leg_number, payee_id, to_account_id, amount_cents, is_amount_calculated
        )
        SELECT schedule_id, 1, NULL, account_id, amount_cents, FALSE
        FROM std_savings_schedules
        """
    )
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_bill_schedules AS
        WITH selected AS (
            SELECT
                p.*,
                {_seed_hash_sql(seed, "'bill-schedule'", "p.account_id")} AS h
            FROM std_payee_seed p
            WHERE {_seed_hash_sql(seed, "'bill-schedule-select'", "p.account_id")} % 5 <> 0
        )
        SELECT
            'BILLSCHED-' || account_id AS schedule_id,
            party_id,
            account_id,
            'BPAY' AS payment_type,
            CASE CAST(h % 5 AS INTEGER)
                WHEN 0 THEN 'WEEKLY'
                WHEN 1 THEN 'FORTNIGHTLY'
                WHEN 2 THEN 'QUARTERLY'
                WHEN 3 THEN 'ANNUALLY'
                ELSE 'MONTHLY'
            END AS recurrence_type,
            1 AS interval_count,
            CAST(1 + h % 28 AS INTEGER) AS day_of_month,
            open_date AS start_date,
            CASE
                WHEN account_status = 'CLOSED'
                    THEN COALESCE(close_date, {as_of})
                WHEN CAST(h % 20 AS INTEGER) IN (0, 1, 2, 3)
                    THEN LEAST({as_of}, COALESCE(close_date, {as_of}))
                ELSE NULL
            END AS end_date,
            CASE
                WHEN account_status <> 'CLOSED'
                 AND CAST(h % 20 AS INTEGER) NOT IN (0, 1, 2, 3)
                    THEN CAST(CAST({as_of} AS DATE) + INTERVAL 7 DAY AS DATE)
                ELSE NULL
            END AS next_payment_date,
            CASE
                WHEN account_status <> 'CLOSED'
                 AND CAST(h % 20 AS INTEGER) NOT IN (0, 1, 2, 3)
                    THEN 12
                ELSE NULL
            END AS remaining_payments,
            'ON' AS non_business_day_treatment,
            CASE
                WHEN account_status = 'CLOSED'
                    THEN CASE WHEN CAST(h % 20 AS INTEGER) % 2 = 0
                        THEN 'COMPLETED' ELSE 'CANCELLED' END
                ELSE CASE CAST(h % 20 AS INTEGER)
                    WHEN 0 THEN 'CANCELLED'
                    WHEN 1 THEN 'INACTIVE'
                    WHEN 2 THEN 'SKIP'
                    WHEN 3 THEN 'COMPLETED'
                    ELSE 'ACTIVE'
                END
            END AS status,
            h
        FROM selected
        """
    )
    connection.execute(
        """
        INSERT INTO scheduled_payment (
            schedule_id, party_id, from_account_id, payment_type, recurrence_type,
            interval_count, day_of_month, start_date, end_date, next_payment_date,
            remaining_payments, non_business_day_treatment, status
        )
        SELECT
            schedule_id, party_id, account_id, payment_type, recurrence_type,
            interval_count, day_of_month, start_date, end_date, next_payment_date,
            remaining_payments, non_business_day_treatment, status
        FROM std_bill_schedules
        """
    )
    connection.execute(
        """
        INSERT INTO scheduled_payment_leg (
            schedule_id, leg_number, payee_id, to_account_id, amount_cents, is_amount_calculated
        )
        SELECT
            schedule_id,
            1,
            'PAYEE-' || account_id,
            NULL,
            CAST(5000 + h % 40000 AS BIGINT),
            FALSE
        FROM std_bill_schedules
        """
    )


def _insert_salary_and_direct_debit_payments(connection: DuckDBPyConnection, seed: int) -> None:
    connection.execute(
        f"""
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || e.transaction_id,
            NULL,
            NULL,
            e.account_id,
            NULL,
            CASE CAST({_seed_hash_sql(seed, "'employer'", "e.account_id")} % 5 AS INTEGER)
                WHEN 0 THEN 'Harbour Group'
                WHEN 1 THEN 'Southern Cross Services'
                WHEN 2 THEN 'Brightwater Health'
                WHEN 3 THEN 'Northside Works'
                ELSE 'Coastal Foods'
            END,
            NULL, NULL, NULL, NULL,
            'SALARY',
            e.amount_cents,
            'AUD',
            'NPP',
            'COMPLETED',
            e.posting_date,
            CAST(e.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(e.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || e.transaction_id,
            NULL, NULL
        FROM std_monthly_events e
        WHERE e.type_code = 'SALARY'
        """
    )
    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || e.transaction_id,
            s.party_id,
            e.account_id,
            NULL,
            'PAYEE-' || e.account_id,
            NULL,
            'MAND-' || e.account_id,
            NULL, NULL, NULL,
            'DIRECT_DEBIT',
            -e.amount_cents,
            'AUD',
            'DIRECT_DEBIT',
            'COMPLETED',
            e.posting_date,
            CAST(e.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(e.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || e.transaction_id,
            NULL, NULL
        FROM std_monthly_events e
        JOIN std_account_state s ON s.account_id = e.account_id
        WHERE e.type_code = 'DIRECT_DEBIT'
        """
    )


def _link_account_transfers(connection: DuckDBPyConnection) -> None:
    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || t.transaction_id,
            s.party_id,
            s.funding_account_id,
            t.account_id,
            NULL, NULL, NULL, NULL, NULL, NULL,
            'INTERNAL_TRANSFER',
            t.amount_cents,
            'AUD',
            'INTERNAL',
            'COMPLETED',
            t.posting_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || t.transaction_id,
            NULL, NULL
        FROM transaction t
        JOIN std_account_state s ON s.account_id = t.account_id
        JOIN term_deposit td ON td.account_id = t.account_id
        WHERE t.type_code = 'INTERNAL_TRANSFER_IN'
          AND s.funding_account_id IS NOT NULL
        """
    )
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
            'STXN-' || t.transaction_id || '-OUT',
            s.funding_account_id,
            'INTERNAL_TRANSFER_OUT',
            'POSTED',
            -t.amount_cents,
            'AUD',
            'Term deposit placement',
            'REF-' || t.transaction_id,
            t.posting_date,
            t.value_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, t.account_id, NULL, 'SPAY-' || t.transaction_id,
            NULL, 'INTERNAL', 'TERM_DEPOSIT', NULL, NULL, NULL,
            'E2E-' || t.transaction_id, NULL, NULL, NULL
        FROM transaction t
        JOIN std_account_state s ON s.account_id = t.account_id
        JOIN term_deposit td ON td.account_id = t.account_id
        WHERE t.type_code = 'INTERNAL_TRANSFER_IN'
          AND s.funding_account_id IS NOT NULL
        """
    )
    connection.execute(
        """
        UPDATE transaction AS t
        SET payment_id = 'SPAY-' || t.transaction_id,
            counterparty_account_id = s.funding_account_id,
            end_to_end_id = 'E2E-' || t.transaction_id
        FROM std_account_state s
        JOIN term_deposit td ON td.account_id = s.account_id
        WHERE t.account_id = s.account_id
          AND t.type_code = 'INTERNAL_TRANSFER_IN'
          AND s.funding_account_id IS NOT NULL
        """
    )

    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || t.transaction_id,
            s.party_id,
            t.account_id,
            s.funding_account_id,
            NULL, NULL, NULL, NULL, NULL, NULL,
            'LOAN_DRAWDOWN',
            -t.amount_cents,
            'AUD',
            'INTERNAL',
            'COMPLETED',
            t.posting_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || t.transaction_id,
            NULL, NULL
        FROM transaction t
        JOIN std_account_state s ON s.account_id = t.account_id
        JOIN loan_account la ON la.account_id = t.account_id
        WHERE t.type_code = 'LOAN_DRAWDOWN_OUT'
          AND s.funding_account_id IS NOT NULL
        """
    )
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
            'STXN-' || t.transaction_id || '-OUT',
            s.funding_account_id,
            'LOAN_DRAWDOWN_IN',
            'POSTED',
            -t.amount_cents,
            'AUD',
            'Loan drawdown proceeds',
            'REF-' || t.transaction_id,
            t.posting_date,
            t.value_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, t.account_id, NULL, 'SPAY-' || t.transaction_id,
            NULL, 'INTERNAL', 'LOAN', NULL, NULL, NULL,
            'E2E-' || t.transaction_id, NULL, NULL, NULL
        FROM transaction t
        JOIN std_account_state s ON s.account_id = t.account_id
        JOIN loan_account la ON la.account_id = t.account_id
        WHERE t.type_code = 'LOAN_DRAWDOWN_OUT'
          AND s.funding_account_id IS NOT NULL
        """
    )
    connection.execute(
        """
        UPDATE transaction AS t
        SET payment_id = 'SPAY-' || t.transaction_id,
            counterparty_account_id = s.funding_account_id,
            end_to_end_id = 'E2E-' || t.transaction_id
        FROM std_account_state s
        JOIN loan_account la ON la.account_id = s.account_id
        WHERE t.account_id = s.account_id
          AND t.type_code = 'LOAN_DRAWDOWN_OUT'
          AND s.funding_account_id IS NOT NULL
        """
    )

    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || t.transaction_id,
            sp.party_id,
            sp.funding_account_id,
            t.account_id,
            NULL, NULL, NULL, sp.schedule_id, 1, NULL,
            'INTERNAL_TRANSFER',
            t.amount_cents,
            'AUD',
            'INTERNAL',
            'COMPLETED',
            t.posting_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || t.transaction_id,
            NULL, NULL
        FROM transaction t
        JOIN std_savings_schedules sp ON sp.account_id = t.account_id
        WHERE t.type_code = 'INTERNAL_TRANSFER_IN'
        """
    )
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
            'STXN-' || t.transaction_id || '-OUT',
            sp.funding_account_id,
            'INTERNAL_TRANSFER_OUT',
            'POSTED',
            -t.amount_cents,
            'AUD',
            'Scheduled transfer to savings',
            'REF-' || t.transaction_id,
            t.posting_date,
            t.value_date,
            CAST(t.posting_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, t.account_id, NULL, 'SPAY-' || t.transaction_id,
            NULL, 'INTERNAL', 'TRANSFER', NULL, NULL, NULL,
            'E2E-' || t.transaction_id, NULL, NULL, NULL
        FROM transaction t
        JOIN std_savings_schedules sp ON sp.account_id = t.account_id
        WHERE t.type_code = 'INTERNAL_TRANSFER_IN'
        """
    )
    connection.execute(
        """
        UPDATE transaction AS t
        SET payment_id = 'SPAY-' || t.transaction_id,
            counterparty_account_id = sp.funding_account_id,
            end_to_end_id = 'E2E-' || t.transaction_id
        FROM std_savings_schedules sp
        WHERE t.account_id = sp.account_id
          AND t.type_code = 'INTERNAL_TRANSFER_IN'
        """
    )


def _insert_card_payments(connection: DuckDBPyConnection, as_of: str, history_start: str) -> None:
    connection.execute(
        """
        CREATE OR REPLACE TEMP TABLE std_card_months AS
        WITH months AS (
            SELECT
                a.account_id,
                s.funding_account_id,
                s.first_day,
                s.last_day,
                CAST(
                    date_trunc('month', s.first_day)
                    + INTERVAL (m.month_no - 1) MONTH
                    AS DATE
                ) AS month_start,
                CAST(
                    date_trunc('month', s.first_day)
                    + INTERVAL (m.month_no) MONTH - INTERVAL 1 DAY
                    AS DATE
                ) AS month_end
            FROM account a
            JOIN std_account_state s ON s.account_id = a.account_id
            CROSS JOIN generate_series(
                1,
                date_diff(
                    'month',
                    date_trunc('month', s.first_day),
                    date_trunc('month', s.last_day)
                ) + 1
            ) AS m(month_no)
            WHERE a.product_id IN ('PROD-CC-01', 'PROD-CC-02')
              AND s.funding_account_id IS NOT NULL
        ),
        purchases AS (
            SELECT
                account_id,
                CAST(date_trunc('month', posting_date) AS DATE) AS month_start,
                SUM(-amount_cents) AS purchase_total
            FROM transaction
            WHERE type_code = 'CARD_PURCHASE' AND status = 'POSTED'
            GROUP BY 1, 2
        )
        SELECT
            m.account_id,
            m.funding_account_id,
            m.month_start,
            LEAST(m.last_day, m.month_end) AS payment_date,
            s.limit_cents,
            COALESCE(p.purchase_total, 0) AS purchase_total,
            SUM(COALESCE(p.purchase_total, 0)) OVER (
                PARTITION BY m.account_id
                ORDER BY m.month_start
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS cumulative_purchases
        FROM months m
        JOIN std_account_state s ON s.account_id = m.account_id
        LEFT JOIN purchases p
            ON p.account_id = m.account_id AND p.month_start = m.month_start
        """
    )
    connection.execute(
        """
        CREATE OR REPLACE TEMP TABLE std_card_payments AS
        WITH planned AS (
            SELECT
                *,
                LEAST(
                    CAST(ROUND(0.3 * limit_cents) AS BIGINT),
                    CAST(ROUND(0.2 * cumulative_purchases) AS BIGINT)
                ) AS plan_balance
            FROM std_card_months
        ),
        with_previous AS (
            SELECT
                *,
                LAG(plan_balance, 1, 0) OVER (
                    PARTITION BY account_id ORDER BY month_start
                ) AS previous_plan_balance
            FROM planned
        )
        SELECT
            'SPAY-' || account_id || '-CARD-' || STRFTIME(month_start, '%Y%m') AS payment_id,
            account_id,
            funding_account_id,
            payment_date,
            previous_plan_balance + purchase_total - plan_balance AS payment_amount
        FROM with_previous
        WHERE previous_plan_balance + purchase_total - plan_balance > 0
        """
    )
    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            cp.payment_id,
            s.party_id,
            cp.funding_account_id,
            cp.account_id,
            NULL, NULL, NULL, NULL, NULL, NULL,
            'CARD_PAYMENT',
            cp.payment_amount,
            'AUD',
            'INTERNAL',
            'COMPLETED',
            cp.payment_date,
            CAST(cp.payment_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(cp.payment_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || cp.payment_id,
            NULL, NULL
        FROM std_card_payments cp
        JOIN std_account_state s ON s.account_id = cp.account_id
        """
    )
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
            'STXN-' || cp.payment_id || '-IN',
            cp.account_id,
            'CARD_PAYMENT_IN',
            'POSTED',
            cp.payment_amount,
            'AUD',
            'Credit card payment',
            'REF-' || cp.payment_id,
            cp.payment_date,
            cp.payment_date,
            CAST(cp.payment_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, cp.funding_account_id, NULL, cp.payment_id,
            NULL, 'INTERNAL', 'CARD_PAYMENT', NULL, NULL, NULL,
            'E2E-' || cp.payment_id, NULL, NULL, NULL
        FROM std_card_payments cp
        UNION ALL
        SELECT
            'STXN-' || cp.payment_id || '-OUT',
            cp.funding_account_id,
            'CARD_PAYMENT_OUT',
            'POSTED',
            -cp.payment_amount,
            'AUD',
            'Credit card payment',
            'REF-' || cp.payment_id,
            cp.payment_date,
            cp.payment_date,
            CAST(cp.payment_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, cp.account_id, NULL, cp.payment_id,
            NULL, 'INTERNAL', 'CARD_PAYMENT', NULL, NULL, NULL,
            'E2E-' || cp.payment_id, NULL, NULL, NULL
        FROM std_card_payments cp
        """
    )


def _insert_exception_payments(connection: DuckDBPyConnection, seed: int, as_of: str) -> None:
    connection.execute(
        f"""
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        WITH selected AS (
            SELECT
                p.account_id,
                p.party_id,
                p.payee_name,
                {_seed_hash_sql(seed, "'payment-exception'", "p.account_id")} AS h,
                {_seed_hash_sql(seed, "'payment-exception-status'", "p.account_id")} AS e
            FROM std_payee_seed p
            JOIN std_account_state s ON s.account_id = p.account_id
            WHERE s.status = 'OPEN'
              AND {_seed_hash_sql(seed, "'payment-exception-select'", "p.account_id")} % 10 = 0
        ),
        resolved AS (
            SELECT
                *,
                CASE
                    WHEN CAST(e % 20 AS INTEGER) < 10 THEN 'FAILED'
                    WHEN CAST(e % 20 AS INTEGER) < 14 THEN 'CANCELLED'
                    WHEN CAST(e % 20 AS INTEGER) < 17 THEN 'SCHEDULED'
                    WHEN CAST(e % 20 AS INTEGER) < 19 THEN 'PROCESSING'
                    ELSE 'REVERSED'
                END AS payment_status
            FROM selected
        ),
        dated AS (
            SELECT
                *,
                CASE
                    WHEN payment_status IN ('SCHEDULED', 'PROCESSING')
                        THEN {as_of} + CAST(1 + h % 14 AS INTEGER)
                    ELSE {as_of} - CAST(h % 20 AS INTEGER)
                END AS scheduled_date
            FROM resolved
        )
        SELECT
            'SPAY-EXC-' || account_id,
            party_id,
            account_id,
            NULL,
            'PAYEE-' || account_id,
            NULL,
            'MAND-' || account_id,
            NULL, NULL, NULL,
            CASE WHEN CAST(e % 4 AS INTEGER) = 0 THEN 'BPAY' ELSE 'DIRECT_DEBIT' END,
            CAST(5000 + h % 45000 AS BIGINT),
            'AUD',
            CASE WHEN CAST(e % 4 AS INTEGER) = 0 THEN 'BPAY' ELSE 'DIRECT_DEBIT' END,
            payment_status,
            scheduled_date,
            CASE
                WHEN payment_status IN ('FAILED', 'REVERSED')
                    THEN CAST(scheduled_date AS TIMESTAMP) + INTERVAL 12 HOUR
                ELSE NULL
            END,
            NULL,
            'PAYREF-EXC-' || account_id,
            CASE
                WHEN payment_status = 'FAILED' THEN 'INSUFFICIENT_FUNDS'
                WHEN payment_status = 'CANCELLED' THEN 'CANCELLED_BY_CUSTOMER'
                WHEN payment_status = 'REVERSED' THEN 'REVERSED'
                ELSE NULL
            END,
            CASE
                WHEN payment_status = 'FAILED' THEN 'Insufficient funds'
                WHEN payment_status = 'CANCELLED' THEN 'Cancelled by customer'
                WHEN payment_status = 'REVERSED' THEN 'Payment reversed'
                ELSE NULL
            END
        FROM dated
        """
    )


def _insert_delinquency(
    connection: DuckDBPyConnection,
    seed: int,
    as_of: str,
    start_date: str,
    span_days: int,
) -> None:
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_delinquency AS
        WITH selected AS (
            SELECT
                la.account_id,
                CAST(
                    {start_date}
                    + CAST(
                        {_seed_hash_sql(seed, "'delinquency'", "la.account_id")}
                        % {span_days + 1} AS INTEGER
                    )
                    AS DATE
                ) AS cutoff
            FROM loan_account la
            WHERE CAST(
                {_seed_hash_sql(seed, "'delinquency-select'", "la.account_id")} % 33 AS INTEGER
            ) = 0
        ),
        first_unpaid AS (
            SELECT s.account_id, MIN(s.due_date) AS first_unpaid_due
            FROM loan_repayment_schedule s
            JOIN selected d ON d.account_id = s.account_id
            WHERE s.due_date >= d.cutoff
            GROUP BY s.account_id
        )
        SELECT d.account_id, d.cutoff, f.first_unpaid_due
        FROM selected d
        JOIN first_unpaid f ON f.account_id = d.account_id
        """
    )
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_delinquency_daily AS
        WITH calendar AS (
            SELECT
                d.account_id,
                CAST(gs AS DATE) AS balance_date
            FROM std_delinquency d
            CROSS JOIN generate_series(d.first_unpaid_due, {as_of}, INTERVAL 1 DAY) AS t(gs)
        ),
        unpaid AS (
            SELECT s.account_id, s.due_date, s.total_due_cents
            FROM loan_repayment_schedule s
            JOIN std_delinquency d ON d.account_id = s.account_id
            WHERE s.due_date >= d.cutoff AND s.due_date <= {as_of}
        )
        SELECT
            c.account_id,
            c.balance_date,
            CAST(COALESCE(SUM(u.total_due_cents), 0) AS BIGINT) AS arrears_amount_cents,
            CAST(date_diff('day', MIN(u.due_date), c.balance_date) AS INTEGER) AS days_past_due
        FROM calendar c
        JOIN unpaid u ON u.account_id = c.account_id AND u.due_date <= c.balance_date
        GROUP BY c.account_id, c.balance_date
        """
    )


def _insert_loan_repayments(connection: DuckDBPyConnection, as_of: str) -> None:
    connection.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE std_loan_payments AS
        WITH schedules AS (
            SELECT
                s.*,
                LEAD(s.opening_balance_cents, 1, 0) OVER (
                    PARTITION BY s.account_id ORDER BY s.payment_number
                ) AS next_opening_balance_cents
            FROM loan_repayment_schedule s
        ),
        base AS (
            SELECT
                s.schedule_id,
                s.account_id,
                s.due_date,
                GREATEST(s.opening_balance_cents - s.next_opening_balance_cents, 0)
                    AS principal_cents,
                GREATEST(
                    s.total_due_cents
                    - s.fees_due_cents
                    - GREATEST(s.opening_balance_cents - s.next_opening_balance_cents, 0),
                    0
                ) AS interest_cents,
                s.total_due_cents,
                s.hardship_arrangement_id,
                st.funding_account_id,
                CASE
                    WHEN ha.reduced_payment_cents IS NOT NULL
                     AND ha.reduced_payment_cents > 0
                        THEN LEAST(s.total_due_cents, ha.reduced_payment_cents)
                    ELSE s.total_due_cents
                END AS paid_total
            FROM schedules s
            JOIN std_account_state st ON st.account_id = s.account_id
            LEFT JOIN hardship_arrangement ha ON ha.arrangement_id = s.hardship_arrangement_id
            WHERE s.status = 'SCHEDULED'
              AND s.due_date <= {as_of}
              AND st.funding_account_id IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1
                  FROM std_delinquency dl
                  WHERE dl.account_id = s.account_id AND s.due_date >= dl.cutoff
              )
        )
        SELECT
            *,
            LEAST(interest_cents, paid_total) AS interest_paid,
            paid_total - LEAST(interest_cents, paid_total) AS principal_paid
        FROM base
        WHERE paid_total > 0
        """
    )
    connection.execute(
        """
        INSERT INTO payment (
            payment_id, initiator_party_id, from_account_id, to_account_id, payee_id,
            counterparty_name, mandate_id, schedule_id, schedule_leg_number,
            hardship_arrangement_id, payment_type, amount_cents, currency, channel,
            status, scheduled_date, executed_at, completed_at, reference,
            failure_code, failure_reason
        )
        SELECT
            'SPAY-' || p.schedule_id,
            s.party_id,
            p.funding_account_id,
            p.account_id,
            NULL, NULL, NULL, NULL, NULL, p.hardship_arrangement_id,
            'LOAN_REPAYMENT',
            p.paid_total,
            'AUD',
            'INTERNAL',
            'COMPLETED',
            p.due_date,
            CAST(p.due_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            CAST(p.due_date AS TIMESTAMP) + INTERVAL 12 HOUR + INTERVAL 1 MINUTE,
            'PAYREF-' || p.schedule_id,
            NULL, NULL
        FROM std_loan_payments p
        JOIN std_account_state s ON s.account_id = p.account_id
        """
    )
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
            'STXN-' || p.schedule_id || '-LOAN',
            p.account_id,
            'LOAN_REPAYMENT_IN',
            'POSTED',
            p.paid_total,
            'AUD',
            'Loan repayment',
            'REF-' || p.schedule_id,
            p.due_date,
            p.due_date,
            CAST(p.due_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, p.funding_account_id, NULL, 'SPAY-' || p.schedule_id,
            NULL, 'INTERNAL', 'LOAN_REPAYMENT', NULL, NULL, NULL,
            'E2E-' || p.schedule_id, NULL, NULL, NULL
        FROM std_loan_payments p
        UNION ALL
        SELECT
            'STXN-' || p.schedule_id || '-FUND',
            p.funding_account_id,
            'LOAN_REPAYMENT_OUT',
            'POSTED',
            -p.paid_total,
            'AUD',
            'Loan repayment',
            'REF-' || p.schedule_id,
            p.due_date,
            p.due_date,
            CAST(p.due_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, p.account_id, NULL, 'SPAY-' || p.schedule_id,
            NULL, 'INTERNAL', 'LOAN_REPAYMENT', NULL, NULL, NULL,
            'E2E-' || p.schedule_id, NULL, NULL, NULL
        FROM std_loan_payments p
        UNION ALL
        SELECT
            'STXN-' || p.schedule_id || '-INT',
            p.account_id,
            'INTEREST_CHARGED',
            'POSTED',
            -p.interest_paid,
            'AUD',
            'Loan interest',
            'REF-' || p.schedule_id,
            p.due_date,
            p.due_date,
            CAST(p.due_date AS TIMESTAMP) + INTERVAL 12 HOUR,
            NULL, NULL, NULL, NULL, NULL,
            NULL, 'INTERNAL', 'INTEREST', NULL, NULL, NULL,
            NULL, NULL, NULL, NULL
        FROM std_loan_payments p
        WHERE p.interest_paid > 0
        """
    )
    connection.execute(
        """
        INSERT INTO loan_repayment_allocation (
            allocation_id, schedule_id, payment_id, transaction_id, paid_at,
            principal_cents, interest_cents, fees_cents, extra_cents, total_cents
        )
        SELECT
            'ALLOC-' || schedule_id,
            schedule_id,
            'SPAY-' || schedule_id,
            'STXN-' || schedule_id || '-LOAN',
            due_date,
            principal_paid,
            interest_paid,
            0,
            0,
            paid_total
        FROM std_loan_payments
        """
    )
    connection.execute(
        """
        UPDATE loan_repayment_schedule AS s
        SET status = 'PAID'
        FROM std_loan_payments p
        WHERE s.schedule_id = p.schedule_id
        """
    )


def _insert_pending_transactions(connection: DuckDBPyConnection, seed: int, as_of: str) -> None:
    pending_hash = _seed_hash_sql(seed, "'pending'", "a.account_id", "CAST(n.n AS VARCHAR)")
    pending_day_hash = _seed_hash_sql(seed, "'pending-day'", "a.account_id", "CAST(n.n AS VARCHAR)")
    pending_merchant_hash = _seed_hash_sql(
        seed, "'pending-merchant'", "p.account_id", "CAST(p.n AS VARCHAR)"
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
        WITH pending AS (
            SELECT
                a.account_id,
                n.n,
                {pending_hash} AS h,
                CAST(
                    {as_of} - CAST({pending_day_hash} % 3 AS INTEGER) AS DATE
                ) AS posting_date
            FROM account a
            JOIN std_account_state s ON s.account_id = a.account_id
            CROSS JOIN generate_series(1, 2) AS n(n)
            WHERE a.product_id IN ('PROD-CC-01', 'PROD-CC-02')
              AND s.status IN ('OPEN', 'SUSPENDED')
        )
        SELECT
            'STXN-' || p.account_id || '-PEND-' || CAST(p.n AS VARCHAR),
            p.account_id,
            'CARD_PURCHASE',
            'PENDING',
            -(1000 + CAST(p.h % 15000 AS BIGINT)),
            'AUD',
            'Pending card purchase',
            'PEND-' || p.account_id,
            p.posting_date,
            p.posting_date,
            NULL,
            'MER-' || LPAD(
                CAST(1 + CAST({pending_merchant_hash} % 25 AS INTEGER) AS VARCHAR),
                4, '0'
            ),
            NULL, NULL, c.card_id, NULL, NULL,
            'CARD', 'CARD_PURCHASE', NULL, NULL, NULL, NULL, NULL, NULL, NULL
        FROM pending p
        LEFT JOIN card c
            ON c.account_id = p.account_id
           AND c.card_type = 'CREDIT'
        """
    )


def _insert_cancelled_transactions(connection: DuckDBPyConnection, seed: int, as_of: str) -> None:
    cancelled_hash = _seed_hash_sql(seed, "'cancelled'", "a.account_id")
    connection.execute(
        f"""
        INSERT INTO transaction (
            transaction_id, account_id, type_code, status, amount_cents, currency,
            description, reference, posting_date, value_date, execution_at,
            merchant_id, payee_id, counterparty_account_id, card_id, payment_id,
            instalment_plan_id, channel, category_code, fee_id, biller_code, crn,
            end_to_end_id, purpose_code, npp_service, reversal_of_transaction_id
        )
        SELECT
            'STXN-' || a.account_id || '-CANC',
            a.account_id,
            'CARD_PURCHASE',
            'CANCELLED',
            -(1000 + CAST({cancelled_hash} % 15000 AS BIGINT)),
            'AUD',
            'Cancelled card purchase',
            'CANC-' || a.account_id,
            LEAST(s.last_day, GREATEST(s.first_day, {as_of} - CAST({cancelled_hash} % 30 AS INTEGER))),
            LEAST(s.last_day, GREATEST(s.first_day, {as_of} - CAST({cancelled_hash} % 30 AS INTEGER))),
            NULL,
            'MER-' || LPAD(
                CAST(1 + CAST({_seed_hash_sql(seed, "'cancelled-merchant'", "a.account_id")} % 25 AS INTEGER)
                    AS VARCHAR),
                4, '0'
            ),
            NULL, NULL, c.card_id, NULL, NULL,
            'CARD', 'CARD_PURCHASE', NULL, NULL, NULL, NULL, NULL, NULL, NULL
        FROM account a
        JOIN std_account_state s ON s.account_id = a.account_id
        LEFT JOIN card c ON c.account_id = a.account_id AND c.card_type = 'CREDIT'
        WHERE a.product_id IN ('PROD-CC-01', 'PROD-CC-02')
          AND s.status IN ('OPEN', 'SUSPENDED')
          AND {cancelled_hash} % 20 = 0
        """
    )


def _insert_balances(connection: DuckDBPyConnection, as_of: str) -> None:
    connection.execute(
        """
        INSERT INTO account_balance_daily (
            account_id, balance_date, opening_balance_cents, closing_balance_cents,
            available_balance_cents, credit_limit_cents, redraw_available_cents,
            pending_hold_cents, accrued_interest_cents, arrears_amount_cents,
            days_past_due, is_overdrawn, is_over_limit
        )
        WITH calendar AS (
            SELECT
                s.account_id,
                s.category,
                s.initial_balance_cents,
                s.limit_cents,
                CAST(gs AS DATE) AS balance_date
            FROM std_account_state s
            CROSS JOIN generate_series(s.first_day, s.last_day, INTERVAL 1 DAY) AS t(gs)
        ),
        posted AS (
            SELECT account_id, posting_date, SUM(amount_cents) AS net
            FROM transaction
            WHERE status = 'POSTED'
            GROUP BY account_id, posting_date
        ),
        pending AS (
            SELECT account_id, posting_date, SUM(-amount_cents) AS hold_cents
            FROM transaction
            WHERE status = 'PENDING'
            GROUP BY account_id, posting_date
        ),
        joined AS (
            SELECT
                c.*,
                COALESCE(tx.net, 0) AS net,
                COALESCE(p.hold_cents, 0) AS pending_hold_cents
            FROM calendar c
            LEFT JOIN posted tx
                ON tx.account_id = c.account_id AND tx.posting_date = c.balance_date
            LEFT JOIN pending p
                ON p.account_id = c.account_id AND p.posting_date = c.balance_date
        ),
        closing AS (
            SELECT
                joined.*,
                initial_balance_cents + SUM(net) OVER (
                    PARTITION BY account_id
                    ORDER BY balance_date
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
            o.account_id,
            o.balance_date,
            o.opening_balance_cents,
            o.closing_balance_cents,
            CASE
                WHEN o.category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'TERM_DEPOSITS')
                    THEN GREATEST(o.closing_balance_cents - o.pending_hold_cents, 0)
                ELSE GREATEST(0, o.limit_cents + o.closing_balance_cents - o.pending_hold_cents)
            END,
            CASE
                WHEN o.category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS') THEN o.limit_cents
                ELSE 0
            END,
            0,
            o.pending_hold_cents,
            0,
            COALESCE(dl.arrears_amount_cents, 0),
            COALESCE(dl.days_past_due, 0),
            o.category IN ('TRANS_AND_SAVINGS_ACCOUNTS', 'TERM_DEPOSITS')
                AND o.closing_balance_cents < 0,
            o.category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS')
                AND -o.closing_balance_cents > o.limit_cents
        FROM with_opening o
        LEFT JOIN std_delinquency_daily dl
            ON dl.account_id = o.account_id AND dl.balance_date = o.balance_date
        """
    )


def _insert_monthly_balances(connection: DuckDBPyConnection, as_of: str) -> None:
    connection.execute(
        f"""
        INSERT INTO account_balance_monthly (
            account_id, month_end_date, closing_balance_cents, average_daily_balance_cents,
            total_credits_cents, total_debits_cents, interest_charged_cents,
            interest_paid_cents, fees_cents, minimum_payment_cents, days_past_due,
            limit_utilization_bps
        )
        WITH flows AS (
            SELECT
                account_id,
                CAST(date_trunc('month', posting_date) AS DATE) AS month_start,
                COALESCE(SUM(CASE WHEN amount_cents > 0 THEN amount_cents ELSE 0 END), 0) AS credits,
                COALESCE(SUM(CASE WHEN amount_cents < 0 THEN -amount_cents ELSE 0 END), 0) AS debits,
                COALESCE(SUM(CASE WHEN type_code = 'INTEREST_CHARGED'
                                   THEN -amount_cents ELSE 0 END), 0) AS interest_charged,
                COALESCE(SUM(CASE WHEN type_code = 'INTEREST_PAID'
                                   THEN amount_cents ELSE 0 END), 0) AS interest_paid,
                COALESCE(SUM(CASE WHEN type_code = 'FEE'
                                   THEN -amount_cents ELSE 0 END), 0) AS fees
            FROM transaction
            WHERE status = 'POSTED'
            GROUP BY 1, 2
        ),
        daily AS (
            SELECT
                d.account_id,
                CAST(date_trunc('month', d.balance_date) AS DATE) AS month_start,
                LEAST(
                    {as_of},
                    CAST(last_day(MIN(d.balance_date)) AS DATE),
                    MAX(d.balance_date)
                ) AS month_end_date,
                ARG_MAX(d.closing_balance_cents, d.balance_date) AS closing_balance_cents,
                CAST(ROUND(AVG(d.closing_balance_cents)) AS BIGINT) AS average_daily_balance_cents,
                ARG_MAX(d.days_past_due, d.balance_date) AS days_past_due,
                s.limit_cents,
                s.category,
                COALESCE(MAX(cc.minimum_payment_pct_bps), 0) AS minimum_payment_pct_bps
            FROM account_balance_daily d
            JOIN std_account_state s ON s.account_id = d.account_id
            LEFT JOIN credit_card_account cc ON cc.account_id = d.account_id
            GROUP BY d.account_id, date_trunc('month', d.balance_date), s.limit_cents, s.category
        )
        SELECT
            d.account_id,
            d.month_end_date,
            d.closing_balance_cents,
            d.average_daily_balance_cents,
            COALESCE(MAX(f.credits), 0),
            COALESCE(MAX(f.debits), 0),
            COALESCE(MAX(f.interest_charged), 0),
            COALESCE(MAX(f.interest_paid), 0),
            COALESCE(MAX(f.fees), 0),
            CASE
                WHEN d.minimum_payment_pct_bps > 0
                    THEN CAST(
                        ROUND(
                            ABS(LEAST(d.closing_balance_cents, 0))
                            * d.minimum_payment_pct_bps / 10000.0
                        ) AS BIGINT
                    )
                ELSE 0
            END,
            d.days_past_due,
            CASE
                WHEN d.limit_cents > 0
                 AND d.category IN ('CRED_AND_CHRG_CARDS', 'OVERDRAFTS')
                    THEN CAST(
                        ROUND(
                            ABS(LEAST(d.closing_balance_cents, 0))
                            / d.limit_cents * 10000
                        ) AS INTEGER
                    )
                ELSE NULL
            END
        FROM daily d
        LEFT JOIN flows f
            ON f.account_id = d.account_id AND f.month_start = d.month_start
        GROUP BY
            d.account_id, d.month_start, d.month_end_date, d.closing_balance_cents,
            d.average_daily_balance_cents, d.days_past_due, d.limit_cents,
            d.category, d.minimum_payment_pct_bps
        """
    )


def _insert_card_statements(connection: DuckDBPyConnection) -> None:
    connection.execute(
        """
        INSERT INTO card_statement (
            statement_id, account_id, statement_start, statement_end,
            closing_balance_cents, minimum_payment_cents, payment_due_date,
            paid_at, interest_charged_cents, fees_cents
        )
        SELECT
            'STMT-' || m.account_id || '-' || STRFTIME(m.month_end_date, '%Y%m'),
            m.account_id,
            CAST(date_trunc('month', m.month_end_date) AS DATE),
            m.month_end_date,
            m.closing_balance_cents,
            CAST(
                ROUND(
                    ABS(LEAST(m.closing_balance_cents, 0))
                    * cc.minimum_payment_pct_bps / 10000.0
                ) AS BIGINT
            ),
            CAST(m.month_end_date + INTERVAL 1 MONTH AS DATE),
            (
                SELECT MAX(p.scheduled_date)
                FROM payment p
                WHERE p.to_account_id = m.account_id
                  AND p.payment_type = 'CARD_PAYMENT'
                  AND p.scheduled_date <= m.month_end_date
                  AND p.scheduled_date >= CAST(date_trunc('month', m.month_end_date) AS DATE)
            ),
            m.interest_charged_cents,
            m.fees_cents
        FROM account_balance_monthly m
        JOIN credit_card_account cc ON cc.account_id = m.account_id
        JOIN account a ON a.account_id = m.account_id
        WHERE a.product_id IN ('PROD-CC-01', 'PROD-CC-02')
        """
    )


def _insert_transaction_disputes(connection: DuckDBPyConnection, seed: int, as_of: str) -> None:
    connection.execute(
        f"""
        INSERT INTO transaction_dispute (
            dispute_id, transaction_id, raised_at, reason_code, status,
            provisional_credit_cents, resolved_at, outcome_code, complaint_id
        )
        WITH candidates AS (
            SELECT
                t.transaction_id,
                t.posting_date,
                t.amount_cents,
                ROW_NUMBER() OVER (
                    ORDER BY {_seed_hash_sql(seed, "'dispute-order'", "t.transaction_id")}
                ) AS rn
            FROM transaction t
            WHERE t.type_code = 'CARD_PURCHASE'
              AND t.status = 'POSTED'
              AND t.amount_cents < 0
              AND t.posting_date <= {as_of} - 1
        ),
        chosen AS (
            SELECT * FROM candidates WHERE rn <= 100
        ),
        dated AS (
            SELECT
                *,
                LEAST(
                    {as_of},
                    posting_date + CAST(
                        {_seed_hash_sql(seed, "'dispute-raised'", "transaction_id")} % 20 AS INTEGER
                    ) + 1
                ) AS raised_at
            FROM chosen
        ),
        resolved AS (
            SELECT
                *,
                raised_at + CAST(
                    {_seed_hash_sql(seed, "'dispute-resolved'", "transaction_id")} % 45 AS INTEGER
                ) + 3 AS resolved_at_candidate
            FROM dated
        )
        SELECT
            'DISP-' || transaction_id,
            transaction_id,
            raised_at,
            CASE CAST(
                {_seed_hash_sql(seed, "'dispute-reason'", "transaction_id")} % 4 AS INTEGER
            )
                WHEN 0 THEN 'UNAUTHORISED'
                WHEN 1 THEN 'DUPLICATE'
                WHEN 2 THEN 'NOT_RECEIVED'
                ELSE 'AMOUNT_MISMATCH'
            END,
            CASE WHEN resolved_at_candidate <= {as_of} THEN 'CLOSED' ELSE 'OPEN' END,
            CASE
                WHEN CAST(
                    {_seed_hash_sql(seed, "'dispute-credit'", "transaction_id")} % 2 AS INTEGER
                ) = 0
                    THEN -amount_cents
                ELSE 0
            END,
            CASE WHEN resolved_at_candidate <= {as_of} THEN resolved_at_candidate ELSE NULL END,
            CASE
                WHEN resolved_at_candidate > {as_of} THEN NULL
                WHEN CAST(
                    {_seed_hash_sql(seed, "'dispute-outcome'", "transaction_id")} % 3 AS INTEGER
                ) = 0 THEN 'RESOLVED_CUSTOMER'
                WHEN CAST(
                    {_seed_hash_sql(seed, "'dispute-outcome'", "transaction_id")} % 3 AS INTEGER
                ) = 1 THEN 'RESOLVED_MERCHANT'
                ELSE 'WITHDRAWN'
            END,
            NULL
        FROM resolved
        """
    )
