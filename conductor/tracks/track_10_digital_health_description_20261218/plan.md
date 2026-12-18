# TRACK-10 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-10-PR-1 — Regional analysis

Prerequisites: TRACK-07, TRACK-09.

Produce an FNQ multi-area evidence profile covering digital inclusion components, deprivation and healthcare utilisation at each source native support, with comparable published benchmarks.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Regional native health/deprivation profile passed.** 24 profiles over six FNQ SA3s; digital context remains Queensland/Australia only. Exact source identities and clinical measure denominators are preserved.

Evidence: [current receipts](../../verification/continuation-20261218/description/).

## TRACK-10-PR-2 — National execution

Prerequisites: TRACK-10-PR-1.

Require a passed regional acceptance receipt, then produce national descriptive tables and geographic gradients. Missing causal timing does not block national description.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**National native profile passed after regional acceptance.** 1,360 profiles across 340 SA3s; 43 source-missing health cells remain blank. Digital context has 44 scores at eleven published aggregate geographies. All joins and source arithmetic were independently reviewed.

Evidence: [current receipts](../../verification/continuation-20261218/description/).

## TRACK-10-PR-3 — Compatible joins

Prerequisites: TRACK-10-PR-2.

Permit linked associations only at exact native geography/vintage with adequate denominator support. Retain distinct panels when only approximate crosswalks or incompatible support exist; no composite score.

- [~] Define/check source, method and failure invariants with meaningful fixtures.
- [~] Implement bounded source/analysis contract and explicit refusal states.
- [ ] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [ ] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Compatible native joins implemented; local digital association unavailable.** Exact ASGS2021 health/SEIFA joins preserve both names for three reviewed ABS truncations. No finer digital exposure, complete spatial-access denominator, linked digital-health association or composite score is available.

Evidence: [current receipts](../../verification/continuation-20261218/description/).

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.
