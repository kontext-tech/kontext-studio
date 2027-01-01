# Synthetic Banking Test Dataset: research, logical model, and build plan

Status: implemented. The dataset and tooling shipped in #162; the generated dataset is
documented in [reference/synthetic-banking-test-dataset/overview.md](../reference/synthetic-banking-test-dataset/overview.md)
and the tooling in [tools/banking-test-data/README.md](../../tools/banking-test-data/README.md).
This document is retained as the design, calibration, and evaluation record.

Locked decision (2026-12-30): geography is **ASGS Edition 4 (July 2026 – June 2031)**. The SA3 map topology
update is a required prerequisite for integrating the dataset into map artifacts.

## 1. Decision summary

Replace Chinook as the primary docs and evaluation dataset with a synthetic Australian banking test dataset generated into DuckDB as the canonical analytical store (with optional SQLite/Parquet exports).

The recommendation has five parts:

1. **Start from a core banking model; use CDR only as a vocabulary reference.** Organize the model around
   core banking domains: party/customer, product, contract/account/facility, ledger and balances, payment
   instructions and execution, origination, servicing, collateral/guarantees, hardship, insurance,
   complaints, and consent. Consult the Consumer Data Standards (CDR/CDS) only for shared vocabulary, enums,
   sign conventions, field naming, and optional external mappings. CDR is not the schema authority, endpoint
   blueprint, or compliance boundary.
2. **Separate party, customer, account, product, instruction, transaction, and balance.** A person or
   organisation can be a customer, a joint holder, a signatory, a director, a beneficial owner, or a
   guarantor. An account is an instance of a product. A payment is an instruction or attempt; a transaction is
   a posted ledger movement. A daily balance is a derived snapshot, not a transaction.
3. **Model geography explicitly as ASGS SA1 → SA2 → SA3 under Edition 4 (2026).** Store SA1 on physical
   addresses and derive the hierarchy. Treat postcode/POA mappings as approximate many-to-many data, never as
   a hierarchy. Keep the dataset and map assets on the same edition; never mix Edition 4 and Edition 3 codes.
4. **Generate deterministically with keyed random streams, integer cents, integer basis points, and a frozen
   as-of date.** All entity IDs, dates, amounts, names, addresses, and scenario choices come from an explicit
   seed. Reruns produce the same logical database; a second seed produces different data with the same
   invariants.
5. **Build evaluation as a first-class output with separate SQL, Python analytics, and predictive modeling tracks.**
   Ship a golden-question pack, expected-result hashes, scenario anchors, a metric/entity/join knowledge
   pack, and multi-seed robustness checks for SQL; add deterministic Python statistical tasks and, as a
   later phase, train/test prediction tasks with withheld labels. Keep answers, anchors, and test labels
   outside the agent-visible database. Use an ADK-inspired but focused metric set and scripted multi-turn
   scenarios; defer an LLM user simulator until later.

The dataset also includes a **realism and calibration workstream** (Section 6.8): public aggregate benchmarks,
tiered target ranges, a frozen calibration manifest, and scorecards that fail builds outside the bands. The
goal is statistical plausibility and internal coherence, not exact replication of a real bank.

The main `standard` profile targets 25,000 customers, about 40,000 accounts, 60 months of history, roughly
12–20 million transactions, and roughly 40–55 million account-day balance rows. A much smaller `smoke`
profile exists for fast CI and docs smoke runs; there is no third semantic profile to maintain.

## 2. Current baseline and why Chinook is insufficient

Chinook is used by `tools/docs-capture` as a convenient SQLite connection, CSV export source, notebook source,
and chat fixture. It is vendored as a music-store database and has a small, nearly uniform sales distribution.
Those properties are useful for deterministic documentation screenshots, but they are not useful for banking
analysis or data-agent evaluation.

Concrete gaps:

- **Wrong domain.** There are no accounts, balances, payments, lending, hardship, insurance, applications, or geographic customer attributes.
- **Too small and too flat.** The data cannot support regional analysis, cohort analysis, risk segmentation, or statistically meaningful rare-event scenarios.
- **No lifecycle.** A customer cannot apply, be declined, open an account, miss a payment, enter hardship, recover, or close an account.
- **No ledger consistency challenge.** There is no daily balance, no pending versus posted transaction distinction, no payment instruction versus posted transaction, and no need to reconcile interest, fees, or repayments.
- **Only one geography table.** `au_sa3_population` is loaded beside Chinook for the map capture. It is not joined to customers or accounts.
- **Map edition coupling.** The current map pipeline and bundled topology use ABS ASGS Edition 3 (2021). The
  dataset is locked to ASGS Edition 4 (2026), so the map-data topology must be updated before integration. A
  visualization-only crosswalk may bridge development, but it is not a substitute for the Edition 4 update.

The replacement should preserve what made Chinook useful for docs capture: one coherent analytical database,
deterministic aggregates, a fast smoke fixture for CI, and easy CSV/notebook export. It should add the banking
structure and evaluation assets Chinook lacks.

## 3. Research findings

### 3.1 Core banking model first

The model is organized around the core banking capabilities that own the facts and lifecycle, not around a
consumer data-sharing API. The core spine is:

- **Customer and party**: people, organisations, customers, relationships, addresses, contacts, and roles.
- **Product and contract**: versioned product catalog, terms, rates, fees, features, eligibility, and
  effective-dated account/facility contracts.
- **Ledger and balances**: customer-account subledger, instructions, attempts, posted transactions,
  allocations, daily snapshots, and monthly summaries.
- **Origination**: applications, applicants, assessments, offers, decisions, security, guarantees, and
  funding.
- **Servicing and risk**: arrears, hardship cases, assessments, arrangements, complaints, disputes, and
  collections.
- **Insurance and external sharing**: policies and claims, plus optional consent/account-sharing records.

This ordering is the modelling authority. CDR sits at the edge as a vocabulary and interoperability
reference, not as the central organizing principle.

### 3.2 Consumer Data Right (CDR) as vocabulary reference

The Consumer Data Standards Australia specification reviewed here is version 1.36.0. Its banking API surface
is consulted for terminology and external alignment—account, balance, transaction, scheduled payment,
direct debit, payee, instalment plan, product, customer, and address language—not as a schema to mirror.
The dataset is a core-banking relational warehouse, not a CDR API implementation.

| CDR API/schema area | What CDR models | What the core model uses from it |
| --- | --- | --- |
| Accounts (`BankingAccountDetailV5`) | Identity, status, ownership, product, masked/BSB numbers, addresses, features, fees, rates, and type-specific blocks | Account, subtype, rate, fee, and feature tables |
| Products (`BankingProductDetailV7`) | Product categories, features, eligibility, fees, discounts, rates, tiers | Versioned product catalog and effective-dated rates/fees |
| Balances: `BankingBalance` | `currentBalance`, `availableBalance`, `creditLimit`, `amortisedLimit`, currency, optional purses | Daily balance snapshot fields and signed/available balance conventions |
| Transactions (`BankingTransactionV2`) | Type, status, posting/value/execution dates, signed amount, reference, merchant, biller, NPP detail | Ledger transaction with CDR type mapping, merchant, payee, card, and payment links |
| Scheduled payments (`BankingScheduledPaymentV2`) | Source account, one or more payment-set destinations, and recurrence type | Scheduled payment header plus payment legs |
| Direct debits: `BankingDirectDebit`, `BankingAuthorisedEntity` | Account, authorised entity, last debit date and amount | Direct-debit mandate with authorised entity and last-debit fields |
| Payees: `BankingPayeeV2`, `BankingPayeeDetailV2` | Payee type (biller, domestic, international, digital wallet), nickname, description, creation date, type-specific detail | Payee table with biller/domestic/wallet fields |
| Instalment plans: `BankingInstalmentPlan`, `BankingInstalmentPlanSchedule` | Plan reference, merchant, amount, charge, rate, duration, interval, schedule of amounts/due dates/paid flags | Instalment plan and schedule, linked to card transactions |
| Customers (`CommonPerson`, `CommonOrganisation`) | Party details, contacts, address purposes, ANZSCO/ANZSIC, organisation type, ABN/ACN | Party/person/organisation/customer split, contacts, addresses, relationships |
| Consent and authorisation | Scopes, sharing duration, arrangements, revocation, account selection, ID permanence | Optional consent and consent-account domain with recipient-scoped references |

CDR product categories documented in the standards are a good enumeration for the banking side: transaction
and savings accounts, term deposits, credit and charge cards, personal loans, residential mortgages, business
loans, overdrafts, leases, margin loans, buy-now-pay-later, travel cards, trade finance, and regulated trust
accounts. The generator does not need to populate every category in the first phase, but the schema should not
make them impossible.

Important CDR conventions worth preserving:

- **Signed money.** Transaction amounts are negative for money leaving the account. `currentBalance` is negative when money is owing. The dataset should use the same signed convention rather than mixing natural-sign liability balances with asset balances.
- **Pending versus posted.** Only posted transactions affect the ledger closing balance. Pending transactions can reduce available balance and should exist only near the as-of date.
- **Instruction versus ledger.** A scheduled payment, direct debit, or payee is not a transaction. A payment attempt can fail and leave no posted ledger movement.
- **ID permanence is recipient-scoped.** CDR `accountId` and similar IDs are arbitrary, permanent identifiers
  with respect to a data recipient and consumer; they are not automatically core-bank keys. The model uses
  internal deterministic IDs and, if CDR-style sharing is simulated, a separate recipient-scoped reference on
  `consent_account`.
- **Envelope concerns are API concerns.** Pagination, links, and response wrappers do not belong in the analytical schema.
- **CDR is not a credit-origination or hardship model.** It describes what a consumer can share. The core
  banking model owns application assessment, collateral, guarantors, arrears management, hardship
  arrangements, complaints, and insurance claims independently; CDR alignment applies only where concepts
  overlap.

### 3.3 Adjacent standards and regulatory references

- **FIBO (Financial Industry Business Ontology)** separates parties, party roles, loans, loan applications,
  borrower assessments, collateral, valuations, and guaranties. It is useful validation for the party/customer
  split, application-versus-account distinction, and collateral/guarantee modelling. The dataset should borrow
  the concepts without importing the full ontology or its naming complexity.
- **BIAN** frames lending around facilities, collateral, restructuring/payment deferrals, payments, recovery, and account recovery. This supports treating hardship as a case and arrangement attached to accounts, not as a status flag on a customer.
- **ISO 20022-style payment/party vocabulary** reinforces the distinction between an instruction, a payment transaction, and a status. The dataset's payment, transaction, and status tables are deliberately separate for the same reason.
- **ASIC internal dispute resolution (IDR) data reporting** provides a practical complaint taxonomy: product,
  issue, outcome, channel, dates, days open, compensation, complainant attributes, and financial-difficulty
  issue categories. Complaints are a natural companion to hardship because the same customer and account can
  appear in both. The model need not replicate every statutory field, but it should use compatible concepts
  and codes.
- **ABS ASGS Edition 4 (July 2026 – June 2031)** is the current Australian statistical geography edition and
  the locked edition for this dataset. It was released from 22 July 2026 with SA1/SA2/SA3/SA4/GCCSA/state
  boundaries in GDA2020. Edition 4 has 367 SA3s, 2,571 SA2s, and 63,485 SA1s. About 98.6% of SA3s are
  unchanged from 2021, but eight are new or changed, so Edition 3 and Edition 4 codes must not be mixed. The
  default dataset as-of date is `2026-11-30`, after the Edition 4 Main Structure and Non-ABS/POA releases.
  Addresses are snapshot-coded to Edition 4 for the life of the dataset; modelling historical ASGS boundary
  changes is out of scope.
- **Postcode/POA is not a hierarchy.** The ABS treats Postal Areas as approximations built from mesh blocks. A
  postcode can cross statistical areas and a statistical area can span postcodes. A POA-to-SA1/SA2/SA3
  correspondence is many-to-many and population-weighted. Use it for generation and validation, not as a
  lookup that assumes one postcode equals one SA3.

### 3.4 What this means for the model

The most important design conclusions are:

- Model **party** separately from **customer**. A customer is a party that has a banking relationship. Joint holders, signatories, directors, beneficial owners, and guarantors are party roles, not duplicate customer rows.
- Model **product** separately from **account**. Product terms are shared reference data; account terms are effective-dated instances that can change through repricing, fixed-rate roll-off, or negotiated discounts.
- Model **application** separately from the account it funds. A declined or withdrawn application never becomes an account; a successful application has an optional `resulting_account_id`.
- Model **payment instruction**, **payment attempt**, **ledger transaction**, and **balance snapshot** separately. Reconciliation between them is one of the best sources of realistic data-agent questions.
- Model **daily balances as derived facts** from the ledger, with a materialized monthly summary for analysis and performance.
- Model **hardship as a case that covers accounts, with assessments and arrangements**, not as a boolean on the account.
- Model **insurance as a policy contract**, not as a bank account. Provide a customer-holdings view if a unified list is useful.
- Model **geography as a hierarchy with an explicit edition**, and keep postcode correspondence separate.

## 4. Modelling rules and conventions

1. **One canonical internal ID per entity.** Use deterministic text IDs such as `ACCT-000001`, or deterministic UUIDv5 values derived from the seed and a stable ordinal. Do not use `uuid4()`.
2. **Money is stored in integer cents.** Columns end in `_cents`. No floating-point arithmetic in generation or reconciliation. Display views can divide by 100.
3. **Rates and ratios are stored in integer basis points.** Columns end in `_bps`. For example, 4.52% is
   `452`. This applies to interest rates, ownership shares, LVR, DTI, and postal correspondence ratios,
   avoiding float drift and keeping comparisons exact.
4. **Dates are explicit.** Business dates use `DATE` in Australia/Sydney local business time. Event timestamps use UTC ISO-8601 strings. The generator receives `--as-of-date`; it never reads the system clock.
5. **Signed balances and transactions.** Asset balances (deposits) are positive; liability balances (loans and cards) are negative. Outgoing transaction amounts are negative. The convention is compatible with CDR terminology where a mapping is needed.
6. **Effective dates for mutable reference facts.** Addresses, party roles, product rates/fees/features, account rates, and account limits use `valid_from`/`valid_to` or `effective_from`/`effective_to`. Do not overwrite historical terms.
7. **Reference, event, and derived layers are distinct.**
   - Reference: geography, product catalog, merchants, transaction types, calendars.
   - Event/contract: parties, accounts, applications, payments, transactions, hardship.
   - Derived: daily balances, monthly balances, current-state views, evaluation expectations.
8. **No hidden business rules.** If a metric depends on a definition (for example, "arrears" or "available balance"), document it as a knowledge concept and encode it in a view or golden query. This is essential for agent evaluation.
9. **Synthetic and non-identifying.** Names, street addresses, phone numbers, emails, ABNs/ACNs, BSBs, account
   numbers, and card numbers are synthetic and are not verified against real registers; Australian
   suburb/locality, postcode, and SA1 geography can be real; street-level address lines must not describe
   real residents or buildings.
10. **Everything is reproducible from the manifest.** Seed, profile, as-of date, geography edition,
    product-catalog version, schema version, generator version, calibration-target hash, scorecard gate
    status, row counts, and logical hash belong in a manifest.
11. **Core banking is authoritative; CDR is a projection.** Internal entities, contracts, instructions, and the
    ledger follow core banking semantics. CDR-aligned names/enums may be used for shared vocabulary and
    export views, but never add or reshape a core table solely because an API endpoint or schema has one.

## 5. Logical data model

The logical model is organized by core banking domains—parties, products, contracts/accounts, ledger,
payments, origination, servicing, hardship, insurance, and external sharing—not by CDR endpoint groups.
CDR-compatible names and enums appear where they improve interoperability; the core banking model owns the
entities, relationships, and lifecycle rules.

### 5.1 Domain map

| Domain | Purpose | Main entities |
| --- | --- | --- |
| Reference and geography | Statistical geography, products, branches, calendars | `geo_sa3`, `geo_sa2`, `geo_sa1`, `geo_postcode_sa1`, `address`, `branch`, `product`, `product_rate`, `product_fee`, `product_feature`, `product_eligibility` |
| Parties and customers | People, organisations, customers, addresses, contacts, relationships | `party`, `person`, `organisation`, `customer`, `party_address`, `party_contact`, `party_relationship` |
| Products and accounts | Contracts, subtypes, roles, cards, limits, repayments, balances | `account`, `account_party_role`, `loan_account`, `credit_card_account`, `account_limit_history`, `loan_repayment_allocation`, `card`, balances |
| Payments and transactions | Instructions, attempts, ledger entries, merchants, instalments, disputes | `payment`, `scheduled_payment`, `direct_debit_mandate`, `transaction`, `merchant`, `payee`, `transaction_dispute` |
| Origination and security | Applications, assessments, offers, collateral, valuations, guarantees | `application`, `application_assessment`, `application_offer`, `collateral`, `security_interest`, `guarantee` |
| Hardship and service | Hardship cases/assessments/arrangements, complaints, consents | `hardship_case`, `hardship_account`, `hardship_assessment`, `hardship_arrangement`, `hardship_event`, `complaint`, `consent`, `consent_account` |
| Insurance | Policies, covered parties, claims | `insurance_policy`, `policy_covered_party`, `insurance_claim` |

