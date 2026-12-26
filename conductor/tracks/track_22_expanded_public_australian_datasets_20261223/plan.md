# TRACK-22 — Plan

Status: **in_progress** (public-data-first, Australia-only).

## Slice 1 — `TRACK-22-PR-1`: ACMA RRL Snapshots & Ookla Open Data
- [x] [Match the ACMA terms and format dictionary](../../verification/track22-telecom-20261226/README.md#acma)
  to the historical receipt. Keep technical archive access separate and
  exclude client information.
- [ ] Capture ACMA Radcomms / RRL historical snapshots with 700–3500 MHz site
  parameters and 3G 850/900 MHz decommissioning dates.
- [x] [Register the Ookla Q1 2025 mobile and fixed versions](../../verification/track22-telecom-20261226/README.md#speedtest-by-ookla)
  behind the Platinum non-commercial licence gate. Two trusted runs
  agreed on the SHA-256 receipts. Keep both global objects out of
  analytical and publication layers.

- [~] Verify [six January site editions](../../../docs/archive-packet-checks.md#carrier-annual-editions)
  from Track 08 as an independent schema check for the shutdown study.
  Do not substitute annual deployment metadata for ACMA technical records,
  service dates or local 3G reliance.

## Slice 2 — `TRACK-22-PR-2`: SEIFA 2021, ADII/GSS, Workforce & MBS/PBS
- [x] Reproduce the locked ADII 2025 report at its published geography.
  [Both hosted runs](../../verification/public-replay-20261226/README.md)
  matched. Keep the dashboard and remaining source requirements separate.
- [~] Ingest ABS SEIFA 2021 (`IRSD`, `IRSAD`, `IER`, `IEO`) at SA1/SA2/SA3 and
  ADII/GSS digital-ability/affordability tables.
  - [~] Recheck the [2024 ADII dashboard](../../../docs/adii-regional-replay.md)
    at its registered Queensland and Far North Queensland support.
    Keep these modelled labels separate from the report and GSS.
- [~] Ingest AIHW NHWDS FTE/100k and monthly Services Australia MBS/PBS
  telehealth item groups across target windows (Healthdirect `NHSD_FHIR`
  remains deferred behind its existing access gate in `sources.md`).
  - [~] Check the [Services Australia catalogue](../../../docs/archive-packet-checks.md#medicare-processing-months)
    for monthly item listings around December 2023 and October 2024.
    Retain the separate service-date, item, attribution and denominator
    requirements. No item file or clinical interpretation follows.

## Slice 3 — `TRACK-22-PR-3`: Energy Reliability, DEA Floods & ED Calibration
- [~] Ingest AER / Ergon / Powerlink public SAIDI/SAIFI reliability tables.
  Begin with the [Ergon 2023–24 workbook screen](../../../docs/archive-packet-checks.md#ergon-energy-reliability-workbook).
  Withhold estimates pending source, rights, denominator and readback review.
- [~] Ingest BoM AWS, DEA Sentinel-2/Landsat flood extents, and RFDS / QLD ED
  public summaries to ground Cyclone Jasper twin calibration.
  Check [Queensland ED catalogue support](../../../docs/archive-packet-checks.md#queensland-ed-quarterly-catalogue)
  for the Jasper quarter and three comparison periods first. Keep
  attendance estimates and calibration on hold.
  - [~] Recheck the [Jasper Landsat catalogue](../../../docs/archive-packet-checks.md#jasper-landsat-catalogue)
    against the frozen primary and technical control windows. Keep missing
    imagery, pixel support, flood extent and calibration distinct.
    - [~] After two sets of five HTTP 302 responses, check a single
      publisher HTTPS handoff for these five locked searches. Keep the
      changed product guide as a separate failure.
  - [~] Recheck the fixed field dictionary after the same HTTP 302
    on two trusted runs. Allow one HTTPS handoff only for this object.
    Require the original length and digest before reading the catalogue.
