# Map data

How the `map` chart type gets its topology: what ships inside the app, what
loads at runtime, and which sources are supported.

## Sources

The pipeline supports multiple sources, but the product ships **Australia
only** (ABS ASGS Edition 3, GDA2020): States and Territories (STE), SA4, SA3,
and Local Government Areas (LGA).

## Pipeline

`py/kontext-map-data` turns published SHP archives into per-level TopoJSON:

1. `manifests/sources.toml` declares the contract (`EPSG:4326`,
   `kv_id`/`kv_name`/`kv_parent_id`), each source's download archives (with
   sha256 pins where ABS publishes them), and the per-level id/name/parent
   field mapping.
2. The CLI stages, processes, and quantizes each level:
   `kontext-data --root . run-all --source au`. Topology is delta-encoded and
   quantized, which makes the payload deterministic: equal input → equal
   bytes.
3. Determinism is what powers change detection: each level's `.meta.json`
   carries `etag`/`build_digest` (sha256 of the payload), and
   `kontext-data digest` aggregates them.

Run locally with `uv run --package kontext-map-data kontext-data --root . run-all --source au`;
pipeline tests use a synthetic manifest in `tests/fixtures/` so they never
touch the real download URLs.

## Distribution

Map payloads never live in chart documents or the data lake; they are
immutable, sha-keyed reference data fetched over HTTP.

- **Bundled into the app** (`app/public/map-data/`): `au/ste`, `au/sa3` and
  `au/lga`. Synced from a published release with
  `scripts/sync-map-builtins.mjs`.
- **Streamed on demand**: every other level resolves through the latest
  `map-data-v<N>` GitHub release in this repo. The client verifies each
  release asset against the `sha256` in `manifest.json` before use, then
  caches the decoded topology in CacheStorage, keyed by content sha (immutable
  entries never need eviction). Same-origin pipeline output is trusted and
  skips that checksum.
- **Local-first serving**: in a source checkout the studio server mounts
  `data/publish` at `/map-data`, so pipeline output serves same-origin without
  a GitHub round trip.

The release workflow `.github/workflows/map-data-release.yml` is
dispatch-only. It rebuilds every level, compares the aggregate digest against
the previous `map-data-v<N>` release, and only publishes a new release when
the data actually changed — map data is not republished with each product
release. Discovery uses the GitHub releases API filtered on the
`map-data-` tag prefix (never `releases/latest`, which product releases own).

## Adding a level or source

1. Add (or extend) the `[[sources]]` block in
   `py/kontext-map-data/manifests/sources.toml`.
2. Extend `ts/schema/src/charts/mapChart.ts` (`MapLevelSchema`, and
   `MapSourceSchema` for a new source), then run the contract pipeline
   (`.github/skills/contract-pipeline/SKILL.md`).
3. Update `ts/chart/src/components/config/MapChartConfig.tsx` (level labels)
   and the bundled-asset table in `topologyLoader.ts` if the level should be
   bundled rather than streamed.
4. Dispatch the map-data release workflow, then re-run
   `scripts/sync-map-builtins.mjs` to refresh the bundled assets.
5. If the source is global, note in this document why its license and border
   representation are acceptable.