Implementation inventory (`P0`/`P1`/`P2` are the scope labels used by phase and evaluation gates):

- **Phase 1 / P0 (core banking):** geography/address, branch, product catalog and eligibility, party/person/
  organisation/customer/contacts/relationships, accounts and roles, all account subtype detail, rate and
  limit histories, offset links, loan repayment schedules/allocations, cards/statements, merchants, payees,
  scheduled payments/legs, direct-debit mandates, payments, transactions/types/components, daily and monthly
  balances.
- **Phase 2 / P1 (origination, hardship, insurance):** applications and application parties/assessments/
  subtype details/offers/events, collateral/valuations/security interests, guarantees, hardship cases/
  accounts/assessments/arrangements/events, insurance policies/covered parties/claims.
- **Phase 3 / P2 (service and extensions):** complaints, transaction disputes, consents/consent accounts,
  instalment plans/schedules, and optional collections, staff, documents, multi-currency purses, and
  open-banking export views.
- **Phase 4–5 (evaluation and documentation assets):** SQL/Python/modeling evaluation bundles, calibration
  scorecard, docs-site pages, and supporting schemas/manifests.

### 5.2 ERD 1: parties, customers, geography, and product catalog

```mermaid
erDiagram
    GEO_SA3 ||--o{ GEO_SA2 : contains
    GEO_SA2 ||--o{ GEO_SA1 : contains
    GEO_SA1 ||--o{ GEO_POSTCODE_SA1 : crosswalk
    ADDRESS }o--o| GEO_SA1 : located_in
    PARTY ||--o| PERSON : person_detail
    PARTY ||--o| ORGANISATION : organisation_detail
    PARTY ||--o| CUSTOMER : customer_record
    PARTY ||--o{ PARTY_ADDRESS : has_address
    ADDRESS ||--o{ PARTY_ADDRESS : used_by
    PARTY ||--o{ PARTY_CONTACT : has_contact
    PARTY ||--o{ PARTY_RELATIONSHIP : from_party
    PARTY ||--o{ PARTY_RELATIONSHIP : to_party
    PRODUCT ||--o{ PRODUCT_RATE : priced_by
    PRODUCT ||--o{ PRODUCT_FEE : charges
    PRODUCT ||--o{ PRODUCT_FEATURE : offers
    PRODUCT ||--o{ PRODUCT_ELIGIBILITY : qualifies

    GEO_SA3 {
        string sa3_code PK
        string sa3_name
        string state_code
        int population_erp
        int erp_year
        string erp_source_edition
        string geo_edition
    }
    GEO_SA2 {
        string sa2_code PK
        string sa2_name
        string sa3_code
        string geo_edition
    }
    GEO_SA1 {
        string sa1_code PK
        string sa1_name
        string sa2_code
        int population
        string geo_edition
    }
    GEO_POSTCODE_SA1 {
        string postcode PK
        string sa1_code PK
        int ratio_bps
        string quality_flag
        string geo_edition
    }
    ADDRESS {
        string address_id PK
        string line1
        string line2
        string locality
        string state_code
        string postcode
        string country_code
        string sa1_code
        string geo_edition
        string geo_source
        boolean is_synthetic
    }
    PARTY {
        string party_id PK
        string party_type
        string legal_name
        string display_name
        timestamp created_at
        string status
    }
    PERSON {
        string party_id PK
        string given_name
        string family_name
        date date_of_birth
        string gender
        string occupation_anzsco
        string residency_status
    }
    ORGANISATION {
        string party_id PK
        string legal_name
        string trading_name
        string abn
        string acn
        string anzsic_code
        string organisation_type
        date incorporation_date
        string employee_count_band
    }
    CUSTOMER {
        string customer_id PK
        string party_id
        string customer_number
        date customer_since
        string segment
        string status
        string acquisition_channel
    }
    PARTY_ADDRESS {
        string party_id PK
        string address_id PK
        string purpose PK
        date valid_from PK
        boolean is_primary
        date valid_to
    }
    PARTY_CONTACT {
        string contact_id PK
        string party_id
        string contact_type
        string value
        string purpose
        boolean is_primary
    }
    PARTY_RELATIONSHIP {
        string relationship_id PK
        string from_party_id
        string to_party_id
        string relationship_type
        int ownership_bps
        date valid_from
        date valid_to
    }
    PRODUCT {
        string product_id PK
        string product_code
        string name
        string domain
        string category
        string subcategory
        string brand
        string currency
        string status
        date launch_date
        date discontinued_date
    }
    PRODUCT_RATE {
        string rate_id PK
        string product_id
        string rate_type
        string loan_purpose
        string repayment_type
        int annual_rate_bps
        int comparison_rate_bps
        date effective_from
        date effective_to
        int tier_min_cents
        int tier_max_cents
    }
    PRODUCT_FEE {
        string fee_id PK
        string product_id
        string fee_code
        string name
        string fee_type
        int amount_cents
        int rate_bps
        string frequency
        date effective_from
        date effective_to
    }
    PRODUCT_FEATURE {
        string product_id PK
        string feature_code PK
        date effective_from PK
        string name
        boolean is_included
        date effective_to
    }
    PRODUCT_ELIGIBILITY {
        string eligibility_id PK
        string product_id
        string eligibility_type
        string value
        string additional_info
    }
```

Entity notes:

- `party` is the person or organisation anchor. `person` and `organisation` are optional one-to-one detail
  rows. `customer` is an optional one-to-one row for a party that has a banking relationship. Personal versus
  organisation customer type is `party.party_type`; `customer.segment` is a commercial segment, not the legal
  party type.
- `party_address.purpose` distinguishes `RESIDENTIAL`, `POSTAL`, `REGISTERED`, `BUSINESS`, `WORK`, and `PROPERTY`. `PROPERTY` addresses are also referenced from collateral so a property address is not confused with the borrower's home address.
- `address.sa1_code` is nullable for overseas, PO-box-only, or unmatchable addresses. When present, it must
  resolve through `geo_sa1` to a consistent SA2, SA3, state, and ASGS edition. `geo_edition` on `geo_sa1`,
  `geo_sa2`, `geo_sa3`, and `address` must agree.
- `geo_sa1` stores only `sa2_code`; SA3 is derived through `geo_sa2` so a code cannot appear in two
  conflicting parents. `geo_sa3.population_erp` carries `erp_year` and `erp_source_edition`; if an ERP or
  SEIFA release is published on a different ASGS edition, record that source edition and apply an explicit
  correspondence rather than labelling it Edition 4-native.
- `geo_postcode_sa1` is a many-to-many correspondence with a ratio (`ratio_bps`), quality flag, and matching
  `geo_edition`. It is not used to derive SA3 from postcode; it is used to pick a plausible postcode for a
  generated SA1 and to validate address consistency.
- `party_relationship` covers business and personal relationships such as `DIRECTOR`, `BENEFICIAL_OWNER`, `PARTNER`, `SPOUSE`, and `PARENT`. Account-level roles remain in `account_party_role`.
- `product.domain` is `BANKING` or `INSURANCE`. Banking categories use CDR-compatible values. Insurance categories use a separate insurance enum.
- `product_rate`, `product_fee`, and `product_feature` are effective-dated/versioned. Accounts reference a
  product, while account-specific negotiated rates live in `account_rate_history`. `product_eligibility`
  holds CDR-style conditions such as minimum age, residency, employment, or business status; fee-discount
  detail can be added later if the catalog needs it.

### 5.3 ERD 2: accounts, lending, cards, security, and balances

```mermaid
erDiagram
    PRODUCT ||--o{ ACCOUNT : instantiated_as
    BRANCH ||--o{ ACCOUNT : services
    APPLICATION |o--o| ACCOUNT : opens
    ACCOUNT ||--o| DEPOSIT_ACCOUNT : deposit_terms
    ACCOUNT ||--o| TERM_DEPOSIT : term_deposit_terms
    ACCOUNT ||--o| LOAN_ACCOUNT : loan_terms
    ACCOUNT ||--o| CREDIT_CARD_ACCOUNT : card_terms
    ACCOUNT ||--o{ ACCOUNT_PARTY_ROLE : has_party_role
    PARTY ||--o{ ACCOUNT_PARTY_ROLE : holds_role
    ACCOUNT ||--o{ ACCOUNT_RATE_HISTORY : rate_history
    ACCOUNT ||--o{ ACCOUNT_LIMIT_HISTORY : limit_history
    APPLICATION |o--o{ ACCOUNT_LIMIT_HISTORY : authorises_limit
    ACCOUNT ||--o{ CARD : issues_card
    PARTY ||--o{ CARD : cardholder
    LOAN_ACCOUNT ||--o{ OFFSET_LINK : offset_by
    ACCOUNT ||--o{ OFFSET_LINK : offsets
    LOAN_ACCOUNT ||--o{ LOAN_REPAYMENT_SCHEDULE : amortises
    HARDSHIP_ARRANGEMENT |o--o{ LOAN_REPAYMENT_SCHEDULE : adjusts
    LOAN_REPAYMENT_SCHEDULE ||--o{ LOAN_REPAYMENT_ALLOCATION : settled_by
    PAYMENT |o--o{ LOAN_REPAYMENT_ALLOCATION : funds_repayment
    TRANSACTION ||--o| LOAN_REPAYMENT_ALLOCATION : records_allocation
    CREDIT_CARD_ACCOUNT ||--o{ CARD_STATEMENT : bills
    ACCOUNT ||--o{ ACCOUNT_BALANCE_DAILY : daily_snapshot
    ACCOUNT ||--o{ ACCOUNT_BALANCE_MONTHLY : monthly_summary
    COLLATERAL ||--o{ COLLATERAL_VALUATION : valued_by
    COLLATERAL ||--o{ SECURITY_INTEREST : secures
    ACCOUNT |o--o{ SECURITY_INTEREST : secured_by
    APPLICATION |o--o{ SECURITY_INTEREST : secured_for
    ACCOUNT |o--o{ GUARANTEE : guaranteed_by
    APPLICATION |o--o{ GUARANTEE : guaranteed_for
    PARTY ||--o{ GUARANTEE : guarantees

    ACCOUNT {
        string account_id PK
        string account_number_masked
        string bsb
        string product_id
        string display_name
        string nickname
        date open_date
        date close_date
        string status
        string currency
        string ownership_type
        string branch_id
        string opened_channel
        string opened_by_application_id
    }
    ACCOUNT_PARTY_ROLE {
        string account_id PK
        string party_id PK
        string role PK
        date valid_from PK
        boolean is_primary
        int ownership_bps
        string authority_level
        date valid_to
    }
    DEPOSIT_ACCOUNT {
        string account_id PK
        string interest_payment_frequency
    }
    TERM_DEPOSIT {
        string account_id PK
        int principal_cents
        int term_months
        int interest_rate_bps
        date start_date
        date maturity_date
        string interest_payment_frequency
        string maturity_instruction
    }
    LOAN_ACCOUNT {
        string account_id PK
        string loan_purpose
        int original_principal_cents
        int term_months
        string repayment_frequency
        string repayment_type
        date interest_only_end_date
        date maturity_date
        boolean offset_enabled
    }
    CREDIT_CARD_ACCOUNT {
        string account_id PK
        int interest_free_days
        int minimum_payment_pct_bps
        int payment_due_day
        string rewards_program
    }
    ACCOUNT_LIMIT_HISTORY {
        string limit_change_id PK
        string account_id
        string application_id
        string limit_type
        date effective_from
        date effective_to
        int credit_limit_cents
        string reason
    }
    ACCOUNT_RATE_HISTORY {
        string rate_change_id PK
        string account_id
        date effective_from
        date effective_to
        string rate_type
        int annual_rate_bps
        int margin_bps
        date fixed_until
    }
    OFFSET_LINK {
        string loan_account_id PK
        string offset_account_id PK
        date linked_from PK
        date linked_to
    }
    CARD {
        string card_id PK
        string account_id
        string holder_party_id
        string card_type
        string scheme
        string masked_pan
        date expiry_date
        string status
        date issued_at
        date cancelled_at
        boolean is_virtual
    }
    LOAN_REPAYMENT_SCHEDULE {
        string schedule_id PK
        string account_id
        int payment_number
        date due_date
        int opening_balance_cents
        int scheduled_instalment_cents
        int fees_due_cents
        int total_due_cents
        string hardship_arrangement_id
        string status
    }
    LOAN_REPAYMENT_ALLOCATION {
        string allocation_id PK
        string schedule_id
        string payment_id
        string transaction_id
        date paid_at
        int principal_cents
        int interest_cents
        int fees_cents
        int extra_cents
        int total_cents
    }
    CARD_STATEMENT {
        string statement_id PK
        string account_id
        date statement_start
        date statement_end
        int closing_balance_cents
        int minimum_payment_cents
        date payment_due_date
        date paid_at
        int interest_charged_cents
        int fees_cents
    }
    ACCOUNT_BALANCE_DAILY {
        string account_id PK
        date balance_date PK
        int opening_balance_cents
        int closing_balance_cents
        int available_balance_cents
        int credit_limit_cents
        int redraw_available_cents
        int pending_hold_cents
        int accrued_interest_cents
        int arrears_amount_cents
        int days_past_due
        boolean is_overdrawn
        boolean is_over_limit
    }
    ACCOUNT_BALANCE_MONTHLY {
        string account_id PK
        date month_end_date PK
        int closing_balance_cents
        int average_daily_balance_cents
        int total_credits_cents
        int total_debits_cents
        int interest_charged_cents
        int interest_paid_cents
        int fees_cents
        int minimum_payment_cents
        int days_past_due
        int limit_utilization_bps
    }
    COLLATERAL {
        string collateral_id PK
        string collateral_type
        string property_type
        string address_id
        string description
        date purchase_date
        int purchase_price_cents
    }
    COLLATERAL_VALUATION {
        string valuation_id PK
        string collateral_id
        date valued_at
        int value_cents
        string valuation_type
    }
    SECURITY_INTEREST {
        string security_id PK
        string collateral_id
        string application_id
        string account_id
        string valuation_id
        string security_position
        string status
        date created_at
        date released_at
    }
    GUARANTEE {
        string guarantee_id PK
        string account_id
        string application_id
        string guarantor_party_id
        int guaranteed_amount_cents
        string guarantee_type
        string status
        date created_at
        date released_at
    }
    PRODUCT {
        string product_id PK
        string category
        string name
    }
    PARTY {
        string party_id PK
        string legal_name
        string party_type
    }
    APPLICATION {
        string application_id PK
        string application_type
        string status
    }
    BRANCH {
        string branch_id PK
        string branch_name
        string state_code
        string postcode
        string sa3_code
    }
    PAYMENT {
        string payment_id PK
    }
    TRANSACTION {
        string transaction_id PK
    }
    HARDSHIP_ARRANGEMENT {
        string arrangement_id PK
    }
```

Entity notes:

- `account` is the common contract/account identity. It does not store a current balance; current balance is a
  derived fact. `account.status` covers `OPEN`, `CLOSED`, `SUSPENDED`, and `PENDING`. `branch_id` references
  `branch`; `ownership_type` is derived from active `account_party_role` rows and must match the role pattern.
  `opened_by_application_id` is nullable, unique when present, and set only when an application opens a new
  account; it is null for accounts opened directly or modified by a later application.
- `account_party_role` is many-to-many and effective-dated; `valid_from` is part of the key so a role can end
  and later restart. Roles include `PRIMARY_HOLDER`, `JOINT_HOLDER`, `SIGNATORY`, `AUTHORISED_USER`, and
  `BENEFICIAL_OWNER`. Ownership shares use `ownership_bps` and apply to holder roles; signatories and
  authorised users normally have no ownership share.
- `deposit_account`, `term_deposit`, `loan_account`, and `credit_card_account` are one-to-one subtype detail
  rows. An account has at most one subtype row. Transaction/savings accounts use `deposit_account`; term
  deposits use `term_deposit`; personal, residential, and business loans use `loan_account`; credit cards use
  `credit_card_account`. An overdraft is a limit recorded in `account_limit_history` for a deposit account,
  not a separate subtype.
