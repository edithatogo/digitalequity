# TRACK-13 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-13-PR-1 — Evidence protocol

Prerequisites: TRACK-01, TRACK-02, TRACK-03, TRACK-05, TRACK-07, TRACK-09.

Specify paired indoor/outdoor upload and verified RTT, network/device/time context, reference travel observations and consent/rights without inventing measurements.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [ ] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Draft evidence protocol under review.** The [offline checker](../../../docs/calibration-protocol.md) verifies locked public-use declarations, matched indoor/outdoor upload and round-trip timing, observed trip timing and disjoint spatial and temporal assignments. The [qualification receipt](../../verification/continuation-20261218/calibration/qualification.json) covers synthetic cases only. Independent review, dependency qualification and registry reconciliation remain open. No real observations or empirical validation are claimed.

## TRACK-13-PR-2 — Calibration

Prerequisites: TRACK-13-PR-1.

Fit only to supported empirical measurements, freeze spatial/temporal holdouts and compare against the current uncalibrated baseline.

- [!] Define/check source, method and failure invariants with meaningful fixtures.
- [!] Implement bounded source/analysis contract and explicit refusal states.
- [!] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [!] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Calibration blocked by measurements.** No admitted paired indoor/outdoor or reference-travel dataset supports calibration. Current building/terrain/entry-loss scenarios remain explicitly uncalibrated.

## TRACK-13-PR-3 — Validation

Prerequisites: TRACK-13-PR-2.

Report residuals, uncertainty, sample/independence coverage and leakage checks. Retain scenario-only scores until independent validation succeeds.

- [!] Define/check source, method and failure invariants with meaningful fixtures.
- [!] Implement bounded source/analysis contract and explicit refusal states.
- [!] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [!] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Independent empirical validation blocked.** Require spatial/temporal holdouts, residual and uncertainty assessment, sample independence and leakage checks. No validated service score is emitted.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.
