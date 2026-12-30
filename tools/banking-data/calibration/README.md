# Calibration assets

`targets.json` is the Phase 0 calibration manifest. Each target records the
metric definition, grain, dimensions, applicable profiles, target range,
tolerance, minimum sample, source/provenance/licence, role, quality, test id,
and rationale. `source-register.json` records the provenance for every source.

Phase 0 seeds only reference-integrity targets. Population, product, transaction,
origination, hardship, and behavioral targets are added as their generators are
implemented. Targets are frozen and hashed with the dataset manifest; a target
is never widened without an explicit reviewed diff.
