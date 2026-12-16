# Implementation plan: AIHW PHC19 GP outcome source admission

## Slice TRACK-06-MEDICARE-PR-1

**Owner:** root coordinator, delegated source/runtime work and independent review.
**Prerequisites:** TRACK-06-PR-1, TRACK-06-PR-2 and
TRACK-06-INVENTORY-VERIFY-PR-1. **Base:**
`3bac343deedb7b465ac0d12e52643d68ed58c8d4`.
**Inputs:** acquired PHC19 ZIP/terms, canonical native SA3 areas and pinned runtime.
**Outputs:** eight canonical outcome observations, source selection/record links
and a verified ordinary import bundle. No GP analytical panel or effect report.
Local implementation commits are retained in the external source-history bundle;
receiving GitHub identities are recorded separately.

### Phase 1: Exact source mapping and implementation

- [x] Write meaningful failing source/numeric/grid checks and retain evidence.
      Extractor tests failed before implementation; four Rust positive tests
      failed on unimplemented admission after the build-cache space correction.
      The earlier disk-exhaustion build failure is not counted as test evidence.
- [x] Implement bounded source extraction and separate native GP admission
      (`41c93d4`), with exact member/source/terms pins and companion provenance.
- [x] Run formatting, lints and focused checks: 254 Rust library tests, 22
      extractor tests, 48 existing outcomes contract tests, formatting and
      Clippy for all targets with warnings denied pass on the final mapping.
- [x] Phase verification: independently inspect behaviour against source/spec.
      The [qualification receipt](../../verification/track-06-medicare/qualification.json)
      identifies exact code, source and executed evidence.

### Phase 2: Native/public qualification and documentation

- [x] Provision and verify the necessary native runtime; build clean `41c93d4`.
      Record executable/runtime identities and replay the two-area ABS producer.
- [x] Run the actual offline CLI: all 31 synthetic and eight public cases pass.
      All nine accepted outputs have verified manifests and clean build identity;
      thirty expected refusals preserve inputs and publish no accepted output.
- [x] Compare all twelve selected real cells and eight canonical/physical Parquet
      rows independently, including source and companion record provenance.
- [x] Verify existing PPH compatibility: all 25 native import/panel cases pass.
      This does not rerun public PPH effects or qualify a new estimator.
- [x] Reconcile the current source register and document methods/discrepancies.
      Preserve all 98 other source entries and historical acquisition counters.
- [x] Phase verification: preserve source-specific rights and empirical limits.
      Source import does not supply telehealth modalities or operational exposure.

### Phase 3: Review, archive and receiving gate

- [x] Independent review and verified correction MED-R01: retain an unknown
      publication timestamp separately from report update and index dates.
      The real native import verifies this distinction; invented publication is
      refused. No production finding remains.
- [x] Reconcile metadata, plan, dependency graph and registry; archive this slice.
- [x] Preserve all 205 historical archive/verification files and Conductor pin
      `6e8f9a860bcdd6a2c423473c12e745200688c633`.
- [x] Phase verification: see the [review report](../../../docs/reviews/track-06-medicare.md),
      [review receipt](../../verification/track-06-medicare/review.json) and
      [completion receipt](../../verification/track-06-medicare/completion.json).
      Original T06-F01–F05 remain open; the PPH result remains `not_estimable`.

## Receiving delivery

The user authorised publication, fixes, conflict resolution, merge and pruning.
Inspect exact receiving-head CI, comments and mergeability; resolve findings,
merge with an expected-head lease, verify main checks and prune the merged branch.
The PR and separate final delivery artifact record these actual outcomes. This
local archive does not invent a future merge hash or receiving check result.
