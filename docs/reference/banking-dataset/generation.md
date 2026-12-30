# Generating the banking dataset

## Command

```bash
uv run python -m banking_data generate \
  --profile smoke \
  --seed 20261130 \
  --out /tmp/banking-smoke.duckdb \
  --export-dir /tmp/banking-smoke-export
```

Run from `tools/banking-data` or set `PYTHONPATH=tools/banking-data`. The command
applies the schema, loads reference extracts, generates the dataset, runs invariant
checks, writes a deterministic manifest, and optionally exports CSV tables.

## Determinism

- The seed, profile, as-of date, history window, geography edition, DuckDB version,
  and logical hash are recorded in the manifest.
- Random streams are keyed by namespace and stable entity keys using BLAKE2b plus
  a fixed pure-Python SplitMix64 implementation. There is no global RNG and no clock read.
- The same seed/profile/as-of rebuild produces the same logical hash. A different seed
  must produce a different hash while still passing invariants.
- SQLite file bytes are not the determinism target; DuckDB files are compared through
  canonical sorted row encoding and schema DDL.

## Measured standard build

A full `standard` build on 2026-12-30 (seed `20261130`, as-of `2026-11-30`) produced:

- 25,000 customers and 40,000 accounts.
- 12,146,305 transactions, 54,881,931 daily balance rows, and 1,808,567 monthly
  balance rows.
- All 13 invariant checks at zero.
- About 2 minutes 40 seconds of wall time on a local Apple Silicon machine, with a
  2.4 GB DuckDB artifact.

## Validation

The generator checks ledger daily reconciliation, daily balance continuity,
non-negative available balances, account primary holders, payment source/destination
rules, loan allocation integrity, funded application links, hardship arrangement links,
insurance product domains, and instalment schedule totals. Any failure aborts the build.

## CI shape

- Pull requests: generator unit tests and `smoke` generation twice with identical hash.
- Scheduled/nightly: full `standard` generation and calibration scorecard.
- Releases: build/cache the `standard` DuckDB artifact and verify its manifest/hash.
