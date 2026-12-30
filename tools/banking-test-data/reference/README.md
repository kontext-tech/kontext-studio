# Synthetic banking test reference extracts

These CSVs are the committed reference snapshot for the synthetic banking test dataset.

## ASGS geography

- Source: ABS Australian Statistical Geography Standard (ASGS) Edition 4 (2026),
  accessed through the openly licensed banksia mirror:
  `https://data.source.coop/mdsumner/banksia/{sa1,sa2,sa3}/README.md`.
- Licence: data is Commonwealth of Australia (ABS), CC BY 4.0; banksia build
  code is MIT.
- Counts: 366 SA3, 2,570 SA2, and 63,484 SA1 rows. The ABS/banksia count includes
  non-spatial special-purpose areas; they remain in the reference table but have
  no ERP weight and should not receive generated household addresses.
- `geo_sa1.csv` intentionally has no SA1 names (the source does not publish
  them); its `population` column is left blank for the same reason. `area_sqkm`
  comes from the source.

## ERP

`geo_sa3.population_erp` uses the existing ABS 2025 ERP extract in
`tools/docs-capture/fixtures/abs/au-sa3-erp-2025.csv`, matched by SA3 code.
Because that extract was published on ASGS 2021 boundaries, matched rows carry
`erp_source_edition = ASGS_2021_ED3` and `erp_year = 2025`. Unmatched or
non-spatial SA3s have null ERP instead of a fabricated value.

## Postcode crosswalk

`geo_postcode_sa1.csv.gz` is a deterministic **synthetic fixture** used only to give
addresses a plausible state-consistent postcode. Every row is marked
`quality_flag = synthetic_fixture`. The builder writes gzip files with fixed
metadata so rebuilding produces identical bytes. Replace it with an official ABS
POA-to-SA1 correspondence extract before using postcode-level calibration targets.

## Product, merchant, and branch seeds

`products.csv`, `product_rates.csv`, `product_fees.csv`, `product_features.csv`,
`product_eligibility.csv`, `merchants.csv`, and `branches.csv` are synthetic seed
catalogs created by `build_reference.py`. They are not real bank products or
merchants; rates/fees are placeholder calibration inputs.

## Rebuilding

```bash
# Download the banksia ASGS 2026 parquet files into a local directory, then:
uv run python tools/banking-test-data/reference/build_reference.py \
  --source-dir /path/to/asgs-2026-parquet
```
