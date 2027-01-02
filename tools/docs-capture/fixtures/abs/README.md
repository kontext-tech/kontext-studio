# ABS SA3 population fixture

`au-sa3-erp-2025.csv` is a checked-in extract of ABS estimated resident
population (ERP) by Statistical Area Level 3 (SA3), at 30 June 2025.

- Source: *Regional population, 2024-25* (ABS catalogue 3218.0, released
  31 March 2026), Table 2, "Estimated resident population, Statistical Areas
  Level 3, Australia".
- Workbook:
  [32180DS0003_2001-25.xlsx](https://www.abs.gov.au/statistics/people/population/regional-population/2024-25/32180DS0003_2001-25.xlsx)
- Retrieved 30 November 2026. Workbook SHA-256:
  `f35d0ca0caaf70b0933871747210e62ac3ff5f7ab7fb4876c92bb1f6e1f6a0a8`.
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0).
  © Australian Bureau of Statistics.

Columns: `kv_id` (2021 SA3 code), `kv_name`, `state_name`, `erp_2025`. The
extract feeds the synthetic banking test dataset reference build, which matches
it by SA3 code into `geo_sa3.population_erp`. The codes line up one-for-one with
the published `au-sa3` topology in `data/publish/au-sa3.topojson.gz`, so every
row colors a region on the map.

Regenerate after an ABS release with
`tools/docs-capture/fixtures/generate_abs_sa3.py`.
