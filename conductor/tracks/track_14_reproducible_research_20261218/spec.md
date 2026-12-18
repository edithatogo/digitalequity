# TRACK-14 — Research reporting and reproducibility

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does not rewrite the acceptance boundaries of archived Tracks 00–06.

- T04-F08
- T05-F04
- T06-F05

## Dependencies

Track dependencies: TRACK-10.

Source IDs refer to the [source register](../../sources.json). Each acquired release additionally needs exact bytes, source-specific terms and an admission receipt. A catalogue entry alone is insufficient.

- `ADII_DASHBOARD`
- `ABS_SEIFA2021`
- `AIHW_MBS_LOCAL`
- `SRC-G06-AIHW-PPH`

- `ABS_SEIFA_SA3_2021`

- `ADII_2025`

## Functional requirements

### Reproducible package

Produce exact source/code manifest, commands, readable findings, exclusions, dataset citations, license matrix and separate scientific limitations.

### Research report

Prepare regional and national descriptive methods/results, with causal/economic sections included only if their gates pass. Preserve current source-support uncertainties.

### Publication readiness

Prepare disclosure and community/scientific review worklist. External dataset upload, manuscript submission, DOI minting and human approval require their actual separate authority.

## Acceptance criteria

- A clean replay can regenerate local outputs from exact permitted input bytes.
- Public repository contains only code, small synthetic fixtures and compact receipts; real assets remain external.
- All claims trace to executed output or are explicitly labeled planned/unavailable.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible, legally reusable primary sources; controlled-access options remain optional where independent work can proceed. Raw public snapshots and derived data stay outside Git; only compact qualification receipts enter version control. Use fresh output directories, source hashes, native geography and explicit unknown/suppressed states. No new spend, credentials, publication or operational clinical claims.

TRACK-11, TRACK-12 and TRACK-13 outputs are optional additions; blocked studies do not hold up descriptive reporting.

