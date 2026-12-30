# Synthetic banking test dataset schema

The canonical schema is committed at `tools/banking-test-data/schema.sql` and targets
DuckDB. It contains 70 tables across the following domains. For dataset scope and
profiles, see the [overview](overview.md); for geography and seed catalogs, see
[reference data](reference-data.md).

| Domain | Tables |
| --- | --- |
| Reference and geography | `geo_sa3`, `geo_sa2`, `geo_sa1`, `geo_postcode_sa1`, `address`, `branch`, `product`, `product_rate`, `product_fee`, `product_feature`, `product_eligibility` |
| Parties and customers | `party`, `person`, `organisation`, `customer`, `party_address`, `party_contact`, `party_relationship` |
| Accounts and roles | `account`, `account_party_role`, `deposit_account`, `term_deposit`, `loan_account`, `credit_card_account` |
| Account histories and balances | `account_rate_history`, `account_limit_history`, `offset_link`, `card`, `loan_repayment_schedule`, `loan_repayment_allocation`, `card_statement`, `account_balance_daily`, `account_balance_monthly` |
| Payments and transactions | `merchant`, `payee`, `scheduled_payment`, `scheduled_payment_leg`, `direct_debit_mandate`, `payment`, `transaction_type`, `transaction`, `transaction_component` |
| Origination and security | `application`, `application_party`, `application_assessment`, application subtype tables, `application_offer`, `application_event`, `collateral`, `collateral_valuation`, `security_interest`, `guarantee` |
| Hardship and insurance | `hardship_case`, `hardship_account`, `hardship_assessment`, `hardship_arrangement`, `hardship_event`, `insurance_policy`, `policy_covered_party`, `insurance_claim` |
| Service and consent | `complaint`, `transaction_dispute`, `consent`, `consent_account`, `instalment_plan`, `instalment_schedule` |
| Metadata | `dataset_metadata` |

The application subtype tables are `home_loan_application`, `personal_loan_application`,
`credit_card_application`, and `business_loan_application`.

## Core banking relationships

`party` is the person or organisation record; `customer` extends a party into a
banking customer, and `account_party_role` connects parties to accounts. Account
subtypes hold product-specific terms, while transactions, payments, and balance
snapshots form the ledger and history.

```mermaid
erDiagram
    party ||--o| person : "personal details"
    party ||--o| organisation : "organisation details"
    party ||--o| customer : "customer profile"
    party ||--o{ account_party_role : "holds role"
    account ||--o{ account_party_role : "has role"
    account ||--o| deposit_account : "deposit subtype"
    account ||--o| term_deposit : "term deposit subtype"
    account ||--o| loan_account : "loan subtype"
    account ||--o| credit_card_account : "card subtype"
    account ||--o{ card : "issues"
    account ||--o{ transaction : "posts"
    account ||--o{ account_balance_daily : "daily snapshots"
    account ||--o{ account_balance_monthly : "monthly summaries"
    payment ||--o{ transaction : "settles"
    transaction ||--o{ transaction_component : "breaks into"
    transaction ||--o{ loan_repayment_allocation : "funds"
    loan_repayment_schedule ||--o{ loan_repayment_allocation : "allocated by"
    loan_account ||--o{ loan_repayment_schedule : "schedules"
    loan_account ||--o{ offset_link : "offset loan"
    account ||--o{ offset_link : "offset account"
```

## Origination and service relationships

Applications link applicants, assessments, offers, security, and the resulting
account. Hardship, insurance, complaints, disputes, consents, and instalment plans
reuse the same party, account, product, and transaction keys.

```mermaid
erDiagram
    party ||--o{ application_party : "applies"
    application ||--o{ application_party : "includes"
    application ||--o| home_loan_application : "home loan detail"
    application ||--o| personal_loan_application : "personal loan detail"
    application ||--o| credit_card_application : "card detail"
    application ||--o| business_loan_application : "business detail"
    application ||--o{ application_assessment : "assessed by"
    application ||--o{ application_offer : "offers"
    application ||--o{ application_event : "events"
    account ||--o{ application : "resulting account"
    collateral ||--o{ collateral_valuation : "valued"
    collateral ||--o{ security_interest : "secures"
    application ||--o{ security_interest : "security"
    account ||--o{ security_interest : "security"
    party ||--o{ guarantee : "guarantees"
    account ||--o{ guarantee : "guaranteed"
    application ||--o{ guarantee : "guaranteed"
    customer ||--o{ hardship_case : "raises"
    hardship_case ||--o{ hardship_account : "covers"
    account ||--o{ hardship_account : "covered"
    hardship_case ||--o{ hardship_assessment : "assessed by"
    hardship_case ||--o{ hardship_arrangement : "arranged by"
    account ||--o{ hardship_arrangement : "arranged"
    party ||--o{ insurance_policy : "policyholder"
    product ||--o{ insurance_policy : "insures"
    insurance_policy ||--o{ policy_covered_party : "covers"
    party ||--o{ policy_covered_party : "covered"
    insurance_policy ||--o{ insurance_claim : "claims"
    customer ||--o{ complaint : "raises"
    account ||--o{ complaint : "about"
    transaction ||--o{ transaction_dispute : "disputed"
    customer ||--o{ consent : "grants"
    consent ||--o{ consent_account : "shares"
    account ||--o{ consent_account : "shared"
    account ||--o{ instalment_plan : "plans"
    merchant ||--o{ instalment_plan : "offers"
    instalment_plan ||--o{ instalment_schedule : "schedules"
```

## Inspecting columns and keys

`schema.sql` is the canonical source for every column, check constraint, and foreign
key; diagrams show the main relationships rather than every join path. In DuckDB,
inspect any table or the full column catalog directly:

```sql
DESCRIBE account;
SELECT table_name, column_name, data_type, is_nullable
FROM duckdb_columns()
WHERE schema_name = 'main'
ORDER BY table_name, column_index;
```

## Conventions

- Money is stored as integer cents (`_cents`); rates/ratios as integer basis points (`_bps`).
- Business dates are `DATE`; event timestamps are `TIMESTAMP`.
- Asset balances are positive; liability balances (loans and cards) are negative.
- Outgoing transaction amounts are negative.
- A transaction is a posted/pending ledger entry, distinct from a payment instruction.
- A daily balance is a derived snapshot; monthly balances are its derived summary.
- `credit_limit_cents` in `account_balance_daily` is derived from `account_limit_history`.
- Loan repayment schedules hold contractual instalments; actual principal/interest
  allocations live in `loan_repayment_allocation`.

## Reference data

`tools/banking-test-data/reference/` contains ASGS Edition 4 SA3/SA2/SA1 extracts,
SA3 ERP matching, synthetic post-code/branch/product/merchant seeds, and
provenance notes. `geo_postcode_sa1.csv.gz` is explicitly a synthetic fixture until
an official ABS POA-to-SA1 correspondence is imported. See
[geography and reference data](reference-data.md) for hierarchy, provenance, and
rebuild details.
