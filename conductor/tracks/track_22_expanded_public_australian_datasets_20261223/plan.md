# TRACK-22 — Plan

Status: **in_progress** (public-data-first, Australia-only).

## Slice 1 — `TRACK-22-PR-1`: ACMA RRL Snapshots & Ookla Open Data
- [~] Check the historical terms and format dictionary using the
  [Track 00 checks](../../../docs/archive-packet-checks.md#track-00-checks).
  Keep technical archive access separate and exclude client information.
- [ ] Capture ACMA Radcomms / RRL historical snapshots with 700–3500 MHz site
  parameters and 3G 850/900 MHz decommissioning dates.
- [~] Register Ookla Open Data tiles (`CC BY-NC-SA 4.0`) behind the Platinum
  non-commercial licence gate with SHA-256 provenance receipts.
  [Check the two Q1 2025 editions](../../../docs/ookla-quarter.md) on
  trusted main and retain the version and digest comparisons without
  transferring measurements or promoting the global objects.

## Slice 2 — `TRACK-22-PR-2`: SEIFA 2021, ADII/GSS, Workforce & MBS/PBS
- [x] Reproduce the locked ADII 2025 report at its published geography.
  [Both hosted runs](../../verification/public-replay-20261226/README.md)
  matched. Keep the dashboard and remaining source requirements separate.
- [ ] Ingest ABS SEIFA 2021 (`IRSD`, `IRSAD`, `IER`, `IEO`) at SA1/SA2/SA3 and
  ADII/GSS digital-ability/affordability tables.
- [ ] Ingest AIHW NHWDS FTE/100k and monthly Services Australia MBS/PBS
  telehealth item groups across target windows (Healthdirect `NHSD_FHIR`
  remains deferred behind its existing access gate in `sources.md`).

## Slice 3 — `TRACK-22-PR-3`: Energy Reliability, DEA Floods & ED Calibration
- [~] Ingest AER / Ergon / Powerlink public SAIDI/SAIFI reliability tables.
  Begin with the [Ergon 2023–24 workbook screen](../../../docs/archive-packet-checks.md#ergon-energy-reliability-workbook).
  Withhold estimates pending source, rights, denominator and readback review.
- [ ] Ingest BoM AWS, DEA Sentinel-2/Landsat flood extents, and RFDS / QLD ED
  public summaries to ground Cyclone Jasper twin calibration.
