# TRACK-14 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-14-PR-1 — Reproducible package

Prerequisites: TRACK-10.

Produce exact source/code manifest, commands, readable findings, exclusions, dataset citations, license matrix and separate scientific limitations.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Reproducible local package completed and privately retained.** Exact source/code receipts, source recovery/reacquisition, isolated replay commands and final v3 regional/national outputs are available. 68 retained external files have a byte/hash manifest and verified ZIP integrity; the 42,059,680-byte package and manifest are saved in Library. Receiving GitHub references are recorded separately.

Evidence: [current receipts](../../verification/continuation-20261218/reporting/).

## TRACK-14-PR-2 — Research report

Prerequisites: TRACK-14-PR-1.

Prepare regional and national descriptive methods/results, with causal/economic sections included only if their gates pass. Preserve current source-support uncertainties.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Descriptive methods/results drafted and source checked.** Current report separates source years, geography, denominators, suppression, missing local digital support, source rights and the population discrepancy. Causal/economic results remain unavailable.

Evidence: [current receipts](../../verification/continuation-20261218/reporting/).

## TRACK-14-PR-3 — Publication readiness

Prerequisites: TRACK-14-PR-2.

Prepare disclosure and community/scientific review worklist. External dataset upload, manuscript submission, DOI minting and human approval require their actual separate authority.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

Run `.venv/bin/python -I -B tools/publication_readiness.py` and compare the result with
[the retained worklist](../../verification/continuation-20261218/reporting/claim-review.json).
The [reviewed manifest](../../protocols/publication-review-20261218.json) binds the regional
and national receipts, missing support, timing and study limits. Updating the evidence
requires reviewing the manifest digest in the tool. Six tests include repinned input,
geography, timing, analytical permission and null-estimate refusals. Independent review
found that a replacement manifest could attest to itself. The tool now requires the
reviewed digest as well as the cross-file checks.

**Disclosure preparation passed. Release remains on hold.** Scientific and relevant community interpretation, disclosure review and publication-specific rights remain outstanding. No manuscript submission, DOI minting or public data upload has occurred.

Evidence: [current receipts](../../verification/continuation-20261218/reporting/).

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Bind the exact pair counts to both the raw replay and the reviewed summaries in `tools/publication_readiness.py`. The summary interval alone no longer describes the evidence. (7634f36)

### Review report — 18 December 2026

Version 2 of the [worklist](../../verification/continuation-20261218/reporting/claim-review.json) kept the 11 earlier input digests and added the overlap receipt. The original edition is preserved in commit 6c5538e. Independent review reconciled 12 inputs, six nested receipts and both profile sets. Six tests passed after seven initial errors. A clean replay matched byte for byte.

Pass preparation only. The package is unchanged. Disclosure, rights, community, scientific and release reviews are still pending. No sharing, DOI or submission is authorised.
