# Calibration assets

`targets.json` is the frozen calibration manifest. Each target records the
metric definition, grain, dimensions, applicable profiles, target range,
tolerance, minimum sample, source/provenance/licence, role, quality, test id,
and rationale. `source-register.json` records the provenance for every source,
and each target's `source_id` must resolve to that register.

The committed target set covers reference-integrity targets. Population, product,
transaction, origination, hardship, and behavioral targets are tracked as a
calibration extension. The dataset manifest records the SHA-256 of `targets.json`;
a target is never widened without an explicit reviewed diff.
