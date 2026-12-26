# kontext-map-data

Offline data preparation pipeline for the map chart type, ported from the
retired kontext-viz repo. It ships Australia only: it downloads SHA-pinned ABS
ASGS GDA2020 shapefiles (`au`), simplifies and quantizes them into
delta-encoded TopoJSON per admin level, and packages the per-level
`index.topojson` payloads as deterministically gzipped release assets with a
change-detection manifest.

Usage:

```bash
uv run --package kontext-map-data kontext-data --root . run-all --source au
uv run --package kontext-map-data kontext-data --root . digest
uv run --package kontext-map-data kontext-data --root . publish-assets --map-data-version 1
```

Outputs live under `data/` at the workspace root:

- `data/processed/<source>/<level>/index.topojson` (+ `parents/*`, + `.meta.json`
  sidecars carrying the deterministic `etag`/`build_digest`)
- `data/publish/<source>-<level>.topojson.gz` and `data/publish/manifest.json`
  (`{ map_data_version, digest, levels: { "<source>/<level>": { asset, sha256,
  bytes, etag, source_version, feature_count } } }`)

`data/publish` is what the `map-data-release.yml` workflow uploads as
`map-data-v<N>` GitHub releases; the client resolves the latest one and
verifies asset sha256 values from the manifest. Tests use a synthetic fixture
manifest under `tests/fixtures/` so they never touch the real download URLs.
