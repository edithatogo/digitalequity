# TRACK-07 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-07-PR-1 — Source admission

Prerequisites: TRACK-00, TRACK-01.

Acquire freely downloadable primary-source assets with immutable hashes, exact
resource terms, dates, native geography, suppression and redistribution
decisions. Treat Hugging Face mirrors as candidates until original provenance
and per-object rights agree.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### Current acceptance — 18 December 2026

**Exact-source admission passed.** ABS SA3 workbook, ABS terms and ADII report
are hash-locked; all three exact public files were independently reacquired.
Hash, rights, duplicate, path, type and isolated CLI refusal cases pass. Other
registered source families are not implicitly admitted.

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

## TRACK-07-PR-2 — FNQ support

Prerequisites: TRACK-07-PR-1.

Freeze a named FNQ statistical region before analysis; report complete
native-area membership and denominator coverage. Keep regional definitions
distinct from CHHHS service boundaries.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### PR 2 acceptance on 18 December 2026

**Regional native support passed.** Six fixed ASGS2021 SA3s: 286,008 source
residents, 284,295 scored and 1,713 unscored. This is a statistical region, not
an HHS boundary.

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

## TRACK-07-PR-3 — National support

Prerequisites: TRACK-07-PR-2.

After regional checks pass, validate national source coverage and exclusions.
Never infer missing population or transform a modeled LGA index into an
observed SA3 measure.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Review the admitted outputs against independent source checks, apply
  fixes and reconcile registry and receipts.

### PR 3 acceptance on 18 December 2026

**National support verified for the admitted releases.** Native ASGS2021
parents and counts verified. Both public releases verified. ADII 2024 covers
545 provider areas with four withheld cells. Audit CSV and standard-compatible
licensed carrier extract remain unavailable. The 52,913-person SEIFA residual
stays unallocated. See the
[release review](../../../docs/reviews/track-07-national-sources.md).

Evidence: [current receipts](../../verification/continuation-20261218/sources/).

### Bounded reconciliation increment — 18 December 2026

- [x] Implement hash-locked, offline jurisdiction and four-index SEIFA
  reconciliation; retain unallocated residual separately.
- [x] Replay the admitted workbook after rechecking the frozen FNQ denominator;
  verify national scored-bin and comparator identities.
- [x] Self-review and apply fixes; 15 focused regression tests passed locally.
  Hosted checks and independent full-track review remain separate.

See [review and reproduction](../../../docs/reviews/track-07-reconciliation.md)
and
[compact receipt](../../verification/continuation-20261218/sources/track-07-reconciliation.json).
The 52,913 residual is arithmetically reconciled, but its cause remains
unidentified. The later increments below cover native geography and the
provider dashboard.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## National geography increment — 18 December 2026

- [x] Implement exact ABS source/terms locks and native MB→SA1→SA2→SA3/state reconciliation.
- [x] Preserve special-purpose support, missing dwellings, Outside Australia
  and perturbed count differences.
- [x] Execute final-code FNQ then national runs with
  receipt/code/runtime/output binding.
- [x] Independently verify original source relationships/counts and
  source-polygon validity.
- [x] Apply review fixes for output containment, runtime provenance and
  all-missing dwelling summaries; 21 focused checks pass.
- [x] Publish verified derived tables in public Hugging Face storage and retain
  immutable receiving identities.

See [native geography guide](../../../docs/track-07-geography.md),
[independent review](../../../docs/reviews/track-07-geography.md), and the
exact
[national receipt](../../verification/continuation-20261218/sources/track07-geography-national.json).
This closes native-code geography/population support; it leaves carrier and
audit source admission open. Full-track review and archive follow the actual
remaining source gates.

## Final national source checks

- [x] Replay the 2024 dashboard in provider geography for FNQ before Australia.
- [x] Verify separate public releases and retain file identities.
- [x] Verify the treatment of missing audit and standard-compatible carrier data.

Verified [release identities](../../verification/continuation-20261218/sources/track07-public-releases.json)
and [methods](../../../docs/track-07-digital-inclusion.md) document both tables.
The [source decisions](../../verification/continuation-20261218/sources/track07-remaining-source-gates.json)
keep the following requirements explicit.

- [!] Admit the original national audit CSV with source-specific terms and
  verified road categories.
- [!] Admit permitted carrier tiers with explicit model and standard evidence.
- [!] Independently review the complete national slice after both sources pass
  and reconcile the archive.

Keep this track open for those two sources. Independent descriptive work may
use the accepted receipts.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Reject mixed survey releases in `tools/mobile_audit_support.py` at the
  release index. High risk of inflating the survey denominator. (36939c5)

### Review report — 18 December 2026

Four mixed-release cases reproduced the error before the fix. All five tests in
`tests/test_mobile_audit_support.py` passed after the fix. Each input must
cover one release and case keys must still belong to the surveyed frame.

The
[ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)
describes the 31 January inventory, before the 30 June mapping change. It
cannot establish coverage under the later standard. The
[audit route plans](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage)
and
[non-alignment cases](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)
provide neither the complete observed frame nor an all-road denominator.

Keep open pending the permitted full survey and compatible carrier tiers. No
new source or rights admitted.

## Review fixes and mobile sources, 19 December 2026

- [x] Download the original audit CSV in Chrome. Record incomplete file
  verification separately.
- [x] Request the release definitions and terms, and a no-cost
  standard-compatible carrier extract.
