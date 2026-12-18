# TRACK-07 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-07-PR-1 — Source admission

Prerequisites: TRACK-00, TRACK-01.

Acquire freely downloadable primary-source assets with immutable hashes, exact resource terms, dates, native geography, suppression and redistribution decisions. Treat Hugging Face mirrors as candidates until original provenance and per-object rights agree.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Exact-source admission passed.** ABS SA3 workbook, ABS terms and ADII report are hash-locked; all three exact public files were independently reacquired. Hash, rights, duplicate, path, type and isolated CLI refusal cases pass. Other registered source families are not implicitly admitted.

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

## TRACK-07-PR-2 — FNQ support

Prerequisites: TRACK-07-PR-1.

Freeze a named FNQ statistical region before analysis; report complete native-area membership and denominator coverage. Keep regional definitions distinct from CHHHS service boundaries.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Regional native support passed.** Six fixed ASGS2021 SA3s: 286,008 source residents, 284,295 scored and 1,713 unscored. This is a statistical region, not an HHS boundary.

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

## TRACK-07-PR-3 — National support

Prerequisites: TRACK-07-PR-2.

After regional checks pass, validate national source coverage and exclusions. Never infer missing population or transform a modeled LGA index into an observed SA3 measure.

- [~] Define/check source, method and failure invariants with meaningful fixtures.
- [~] Implement bounded source/analysis contract and explicit refusal states.
- [ ] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [ ] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**National tabular support executed; full spatial support remains.** 340 SA3s and national digital context executed after regional acceptance. The 52,913 national population discrepancy remains explicit. Complete mesh-block/crosswalk support, local digital inclusion, compatible carrier coverage and audit acquisition remain outstanding.

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

### Bounded reconciliation increment — 18 December 2026

- [x] Implement hash-locked, offline jurisdiction and four-index SEIFA reconciliation; retain unallocated residual separately.
- [x] Replay the admitted workbook after rechecking the frozen FNQ denominator; verify national scored-bin and comparator identities.
- [x] Self-review and apply fixes; 15 focused regression tests passed locally. Hosted checks and independent full-track review remain separate.

See [review and reproduction](../../../docs/reviews/track-07-reconciliation.md) and [compact receipt](../../verification/continuation-20261218/sources/track-07-reconciliation.json). The 52,913 residual is arithmetically reconciled, but its cause remains unidentified. All outstanding spatial and digital-source gates remain open; no track archive.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.
