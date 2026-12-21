# TRACK-13 — Empirical indoor, connectivity and travel calibration

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T05-F01
- T05-F02
- T05-F03
- T05-F04
- T03: denser/adaptive route sampling

## Dependencies

Track dependencies: TRACK-01, TRACK-02, TRACK-03, TRACK-05, TRACK-07, TRACK-09.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `OOKLA_MOBILE_TILES`
- `AUDIT_NONALIGNMENT_CSV`
- `MLAB_NDT`
- `SRC-G05-ITU2109`
- `SRC-G05-ELVIS`
- `SRC-G05-OSM-BUILDINGS`
- `OSRM_LOCAL`
- `BITRE_HEAVY_SPEEDS`
- `TMR_CAIRNS_2014`
- `TMR_CAIRNS_2022`
- `RTR_MOBILE_AGGREGATES`
- `BCC_CORRIDOR_TIMES`

Additional public sources checked on 19 December 2026

- `QLD_TMR_PRIORITY_LINKS`
- `DESRAIL_DEPOSITS`
- `QLD_SEGMENT_STUDY`
- `UNSW_NATURALISTIC_DRIVING`
- `TRANSLINK_CNS_PRODUCTS`
- `UMLAUT_MOBILE_AU_2026`

Additional 20 December 2026 source qualifications, **acquired but not admitted**:

- `CCI_OTA_SRSRAN`
- `UCI_GOTRACK_354`

These source releases are held because identity, timing, rights, relevance and
independent validation support have not passed. Their original receipt and
methodology are in the [Track 13 measurement report](../../verification/track-13-20261220/README.md).
No calibrated score is authorised.

## Functional requirements

### Evidence protocol

Specify paired indoor/outdoor upload and verified RTT, network/device/time
context, reference travel observations and consent/rights without inventing
measurements.

### Calibration

Fit only to supported empirical measurements, freeze spatial/temporal holdouts
and compare against the current uncalibrated baseline.

### Validation

Report residuals, uncertainty, sample/independence coverage and leakage checks.
Retain scenario-only scores until independent validation succeeds.

## Acceptance criteria

- Building structure is never substituted for measured materials or entry loss.
- Crowdsourced tile means are not independent devices or population prevalence.
- Calibration requires holdout evidence and produces null validated scores when
  unavailable.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials, publication or
operational clinical claims.
