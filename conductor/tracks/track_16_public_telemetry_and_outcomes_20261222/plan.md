# TRACK-16 — Plan

Status: **completed** (Wave 1: `TRACK-16-PR-1` completed; Wave 2: `TRACK-16-PR-2` and `TRACK-16-PR-3` completed).

## Slice 1 — `TRACK-16-PR-1`: Cyclone Jasper Public Telemetry (Wave 1)
- [x] Add hash-locked offline ingestion helpers and synthetic tests for IODA,
  Cloudflare Radar, NASA Black Marble `VNP46A2`, and BoM best-track/gauge data
  covering Cyclone Jasper (Dec 2023).
- [x] Preserve UTC timestamps, spatial support, cloud/gap flags, and explicit
  separation from carrier tower-outage logs (`TRACK-08`/`TRACK-12`).
- [x] Retain external snapshot receipts outside Git and verify offline replay.

## Slice 2 — `TRACK-16-PR-2`: Broadband, UOMO & Compounding Barriers (Wave 2)
- [x] Ingest ACCC MBA quarterly archive and NBN SIP/technology footprints on
  native geography as fixed-broadband substitution controls.
- [x] Register ACMA UOMO / 2 GHz MSS public policy records for `TRACK-19`.
- [x] Ingest ABS Census 2021 `VEHD`, `ASSNP`, `ENGP`, age 65+, and `STRD`
  counts (preserving 2021 Census vintage separately from ERP denominators) plus
  Overture Maps Australia footprint comparison note.

## Slice 3 — `TRACK-16-PR-3`: Higher-Sensitivity Health & Equity Outcomes (Wave 2)
- [x] Ingest AIHW Regional Profiles of Mental Health (native SA3) and Services
  Australia monthly MBS video-vs-telephone item groups.
- [x] Ingest AIHW ABDS / Disease Expenditure / Atlas of Healthcare Variation
  public reference tables (distinct from preference-based EQ-5D-5L utilities).
- [x] Ingest Productivity Commission Closing the Gap Target 17 public tables
  with structural CARE safeguards (`care_governance_receipt` hold for public
  community/strata promotion; zero external outreach).
