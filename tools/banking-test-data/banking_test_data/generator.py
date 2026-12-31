"""Synthetic banking test dataset generator.

The smoke generator keeps activity and balance derivation in memory for rich
cross-entity linkage; standard-scale activity is generated in DuckDB set-based
stages from ``standard_activity``. Every random draw comes from a keyed stream
for the owning entity.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from duckdb import DuckDBPyConnection

from .ids import make_id
from .profiles import GEOGRAPHY_EDITION, Profile
from .reference import REFERENCE_DIR, load_reference
from .rng import DeterministicRandom, stream
from .standard_activity import generate_standard_activity

GIVEN_NAMES = (
    "Alex",
    "Amelia",
    "Ben",
    "Chloe",
    "Daniel",
    "Emma",
    "Ethan",
    "Grace",
    "Hannah",
    "Isaac",
    "Jack",
    "Liam",
    "Mia",
    "Noah",
    "Olivia",
    "Ruby",
    "Sam",
    "Zoe",
)
FAMILY_NAMES = (
    "Anderson",
    "Baker",
    "Campbell",
    "Davis",
    "Evans",
    "Foster",
    "Grant",
    "Harris",
    "Irwin",
    "Jones",
    "Kelly",
    "Lewis",
    "Martin",
    "Nelson",
    "Owens",
    "Parker",
    "Quinn",
    "Reed",
    "Smith",
    "Taylor",
)
ORG_PREFIXES = (
    "Harbour",
    "Riverside",
    "Southern Cross",
    "Blue Gum",
    "Northside",
    "Coastal",
    "Summit",
    "Laneway",
    "Brightwater",
    "Redwood",
)
ORG_SUFFIXES = (
    "Trading",
    "Services",
    "Works",
    "Logistics",
    "Consulting",
    "Foods",
    "Manufacturing",
    "Design",
    "Health",
    "Retail",
)
STREET_NAMES = (
    "Wattle",
    "Banksia",
    "Acacia",
    "Harbour",
    "Station",
    "Park",
    "Church",
    "George",
    "King",
    "Queen",
    "Bridge",
    "High",
    "Victoria",
    "Albert",
    "Flinders",
    "Collins",
)
STREET_TYPES = ("Street", "Road", "Avenue", "Parade", "Drive", "Close", "Way")
EMPLOYERS = (
    "Harbour Group",
    "Southern Cross Services",
    "Brightwater Health",
    "Northside Works",
    "Coastal Foods",
)
PAYEE_NAMES = (
    "Spark Energy",
    "Clearwater Utility",
    "Connect Mobile",
    "Riverside Rentals",
    "Coastal Insurance",
)

TRANSACTION_TYPES: tuple[tuple[str, str, str, str], ...] = (
    ("SALARY", "Salary credit", "TRANSFER_INCOMING", "CREDIT"),
    ("BUSINESS_RECEIPT", "Business receipt", "TRANSFER_INCOMING", "CREDIT"),
    ("CARD_PURCHASE", "Card purchase", "PAYMENT", "DEBIT"),
    ("DIRECT_DEBIT", "Direct debit", "DIRECT_DEBIT", "DEBIT"),
    ("INTERNAL_TRANSFER_OUT", "Internal transfer out", "TRANSFER_OUTGOING", "DEBIT"),
    ("INTERNAL_TRANSFER_IN", "Internal transfer in", "TRANSFER_INCOMING", "CREDIT"),
    ("CARD_PAYMENT_OUT", "Card payment out", "PAYMENT", "DEBIT"),
    ("CARD_PAYMENT_IN", "Card payment in", "PAYMENT", "CREDIT"),
    ("LOAN_REPAYMENT_OUT", "Loan repayment out", "PAYMENT", "DEBIT"),
    ("LOAN_REPAYMENT_IN", "Loan repayment in", "PAYMENT", "CREDIT"),
    ("LOAN_DRAWDOWN_OUT", "Loan drawdown out", "OTHER", "DEBIT"),
    ("LOAN_DRAWDOWN_IN", "Loan drawdown in", "OTHER", "CREDIT"),
    ("INTEREST_CHARGED", "Interest charged", "INTEREST_CHARGED", "DEBIT"),
    ("INTEREST_PAID", "Interest paid", "INTEREST_PAID", "CREDIT"),
    ("FEE", "Account fee", "FEE", "DEBIT"),
    ("REFUND", "Refund", "OTHER", "CREDIT"),
)


def add_months(value: date, months: int) -> date:
    total = value.year * 12 + (value.month - 1) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def month_windows(start: date, end: date) -> list[tuple[date, date]]:
    windows: list[tuple[date, date]] = []
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        last_day = calendar.monthrange(cursor.year, cursor.month)[1]
        month_start = max(date(cursor.year, cursor.month, 1), start)
        month_end = min(date(cursor.year, cursor.month, last_day), end)
        if month_start <= month_end:
            windows.append((month_start, month_end))
        cursor = add_months(cursor, 1)
    return windows


@dataclass
class GeneratedAccount:
    account_id: str
    kind: str
    owner: dict[str, Any]
    product_id: str
    open_date: date
    ownership_type: str
    rate_bps: int
    credit_limit_cents: int
    card_id: str | None
    initial_balance_cents: int
    principal_cents: int = 0
    term_months: int = 0
    maturity_date: date | None = None
    status: str = "OPEN"
    close_date: date | None = None


class DatasetGenerator:
    def __init__(
        self,
        connection: DuckDBPyConnection,
        profile: Profile,
        seed: int,
        reference_dir: Path = REFERENCE_DIR,
    ) -> None:
        self.connection = connection
        self.profile = profile
        self.seed = seed
        self.reference_dir = reference_dir
        self.personal_rows: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
        self.counters: dict[str, int] = defaultdict(int)
        self.transactions: list[tuple[Any, ...]] = []
        self.payments: list[tuple[Any, ...]] = []
        self.events: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.payments_by_id: dict[str, dict[str, Any]] = {}
        self.accounts: list[GeneratedAccount] = []
        self.customers: list[dict[str, Any]] = []
        self.personal_customers: list[dict[str, Any]] = []
        self.org_customers: list[dict[str, Any]] = []
        self.cards: list[dict[str, Any]] = []
        self.loan_schedules: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.card_statements: list[tuple[Any, ...]] = []
        self.loan_allocations: list[tuple[Any, ...]] = []
        self.offset_links: list[tuple[Any, ...]] = []
        self.payees: list[tuple[Any, ...]] = []
        self.mandates: list[tuple[Any, ...]] = []
        self.scheduled_payments: list[tuple[Any, ...]] = []
        self.scheduled_payment_legs: list[tuple[Any, ...]] = []
        self.balance_daily: list[tuple[Any, ...]] = []
        self.balance_monthly: list[tuple[Any, ...]] = []
        self.phase2_rows: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
        self.phase3_rows: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
        self._load_reference_data()

    def next_id(self, prefix: str, width: int = 6) -> str:
        self.counters[prefix] += 1
        return make_id(prefix, self.counters[prefix], width)

    def _load_reference_data(self) -> None:
        summary = load_reference(self.connection, self.reference_dir)
        self.reference_summary = summary
        self.geo_sa3 = self.connection.execute(
            "SELECT sa3_code, sa3_name, state_code, state_name, population_erp "
            "FROM geo_sa3 WHERE population_erp IS NOT NULL AND population_erp > 0 ORDER BY sa3_code"
        ).fetchall()
        self.sa2_by_sa3: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for sa2_code, sa2_name, sa3_code in self.connection.execute(
            "SELECT sa2_code, sa2_name, sa3_code FROM geo_sa2 ORDER BY sa2_code"
        ).fetchall():
            self.sa2_by_sa3[str(sa3_code)].append((str(sa2_code), str(sa2_name)))
        self.sa1_by_sa2: dict[str, list[str]] = defaultdict(list)
        for sa1_code, sa2_code in self.connection.execute(
            "SELECT sa1_code, sa2_code FROM geo_sa1 ORDER BY sa1_code"
        ).fetchall():
            self.sa1_by_sa2[str(sa2_code)].append(str(sa1_code))
        self.postcode_by_sa1: dict[str, str] = {
            str(sa1_code): str(postcode)
            for postcode, sa1_code in self.connection.execute(
                "SELECT postcode, sa1_code FROM geo_postcode_sa1 ORDER BY postcode, sa1_code"
            ).fetchall()
        }
        self.branches_by_state: dict[str, list[str]] = defaultdict(list)
        for branch_id, state_code in self.connection.execute(
            "SELECT branch_id, state_code FROM branch ORDER BY branch_id"
        ).fetchall():
            self.branches_by_state[str(state_code)].append(str(branch_id))
        self.product_rate: dict[str, tuple[str, int]] = {}
        for product_id, rate_type, annual_rate_bps in self.connection.execute(
            "SELECT product_id, rate_type, annual_rate_bps FROM product_rate "
            "ORDER BY product_id, effective_from, rate_id"
        ).fetchall():
            self.product_rate.setdefault(str(product_id), (str(rate_type), int(annual_rate_bps)))
        self.merchants = self.connection.execute(
            "SELECT merchant_id, merchant_name, category_code, category_name FROM merchant ORDER BY merchant_id"
        ).fetchall()
        self.reference_products = {
            str(row[0]): str(row[1])
            for row in self.connection.execute(
                "SELECT product_id, category FROM product"
            ).fetchall()
        }
        self.connection.executemany(
            "INSERT INTO transaction_type (type_code, name, cdr_type, direction) VALUES (?, ?, ?, ?)",
            TRANSACTION_TYPES,
        )

    def run(self) -> dict[str, Any]:
        if self.profile.name == "standard":
            self._generate_customers()
            self._generate_accounts()
            self._generate_lending_and_protection()
            self._generate_service_and_consents()
            self._insert_all()
            counts = generate_standard_activity(self.connection, self.profile, self.seed)
            self._insert_loan_components()
            return self._summary(
                transactions=counts["transactions"],
                daily_balances=counts["daily_balances"],
                monthly_balances=counts["monthly_balances"],
            )
        self._generate_customers()
        self._generate_accounts()
        self._generate_hardship()
        self._generate_activity()
        self._generate_applications()
        self._generate_insurance()
        self._generate_service_and_consents()
        self._insert_all()
        self._insert_loan_components()
        return self._summary(
            transactions=sum(len(events) for events in self.events.values()),
            daily_balances=len(self.balance_daily),
            monthly_balances=len(self.balance_monthly),
        )

    def _summary(
        self, *, transactions: int, daily_balances: int, monthly_balances: int
    ) -> dict[str, Any]:
        return {
            "profile": self.profile.name,
            "customers": len(self.customers),
            "accounts": len(self.accounts),
            "transactions": transactions,
            "daily_balances": daily_balances,
            "monthly_balances": monthly_balances,
            "logical_counts": {
                **{key: len(value) for key, value in self.personal_rows.items() if value},
                **{key: len(value) for key, value in self.phase2_rows.items() if value},
                **{key: len(value) for key, value in self.phase3_rows.items() if value},
            },
        }

    def _insert_loan_components(self) -> None:
        self.connection.execute(
            """
            INSERT INTO transaction_component (
                component_id, transaction_id, component_type, amount_cents
            )
            SELECT
                'COMP-' || allocation_id || '-PRINCIPAL',
                transaction_id,
                'PRINCIPAL',
                principal_cents
            FROM loan_repayment_allocation
            WHERE principal_cents > 0
            UNION ALL
            SELECT
                'COMP-' || allocation_id || '-INTEREST',
                transaction_id,
                'INTEREST',
                interest_cents
            FROM loan_repayment_allocation
            WHERE interest_cents > 0
            """
        )

    # ------------------------------------------------------------------ customers
    def _sample_geography(self, rng: DeterministicRandom) -> dict[str, str]:
        sa3 = rng.weighted_choice(self.geo_sa3, [float(row[4]) for row in self.geo_sa3])
        sa3_code, sa3_name, state_code, state_name, _population = sa3
        sa2_code, sa2_name = rng.choice(self.sa2_by_sa3[str(sa3_code)])
        sa1_code = rng.choice(self.sa1_by_sa2[sa2_code])
        postcode = self.postcode_by_sa1[sa1_code]
        return {
            "sa3_code": str(sa3_code),
            "sa3_name": str(sa3_name),
            "state_code": str(state_code),
            "state_name": str(state_name),
            "sa2_code": sa2_code,
            "sa2_name": sa2_name,
            "sa1_code": sa1_code,
            "postcode": postcode,
        }

    def _new_address(self, rng: DeterministicRandom, geo: dict[str, str]) -> str:
        address_id = self.next_id("ADDR")
        number = rng.randint(1, 240)
        street = f"{rng.choice(STREET_NAMES)} {rng.choice(STREET_TYPES)}"
        locality = geo["sa3_name"]
        self.personal_rows["address"].append(
            (
                address_id,
                f"{number} {street}",
                None,
                locality,
                geo["state_code"],
                geo["postcode"],
                "AU",
                geo["sa1_code"],
                GEOGRAPHY_EDITION,
                "ASGS_2026_ED4_REFERENCE",
                True,
            )
        )
        return address_id

    def _make_party(
        self, party_type: str, legal_name: str, created_at: date, status: str = "ACTIVE"
    ) -> str:
        party_id = self.next_id("PARTY")
        self.personal_rows["party"].append(
            (
                party_id,
                party_type,
                legal_name,
                legal_name,
                datetime.combine(created_at, time(9, 0)),
                status,
            )
        )
        return party_id

    def _generate_customers(self) -> None:
        personal_count = int(self.profile.customers * 0.9)
        org_count = self.profile.customers - personal_count
        kinds = ["PERSON"] * personal_count + ["ORGANISATION"] * org_count
        rng = stream(self.seed, "customer-mix")
        kinds = rng.shuffle(kinds)
        for index, kind in enumerate(kinds, start=1):
            customer_rng = stream(self.seed, "customer", index)
            customer_status = customer_rng.weighted_choice(
                ["ACTIVE", "DORMANT", "SUSPENDED", "CLOSED"], [0.88, 0.08, 0.02, 0.02]
            )
            if kind == "PERSON":
                party_status = customer_rng.weighted_choice(
                    ["ACTIVE", "INACTIVE", "DECEASED"], [0.94, 0.04, 0.02]
                )
            else:
                party_status = customer_rng.weighted_choice(
                    ["ACTIVE", "INACTIVE", "DISSOLVED"], [0.95, 0.03, 0.02]
                )
            if customer_status == "CLOSED":
                party_status = "INACTIVE" if kind == "PERSON" else "DISSOLVED"
            geo = self._sample_geography(customer_rng)
            address_id = self._new_address(customer_rng, geo)
            customer_since = self.profile.as_of_date - timedelta(
                days=customer_rng.randint(30, 3000)
            )
            if kind == "PERSON":
                given = customer_rng.choice(GIVEN_NAMES)
                family = customer_rng.choice(FAMILY_NAMES)
                legal_name = f"{given} {family}"
                party_id = self._make_party(
                    "PERSON", legal_name, customer_since, status=party_status
                )
                age = customer_rng.randint(18, 82)
                dob = date(
                    self.profile.as_of_date.year - age,
                    customer_rng.randint(1, 12),
                    customer_rng.randint(1, 28),
                )
                self.personal_rows["person"].append(
                    (
                        party_id,
                        given,
                        family,
                        dob,
                        customer_rng.choice(["F", "M", "X"]),
                        f"{customer_rng.randint(1000, 9999)}",
                        customer_rng.choice(
                            ["AUSTRALIAN_CITIZEN", "PERMANENT_RESIDENT", "TEMPORARY_RESIDENT"]
                        ),
                    )
                )
                customer = {
                    "customer_id": self.next_id("CUST"),
                    "party_id": party_id,
                    "party_type": "PERSON",
                    "legal_name": legal_name,
                    "given_name": given,
                    "family_name": family,
                    "geo": geo,
                    "customer_since": customer_since,
                    "status": customer_status,
                    "accounts": [],
                }
                self.personal_customers.append(customer)
            else:
                org_name = (
                    f"{customer_rng.choice(ORG_PREFIXES)} {customer_rng.choice(ORG_SUFFIXES)}"
                )
                party_id = self._make_party(
                    "ORGANISATION", org_name, customer_since, status=party_status
                )
                self.personal_rows["organisation"].append(
                    (
                        party_id,
                        org_name,
                        org_name,
                        customer_rng.randint(10_000_000_000, 99_999_999_999).__str__(),
                        customer_rng.randint(100_000_000, 999_999_999).__str__(),
                        customer_rng.choice(["62", "42", "45", "72", "86"]),
                        customer_rng.choice(["COMPANY", "TRUST", "PARTNERSHIP"]),
                        customer_since - timedelta(days=customer_rng.randint(30, 4000)),
                        customer_rng.choice(["1-4", "5-19", "20-199", "200+"]),
                        customer_rng.choice(["under_2m", "2m_10m", "10m_50m", "over_50m"]),
                    )
                )
                signatory_party_id = self._make_party(
                    "PERSON",
                    f"{customer_rng.choice(GIVEN_NAMES)} {customer_rng.choice(FAMILY_NAMES)}",
                    customer_since,
                )
                self.personal_rows["person"].append(
                    (
                        signatory_party_id,
                        "Director",
                        org_name.split()[0],
                        date(self.profile.as_of_date.year - customer_rng.randint(30, 68), 1, 1),
                        "X",
                        None,
                        "AUSTRALIAN_CITIZEN",
                    )
                )
                relationship_id = self.next_id("REL")
                self.personal_rows["party_relationship"].append(
                    (
                        relationship_id,
                        party_id,
                        signatory_party_id,
                        "DIRECTOR",
                        10000,
                        customer_since,
                        None,
                    )
                )
                customer = {
                    "customer_id": self.next_id("CUST"),
                    "party_id": party_id,
                    "party_type": "ORGANISATION",
                    "legal_name": org_name,
                    "signatory_party_id": signatory_party_id,
                    "geo": geo,
                    "customer_since": customer_since,
                    "status": customer_status,
                    "accounts": [],
                }
                self.org_customers.append(customer)
            customer_number = f"CUST{len(self.customers) + 1:07d}"
            segment = (
                customer_rng.choice(["RETAIL", "RETAIL", "RETAIL", "PREMIER"])
                if kind == "PERSON"
                else customer_rng.choice(["SMALL_BUSINESS", "SMALL_BUSINESS", "COMMERCIAL"])
            )
            self.personal_rows["customer"].append(
                (
                    customer["customer_id"],
                    customer["party_id"],
                    customer_number,
                    customer_since,
                    segment,
                    customer_status,
                    customer_rng.choice(["ONLINE", "BRANCH", "MOBILE", "BROKER"]),
                )
            )
            customer["customer_number"] = customer_number
            self.personal_rows["party_address"].append(
                (
                    customer["party_id"],
                    address_id,
                    "RESIDENTIAL" if kind == "PERSON" else "REGISTERED",
                    customer_since,
                    True,
                    None,
                )
            )
            primary_contact_type = customer_rng.weighted_choice(
                ["MOBILE", "PHONE", "EMAIL"], [0.82, 0.15, 0.03]
            )
            email_value = f"customer{len(self.customers) + 1}@example.com"
            if primary_contact_type == "MOBILE":
                primary_contact_value = (
                    f"04{customer_rng.randint(10, 99)} "
                    f"{customer_rng.randint(100, 999)} {customer_rng.randint(100, 999)}"
                )
            elif primary_contact_type == "PHONE":
                primary_contact_value = (
                    f"0{customer_rng.choice([2, 3, 7, 8])} "
                    f"{customer_rng.randint(1000, 9999)} {customer_rng.randint(1000, 9999)}"
                )
            else:
                primary_contact_value = email_value
            contact_id = self.next_id("CONTACT")
            self.personal_rows["party_contact"].append(
                (
                    contact_id,
                    customer["party_id"],
                    primary_contact_type,
                    primary_contact_value,
                    primary_contact_type,
                    True,
                )
            )
            secondary_contact_type = "EMAIL" if primary_contact_type != "EMAIL" else "PHONE"
            secondary_contact_value = (
                email_value
                if secondary_contact_type == "EMAIL"
                else f"0{customer_rng.choice([2, 3, 7, 8])} "
                f"{customer_rng.randint(1000, 9999)} {customer_rng.randint(1000, 9999)}"
            )
            email_contact_id = self.next_id("CONTACT")
            self.personal_rows["party_contact"].append(
                (
                    email_contact_id,
                    customer["party_id"],
                    secondary_contact_type,
                    secondary_contact_value,
                    secondary_contact_type,
                    False,
                )
            )
            self.customers.append(customer)

    # ------------------------------------------------------------------ accounts
    def _account_plan(self) -> list[tuple[str, dict[str, Any]]]:
        plan: list[tuple[str, dict[str, Any]]] = []
        personal = [
            customer for customer in self.personal_customers if customer.get("status") != "CLOSED"
        ]
        orgs = [customer for customer in self.org_customers if customer.get("status") != "CLOSED"]
        rng = stream(self.seed, "account-plan")
        personal = rng.shuffle(personal)
        orgs = rng.shuffle(orgs)
        for customer in personal:
            plan.append(("transaction", customer))
        for customer in orgs:
            plan.append(("business_transaction", customer))
        remaining = max(0, self.profile.accounts - len(plan))
        shares = (
            ("savings", 0.33, personal),
            ("credit_card", 0.30, personal),
            ("personal_loan", 0.13, personal),
            ("home_loan", 0.10, personal),
            ("term_deposit", 0.07, personal),
            ("business_loan", 0.04, orgs),
            ("overdraft", 0.03, orgs),
        )
        allocated = 0
        counts: list[tuple[str, int, list[dict[str, Any]]]] = []
        for kind, share, pool in shares:
            count = int(remaining * share)
            counts.append((kind, count, pool))
            allocated += count
        if counts:
            kind, count, pool = counts[0]
            counts[0] = (kind, count + (remaining - allocated), pool)
        for kind, count, pool in counts:
            if not pool or count <= 0:
                continue
            shuffled = rng.shuffle(pool)
            for index in range(count):
                plan.append((kind, shuffled[index % len(shuffled)]))
        return plan[: self.profile.accounts]

    def _generate_accounts(self) -> None:
        history_start = self.profile.history_start
        for index, (kind, owner) in enumerate(self._account_plan(), start=1):
            account_rng = stream(self.seed, "account", index)
            account_id = self.next_id("ACCT")
            product_id = {
                "transaction": "PROD-TXN-01",
                "business_transaction": "PROD-TXN-01",
                "savings": "PROD-SAV-01",
                "term_deposit": "PROD-TD-12",
                "personal_loan": "PROD-PL-01",
                "home_loan": account_rng.choice(["PROD-HL-01", "PROD-HL-02"]),
                "business_loan": "PROD-BL-01",
                "overdraft": "PROD-OD-01",
                "credit_card": account_rng.choice(["PROD-CC-01", "PROD-CC-02"]),
            }[kind]
            is_loan = kind in {"personal_loan", "home_loan", "business_loan"}
            history_days = (self.profile.as_of_date - history_start).days
            if is_loan:
                open_date = history_start
            elif kind == "term_deposit":
                open_date = self.profile.as_of_date - timedelta(days=account_rng.randint(40, 330))
            elif kind in {"savings", "credit_card", "overdraft"}:
                open_date = history_start + timedelta(
                    days=account_rng.randint(max(0, history_days - 300), history_days - 30)
                )
            else:
                open_date = history_start - timedelta(days=account_rng.randint(30, 730))
            account_status = account_rng.weighted_choice(
                ["OPEN", "CLOSED", "SUSPENDED", "PENDING"], [0.90, 0.055, 0.025, 0.02]
            )
            close_date = None
            if kind == "term_deposit" or (is_loan and account_status in {"CLOSED", "PENDING"}):
                account_status = "OPEN"
            if account_status == "CLOSED":
                earliest_close = open_date + timedelta(days=30)
                latest_close = self.profile.as_of_date - timedelta(days=30)
                if earliest_close <= latest_close:
                    close_date = rng_date_between(account_rng, earliest_close, latest_close)
                else:
                    account_status = "OPEN"
            if account_status == "PENDING":
                open_date = self.profile.as_of_date - timedelta(days=account_rng.randint(1, 25))
            rate_type, rate_bps = self.product_rate.get(str(product_id), ("STANDARD_VARIABLE", 0))
            ownership_type = "BUSINESS" if owner["party_type"] == "ORGANISATION" else "INDIVIDUAL"
            if kind == "credit_card":
                credit_limit = account_rng.randint(200_000, 2_000_000)
            elif kind == "overdraft":
                credit_limit = account_rng.randint(100_000, 2_000_000)
            else:
                credit_limit = 0
            principal = 0
            term_months = 0
            maturity_date = None
            if is_loan:
                principal = {
                    "personal_loan": account_rng.randint(500_000, 5_000_000),
                    "home_loan": account_rng.randint(20_000_000, 100_000_000),
                    "business_loan": account_rng.randint(5_000_000, 50_000_000),
                }[kind]
                term_months = {
                    "personal_loan": account_rng.randint(24, 84),
                    "home_loan": account_rng.randint(240, 360),
                    "business_loan": account_rng.randint(36, 120),
                }[kind]
                maturity_date = add_months(open_date, term_months)
            if kind == "term_deposit":
                principal = account_rng.randint(500_000, 15_000_000)
                term_months = 12
                maturity_date = add_months(open_date, term_months)
            joint_holder: dict[str, Any] | None = None
            if (
                kind in {"transaction", "savings"}
                and owner["party_type"] == "PERSON"
                and account_rng.random() < 0.15
                and len(self.personal_customers) > 1
            ):
                candidates = [
                    c for c in self.personal_customers if c["party_id"] != owner["party_id"]
                ]
                joint_holder = account_rng.choice(candidates)
                ownership_type = "JOINT"
            branch_pool = self.branches_by_state.get(owner["geo"]["state_code"]) or [
                branch[0]
                for branch in self.connection.execute(
                    "SELECT branch_id FROM branch ORDER BY branch_id"
                ).fetchall()
            ]
            branch_id = account_rng.choice(branch_pool)
            display_name = f"{owner['legal_name']} {kind.replace('_', ' ').title()}"
            account_row = (
                account_id,
                f"****{account_rng.randint(1000, 9999)}",
                f"999-{owner['geo']['state_code']}{index % 100:02d}",
                product_id,
                display_name,
                None,
                open_date,
                close_date,
                account_status,
                "AUD",
                ownership_type,
                branch_id,
                account_rng.choice(["ONLINE", "BRANCH", "MOBILE"]),
                None,
            )
            self.personal_rows["account"].append(account_row)
            self.personal_rows["account_party_role"].append(
                (
                    account_id,
                    owner["party_id"],
                    "PRIMARY_HOLDER",
                    open_date,
                    True,
                    10000 if joint_holder is None else 5000,
                    "FULL",
                    close_date,
                )
            )
            if joint_holder is not None:
                self.personal_rows["account_party_role"].append(
                    (
                        account_id,
                        joint_holder["party_id"],
                        "JOINT_HOLDER",
                        open_date,
                        False,
                        5000,
                        "FULL",
                        close_date,
                    )
                )
            if owner["party_type"] == "ORGANISATION":
                self.personal_rows["account_party_role"].append(
                    (
                        account_id,
                        owner["signatory_party_id"],
                        "SIGNATORY",
                        open_date,
                        False,
                        None,
                        "SIGNATORY",
                        close_date,
                    )
                )
            self.personal_rows["account_rate_history"].append(
                (
                    self.next_id("RATE"),
                    account_id,
                    open_date,
                    close_date,
                    rate_type,
                    rate_bps,
                    0,
                    None,
                )
            )
            if credit_limit:
                self.personal_rows["account_limit_history"].append(
                    (
                        self.next_id("LIMIT"),
                        account_id,
                        None,
                        "CREDIT_LIMIT" if kind == "credit_card" else "OVERDRAFT_LIMIT",
                        open_date,
                        close_date,
                        credit_limit,
                        "ORIGINAL",
                    )
                )
            card_id = None
            if account_status != "PENDING" and (
                kind == "credit_card"
                or (kind in {"transaction", "business_transaction"} and account_rng.random() < 0.55)
            ):
                card_id = self.next_id("CARD")
                card_type = "CREDIT" if kind == "credit_card" else "DEBIT"
                expiry_date = add_months(open_date, 36)
                if account_status == "CLOSED":
                    card_status = "CANCELLED"
                    card_cancelled_at = close_date
                elif expiry_date < self.profile.as_of_date:
                    card_status = "EXPIRED"
                    card_cancelled_at = None
                else:
                    card_status = account_rng.weighted_choice(["ACTIVE", "BLOCKED"], [0.97, 0.03])
                    card_cancelled_at = None
                card = {
                    "card_id": card_id,
                    "account_id": account_id,
                    "holder_party_id": owner["party_id"],
                    "card_type": card_type,
                    "scheme": "EFTPOS"
                    if card_type == "DEBIT"
                    else account_rng.choice(["VISA", "MASTERCARD"]),
                    "masked_pan": f"****-****-****-{account_rng.randint(1000, 9999)}",
                    "expiry_date": expiry_date,
                    "status": card_status,
                    "issued_at": open_date,
                    "cancelled_at": card_cancelled_at,
                    "is_virtual": account_rng.random() < 0.1,
                }
                self.cards.append(card)
            if kind in {"transaction", "savings", "business_transaction", "overdraft"}:
                self.personal_rows["deposit_account"].append(
                    (account_id, "MONTHLY" if kind == "savings" else None)
                )
            elif kind == "term_deposit":
                self.personal_rows["term_deposit"].append(
                    (
                        account_id,
                        principal,
                        term_months,
                        rate_bps,
                        open_date,
                        maturity_date,
                        "AT_MATURITY",
                        "PAY_OUT_AT_MATURITY",
                    )
                )
            elif kind == "credit_card":
                self.personal_rows["credit_card_account"].append(
                    (
                        account_id,
                        account_rng.randint(44, 55),
                        account_rng.randint(150, 300),
                        account_rng.randint(1, 28),
                        "REWARDS" if product_id == "PROD-CC-02" else None,
                    )
                )
            elif is_loan:
                self.personal_rows["loan_account"].append(
                    (
                        account_id,
                        {
                            "personal_loan": "PERSONAL",
                            "home_loan": "OWNER_OCCUPIED",
                            "business_loan": "BUSINESS",
                        }[kind],
                        principal,
                        term_months,
                        "MONTHLY",
                        "PRINCIPAL_AND_INTEREST",
                        None,
                        maturity_date,
                        kind == "home_loan",
                    )
                )
                if is_loan:
                    self._build_loan_schedule(
                        account_id, principal, rate_bps, term_months, open_date
                    )
            generated = GeneratedAccount(
                account_id=account_id,
                kind=kind,
                owner=owner,
                product_id=product_id,
                open_date=open_date,
                ownership_type=ownership_type,
                rate_bps=rate_bps,
                credit_limit_cents=credit_limit,
                card_id=card_id,
                initial_balance_cents=0,
                principal_cents=principal,
                term_months=term_months,
                maturity_date=maturity_date,
                status=account_status,
                close_date=close_date,
            )
            self.accounts.append(generated)
            owner["accounts"].append(generated)
        self._link_offsets()

    def _link_offsets(self) -> None:
        for account in self.accounts:
            if account.kind != "home_loan":
                continue
            rng = stream(self.seed, "offset", account.account_id)
            candidates = [
                candidate
                for candidate in account.owner["accounts"]
                if candidate.kind in {"transaction", "savings"}
                and candidate.account_id != account.account_id
                and candidate.status == "OPEN"
            ]
            if candidates and rng.random() < 0.5:
                offset = rng.choice(candidates)
                self.offset_links.append(
                    (account.account_id, offset.account_id, self.profile.history_start, None)
                )

    def _build_loan_schedule(
        self, account_id: str, principal: int, rate_bps: int, term_months: int, start_date: date
    ) -> None:
        monthly_rate = (rate_bps / 10_000) / 12
        if monthly_rate == 0:
            payment = round(principal / term_months)
        else:
            factor = (1 + monthly_rate) ** term_months
            payment = round(principal * monthly_rate * factor / (factor - 1))
        balance = principal
        for number in range(1, term_months + 1):
            interest = round(balance * monthly_rate)
            principal_due = min(balance, payment - interest)
            total = payment
            if number == term_months:
                principal_due = balance
                total = principal_due + interest
            self.loan_schedules[account_id].append(
                {
                    "schedule_id": self.next_id("LRS"),
                    "account_id": account_id,
                    "payment_number": number,
                    "due_date": add_months(start_date, number),
                    "opening_balance_cents": balance,
                    "scheduled_instalment_cents": total,
                    "fees_due_cents": 0,
                    "total_due_cents": total,
                    "interest_cents": interest,
                    "principal_cents": principal_due,
                    "status": "SCHEDULED",
                }
            )
            balance -= principal_due

    # ------------------------------------------------------------------ activity
    def _generate_activity(self) -> None:
        for account in self.accounts:
            if account.status == "PENDING":
                continue
            if account.kind in {"transaction", "savings", "business_transaction", "overdraft"}:
                self._generate_deposit_activity(account)
            elif account.kind == "credit_card":
                self._generate_card_activity(account)
            elif account.kind in {"personal_loan", "home_loan", "business_loan"}:
                self._generate_loan_activity(account)
            elif account.kind == "term_deposit":
                self._generate_term_deposit_activity(account)
        self._derive_balances()

    def _add_payment(
        self,
        *,
        payment_type: str,
        amount_cents: int,
        from_account_id: str | None,
        to_account_id: str | None,
        payee_id: str | None = None,
        mandate_id: str | None = None,
        schedule_id: str | None = None,
        schedule_leg_number: int | None = None,
        initiator_party_id: str | None = None,
        counterparty_name: str | None = None,
        status: str = "COMPLETED",
        scheduled_date: date | None = None,
        channel: str = "INTERNAL",
        hardship_arrangement_id: str | None = None,
        failure_code: str | None = None,
        failure_reason: str | None = None,
    ) -> str:
        payment_id = self.next_id("PAY")
        event_date = scheduled_date or self.profile.as_of_date
        payment = {
            "payment_id": payment_id,
            "initiator_party_id": initiator_party_id,
            "from_account_id": from_account_id,
            "to_account_id": to_account_id,
            "payee_id": payee_id,
            "counterparty_name": counterparty_name,
            "mandate_id": mandate_id,
            "schedule_id": schedule_id,
            "schedule_leg_number": schedule_leg_number,
            "hardship_arrangement_id": hardship_arrangement_id,
            "payment_type": payment_type,
            "amount_cents": amount_cents,
            "currency": "AUD",
            "channel": channel,
            "status": status,
            "scheduled_date": scheduled_date,
            "executed_at": datetime.combine(event_date, time(12, 0))
            if status in {"COMPLETED", "FAILED", "REVERSED"}
            else None,
            "completed_at": datetime.combine(event_date, time(12, 1))
            if status == "COMPLETED"
            else None,
            "reference": f"REF-{payment_id}",
            "failure_code": failure_code,
            "failure_reason": failure_reason,
        }
        self.payments_by_id[payment_id] = payment
        return payment_id

    def _add_event(
        self,
        account_id: str,
        event_date: date,
        type_code: str,
        amount_cents: int,
        *,
        description: str,
        payment_id: str | None = None,
        merchant_id: str | None = None,
        payee_id: str | None = None,
        card_id: str | None = None,
        counterparty_account_id: str | None = None,
        channel: str | None = None,
        category_code: str | None = None,
        status: str = "POSTED",
    ) -> str:
        transaction_id = self.next_id("TXN", width=9)
        self.events[account_id].append(
            {
                "transaction_id": transaction_id,
                "account_id": account_id,
                "type_code": type_code,
                "status": status,
                "amount_cents": amount_cents,
                "currency": "AUD",
                "description": description,
                "reference": f"REF-{transaction_id}",
                "posting_date": event_date,
                "value_date": event_date,
                "execution_at": datetime.combine(event_date, time(11, 0)),
                "merchant_id": merchant_id,
                "payee_id": payee_id,
                "counterparty_account_id": counterparty_account_id,
                "card_id": card_id,
                "payment_id": payment_id,
                "instalment_plan_id": None,
                "channel": channel,
                "category_code": category_code,
                "fee_id": None,
                "biller_code": None,
                "crn": None,
                "end_to_end_id": None,
                "purpose_code": None,
                "npp_service": None,
                "reversal_of_transaction_id": None,
            }
        )
        return transaction_id

    def _make_payee(
        self, owner: dict[str, Any], name: str, payee_type: str, rng: DeterministicRandom
    ) -> str:
        payee_id = self.next_id("PAYEE")
        status = rng.weighted_choice(["ACTIVE", "INACTIVE"], [0.95, 0.05])
        self.payees.append(
            (
                payee_id,
                owner["party_id"],
                payee_type,
                name,
                name,
                f"999-{rng.randint(0, 999):03d}",
                f"****{rng.randint(1000, 9999)}",
                f"{rng.randint(100000, 999999)}" if payee_type == "BILLER" else None,
                None,
                status,
                self.profile.history_start,
            )
        )
        return payee_id

    def _make_mandate(
        self, account_id: str, name: str, rng: DeterministicRandom
    ) -> tuple[str, date | None]:
        mandate_id = self.next_id("MAND")
        status = rng.weighted_choice(["ACTIVE", "CANCELLED"], [0.92, 0.08])
        cancelled_at = None
        if status == "CANCELLED":
            cancelled_at = self.profile.as_of_date - timedelta(days=rng.randint(0, 180))
            cancelled_at = max(cancelled_at, self.profile.history_start)
        self.mandates.append(
            (
                mandate_id,
                account_id,
                name,
                f"{rng.randint(10_000_000_000, 99_999_999_999)}",
                None,
                None,
                status,
                self.profile.history_start,
                cancelled_at,
            )
        )
        return mandate_id, cancelled_at

    def _generate_deposit_activity(self, account: GeneratedAccount) -> None:
        rng = stream(self.seed, "deposit-activity", account.account_id)
        owner = account.owner
        start = max(self.profile.history_start, account.open_date)
        end = min(self.profile.as_of_date, account.close_date or self.profile.as_of_date)
        if start > end:
            return
        if account.kind == "overdraft":
            account.initial_balance_cents = 0
            return
        if account.kind == "business_transaction":
            initial = rng.randint(1_000_000, 20_000_000)
        elif account.kind == "savings":
            initial = rng.randint(500_000, 8_000_000)
        else:
            initial = rng.randint(200_000, 1_500_000)
        account.initial_balance_cents = initial
        windows = month_windows(start, end)
        if account.kind == "transaction" and owner["party_type"] == "PERSON" and rng.random() < 0.8:
            for month_start, month_end in windows:
                salary_date = max(
                    month_start, min(month_end, date(month_start.year, month_start.month, 15))
                )
                payment_id = self._add_payment(
                    payment_type="SALARY",
                    amount_cents=rng.randint(250_000, 850_000),
                    from_account_id=None,
                    to_account_id=account.account_id,
                    counterparty_name=rng.choice(EMPLOYERS),
                    scheduled_date=salary_date,
                    channel="NPP",
                )
                self._add_event(
                    account.account_id,
                    salary_date,
                    "SALARY",
                    self.payments_by_id[payment_id]["amount_cents"],
                    description=f"Salary from {self.payments_by_id[payment_id]['counterparty_name']}",
                    payment_id=payment_id,
                    channel="NPP",
                    category_code="SALARY",
                )
        if account.kind == "business_transaction":
            for month_start, month_end in windows:
                for _ in range(rng.randint(4, 8)):
                    receipt_date = rng_date_between(rng, month_start, month_end)
                    payment_id = self._add_payment(
                        payment_type="OTHER",
                        amount_cents=rng.randint(50_000, 1_500_000),
                        from_account_id=None,
                        to_account_id=account.account_id,
                        counterparty_name=rng.choice(EMPLOYERS),
                        scheduled_date=receipt_date,
                        channel="NPP",
                    )
                    self._add_event(
                        account.account_id,
                        receipt_date,
                        "BUSINESS_RECEIPT",
                        self.payments_by_id[payment_id]["amount_cents"],
                        description="Business receipt",
                        payment_id=payment_id,
                        channel="NPP",
                        category_code="REVENUE",
                    )
        payee_id: str | None = None
        mandate_id: str | None = None
        mandate_cancelled_at: date | None = None
        if account.kind in {"transaction", "business_transaction"} and rng.random() < 0.7:
            payee_name = rng.choice(PAYEE_NAMES)
            payee_id = self._make_payee(owner, payee_name, "BILLER", rng)
            mandate_id, mandate_cancelled_at = self._make_mandate(
                account.account_id, payee_name, rng
            )
            bill_schedule_id = self.next_id("SCHED")
            bill_status = rng.weighted_choice(
                ["ACTIVE", "SKIP", "INACTIVE", "CANCELLED", "COMPLETED"],
                [0.62, 0.08, 0.08, 0.07, 0.15],
            )
            if account.status == "CLOSED" and bill_status not in {
                "COMPLETED",
                "CANCELLED",
            }:
                bill_status = rng.choice(["COMPLETED", "CANCELLED"])
            bill_recurrence = rng.weighted_choice(
                ["MONTHLY", "FORTNIGHTLY", "WEEKLY", "QUARTERLY", "ANNUALLY"],
                [0.55, 0.15, 0.10, 0.15, 0.05],
            )
            bill_start = self.profile.history_start
            bill_end = (
                account.close_date or self.profile.as_of_date
                if account.status == "CLOSED"
                else self.profile.as_of_date
                if bill_status in {"COMPLETED", "CANCELLED"}
                else None
            )
            self.scheduled_payments.append(
                (
                    bill_schedule_id,
                    owner["party_id"],
                    account.account_id,
                    "BPAY",
                    bill_recurrence,
                    1,
                    rng.randint(1, 28),
                    bill_start,
                    bill_end,
                    self.profile.as_of_date + timedelta(days=7)
                    if bill_status in {"ACTIVE", "SKIP"}
                    else None,
                    rng.randint(1, 24) if bill_status in {"ACTIVE", "SKIP"} else None,
                    "ON",
                    bill_status,
                )
            )
            self.scheduled_payment_legs.append(
                (
                    bill_schedule_id,
                    1,
                    payee_id,
                    None,
                    rng.randint(5_000, 80_000),
                    False,
                )
            )
        purchase_range = {
            "transaction": (3, 6),
            "savings": (0, 2),
            "business_transaction": (4, 8),
        }[account.kind]
        for month_start, month_end in windows:
            for _ in range(rng.randint(*purchase_range)):
                purchase_date = rng_date_between(rng, month_start, month_end)
                merchant = rng.choice(self.merchants)
                amount = -max(500, round(rng.lognormal(7.2, 0.7)))
                self._add_event(
                    account.account_id,
                    purchase_date,
                    "CARD_PURCHASE",
                    amount,
                    description=f"Card purchase - {merchant[1]}",
                    merchant_id=merchant[0],
                    card_id=account.card_id,
                    channel="CARD",
                    category_code=merchant[2],
                )
            if payee_id is not None and mandate_id is not None and rng.random() < 0.9:
                debit_date = rng_date_between(rng, month_start, month_end)
                if mandate_cancelled_at is not None and debit_date > mandate_cancelled_at:
                    continue
                amount = rng.randint(5_000, 50_000)
                payment_id = self._add_payment(
                    payment_type="DIRECT_DEBIT",
                    amount_cents=amount,
                    from_account_id=account.account_id,
                    to_account_id=None,
                    payee_id=payee_id,
                    mandate_id=mandate_id,
                    scheduled_date=debit_date,
                    channel="DIRECT_DEBIT",
                )
                self._add_event(
                    account.account_id,
                    debit_date,
                    "DIRECT_DEBIT",
                    -amount,
                    description="Direct debit",
                    payment_id=payment_id,
                    payee_id=payee_id,
                    channel="DIRECT_DEBIT",
                    category_code="UTILITIES",
                )
        if payee_id is not None and mandate_id is not None:
            exception_rng = stream(self.seed, "payment-exception", account.account_id)
            if exception_rng.random() < 0.35:
                exception_status = exception_rng.weighted_choice(
                    ["FAILED", "CANCELLED", "SCHEDULED", "PROCESSING", "REVERSED"],
                    [0.45, 0.18, 0.15, 0.12, 0.10],
                )
                if exception_status in {"SCHEDULED", "PROCESSING"} and account.status != "OPEN":
                    exception_status = "CANCELLED"
                exception_date = max(start, end - timedelta(days=exception_rng.randint(0, 30)))
                if exception_status in {"SCHEDULED", "PROCESSING"}:
                    exception_date = self.profile.as_of_date + timedelta(
                        days=exception_rng.randint(1, 14)
                    )
                failure_code = None
                failure_reason = None
                if exception_status == "FAILED":
                    failure_code = "INSUFFICIENT_FUNDS"
                    failure_reason = "Insufficient funds"
                elif exception_status == "CANCELLED":
                    failure_code = "CANCELLED_BY_CUSTOMER"
                    failure_reason = "Cancelled by customer"
                elif exception_status == "REVERSED":
                    failure_code = "REVERSED"
                    failure_reason = "Payment reversed"
                self._add_payment(
                    payment_type="DIRECT_DEBIT",
                    amount_cents=exception_rng.randint(5_000, 50_000),
                    from_account_id=account.account_id,
                    to_account_id=None,
                    payee_id=payee_id,
                    mandate_id=mandate_id,
                    scheduled_date=exception_date,
                    channel="DIRECT_DEBIT",
                    status=exception_status,
                    failure_code=failure_code,
                    failure_reason=failure_reason,
                )
        if account.kind == "savings" and account.rate_bps > 0:
            for _month_start, month_end in windows:
                interest = max(0, round(initial * (account.rate_bps / 10_000) / 12))
                if interest:
                    self._add_event(
                        account.account_id,
                        month_end,
                        "INTEREST_PAID",
                        interest,
                        description="Monthly savings interest",
                        channel="INTERNAL",
                        category_code="INTEREST",
                    )
        if account.kind == "transaction":
            savings = [
                candidate
                for candidate in owner["accounts"]
                if candidate.kind == "savings"
                and candidate.account_id != account.account_id
                and candidate.status == "OPEN"
            ]
            if savings and rng.random() < 0.6:
                scheduled_account = rng.choice(savings)
                schedule_id = self.next_id("SCHED")
                amount = rng.randint(10_000, 100_000)
                self.scheduled_payments.append(
                    (
                        schedule_id,
                        owner["party_id"],
                        account.account_id,
                        "INTERNAL_TRANSFER",
                        "MONTHLY",
                        1,
                        1,
                        self.profile.history_start,
                        None,
                        None,
                        None,
                        "ON",
                        "ACTIVE",
                    )
                )
                self.scheduled_payment_legs.append(
                    (schedule_id, 1, None, scheduled_account.account_id, amount, False)
                )
                for month_start, _month_end in windows:
                    transfer_date = rng_date_between(
                        rng, month_start, month_start + timedelta(days=3)
                    )
                    if transfer_date < scheduled_account.open_date:
                        continue
                    payment_id = self._add_payment(
                        payment_type="INTERNAL_TRANSFER",
                        amount_cents=amount,
                        from_account_id=account.account_id,
                        to_account_id=scheduled_account.account_id,
                        schedule_id=schedule_id,
                        schedule_leg_number=1,
                        scheduled_date=transfer_date,
                        channel="INTERNAL",
                    )
                    self._add_event(
                        account.account_id,
                        transfer_date,
                        "INTERNAL_TRANSFER_OUT",
                        -amount,
                        description="Scheduled transfer to savings",
                        payment_id=payment_id,
                        counterparty_account_id=scheduled_account.account_id,
                        channel="INTERNAL",
                        category_code="TRANSFER",
                    )
                    self._add_event(
                        scheduled_account.account_id,
                        transfer_date,
                        "INTERNAL_TRANSFER_IN",
                        amount,
                        description="Scheduled transfer from transaction account",
                        payment_id=payment_id,
                        counterparty_account_id=account.account_id,
                        channel="INTERNAL",
                        category_code="TRANSFER",
                    )

    def _generate_card_activity(self, account: GeneratedAccount) -> None:
        rng = stream(self.seed, "card-activity", account.account_id)
        owner = account.owner
        payment_accounts = [
            a
            for a in owner["accounts"]
            if a.kind in {"transaction", "business_transaction"}
            and a.status in {"OPEN", "SUSPENDED"}
        ]
        payment_account = payment_accounts[0] if payment_accounts else None
        card_balance = 0
        end = min(self.profile.as_of_date, account.close_date or self.profile.as_of_date)
        windows = month_windows(max(self.profile.history_start, account.open_date), end)
        for month_start, month_end in windows:
            for _ in range(rng.randint(2, 5)):
                purchase_date = rng_date_between(rng, month_start, month_end)
                merchant = rng.choice(self.merchants)
                amount = -max(500, round(rng.lognormal(7.3, 0.75)))
                self._add_event(
                    account.account_id,
                    purchase_date,
                    "CARD_PURCHASE",
                    amount,
                    description=f"Credit card purchase - {merchant[1]}",
                    merchant_id=merchant[0],
                    card_id=account.card_id,
                    channel="CARD",
                    category_code=merchant[2],
                )
                card_balance += amount
            if card_balance < 0 and payment_account is not None:
                payment = min(
                    -card_balance, max(5_000, round(-card_balance * rng.uniform(0.55, 0.95)))
                )
                payment_id = self._add_payment(
                    payment_type="CARD_PAYMENT",
                    amount_cents=payment,
                    from_account_id=payment_account.account_id,
                    to_account_id=account.account_id,
                    scheduled_date=month_end,
                    channel="INTERNAL",
                )
                self._add_event(
                    account.account_id,
                    month_end,
                    "CARD_PAYMENT_IN",
                    payment,
                    description="Credit card payment",
                    payment_id=payment_id,
                    counterparty_account_id=payment_account.account_id,
                    channel="INTERNAL",
                    category_code="CARD_PAYMENT",
                )
                self._add_event(
                    payment_account.account_id,
                    month_end,
                    "CARD_PAYMENT_OUT",
                    -payment,
                    description="Credit card payment",
                    payment_id=payment_id,
                    counterparty_account_id=account.account_id,
                    channel="INTERNAL",
                    category_code="CARD_PAYMENT",
                )
                card_balance += payment
            interest = 0
            if card_balance < 0:
                interest = round(-card_balance * (account.rate_bps / 10_000) / 12)
                if interest:
                    self._add_event(
                        account.account_id,
                        month_end,
                        "INTEREST_CHARGED",
                        -interest,
                        description="Credit card interest",
                        channel="INTERNAL",
                        category_code="INTEREST",
                    )
                    card_balance -= interest
            minimum = max(0, round(-card_balance * 0.02))
            self.card_statements.append(
                (
                    self.next_id("STMT"),
                    account.account_id,
                    month_start,
                    month_end,
                    card_balance,
                    minimum,
                    add_months(month_end, 1),
                    None,
                    interest,
                    0,
                )
            )
        pending_rng = stream(self.seed, "card-pending", account.account_id)
        if account.status in {"OPEN", "SUSPENDED"} and pending_rng.random() < 0.5:
            for _ in range(pending_rng.randint(1, 2)):
                pending_date = self.profile.as_of_date - timedelta(days=pending_rng.randint(0, 2))
                if pending_date < account.open_date:
                    continue
                merchant = pending_rng.choice(self.merchants)
                self._add_event(
                    account.account_id,
                    pending_date,
                    "CARD_PURCHASE",
                    -pending_rng.randint(1_000, 15_000),
                    description=f"Pending card purchase - {merchant[1]}",
                    merchant_id=merchant[0],
                    card_id=account.card_id,
                    channel="CARD",
                    category_code=merchant[2],
                    status="PENDING",
                )
        if account.status == "OPEN":
            cancelled_rng = stream(self.seed, "card-cancelled", account.account_id)
            if cancelled_rng.random() < 0.12:
                cancelled_date = min(
                    end, account.open_date + timedelta(days=cancelled_rng.randint(30, 300))
                )
                self._add_event(
                    account.account_id,
                    cancelled_date,
                    "CARD_PURCHASE",
                    -cancelled_rng.randint(1_000, 20_000),
                    description="Cancelled card purchase",
                    channel="CARD",
                    category_code="CARD_PURCHASE",
                    status="CANCELLED",
                )

    def _generate_loan_activity(self, account: GeneratedAccount) -> None:
        owner = account.owner
        payment_accounts = [
            a
            for a in owner["accounts"]
            if a.kind in {"transaction", "business_transaction"}
            and a.status in {"OPEN", "SUSPENDED"}
        ]
        payment_account = payment_accounts[0] if payment_accounts else None
        if payment_account is None:
            return
        drawdown_date = account.open_date
        payment_id = self._add_payment(
            payment_type="LOAN_DRAWDOWN",
            amount_cents=account.principal_cents,
            from_account_id=account.account_id,
            to_account_id=payment_account.account_id,
            scheduled_date=drawdown_date,
            channel="INTERNAL",
        )
        self._add_event(
            account.account_id,
            drawdown_date,
            "LOAN_DRAWDOWN_OUT",
            -account.principal_cents,
            description="Loan drawdown",
            payment_id=payment_id,
            counterparty_account_id=payment_account.account_id,
            channel="INTERNAL",
            category_code="LOAN",
        )
        self._add_event(
            payment_account.account_id,
            drawdown_date,
            "LOAN_DRAWDOWN_IN",
            account.principal_cents,
            description="Loan drawdown proceeds",
            payment_id=payment_id,
            counterparty_account_id=account.account_id,
            channel="INTERNAL",
            category_code="LOAN",
        )
        if not self.loan_schedules.get(account.account_id):
            self._build_loan_schedule(
                account.account_id,
                account.principal_cents,
                account.rate_bps,
                account.term_months,
                account.open_date,
            )
        for row in self.loan_schedules[account.account_id]:
            if row["due_date"] > min(
                self.profile.as_of_date, account.close_date or self.profile.as_of_date
            ):
                continue
            paid_total = row["total_due_cents"]
            reduced_payment = row.get("hardship_reduced_payment_cents")
            if reduced_payment is not None:
                paid_total = min(paid_total, reduced_payment)
            interest_paid = min(row["interest_cents"], paid_total)
            principal_paid = paid_total - interest_paid
            payment_id = self._add_payment(
                payment_type="LOAN_REPAYMENT",
                amount_cents=paid_total,
                from_account_id=payment_account.account_id,
                to_account_id=account.account_id,
                scheduled_date=row["due_date"],
                channel="INTERNAL",
                hardship_arrangement_id=row.get("hardship_arrangement_id"),
            )
            loan_tx = self._add_event(
                account.account_id,
                row["due_date"],
                "LOAN_REPAYMENT_IN",
                paid_total,
                description="Loan repayment",
                payment_id=payment_id,
                counterparty_account_id=payment_account.account_id,
                channel="INTERNAL",
                category_code="LOAN_REPAYMENT",
            )
            self._add_event(
                payment_account.account_id,
                row["due_date"],
                "LOAN_REPAYMENT_OUT",
                -paid_total,
                description="Loan repayment",
                payment_id=payment_id,
                counterparty_account_id=account.account_id,
                channel="INTERNAL",
                category_code="LOAN_REPAYMENT",
            )
            if interest_paid:
                self._add_event(
                    account.account_id,
                    row["due_date"],
                    "INTEREST_CHARGED",
                    -interest_paid,
                    description="Loan interest",
                    channel="INTERNAL",
                    category_code="INTEREST",
                )
            self.loan_allocations.append(
                (
                    self.next_id("ALLOC"),
                    row["schedule_id"],
                    payment_id,
                    loan_tx,
                    row["due_date"],
                    principal_paid,
                    interest_paid,
                    0,
                    0,
                    paid_total,
                )
            )
            row["status"] = "PAID"

    def _generate_term_deposit_activity(self, account: GeneratedAccount) -> None:
        owner = account.owner
        payment_accounts = [
            a
            for a in owner["accounts"]
            if a.kind in {"transaction", "business_transaction"}
            and a.status in {"OPEN", "SUSPENDED"}
        ]
        payment_account = payment_accounts[0] if payment_accounts else None
        if payment_account is None:
            return
        payment_id = self._add_payment(
            payment_type="INTERNAL_TRANSFER",
            amount_cents=account.principal_cents,
            from_account_id=payment_account.account_id,
            to_account_id=account.account_id,
            scheduled_date=account.open_date,
            channel="INTERNAL",
        )
        self._add_event(
            payment_account.account_id,
            account.open_date,
            "INTERNAL_TRANSFER_OUT",
            -account.principal_cents,
            description="Term deposit placement",
            payment_id=payment_id,
            counterparty_account_id=account.account_id,
            channel="INTERNAL",
            category_code="TERM_DEPOSIT",
        )
        self._add_event(
            account.account_id,
            account.open_date,
            "INTERNAL_TRANSFER_IN",
            account.principal_cents,
            description="Term deposit placement",
            payment_id=payment_id,
            counterparty_account_id=payment_account.account_id,
            channel="INTERNAL",
            category_code="TERM_DEPOSIT",
        )

    # ------------------------------------------------------------------ balances
    def _derive_balances(self) -> None:
        for account in self.accounts:
            if account.status == "PENDING":
                continue
            events = sorted(
                self.events.get(account.account_id, []),
                key=lambda event: (event["posting_date"], event["transaction_id"]),
            )
            events_by_date: dict[date, list[dict[str, Any]]] = defaultdict(list)
            for event in events:
                events_by_date[event["posting_date"]].append(event)
            history_start = self.profile.history_start
            first_day = max(history_start, account.open_date)
            opening = account.initial_balance_cents if account.open_date < history_start else 0
            last_day = min(self.profile.as_of_date, account.close_date or self.profile.as_of_date)
            if first_day > last_day:
                continue
            cursor = first_day
            daily_rows: list[tuple[Any, ...]] = []
            monthly_events: dict[date, list[dict[str, Any]]] = defaultdict(list)
            while cursor <= last_day:
                day_events = events_by_date.get(cursor, [])
                posted_events = [event for event in day_events if event["status"] == "POSTED"]
                pending_hold = sum(
                    -event["amount_cents"] for event in day_events if event["status"] == "PENDING"
                )
                for event in posted_events:
                    monthly_events[date(cursor.year, cursor.month, 1)].append(event)
                closing = opening + sum(event["amount_cents"] for event in posted_events)
                if account.kind in {
                    "transaction",
                    "savings",
                    "business_transaction",
                    "term_deposit",
                }:
                    available = max(0, closing - pending_hold)
                    overdrawn = closing < 0
                    over_limit = False
                    limit = 0
                else:
                    limit = account.credit_limit_cents
                    available = (
                        max(0, limit + closing - pending_hold)
                        if account.kind in {"credit_card", "overdraft"}
                        else 0
                    )
                    overdrawn = False
                    over_limit = account.kind in {"credit_card", "overdraft"} and -closing > limit
                daily_rows.append(
                    (
                        account.account_id,
                        cursor,
                        opening,
                        closing,
                        available,
                        limit,
                        0,
                        pending_hold,
                        0,
                        0,
                        0,
                        overdrawn,
                        over_limit,
                    )
                )
                opening = closing
                cursor += timedelta(days=1)
            self.balance_daily.extend(daily_rows)
            self._derive_monthly(account, daily_rows, monthly_events)

    def _derive_monthly(
        self,
        account: GeneratedAccount,
        daily_rows: list[tuple[Any, ...]],
        monthly_events: dict[date, list[dict[str, Any]]],
    ) -> None:
        by_month: dict[date, list[tuple[Any, ...]]] = defaultdict(list)
        for row in daily_rows:
            by_month[date(row[1].year, row[1].month, 1)].append(row)
        for month_start, rows in sorted(by_month.items()):
            last_row = rows[-1]
            closing = last_row[3]
            average = round(sum(row[3] for row in rows) / len(rows))
            events = monthly_events.get(month_start, [])
            credits = sum(event["amount_cents"] for event in events if event["amount_cents"] > 0)
            debits = sum(-event["amount_cents"] for event in events if event["amount_cents"] < 0)
            by_type = defaultdict(int)
            for event in events:
                by_type[event["type_code"]] += abs(event["amount_cents"])
            limit = account.credit_limit_cents
            utilization = (
                round(abs(min(closing, 0)) / limit * 10_000)
                if limit and account.kind in {"credit_card", "overdraft"}
                else None
            )
            month_end = date(
                month_start.year,
                month_start.month,
                calendar.monthrange(month_start.year, month_start.month)[1],
            )
            self.balance_monthly.append(
                (
                    account.account_id,
                    min(month_end, self.profile.as_of_date, last_row[1]),
                    closing,
                    average,
                    credits,
                    debits,
                    by_type["INTEREST_CHARGED"],
                    by_type["INTEREST_PAID"],
                    by_type["FEE"],
                    0,
                    0,
                    utilization,
                )
            )

    # ------------------------------------------------------------------ phase 2
    def _generate_lending_and_protection(self) -> None:
        self._generate_applications()
        self._generate_hardship()
        self._generate_insurance()

    def _set_account_opened_by(self, account_id: str, application_id: str) -> None:
        for index, row in enumerate(self.personal_rows["account"]):
            if row[0] == account_id:
                self.personal_rows["account"][index] = (*row[:13], application_id)
                return

    def _find_account_for_application(
        self,
        owner: dict[str, Any],
        kinds: set[str],
        excluded_account_ids: set[str],
    ) -> GeneratedAccount | None:
        candidates = [
            account
            for account in owner["accounts"]
            if account.kind in kinds
            and account.account_id not in excluded_account_ids
            and account.status == "OPEN"
        ]
        return candidates[0] if candidates else None

    def _generate_applications(self) -> None:
        rng = stream(self.seed, "phase2-applications")
        count = rng.randint(*self.profile.application_range)
        type_mix = (
            ("home_loan", 0.14, {"home_loan"}, "PROD-HL-01", True),
            ("personal_loan", 0.24, {"personal_loan"}, "PROD-PL-01", True),
            ("credit_card", 0.30, {"credit_card"}, "PROD-CC-01", True),
            ("business_loan", 0.10, {"business_loan"}, "PROD-BL-01", False),
            ("term_deposit", 0.08, {"term_deposit"}, "PROD-TD-12", True),
            ("overdraft", 0.07, {"overdraft"}, "PROD-OD-01", False),
            ("credit_limit_increase", 0.07, {"credit_card"}, "PROD-CC-01", True),
        )
        choices, weights = zip(*((item[0], item[1]) for item in type_mix), strict=True)
        mix_by_name = {item[0]: item for item in type_mix}
        personal_pool = [c for c in self.personal_customers if c["accounts"]]
        org_pool = [c for c in self.org_customers if c["accounts"]]
        funded_account_ids: set[str] = set()
        for index in range(1, count + 1):
            app_rng = stream(self.seed, "application", index)
            type_name = app_rng.weighted_choice(choices, weights)
            _kind, _weight, account_kinds, default_product, personal_app = mix_by_name[type_name]
            pool = personal_pool if personal_app else org_pool
            if not pool:
                continue
            owner = app_rng.choice(pool)
            candidate = self._find_account_for_application(owner, account_kinds, funded_account_ids)
            product_id = candidate.product_id if candidate is not None else default_product
            status = app_rng.weighted_choice(
                ["FUNDED", "APPROVED", "DECLINED", "WITHDRAWN", "ASSESSING", "EXPIRED"],
                [0.32, 0.18, 0.22, 0.10, 0.12, 0.06],
            )
            if status == "FUNDED" and candidate is not None:
                if type_name == "credit_limit_increase":
                    earliest = candidate.open_date + timedelta(days=1)
                    latest = max(earliest, self.profile.as_of_date - timedelta(days=30))
                    submitted_date = rng_date_between(app_rng, earliest, latest)
                else:
                    submitted_date = candidate.open_date - timedelta(days=app_rng.randint(5, 35))
            elif status == "FUNDED":
                status = "DECLINED"
                submitted_date = rng_date_between(
                    app_rng,
                    self.profile.history_start,
                    self.profile.as_of_date - timedelta(days=30),
                )
            else:
                submitted_date = rng_date_between(
                    app_rng,
                    self.profile.history_start,
                    self.profile.as_of_date - timedelta(days=30),
                )
            submitted_at = datetime.combine(submitted_date, time(app_rng.randint(8, 17), 0))
            decision_at = None
            if status not in {"ASSESSING"}:
                decision_at = submitted_at + timedelta(days=app_rng.randint(1, 20), hours=2)
            application_id = self.next_id("APP")
            requested_amount, requested_term, rate_bps, extra = self._application_terms(
                type_name, app_rng, product_id
            )
            approved = status in {"FUNDED", "APPROVED"}
            approved_amount = requested_amount if approved else None
            approved_term = requested_term if approved else None
            approved_rate = rate_bps if approved else None
            resulting_account = candidate.account_id if status == "FUNDED" and candidate else None
            self.phase2_rows["application"].append(
                (
                    application_id,
                    type_name.upper(),
                    product_id,
                    requested_amount,
                    requested_term,
                    app_rng.choice(["ONLINE", "BRANCH", "BROKER", "MOBILE", "PHONE"]),
                    submitted_at,
                    status,
                    decision_at,
                    approved_amount,
                    approved_term,
                    approved_rate,
                    resulting_account,
                    None,
                    app_rng.choice(["ORGANIC", "RATE_COMPARE", "REFERRAL", "CAMPAIGN_A"]),
                )
            )
            self._add_application_party(application_id, owner, app_rng, type_name)
            self._add_application_detail(application_id, type_name, app_rng, extra)
            self._add_application_assessment(
                application_id, status, app_rng, extra, submitted_at, decision_at
            )
            if approved:
                self.phase2_rows["application_offer"].append(
                    (
                        self.next_id("OFFER"),
                        application_id,
                        requested_amount,
                        requested_term,
                        rate_bps,
                        rate_bps,
                        app_rng.randint(0, 800),
                        (decision_at or submitted_at).date() + timedelta(days=14),
                        (decision_at or submitted_at).date(),
                        "ACCEPTED" if status == "FUNDED" else "OFFERED",
                    )
                )
            self._add_application_events(application_id, status, submitted_at, decision_at, app_rng)
            if status == "FUNDED" and candidate is not None:
                funded_account_ids.add(candidate.account_id)
                if type_name == "credit_limit_increase":
                    self.personal_rows["account_limit_history"].append(
                        (
                            self.next_id("LIMIT"),
                            candidate.account_id,
                            application_id,
                            "CREDIT_LIMIT",
                            (decision_at or submitted_at).date(),
                            None,
                            requested_amount,
                            "LIMIT_INCREASE",
                        )
                    )
                else:
                    self._set_account_opened_by(candidate.account_id, application_id)
            secured = type_name == "home_loan" or (
                type_name in {"business_loan", "personal_loan"} and extra.get("is_secured")
            )
            if status in {"FUNDED", "APPROVED"} and secured:
                self._add_security(
                    application_id,
                    owner,
                    candidate if status == "FUNDED" else None,
                    app_rng,
                    type_name,
                )

    def _application_terms(
        self, type_name: str, rng: DeterministicRandom, product_id: str
    ) -> tuple[int, int | None, int, dict[str, Any]]:
        extra: dict[str, Any] = {}
        rate = self.product_rate.get(product_id, ("STANDARD_VARIABLE", 0))[1]
        if type_name == "home_loan":
            price = rng.randint(50_000_000, 180_000_000)
            deposit = round(price * rng.uniform(0.1, 0.35))
            extra = {
                "property_purchase_price_cents": price,
                "deposit_cents": deposit,
                "loan_purpose": rng.choice(["OWNER_OCCUPIED", "INVESTMENT"]),
                "repayment_type": "PRINCIPAL_AND_INTEREST",
                "fixed_rate_term_months": rng.choice([0, 0, 12, 24]),
                "offset_requested": rng.random() < 0.5,
                "stated_lvr_bps": round((price - deposit) / price * 10_000),
            }
            return price - deposit, rng.randint(240, 360), rate, extra
        if type_name == "personal_loan":
            extra = {
                "loan_purpose": rng.choice(
                    ["DEBT_CONSOLIDATION", "VEHICLE", "HOME_IMPROVEMENT", "OTHER"]
                ),
                "is_secured": rng.random() < 0.35,
                "vehicle_purchase_price_cents": rng.randint(1_000_000, 8_000_000),
            }
            return rng.randint(500_000, 6_000_000), rng.randint(12, 84), rate, extra
        if type_name in {"credit_card", "credit_limit_increase"}:
            extra = {
                "requested_limit_cents": rng.randint(100_000, 3_000_000),
                "card_type": rng.choice(["STANDARD", "REWARDS"]),
                "rewards_program": rng.choice(["NONE", "REWARDS"]),
            }
            return extra["requested_limit_cents"], None, rate, extra
        if type_name == "business_loan":
            extra = {
                "business_turnover_cents": rng.randint(50_000_000, 1_000_000_000),
                "employee_count": rng.randint(1, 120),
                "loan_purpose": rng.choice(["WORKING_CAPITAL", "EXPANSION", "EQUIPMENT"]),
                "is_secured": rng.random() < 0.6,
            }
            return rng.randint(5_000_000, 50_000_000), rng.randint(12, 120), rate, extra
        if type_name == "term_deposit":
            return rng.randint(500_000, 20_000_000), 12, rate, {}
        extra = {"requested_limit_cents": rng.randint(100_000, 5_000_000)}
        return extra["requested_limit_cents"], None, rate, extra

    def _add_application_party(
        self,
        application_id: str,
        owner: dict[str, Any],
        rng: DeterministicRandom,
        type_name: str,
    ) -> None:
        annual_income = rng.randint(5_000_000, 30_000_000)
        other_income = rng.randint(0, 5_000_000)
        assets = rng.randint(0, 150_000_000)
        liabilities = rng.randint(0, 80_000_000)
        self.phase2_rows["application_party"].append(
            (
                application_id,
                owner["party_id"],
                "PRIMARY_APPLICANT",
                annual_income,
                other_income,
                assets,
                liabilities,
                rng.randint(0, 4),
                rng.randint(350, 850),
                True,
            )
        )
        if owner["party_type"] == "ORGANISATION":
            self.phase2_rows["application_party"].append(
                (
                    application_id,
                    owner["signatory_party_id"],
                    "DIRECTOR",
                    None,
                    None,
                    None,
                    None,
                    0,
                    None,
                    False,
                )
            )
        elif (
            type_name in {"home_loan", "personal_loan"}
            and rng.random() < 0.3
            and self.personal_customers
        ):
            co_applicant = rng.choice(
                [c for c in self.personal_customers if c["party_id"] != owner["party_id"]]
            )
            self.phase2_rows["application_party"].append(
                (
                    application_id,
                    co_applicant["party_id"],
                    "CO_APPLICANT",
                    rng.randint(3_000_000, 20_000_000),
                    rng.randint(0, 3_000_000),
                    rng.randint(0, 80_000_000),
                    rng.randint(0, 40_000_000),
                    rng.randint(0, 3),
                    rng.randint(350, 850),
                    False,
                )
            )

    def _add_application_detail(
        self, application_id: str, type_name: str, rng: DeterministicRandom, extra: dict[str, Any]
    ) -> None:
        if type_name == "home_loan":
            self.phase2_rows["home_loan_application"].append(
                (
                    application_id,
                    extra["property_purchase_price_cents"],
                    extra["deposit_cents"],
                    extra["loan_purpose"],
                    extra["repayment_type"],
                    extra["fixed_rate_term_months"],
                    extra["offset_requested"],
                    extra["stated_lvr_bps"],
                )
            )
        elif type_name == "personal_loan":
            self.phase2_rows["personal_loan_application"].append(
                (
                    application_id,
                    extra["loan_purpose"],
                    extra["is_secured"],
                    extra["vehicle_purchase_price_cents"],
                )
            )
        elif type_name == "credit_card":
            self.phase2_rows["credit_card_application"].append(
                (
                    application_id,
                    extra["requested_limit_cents"],
                    extra["card_type"],
                    extra["rewards_program"],
                )
            )
        elif type_name == "business_loan":
            self.phase2_rows["business_loan_application"].append(
                (
                    application_id,
                    extra["business_turnover_cents"],
                    extra["employee_count"],
                    extra["loan_purpose"],
                    extra["is_secured"],
                )
            )

    def _add_application_assessment(
        self,
        application_id: str,
        status: str,
        rng: DeterministicRandom,
        extra: dict[str, Any],
        submitted_at: datetime,
        decision_at: datetime | None,
    ) -> None:
        if rng.random() < 0.1:
            return
        income = rng.randint(6_000_000, 35_000_000)
        expenses = rng.randint(3_000_000, 22_000_000)
        debt = rng.randint(0, 80_000_000)
        outcome = (
            "APPROVE"
            if status in {"APPROVED", "FUNDED"}
            else "DECLINE"
            if status == "DECLINED"
            else "REFER"
        )
        earliest = submitted_at + timedelta(hours=1)
        latest = decision_at or min(
            datetime.combine(self.profile.as_of_date, time(23, 59)),
            earliest + timedelta(days=3),
        )
        max_minutes = max(0, int((latest - earliest).total_seconds() // 60))
        assessed_at = earliest + timedelta(minutes=rng.randint(0, max_minutes))
        self.phase2_rows["application_assessment"].append(
            (
                self.next_id("ASSESS"),
                application_id,
                assessed_at,
                "AUTO" if rng.random() < 0.8 else "MANUAL",
                income,
                expenses,
                debt,
                rng.randint(0, 120_000_000),
                rng.randint(600, 900),
                round((income - expenses) / 12),
                rng.randint(20_000_000, 150_000_000),
                extra.get("stated_lvr_bps", rng.randint(2000, 9500)),
                round(debt / max(income, 1) * 10_000),
                rng.choice(["A", "B", "C", "D"]),
                outcome,
                rng.choice([None, "PROOF_OF_INCOME", "VALUATION", "ID_VERIFICATION"]),
            )
        )

    def _add_application_events(
        self,
        application_id: str,
        status: str,
        submitted_at: datetime,
        decision_at: datetime | None,
        rng: DeterministicRandom,
    ) -> None:
        events = [("SUBMITTED", "CUSTOMER", submitted_at)]
        if decision_at is not None:
            events.append(("DECISION", "SYSTEM", decision_at))
        if status == "FUNDED" and decision_at is not None:
            events.append(("FUNDED", "SYSTEM", decision_at + timedelta(days=1)))
        for event_type, actor_type, event_at in events:
            self.phase2_rows["application_event"].append(
                (
                    self.next_id("APPEVT"),
                    application_id,
                    event_at,
                    event_type,
                    actor_type,
                    None,
                )
            )

    def _add_security(
        self,
        application_id: str,
        owner: dict[str, Any],
        account: GeneratedAccount | None,
        rng: DeterministicRandom,
        type_name: str,
    ) -> None:
        collateral_type = "RESIDENTIAL_PROPERTY" if type_name == "home_loan" else "OTHER"
        address_id = None
        if collateral_type == "RESIDENTIAL_PROPERTY":
            address_id = self._new_address(rng, owner["geo"])
        collateral_id = self.next_id("COLL")
        purchase_price = rng.randint(30_000_000, 150_000_000)
        self.phase2_rows["collateral"].append(
            (
                collateral_id,
                collateral_type,
                rng.choice(["HOUSE", "UNIT", "APARTMENT"]) if type_name == "home_loan" else None,
                address_id,
                "Synthetic security asset",
                self.profile.history_start - timedelta(days=rng.randint(0, 300)),
                purchase_price,
            )
        )
        valuation_id = self.next_id("VAL")
        valuation_amount = round(purchase_price * rng.uniform(0.9, 1.25))
        self.phase2_rows["collateral_valuation"].append(
            (
                valuation_id,
                collateral_id,
                self.profile.history_start + timedelta(days=rng.randint(0, 60)),
                valuation_amount,
                rng.choice(["DESKTOP", "FULL"]),
            )
        )
        security_status = rng.weighted_choice(["ACTIVE", "RELEASED"], [0.94, 0.06])
        security_released_at = (
            self.profile.as_of_date - timedelta(days=rng.randint(0, 180))
            if security_status == "RELEASED"
            else None
        )
        self.phase2_rows["security_interest"].append(
            (
                self.next_id("SEC"),
                collateral_id,
                application_id,
                account.account_id if account else None,
                valuation_id,
                rng.weighted_choice(["FIRST", "SECOND"], [0.92, 0.08]),
                security_status,
                self.profile.history_start,
                security_released_at,
            )
        )
        if rng.random() < 0.3:
            guarantor = (
                owner["signatory_party_id"]
                if owner["party_type"] == "ORGANISATION"
                else rng.choice(self.personal_customers)["party_id"]
            )
            guarantee_status = rng.weighted_choice(["ACTIVE", "RELEASED"], [0.93, 0.07])
            guarantee_released_at = (
                self.profile.as_of_date - timedelta(days=rng.randint(0, 180))
                if guarantee_status == "RELEASED"
                else None
            )
            self.phase2_rows["guarantee"].append(
                (
                    self.next_id("GUAR"),
                    account.account_id if account else None,
                    application_id,
                    guarantor,
                    min(valuation_amount, rng.randint(10_000_000, 100_000_000)),
                    rng.choice(["LIMITED", "UNLIMITED"]),
                    guarantee_status,
                    self.profile.history_start,
                    guarantee_released_at,
                )
            )

    def _generate_hardship(self) -> None:
        rng = stream(self.seed, "phase2-hardship")
        count = rng.randint(*self.profile.hardship_range)
        candidates = [customer for customer in self.customers if customer["accounts"]]
        if not candidates:
            return
        loan_candidates = [
            customer
            for customer in candidates
            if any(
                account.kind in {"personal_loan", "home_loan", "business_loan"}
                for account in customer["accounts"]
            )
        ]
        for index in range(1, count + 1):
            case_rng = stream(self.seed, "hardship", index)
            if loan_candidates and case_rng.random() < 0.6:
                customer = case_rng.choice(loan_candidates)
            else:
                customer = case_rng.choice(candidates)
            eligible_accounts = [
                account
                for account in customer["accounts"]
                if account.status in {"OPEN", "SUSPENDED"}
            ] or customer["accounts"]
            loan_accounts = [
                account
                for account in eligible_accounts
                if account.kind in {"personal_loan", "home_loan", "business_loan"}
            ]
            if loan_accounts:
                primary = case_rng.choice(loan_accounts)
                others = [
                    account
                    for account in eligible_accounts
                    if account.account_id != primary.account_id
                ]
                accounts = [primary]
                if others and case_rng.random() < 0.3:
                    accounts.append(case_rng.choice(others))
            else:
                accounts = case_rng.sample(
                    eligible_accounts,
                    min(len(eligible_accounts), case_rng.randint(1, 2)),
                )
            opened_date = rng_date_between(
                case_rng,
                self.profile.history_start + timedelta(days=30),
                self.profile.as_of_date - timedelta(days=10),
            )
            status = case_rng.weighted_choice(
                ["APPROVED", "CLOSED", "DECLINED", "OPEN", "WITHDRAWN"],
                [0.35, 0.2, 0.2, 0.15, 0.1],
            )
            case_id = self.next_id("HARD")
            outcome = case_rng.choice(["ARRANGEMENT", "DECLINED", "REFERRED", "CLOSED"])
            closed_date = (
                min(
                    self.profile.as_of_date,
                    opened_date + timedelta(days=case_rng.randint(5, 60)),
                )
                if status in {"CLOSED", "DECLINED", "WITHDRAWN"}
                else None
            )
            self.phase2_rows["hardship_case"].append(
                (
                    case_id,
                    customer["customer_id"],
                    datetime.combine(opened_date, time(9, 30)),
                    datetime.combine(closed_date, time(16, 0)) if closed_date else None,
                    status,
                    case_rng.choice(
                        ["INCOME_LOSS", "MEDICAL", "EXPENSE_SHOCK", "NATURAL_DISASTER", "OTHER"]
                    ),
                    case_rng.choice(["PHONE", "ONLINE", "BRANCH"]),
                    outcome,
                    opened_date + timedelta(days=5),
                )
            )
            for account_index, account in enumerate(accounts):
                outstanding = (
                    -account.principal_cents
                    if account.kind in {"personal_loan", "home_loan", "business_loan"}
                    else -account.credit_limit_cents // 2
                )
                self.phase2_rows["hardship_account"].append(
                    (
                        case_id,
                        account.account_id,
                        case_rng.randint(0, 500_000),
                        outstanding,
                        account_index == 0,
                        outcome,
                    )
                )
            income = case_rng.randint(3_000_000, 15_000_000)
            expenses = case_rng.randint(2_000_000, 14_000_000)
            self.phase2_rows["hardship_assessment"].append(
                (
                    self.next_id("HASSESS"),
                    case_id,
                    datetime.combine(opened_date + timedelta(days=2), time(11, 0)),
                    income,
                    expenses,
                    max(0, income - expenses),
                    case_rng.choice(["REDUCE_PAYMENT", "DEFER_PAYMENT", "REFER", "DECLINE"]),
                    outcome,
                    case_rng.choice([None, "INSUFFICIENT_INFORMATION", "SUPPORTED"]),
                )
            )
            if status in {"APPROVED", "CLOSED", "OPEN"}:
                arrangement_account = accounts[0]
                arrangement_id = self.next_id("ARR")
                start_date = min(
                    self.profile.as_of_date,
                    opened_date + timedelta(days=case_rng.randint(3, 15)),
                )
                arrangement_status = (
                    "BROKEN"
                    if status == "CLOSED" and case_rng.random() < 0.25
                    else "COMPLETED"
                    if status == "CLOSED"
                    else "ACTIVE"
                )
                end_date = start_date + timedelta(days=case_rng.randint(60, 180))
                if arrangement_status != "ACTIVE":
                    end_date = max(start_date, min(end_date, self.profile.as_of_date))
                reduced_payment = case_rng.randint(200, 2_000) * 100
                self.phase2_rows["hardship_arrangement"].append(
                    (
                        arrangement_id,
                        case_id,
                        arrangement_account.account_id,
                        case_rng.choice(
                            ["REDUCED_PAYMENT", "PAYMENT_DEFERRAL", "TERM_EXTENSION", "COMBINATION"]
                        ),
                        start_date,
                        end_date,
                        reduced_payment,
                        case_rng.randint(0, 2_000_000),
                        case_rng.randint(0, 200_000),
                        case_rng.choice([0, 6, 12]),
                        None,
                        arrangement_status,
                        datetime.combine(start_date, time(12, 0)),
                        datetime.combine(end_date, time(12, 0))
                        if arrangement_status != "ACTIVE"
                        else None,
                        "Missed reduced payment" if arrangement_status == "BROKEN" else None,
                    )
                )
                if arrangement_account.kind in {"personal_loan", "home_loan", "business_loan"}:
                    for schedule_row in self.loan_schedules.get(arrangement_account.account_id, []):
                        if start_date <= schedule_row["due_date"] <= end_date:
                            schedule_row["hardship_arrangement_id"] = arrangement_id
                            schedule_row["hardship_reduced_payment_cents"] = reduced_payment
            self.phase2_rows["hardship_event"].append(
                (
                    self.next_id("HEVT"),
                    case_id,
                    datetime.combine(opened_date, time(9, 45)),
                    "OPENED",
                    None,
                )
            )

    def _generate_insurance(self) -> None:
        count = max(1, round(len(self.customers) * 0.15))
        customer_pool = [customer for customer in self.customers if customer["accounts"]]
        if not customer_pool:
            return
        policy_products = (
            ("HOME", "PROD-INS-HOME"),
            ("CONTENTS", "PROD-INS-CONTENTS"),
            ("CAR", "PROD-INS-CAR"),
            ("LIFE", "PROD-INS-LIFE"),
        )
        for index in range(1, count + 1):
            policy_rng = stream(self.seed, "insurance", index)
            customer = policy_rng.choice(customer_pool)
            policy_type, product_id = policy_rng.choice(policy_products)
            start_date = rng_date_between(
                policy_rng,
                self.profile.history_start - timedelta(days=90),
                self.profile.as_of_date - timedelta(days=60),
            )
            end_date = add_months(start_date, 12)
            status = "EXPIRED" if end_date < self.profile.as_of_date else "ACTIVE"
            account_pool = [
                account
                for account in customer["accounts"]
                if account.kind in {"transaction", "business_transaction", "savings"}
                and account.status in {"OPEN", "SUSPENDED"}
            ]
            premium_account = policy_rng.choice(account_pool).account_id if account_pool else None
            policy_id = self.next_id("POL")
            self.phase2_rows["insurance_policy"].append(
                (
                    policy_id,
                    f"POL-{index:06d}",
                    customer["party_id"],
                    product_id,
                    policy_type,
                    start_date,
                    end_date,
                    policy_rng.randint(20_000, 150_000),
                    policy_rng.weighted_choice(
                        ["MONTHLY", "QUARTERLY", "ANNUALLY"], [0.65, 0.20, 0.15]
                    ),
                    policy_rng.randint(20_000_000, 150_000_000),
                    policy_rng.randint(20_000, 150_000),
                    status,
                    premium_account,
                    None,
                )
            )
            self.phase2_rows["policy_covered_party"].append(
                (policy_id, customer["party_id"], "INSURED", None)
            )
            if policy_rng.random() < 0.2:
                event_date = rng_date_between(
                    policy_rng, start_date, min(end_date, self.profile.as_of_date)
                )
                lodged_at = event_date + timedelta(days=policy_rng.randint(0, 10))
                settled_at = lodged_at + timedelta(days=policy_rng.randint(3, 30))
                claimed = policy_rng.randint(50_000, 2_000_000)
                self.phase2_rows["insurance_claim"].append(
                    (
                        self.next_id("CLAIM"),
                        policy_id,
                        policy_rng.choice(["ACCIDENT", "THEFT", "WEATHER", "ILLNESS", "OTHER"]),
                        event_date,
                        lodged_at,
                        settled_at if settled_at <= self.profile.as_of_date else None,
                        "SETTLED" if settled_at <= self.profile.as_of_date else "OPEN",
                        claimed,
                        round(claimed * policy_rng.uniform(0.4, 1.0)),
                        policy_rng.randint(5_000, 50_000),
                    )
                )

    def _insert_phase2_rows(self) -> None:
        self._insert_rows(
            "application",
            (
                "application_id",
                "application_type",
                "product_id",
                "requested_amount_cents",
                "requested_term_months",
                "channel",
                "submitted_at",
                "status",
                "decision_at",
                "approved_amount_cents",
                "approved_term_months",
                "approved_rate_bps",
                "resulting_account_id",
                "replaces_account_id",
                "source_campaign",
            ),
            self.phase2_rows["application"],
        )
        self._insert_rows(
            "application_party",
            (
                "application_id",
                "party_id",
                "role",
                "annual_income_cents",
                "other_income_cents",
                "assets_cents",
                "liabilities_cents",
                "dependents_count",
                "credit_score",
                "is_primary",
            ),
            self.phase2_rows["application_party"],
        )
        self._insert_rows(
            "application_assessment",
            (
                "assessment_id",
                "application_id",
                "assessed_at",
                "assessment_type",
                "total_income_cents",
                "total_expenses_cents",
                "existing_debt_cents",
                "net_assets_cents",
                "serviceability_rate_bps",
                "assessed_repayment_cents",
                "max_borrowing_cents",
                "assessed_lvr_bps",
                "dti_bps",
                "risk_grade",
                "assessment_outcome",
                "conditions",
            ),
            self.phase2_rows["application_assessment"],
        )
        self._insert_rows(
            "home_loan_application",
            (
                "application_id",
                "property_purchase_price_cents",
                "deposit_cents",
                "loan_purpose",
                "repayment_type",
                "fixed_rate_term_months",
                "offset_requested",
                "stated_lvr_bps",
            ),
            self.phase2_rows["home_loan_application"],
        )
        self._insert_rows(
            "personal_loan_application",
            ("application_id", "loan_purpose", "is_secured", "vehicle_purchase_price_cents"),
            self.phase2_rows["personal_loan_application"],
        )
        self._insert_rows(
            "credit_card_application",
            ("application_id", "requested_limit_cents", "card_type", "rewards_program"),
            self.phase2_rows["credit_card_application"],
        )
        self._insert_rows(
            "business_loan_application",
            (
                "application_id",
                "business_turnover_cents",
                "employee_count",
                "loan_purpose",
                "is_secured",
            ),
            self.phase2_rows["business_loan_application"],
        )
        self._insert_rows(
            "application_offer",
            (
                "offer_id",
                "application_id",
                "offered_amount_cents",
                "offered_term_months",
                "interest_rate_bps",
                "comparison_rate_bps",
                "fees_cents",
                "expires_at",
                "accepted_at",
                "status",
            ),
            self.phase2_rows["application_offer"],
        )
        self._insert_rows(
            "application_event",
            ("event_id", "application_id", "event_at", "event_type", "actor_type", "notes"),
            self.phase2_rows["application_event"],
        )
        self._insert_rows(
            "collateral",
            (
                "collateral_id",
                "collateral_type",
                "property_type",
                "address_id",
                "description",
                "purchase_date",
                "purchase_price_cents",
            ),
            self.phase2_rows["collateral"],
        )
        self._insert_rows(
            "collateral_valuation",
            ("valuation_id", "collateral_id", "valued_at", "value_cents", "valuation_type"),
            self.phase2_rows["collateral_valuation"],
        )
        self._insert_rows(
            "security_interest",
            (
                "security_id",
                "collateral_id",
                "application_id",
                "account_id",
                "valuation_id",
                "security_position",
                "status",
                "created_at",
                "released_at",
            ),
            self.phase2_rows["security_interest"],
        )
        self._insert_rows(
            "guarantee",
            (
                "guarantee_id",
                "account_id",
                "application_id",
                "guarantor_party_id",
                "guaranteed_amount_cents",
                "guarantee_type",
                "status",
                "created_at",
                "released_at",
            ),
            self.phase2_rows["guarantee"],
        )
        self._insert_rows(
            "hardship_case",
            (
                "case_id",
                "customer_id",
                "opened_at",
                "closed_at",
                "status",
                "trigger_reason",
                "channel",
                "outcome",
                "assessment_due_at",
            ),
            self.phase2_rows["hardship_case"],
        )
        self._insert_rows(
            "hardship_account",
            (
                "case_id",
                "account_id",
                "arrears_at_open_cents",
                "outstanding_at_open_cents",
                "is_primary",
                "outcome",
            ),
            self.phase2_rows["hardship_account"],
        )
        self._insert_rows(
            "hardship_assessment",
            (
                "assessment_id",
                "case_id",
                "assessed_at",
                "verified_income_cents",
                "verified_expenses_cents",
                "available_surplus_cents",
                "recommended_action",
                "outcome",
                "reason",
            ),
            self.phase2_rows["hardship_assessment"],
        )
        self._insert_rows(
            "hardship_arrangement",
            (
                "arrangement_id",
                "case_id",
                "account_id",
                "arrangement_type",
                "start_date",
                "end_date",
                "reduced_payment_cents",
                "deferred_amount_cents",
                "waived_amount_cents",
                "new_term_months",
                "override_rate_bps",
                "status",
                "created_at",
                "ended_at",
                "broken_reason",
            ),
            self.phase2_rows["hardship_arrangement"],
        )
        self._insert_rows(
            "hardship_event",
            ("event_id", "case_id", "event_at", "event_type", "notes"),
            self.phase2_rows["hardship_event"],
        )
        self._insert_rows(
            "insurance_policy",
            (
                "policy_id",
                "policy_number",
                "policyholder_party_id",
                "product_id",
                "policy_type",
                "start_date",
                "end_date",
                "premium_cents",
                "premium_frequency",
                "sum_insured_cents",
                "excess_cents",
                "status",
                "premium_account_id",
                "premium_schedule_id",
            ),
            self.phase2_rows["insurance_policy"],
        )
        self._insert_rows(
            "policy_covered_party",
            ("policy_id", "party_id", "role", "cover_amount_cents"),
            self.phase2_rows["policy_covered_party"],
        )
        self._insert_rows(
            "insurance_claim",
            (
                "claim_id",
                "policy_id",
                "claim_type",
                "event_date",
                "lodged_at",
                "settled_at",
                "status",
                "claimed_amount_cents",
                "approved_amount_cents",
                "excess_cents",
            ),
            self.phase2_rows["insurance_claim"],
        )

    # ------------------------------------------------------------------ phase 3
    def _generate_service_and_consents(self) -> None:
        self._generate_complaints()
        self._generate_disputes()
        self._generate_consents()
        self._generate_instalment_plans()

    def _generate_complaints(self) -> None:
        customers = [customer for customer in self.customers if customer["accounts"]]
        if not customers:
            return
        count = max(1, round(len(customers) * 0.08))
        issues = (
            ("31", "FINANCIAL_DIFFICULTY"),
            ("33", "FINANCIAL_DIFFICULTY"),
            ("40", "FEES_AND_CHARGES"),
            ("45", "TRANSACTION_DISPUTE"),
            ("51", "INTEREST_RATE"),
            ("61", "ACCOUNT_ACCESS"),
            ("71", "PRIVACY"),
            ("99", "OTHER"),
        )
        hardship_cases = self.phase2_rows["hardship_case"]
        for index in range(1, count + 1):
            complaint_rng = stream(self.seed, "complaint", index)
            customer = complaint_rng.choice(customers)
            account = complaint_rng.choice(customer["accounts"])
            issue_code, issue_category = complaint_rng.choice(issues)
            received_date = rng_date_between(
                complaint_rng,
                self.profile.history_start + timedelta(days=30),
                self.profile.as_of_date - timedelta(days=15),
            )
            status = complaint_rng.weighted_choice(
                ["CLOSED", "OPEN", "ESCALATED"], [0.65, 0.25, 0.10]
            )
            closed_date = (
                min(
                    self.profile.as_of_date,
                    received_date + timedelta(days=complaint_rng.randint(1, 45)),
                )
                if status == "CLOSED"
                else None
            )
            hardship_case_id = None
            if hardship_cases and complaint_rng.random() < 0.3:
                matching = [case for case in hardship_cases if case[1] == customer["customer_id"]]
                if matching:
                    hardship_case_id = complaint_rng.choice(matching)[0]
            self.phase3_rows["complaint"].append(
                (
                    self.next_id("CMP"),
                    customer["customer_id"],
                    account.account_id,
                    self.reference_products.get(account.product_id),
                    datetime.combine(received_date, time(10, 0)),
                    datetime.combine(closed_date, time(15, 0)) if closed_date else None,
                    complaint_rng.choice(["PHONE", "ONLINE", "EMAIL", "BRANCH", "AFCA_REFERRAL"]),
                    status,
                    issue_code,
                    issue_category,
                    complaint_rng.choice(["UPHELD", "PARTIALLY_UPHELD", "NOT_UPHELD", "NO_REMEDY"]),
                    complaint_rng.randint(0, 100_000) if complaint_rng.random() < 0.4 else 0,
                    hardship_case_id,
                )
            )

    def _generate_disputes(self) -> None:
        rng = stream(self.seed, "phase3-disputes")
        candidates = [
            event
            for events in self.events.values()
            for event in events
            if event["type_code"] == "CARD_PURCHASE" and event["amount_cents"] < 0
        ]
        if not candidates:
            return
        complaints = self.phase3_rows["complaint"]
        for index, event in enumerate(rng.sample(candidates, min(8, len(candidates))), start=1):
            dispute_rng = stream(self.seed, "dispute", index)
            raised = min(
                self.profile.as_of_date,
                event["posting_date"] + timedelta(days=dispute_rng.randint(1, 20)),
            )
            resolved = raised + timedelta(days=dispute_rng.randint(3, 45))
            status = "CLOSED" if resolved <= self.profile.as_of_date else "OPEN"
            complaint_id = (
                dispute_rng.choice(complaints)[0]
                if complaints and dispute_rng.random() < 0.4
                else None
            )
            self.phase3_rows["transaction_dispute"].append(
                (
                    self.next_id("DISP"),
                    event["transaction_id"],
                    raised,
                    dispute_rng.choice(
                        ["UNAUTHORISED", "DUPLICATE", "NOT_RECEIVED", "AMOUNT_MISMATCH"]
                    ),
                    status,
                    abs(event["amount_cents"]) if dispute_rng.random() < 0.5 else 0,
                    resolved if status == "CLOSED" else None,
                    dispute_rng.choice(["RESOLVED_CUSTOMER", "RESOLVED_MERCHANT", "WITHDRAWN"]),
                    complaint_id,
                )
            )

    def _generate_consents(self) -> None:
        customers = [customer for customer in self.customers if customer["accounts"]]
        if not customers:
            return
        count = max(1, round(len(customers) * 0.1))
        for index in range(1, count + 1):
            consent_rng = stream(self.seed, "consent", index)
            customer = consent_rng.choice(customers)
            history_window = max(
                0,
                (self.profile.as_of_date - self.profile.history_start).days - 30,
            )
            granted = self.profile.history_start + timedelta(
                days=consent_rng.randint(0, history_window)
            )
            expires = granted + timedelta(days=consent_rng.choice([90, 180, 365]))
            if expires < self.profile.as_of_date:
                status = "EXPIRED"
            else:
                status = consent_rng.weighted_choice(["ACTIVE", "REVOKED"], [0.75, 0.25])
            revoked_at = None
            if status == "REVOKED":
                max_revoke_days = max(1, (min(expires, self.profile.as_of_date) - granted).days)
                revoked_at = granted + timedelta(days=consent_rng.randint(1, max_revoke_days))
            consent_id = self.next_id("CONSENT")
            self.phase3_rows["consent"].append(
                (
                    consent_id,
                    customer["customer_id"],
                    consent_rng.choice(
                        ["Example Broker", "FinCompare", "Budget Planner", "Data Recipient X"]
                    ),
                    consent_rng.choice(["DRSP", "BROKER", "ADI"]),
                    consent_rng.choice(["ACCOUNT_COMPARISON", "FINANCIAL_MANAGEMENT", "BUDGETING"]),
                    "bank:accounts.basic:read bank:transactions:read",
                    status,
                    f"ARR-{index:06d}",
                    datetime.combine(granted, time(10, 0)),
                    datetime.combine(expires, time(23, 59)),
                    datetime.combine(revoked_at, time(12, 0)) if revoked_at else None,
                )
            )
            shareable_accounts = [
                account
                for account in customer["accounts"]
                if account.status in {"OPEN", "SUSPENDED"}
            ]
            accounts = consent_rng.sample(
                shareable_accounts, min(len(shareable_accounts), consent_rng.randint(1, 2))
            )
            for account_index, account in enumerate(accounts, start=1):
                self.phase3_rows["consent_account"].append(
                    (
                        consent_id,
                        account.account_id,
                        granted,
                        expires,
                        f"EXT-{index:04d}-{account_index}",
                    )
                )

    def _generate_instalment_plans(self) -> None:
        card_accounts = [
            account
            for account in self.accounts
            if account.kind == "credit_card" and account.status in {"OPEN", "SUSPENDED"}
        ]
        if not card_accounts or not self.merchants:
            return
        count = max(1, round(len(card_accounts) * 0.2))
        for index in range(1, count + 1):
            plan_rng = stream(self.seed, "instalment", index)
            account = plan_rng.choice(card_accounts)
            merchant = plan_rng.choice(self.merchants)
            start_date = rng_date_between(
                plan_rng,
                self.profile.history_start + timedelta(days=30),
                self.profile.as_of_date - timedelta(days=30),
            )
            principal = plan_rng.randint(50_000, 500_000)
            charge = round(principal * plan_rng.uniform(0.0, 0.08))
            count_instalments = plan_rng.choice([4, 6, 8, 12])
            interval_days = plan_rng.choice([14, 30])
            plan_id = self.next_id("PLAN")
            total = principal + charge
            base = total // count_instalments
            due_amounts = [base] * (count_instalments - 1) + [
                total - base * (count_instalments - 1)
            ]
            status = (
                "COMPLETED"
                if start_date + timedelta(days=count_instalments * interval_days)
                < self.profile.as_of_date
                else "ACTIVE"
            )
            self.phase3_rows["instalment_plan"].append(
                (
                    plan_id,
                    account.account_id,
                    merchant[0],
                    f"INST-{index:06d}",
                    principal,
                    charge,
                    plan_rng.randint(0, 1999),
                    count_instalments,
                    interval_days,
                    start_date,
                    status,
                )
            )
            for number, amount in enumerate(due_amounts, start=1):
                due_date = start_date + timedelta(days=interval_days * number)
                self.phase3_rows["instalment_schedule"].append(
                    (
                        plan_id,
                        number,
                        due_date,
                        amount,
                        due_date
                        if status == "COMPLETED" and due_date <= self.profile.as_of_date
                        else None,
                        None,
                        "PAID"
                        if status == "COMPLETED" and due_date <= self.profile.as_of_date
                        else "SCHEDULED",
                    )
                )
            for event in self.events.get(account.account_id, []):
                if event["type_code"] == "CARD_PURCHASE":
                    event["instalment_plan_id"] = plan_id
                    break

    def _insert_phase3_rows(self) -> None:
        self._insert_rows(
            "complaint",
            (
                "complaint_id",
                "customer_id",
                "account_id",
                "product_category",
                "received_at",
                "closed_at",
                "channel",
                "status",
                "issue_code",
                "issue_category",
                "outcome_code",
                "compensation_cents",
                "hardship_case_id",
            ),
            self.phase3_rows["complaint"],
        )
        self._insert_rows(
            "transaction_dispute",
            (
                "dispute_id",
                "transaction_id",
                "raised_at",
                "reason_code",
                "status",
                "provisional_credit_cents",
                "resolved_at",
                "outcome_code",
                "complaint_id",
            ),
            self.phase3_rows["transaction_dispute"],
        )
        self._insert_rows(
            "consent",
            (
                "consent_id",
                "customer_id",
                "recipient_name",
                "recipient_type",
                "purpose",
                "scopes",
                "status",
                "arrangement_id",
                "granted_at",
                "expires_at",
                "revoked_at",
            ),
            self.phase3_rows["consent"],
        )
        self._insert_rows(
            "consent_account",
            ("consent_id", "account_id", "shared_from", "shared_to", "external_account_ref"),
            self.phase3_rows["consent_account"],
        )
        self._insert_rows(
            "instalment_plan",
            (
                "plan_id",
                "account_id",
                "merchant_id",
                "plan_reference",
                "principal_cents",
                "plan_charge_cents",
                "plan_rate_bps",
                "instalment_count",
                "instalment_interval_days",
                "start_date",
                "status",
            ),
            self.phase3_rows["instalment_plan"],
        )
        self._insert_rows(
            "instalment_schedule",
            (
                "plan_id",
                "instalment_number",
                "due_date",
                "amount_due_cents",
                "paid_at",
                "transaction_id",
                "status",
            ),
            self.phase3_rows["instalment_schedule"],
        )

    # ------------------------------------------------------------------ inserts
    def _insert_rows(
        self, table: str, columns: tuple[str, ...], rows: list[tuple[Any, ...]]
    ) -> None:
        if not rows:
            return
        with self.connection.appender(table, columns=list(columns)) as appender:
            for row in rows:
                appender.append_row(*row)

    def _insert_all(self) -> None:
        self._insert_rows(
            "address",
            (
                "address_id",
                "line1",
                "line2",
                "locality",
                "state_code",
                "postcode",
                "country_code",
                "sa1_code",
                "geo_edition",
                "geo_source",
                "is_synthetic",
            ),
            self.personal_rows["address"],
        )
        self._insert_rows(
            "party",
            ("party_id", "party_type", "legal_name", "display_name", "created_at", "status"),
            self.personal_rows["party"],
        )
        self._insert_rows(
            "person",
            (
                "party_id",
                "given_name",
                "family_name",
                "date_of_birth",
                "gender",
                "occupation_anzsco",
                "residency_status",
            ),
            self.personal_rows["person"],
        )
        self._insert_rows(
            "organisation",
            (
                "party_id",
                "legal_name",
                "trading_name",
                "abn",
                "acn",
                "anzsic_code",
                "organisation_type",
                "incorporation_date",
                "employee_count_band",
                "annual_turnover_band",
            ),
            self.personal_rows["organisation"],
        )
        self._insert_rows(
            "customer",
            (
                "customer_id",
                "party_id",
                "customer_number",
                "customer_since",
                "segment",
                "status",
                "acquisition_channel",
            ),
            self.personal_rows["customer"],
        )
        self._insert_rows(
            "party_address",
            ("party_id", "address_id", "purpose", "valid_from", "is_primary", "valid_to"),
            self.personal_rows["party_address"],
        )
        self._insert_rows(
            "party_contact",
            ("contact_id", "party_id", "contact_type", "value", "purpose", "is_primary"),
            self.personal_rows["party_contact"],
        )
        self._insert_rows(
            "party_relationship",
            (
                "relationship_id",
                "from_party_id",
                "to_party_id",
                "relationship_type",
                "ownership_bps",
                "valid_from",
                "valid_to",
            ),
            self.personal_rows["party_relationship"],
        )
        self._insert_rows(
            "account",
            (
                "account_id",
                "account_number_masked",
                "bsb",
                "product_id",
                "display_name",
                "nickname",
                "open_date",
                "close_date",
                "status",
                "currency",
                "ownership_type",
                "branch_id",
                "opened_channel",
                "opened_by_application_id",
            ),
            self.personal_rows["account"],
        )
        self._insert_rows(
            "account_party_role",
            (
                "account_id",
                "party_id",
                "role",
                "valid_from",
                "is_primary",
                "ownership_bps",
                "authority_level",
                "valid_to",
            ),
            self.personal_rows["account_party_role"],
        )
        self._insert_rows(
            "deposit_account",
            ("account_id", "interest_payment_frequency"),
            self.personal_rows["deposit_account"],
        )
        self._insert_rows(
            "term_deposit",
            (
                "account_id",
                "principal_cents",
                "term_months",
                "interest_rate_bps",
                "start_date",
                "maturity_date",
                "interest_payment_frequency",
                "maturity_instruction",
            ),
            self.personal_rows["term_deposit"],
        )
        self._insert_rows(
            "loan_account",
            (
                "account_id",
                "loan_purpose",
                "original_principal_cents",
                "term_months",
                "repayment_frequency",
                "repayment_type",
                "interest_only_end_date",
                "maturity_date",
                "offset_enabled",
            ),
            self.personal_rows["loan_account"],
        )
        self._insert_rows(
            "credit_card_account",
            (
                "account_id",
                "interest_free_days",
                "minimum_payment_pct_bps",
                "payment_due_day",
                "rewards_program",
            ),
            self.personal_rows["credit_card_account"],
        )
        self._insert_rows(
            "account_rate_history",
            (
                "rate_change_id",
                "account_id",
                "effective_from",
                "effective_to",
                "rate_type",
                "annual_rate_bps",
                "margin_bps",
                "fixed_until",
            ),
            self.personal_rows["account_rate_history"],
        )
        self._insert_rows(
            "account_limit_history",
            (
                "limit_change_id",
                "account_id",
                "application_id",
                "limit_type",
                "effective_from",
                "effective_to",
                "credit_limit_cents",
                "reason",
            ),
            self.personal_rows["account_limit_history"],
        )
        self._insert_rows(
            "offset_link",
            ("loan_account_id", "offset_account_id", "linked_from", "linked_to"),
            self.offset_links,
        )
        self._insert_rows(
            "card",
            (
                "card_id",
                "account_id",
                "holder_party_id",
                "card_type",
                "scheme",
                "masked_pan",
                "expiry_date",
                "status",
                "issued_at",
                "cancelled_at",
                "is_virtual",
            ),
            [
                (
                    card["card_id"],
                    card["account_id"],
                    card["holder_party_id"],
                    card["card_type"],
                    card["scheme"],
                    card["masked_pan"],
                    card["expiry_date"],
                    card["status"],
                    card["issued_at"],
                    card["cancelled_at"],
                    card["is_virtual"],
                )
                for card in self.cards
            ],
        )
        schedule_rows = [
            (
                row["schedule_id"],
                row["account_id"],
                row["payment_number"],
                row["due_date"],
                row["opening_balance_cents"],
                row["scheduled_instalment_cents"],
                row["fees_due_cents"],
                row["total_due_cents"],
                row.get("hardship_arrangement_id"),
                row["status"],
            )
            for rows in self.loan_schedules.values()
            for row in rows
        ]
        self._insert_rows(
            "loan_repayment_schedule",
            (
                "schedule_id",
                "account_id",
                "payment_number",
                "due_date",
                "opening_balance_cents",
                "scheduled_instalment_cents",
                "fees_due_cents",
                "total_due_cents",
                "hardship_arrangement_id",
                "status",
            ),
            schedule_rows,
        )
        self._insert_rows(
            "card_statement",
            (
                "statement_id",
                "account_id",
                "statement_start",
                "statement_end",
                "closing_balance_cents",
                "minimum_payment_cents",
                "payment_due_date",
                "paid_at",
                "interest_charged_cents",
                "fees_cents",
            ),
            self.card_statements,
        )
        self._insert_rows(
            "payee",
            (
                "payee_id",
                "owner_party_id",
                "payee_type",
                "nickname",
                "payee_name",
                "bsb",
                "account_number_masked",
                "biller_code",
                "crn",
                "status",
                "created_at",
            ),
            self.payees,
        )
        self._insert_rows(
            "scheduled_payment",
            (
                "schedule_id",
                "party_id",
                "from_account_id",
                "payment_type",
                "recurrence_type",
                "interval_count",
                "day_of_month",
                "start_date",
                "end_date",
                "next_payment_date",
                "remaining_payments",
                "non_business_day_treatment",
                "status",
            ),
            self.scheduled_payments,
        )
        self._insert_rows(
            "scheduled_payment_leg",
            (
                "schedule_id",
                "leg_number",
                "payee_id",
                "to_account_id",
                "amount_cents",
                "is_amount_calculated",
            ),
            self.scheduled_payment_legs,
        )
        self._insert_rows(
            "direct_debit_mandate",
            (
                "mandate_id",
                "account_id",
                "authorised_entity_name",
                "authorised_entity_abn",
                "last_debit_at",
                "last_debit_amount_cents",
                "status",
                "created_at",
                "cancelled_at",
            ),
            self.mandates,
        )
        payment_rows = [
            (
                payment["payment_id"],
                payment["initiator_party_id"],
                payment["from_account_id"],
                payment["to_account_id"],
                payment["payee_id"],
                payment["counterparty_name"],
                payment["mandate_id"],
                payment["schedule_id"],
                payment["schedule_leg_number"],
                payment["hardship_arrangement_id"],
                payment["payment_type"],
                payment["amount_cents"],
                payment["currency"],
                payment["channel"],
                payment["status"],
                payment["scheduled_date"],
                payment["executed_at"],
                payment["completed_at"],
                payment["reference"],
                payment["failure_code"],
                payment["failure_reason"],
            )
            for payment in self.payments_by_id.values()
        ]
        self._insert_rows(
            "payment",
            (
                "payment_id",
                "initiator_party_id",
                "from_account_id",
                "to_account_id",
                "payee_id",
                "counterparty_name",
                "mandate_id",
                "schedule_id",
                "schedule_leg_number",
                "hardship_arrangement_id",
                "payment_type",
                "amount_cents",
                "currency",
                "channel",
                "status",
                "scheduled_date",
                "executed_at",
                "completed_at",
                "reference",
                "failure_code",
                "failure_reason",
            ),
            payment_rows,
        )
        transaction_rows = [
            (
                event["transaction_id"],
                event["account_id"],
                event["type_code"],
                event["status"],
                event["amount_cents"],
                event["currency"],
                event["description"],
                event["reference"],
                event["posting_date"],
                event["value_date"],
                event["execution_at"],
                event["merchant_id"],
                event["payee_id"],
                event["counterparty_account_id"],
                event["card_id"],
                event["payment_id"],
                event["instalment_plan_id"],
                event["channel"],
                event["category_code"],
                event["fee_id"],
                event["biller_code"],
                event["crn"],
                event["end_to_end_id"],
                event["purpose_code"],
                event["npp_service"],
                event["reversal_of_transaction_id"],
            )
            for events in self.events.values()
            for event in events
        ]
        self._insert_rows(
            "transaction",
            (
                "transaction_id",
                "account_id",
                "type_code",
                "status",
                "amount_cents",
                "currency",
                "description",
                "reference",
                "posting_date",
                "value_date",
                "execution_at",
                "merchant_id",
                "payee_id",
                "counterparty_account_id",
                "card_id",
                "payment_id",
                "instalment_plan_id",
                "channel",
                "category_code",
                "fee_id",
                "biller_code",
                "crn",
                "end_to_end_id",
                "purpose_code",
                "npp_service",
                "reversal_of_transaction_id",
            ),
            transaction_rows,
        )
        self._insert_rows(
            "loan_repayment_allocation",
            (
                "allocation_id",
                "schedule_id",
                "payment_id",
                "transaction_id",
                "paid_at",
                "principal_cents",
                "interest_cents",
                "fees_cents",
                "extra_cents",
                "total_cents",
            ),
            self.loan_allocations,
        )
        self._insert_rows(
            "account_balance_daily",
            (
                "account_id",
                "balance_date",
                "opening_balance_cents",
                "closing_balance_cents",
                "available_balance_cents",
                "credit_limit_cents",
                "redraw_available_cents",
                "pending_hold_cents",
                "accrued_interest_cents",
                "arrears_amount_cents",
                "days_past_due",
                "is_overdrawn",
                "is_over_limit",
            ),
            self.balance_daily,
        )
        self._insert_rows(
            "account_balance_monthly",
            (
                "account_id",
                "month_end_date",
                "closing_balance_cents",
                "average_daily_balance_cents",
                "total_credits_cents",
                "total_debits_cents",
                "interest_charged_cents",
                "interest_paid_cents",
                "fees_cents",
                "minimum_payment_cents",
                "days_past_due",
                "limit_utilization_bps",
            ),
            self.balance_monthly,
        )
        self._insert_phase2_rows()
        self._insert_phase3_rows()
        metadata = (
            ("schema_version", "1.0.0"),
            ("profile", self.profile.name),
            ("seed", str(self.seed)),
            ("as_of_date", self.profile.as_of_date.isoformat()),
            ("history_start", self.profile.history_start.isoformat()),
            ("geography_edition", GEOGRAPHY_EDITION),
        )
        self._insert_rows("dataset_metadata", ("key", "value"), list(metadata))


def rng_date_between(rng: DeterministicRandom, start: date, end: date) -> date:
    if end <= start:
        return start
    return start + timedelta(days=rng.randint(0, (end - start).days))


def generate_dataset(
    connection: DuckDBPyConnection,
    profile: Profile,
    seed: int,
    reference_dir: Path = REFERENCE_DIR,
) -> dict[str, Any]:
    generator = DatasetGenerator(connection, profile, seed, reference_dir)
    return generator.run()
