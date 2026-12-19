# Conductor review: Track 08 Vodafone qualification

## Summary

**The bounded implementation passes independent code review after fixes.**
Whole-track archival remains ineligible. The reviewer independently inspected
the final source and tests, replayed the exact actual manifest offline, reran all
56 focused tests and checked the diff for whitespace errors. The review was
read-only and covered the original Track 08 plan, project workflow and source
acceptance boundaries.

`conductor-review` authority: pinned Conductor commit
`6e8f9a860bcdd6a2c423473c12e745200688c633`. This review supplements the
[timing review](./timing-review.md) rather than replacing its immutable evidence.

## Verification checks

File — Reviewed SHA-256

- `tools/intervention_history.py` —
  `8feaad763aba0a43d00d9e230e64e32f0d612c786f2ea3b23da0072f80ec176c`
- `tests/test_intervention_history.py` —
  `4016269406a1fcc4e92a4c873a726f5e14efb87a33e23c5cde40794c84a882a4`

- `python3 -I -B tests/test_intervention_history.py`: 56 passed; no skipped or
  expected-failure cases.
- `git diff --check`: passed.
- Actual Vodafone manifest
  `aac1cc29c9ef32fce7f895be898b3be0ba2c6e4aeb99fdd06fb18202b3e24b15`: seven
  parsed, seven defective, zero source-qualified records. Independent source
  review and the retained execution helper both confirm the result.
- Actual-source helper: producer exit 0 and 30 independent assertions passed.
  Exact command, inputs, original failed-run hashes and output hash are in
  [outage execution](./outage-execution.json).
- History replay remains 17 site adjudications, 12 upper bounds, no
  commissioning intervals; its 27 assertions pass on the final producer.
  Original v1 and Optus outputs replay byte-for-byte.
- The explicit continuation and automation harness profiles pass; native
  Rust/estimator checks are separately evaluated by hosted CI.

## Findings and fixes

- **Finding** Actual export link is a provider web component
  - **Applied fix** Recognise the observed `vha-button` href as well as
    ordinary anchors
  - **Regression** Initial real-source failed receipt preserved; synthetic
    provider-button link passes
- **Finding** Stable source data could describe an event ending after the first
  capture
  - **Applied fix** Validate stable closed events against the earliest retained
    capture
  - **Regression** An event ending between the two capture times is quarantined
- **Finding** HTTP header names were handled case-sensitively
  - **Applied fix** Normalize header names; reject conflicting duplicate
    normalized names; distinguish encoded body length
  - **Regression** Lower-case length mismatch, conflicting duplicates and
    identity/gzip cases
- **Finding** Missing count categories needed explicit preservation
  - **Applied fix** Retain raw counts and distinguish unknown, not applicable,
    suppressed, zero and unallocated source text
  - **Regression** Both premises and combined-service categories covered

The earlier timing findings—conflicting intervals, lifecycle evidence preceding
first service and inflated distinct-site counts—remain fixed. No required source
or test fix remains at the reviewed hashes.

## Actual-source and archive decision

All seven actual Vodafone events lack explicit timezone information. Four stated
durations differ from diagnostic unzoned clock differences, and one publication
date precedes its outage. UTC endpoints and elapsed durations remain null. Raw
resolver names and approximate combined counts remain unchanged.

Equal captures include cache metadata and establish no independent fresh release,
complete register or outage-free observation period. Research-copy permission is
separate from unresolved analytical-use and redistribution permission. Scenario
validation stays `not_estimable`; compatible asset links and observation support
are absent. Track 08 therefore remains active and PR-3 source acceptance blocked.

## Documentation and registry reconciliation

A separate final read-only review checked 14 documentation, registry and receipt
files, 21 referenced external artifact hashes and the retained harness logs. All
Track08 links resolve; the original Conductor submodule links require its
existing pinned checkout. The 250-test total is corroborated, and the dirty
precommit verification identity is explicitly disclosed. Current source and test
hashes are unchanged. Track08 and timing acceptance remain in progress; outage
admission remains blocked. No original specification or archived receipt was
changed. No required reconciliation finding remains.
