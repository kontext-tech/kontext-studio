"""Phase 1 core banking dataset generator.

This implementation targets the P0 tables and the `smoke` profile end to end.
It intentionally keeps formulas explicit and deterministic; every random draw
comes from a keyed stream for the owning entity.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pyarrow as pa
from duckdb import DuckDBPyConnection

from .ids import make_id
from .profiles import GEOGRAPHY_EDITION, Profile
from .reference import REFERENCE_DIR, load_reference
from .rng import DeterministicRandom, stream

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
        self._generate_customers()
        self._generate_accounts()
        self._generate_activity()
        self._insert_all()
        return {
            "profile": self.profile.name,
            "customers": len(self.customers),
            "accounts": len(self.accounts),
            "transactions": sum(len(events) for events in self.events.values()),
            "daily_balances": len(self.balance_daily),
            "monthly_balances": len(self.balance_monthly),
            "logical_counts": {
                key: len(value) for key, value in self.personal_rows.items() if value
            },
        }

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

    def _new_address(self, rng: DeterministicRandom, geo: dict[str, str], purpose: str) -> str:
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

    def _make_party(self, party_type: str, legal_name: str, created_at: date) -> str:
        party_id = self.next_id("PARTY")
        self.personal_rows["party"].append(
            (
                party_id,
                party_type,
                legal_name,
                legal_name,
                datetime.combine(created_at, time(9, 0)),
                "ACTIVE",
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
            geo = self._sample_geography(customer_rng)
            address_id = self._new_address(
                customer_rng, geo, "RESIDENTIAL" if kind == "PERSON" else "REGISTERED"
            )
            customer_since = self.profile.as_of_date - timedelta(
                days=customer_rng.randint(30, 3000)
            )
            if kind == "PERSON":
                given = customer_rng.choice(GIVEN_NAMES)
                family = customer_rng.choice(FAMILY_NAMES)
                legal_name = f"{given} {family}"
                party_id = self._make_party("PERSON", legal_name, customer_since)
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
                    "accounts": [],
                }
                self.personal_customers.append(customer)
            else:
                org_name = (
                    f"{customer_rng.choice(ORG_PREFIXES)} {customer_rng.choice(ORG_SUFFIXES)}"
                )
                party_id = self._make_party("ORGANISATION", org_name, customer_since)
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
                    "ACTIVE",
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
            contact_id = self.next_id("CONTACT")
            self.personal_rows["party_contact"].append(
                (
                    contact_id,
                    customer["party_id"],
                    "MOBILE",
                    f"04{customer_rng.randint(10, 99)} {customer_rng.randint(100, 999)} {customer_rng.randint(100, 999)}",
                    "MOBILE",
                    True,
                )
            )
            self.customers.append(customer)

    # ------------------------------------------------------------------ accounts
    def _account_plan(self) -> list[tuple[str, dict[str, Any]]]:
        plan: list[tuple[str, dict[str, Any]]] = []
        personal = list(self.personal_customers)
        orgs = list(self.org_customers)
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
            if is_loan:
                open_date = history_start
            elif kind == "term_deposit":
                open_date = self.profile.as_of_date - timedelta(days=account_rng.randint(40, 330))
            else:
                open_date = history_start - timedelta(days=account_rng.randint(30, 730))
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
                None,
                "OPEN",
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
                    None,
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
                        None,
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
                        None,
                    )
                )
            self.personal_rows["account_rate_history"].append(
                (
                    self.next_id("RATE"),
                    account_id,
                    open_date,
                    None,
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
                        None,
                        credit_limit,
                        "ORIGINAL",
                    )
                )
            card_id = None
            if kind == "credit_card" or (
                kind in {"transaction", "business_transaction"} and account_rng.random() < 0.55
            ):
                card_id = self.next_id("CARD")
                card_type = "CREDIT" if kind == "credit_card" else "DEBIT"
                card = {
                    "card_id": card_id,
                    "account_id": account_id,
                    "holder_party_id": owner["party_id"],
                    "card_type": card_type,
                    "scheme": "EFTPOS"
                    if card_type == "DEBIT"
                    else account_rng.choice(["VISA", "MASTERCARD"]),
                    "masked_pan": f"****-****-****-{account_rng.randint(1000, 9999)}",
                    "expiry_date": add_months(open_date, 36),
                    "status": "ACTIVE",
                    "issued_at": open_date,
                    "cancelled_at": None,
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
                if kind == "home_loan":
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
    ) -> str:
        payment_id = self.next_id("PAY")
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
            "hardship_arrangement_id": None,
            "payment_type": payment_type,
            "amount_cents": amount_cents,
            "currency": "AUD",
            "channel": channel,
            "status": status,
            "scheduled_date": scheduled_date,
            "executed_at": datetime.combine(scheduled_date or self.profile.as_of_date, time(12, 0)),
            "completed_at": datetime.combine(
                scheduled_date or self.profile.as_of_date, time(12, 1)
            ),
            "reference": f"REF-{payment_id}",
            "failure_code": None,
            "failure_reason": None,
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
    ) -> str:
        transaction_id = self.next_id("TXN", width=9)
        self.events[account_id].append(
            {
                "transaction_id": transaction_id,
                "account_id": account_id,
                "type_code": type_code,
                "status": "POSTED",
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
                "ACTIVE",
                self.profile.history_start,
            )
        )
        return payee_id

    def _make_mandate(self, account_id: str, name: str, rng: DeterministicRandom) -> str:
        mandate_id = self.next_id("MAND")
        self.mandates.append(
            (
                mandate_id,
                account_id,
                name,
                f"{rng.randint(10_000_000_000, 99_999_999_999)}",
                None,
                None,
                "ACTIVE",
                self.profile.history_start,
                None,
            )
        )
        return mandate_id

    def _generate_deposit_activity(self, account: GeneratedAccount) -> None:
        rng = stream(self.seed, "deposit-activity", account.account_id)
        owner = account.owner
        start = max(self.profile.history_start, account.open_date)
        end = self.profile.as_of_date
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
            for month_start, month_end in rng_windows(windows):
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
        if account.kind in {"transaction", "business_transaction"} and rng.random() < 0.7:
            payee_name = rng.choice(PAYEE_NAMES)
            payee_id = self._make_payee(owner, payee_name, "BILLER", rng)
            mandate_id = self._make_mandate(account.account_id, payee_name, rng)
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
                if candidate.kind == "savings" and candidate.account_id != account.account_id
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
            a for a in owner["accounts"] if a.kind in {"transaction", "business_transaction"}
        ]
        payment_account = payment_accounts[0] if payment_accounts else None
        card_balance = 0
        windows = month_windows(
            max(self.profile.history_start, account.open_date), self.profile.as_of_date
        )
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

    def _generate_loan_activity(self, account: GeneratedAccount) -> None:
        owner = account.owner
        payment_accounts = [
            a for a in owner["accounts"] if a.kind in {"transaction", "business_transaction"}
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
            if row["due_date"] > self.profile.as_of_date:
                continue
            payment_id = self._add_payment(
                payment_type="LOAN_REPAYMENT",
                amount_cents=row["total_due_cents"],
                from_account_id=payment_account.account_id,
                to_account_id=account.account_id,
                scheduled_date=row["due_date"],
                channel="INTERNAL",
            )
            loan_tx = self._add_event(
                account.account_id,
                row["due_date"],
                "LOAN_REPAYMENT_IN",
                row["total_due_cents"],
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
                -row["total_due_cents"],
                description="Loan repayment",
                payment_id=payment_id,
                counterparty_account_id=account.account_id,
                channel="INTERNAL",
                category_code="LOAN_REPAYMENT",
            )
            if row["interest_cents"]:
                self._add_event(
                    account.account_id,
                    row["due_date"],
                    "INTEREST_CHARGED",
                    -row["interest_cents"],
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
                    row["principal_cents"],
                    row["interest_cents"],
                    0,
                    0,
                    row["total_due_cents"],
                )
            )
            row["status"] = "PAID"

    def _generate_term_deposit_activity(self, account: GeneratedAccount) -> None:
        owner = account.owner
        payment_accounts = [
            a for a in owner["accounts"] if a.kind in {"transaction", "business_transaction"}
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
            last_day = self.profile.as_of_date
            cursor = first_day
            daily_rows: list[tuple[Any, ...]] = []
            monthly_events: dict[date, list[dict[str, Any]]] = defaultdict(list)
            while cursor <= last_day:
                day_events = events_by_date.get(cursor, [])
                for event in day_events:
                    monthly_events[date(cursor.year, cursor.month, 1)].append(event)
                closing = opening + sum(event["amount_cents"] for event in day_events)
                if account.kind in {
                    "transaction",
                    "savings",
                    "business_transaction",
                    "term_deposit",
                }:
                    available = max(0, closing)
                    overdrawn = closing < 0
                    over_limit = False
                    limit = 0
                else:
                    limit = account.credit_limit_cents
                    available = (
                        max(0, limit + closing)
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
                        0,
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
                    min(month_end, self.profile.as_of_date),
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

    # ------------------------------------------------------------------ inserts
    def _insert_rows(
        self, table: str, columns: tuple[str, ...], rows: list[tuple[Any, ...]]
    ) -> None:
        if not rows:
            return
        arrow_table = pa.table(
            {column: [row[index] for row in rows] for index, column in enumerate(columns)}
        )
        self.connection.register("_insert_batch", arrow_table)
        try:
            column_sql = ", ".join(columns)
            self.connection.execute(
                f"INSERT INTO {table} ({column_sql}) SELECT {column_sql} FROM _insert_batch"
            )
        finally:
            self.connection.unregister("_insert_batch")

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
                None,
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
        metadata = (
            ("schema_version", "1.0.0"),
            ("profile", self.profile.name),
            ("seed", str(self.seed)),
            ("as_of_date", self.profile.as_of_date.isoformat()),
            ("history_start", self.profile.history_start.isoformat()),
            ("geography_edition", GEOGRAPHY_EDITION),
        )
        self._insert_rows("dataset_metadata", ("key", "value"), list(metadata))


def rng_windows(windows: list[tuple[date, date]]) -> list[tuple[date, date]]:
    return windows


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
