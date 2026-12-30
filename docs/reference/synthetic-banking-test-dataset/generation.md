# Generating the synthetic banking test dataset

## Command

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data generate \
  --profile smoke \
  --seed 20261130 \
  --out /tmp/banking-smoke.duckdb \
  --export-dir /tmp/banking-smoke-export
```

Run from the repository root with `PYTHONPATH=tools/banking-test-data`, or from
`tools/banking-test-data` without it. The command applies the schema, loads reference
extracts, generates the dataset, runs invariant checks, writes a deterministic
manifest, and optionally exports CSV tables.

## Determinism

- The seed, profile, as-of date, history window, geography edition, DuckDB version,
  and logical hash are recorded in the manifest.
- Random streams in the smoke generator are keyed by namespace and stable entity keys
  using BLAKE2b plus a fixed pure-Python SplitMix64 implementation. The set-based
  standard generator uses seed-keyed MD5 arithmetic in DuckDB. There is no global
  RNG and no clock read.
- The same seed/profile/as-of rebuild produces the same logical hash. A different seed
  must produce a different hash while still passing invariants.
- DuckDB file bytes are not the determinism target; databases are compared through
  canonical sorted row encoding and schema DDL.

## Measured standard build

A full `standard` build on 2026-12-30 (seed `20261130`, as-of `2026-11-30`) produced:

- 25,000 customers and 40,000 accounts.
- 12,893,094 transactions, 54,881,931 daily balance rows, and 1,808,567 monthly
  balance rows.
- All 15 invariant checks at zero and every schema table populated.
- About 3 minutes 30 seconds of wall time on a local Apple Silicon machine, with a
  4.0 GB DuckDB artifact.

## Validation

The generator checks ledger daily reconciliation, monthly flow reconciliation,
pending-hold consistency, daily balance continuity, non-negative available balances,
account primary holders, payment source/destination rules, loan allocation integrity,
funded application links, hardship arrangement links, insurance product domains, and
instalment schedule totals. Any failure aborts the build.

## CI shape

- Pull requests: generator unit tests and `smoke` generation twice with identical hash.
- Scheduled/nightly: full `standard` generation and manifest verification.
- Releases: build/cache the `standard` DuckDB artifact and verify its manifest/hash.