- [x] Record the map change date and distinguish the displayed models from the
  September comparator.
- [x] Publish and check the public source catalogue and local browser checker
  at immutable Hub revisions.
- [x] Bind SEIFA outputs to the regional and national execution receipts and
  check both release manifests.
- [x] Add offline inventory checks and synthetic fixtures to the continuation
  profile in `f5c7e1715937`.
- [x] Bind the September CSV to two matching acquisitions and verify its field structure.
- [!] Confirm permitted uses and validate both mobile sources before final
  review and archive.

The [review](../../../docs/reviews/track-07-mobile.md) and
[updated evidence](../../verification/continuation-20261218/sources/track07-mobile-review.json)
supplement the earlier decisions.
No mobile observations or model geometries were admitted. Analysis row counts
remain unknown.

### Structural review, 19 December 2026

- [x] Check the two acquisitions, date fields, duplicate keys and ring
  syntax. Independent review and 11 tests passed at `45de653`.
- [x] Preserve the feedback and prediction conflict in the
  [source receipt](../../verification/continuation-20261218/sources/track07-september-structure.json).
  Both parsers matched the file inventory. A third reader verified the
  structural findings.
- [!] Track 07 PR-3 remains blocked on use terms, a verified road frame,
  comparator definitions and permission for a compatible carrier model.
  The 7,180 source records supply no analysis denominator.

### Route and carrier comparison on 19 December 2026

- [x] Verify 20 [public metadata and inventory responses](../../verification/track-07-20261219/routes/qualification.json).
  All four layer counts match their distinct object IDs. Six fixtures
  and three source tests passed on each platform with identical outputs.
- [x] Separate the planning viewer's January 2025 coverage from the
  September cases. The [ACCC changes](https://www.accc.gov.au/by-industry/telecommunications-and-internet/telecommunications-industry-record-keeping-and-reporting-rules/audit-of-telecommunications-infrastructure-assets-record-keeping-rules/2026-amendments-to-record-keeping-rules)
  first apply to the 31 January 2027 reference date. They require Good,
  Moderate and Basic maps. They do not establish an observed fourth class.
- [!] PR-3 still needs permission and matched observation, road and
  prediction records. No absent tier or unsurveyed length is imputed.

### Historical map editions on 19 December 2026

- [x] Verify all 171 catalogue entries by type, including 115 combined
  maps, 25 band archives and 29 site files. Keep the guide and letter
  separate. Inspect two Optus site files and four 3G maps. The
  [offline checks](../../verification/track-07-20261219/carrier-maps/qualification.json)
  reproduced identical results on both platforms. All 27 changed,
  missing or linked file checks failed as required.
- [x] Test whether distinct legend counts identify sites. The two
  2026 maps and site file all have 115 distinct values. For 2025,
  the outdoor map has 224 and the external antenna map has 226,
  against 158 site identifiers. No common key is established.
- [x] Inspect each inner boundary. Reading only its first ring would
  omit 15,335 rings outdoors and 25,703 for external antennas in
  the 2025 files. The two 2026 files show no such grouping.
  This check covers one schema rule. It cannot validate topology.
- [!] Both January inventories predate the June 2026 mapping standard.
  PR-3 still needs the audit's actual driving frame, exact comparison
  editions and permission for a compatible carrier layer.

## Public evidence and verification follow-up, 19 December 2026

- [x] Test independent route and carrier evidence against the drive
  audit dates, permitted uses and denominator.
- [x] Check 7,180 records against the date of the viewer change.
  Grouping by shape alone gave five prediction disagreements and
  grouping by tile gave eight. The joint check gave none, but three
  feedback contradictions remain. A later viewer cannot date the
  underlying predictions.
- [!] PR-3 needs the road survey frame, definitions, prediction edition,
  compatible carrier extract and permission for the intended use.

[Verification files](./index.md#evidence-follow-up)

## September file and public catalogue, 20 December 2026

- [x] Check the September edition against independent inventories and publish
  its file identity.
- [x] Verify both [file structure](../../verification/continuation-20261218/sources/track07-september-structure.json)
  and [comparison evidence](../../verification/track-07-20261219/vintages/verification.json)
  against their pinned inputs. Reuse the existing checks from the parallel review.
- [x] Verify all five [public catalogue files](../../verification/continuation-20261218/sources/track07-mobile-catalogue.json)
  after publication. Test changed identities, unsupported rights and extra
  local payloads.
- [!] Obtain definitions for the three contradictory feedback records, the complete
  survey frame, row-specific prediction editions and use terms. Obtain and qualify
  the authorised carrier extract. Keep TRACK-07-PR-3 open for these and the
  final review.

## Route and carrier evidence, 20 December 2026

- [x] Verify the survey support, route and historical carrier checks in
  offline CI.
- [x] Check all four planned route counts against the independent [route review](../../verification/track-07-20261219/routes/README.md)
  and the September receipt. Retain the distinction between planned and
  surveyed routes.
- [x] Reconcile [historical map](../../verification/track-07-20261219/carrier-maps/qualification.json)
  ring counts and verify that neither edition qualifies as a
  standard-compatible layer.
- [x] Exercise the corrected mixed-release check and preserve unmatched and
  unknown cases.
  See the [integration review](../../../docs/reviews/track-07-mobile.md#road-and-carrier-integration-review-20-december-2026).
- [!] No survey frame, row-specific prediction version or permission has been
  established by these checks.
  Leave TRACK-07-PR-3 and final archive open.