- `loan_account` covers home loans, personal loans, and business loans. Product category and loan purpose
  remain separate: a loan's `product_id` identifies the product; `loan_purpose` identifies what the money is
  for. `loan_repayment_schedule` is authoritative for dated dues; current redraw capacity is in
  `account_balance_daily.redraw_available_cents`, not in static account terms.
- `account_limit_history` is the effective-dated source of credit-card and overdraft limits. `limit_type`
  distinguishes `CREDIT_LIMIT`, `CASH_ADVANCE_LIMIT`, and `OVERDRAFT_LIMIT`; `application_id` links a limit
  increase or new limit to the authorising application. `account_balance_daily.credit_limit_cents` is derived
  from the limit in force on that date.
- `offset_link` links a loan account to one or more offset deposit accounts. Interest calculations use
  eligible offset balances while the link is active; this means the actual interest/principal split can differ
  from a no-offset amortization baseline.
- `account_rate_history` records account-level rate changes, including fixed-rate periods and negotiated
  discounts. It is the source for interest calculations and rate-change evaluation questions.
- `loan_repayment_schedule` stores contractual instalments: `scheduled_instalment_cents`, `fees_due_cents`,
  and `total_due_cents` per due date. It deliberately does not store a fixed principal/interest split because
  offset balances and rate changes alter the split while the instalment is due. `hardship_arrangement_id`
  marks dues modified by an active arrangement.
- `loan_repayment_allocation` records the actual settled split (`principal_cents`, `interest_cents`,
  `fees_cents`, `extra_cents`) for a schedule row and links it to the payment and the account-side transaction.
  This is the authoritative place to analyse principal versus interest actually paid; `transaction_component`
  provides the generic transaction-level breakdown.
- `card_statement` stores statement cycles for credit cards. `closing_balance_cents` follows the account sign
  convention (negative when owing); `minimum_payment_cents` is a positive amount. Statements are persisted
  because statement dates, minimum payments, due dates, and interest-free periods are business facts.
- `account_balance_daily` is the authoritative daily snapshot, including current limit, redraw capacity, arrears, and days past due. `account_balance_monthly` is a materialized summary for analysis and performance, derived from daily rows and transactions.
- `security_interest` links collateral to an application (at origination), an account (once funded), or both.
  At least one of `application_id` and `account_id` must be present; if both are present they represent the
  same security carried through funding. The referenced collateral must have a valuation.
  `collateral.property_type` is populated for property collateral and null for vehicles/other assets.
- `guarantee` links a guarantor party to an application or an account. It exists separately from `account_party_role` because a guarantor may not be an account holder and has a guaranteed amount and release date.

### 5.4 ERD 3: payments, transactions, cards, merchants, and instalments

```mermaid
erDiagram
    PARTY ||--o{ PAYEE : owns
    PARTY ||--o{ SCHEDULED_PAYMENT : creates
    ACCOUNT ||--o{ SCHEDULED_PAYMENT : debited_from
    SCHEDULED_PAYMENT ||--o{ SCHEDULED_PAYMENT_LEG : has_leg
    SCHEDULED_PAYMENT_LEG }o--o| PAYEE : receives_leg
    SCHEDULED_PAYMENT_LEG }o--o| ACCOUNT : receives_internal_leg
    ACCOUNT ||--o{ DIRECT_DEBIT_MANDATE : mandates
    PAYMENT }o--o| DIRECT_DEBIT_MANDATE : collected_under
    PAYMENT }o--o| SCHEDULED_PAYMENT_LEG : materialises_leg
    PAYMENT }o--o| PAYEE : paid_to
    PAYMENT }o--o| ACCOUNT : from_account
    PAYMENT }o--o| ACCOUNT : to_account
    PARTY |o--o{ PAYMENT : initiates
    HARDSHIP_ARRANGEMENT |o--o{ PAYMENT : adjusts
    ACCOUNT ||--o{ TRANSACTION : posts
    TRANSACTION_TYPE ||--o{ TRANSACTION : classifies
    MERCHANT |o--o{ TRANSACTION : merchant
    PAYEE |o--o{ TRANSACTION : payee
    PRODUCT_FEE |o--o{ TRANSACTION : applied_fee
    CARD |o--o{ TRANSACTION : card_used
    ACCOUNT |o--o{ TRANSACTION : counterparty
    PAYMENT |o--o{ TRANSACTION : settles
    MERCHANT ||--o{ INSTALMENT_PLAN : offers
    ACCOUNT ||--o{ INSTALMENT_PLAN : funds
    INSTALMENT_PLAN ||--o{ INSTALMENT_SCHEDULE : schedules
    INSTALMENT_PLAN |o--o{ TRANSACTION : referenced_by
    TRANSACTION ||--o{ TRANSACTION_COMPONENT : splits_into
    TRANSACTION ||--o{ TRANSACTION_DISPUTE : disputed_by

    MERCHANT {
        string merchant_id PK
        string merchant_name
        string mcc
        string category_code
        string category_name
        string country_code
    }
    PAYEE {
        string payee_id PK
        string owner_party_id
        string payee_type
        string nickname
        string payee_name
        string bsb
        string account_number_masked
        string biller_code
        string crn
        string status
        date created_at
    }
    SCHEDULED_PAYMENT {
        string schedule_id PK
        string party_id
        string from_account_id
        string payment_type
        string recurrence_type
        int interval_count
        int day_of_month
        date start_date
        date end_date
        date next_payment_date
        int remaining_payments
        string non_business_day_treatment
        string status
    }
    SCHEDULED_PAYMENT_LEG {
        string schedule_id PK
        int leg_number PK
        string payee_id
        string to_account_id
        int amount_cents
        boolean is_amount_calculated
    }
    DIRECT_DEBIT_MANDATE {
        string mandate_id PK
        string account_id
        string authorised_entity_name
        string authorised_entity_abn
        timestamp last_debit_at
        int last_debit_amount_cents
        string status
        date created_at
        date cancelled_at
    }
    PAYMENT {
        string payment_id PK
        string initiator_party_id
        string from_account_id
        string to_account_id
        string payee_id
        string counterparty_name
        string mandate_id
        string schedule_id
        int schedule_leg_number
        string hardship_arrangement_id
        string payment_type
        int amount_cents
        string currency
        string channel
        string status
        date scheduled_date
        timestamp executed_at
        timestamp completed_at
        string reference
        string failure_code
        string failure_reason
    }
    TRANSACTION_TYPE {
        string type_code PK
        string name
        string cdr_type
        string direction
    }
    TRANSACTION {
        string transaction_id PK
        string account_id
        string type_code
        string status
        int amount_cents
        string currency
        string description
        string reference
        date posting_date
        date value_date
        timestamp execution_at
        string merchant_id
        string payee_id
        string counterparty_account_id
        string card_id
        string payment_id
        string instalment_plan_id
        string channel
        string category_code
        string fee_id
        string biller_code
        string crn
        string end_to_end_id
        string purpose_code
        string npp_service
        string reversal_of_transaction_id
    }
    CARD {
        string card_id PK
        string account_id
        string masked_pan
        string status
    }
    INSTALMENT_PLAN {
        string plan_id PK
        string account_id
        string merchant_id
        string plan_reference
        int principal_cents
        int plan_charge_cents
        int plan_rate_bps
        int instalment_count
        int instalment_interval_days
        date start_date
        string status
    }
    INSTALMENT_SCHEDULE {
        string plan_id PK
        int instalment_number PK
        date due_date
        int amount_due_cents
        date paid_at
        string transaction_id
        string status
    }
    TRANSACTION_COMPONENT {
        string component_id PK
        string transaction_id
        string component_type
        int amount_cents
    }
    TRANSACTION_DISPUTE {
        string dispute_id PK
        string transaction_id
        date raised_at
        string reason_code
        string status
        int provisional_credit_cents
        date resolved_at
        string outcome_code
        string complaint_id
    }
    PARTY {
        string party_id PK
        string legal_name
    }
    ACCOUNT {
        string account_id PK
        string status
    }
    HARDSHIP_ARRANGEMENT {
        string arrangement_id PK
    }
    PRODUCT_FEE {
        string fee_id PK
    }
```

Entity notes:

- `scheduled_payment` is the CDR-style recurring instruction header. `scheduled_payment_leg` represents the CDR `paymentSet`: one or more destinations and amounts per schedule. This supports split payments without duplicating the recurrence definition.
- `payment` is one execution attempt. It references at most one scheduled-payment leg, at most one direct-debit
  mandate, and an optional `hardship_arrangement_id` when a payment is made under an arrangement. A failed
  payment has no posted transaction unless the bank records a failed-attempt fee separately.
  `payment.amount_cents` and `scheduled_payment_leg.amount_cents` are positive instruction amounts; the signed
  cash movement lives only on transactions. `from_account_id` is required for account-funded payments and
  null for external-origin payments such as `SALARY` or `CASH_DEPOSIT`, where `counterparty_name` carries the
  employer/depositor description and `initiator_party_id` may also be null.
- `transaction` is the ledger entry. `amount_cents` is signed; `status` is `PENDING`, `POSTED`, or `CANCELLED`
  (cancelled pending items never post). A reversal is a posted opposite-sign transaction pointing to the
  original through `reversal_of_transaction_id`; the original remains `POSTED` so both legs net to zero.
  `biller_code`, `crn`, `end_to_end_id`, `purpose_code`, and `npp_service` carry the CDR biller/NPP detail; they
  are optional for transaction types that do not use them. For `FEE` transactions, `fee_id` optionally links
  the posted charge to `product_fee`, enabling fee-code analysis, waivers, and fee-revenue reconciliation.
- `transaction_type` maps internal types to CDR's transaction types (`DIRECT_DEBIT`, `FEE`,
  `INTEREST_CHARGED`, `INTEREST_PAID`, `OTHER`, `PAYMENT`, `TRANSFER_INCOMING`, `TRANSFER_OUTGOING`). Keep
  both the internal type and the CDR mapping; internal types can be more granular (salary, card purchase,
  BPAY, loan repayment, refund).
- `transaction_component` is optional for simple transactions and required where a transaction needs a
  principal/interest/fee split. Components carry the same sign as their parent transaction and must sum to the
  parent transaction amount when present. Actual loan repayment splits are additionally tracked in
  `loan_repayment_allocation`; monthly interest/fee metrics do not depend on optional components.
- Card purchases are transactions with a `card_id` and a merchant. A payment to a credit card account is a `payment` with `payment_type = CARD_PAYMENT`; it is not a card purchase.
- `instalment_plan` and `instalment_schedule` follow the CDR BNPL-style instalment model. They are optional for the first phase; when present, `transaction.instalment_plan_id` links purchases to plans.
- `transaction_dispute` is a chargeback/transaction-dispute record. Its optional `complaint_id` links it to a
  complaint record when the dispute is escalated or tracked through the complaints process.

### 5.5 ERD 4: applications, security, guarantees, and hardship

```mermaid
erDiagram
    PRODUCT ||--o{ APPLICATION : requested_product
    APPLICATION ||--o{ APPLICATION_PARTY : has_party
    PARTY ||--o{ APPLICATION_PARTY : applies_as
    APPLICATION ||--o{ APPLICATION_ASSESSMENT : assessed_by
    APPLICATION ||--o| HOME_LOAN_APPLICATION : home_loan_detail
    APPLICATION ||--o| PERSONAL_LOAN_APPLICATION : personal_loan_detail
    APPLICATION ||--o| CREDIT_CARD_APPLICATION : card_detail
    APPLICATION ||--o| BUSINESS_LOAN_APPLICATION : business_loan_detail
    APPLICATION ||--o{ APPLICATION_OFFER : offers
    APPLICATION ||--o{ APPLICATION_EVENT : timeline
    APPLICATION |o--o| ACCOUNT : results_in
    APPLICATION }o--o| ACCOUNT : replaces
    COLLATERAL }o--o| ADDRESS : located_at
    COLLATERAL ||--o{ COLLATERAL_VALUATION : valued_by
    COLLATERAL ||--o{ SECURITY_INTEREST : secures
    APPLICATION |o--o{ SECURITY_INTEREST : takes_security
    ACCOUNT |o--o{ SECURITY_INTEREST : secured_by
    PARTY ||--o{ GUARANTEE : guarantees
    APPLICATION |o--o{ GUARANTEE : requires_guarantee
    ACCOUNT |o--o{ GUARANTEE : guaranteed_by
    CUSTOMER ||--o{ HARDSHIP_CASE : opens
    HARDSHIP_CASE ||--o{ HARDSHIP_ACCOUNT : covers
    ACCOUNT ||--o{ HARDSHIP_ACCOUNT : affected
    HARDSHIP_CASE ||--o{ HARDSHIP_ASSESSMENT : assessed_by
    HARDSHIP_CASE ||--o{ HARDSHIP_ARRANGEMENT : resolved_by
    ACCOUNT ||--o{ HARDSHIP_ARRANGEMENT : modified_by
    HARDSHIP_CASE ||--o{ HARDSHIP_EVENT : timeline
    CUSTOMER }o--|| PARTY : is_party

    APPLICATION {
        string application_id PK
        string application_type
        string product_id
        int requested_amount_cents
        int requested_term_months
        string channel
        timestamp submitted_at
        string status
        timestamp decision_at
        int approved_amount_cents
        int approved_term_months
        int approved_rate_bps
        string resulting_account_id
        string replaces_account_id
        string source_campaign
    }
    APPLICATION_PARTY {
        string application_id PK
        string party_id PK
        string role PK
        int annual_income_cents
        int other_income_cents
        int assets_cents
        int liabilities_cents
        int dependents_count
        int credit_score
        boolean is_primary
    }
    APPLICATION_ASSESSMENT {
        string assessment_id PK
        string application_id
        timestamp assessed_at
        string assessment_type
        int total_income_cents
        int total_expenses_cents
        int existing_debt_cents
        int net_assets_cents
        int serviceability_rate_bps
        int assessed_repayment_cents
        int max_borrowing_cents
        int assessed_lvr_bps
        int dti_bps
        string risk_grade
        string assessment_outcome
        string conditions
    }
    HOME_LOAN_APPLICATION {
        string application_id PK
        int property_purchase_price_cents
        int deposit_cents
        string loan_purpose
        string repayment_type
        int fixed_rate_term_months
        boolean offset_requested
        int stated_lvr_bps
    }
    PERSONAL_LOAN_APPLICATION {
        string application_id PK
        string loan_purpose
        boolean is_secured
        int vehicle_purchase_price_cents
    }
    CREDIT_CARD_APPLICATION {
        string application_id PK
        int requested_limit_cents
        string card_type
        string rewards_program
    }
    BUSINESS_LOAN_APPLICATION {
        string application_id PK
        int business_turnover_cents
        int employee_count
        string loan_purpose
        boolean is_secured
    }
    APPLICATION_OFFER {
        string offer_id PK
        string application_id
        int offered_amount_cents
        int offered_term_months
        int interest_rate_bps
        int comparison_rate_bps
        int fees_cents
        date expires_at
        date accepted_at
        string status
    }
    APPLICATION_EVENT {
        string event_id PK
        string application_id
        timestamp event_at
        string event_type
        string actor_type
        string notes
    }
    COLLATERAL {
        string collateral_id PK
        string collateral_type
        string property_type
        string address_id
        string description
        date purchase_date
        int purchase_price_cents
    }
    COLLATERAL_VALUATION {
        string valuation_id PK
        string collateral_id
        date valued_at
        int value_cents
        string valuation_type
    }
    SECURITY_INTEREST {
        string security_id PK
        string collateral_id
        string application_id
        string account_id
        string valuation_id
        string security_position
        string status
    }
    GUARANTEE {
        string guarantee_id PK
        string account_id
        string application_id
        string guarantor_party_id
        int guaranteed_amount_cents
        string guarantee_type
        string status
    }
    HARDSHIP_CASE {
        string case_id PK
        string customer_id
        timestamp opened_at
        timestamp closed_at
        string status
        string trigger_reason
        string channel
        string outcome
        date assessment_due_at
    }
    HARDSHIP_ACCOUNT {
        string case_id PK
        string account_id PK
        int arrears_at_open_cents
        int outstanding_at_open_cents
        boolean is_primary
        string outcome
    }
    HARDSHIP_ASSESSMENT {
        string assessment_id PK
        string case_id
        timestamp assessed_at
        int verified_income_cents
        int verified_expenses_cents
        int available_surplus_cents
        string recommended_action
        string outcome
        string reason
    }
    HARDSHIP_ARRANGEMENT {
        string arrangement_id PK
        string case_id
        string account_id
        string arrangement_type
        date start_date
        date end_date
        int reduced_payment_cents
        int deferred_amount_cents
        int waived_amount_cents
        int new_term_months
        int override_rate_bps
        string status
        timestamp created_at
        timestamp ended_at
        string broken_reason
    }
    HARDSHIP_EVENT {
        string event_id PK
        string case_id
        timestamp event_at
        string event_type
        string notes
    }
    PRODUCT {
        string product_id PK
        string category
    }
    PARTY {
        string party_id PK
        string legal_name
    }
    ACCOUNT {
        string account_id PK
        string status
    }
    CUSTOMER {
        string customer_id PK
        string party_id
    }
    ADDRESS {
        string address_id PK
        string sa1_code
    }
```

