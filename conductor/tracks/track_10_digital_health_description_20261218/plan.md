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

- [x] Define and check native support, coverage and missingness with synthetic fixtures.
- [x] Implement the bounded offline join diagnostic and explicit refusal states.
- [x] Execute positive and negative acceptance checks and retain commands, hashes and evidence limits.
- [~] Obtain independent review of the diagnostic and reconcile the registry after review.


### Current acceptance — 18 December 2026

**Compatible native joins implemented; local digital association unavailable.** Exact ASGS2021 health/SEIFA joins preserve both names for three reviewed ABS truncations. No finer digital exposure, complete spatial-access denominator, linked digital-health association or composite score is available.

The [join audit](../../verification/continuation-20261218/description/join-audit.json)
replayed four public CSVs under Python 3.15.1. It matched the reviewed health
receipts and verified FNQ membership in both national tables. The 102 equal
area labels across SA3 and LGA panels yield zero eligible digital joins.
The [replay instructions and bounds](../../../docs/regional-equity.md#which-observations-can-be-compared)
explain the 24 FNQ and 1,309–1,317 national health and IRSD pairs. The precise
national overlap needs the original health rows. No clinical denominators
were recalculated.

Run `.venv/bin/python -I -B tests/test_equity_join_audit.py -v` and the
linked replay command. The initial run failed before implementation. A later
fixture exposed unchecked coverage fractions. All ten tests passed after repair, including
exhaustive missingness patterns, identifier collisions, altered source bytes,
fraction errors, zero support and refusal of a changed regional prerequisite.
Two public replays matched byte for byte. Substitution of an invalid FNQ
dashboard CSV exited 2 without emitting a result. A separate Ruby CSV
calculation counted blank shares, missing scores and common labels and
reproduced both bounds. This was a cross-check by the implementing agent.
The existing continuation profile passed 191 tests with
`make verify PYTHON=.venv/bin/python VERIFY_PROFILES=continuation` and a
fresh external `VERIFY_OUTPUT`. The first run refused a symlink in the system
temporary path. Pointing both `TMPDIR` and the output to physical paths
preserved the check. The ten new tests ran separately.
Independent review and any new source admission remain open.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.
