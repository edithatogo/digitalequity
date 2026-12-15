# Review Report: Track 02 — Final archive review

## Summary

Track 02 is approved for archiving within its accepted bounded hospital-only scope: the reviewed source matches the qualified implementation, the preserved evidence remains intact, and this fresh review found no unresolved correctness, provenance, security, or source-rights blocker.

## Verification Checks

- [x] **Plan Compliance**: Yes — all four accepted slices are implemented: composed care contracts, an independent hospital facility import, native representative origins and access scenarios, and attributable local reports; national GP/pharmacy completeness, real workforce/utilization adapters, and current standard coverage tiers remain explicitly separate follow-ons.
- [x] **Style Compliance**: Pass — the changes follow the pinned general style guide and existing Rust/native-engine boundaries; the hash-matched final code-gate evidence records formatting and Clippy success, and this review made no source changes.
- [x] **New Tests**: Yes — the completed track adds independent contract cases and native importer, origin, routing, access, public-pipeline, rights, privacy, and report-replay qualification; the later aggregate corrections have focused positive and negative regressions.
- [x] **Test Coverage**: Yes for the accepted boundary — the existing 127 native checks, 86 unchanged-bundle revalidations, and eight final guard controls remain valid for the identical production source; this review added fresh contract and read-only native verification without repeating the whole pipeline.
- [x] **Test Results**: Passed — fresh Python suites pass 40 foundation, 35 connectivity, and 17 care cases; 36 additional parity cases pass against the frozen Rust CLI; three retained bundles and two complete manifests pass fresh offline validation; all 55 indexed source, runtime, executable, receipt, and output hashes match.

## Review scope and source identity

The requested review baseline is `f31e6fc640583cfa6fc37d0fa410a81f9e3e8974`, with tree `4aa66cfa34b1f3cf6203432b11d3fd3bcc3b2dc5`. It is byte-identical to receiving main `49102d9c25347ca7d5d9bd13d27a5ea551378c74`. The parent subsequently started Track 03 in separate Conductor status changes; those changes are outside this Track 02 review.

The plan's first implementation commit is `340903af25093272cbf7883b1104b6e2697d8c94`; its parent, `961eb41dd153f199ed3d9524e5b9f295fa0648ed`, anchors the historical comparison through receiving main. That range contains 33 changed files, 7,234 insertions, and 69 deletions outside Conductor, including separately reviewed Track 01 archive corrections. Review used logical chunks rather than treating the aggregate diff as one unit. The accepted care boundary covers `care_import`, `care_origins`, `care_access`, `care_report`, the owned schema/catalogue, shared validator/composition and merge changes, canonical router handoff and batching, shared report helpers, runtime/CLI dispatch, qualification drivers, and source documentation. Independent Track 01 provider work was not reopened.

All indexed production bytes match qualified source `35f4341e15abf88eb413ebd23c803e763f582ef6`. There are no production, contract, tool, or Cargo differences from that qualified commit to receiving main. This review used the preserved final executable with SHA256 `a24a8ec40883bb4d2aae4cae267840215de76959a047356291955c901df2be51` and runtime manifest SHA256 `c7254d14be16ff34297515f08350c361551631f91931279641193c38dd687f69`. No rebuild was performed.

## Correctness, source rights, and reporting boundary

The hospital adapter binds the three qualified terms snapshots to their declared licence, attribution, and redistribution metadata. It retains MyHospitals reporting-unit identity and dates, rejects duplicate identifiers/schema drift, and obtains canonical geometry only through separately admitted GDA2020 hospital footprints and a hash-bound reviewed identity mapping. Undeclared-datum API coordinates remain raw audit attributes. A point on hospital grounds does not become an entrance or capability claim. The independently verified facility package contains five selected hospitals with unknown hours, capability, verification, validity, and positional accuracy retained.

Origins retain the full population/geography key, explicit count-or-estimate basis, weight, method, and producing run. Oversized integers fail before floating conversion. Point-on-surface and centroid are explicit model choices; a centroid outside its polygon is disclosed. The router consumes exact origin IDs and facility versions, retaining graph/profile/scenario identity, snap distances, turn restrictions, and unknown/unreachable distinctions.

Access selects exact facility versions and eligible source attributes, uses a conservative minimum across the selected candidates, applies strict greater-than thresholds, and requires compatible explicit standard coverage tiers. Absent, conflicting, legacy, or otherwise incompatible coverage remains unknown. Population allocation conserves declared mass and exposes uncovered support; an all-zero crosswalk is now correctly diagnosed. Native context stays at its released area/time grain, including suppressed FTE and unavailable patient counts.

The generic contract guards enforce the disjoint access partition, complete route partition, unknown-union bounds, feasible concern marginals, and correct fraction denominators. Known unreachable support can overlap unknown coverage without becoming unknown routing. The earlier fixes are closed by their preserved before/after evidence and remain present in the identical reviewed source; no new counterexample was found in this bounded review.

The portable report preserves the producing access run, all population denominators, matched-method status, exact source vintages, and conditional rights. Threshold comparisons require otherwise-identical scientific and input identities. The allowlist excludes representative origin IDs/coordinates, route geometry, raw facility admissions, and patient identifiers. Numeric CSV receives the same redistribution controls as optional area geometry, and text fields retain the qualified CSV escaping policy. Local review cannot grant an output licence. A matched protocol is explicitly described as a byte-bound method, not proof of prospective preregistration or clinical validity.

## Fresh checks and preserved evidence

`evidence-integrity.json` verifies all 55 indexed hashes, including the two preserved evidence archives. `contract-tests.json` and its four logs record the 128 fresh contract/parity cases. `native-boundary-checks.json` and five command logs record fresh validation of the independent facility bundle, the 120-person access bundle, and the public report bundle, followed by full manifest verification of the facility and public report closures. The native verifier checks original sources, terms, dependency hashes, actual output bytes, and canonical content. The input hashes before and after these commands are unchanged.

Independent numerical reinspection confirms 120 total, 90 jointly evaluable, 50 flagged above 30 minutes, and 30 unknown, with conditional fraction 50/90. The preserved public report has 16 aggregate rows across eight declared scenarios and two selected reporting supports. Each scenario carries the selected 94-person support and an observed-zero support; all selected residents remain coverage-unknown, the joint-evaluable denominator is zero, and its fraction is null. The report explicitly limits these denominators to selected origins rather than complete SA1 enumeration.

One review-only assertion initially compared the floating crosswalk result with the exact integer 94. The actual value is `93.99999999999996`, consistent with the already-declared floating allocation tolerance. The harness was corrected to an absolute tolerance of `1e-9`; the original source integer remains 94. This was not a product failure. Successful native command logs were retained, and no production or historical evidence was changed.

## Archive recommendation and remaining conditions

Archive the completed Track 02 with its existing follow-ons and this review evidence. No production fix is required by this fresh review. Archiving does not extend source permissions or claim completeness beyond the accepted source-bounded result.

The combined real report remains local-review-only. The qualified data do not establish complete GP/pharmacy/urgent-care access, current clinical readiness, appointment availability, actual emergency response, measured video performance, electronic-prescribing safety, or regional/national prevalence. The mixed source vintages, representative points, bounded road network, and unknown standard coverage are disclosed. Broader source families, compatible current coverage, and another native platform require their own qualification.

This reviewer made no repository or Conductor edits, commits, builds, downloads, publication, remote mutation, or deletion of prior evidence. The parent owns the already-authorized archive action and any subsequent Track 03 implementation.