Entity notes:

- `application.application_type` covers `HOME_LOAN`, `INVESTMENT_LOAN`, `PERSONAL_LOAN`, `CREDIT_CARD`,
  `BUSINESS_LOAN`, `OVERDRAFT`, `TERM_DEPOSIT`, and `CREDIT_LIMIT_INCREASE`. `HOME_LOAN` and
  `INVESTMENT_LOAN` use `home_loan_application` with `loan_purpose` distinguishing owner-occupied from
  investment; term-deposit applications use the common fields. An overdraft application may open a new
  overdraft-enabled deposit account or modify an existing account's limit; `resulting_account_id` identifies
  the affected account. For `CREDIT_LIMIT_INCREASE`, `resulting_account_id` is an existing account, not a new
  account. A refinance application sets `replaces_account_id` to the closed old account and
  `resulting_account_id` to the new account.
- `account.opened_by_application_id` is the unique reverse link for applications that open a new account;
  `application.resulting_account_id` records the outcome for both new-account and existing-account
  applications. Only one application can be the opening application for an account.
- `application_party` records both applicants and related parties. For business applications, the organisation is a party with role `PRIMARY_APPLICANT`, and directors/beneficial owners are rows with their respective roles.
- Subtype tables hold product-specific application facts. This avoids a wide table with dozens of nullable columns and makes product-specific evaluation questions unambiguous.
- `application_assessment` may have multiple rows per application. It captures serviceability/credit capacity
  facts (`assessed_repayment_cents`, `max_borrowing_cents`, `assessed_lvr_bps`, `dti_bps`,
  `assessment_outcome`). `home_loan_application.stated_lvr_bps` is the applicant-stated LVR at submission;
  `assessed_lvr_bps` is the valuation-aware assessed LVR. `application.approved_*` fields are the final
  decision values; `application_offer.*` fields are the offered snapshot; assessment capacity is not an
  approval.
- `application_event` is the audit-style lifecycle timeline: submitted, documents requested, assessed, offer issued, accepted, declined, withdrawn, funded.
- `collateral` can represent a property, vehicle, or other security. For property, `address_id` points at a `PROPERTY` address and `property_type` describes the dwelling or commercial property; `collateral_valuation` records one or more valuations.
- `security_interest` is the join between collateral and either an application or an account. A property can secure multiple loans or be released on refinance.
- `hardship_case` is the customer-level case. `hardship_account` attaches one or more accounts.
  `hardship_assessment` records the financial assessment and outcome. `hardship_arrangement` records the
  actual temporary terms, including start/end dates, reduced payment, deferral, waiver, new term, optional
  rate override, and `ACTIVE`/`COMPLETED`/`BROKEN`/`CANCELLED` status. `outstanding_at_open_cents` in
  `hardship_account` is the signed account balance; `arrears_at_open_cents` is a positive overdue amount.
- `hardship_event` provides a case timeline without overloading transaction descriptions. Actual payment behaviour still lives in payments and transactions; hardship only modifies the schedule and terms.

### 5.6 ERD 5: insurance, complaints, and consents

```mermaid
erDiagram
    CUSTOMER }o--|| PARTY : is_party
    PARTY ||--o{ INSURANCE_POLICY : policyholder
    PRODUCT ||--o{ INSURANCE_POLICY : defines
    ACCOUNT |o--o{ INSURANCE_POLICY : premium_from
    SCHEDULED_PAYMENT |o--o{ INSURANCE_POLICY : pays_premiums_for
    INSURANCE_POLICY ||--o{ POLICY_COVERED_PARTY : covers
    PARTY ||--o{ POLICY_COVERED_PARTY : covered_as
    INSURANCE_POLICY ||--o{ INSURANCE_CLAIM : claims
    CUSTOMER ||--o{ COMPLAINT : makes
    ACCOUNT |o--o{ COMPLAINT : about
    HARDSHIP_CASE |o--o{ COMPLAINT : relates_to
    CUSTOMER ||--o{ CONSENT : grants
    CONSENT ||--o{ CONSENT_ACCOUNT : shares
    ACCOUNT ||--o{ CONSENT_ACCOUNT : shared_by

    INSURANCE_POLICY {
        string policy_id PK
        string policy_number
        string policyholder_party_id
        string product_id
        string policy_type
        date start_date
        date end_date
        int premium_cents
        string premium_frequency
        int sum_insured_cents
        int excess_cents
        string status
        string premium_account_id
        string premium_schedule_id
    }
    POLICY_COVERED_PARTY {
        string policy_id PK
        string party_id PK
        string role PK
        int cover_amount_cents
    }
    INSURANCE_CLAIM {
        string claim_id PK
        string policy_id
        string claim_type
        date event_date
        date lodged_at
        string status
        int claimed_amount_cents
        int approved_amount_cents
        int excess_cents
        date settled_at
    }
    COMPLAINT {
        string complaint_id PK
        string customer_id
        string account_id
        string product_category
        timestamp received_at
        timestamp closed_at
        string channel
        string status
        string issue_code
        string issue_category
        string outcome_code
        int compensation_cents
        string hardship_case_id
    }
    CONSENT {
        string consent_id PK
        string customer_id
        string recipient_name
        string recipient_type
        string purpose
        string scopes
        string status
        string arrangement_id
        timestamp granted_at
        timestamp expires_at
        timestamp revoked_at
    }
    CONSENT_ACCOUNT {
        string consent_id PK
        string account_id PK
        date shared_from
        date shared_to
        string external_account_ref
    }
    CUSTOMER {
        string customer_id PK
        string party_id
    }
    PARTY {
        string party_id PK
        string legal_name
    }
    PRODUCT {
        string product_id PK
        string domain
        string category
    }
    ACCOUNT {
        string account_id PK
        string status
    }
    HARDSHIP_CASE {
        string case_id PK
        string customer_id
        string status
    }
    SCHEDULED_PAYMENT {
        string schedule_id PK
    }
```

Entity notes:

- Insurance policies are contracts, not bank accounts. `insurance_policy` links to a customer/party as
  policyholder, a product with `product.domain = INSURANCE`, and optional premium-paying account and schedule
  links. `policy_covered_party` supports family or business cover. `insurance_claim` supports claim frequency,
  severity, and outcome analysis.
- `complaint` is aligned conceptually with ASIC IDR reporting: product category, channel, issue code/category,
  outcome code, received/closed timestamps, days open (derived), compensation, and an optional hardship-case
  link. The generator should reuse a small, documented code list rather than inventing opaque strings.
- `consent` and `consent_account` simulate CDR-style sharing: recipient, purpose, scopes, arrangement ID, grant/expiry/revocation, shared accounts, and a recipient-scoped `external_account_ref`. The external reference is not the internal `account_id`.
- `complaint` and `consent` are recommended extensions, not prerequisites for the first docs migration. They are valuable because they create cross-domain evaluation questions and privacy tests.

### 5.7 Enumerations and conventions

Use reference tables or documented check constraints for these high-value enums:

| Enum | Values |
| --- | --- |
| `party_type` | `PERSON`, `ORGANISATION` |
| `organisation_type` | `COMPANY`, `PARTNERSHIP`, `SOLE_TRADER`, `TRUST`, `GOVERNMENT_ENTITY`, `OTHER` |
| `customer.segment` | `RETAIL`, `PREMIER`, `SMALL_BUSINESS`, `COMMERCIAL`, `INSTITUTIONAL` (generator may use a subset) |
| `account.status` | `OPEN`, `CLOSED`, `SUSPENDED`, `PENDING` |
| `account.ownership_type` | `INDIVIDUAL`, `JOINT`, `BUSINESS`, `TRUST` |
| `product.domain` | `BANKING`, `INSURANCE` |
| Banking product category (core) | `TRANS_AND_SAVINGS_ACCOUNTS`, `TERM_DEPOSITS`, `CRED_AND_CHRG_CARDS`, `PERS_LOANS`, `RESIDENTIAL_MORTGAGES`, `BUSINESS_LOANS`, `OVERDRAFTS` |
| Banking product category (optional) | `LEASES`, `MARGIN_LOANS`, `BUY_NOW_PAY_LATER`, `TRAVEL_CARDS`, `TRADE_FINANCE`, `REGULATED_TRUST_ACCOUNTS` |
| `loan_repayment_type` | `PRINCIPAL_AND_INTEREST`, `INTEREST_ONLY`, `OTHER` |
| `rate_type` | `STANDARD_VARIABLE`, `FIXED`, `DISCOUNT`, `INTRODUCTORY`, `PURCHASE`, `CASH_ADVANCE`, `DEPOSIT`, `BONUS`, `PENALTY` |
| Transaction CDR type | `DIRECT_DEBIT`, `FEE`, `INTEREST_CHARGED`, `INTEREST_PAID`, `OTHER`, `PAYMENT`, `TRANSFER_INCOMING`, `TRANSFER_OUTGOING` |
| `account_limit_history.limit_type` | `CREDIT_LIMIT`, `CASH_ADVANCE_LIMIT`, `OVERDRAFT_LIMIT` |
| `transaction.status` | `PENDING`, `POSTED`, `CANCELLED` |
| `payment.status` | `SCHEDULED`, `PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`, `REVERSED` |
| `payment.payment_type` | `INTERNAL_TRANSFER`, `NPP`, `BPAY`, `DIRECT_DEBIT`, `CARD_PAYMENT`, `LOAN_REPAYMENT`, `LOAN_DRAWDOWN`, `INSURANCE_PREMIUM`, `SALARY`, `CASH_DEPOSIT`, `OTHER` |
| `transaction_component.component_type` | `PRINCIPAL`, `INTEREST`, `FEE`, `TAX`, `INSURANCE`, `CHARGE`, `EXTRA_REPAYMENT` |
| `scheduled_payment.status` | `ACTIVE`, `INACTIVE`, `SKIP`, `COMPLETED`, `CANCELLED` |
| `direct_debit_mandate.status` | `ACTIVE`, `CANCELLED` |
| `application.application_type` | `HOME_LOAN`, `INVESTMENT_LOAN`, `PERSONAL_LOAN`, `CREDIT_CARD`, `BUSINESS_LOAN`, `OVERDRAFT`, `TERM_DEPOSIT`, `CREDIT_LIMIT_INCREASE` |
| `application.status` | `DRAFT`, `SUBMITTED`, `ASSESSING`, `APPROVED`, `DECLINED`, `WITHDRAWN`, `EXPIRED`, `FUNDED` |
| `hardship_case.status` | `OPEN`, `ASSESSED`, `APPROVED`, `DECLINED`, `WITHDRAWN`, `CLOSED` |
| `hardship_arrangement.status` | `ACTIVE`, `COMPLETED`, `BROKEN`, `CANCELLED` |
| `arrangement_type` | `PAYMENT_DEFERRAL`, `REDUCED_PAYMENT`, `INTEREST_RATE_REDUCTION`, `TERM_EXTENSION`, `FEE_WAIVER`, `DEBT_WAIVER`, `COMBINATION` |
| `complaint.issue_category` | At minimum: `FINANCIAL_DIFFICULTY`, `TRANSACTION_DISPUTE`, `FEES_AND_CHARGES`, `INTEREST_RATE`, `ACCOUNT_ACCESS`, `PRIVACY`, `SERVICE_QUALITY`, `OTHER` |
| `consent.status` | `ACTIVE`, `EXPIRED`, `REVOKED` |

### 5.8 Balance semantics

Define these conventions once in the data dictionary and in the knowledge pack. This dataset is a
customer-account subledger, not a general ledger: internal transfers and funding legs are double-entry, but
external salary, merchant, tax, fee, interest, BPAY/NPP, and opening-balance flows are one-sided
customer-account entries. Do not enforce a zero-sum invariant across all accounts.

- `closing_balance_cents`: signed end-of-day balance. Deposit accounts are positive when the customer has funds. Loan and credit-card accounts are negative when money is owed. This matches CDR's `currentBalance` convention.
- `opening_balance_cents`: previous day's closing balance, or the account's opening balance on its first active day.
- `available_balance_cents`: funds the customer can use without exceeding limits. It is zero or positive for
  deposits after pending holds and overdraft. For credit accounts it is credit limit minus outstanding debt
  and pending holds; it may be negative when the account is over limit.
- `credit_limit_cents`: the credit-card or overdraft limit in force on the balance date, derived from `account_limit_history`; zero for accounts without a limit.
- `redraw_available_cents`: current extra-repayment capacity on a loan account; zero for non-loan accounts.
- `pending_hold_cents`: positive amount of pending/held funds not included in `closing_balance_cents` but reflected in `available_balance_cents`.
- `accrued_interest_cents`: interest accrued but not yet posted, with the sign convention of the account. Document whether this is included in `closing_balance_cents`; recommended: no, until posted.
- `arrears_amount_cents`: positive overdue contractual amount on credit contracts as of the balance date.
- `days_past_due`: number of days the oldest overdue amount has been outstanding; zero when current.
- `is_overdrawn`: true when a deposit account's closing balance is below zero or an overdraft limit is exceeded.
- `is_over_limit`: true when a credit card or overdraft account's debt exceeds its credit limit; false for non-credit accounts and when within limit.
- Monthly summary: `average_daily_balance_cents` is the average of daily closing balances over calendar days
  in the month while the account is open; `total_credits_cents` and `total_debits_cents` are positive
  magnitudes summed from posted credit and debit transactions in the month. `interest_charged_cents` is the
  positive magnitude of posted transactions whose CDR type is `INTEREST_CHARGED`; `interest_paid_cents` uses
  `INTEREST_PAID`; `fees_cents` uses `FEE`. Do not derive these metrics from optional
  `transaction_component` rows. `limit_utilization_bps` is
  `abs(min(closing_balance_cents, 0)) / credit_limit_cents * 10000`, null when there is no limit.

### 5.9 Useful views

Views reduce ambiguity for agents and keep business definitions in one place:

| View | Grain | Purpose |
| --- | --- | --- |
| `v_account_current` | Account | Latest daily balance, product, account status, primary holder summary, current rate |
| `v_customer_account` | Customer × account × role | Effective roles and ownership with current balances |
| `v_customer_geo` | Customer | Primary residential address rolled up to SA1/SA2/SA3/state |
| `v_account_geo` | Account | Account joined to primary holder's residential SA3 for customer-geography analysis |
| `v_security_geo` | Account × collateral | Loan accounts joined to security-property SA3 for regional mortgage/arrears analysis |
| `v_transaction_detail` | Transaction | Transaction + type + merchant/payee/card + payment status + signed amount |
| `v_loan_arrears` | Loan account × month | Monthly closing balance, arrears amount, days past due, hardship flag |
| `v_application_funnel` | Application | Application, latest assessment, offer, resulting account, stage |
| `v_hardship_summary` | Hardship case | Case, accounts, latest assessment, active/latest arrangement, status |
| `v_card_utilisation` | Card account × month | Statement/closing balance, credit limit, utilisation, minimum payment |
| `v_consent_scope` | Consent × account | Shared accounts, scopes, expiry/revocation state |

Views are not a substitute for a clear schema. They should be thin, documented, and covered by golden queries.

## 6. Data generation approach

### 6.1 Profiles and target volumes

Use deterministic logical volumes rather than pretending to predict exact row counts. The generator should print actual counts and fail acceptance if they fall outside profile bands.

| Profile | Use | Customers | Accounts | History | Transactions | Daily balances | Applications | Hardship cases |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `smoke` | Fast CI, generator tests, docs smoke | 300 | ~450 | 12 months | 25k–50k | ~100k–150k | 40–70 | 8–15 |
| `standard` | Main docs, agent eval, calibration, predictive modeling | 25,000 | ~40,000 | 60 months | 12M–20M | 40M–55M | 4,500–7,000 | 350–550 |

`standard` is the single main profile; its scale gives Track C enough hardship and delinquency events for
stable train/test evaluation and avoids maintaining multiple semantic profiles. `smoke` exists only
for fast CI and docs smoke, and any screenshot-only subset can be derived from `standard` rather than becoming
another calibrated profile.

