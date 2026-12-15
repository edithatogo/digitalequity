# Review Report: Track 01 — Coverage discrepancy

## Summary

The four bounded slices are implemented, reviewed and qualified on a clean Linux x86_64 release; the real-data result is limited to source-native tile-mean screening.

## Verification Checks

- [x] **Plan Compliance**: Yes — owned contracts, one bounded source adapter, separate metric denominators, independence-aware uncertainty and portable attributable reports.
- [x] **Style Compliance**: Pass — Rust formatting and Clippy with warnings denied; existing native spatial/statistical libraries reused.
- [x] **New Tests**: Yes — independent schema cases, native geometry/import/comparison/report acceptance and parser regression.
- [x] **Test Coverage**: Bounded — Linux native stack, synthetic failure cases and one real SA2-quarter; other providers, operating systems and national completeness remain unqualified.
- [x] **Test Results**: Passed — see [exact counts and hashes](../../conductor/verification/track-01-completion.json).

## Resolved findings

| Finding | Correction and evidence |
|---|---|
| Individual failure fractions could lack a predicted-coverage dependency | Require a compatible verified map before this metric is estimable; synthetic missing/mismatched-map cases pass. |
| Requested map labels could overwrite the admitted regime/model/date | Retain the verified source tuple; reject ambiguous map identity. Runtime and independent contract checks cover relabelling. |
| Cluster labels could upgrade unknown source independence | Require explicit observed source evidence of independence. The before/after reproduction retains counts 2/3 evaluable and 1/4 unknown while removing the unsupported point estimate and interval. |
| A numeric-only export could bypass source redistribution conditions | Apply the same source-specific rights gate to numeric and geometry exports; unknown, prohibited and incompatible licences fail. |
| Portable output omitted useful network/method/support fields | Restore nonpersonal analytic identities, method, support definition and producing run; restrict group summaries to an allowlist. |
| Leading line breaks could bypass spreadsheet formula protection | Quote all CSV fields and prefix dangerous strings after control/whitespace normalization; retain canonical values. This is an encoding qualification, not a universal spreadsheet re-save guarantee. |
| Reachable quick-xml attribute-parser advisory during handoff | Pin quick-xml 0.41.0 and retain duplicate checks. See the [primary-source security addendum](xml-dependency-20261215.md); final routing and runtime-review gates pass on the patched binary. |

## Scope and methodological decisions

The frozen protocol preceded empirical comparison, after source schema and record-count inspection. It is not represented as preregistration before source collection. The verified-RTT baseline remains unknown for every real tile because this source's default latency is not established as the requested RTT measure. Alternative source-latency scenarios are named separately. Neither tile test counts nor tile device counts establish independent people or individual joint upload/latency outcomes.

Exact input/job/dependency replays reproduce canonical hashes. Permuting source rows changes the raw source hash and provenance identifiers; metric values, denominators, support and seeded uncertainty remain invariant. This distinction corrects the original plan's overbroad hash wording without weakening provenance checks.

The real-data report is qualified for local review, with no geometry export or new licence grant. Redistribution was correctly blocked because the inherited ABS publisher-terms URLs and conditional source permissions are outside the qualified compatibility matrix. Those original receipts remain unchanged; wider export requires a separately evidenced source-rights qualification. Synthetic accepted combinations qualify the optional export path.

All identified correctness findings were corrected before final qualification. The review does not claim an exhaustive security audit or qualification of deferred provider adapters.
