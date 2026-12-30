# Synthetic banking test dataset schema

The canonical schema is committed at `tools/banking-test-data/schema.sql` and targets
DuckDB. It contains 70 tables across the following domains.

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
an official ABS POA-to-SA1 correspondence is imported.