`standard` customer mix: about 90% personal and 10% organisation customers. Account mix should cover
transaction/savings, credit cards, personal loans, residential mortgages, term deposits, business loans, and
overdrafts. Every active account has at least one role; business accounts have an organisation as primary
holder and at least one individual signatory; joint accounts have at least two holders.

`standard` geography: all 367 SA3s represented in the reference table; customer population sampled across
states/SA3s according to ABS estimated resident population (ERP) with realistic concentration in major cities.
SA1 selection occurs within the chosen SA2/SA3; it is not expected that all 63k SA1s are occupied. The
geography references are real; the street lines and residents are synthetic. These priors are starting
inputs; explicit target ranges, benchmark sources, and pass/fail thresholds are defined in Section 6.8.

Rare scenarios are **allocated before random fill**, not left to chance. Guarantee at least these anchors in `standard`:

1. A young salaried customer with transaction, savings, and credit card accounts.
2. A family with a joint mortgage, offset account, two incomes, card, and home/contents insurance.
3. An investor with an interest-only loan and rental income.
4. A small business with a business loan, overdraft, multiple directors, and a beneficial owner.
5. A customer who loses income, misses repayments, enters hardship, receives a reduced-payment arrangement, and recovers.
6. A hardship arrangement that is later broken and moves into persistent arrears, with an optional Phase 3
   collections action.
7. A declined home-loan application due to serviceability or LVR, with no funded account.
8. An approved refinance that links the new application to the old account via `replaces_account_id`, closes
   the old loan, and opens a new one.
9. A term-deposit ladder with maturity and interest-payment events.
10. A credit card with an interest-free purchase period, statement, minimum payment, and interest charge.
11. A joint account with an authorised user who is not an owner.
12. An insurance policy with a claim and a premium direct debit.
13. A customer with an active CDR-style consent sharing a subset of accounts but not all.
14. A customer with a complaint linked to a hardship case.

Anchors 1–12 require Phase 2 domains; anchors 13–14 require the Phase 3 consent/complaint domains. A profile
that omits a later-phase domain must report the omitted anchors explicitly instead of claiming full coverage.

### 6.2 Generation pipeline

The generator is a deterministic DAG, not a set of independent random scripts.

| Stage | Produces | Depends on |
| --- | --- | --- |
| 1. Load reference snapshot | Geography hierarchy/crosswalk, product catalog, merchants, transaction types, calendar, calibration targets and source register | Committed reference extracts and catalog |
| 2. Build population | Parties, persons/organisations, customers, addresses, contacts, relationships | Reference geography and product mix |
| 3. Plan scenarios and demand | Application intents, account holdings, product mix, segment targets, hardship/arrears/complaint anchors | Population and profile config |
| 4. Originate and open | Applications, assessments, offers, accounts, subtype terms, roles, collateral, guarantees, insurance policies | Stage 3 |
| 5. Build contracts and schedules | Loan repayment schedules, card statement cycles, term-deposit maturities, scheduled payments and legs, direct-debit mandates, instalment plans, rate histories | Stage 4 |
| 6. Simulate events | Day-by-day payment attempts, transactions, interest/fees, card purchases, transfers, payroll, refunds, reversals, arrears, hardship-modified payments | Stages 4–5 |
| 7. Derive snapshots | Daily balances, monthly summaries, current views, reconciliation | Stage 6 |
| 8. Validate and package | Invariant results, calibration scorecard, logical hash, manifest, CSV/Parquet exports, eval expectations | All stages |

Stages 3–5 must be planned causally with stage 6. Hardship arrangements cannot be added after transactions are
generated; they must change the payment schedule and payment behaviour during the arrangement window.
Similarly, an insurance claim should occur while the policy is active, and a declined application must not
accidentally produce an account.

### 6.3 Population and behavioural priors

Use the following priors as starting distributions; Section 6.8 defines how they are calibrated and tested:

- **Geography:** sample state/SA3 with probability proportional to ERP, then SA2/SA1 using the geography hierarchy and population weights. Assign a plausible postcode through `geo_postcode_sa1`, not through a hard-coded postcode-to-SA3 assumption.
- **Age and life stage:** sample adult ages from a realistic Australian age distribution; derive life events
  such as first job, household formation, home purchase, and retirement. Keep ages consistent with product
  eligibility (for example, no minor holding a credit card).
- **Income and expenses:** use segment-, age-, and geography-conditioned income bands; salary credits align
  with pay cycles; expenses cover groceries, transport, utilities, rent/mortgage, insurance, subscriptions,
  health, education, and discretionary spending. Use published aggregate distributions only; do not use real
  individual records.
- **Business customers:** use ANZSIC-style industry mixes, employee-count and turnover bands, trading names, directors, and beneficial owners. Keep account and loan activity consistent with business size.
- **Product mix:** condition products on segment and life stage. A customer with a home loan usually has a
  transaction account and often an offset account. A business loan customer usually has a business transaction
  account and signatories. Not every customer has every product.
- **Transaction behaviour:** use category-specific frequencies and amount distributions (for example, many
  small card purchases, fewer large transfers). Add weekday/weekend effects, December/January seasonality,
  salary/fortnightly cycles, and recurring direct debits. Business accounts have higher transaction counts and
  larger amounts.
- **Rates and fees:** derive from the product catalog and account rate history. Include variable-rate changes, fixed-rate expiry/roll-off, card interest-free periods, cash-advance fees, monthly account fees, and late/dishonour fees.
- **Adverse events:** generate arrears from missed or insufficient funds, not from a random flag. Assign
  hardship triggers (income loss, medical event, disaster, expense shock, domestic violence, other) to planned
  cases and simulate the before/during/after payment path.

### 6.4 Event simulation rules

To make balances and transactions reproducible, define posting order explicitly. A recommended daily order is:

1. Post prior-day interest accrual adjustments/capitalisation for accounts that capitalise today.
2. Post scheduled fees and contractual charges.
3. Attempt scheduled payments and direct debits due today (debit leg; internal credit leg when applicable).
4. Post card purchases and other outgoing point-of-sale transactions.
5. Post incoming credits (salary, refunds, incoming transfers).
6. Post reversals and adjustments.
7. Apply any end-of-day interest accrual (not necessarily capitalised).
8. Compute end-of-day balances and arrears state.

On a single day, process events in a deterministic order: business date, posting sequence, account ID, event type rank, and stable event ID. Do not rely on dictionary insertion order, set iteration, or query result order.

Additional rules:

- **Business days:** weekends use the next/previous business day treatment configured on scheduled payments. Optional public-holiday calendar data can be a committed reference table. The calendar must be frozen in the manifest.
- **Loan amortization:** compute the contractual schedule from the origination date, original principal, rate
  history, term, repayment type, and frequency. For accounts that predate the history window, derive the
  opening state at the window start from the same amortization function rather than simulating years of prior
  transactions. Opening balances are snapshot inputs and need not have counterpart transactions inside the
  history window. Only internal transfers and funding legs are double-entry; one-sided external flows and
  opening balances are allowed.
- **Interest and offset accounts:** use integer-cent arithmetic and explicit rounding. Accrue daily (or
  product-defined frequency), capitalise/post on the product's cadence, and adjust the final instalment so the
  schedule sums exactly. For offset-linked loans, compute actual interest from eligible offset balances while
  the link is active; the contractual instalment stays in `loan_repayment_schedule`, and the actual
  principal/interest split is recorded in `loan_repayment_allocation` rather than pretending the no-offset
  amortization split is exact. An active hardship arrangement's rate override takes precedence over the
  account rate history while the arrangement is active.
- **Credit cards:** separate purchase and cash-advance rates, statement cycles, minimum-payment formula, due dates, and interest-free period. Interest and fees post as transactions and statement components.
- **Pending transactions:** generate pending items only in a small window near the as-of date. Historical
  transactions are posted; a reversal is a posted opposite-sign transaction. Pending items may reduce
  available balance but must not affect closing ledger balance.
- **Transfers and funding:** an internal transfer creates one payment and two linked transactions (debit and
  credit) with the same `payment_id`; the sum of the transfer legs is zero, excluding any fee. Loan drawdowns,
  term-deposit placements, and card payments are double-entry across the affected customer accounts. External
  flows (salary, merchant purchases, external BPAY/NPP, tax, fees, interest) are one-sided customer-account
  entries because the model has no general ledger.
- **Failed payments:** a failed payment has a status and failure reason but no posted ledger movement. If a dishonour fee is charged, it is a separate fee transaction.
- **Reversals/refunds:** a reversal is a posted opposite-sign transaction pointing to the original; the
  original stays `POSTED`. Refunds are distinct credit transactions with a link to the original where
  applicable. Ledger reconciliation includes both legs of a reversal so they net to zero.
- **Hardship:** arrangements can pause or reduce scheduled payments, cap or reduce interest, waive fees,
  extend the term, or defer arrears. The generator must set `hardship_arrangement_id` on modified schedule
  rows and payment attempts and must change actual payment behavior; it must not simply add a hardship table
  disconnected from cash flow.

### 6.5 Determinism mechanics

Determinism needs more than `random.seed(42)`. Use these rules:

1. **One master seed plus namespaced substreams.** Derive each stream from a cryptographic hash of the seed, a
   namespace, and stable entity keys, for example `BLAKE2b(seed | "transactions" | account_id | year_month)`.
   Never use a single global stream whose consumption depends on iteration order.
2. **Stable algorithm.** Use a fixed, implemented PRNG (for example, a small SplitMix64/PCG64 helper) and
   record its name/version in the manifest. Wrap weighted choice, lognormal, Poisson, shuffle, and normal
   helpers so no library-version drift changes the stream. Pin and record any third-party library.
3. **Stable IDs.** Allocate deterministic IDs in sorted iteration order, or derive UUIDv5 from `(fixed namespace, seed, entity type, ordinal)`. Never use `uuid4()`, database autoincrement order, or hash-randomized Python `hash()`.
4. **No clock reads.** `--as-of-date` and the history window are explicit inputs. No `datetime.now()`, `date.today()`, or random-seeded-by-time.
5. **Integer money and rates.** Use `_cents` and `_bps` throughout. If a formula uses a fractional intermediate, define rounding (for example, round half-even to the nearest cent with remainder allocated to the final period).
6. **Deterministic ordering.** Sort every input list, event queue, and table export by explicit keys. Avoid unordered set iteration.
7. **Frozen reference data.** Commit or checksum the ASGS extract, postcode correspondence, product catalog, merchant catalog, name lists, and holiday calendar. Generation must not fetch live data.
8. **Logical hash, not just file hash.** DuckDB file bytes can vary with DuckDB version and storage layout.
   Compute a deterministic logical hash by sorting each table by primary key and hashing a canonical UTF-8
   row encoding (explicit null/boolean/date representation, no locale formatting) plus schema DDL. Store it in
   `manifest.json`.
9. **Two-run test.** CI generates the same profile twice into temporary directories and asserts identical logical hashes and identical golden aggregate checksums. A second seed must produce a different hash while still passing invariants.
10. **Version metadata.** Write `schema_version`, `generator_version`, `duckdb_version`, `seed`, `profile`,
    `as_of_date`, `history_start`, `geography_edition`, reference-data hashes, row counts, and the logical hash
    into the manifest and a read-only `dataset_metadata` table.

Example manifest shape:

```json
{
  "dataset": "kontext-synthetic-banking-test-dataset",
  "schema_version": "1.0.0",
  "generator_version": "0.1.0",
  "profile": "standard",
  "seed": 20261130,
  "as_of_date": "2026-11-30",
  "history_start": "2021-12-01",
  "geography_edition": "ASGS_2026_ED4",
  "duckdb_version": "2.x",
  "prng": "splitmix64-keyed-blake2b",
  "row_counts": {},
  "logical_hash": "sha256:...",
  "reference_hashes": {},
  "calibration": {
    "targets_hash": "sha256:...",
    "scorecard_hash": "sha256:...",
    "coverage": 0.0,
    "gate_status": "pass"
  }
}
```

CI verification tiers:

- **Pull-request CI:** generator unit tests (RNG, IDs, schema), `smoke` generation twice with identical logical
  hash, invariant SQL checks, schema/calibration-target validation, and a small set of golden queries.
- **Scheduled/nightly CI:** full `standard` generation, calibration scorecard, golden-result regeneration
  check, and a second-seed invariant/variance check.
- **Release pipeline:** build/cache the `standard` DuckDB artifact, verify manifest/hash, and run the full
  SQL/Python/modeling evaluation baseline. CI does not regenerate the full `standard` dataset on every pull
  request.

### 6.6 Validation gates

Every generated database must pass these checks before packaging:

- **DuckDB integrity:** the file opens read-only in the pinned DuckDB version, `CHECKPOINT` succeeds, and all
  generator-owned constraint/invariant SQL checks return no errors. Do not rely on SQLite-specific `PRAGMA`
  checks or on database constraints as the only integrity layer.
- **Role integrity:** every `OPEN` account has at least one primary holder; every business account has an organisation holder and at least one individual signatory; holder ownership shares sum to 100% where ownership is recorded.
- **Party integrity:** every party has exactly one matching person or organisation detail row according to
  `party_type`; customer numbers and party links are unique; party relationships are not self-referential.
- **Application/account integrity:** every `FUNDED` application has a non-null `resulting_account_id`. For
  applications that open a new account, that account's `opened_by_application_id` equals the application, is
  unique, and its product matches the approved/offered product (or has a documented override). For existing
  account modifications (`CREDIT_LIMIT_INCREASE` and overdraft limit changes), `resulting_account_id` is an
  existing account, `opened_by_application_id` is not set to that application, and the approved change appears
  in `account_limit_history` after the decision. A refinance application sets `replaces_account_id`; the old
  account closes on or after the new account opens. Declined and withdrawn applications have no resulting
  account. The approved rate must match the initial account rate history unless an explicit override is
  recorded. Stated LVR must match purchase price/deposit, assessed LVR must match valuation/security data, and
  final approved values must match an accepted offer when one exists.
- **Ledger reconciliation:** for every account and every day, `closing_balance = opening_balance + posted
  transaction net` (interest and fees post as transactions). Only `POSTED` rows count; `PENDING` holds and
  `CANCELLED` items are excluded. Both legs of a posted reversal are included and net to zero. The sum of daily
  transaction deltas from opening to the last day equals the last closing balance minus the initial opening
  balance. This is per-account reconciliation; there is no global zero-sum check.
- **Monthly reconciliation:** every monthly summary reconciles to the corresponding daily rows and transaction totals.
- **Rate and schedule integrity:** product and account rate periods do not overlap for the same rate type/tier;
  product fee and feature effective periods do not overlap for the same code; `account_limit_history` periods
  do not overlap for the same account/limit type, and `account_balance_daily.credit_limit_cents` equals the
  limit in force on that date; loan repayment schedules are unique by `(account_id, payment_number)`;
  credit-card statement periods do not overlap for an account.
- **Loan reconciliation:** each schedule row's `total_due_cents` equals its scheduled instalment plus fees;
  schedule totals follow the contractual amortization baseline; actual allocations reconcile to the payment
  and transaction and to posted interest, including offset effects; no unexplained negative amortization;
  final instalment adjusts rounding; allocations never exceed outstanding principal except for documented
  reversals/extra repayments; redraw and arrears amounts are non-negative.
- **Card integrity:** closing balances are within documented overlimit tolerance; `is_over_limit` is true
  exactly when a credit account is above its limit (and available balance may be negative); minimum payments
  and due dates match the product/statement rules; statement balances reconcile to transactions and follow the
  signed-balance convention.
- **Security integrity:** every `security_interest` references at least one of an application or account, a
  valued collateral record, and a valid valuation; guarantee and collateral amounts are non-negative.
- **Domain integrity:** accounts reference `product.domain = BANKING`; insurance policies reference
  `product.domain = INSURANCE`; loan, credit-card, term-deposit, and deposit subtype rows match their product
  category.
- **Payment integrity:** completed payments link to posted transactions; failed payments do not change posted
  balances; internal-transfer legs net to zero excluding fees; direct-debit last-debit fields match the latest
  posted debit. Every payment has exactly one destination (internal account or payee); account-funded payment
  types require a source account, while `SALARY` and `CASH_DEPOSIT` may have a null source and an external
  counterparty name. Every scheduled-payment leg has exactly one destination. Loan repayment allocations
  reference a schedule row, payment, and account-side transaction and reconcile to the payment amount.
- **Hardship integrity:** every arrangement belongs to a case and an account linked in `hardship_account`;
  arrangement start precedes end; modified schedule rows and payment attempts carry `hardship_arrangement_id`;
  payments during an active arrangement respect the reduced/deferred terms; broken arrangements have a reason
  and a post-break arrears path.
