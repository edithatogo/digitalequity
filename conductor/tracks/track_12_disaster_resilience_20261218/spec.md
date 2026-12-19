# TRACK-12 — Observed disaster and emergency resilience extension

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T03: vehicle-km denominators and corridor sensitivity
- T04-F01
- T04-F02
- T04-F03
- T04-F04
- T04-F05
- T04-F06
- T04-F07
- T04-F08

## Dependencies

Track dependencies: TRACK-03, TRACK-04, TRACK-07, TRACK-08, TRACK-09.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `DEA_WATER_LANDSAT`
- `DEA_WATER_SENTINEL_NRT`
- `GA_FIRE_HISTORY`
- `QLD_STORM_TIDE`
- `QTM_CRASHES`
- `BITRE_ARDD`
- `OPTUS_OUTAGE_REGISTER`
- `INFRA_MNHP`
- `QLD_EMERGENCY_FACILITIES`
- `QLD_JASPER_RECOVERY`
- `QLD_HYDRO_ARCHIVE`
- `CEMS_GFM_3_1`
- `QLD_TRAFFIC_CENSUS`
- `QLD_JASPER_HIGHWAY`
- `ABS_ASGS2021`
- `ABS_COUNTS2021`
- `ABS_LICENSE`
- `MTDG_WUJAL_SERIES`

Additional public sources checked on 19 December 2026

- `QLD_PALMERSTON_REOPENING`
- `AER_ERGON_RIN_2024`
- `TELSTRA_RTIRC_2024`

## Functional requirements

### Hazard extension

Admit additional openly reusable flood/hazard products with extent, CRS,
temporal coverage, nodata and source uncertainty.

### Empirical validation

Link actual event/outage/closure observations to supported
sites/roads/facilities; do not infer power/backhaul dependencies from
geographic proximity.

### Regional resilience

Run regional exposure and sensitivity analyses with complete supported
population; empirical person-hour/reliability estimates require observed outage
and restoration support.

## Acceptance criteria

- Missing topology or closure evidence stays unknown and does not become a
  reliability estimate.
- Raster nodata, all-water areas, islands and zero population have explicit handling.
- Emergency capability is source-backed; no operational dispatch or
  emergency-call guarantees.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials, publication or
operational clinical claims.
