"""Deterministic SQL evaluation question pack for the synthetic banking test dataset."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_SQL_EVAL_DIR = Path(__file__).resolve().parents[1] / "eval"

CATEGORIES = (
    "TRANS_AND_SAVINGS_ACCOUNTS",
    "TERM_DEPOSITS",
    "CRED_AND_CHRG_CARDS",
    "PERS_LOANS",
    "RESIDENTIAL_MORTGAGES",
    "BUSINESS_LOANS",
    "OVERDRAFTS",
)
SEGMENTS = ("RETAIL", "PREMIER", "SMALL_BUSINESS", "COMMERCIAL")
STATES = ("1", "2", "3", "4", "5", "6", "7", "8", "9")
TRANSACTION_TYPES = (
    "SALARY",
    "BUSINESS_RECEIPT",
    "CARD_PURCHASE",
    "DIRECT_DEBIT",
    "INTERNAL_TRANSFER_OUT",
    "INTERNAL_TRANSFER_IN",
    "CARD_PAYMENT_OUT",
    "CARD_PAYMENT_IN",
    "LOAN_REPAYMENT_OUT",
    "LOAN_REPAYMENT_IN",
    "LOAN_DRAWDOWN_OUT",
    "LOAN_DRAWDOWN_IN",
    "INTEREST_CHARGED",
    "INTEREST_PAID",
    "FEE",
    "REFUND",
)
MERCHANT_CATEGORIES = (
    "GROCERIES",
    "DINING",
    "TRANSPORT",
    "UTILITIES",
    "SUBSCRIPTIONS",
    "HEALTH",
    "RETAIL",
    "HOME",
    "HOUSING",
    "TRAVEL",
    "ENTERTAINMENT",
    "EDUCATION",
    "INSURANCE",
    "PROFESSIONAL",
)
CHANNELS = ("CARD", "INTERNAL", "DIRECT_DEBIT", "NPP")
APPLICATION_TYPES = (
    "HOME_LOAN",
    "PERSONAL_LOAN",
    "CREDIT_CARD",
    "BUSINESS_LOAN",
    "TERM_DEPOSIT",
    "OVERDRAFT",
    "CREDIT_LIMIT_INCREASE",
)
PAYMENT_TYPES = (
    "SALARY",
    "DIRECT_DEBIT",
    "INTERNAL_TRANSFER",
    "CARD_PAYMENT",
    "LOAN_REPAYMENT",
    "LOAN_DRAWDOWN",
    "OTHER",
)
HARDSHIP_STATUSES = ("OPEN", "APPROVED", "DECLINED", "CLOSED", "WITHDRAWN")
INSURANCE_TYPES = ("HOME", "CONTENTS", "CAR", "LIFE")


def _question(
    category: str,
    difficulty: str,
    question: str,
    sql: str,
    tags: tuple[str, ...],
) -> dict[str, object]:
    return {
        "id": "",
        "category": category,
        "difficulty": difficulty,
        "split": "dev",
        "question": question,
        "sql": sql,
        "tags": list(tags),
    }


def build_sql_questions() -> list[dict[str, object]]:
    questions: list[dict[str, object]] = []

    def add(
        category: str,
        difficulty: str,
        question: str,
        sql: str,
        tags: tuple[str, ...] = (),
    ) -> None:
        item = _question(category, difficulty, question, sql, tags)
        item["id"] = f"sql-{len(questions) + 1:03d}"
        questions.append(item)

    add(
        "filters",
        "easy",
        "How many customers are in the dataset?",
        "SELECT COUNT(*) AS customer_count FROM customer",
        ("customer",),
    )
    add(
        "joins",
        "easy",
        "How many personal customers and organisation customers are there?",
        "SELECT p.party_type, COUNT(*) AS customer_count FROM customer c "
        "JOIN party p ON p.party_id = c.party_id GROUP BY p.party_type ORDER BY p.party_type",
        ("customer", "party"),
    )
    add(
        "joins",
        "medium",
        "How many customers belong to each customer segment?",
        "SELECT segment, COUNT(*) AS customer_count FROM customer GROUP BY segment ORDER BY segment",
        ("customer",),
    )
    add(
        "accounts",
        "easy",
        "How many accounts are in each product category?",
        "SELECT p.category, COUNT(*) AS account_count FROM account a "
        "JOIN product p ON p.product_id = a.product_id GROUP BY p.category ORDER BY p.category",
        ("account", "product"),
    )
    add(
        "balances",
        "medium",
        "What is the latest closing balance by product category?",
        "WITH latest AS (SELECT account_id, MAX(balance_date) AS balance_date "
        "FROM account_balance_daily GROUP BY account_id) "
        "SELECT p.category, SUM(b.closing_balance_cents) AS closing_balance_cents "
        "FROM latest l JOIN account_balance_daily b "
        "ON b.account_id = l.account_id AND b.balance_date = l.balance_date "
        "JOIN account a ON a.account_id = b.account_id "
        "JOIN product p ON p.product_id = a.product_id "
        "GROUP BY p.category ORDER BY p.category",
        ("balance", "account", "product"),
    )
    add(
        "transactions",
        "easy",
        "How many transactions are there by type?",
        "SELECT type_code, COUNT(*) AS transaction_count FROM transaction "
        "GROUP BY type_code ORDER BY type_code",
        ("transaction",),
    )
    add(
        "transactions",
        "medium",
        "What is the total transaction amount by transaction type?",
        "SELECT type_code, SUM(amount_cents) AS total_amount_cents FROM transaction "
        "GROUP BY type_code ORDER BY type_code",
        ("transaction",),
    )
    add(
        "transactions",
        "medium",
        "What is the monthly transaction count and net amount?",
        "SELECT date_trunc('month', posting_date) AS month, COUNT(*) AS transaction_count, "
        "SUM(amount_cents) AS net_amount_cents FROM transaction "
        "GROUP BY 1 ORDER BY 1",
        ("transaction", "time_series"),
    )
    add(
        "payments",
        "easy",
        "How many payments are there by payment type and status?",
        "SELECT payment_type, status, COUNT(*) AS payment_count FROM payment "
        "GROUP BY payment_type, status ORDER BY payment_type, status",
        ("payment",),
    )
    add(
        "payments",
        "medium",
        "What is the total payment amount by payment type?",
        "SELECT payment_type, SUM(amount_cents) AS total_amount_cents FROM payment "
        "GROUP BY payment_type ORDER BY payment_type",
        ("payment",),
    )
    add(
        "applications",
        "easy",
        "How many applications are there by type and status?",
        "SELECT application_type, status, COUNT(*) AS application_count FROM application "
        "GROUP BY application_type, status ORDER BY application_type, status",
        ("application",),
    )
    add(
        "applications",
        "medium",
        "What is the approval rate by application type?",
        "SELECT application_type, "
        "ROUND(100.0 * COUNT(*) FILTER (WHERE status IN ('APPROVED', 'FUNDED')) / COUNT(*), 2) "
        "AS approval_rate_pct FROM application GROUP BY application_type ORDER BY application_type",
        ("application",),
    )
    add(
        "hardship",
        "easy",
        "How many hardship cases are there by status and trigger?",
        "SELECT status, trigger_reason, COUNT(*) AS case_count FROM hardship_case "
        "GROUP BY status, trigger_reason ORDER BY status, trigger_reason",
        ("hardship",),
    )
    add(
        "hardship",
        "medium",
        "How many hardship arrangements are there by type and status?",
        "SELECT arrangement_type, status, COUNT(*) AS arrangement_count FROM hardship_arrangement "
        "GROUP BY arrangement_type, status ORDER BY arrangement_type, status",
        ("hardship",),
    )
    add(
        "insurance",
        "easy",
        "How many insurance policies are there by policy type and status?",
        "SELECT policy_type, status, COUNT(*) AS policy_count FROM insurance_policy "
        "GROUP BY policy_type, status ORDER BY policy_type, status",
        ("insurance",),
    )
    add(
        "insurance",
        "medium",
        "What is the total approved claim amount by policy type?",
        "SELECT p.policy_type, SUM(c.approved_amount_cents) AS approved_amount_cents "
        "FROM insurance_claim c JOIN insurance_policy p ON p.policy_id = c.policy_id "
        "GROUP BY p.policy_type ORDER BY p.policy_type",
        ("insurance",),
    )
    add(
        "geography",
        "medium",
        "How many customers are there by state code?",
        "SELECT a.state_code, COUNT(DISTINCT c.customer_id) AS customer_count "
        "FROM customer c JOIN party_address pa ON pa.party_id = c.party_id AND pa.is_primary "
        "JOIN address a ON a.address_id = pa.address_id "
        "GROUP BY a.state_code ORDER BY a.state_code",
        ("geography", "customer"),
    )
    add(
        "geography",
        "medium",
        "How many customers are there in each SA3?",
        "SELECT g.sa3_code, g.sa3_name, COUNT(DISTINCT c.customer_id) AS customer_count "
        "FROM customer c JOIN party_address pa ON pa.party_id = c.party_id AND pa.is_primary "
        "JOIN address a ON a.address_id = pa.address_id "
        "JOIN geo_sa1 s1 ON s1.sa1_code = a.sa1_code "
        "JOIN geo_sa2 s2 ON s2.sa2_code = s1.sa2_code "
        "JOIN geo_sa3 g ON g.sa3_code = s2.sa3_code "
        "GROUP BY g.sa3_code, g.sa3_name ORDER BY g.sa3_code",
        ("geography", "customer"),
    )
    add(
        "reconciliation",
        "medium",
        "Do posted transactions reconcile to daily closing balances?",
        "WITH posted AS (SELECT account_id, posting_date, SUM(amount_cents) AS net "
        "FROM transaction WHERE status = 'POSTED' GROUP BY account_id, posting_date) "
        "SELECT COUNT(*) AS mismatch_count FROM account_balance_daily b "
        "LEFT JOIN posted p ON p.account_id = b.account_id AND p.posting_date = b.balance_date "
        "WHERE b.closing_balance_cents <> b.opening_balance_cents + COALESCE(p.net, 0)",
        ("reconciliation",),
    )
    add(
        "negative",
        "medium",
        "How many pending transactions are there?",
        "SELECT COUNT(*) AS pending_count FROM transaction WHERE status = 'PENDING'",
        ("transaction", "negative"),
    )
    add(
        "credit_risk",
        "medium",
        "Which loan accounts have a scheduled instalment over 3000 AUD?",
        "SELECT account_id, COUNT(*) AS instalment_count FROM loan_repayment_schedule "
        "WHERE scheduled_instalment_cents > 300000 GROUP BY account_id ORDER BY account_id",
        ("loan", "risk"),
    )
    add(
        "service",
        "easy",
        "How many complaints are there by issue category and status?",
        "SELECT issue_category, status, COUNT(*) AS complaint_count FROM complaint "
        "GROUP BY issue_category, status ORDER BY issue_category, status",
        ("complaint",),
    )
    add(
        "consent",
        "easy",
        "How many consents are there by status and recipient type?",
        "SELECT status, recipient_type, COUNT(*) AS consent_count FROM consent "
        "GROUP BY status, recipient_type ORDER BY status, recipient_type",
        ("consent",),
    )
    add(
        "privacy",
        "medium",
        "Which accounts are shared under active consents?",
        "SELECT ca.account_id, COUNT(*) AS active_consent_count FROM consent_account ca "
        "JOIN consent c ON c.consent_id = ca.consent_id WHERE c.status = 'ACTIVE' "
        "GROUP BY ca.account_id ORDER BY ca.account_id",
        ("consent", "privacy"),
    )
    add(
        "instalments",
        "easy",
        "How many instalment plans are there by merchant and status?",
        "SELECT m.merchant_name, ip.status, COUNT(*) AS plan_count FROM instalment_plan ip "
        "JOIN merchant m ON m.merchant_id = ip.merchant_id GROUP BY 1, 2 ORDER BY 1, 2",
        ("instalment",),
    )
    add(
        "accounts",
        "easy",
        "How many accounts are open versus closed?",
        "SELECT status, COUNT(*) AS account_count FROM account GROUP BY status ORDER BY status",
        ("account",),
    )
    add(
        "accounts",
        "medium",
        "How many accounts have more than one party role?",
        "SELECT COUNT(*) AS multi_role_accounts FROM ("
        "SELECT account_id FROM account_party_role GROUP BY account_id HAVING COUNT(*) > 1)",
        ("account", "role"),
    )
    add(
        "balances",
        "medium",
        "What is the total closing balance by account ownership type on the latest balance date?",
        "WITH latest AS (SELECT account_id, MAX(balance_date) AS balance_date "
        "FROM account_balance_daily GROUP BY account_id) "
        "SELECT a.ownership_type, SUM(b.closing_balance_cents) AS closing_balance_cents "
        "FROM latest l JOIN account_balance_daily b ON b.account_id = l.account_id "
        "AND b.balance_date = l.balance_date JOIN account a ON a.account_id = b.account_id "
        "GROUP BY a.ownership_type ORDER BY a.ownership_type",
        ("balance", "account"),
    )
    add(
        "transactions",
        "medium",
        "What is the card spend by merchant category?",
        "SELECT m.category_name, SUM(-t.amount_cents) AS spend_cents FROM transaction t "
        "JOIN merchant m ON m.merchant_id = t.merchant_id "
        "WHERE t.type_code = 'CARD_PURCHASE' AND t.amount_cents < 0 "
        "GROUP BY m.category_name ORDER BY spend_cents DESC",
        ("transaction", "merchant"),
    )
    add(
        "transactions",
        "medium",
        "What are the top 10 merchants by card spend?",
        "SELECT m.merchant_name, SUM(-t.amount_cents) AS spend_cents FROM transaction t "
        "JOIN merchant m ON m.merchant_id = t.merchant_id "
        "WHERE t.type_code = 'CARD_PURCHASE' AND t.amount_cents < 0 "
        "GROUP BY m.merchant_name ORDER BY spend_cents DESC LIMIT 10",
        ("transaction", "merchant"),
    )
    add(
        "transactions",
        "medium",
        "What is the average transaction amount by type?",
        "SELECT type_code, AVG(ABS(amount_cents)) AS average_amount_cents FROM transaction "
        "GROUP BY type_code ORDER BY type_code",
        ("transaction",),
    )
    add(
        "payments",
        "medium",
        "Which direct debit authorised entities have the most payments?",
        "SELECT m.authorised_entity_name, COUNT(*) AS payment_count FROM payment p "
        "JOIN direct_debit_mandate m ON m.mandate_id = p.mandate_id "
        "WHERE p.payment_type = 'DIRECT_DEBIT' GROUP BY m.authorised_entity_name ORDER BY payment_count DESC",
        ("payment", "direct_debit"),
    )
    add(
        "applications",
        "medium",
        "What is the average requested amount by application type?",
        "SELECT application_type, AVG(requested_amount_cents) AS average_requested_cents "
        "FROM application GROUP BY application_type ORDER BY application_type",
        ("application",),
    )
    add(
        "applications",
        "medium",
        "How many application assessments have each risk grade?",
        "SELECT risk_grade, COUNT(*) AS assessment_count FROM application_assessment "
        "GROUP BY risk_grade ORDER BY risk_grade",
        ("application", "assessment"),
    )
    add(
        "hardship",
        "medium",
        "What is the average reduced payment by arrangement type?",
        "SELECT arrangement_type, AVG(reduced_payment_cents) AS average_reduced_payment_cents "
        "FROM hardship_arrangement GROUP BY arrangement_type ORDER BY arrangement_type",
        ("hardship",),
    )
    add(
        "insurance",
        "medium",
        "What is the average claim settlement time in days by policy type?",
        "SELECT p.policy_type, AVG(DATE_DIFF('day', c.lodged_at, c.settled_at)) AS average_days "
        "FROM insurance_claim c JOIN insurance_policy p ON p.policy_id = c.policy_id "
        "WHERE c.settled_at IS NOT NULL GROUP BY p.policy_type ORDER BY p.policy_type",
        ("insurance",),
    )
    add(
        "service",
        "medium",
        "How many complaints are linked to a hardship case?",
        "SELECT COUNT(*) AS linked_complaints FROM complaint WHERE hardship_case_id IS NOT NULL",
        ("complaint", "hardship"),
    )
    add(
        "consent",
        "medium",
        "Which customer has the most accounts shared under active consents?",
        "SELECT c.customer_id, COUNT(DISTINCT ca.account_id) AS shared_account_count "
        "FROM consent c JOIN consent_account ca ON ca.consent_id = c.consent_id "
        "WHERE c.status = 'ACTIVE' GROUP BY c.customer_id ORDER BY shared_account_count DESC, c.customer_id LIMIT 1",
        ("consent", "customer"),
    )
    add(
        "credit_risk",
        "medium",
        "How many credit cards are over their credit limit on the latest balance date?",
        "WITH latest AS (SELECT account_id, MAX(balance_date) AS balance_date "
        "FROM account_balance_daily GROUP BY account_id) "
        "SELECT COUNT(*) AS over_limit_accounts FROM latest l "
        "JOIN account_balance_daily b ON b.account_id = l.account_id AND b.balance_date = l.balance_date "
        "JOIN account a ON a.account_id = b.account_id "
        "JOIN product p ON p.product_id = a.product_id "
        "WHERE p.category = 'CRED_AND_CHRG_CARDS' AND b.is_over_limit",
        ("balance", "risk"),
    )
    add(
        "loans",
        "medium",
        "What is the total scheduled instalment amount by loan schedule status?",
        "SELECT status, SUM(scheduled_instalment_cents) AS scheduled_amount_cents "
        "FROM loan_repayment_schedule GROUP BY status ORDER BY status",
        ("loan",),
    )
    add(
        "transactions",
        "medium",
        "How many transactions occurred per channel?",
        "SELECT channel, COUNT(*) AS transaction_count FROM transaction "
        "GROUP BY channel ORDER BY channel",
        ("transaction",),
    )
    add(
        "filters",
        "easy",
        "How many customers have an account in the transaction/savings category?",
        "SELECT COUNT(DISTINCT r.party_id) AS customer_count FROM account_party_role r "
        "JOIN account a ON a.account_id = r.account_id "
        "JOIN product p ON p.product_id = a.product_id "
        "WHERE p.category = 'TRANS_AND_SAVINGS_ACCOUNTS' AND r.role IN ('PRIMARY_HOLDER', 'JOINT_HOLDER')",
        ("customer", "account"),
    )

    for category in CATEGORIES:
        add(
            "filters",
            "easy",
            f"How many accounts are in product category {category}?",
            f"SELECT COUNT(*) AS account_count FROM account a JOIN product p "
            f"ON p.product_id = a.product_id WHERE p.category = '{category}'",
            ("account", "product"),
        )
    for segment in SEGMENTS:
        add(
            "filters",
            "easy",
            f"How many customers are in segment {segment}?",
            f"SELECT COUNT(*) AS customer_count FROM customer WHERE segment = '{segment}'",
            ("customer",),
        )
    for state_code in STATES:
        add(
            "geography",
            "easy",
            f"How many residential addresses are in state code {state_code}?",
            f"SELECT COUNT(*) AS address_count FROM party_address pa "
            f"JOIN address a ON a.address_id = pa.address_id "
            f"WHERE pa.purpose = 'RESIDENTIAL' AND a.state_code = '{state_code}'",
            ("geography",),
        )
    for type_code in TRANSACTION_TYPES:
        add(
            "transactions",
            "easy",
            f"How many transactions have type {type_code}?",
            f"SELECT COUNT(*) AS transaction_count FROM transaction WHERE type_code = '{type_code}'",
            ("transaction",),
        )
    for merchant_category in MERCHANT_CATEGORIES:
        add(
            "transactions",
            "easy",
            f"How many card-purchase transactions are in merchant category {merchant_category}?",
            f"SELECT COUNT(*) AS transaction_count FROM transaction t "
            f"JOIN merchant m ON m.merchant_id = t.merchant_id "
            f"WHERE t.type_code = 'CARD_PURCHASE' AND m.category_code = '{merchant_category}'",
            ("transaction", "merchant"),
        )
    for channel in CHANNELS:
        add(
            "transactions",
            "easy",
            f"How many transactions use channel {channel}?",
            f"SELECT COUNT(*) AS transaction_count FROM transaction WHERE channel = '{channel}'",
            ("transaction",),
        )
    for application_type in APPLICATION_TYPES:
        add(
            "applications",
            "easy",
            f"How many applications have type {application_type}?",
            f"SELECT COUNT(*) AS application_count FROM application WHERE application_type = '{application_type}'",
            ("application",),
        )
    for payment_type in PAYMENT_TYPES:
        add(
            "payments",
            "easy",
            f"How many payments have type {payment_type}?",
            f"SELECT COUNT(*) AS payment_count FROM payment WHERE payment_type = '{payment_type}'",
            ("payment",),
        )
    for status in HARDSHIP_STATUSES:
        add(
            "hardship",
            "easy",
            f"How many hardship cases have status {status}?",
            f"SELECT COUNT(*) AS case_count FROM hardship_case WHERE status = '{status}'",
            ("hardship",),
        )
    for policy_type in INSURANCE_TYPES:
        add(
            "insurance",
            "easy",
            f"How many insurance policies have policy type {policy_type}?",
            f"SELECT COUNT(*) AS policy_count FROM insurance_policy WHERE policy_type = '{policy_type}'",
            ("insurance",),
        )

    return questions


def write_sql_pack(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "questions.jsonl"
    lines = [json.dumps(question, sort_keys=True) for question in build_sql_questions()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