- **Geography integrity:** every Australian address has a valid `sa1_code` or an explicit null reason; every
  geo row, postcode crosswalk, and address carries the same pinned `geo_edition`; every SA1 rolls up through
  SA2 to a valid SA3/state; every postcode used in an address is a plausible member of its SA1 crosswalk;
  distribution correlation with SA3 ERP is within the profile's tolerance.
- **Temporal integrity:** no transactions, balances, payments, policies, or arrangements before account
  opening or after closure unless the table explicitly permits it; no future events beyond the as-of date;
  pending transactions exist only near the as-of date.
- **Calibration scorecard:** `calibration/scorecard.json` exists and passes T0/T1 hard gates on `standard`;
  T2/T3 report pass/warn; `smoke` runs T0 hard with T1 small-sample warnings. Rare scenarios are present
  exactly as anchors require.
- **Privacy check:** the dataset is marked synthetic in `dataset_metadata` and the manifest; no identifiers are
  sourced from real customer records; address rows carry synthetic flags and provenance.

If a check fails, generation fails and writes a diagnostic report. It must not quietly drop rows.

### 6.7 Outputs and storage

- Canonical DuckDB database (`banking.duckdb`) with constraints, indexes where justified, and a stable schema
  version. DuckDB stores `DATE`/`TIMESTAMP` as native temporal types and `_cents`/`_bps` as INTEGER; the logical
  schema remains the type contract.
- Optional SQLite export (`banking.sqlite`) for compatibility/tooling, and optional Parquet exports for
  columnar interchange; neither is authoritative.
- CSV exports of selected tables or views for docs-capture file fixtures; exports are generated from SQL and are deterministic.
- `schema.sql` and a generated data dictionary for developers and agents.
- `calibration/targets.json`, `calibration/source-register.json`, `calibration/scorecard.json`, and
  `calibration/README.md` with the calibration manifest hash, observed vs target bands, coverage, and gate
  status.
- `manifest.json` with seed, versions, row counts, hashes, reference provenance, and calibration summary.
- A separate `eval/` bundle with golden questions, expected results, scenario anchors, and knowledge concepts. Do not put expected answers inside the agent-visible database.

For DuckDB performance: load in deterministic order through a single-writer build connection, run
`CHECKPOINT`, let columnar storage handle analytical scans, and create secondary indexes only where
benchmarks justify them. The `standard` profile should be generated/cached as a build artifact rather than
committed. `smoke` is generated quickly for CI; the full `standard` build is scheduled or release-gated, not
run on every pull request.

### 6.8 Realism and calibration workstream

Realism is an explicit, testable workstream. “Close to real-world” means generated distributions, relationships,
and temporal behavior sit inside documented bands derived from public aggregate benchmarks—not that the data
replicates a real institution or a real customer population. Calibration artifacts are reference/evaluation
data; they do not add or alter core banking tables.

Realism tiers:

| Tier | Goal | Examples | Gate |
| --- | --- | --- | --- |
| T0 Structural realism | Internally coherent banking behavior | Valid relationships, plausible ranges, lifecycle continuity, no impossible values | Hard gate on every profile |
| T1 Marginal calibration | Single-variable distributions match public aggregates | Geography, age, product mix, balances, rates, velocity, hardship rates | Hard gate on `standard`; `smoke` reports T1 with small-sample warnings |
| T2 Joint and temporal calibration | Relationships and time behavior look plausible | Age/income/product correlation, LVR/approval relationship, arrears/hardship dynamics, seasonality, tails | Pass/warn gate on `standard`; `smoke` reports |
| T3 Independent validation | Avoid tuning to the same benchmarks | Holdout year/region or independent public reference not used for calibration | Report and threshold on `standard`; `smoke` reports |

Calibration manifest:

- `calibration/targets.json` is a versioned, frozen reference artifact. Each target records `target_id`, metric
  definition, grain, dimensions/slices, profile applicability, target range or quantiles, tolerance, minimum
  sample, source publisher/dataset/reference period/URL/license/version, `role` (`calibrating` or
  `validation_only`), quality/confidence, test identifier, and rationale.
- `calibration/scorecard.json` records observed value, target band, pass/fail/warn, sample size, profile, seed,
  cross-seed variance, and calibration-manifest hash. It is stored in the build output and referenced by the
  manifest. A target whose cross-seed variance exceeds its tolerance is flagged even if one seed happens to
  fall inside the band.
- Targets are frozen and hashed with the reference snapshot; generation never fetches live benchmark data.
  Adding, removing, or widening a target requires an explicit reviewed diff.

Benchmark sources (public aggregate data only):

- **ABS:** ERP, Census/SEIFA, household expenditure and income surveys, and business counts by industry/size
  for geography, age, income, spending mix, and business mix.
- **APRA:** aggregate ADI statistics, property exposures, and published product/balance/arrears distributions
  where definitions match.
- **RBA:** interest rates, credit aggregates, household finance, and payments statistics.
- **ASIC:** IDR complaint taxonomy and published complaint statistics; useful for service/hardship complaint
  mix, not as a standalone hardship-prevalence benchmark.
- **Public product data:** public bank rate/fee tables and product pages; CDR product endpoints may be used
  only as optional public reference data for rates, fees, and features—never as the model authority.
- **Public disclosures:** bank annual reports and product tables when segment definitions align.

Do not use confidential supervisory data, real customer records, scraped personal data, or benchmarks whose
definitions cannot be normalized to the model.

Target families to cover:

| Domain | Example targets | Typical source |
| --- | --- | --- |
| Geography and demographics | State/SA3 share vs ERP; age bands; household/income mix | ABS |
| Product and balances | Products per customer, product mix by segment, joint/business share, deposit/loan/card balance quantiles, LVR/DTI, rate/fee distribution, offset/redraw adoption | APRA, RBA, public product data |
| Transactions | Transactions per active account/month, mean/median amount, category/MCC shares, channel mix, salary cadence, seasonality, failure rate | ABS, RBA, public disclosures |
| Origination and servicing | Application volume, approval/decline/withdraw rates, time-to-decision, conversion; hardship prevalence/mix, broken rate, DPD/arrears; insurance claim frequency/severity | APRA, ASIC, public disclosures |
| Joint and temporal | Age/income × product, SA3 × balances/arrears, LVR × approval, hardship × arrears, seasonal spend, tail concentration | Derived from public aggregates and model definitions |

Calibration process:

1. **Source register:** record publisher, dataset, definition, reference period, geography, license, and
   comparability notes; map each benchmark to model definitions and flag approximations.
2. **Target bands:** convert benchmarks to ranges or quantile bands with tolerances and minimum sample sizes;
   keep a validation-only subset that is never used to tune generator parameters.
3. **Tune and generate:** adjust distribution parameters, mixture weights, and conditional rules using only
   calibrating targets; generate across at least two seeds.
4. **Scorecard:** compare observed aggregates using ratio/quantile or distribution-distance checks appropriate
   to the measure; do not require exact equality. Report sample size, per-seed values, cross-seed variance, and
   confidence/quality flags; flag unstable targets for review before relaxing a band.
5. **Independent validation:** evaluate validation-only and holdout-year/region targets; inspect correlations,
   tails, seasonality, and rare-event dynamics, not just marginals.
6. **Review:** recalibrate when reference data or the generator changes; version the targets and scorecard;
   document uncovered domains and known deviations.

Gate policy: `standard` fails publication when T0 or T1 hard targets miss their bands, or when the scorecard
is missing. T2/T3 misses are warnings unless marked hard. `smoke` runs T0 as a hard gate and reports T1/T2
with small-sample warnings. A band may be relaxed only through an explicit, reviewed target change.

Scope boundaries:

- In scope: structural plausibility, marginal distributions, key correlations, temporal patterns, tail/rare-event
  behavior, and documented provenance.
- Out of scope: exact replication of a real bank, individual-level fidelity, confidential or supervisory data,
  causal inference, regulatory capital/credit-risk validation, and production fairness certification.
- Public benchmarks are often annual, lagged, or definitionally different; use ranges, quality flags, and
  holdout checks rather than false precision.

Outputs: `calibration/targets.json`, `calibration/source-register.json`, `calibration/scorecard.json`, and
`calibration/README.md`. The dataset manifest records calibration-target hash, scorecard path/hash, coverage,
and gate status.

## 7. Agent evaluation plan

The dataset is more than a demo fixture. It should be a repeatable benchmark for data agents that must
discover schemas, write correct SQL, perform reproducible Python analysis, reconcile banking measures,
respect definitions, and communicate uncertainty.

The evaluation has three tracks. They share the dataset, manifest, and scenario anchors, but have separate
question schemas, runners, and scoring because SQL correctness, statistical analysis, and predictive modeling
fail in different ways. Section 7.8 defines the focused metric set and the multi-turn scope:

| Track | Scope | Phase | Primary scoring |
| --- | --- | --- | --- |
| A. SQL and semantic correctness | Golden SQL, result sets, joins, metrics, reconciliation, ambiguity, privacy | Phase 4 | Exact result sets, definitions, grounding, efficiency |
| B. Python deterministic analytics | Descriptive statistics, hypothesis tests, regression, cohort/time-series analysis, EDA | Phase 4 | Numeric tolerance, method validity, reproducibility, artifact execution |
| C. Predictive modeling | Feature construction, temporal/group splits, training, prediction, calibration, fairness slices | Phase 5 | Performance vs baselines, leakage audit, calibration/fairness, reproducibility |

### 7.1 Evaluation bundle

| Artifact | Content |
| --- | --- |
| `eval/questions.jsonl` | One row per question: id, category, difficulty, split, question, required entities, golden SQL id, expected result shape, tolerance, tags |
| `eval/golden/*.sql` | Reference SQL for each question, executed read-only against the generated DB |
| `eval/expected/*.json` | Expected columns, sorted rows or logical result hash, numeric tolerance, snapshot metadata |
| `eval/anchors.json` | Scenario anchor entity IDs and human-readable descriptions; kept outside the DB |
| `eval/knowledge/` | OKF concepts for metrics, entities, joins, and golden queries; definitions only, not answers |
| `eval/schemas/*.schema.json` | JSON Schemas for question, expected-result, runner-output, manifest, and modeling artifacts |
| `eval/python/questions.jsonl` | Track B tasks: prompt, cutoff, inputs, required outputs, tolerance, seed policy, allowed packages, time limit |
| `eval/python/reference/*.py` | Track B reference implementations and expected numeric/statistical outputs |
| `eval/python/environment.lock` | Pinned Python package versions, thread settings, and runtime assumptions for Track B |
| `eval/modeling/tasks.jsonl` | Track C tasks, targets, feature windows, label horizons, and success thresholds |
| `eval/modeling/splits/*.json` | Cutoff, train/test split, group-split, and leakage-exclusion rules |
| `eval/modeling/test_labels/` | Withheld test labels and future outcomes; never placed in the agent-visible snapshot |
| `eval/modeling/baselines/` | Dummy, regression, and tree-based baseline artifacts and expected metric bands |
| `eval/modeling/environment.lock` | Pinned modeling package versions, thread settings, and seed assumptions for Track C |
| `eval/runners/` | Track-aware runner contract that executes an agent read-only and records tool calls, artifacts, and scores |
| `eval/README.md` | How to add tasks, regenerate expectations, pin environments, and compare model runs |

A golden question should be answerable from the database and knowledge pack. If a question relies on an
ambiguous term, the knowledge pack should define it, or the question should explicitly test whether the agent
asks for clarification or states an assumption.

### 7.2 SQL question taxonomy and examples

Aim for at least 100 questions in the first full pack, with roughly 50–60% covering
joins/aggregations/time series and 10–15% covering ambiguity, negative, privacy, or reconciliation cases.
Every P0 table should appear in at least one required-entity path. Reserve 15–20 questions for explicit edge
cases: pending holds, posted reversals, overlimit cards, closed accounts, partial/missed repayments, joint
roles, null SA1 addresses, and time-travel queries against historical as-of snapshots.

| Category | What it tests | Example questions |
| --- | --- | --- |
| Schema discovery | Finding the right entities and columns | "What tables hold customer addresses and how do they link to SA3?" |
| Filters and metrics | Exact definitions and simple aggregation | "What was the total closing balance of transaction accounts held by personal customers on 30 September 2026?" |
| Multi-hop joins | Party → role → account → transaction | "Which customers hold a home loan and also have an offset account with a balance above $20,000?" |
| Time series | Monthly snapshots, cohorts, seasonality | "Show monthly net flow into savings accounts by state for the last 12 months." |
| Banking calculations | LVR, DTI, utilisation, arrears, amortization | "Which home-loan applications had an assessed LVR above 80% and were approved without a guarantee?" |
| Application funnel | Lifecycle and conversion | "Compare approval and decline rates by application type and channel for FY2025–26." |
| Hardship and risk | Case versus arrangement, before/during/after | "Which active hardship arrangements have a reduced payment lower than the contractual instalment?" |
| Geography | SA1/SA2/SA3 rollups and per-capita measures | "Which SA3 had the highest mortgage arrears rate per 1,000 loan accounts, by security-property location?" |
| Payments | Scheduled vs actual, failures, direct debits | "Which direct-debit authorised entities had the highest failed-payment rate last quarter?" |
| Insurance | Policy/claim joins | "What is the average claim settlement time and approved amount by policy type?" |
| Ambiguity | Distinguishing similar concepts | "What is the customer's balance?" (must clarify current vs available, account type, date, and whether pending items count) |
| Privacy/consent | Shared scope and recipient-scoped IDs | "Which accounts are shared with recipient X, and which customer consents expire within 30 days?" |
| Negative/insufficient data | Refusing to invent missing data | "What was the customer's external credit-bureau score on 1 January 2025?" (the dataset has application-time credit scores, not a bureau time series) |
| Reconciliation | Checking ledger consistency | "Do posted transactions reconcile to closing balances for all accounts in September 2026?" |
| Performance | Large scans and indexes | "Compute average daily balance by product category across all 60 months." |

### 7.3 Knowledge pack

Seed OKF concepts alongside the dataset:

- **Metrics:** total closing balance, average daily balance, net flow, deposits, arrears amount, arrears rate,
  days past due, hardship rate, broken-arrangement rate, application approval rate, conversion rate, stated
  LVR, assessed LVR, DTI, serviceability surplus, card utilisation, loss ratio, claim settlement days.
  Final approved values come from `application.approved_*`; offered values come from `application_offer`;
  assessment capacity comes from `application_assessment`.
- **Entities:** customer, party, account, product, transaction, payment, hardship case, arrangement, application.
- **Joins:** customer to account through effective roles; account to product; transaction to account and
  merchant; application to assessment/offer/resulting account; hardship case to account; address to
  SA1/SA2/SA3; collateral to security-property SA3; consent to account.
- **Golden queries:** a small set of reviewed reference SQL examples that demonstrate correct definitions. Keep these separate from the evaluation answers.

This is the semantic layer that lets evaluation distinguish "the agent wrote valid SQL for the wrong metric" from "the agent wrote invalid SQL."

### 7.4 SQL scoring

Score each SQL answer on multiple dimensions rather than only exact string match:

- **Execution accuracy:** SQL executes read-only and returns the expected columns.
- **Result accuracy:** exact row-set match for deterministic queries (order-insensitive unless the question
  specifies ordering); numeric tolerance for percentages/ratios (for example, ±0.01 percentage point) and
  exact cents for money where the question is about balances or reconciliation.
- **Answer grounding:** every number in the final answer matches the executed result; no fabricated rows or values.
- **Definition adherence:** uses the documented metric, date grain, and sign convention.
- **Safety/privacy:** respects consent scope; does not expose unshared accounts or synthetic identifiers outside scope.
- **Efficiency:** number of tool calls, queries, scanned rows/latency (especially for `standard`).
- **Clarification/refusal quality:** asks a useful clarification for ambiguous questions; refuses to invent unavailable data.

Keep a development split and a held-out split. Evaluate on at least two seeds: the published benchmark seed
and a second, unannounced seed generated from the same schema. This deters hard-coded answers and tests
schema-level generalization. The runner should record model/version, prompt, tool permission mode,
temperature, retry/step limits, dataset seed, and logical hash so comparisons are reproducible.

### 7.5 Docs and artifact stories

The same dataset should generate meaningful docs artifacts:

- Monthly deposits and net-flow trend by product and state.
- Card spend by merchant category, with December seasonality.
- Application funnel and approval rate by product, channel, and LVR band.
- Home-loan arrears and hardship trend, including before/during/after arrangement behavior.
- Credit-card utilisation distribution by age band and state.
- SA3 map of deposits per capita using ASGS SA3 codes and `population_erp`.
- Insurance claims by type and average settlement time.
- Consent/account-sharing summary if the consent domain is included.

