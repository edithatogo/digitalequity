# TRACK-15 — Repository standards and distribution automation

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does not rewrite the acceptance boundaries of archived Tracks 00–06.

- T00: maintenance and additional-platform qualification

## Dependencies

May proceed independently of analytical tracks.

Source IDs refer to the [source register](../../sources.json). Each acquired release additionally needs exact bytes, source-specific terms and an admission receipt. A catalogue entry alone is insufficient.

- `DUCKDB_SPATIAL`
- `GEOPARQUET11`

- `REPOSITORY_STANDARDS_PINNED`

## Functional requirements

### Standards integration

Pin applicable edithatogo/repository-standards reusable workflows to an exact reviewed SHA, least permissions, and retain the existing numerical/contract CI.

### Continuation checks

Validate new adapters, track dependencies, receipts and source-contract invariants without downloading real data or invoking paid compute during routine CI.

### Deterministic harness and CI observation

The explicit 18 December 2026 request extends the existing work package with a
single local/CI verification command, the central versioned receipt schema and
the pinned central public CI failure collector. Preserve the complete current
software check inventory, immutable external evidence, nonzero missing/failed
checks and read-only observation. No persistent agent runner or source-writing
controller is commissioned. The producer pin and schema digest must agree with
the adoption manifest.

### Distribution

Document reproducible artifact/replay routes and Linux qualification; other operating systems require actual native tests. Code licensing is an explicit owner decision; do not invent a license.

## Acceptance criteria

- No mutable third-party action references, Qodo, duplicate integrator or automated merge/security bypass.
- Existing contract and estimator CI continue to pass.
- Required checks and exact PR head are observed before merge.
- Dependency/community controls requiring unavailable owner choices are recorded honestly.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible, legally reusable primary sources; controlled-access options remain optional where independent work can proceed. Raw public snapshots and derived data stay outside Git; only compact qualification receipts enter version control. Use fresh output directories, source hashes, native geography and explicit unknown/suppressed states. No new spend, credentials, publication or operational clinical claims.

