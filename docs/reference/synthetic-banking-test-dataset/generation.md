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
manifest, and optionally exports CSV tables. See the [overview](overview.md),
[schema reference](schema.md), and [reference data](reference-data.md) for the
generated model and inputs.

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

## Status and enum coverage

The generator models lifecycle states rather than leaving every row `ACTIVE` or
`OPEN`:

- Customers mix `ACTIVE`, `DORMANT`, `SUSPENDED`, and `CLOSED`; parties mirror
  closure with `INACTIVE`, `DECEASED`, and `DISSOLVED`.
- Accounts cover `OPEN`, `CLOSED`, `SUSPENDED`, and newly opened `PENDING` states.
  Activity and balances stop at `close_date`, and pending accounts have no posted
  activity or balances.
- Cards cover `ACTIVE`, `BLOCKED`, `CANCELLED`, and `EXPIRED`; transactions cover
  `POSTED`, `PENDING`, and `CANCELLED`.
- Payments are mostly `COMPLETED`, with exception rows covering `FAILED`,
  `CANCELLED`, `SCHEDULED`, `PROCESSING`, and `REVERSED`.
- Scheduled payments and payees vary recurrence type (`WEEKLY` through `ANNUALLY`)
  and status; direct debit mandates include `CANCELLED`; contact types cover
  `MOBILE`, `PHONE`, and `EMAIL`; insurance premium frequency covers `MONTHLY`,
  `QUARTERLY`, and `ANNUALLY`.
- Security interests and guarantees include `RELEASED` rows, and security positions
  include `SECOND`.

## Measured standard build

A full `standard` build on 2026-12-31 (seed `20261130`, as-of `2026-11-30`) produced:

- 25,000 customers and 40,000 accounts.
- 11,970,868 transactions, 51,789,405 daily balance rows, and 1,707,791 monthly
  balance rows.
- All 15 invariant checks at zero and every schema table populated.
- About 4 minutes of wall time on a local Apple Silicon machine, with a 4.0 GB
  DuckDB artifact.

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

## Publishing and downloading

The dataset is published on its own immutable GitHub Releases tag,
`banking-test-data-v<dataset_version>` (currently `banking-test-data-v1.0.1`).
`publish-banking-test-data.yml` reads the dataset version from the tooling,
builds and validates the `smoke` and `standard` profiles from the source ref,
packages each as deterministic gzip chunks with a verification manifest, and
attaches them to that release without marking it as "latest". If the dataset
release already has both profile manifests, the workflow skips rebuilding. The
database files stay out of Git; only the generator, schema, reference extracts,
and evaluation assets are committed.

The runtime pins the dataset version it supports. Download an explicit artifact
with:

```bash
kontext dataset download --profile standard
```

The downloader resolves the manifest from the pinned dataset release, rejects
manifests whose `dataset_version` or `schema_version` does not match what this
runtime supports, then verifies every chunk and the compressed and decompressed
database hashes before replacing the local copy under
`~/.kontext/storage/datasets/synthetic-banking-test/`. Use `--version` to select
a different dataset release version or `KONTEXT_DATASET_BASE_URL` for an
alternate mirror.

## First-run sample project

The built wheel and desktop installer bundle the compressed `smoke` database.
After local setup, Kontext creates a `Synthetic Banking Test Dataset sample`
project once per installation/profile with:

- a read-only `duckdb_external` catalog pointing at the selected dataset,
- a guided overview notebook and README,
- sample OKF concepts describing customers, accounts, and available balance.

First-run seeding prefers the bundled `smoke` dataset and falls back to an
installed `smoke` or `standard` profile when the bundle is unavailable. In
**Settings → Sample Data**, choose the dataset profile explicitly; unavailable
profiles are disabled. The CLI accepts an explicit profile with
`kontext sample restore --profile standard`. The project contains one
read-only catalog for the chosen profile; downloading `standard` is independent
and does not add a second catalog to an existing sample project.

Manage the sample project and datasets from **Settings → Sample Data**, or use
the CLI. A marker under `~/.kontext/sample_projects/` prevents a deleted sample
project from being recreated on every launch. Restore it explicitly with:

```bash
kontext sample restore --profile standard
```

The `standard` profile is never generated or downloaded silently on first run.
For end-user steps, see the Kontext Studio user guide section on the sample
project in [Install and start Kontext Studio](../../user-guide/01-install-and-start.md).