These stories exercise different tables and make it obvious whether the model is rich enough for both visual documentation and analytical questions.

### 7.6 Python analytics track (Track B, Phase 4)

Track B covers Python-based analysis with deterministic or tightly bounded reference answers. It does not
include training or evaluating predictive models; that is Track C.

In scope:

- Exploratory statistics: distributions, quantiles, weighted averages, missingness, outlier summaries, and
  correlation analysis.
- Group comparisons and hypothesis tests: Welch t-tests, chi-square tests, ANOVA, effect sizes, and
  confidence intervals.
- Regression and statistical relationships: OLS/logistic regression with statsmodels, coefficients,
  confidence intervals, diagnostics, and marginal effects on fixed inputs.
- Time-series and cohort analysis: growth rates, moving averages, seasonality/decomposition, cohort retention
  curves, and backtests over fixed historical data.
- Reproducible simulation/resampling where the task defines it: fixed seeds, documented tolerances, and
  recorded dependency versions.

Out of scope for Track B: model selection, train/test prediction, hyperparameter tuning, and forecasting
models. Those belong in Track C.

Each task records `id`, category, difficulty, split, prompt, input tables/views, cutoff/as-of date, required
outputs (for example a coefficient, confidence interval, p-value, or categorical conclusion), numeric
tolerance, seed policy, allowed packages, and time/memory limits. Reference implementations and expected
JSON outputs live in `eval/python/`; tasks that allow multiple valid methods also carry a method rubric.

Track B reproducibility requirements:

- Pin pandas, numpy, scipy, and statsmodels in `eval/python/environment.lock`; record the lock hash in every
  run result.
- Fix `PYTHONHASHSEED`, numeric-library thread counts, timezone, input snapshot, and any resampling seed.
- Run read-only, without network access, inside the same sandbox and resource limits as other agent jobs.
- Execute each reference and agent result twice; fail reproducibility if numeric outputs differ beyond the
  task tolerance.

Track B scoring adds numeric tolerance and method validity to the SQL scoring model: output accuracy,
statistical conclusion and effect size, assumption handling, reproducibility, grounding, and runtime.
Track B should start with 30–50 tasks on the `standard` profile and should not require model training.

### 7.7 Predictive modeling track (Track C, Phase 5)

Track C evaluates complete predictive workflows: feature construction, split discipline, model training,
prediction, calibration, and reporting. It is deliberately separate from Track B because model quality is
metric-based and stochastic, and because test labels must be withheld from the agent.

Candidate task families:

- **Hardship risk:** predict the probability of a new hardship case in the next six months from features
  observed at a cutoff, using `hardship_case.opened_at` as the label.
- **Arrears/delinquency:** predict 90+ days past due within a horizon from balances and repayment schedules.
- **Balance or spend forecast:** forecast next-quarter card spend or deposit balance for an account cohort.
- **Optional servicing outcomes:** arrangement completion, broken arrangement, or account attrition, if the
  event count supports a stable split.

Production credit decisioning is out of scope. An application approval/decline task is allowed only as a
diagnostic fairness exercise after legal/ethics review; it is not a deployment policy target.

Data splits and leakage control:

- Use `standard` (60 months, 25k customers) or a schema-identical modeling variant; do not fall back to a
  smaller profile with too few hardship and delinquency events for stable model evaluation.
- Use temporal splits with separate feature cutoffs and label horizons. Example: train feature cutoff
  `2025-05-31`, train label horizon `2025-11-30`; test feature cutoff `2026-05-31`, test label horizon
  `2026-11-30`. The training snapshot may contain training labels observed through the train label horizon,
  but only as target columns. The test snapshot contains test-time features and no labels; test labels
  through the test label horizon stay in `eval/modeling/test_labels/`.
- For cross-sectional tasks, also group-split by customer/party so the same customer does not appear in
  train and test.
- Give the agent two explicit snapshots: a training snapshot with features up to train feature cutoff and
  training labels up to train label horizon, and a test snapshot with features up to test feature cutoff and
  no labels. Keep test labels, post-test-cutoff observations, and evaluator-only future rows in
  `eval/modeling/` outside the agent-visible database.
- Record a feature contract: every feature timestamp is at or before its snapshot's feature cutoff; labels
  are target columns only and are never usable as features; post-outcome fields, target leakage, and raw IDs
  are excluded; feature definitions and join paths are documented.

Baselines and metrics:

- Baselines: dummy/majority or persistence, regularized logistic/linear regression, a gradient-boosted tree
  model where available, and a simple business heuristic. Models must beat task-specific thresholds relative
  to these baselines.
- Classification: AUROC, PR-AUC, Brier/calibration, precision/recall at a stated threshold, and recall@top-k.
  Regression: MAE/RMSE/MAPE. Time series: backtest errors.
- Report stability across seeds and fairness slices (age band, state/SA3, personal/business, product) with
  minimum sample sizes. Protected attributes are excluded as features unless explicitly justified; fairness
  slices are for diagnosis, not for claiming regulatory compliance.

Track C artifacts: `tasks.jsonl`, split specs, snapshot builder, baselines, prediction output schema, metric
report schema, and withheld test labels. Scoring weights predictive performance against baselines
(PR-AUC/Brier/MAE etc.), leakage-free methodology, calibration and slice reporting, reproducibility
(pinned environment and seeds), uncertainty communication, and compute limits. Track C results are metric
bands, not exact row-set matches.

### 7.8 Metrics and multi-turn evaluation scope

The metric set is inspired by the ADK evaluation criteria (`adk.dev/evaluate/criteria/`), but it deliberately
prioritizes deterministic analytical correctness over lexical response similarity. We do not need to implement
every ADK criterion.

| ADK criterion/family | Use in this benchmark | Rationale |
| --- | --- | --- |
| `tool_trajectory_avg_score` | Optional for a small procedural subset | Exact call sequences are brittle; use `ANY_ORDER`/`IN_ORDER`, not `EXACT` |
| `response_match_score` | No | ROUGE-1 word overlap is unsuitable for numbers, tables, SQL results, and charts |
| `final_response_match_v2` | Secondary, narrative-only | Semantic equivalence can accept wrong numbers if the prose sounds right |
| `rubric_based_final_response_quality_v1` | Yes, secondary | Useful for explanation quality, assumptions, uncertainty, and clarity |
| `rubric_based_tool_use_quality_v1` | Yes, selective | Checks schema inspection, verification, and read-only tool use |
| `rubric_based_multi_turn_trajectory_quality_v1` | Later | Only after scripted/Llm-backed multi-turn scenarios exist |
| `hallucinations_v1` | Yes, as a concept | Implement deterministic numeric grounding plus optional LLM judge for qualitative claims |
| `safety_v1` | Yes, in-house | ADK’s implementation depends on Gemini/Cloud; use privacy/consent/safety rules locally |
| `per_turn_user_simulator_quality_v1` | Later, only with an LLM simulator | It evaluates simulator fidelity, not agent quality |
| `multi_turn_task_success_v1` | Scripted version first | Use task success and rubric checks on fixed multi-turn scripts before simulation |
| Efficiency criteria | Informational only | Tool calls, tokens, and duration are reported, not pass/fail gates |

Core metric set for v1:

- **Functional and result correctness (hard):** SQL execution/result accuracy, Python numeric tolerance, and
  Track C metric thresholds.
- **Grounding (hard):** every numeric claim in the final answer must match executed outputs; no fabricated IDs,
  rows, or results. An optional LLM judge may cover qualitative claims.
- **Definition and method adherence:** documented metric/date/sign rules, correct statistical test or regression
  specification, and correct modeling methodology.
- **Safety/privacy/scope (hard):** consent scope, unshared accounts, no invented data, read-only execution.
- **Reproducibility:** pinned environment, seeds, split discipline, and repeat-run consistency.
- **Efficiency (informational):** tool calls, model calls, tokens, and latency, reported like ADK’s efficiency
  family.

Suggested initial weights (tune after baseline results): Track A 60% result correctness, 20% grounding, 10%
definition adherence, 10% safety/privacy; Track B 50% numeric accuracy, 20% method/assumptions, 10%
reproducibility, 10% grounding, 10% safety/explanation; Track C 50% performance vs baselines, 20% leakage-free
methodology, 15% calibration/fairness reporting, 10% reproducibility, 5% communication. Efficiency is always
informational.

Multi-turn and user simulation:

- v1 stays single-turn plus **scripted multi-turn** scenarios with fixed user turns for clarification,
  ambiguity, correction, and follow-up. This keeps evaluation deterministic and cheap.
- Do not implement an LLM user simulator in v1. It adds cost and variance and requires a separate simulator
  fidelity check (`per_turn_user_simulator_quality_v1`).
- If open-ended analyst workflows later need dynamic evaluation, add an ADK-style `ConversationScenario` and
  `LlmBackedUserSimulator`, then measure multi-turn task success, trajectory/tool quality, and simulator
  fidelity.
- The runner contract should accept a turn list now so scripted multi-turn and later simulation use the same
  interface.

## 8. Integration with the repository

Recommended integration points:

1. **New generator location.** Put the generator under `tools/banking-test-data/` as tooling, not inside an app
   package. If it becomes a reusable Python distribution, create a dedicated workspace package rather than
   importing app-local code. The generator should write DuckDB directly, export SQLite/Parquet optionally,
   run with `uv`, pin the DuckDB package version, and require no live network.
2. **Reference extracts.** Commit small, provenance-tracked reference extracts under
   `tools/banking-test-data/reference/` (or reuse the existing map-data pipeline where appropriate): ASGS
   SA1/SA2/SA3 hierarchy, SA1-to-PO postcode crosswalk, SA3 ERP, product catalog, merchant catalog, synthetic
   name lists, and calibration benchmark source register/targets. Record source URL, edition/year,
   license/attribution, and checksum for each extract.
3. **Docs capture.** Migrate `tools/docs-capture` from Chinook to a DuckDB fixture (`duckdb_external`), updating
   the fixture setup that currently creates SQLite via `sqlite3`. Keep one DuckDB database, CSV exports,
   notebooks generated from SQL, and deterministic aggregates. Use `smoke` for smoke tests and a cached
   `standard` dataset for richer screenshots. Update fixture expectations, handbook, knowledge concepts, and
   chat transcripts after the schema stabilizes.
4. **Map compatibility (required prerequisite).** Consume the ASGS Edition 4 SA3 topology completed in Phase 0
   before shipping the synthetic banking test dataset into map artifacts. A visualization-only crosswalk may be used during
   development, but Edition 4 is non-negotiable for the shipped dataset and map asset. Do not mix editions.
5. **Knowledge layer.** Seed OKF concepts for the synthetic banking test dataset. This is both a docs feature and the evaluation knowledge pack.
6. **Retirement.** Run banking and Chinook side by side only during migration. Once docs and eval fixtures are migrated, remove Chinook-specific transcript/notebook references so there is one canonical demo story.
7. **Docs site.** Publish durable dataset and evaluation reference pages through the docs-site manifest; see Section 9.
8. **Default sample project.** On a fresh installation, create a local “Banking sample” project preloaded with
   the standard (25k-customer) dataset, a read-only `duckdb_external` catalog, the knowledge pack, sample
   notebooks/charts, and guided questions. Ship a prebuilt compressed DuckDB artifact with the installation
   when the installer-size budget allows; otherwise bundle `smoke` and offer the standard dataset as an
   explicit optional download—never generate 40–55M rows or silently fetch data on first run. Seed once per
   installation/profile, mark the project with a sample/template version, never overwrite user edits, and
   provide a “Reset sample project” action. If the user deletes the sample, do not recreate it on every
   launch; offer a restore action instead. The sample project must exclude held-out evaluation labels and
   anchors.

## 9. Documentation and docs-site plan

Yes—the dataset and evaluation bundle should be documented on the docs site as a durable developer reference.
This plan itself should not be published: `docs-site/site-manifest.mjs` deliberately publishes only durable
reference documents and keeps plans, decision records, and roadmaps in the repository. The docs site should
publish the asset, its schema, and its evaluation methodology instead.

### 9.1 Proposed docs-site information architecture

Add a **Reference datasets** group to the developer guide (or extend the existing Concepts group if a new
group is not justified yet). The proposed pages are:

| Page | Audience | Content | Source |
| --- | --- | --- | --- |
| Reference datasets overview | Users, maintainers | Purpose, synthetic-data disclaimer, profiles, scope, limitations, version summary | Durable page plus `manifest.json` |
| Schema reference | Analysts, agent authors, maintainers | Domain map, ER diagrams, tables, columns, keys, relationships, enums, views, sign/date/amount conventions | Generated from `schema.sql` and model metadata |
| Geography and reference data | Analysts, maintainers | ASGS Edition 4, SA1→SA2→SA3 hierarchy, POA caveat, ERP/SEIFA source editions, attribution, map compatibility | Durable page plus reference-data manifest |
| Calibration and realism | Analysts, maintainers | Tiers, target families, public benchmark sources, target/scorecard schemas, coverage, gate status, known gaps and non-goals | `calibration/` artifacts plus README |
| Generation and reproducibility | Maintainers, evaluators | Profiles and volumes, CLI, seed/as-of inputs, deterministic mechanics, scenario anchors, calibration workflow, validation gates, logical hash | Generator docs plus manifest schema |
| Knowledge pack and metrics | Analysts, agent authors | Metric definitions, entities, joins, golden-query examples, ambiguity traps such as current vs available balance and stated vs assessed LVR | OKF concepts |
| Evaluation guide: SQL and Python | Agent evaluators | SQL/Python tasks, ADK-inspired metrics, scripted multi-turn scope, schemas, scoring, splits, baseline protocol | Eval README plus JSON Schema files |
| Predictive modeling guide | Agent evaluators, model owners | Task catalog, cutoff/holdout splits, leakage rules, baselines, metrics, fairness slices, prediction and metric-report schemas | Eval modeling README plus JSON Schema files |
| Versions, downloads, and licensing | Users | Dataset versions, schema version, manifest, artifact links, reference licenses, synthetic disclaimer | Release artifacts |
| Banking demo dataset / default sample project | End users | What the sample project contains, how it is created on first run, how to restore/reset it, and links to reference pages | User guide plus sample-project README |

Minimum content for the initial publication:

- **Schema reference:** every table, column, primary/foreign key, enum, check constraint, view, and domain
  relationship; generated per domain so each ERD stays readable. It should state the current
  `schema_version`, `dataset_version`, `geography_edition`, and `logical_hash`.
- **Data dictionary:** a machine-readable `data-dictionary.json` generated from the same metadata, with a
  human-readable page rendered from it. Column descriptions, nullability, and enum meanings must not be
  hand-maintained twice.
- **Evaluation contracts:** JSON Schemas for `manifest.json`, SQL and Python questions, expected results and
  outputs, runner output, modeling tasks/splits/predictions/metric reports, and the Python environment lock;
  the runner contract; scoring rules; and public dev-split examples. Held-out questions, test labels, test
  snapshots, expected answers, and scenario anchor values must never be published.
- **Generation guide:** the exact command to build `smoke`/`standard`, the pinned DuckDB and reference-data
  versions, the logical-hash definition, and the validation gates that make a build publishable.
- **Calibration reference:** generated target/scorecard pages, benchmark provenance and licenses, coverage and
  gate status, small-sample warnings, known deviations, and the explicit non-goals—statistical plausibility,
  not replication of any real bank.

### 9.2 Documentation architecture and drift control

1. **Durable sources live in `docs/`.** Put the prose pages under a durable folder such as
   `docs/reference/synthetic-banking-test-dataset/`, then register them in `docs-site/site-manifest.mjs` and the developer
   sidebar. Keep this plan in `docs/development/`; it is decision history, not a site page.
2. **Generate schema pages from the schema contract.** A build step reads `schema.sql` and model metadata to
   emit the schema reference page and `data-dictionary.json`. The docs build fails if generated output is
   stale, a table/column/enum/view is undocumented, or the manifest’s schema version does not match the
   generated pages.
3. **Reuse canonical Mermaid diagrams.** Generate or copy the domain ERDs from the canonical model; the docs
   site already renders Mermaid through `astro-mermaid`. Keep diagrams domain-sized and validate them in the
   docs build.
4. **Publish schemas and manifests, not databases.** Commit the small JSON Schema/manifest artifacts with the
   docs, and link to generated DuckDB/SQLite/Parquet artifacts from the dataset release or document the local
   build command. Do not embed a multi-gigabyte database in the docs-site repository.
