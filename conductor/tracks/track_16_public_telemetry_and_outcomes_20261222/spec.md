# TRACK-16 — Specification: Public Australian Telemetry, Broadband & Health Outcomes

## Objective

Expand `digitalequity` using **publicly accessible Australian datasets only**
to relieve key descriptive, disaster-corroboration, and outcome-sensitivity
bottlenecks without contacting external custodians or relaxing existing
scientific holds.

## Scope Boundaries

- **Geography:** Australia only (FNQ first where regional checks apply, then
  national SA3/LGA where supported).
- **Data policy:** public/open sources with archived terms and exact byte
  hashes only. No restricted downloads, credentials, or third-party outreach.
- **Indigenous Data Sovereignty (CARE):** preserve native `ILOC`/`IARE` strata,
  avoid deficit-framed comparisons, propagate suppression without
  reconstruction, and enforce a `care_governance_receipt` contract hold before
  public promotion of First Nations community/strata outputs. All external
  outreach is deferred to [roadmap.md](../../roadmap.md).

## Work Packages

### TRACK-16-PR-1 — Independent Cyclone Jasper Outage & Power Telemetry

- Ingest public UTC-timestamped regional network telemetry from **IODA**
  (Georgia Tech) and **Cloudflare Radar**, plus **NASA Black Marble
  (`VNP46A2`)** daily gap-filled VIIRS nighttime lights and **BoM** tropical
  cyclone best-track / river-gauge archives for the December 2023 Cyclone
  Jasper window (and November 2023 Optus outage context).
- Output canonical Parquet/GeoParquet tables tagged `observed` (macroscopic
  telemetry) or `derived_descriptive`, explicitly distinct from private
  carrier cell-site outage logs.

### TRACK-16-PR-2 — Broadband, UOMO Policy & Compounding-Barrier Context

- Ingest public **ACCC Measuring Broadband Australia (MBA)** quarterly open
  data (`data.gov.au`, concluded mid-2026), **NBN SIP / technology footprint**
  layers, and **ACMA UOMO / 2 GHz MSS** public consultation/spectrum records.
- Add **ABS Census 2021** compounding-barrier tables (`VEHD=0`, `ASSNP`,
  `ENGP`, age 65+, and `STRD` dwelling structure for Track 05 ITU-R P.2109
  entry-loss context) and evaluate **Overture Maps** Australia building
  footprints against existing MS/OSM inputs.

### TRACK-16-PR-3 — Higher-Sensitivity Health & Equity Outcomes

- Ingest **AIHW Regional Profiles of Mental Health Service Activity** (native
  SA3), **Services Australia** monthly MBS video-vs-telephone telehealth item
  groups, **AIHW ABDS / Disease Expenditure / Australian Atlas of Healthcare
  Variation**, and **Productivity Commission Closing the Gap Target 17**
  public tables.
- Preserve denominator, suppression, and geography vintage invariants; keep
  modal ratios distinct from individual clinical quality claims.

## Deferred / Out of Scope

- Licensed carrier coverage extracts, closed-unsent `TRACK-08` custodian/FOI
  requests, private outage logs, HILDA, Norman EQ-5D-5L individual profiles,
  and all non-Australian datasets (see [roadmap.md](../../roadmap.md)).
