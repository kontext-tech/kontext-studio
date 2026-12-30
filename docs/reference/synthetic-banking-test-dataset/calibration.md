# Calibration and realism

Realism is an explicit workstream. Success means the generated distributions,
relationships, and temporal patterns sit inside documented ranges derived from
public aggregate benchmarks—not that the data replicates a real bank.

## Targets and provenance

- `tools/banking-test-data/calibration/targets.json` records target bands, grain,
  dimensions, profiles, tolerance, minimum sample, source, licence, role, quality,
  test identifier, and rationale.
- `tools/banking-test-data/calibration/source-register.json` records provenance for every
  source.
- The committed target set covers ASGS reference-row counts and the seeded product
  catalog. Population, transaction, origination, hardship, and behavioral targets
  are tracked as a calibration extension rather than claimed as implemented.

## Tiers

- T0: structural realism (invariants, plausible ranges, valid relationships).
- T1: marginal calibration against public aggregate benchmarks.
- T2: joint and temporal calibration (correlations, seasonality, tails).
- T3: independent validation-only benchmarks not used for tuning.

## Boundaries

Only public aggregate data and synthetic seed catalogs are used. Confidential
supervisory data, real customer records, and scraped personal data are out of scope.
The current postcode crosswalk is synthetic and marked as a fixture.

See [geography and reference data](reference-data.md) for source editions and
caveats, and [generation and publishing](generation.md) for how calibration
checks fit into a dataset build.
