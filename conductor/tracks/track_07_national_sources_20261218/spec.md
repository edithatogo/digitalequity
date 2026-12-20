# TRACK-07 — National source acquisition and geography support

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T00: national geography and complete population support
- T01: additional measurement and licensed coverage sources

## Dependencies

Track dependencies: TRACK-00, TRACK-01.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `ABS_ASGS2021`
- `ABS_COUNTS2021`
- `ABS_DATAPACKS`
- `ABS_SEIFA2021`
- `ADII_DASHBOARD`
- `OOKLA_MOBILE_TILES`
- `AUDIT_NONALIGNMENT_CSV`
- `CARRIER_TIER_MAPS`

- `ABS_SEIFA_SA3_2021`

- `ABS_TERMS`

- `ADII_2025`

- `AUDIT_PLANNED_ROADS`
- `ACCC_MIR_DATA`
- `ACCC_MIR`

Additional public sources checked on 19 December 2026

- `AUDIT_PUBLIC_VIEWER`

## Functional requirements

### Source admission

Acquire freely downloadable primary-source assets with immutable hashes, exact
resource terms, dates, native geography, suppression and redistribution
decisions. Treat Hugging Face mirrors as candidates until original provenance
and per-object rights agree.

### FNQ support

Freeze a named FNQ statistical region before analysis; report complete
native-area membership and denominator coverage. Keep regional definitions
distinct from CHHHS service boundaries.

### National support

After regional checks pass, validate national source coverage and exclusions.
Never infer missing population or transform a modeled LGA index into an
observed SA3 measure.

## Acceptance criteria

- Hash tampering, incompatible geography vintages, duplicate keys and missing
  license receipts fail closed.
- Every admitted file has provider attribution and local-use/redistribution decisions.
- FNQ and national coverage have explicit denominators and source-specific omissions.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials or operational clinical
claims. The subsequent
[public dataset instruction](../../public-dataset-authorization-20261218.json)
authorises publishing verified redistributable data in the user's public
Hugging Face repositories, with separate source licences, attribution and
immutable file receipts. It supersedes the earlier publication restriction for
these datasets.
