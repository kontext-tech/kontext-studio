# Synthetic Banking Test Dataset

The Synthetic Banking Test Dataset is a synthetic Australian banking dataset for
testing, documentation artifacts, and data-agent evaluation. It is generated
deterministically from a seed and a frozen as-of date, with a DuckDB database as the
canonical store. It is not a real bank dataset and contains no real customer records.

## Profiles

| Profile | Purpose | Customers | History |
| --- | --- | --- | --- |
| `smoke` | Fast CI, generator tests, docs smoke | 300 | 12 months |
| `standard` | Main docs, agent evaluation, calibration, modeling | 25,000 | 60 months |

The default as-of date is `2026-11-30` and the geography edition is ABS ASGS
Edition 4 (2026).

## What is included

- Parties, personal and organisation customers, addresses, contacts, relationships.
- ASGS SA1/SA2/SA3 geography, branches, products, rates, fees, features, and eligibility.
- Accounts and subtypes: transaction/savings, term deposits, credit cards, personal
  loans, home loans, business loans, and overdrafts, with rates, limits, cards,
  statements, repayment schedules/allocations, and offset links.
- Payments, scheduled payments, direct debits, payees, transactions, merchants, and
  daily/monthly balances.
- Applications, assessments, offers, collateral, valuations, security interests, and
  guarantees.
- Hardship cases, assessments, arrangements, and events.
- Insurance policies, covered parties, and claims.
- Complaints, transaction disputes, consents/account sharing, and instalment plans.

## Quick start

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data validate-reference
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data generate \
  --profile smoke --seed 20261130 \
  --out /tmp/banking-smoke.duckdb
```

Run from the repository root with `PYTHONPATH=tools/banking-test-data`, or from
`tools/banking-test-data` without it. The main `standard` profile is generated with
`--profile standard`; see the [generation guide](generation.md) for its measured
row counts, runtime, and artifact size.

## Documentation map

- [Schema reference](schema.md) — domain map, core relationships, conventions, and how to inspect columns.
- [Geography and reference data](reference-data.md) — ASGS Edition 4, ERP and postcode caveats, and seed catalogs.
- [Generation and publishing](generation.md) — deterministic build, validation, release artifacts, and the first-run sample project.
- [Calibration and realism](calibration.md) — target bands, provenance, tiers, and current scope.
- [Evaluation guide](evaluation.md) — SQL, Python, and predictive-modeling tracks.

## Sample project and downloads

Fresh Kontext Studio installations include the `smoke` profile in a
**Synthetic Banking Test Dataset sample** project. Manage it and download the
larger `standard` profile from **Settings → Sample Data**, or use
`kontext dataset download --profile standard`. The standard profile is published
on a pinned `banking-test-data-v<dataset_version>` release and downloaded
explicitly. See the
[generation guide](generation.md#publishing-and-downloading) for details.

## Limitations

The dataset is synthetic. Calibration targets are ranges derived from public
aggregates and synthetic seed catalogs, not a claim of exact real-bank replication.
The postcode crosswalk is currently a documented synthetic fixture.