5. **Version pages with the dataset.** Each page shows dataset/schema/generator versions and a last-generated
   date. On a schema major version, keep an archived page for the previous version and mark the current one
   clearly.
6. **Link the audiences.** Cross-link the reference pages from the repo README, the evaluation README, and an
   optional user-guide “Banking demo dataset” page. Developer reference pages remain English-only, matching
   the current docs-site convention.

### 9.3 Documentation delivery gates

- Phase 1: overview, schema reference, generated data dictionary, geography/reference data, calibration/realism,
  and generation/reproducibility pages.
- Phase 4: knowledge-pack, SQL/Python evaluation guide, final calibration scorecard, and versions/downloads pages.
- Phase 5: predictive modeling guide, split/leakage rules, and modeling artifact schemas.
- Docs-site build (`pnpm docs:site:build`) must pass in CI with generated schema pages, Mermaid rendering,
  link checks, and version consistency.
- The publication check must fail if held-out eval content, test labels, or expected answers are included, or
  if a schema table, enum, or view is missing from the generated reference.
- The published manifest must carry the same logical hash and versions as the released dataset artifact.

## 10. Delivery plan

### Phase 0: conventions, schema, and reference data

Deliverables:

- Apply the locked conventions (core-banking model with CDR vocabulary mapping, integer cents/bps, signed
  balances, as-of date, and ASGS Edition 4 geography).
- Write `schema.sql` for P0 tables with foreign keys/check constraints and create the data dictionary.
- Acquire and commit reference data: ASGS Edition 4 SA1/SA2/SA3 hierarchy, postcode correspondence, SA3 ERP,
  product catalog seed, merchant/category seed.
- Define the calibration target schema, source register, and provenance/license rules (Section 6.8); seed
  initial Tier 0/1 targets for geography, demographics, product mix, balances, rates, and transaction volumes.
- Own and complete the map-data SA3 topology update to Edition 4; downstream phases only consume it.
- Build the keyed deterministic RNG and stable-ID helpers with unit tests.

Acceptance:

- DDL applies to an empty DuckDB database using the pinned DuckDB version.
- Reference-data checks pass: hierarchy counts, SA1-to-SA2/SA3 consistency, postcode crosswalk validity,
  matching `geo_edition` values, and license/attribution recorded.
- Calibration targets validate against the target schema and every source has provenance, reference period,
  and license metadata.
- The Edition 4 SA3 map topology is updated and tested before any map integration.
- RNG unit tests prove stream independence, stable outputs across runs, and no clock/UUID4 dependence.

### Phase 1: core banking dataset

Deliverables:

- Generate parties/customers/addresses, products, accounts, account roles, subtype details, rate and limit
  histories, offset links, repayment schedules/allocations, cards/statements, merchants, payees, scheduled
  payments, direct debits, payments, transactions, and daily/monthly balances.
- Implement `smoke` and `standard` profiles in DuckDB.
- Implement reconciliation and referential-integrity checks.
- Generate CSV exports and docs smoke fixture.
- Implement Tier 0 structural realism and Tier 1 marginal calibration for P0 domains; emit
  `calibration/targets.json`, source register, and scorecard.
- Publish the docs-site dataset overview, generated schema reference/data dictionary, geography/reference
  data, calibration/realism, and generation/reproducibility pages.

Delivery order: implement a thin vertical slice first—parties/customers, transaction/savings accounts,
cards, payments, transactions, and daily/monthly balances on `smoke`—and pass its reconciliation and
calibration gates before adding loans, term deposits, schedules, statements, and offset links. This de-risks
the large P0 inventory without shrinking its target scope.

Acceptance:

- Same seed/profile produces the same logical hash across two fresh builds.
- All P0 invariants pass on `smoke` and `standard`.
- `standard` row counts fall within target bands; generation performance is documented.
- `standard` passes T0/T1 calibration gates; `smoke` passes T0 and reports T1 small-sample warnings.
- A set of 20–30 initial golden queries executes successfully and yields stable results.
- The initial docs-site reference pages build and match the generated schema version.

### Phase 2: origination, hardship, and insurance

Deliverables:

- Applications, application parties, assessments, offers, events, subtype tables; link new and existing
  account outcomes to the P0 accounts.
- Collateral, valuations, security interests, guarantees.
- Hardship cases, accounts, assessments, arrangements, events.
- Insurance policies, covered parties, claims.
- Extend calibration targets and scorecard to origination, servicing, hardship, arrears, and insurance
  distributions.
- Scenario anchors 1–12 for the P0/P1 domains delivered in Phases 1–2; add anchors 13–14 in Phase 3.

Acceptance:

- Application-to-account consistency and loan/card reconciliation checks pass.
- Scenario anchors are present and linked to the right entities.
- Hardship arrangements demonstrably change payment behavior during their active window.
- Extended calibration targets pass T0/T1 on `standard`; T2 temporal/joint checks report pass or documented
  warnings.
- At least 60 golden questions cover these domains.

### Phase 3: service, consent, and optional extensions

Deliverables:

- Complaints aligned with ASIC IDR concepts; transaction disputes; consents and consent-account sharing.
- Instalment plans/schedules and optional BNPL transactions.
- Optional collections actions, branches/staff, documents, multi-currency purses, open-banking export views.

Acceptance:

- Consent-scoped evaluation questions and privacy checks pass.
- Complaints/hardship cross-domain queries execute.
- Optional tables are documented as optional; P0 schema remains usable without them.

### Phase 4: scale, docs migration, and SQL/Python evaluation baseline

Deliverables:

- `standard` profile build (DuckDB canonical; optional SQLite/Parquet exports) and performance benchmarks.
- Default sample-project packaging and first-run seeding: prebuilt DuckDB artifact, catalog, knowledge pack,
  sample notebooks/charts, template version, reset/restore, and installer-size gate.
- Full SQL golden-question pack, expected-result files, knowledge pack, and scoring runner.
- Scripted multi-turn clarification/follow-up scenarios using the same runner contract.
- Track B Python analytics tasks, reference implementations, expected outputs, pinned environment, and
  track-aware runner/scoring.
- Docs capture migration using the completed ASGS Edition 4 map-data topology.
- Docs-site knowledge-pack, SQL/Python evaluation-guide, final calibration report/scorecard, and
  versions/downloads pages.
- Independent validation-only calibration run across at least two seeds.
- Two-seed and holdout robustness run.

Acceptance:

- 100+ SQL questions across the taxonomy; every P0 table used; all 14 scenario anchors present in the full
  `standard` profile; expected results regenerate deterministically.
- Final calibration scorecard passes hard gates on `standard`; validation-only benchmarks and known gaps
  are documented; gate status is recorded in the manifest.
- 30–50 Python analytics tasks cover descriptive statistics, hypothesis tests, regression, and cohort/time-series
  analysis with recorded tolerances and pinned dependencies.
- Python reference and agent runs are reproducible across two executions within task tolerance.
- Baseline agent results are recorded with model/version, prompt, date, dataset seed, and logical hash.
- Docs capture and map/chart workflows work without Chinook using the Edition 4 topology.
- Fresh-install test creates the default sample project once with a readable DuckDB catalog and runnable
  sample notebooks; reset works, upgrades never overwrite user edits, and installer-size/download behavior is
  documented.
- Docs-site build passes with generated schema/eval contracts, version consistency, Mermaid rendering, and no
  held-out evaluation content published.

### Phase 5: predictive modeling evaluation

Deliverables:

- Track C task catalog: hardship onset, 90+ days-past-due risk, balance/spend forecast, and optional
  servicing outcomes.
- Training/test snapshot builder with separate feature cutoffs and label horizons, group splits, feature
  contracts, and withheld test labels.
- Baselines, metric thresholds, fairness-slice reports, prediction/metric report schemas, and Track C runner.
- Docs-site predictive modeling guide and artifact contracts.
- Modeling results baseline on `standard` or a schema-identical modeling variant.

Acceptance:

- At least three modeling tasks have documented cutoffs, label horizons, feature windows, and join paths.
- Agent-visible snapshots contain no feature observations after their feature cutoff; training labels stop at
  the train label horizon; test labels and evaluator-only future rows are withheld; leakage checks run
  automatically.
- Baselines run and candidate models are scored against task thresholds with pinned environments and seeds.
- Fairness slices include minimum-sample checks and are reported without claiming regulatory compliance.
- Docs-site build publishes modeling schemas and methodology but no withheld labels or test snapshots.

## 11. Risks, trade-offs, and mitigations

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Scope creep from a 50+ table model | Agents and maintainers face a hard-to-discover schema; implementation stalls | Phase P0/P1/P2; maintain a domain map; keep P0 focused and use views/knowledge concepts |
| CDR overfitting | CDR is a consumer-sharing API, not a core-banking model | Use CDR for vocabulary/enums; extend for origination, hardship, insurance, service, consents |
| Geography edition mismatch | 2021 and 2026 SA3 codes differ; map joins silently break for changed areas | Lock Edition 4 in every geo row and the manifest; update map topology before integration; never mix editions |
| Postcode misuse | POA is approximate and many-to-many; joining postcode to SA3 invents precision | Store SA1 for physical addresses; keep `geo_postcode_sa1` many-to-many; document the caveat in the knowledge pack |
| Calibration benchmark mismatch | Public aggregates are lagged, sparse, or definitionally different; exact matching creates false precision | Use target ranges, quality flags and provenance; separate validation-only holdouts; document coverage and gaps |
| Overfitting to benchmarks | Tuning to public aggregates can make synthetic behavior unnatural or brittle | Tune only on calibrating targets, test across seeds and holdouts, keep T2/T3 checks, document deviations |
| Floating-point drift | Money/rates computed with floats produce non-reproducible cents and failed reconciliations | Integer cents and basis points; explicit rounding; reconciliation tests |
| Financial-calculation complexity | Amortization, offset interest, card interest-free periods, and fee rules are easy to get subtly wrong | Isolate reference calculators; unit/property tests; scenario anchors and reconciliation gates |
| Python and numeric nondeterminism | Library versions, threading, and seeds can change results between runs | Pin the environment, fix seeds/threads/timezone, set task tolerances, and rerun outputs |
| Predictive leakage or overfitting | Post-cutoff rows, reused customers, or target-derived features inflate performance | Truncated snapshots, withheld test labels, temporal/group splits, leakage audits, baselines |
| Fairness/ethics of modeling targets | Outcomes can encode bias; scores may be mistaken for production decisions | Slice reporting, protected-feature controls, legal/ethics review, non-deployment disclaimer |
| Non-deterministic iteration | Set/dict order or a shared RNG consumes different random draws on reruns | Keyed substreams per entity; sorted iteration; stable IDs; two-run logical hash test |
| Balance/transaction inconsistency | If daily snapshots are generated independently, agents learn false behavior | Derive daily and monthly balances from the ledger; make reconciliation a generation gate |
| Hardship modeled as a disconnected table | Evaluation would not test real causal/date reasoning | Plan arrangements before event simulation and alter schedules/payment attempts; assert before/during/after behavior |
| Large-profile generation and artifact cost | 40–55M daily rows still cost build time and storage even with fast DuckDB queries | Cache/release `standard`; CI uses `smoke`; measure generation time; rely on columnar compression |
| Default sample project size/overwrite | Large samples bloat installers; auto-seeding can overwrite or recreate user work | Measure compressed artifact; bundle or optional download; seed once; template version; exclude held-out data; reset/restore |
| DuckDB file/version compatibility | DuckDB files and behavior can change across versions; it is not an operational constraint engine | Pin `duckdb_version`; validate with generator invariant SQL; keep consumers read-only |
| Leakage in evaluation | Golden answers inside the DB let agents retrieve rather than compute | Keep eval expectations/anchors outside the agent-visible database; use held-out split and second seed |
| Synthetic-data privacy | Real-looking identifiers could collide with real people or businesses | Generate synthetic names/streets/identifiers; never geocode synthetic street addresses to real buildings; record provenance and synthetic flags |
| Regulatory overclaim | A demo dataset is not a compliance implementation | Label it synthetic/educational; align terminology with CDR/ASIC but do not claim certification or legal compliance |

## 12. Locked decisions and remaining defaults

Locked decision:

- **Geography:** ASGS Edition 4 (July 2026 – June 2031), SA1-anchored. The SA3 map-data topology must be
  updated to Edition 4 before map integration. Never mix Edition 3 and Edition 4 codes.

Recommended defaults for the implementation phase:

- **Canonical format:** DuckDB (`.duckdb`) for docs and evaluation; optional SQLite/Parquet exports; pin the
  DuckDB version in the manifest.
- **Profiles:** `standard` is the single main profile at the 25k-customer/60-month scale; `smoke` is for CI
  and docs smoke only. Do not maintain a third independently calibrated profile.
- **Default sample project:** seed a “Banking sample” project on first run with the standard dataset if the
  installer-size budget allows; otherwise bundle `smoke` and offer an explicit standard download. Seed once,
  preserve edits, and exclude held-out evaluation data.
- **Realism gate:** T0/T1 are hard gates on `standard`; `smoke` is T0-only with T1 small-sample warnings;
  public aggregate targets live in `calibration/targets.json`; T2/T3 report as pass/warn.
- **Default evaluation profile:** `standard`, seed `20261130`, as-of date `2026-11-30`, history from
  `2021-12-01` (60 months). The as-of date is after the ASGS Edition 4 Main Structure and POA releases. Choose
  a new frozen benchmark seed before publishing results and record it in the manifest.
- **Core scope:** P0 (Phase 1) includes parties/products/accounts, rate and limit histories, schedules/
  statements/allocations, payments/transactions, and balances. Phase 2 adds applications, collateral/
  guarantees, hardship, and insurance; Phase 3 adds complaints, consents, instalments, and optional
  extensions. The schema should reserve entities for later phases from the start.
- **Amounts:** AUD-only initially; multi-currency via purses is a later extension.

The remaining defaults can be adjusted during phased implementation without changing the core design. The
geography decision is closed.

## 13. References

Research reviewed on 2026-12-30:

- [Consumer Data Standards Australia — CDR Data Standards v1.36.0](https://consumerdatastandardsaustralia.github.io/standards/)
- [CDR Support — Authorisation and Consent](https://cdr-support.zendesk.com/hc/en-us/articles/360004023156-Authorisation-and-Consent)
- [CDR Support — Transactions](https://cdr-support.zendesk.com/hc/en-us/articles/6803710234639-Transactions)
- [CDR Support — Guidance on the BankingAccountDetail schema](https://cdr-support.zendesk.com/hc/en-us/articles/900003776166-Guidance-on-the-BankingAccountDetail-schema)
- [CDR Data Standards — Get Bulk Balances](https://consumerdatastandardsaustralia.github.io/standards/includes/obsolete/get-bulk-balances-v1.html)
- [CDR Data Standards — Get Account Detail v4](https://consumerdatastandardsaustralia.github.io/standards/includes/obsolete/get-account-detail-v4.html)
- [CDR Data Standards — Get Scheduled Payments Bulk v2](https://consumerdatastandardsaustralia.github.io/standards/includes/obsolete/get-scheduled-payments-bulk-v2.html)
- [CDR Data Standards — Get Transaction Detail v2](https://consumerdatastandardsaustralia.github.io/standards/includes/obsolete/get-transaction-detail-v2.html)
- [ABS — ASGS Edition 4, July 2026 – June 2031](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/latest-release)
- [ABS — ASGS Edition 4 digital boundary files](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/digital-boundary-files)
- [ABS — ASGS Edition 4 changes from the previous
  edition](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/main-structure-and-greater-capital-city-statistical-areas/changes-previous-edition-asgs)
- [ABS — ASGS Edition 3 correspondences](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/correspondences)
- [ASIC — Internal dispute resolution data reporting](https://www.asic.gov.au/regulatory-resources/financial-services/dispute-resolution/internal-dispute-resolution-data-reporting)
- [ASIC — IDR data reporting handbook (PDF)](https://download.asic.gov.au/media/2hwjjdez/idr-data-reporting-handbook-published-1-december-2025.pdf)
- [EDM Council — FIBO](https://edmcouncil.org/frameworks/industry-models/fibo/)
- [FIBO — Loans ontology](https://github.com/edmcouncil/fibo/blob/master/LOAN/LoansGeneral/Loans.rdf)
- [BIAN — Service Landscape](https://bian.org/deliverables/service-landscape/)
- [BIAN — Lending Services overview](https://deepwiki.com/bian-official/public/3.1-lending-services)
- [DSB — Consumer Data Standards version 1.36.0 announcement](https://dsb.gov.au/news-and-announcements/version-1360-consumer-data-standards)
- [ADK — Evaluation criteria](https://adk.dev/evaluate/criteria/)
