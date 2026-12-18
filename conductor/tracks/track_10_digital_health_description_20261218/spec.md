# TRACK-10 — Regional and national descriptive digital health equity

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does not rewrite the acceptance boundaries of archived Tracks 00–06.

- T01: stratified descriptive analysis
- T02: complete population-supported accessibility
- T06-F04

## Dependencies

Track dependencies: TRACK-07, TRACK-09.

Source IDs refer to the [source register](../../sources.json). Each acquired release additionally needs exact bytes, source-specific terms and an admission receipt. A catalogue entry alone is insufficient.

- `ADII_DASHBOARD`
- `ABS_SEIFA2021`
- `ABS_COUNTS2021`
- `OOKLA_MOBILE_TILES`
- `AIHW_MBS_LOCAL`
- `SRC-G06-AIHW-PPH`

- `ABS_SEIFA_SA3_2021`

- `ADII_2025`

## Functional requirements

### Regional analysis

Produce an FNQ multi-area evidence profile covering digital inclusion components, deprivation and healthcare utilisation at each source native support, with comparable published benchmarks.

### National execution

Require a passed regional acceptance receipt, then produce national descriptive tables and geographic gradients. Missing causal timing does not block national description.

### Compatible joins

Permit linked associations only at exact native geography/vintage with adequate denominator support. Retain distinct panels when only approximate crosswalks or incompatible support exist; no composite score.

## Acceptance criteria

- National execution refuses a missing, changed or failed regional receipt.
- All measures display reference period, geography, unit, denominator, missingness and source type.
- No community rankings or causal narratives without scientific/community interpretation.
- Outputs remain available when causal_feasibility is false.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible, legally reusable primary sources; controlled-access options remain optional where independent work can proceed. Raw public snapshots and derived data stay outside Git; only compact qualification receipts enter version control. Use fresh output directories, source hashes, native geography and explicit unknown/suppressed states. No new spend, credentials, publication or operational clinical claims.

TRACK-08 is optional context, never a dependency that blocks description.

