# TRACK-22 — Specification: Expanded Public Australian Datasets

## Objective

Expand the empirical foundation of `digitalequity` using strictly public,
Australia-only open datasets to strengthen ITU-R P.2109 link budgets,
continuous-dose 3G shutdown exposure, socioeconomic/workforce stratification,
and FNQ Cyclone Jasper disaster-twin calibration.

## Scope Boundaries

- **Geography:** Australia only (`AU`).
- **Data policy:** Public / open data only (`emails_sent = 0`).
- **Licence separation:** `CC BY-NC-SA 4.0` assets (Ookla Open Data) are
  quarantined behind the Platinum non-commercial licence gate.
- **CARE Principles:** Native `ILOC`/`IARE` strata and suppression rules are
  preserved without reconstruction.

## Work Packages

### TRACK-22-PR-1 — ACMA Radcomms / RRL Historical Snapshots & Ookla Open Data

- Ingest per-site spectrum bands (700–3500 MHz), antenna heights/EIRP, and 3G
  850/900 MHz decommissioning dates to parameterise ITU-R P.2109 link budgets
  and continuous-dose 3G shutdown exposure.
- Register Ookla Open Data mobile/fixed tiles (`CC BY-NC-SA 4.0`) quarantined
  behind the Platinum non-commercial licence gate.

### TRACK-22-PR-2 — ABS SEIFA 2021 Suite, ADII/GSS, Health Workforce & MBS/PBS

- Ingest full ABS SEIFA 2021 indices (`IRSD`, `IRSAD`, `IER`, `IEO`) at
  SA1/SA2/SA3 plus ADII/GSS digital-ability and affordability tables.
- Ingest AIHW NHWDS workforce FTE per 100k and Services Australia monthly
  MBS/PBS video-vs-phone and mental-health telehealth item groups across
  Oct 2024 3G shutdown and Cyclone Jasper windows.
- **Deferred (not an acceptance requirement):** Healthdirect NHSD (`NHSD_FHIR`)
  remains behind its existing registration/onboarding access gate per
  `conductor/sources.md` and `conductor/roadmap.md`; legacy open GA NHSD is
  deprecated and must not be assumed open.

### TRACK-22-PR-3 — Energy Reliability, DEA Flood Extents & Emergency Retrieval

- Ingest AER / Ergon (Energy Queensland) / Powerlink public SAIDI/SAIFI feeder
  reliability summaries.
- Ingest BoM AWS + Digital Earth Australia (DEA) Sentinel-2/Landsat flood
  extents and RFDS / QLD Hospital Performance ED public summaries to calibrate
  the FNQ Cyclone Jasper twin (`emails_sent = 0`).
