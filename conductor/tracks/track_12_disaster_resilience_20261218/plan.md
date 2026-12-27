# TRACK-12 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-12-PR-1 — Hazard extension

Prerequisites: TRACK-03, TRACK-04, TRACK-07, TRACK-08, TRACK-09.

Admit additional openly reusable flood/hazard products with extent, CRS,
temporal coverage, nodata and source uncertainty.

- [x] Define/check source, method and failure invariants with meaningful
      fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Extend event and baseline support beyond the single-scene check.
- [x] Independently review, apply verified fixes and reconcile
      registry/receipts.

### Current acceptance — 18 December 2026

**In progress.** One final DEA Landsat scene spanning the Cairns selection
rectangle passed offline source and native raster checks. Two readers agreed on
the complete quality partition. The
[scope and replay](../../verification/continuation-20261218/hazards/README.md)
and
[receipt](../../verification/continuation-20261218/hazards/qualification.json)
cover this scene only. A single water observation cannot establish an event,
regional exposure or service disruption. Additional products, event and
baseline windows, land and island support, population conservation and
scientific review remain open.

### Hazard slice accepted on 19 December 2026

**PR-1 is complete for hazard support.** The
[paired checks](../../verification/track-12-20261219/README.md)
use gauging stations and a separate radar product in fixed event and
comparison windows. Twelve of 21 stations met the primary screen. Allowing
fair quality raised this to 16. Retain the disagreements with published
gauge accounts. Radar classifications at 189,980 centres supported both
windows. Of these, 6,614 changed from no detection to detection.
The selection includes sea. Its counts measure product classifications.

The projected storm-tide scenario is separate from the event observations.
Review exposed a self-crossing ring that a signed-area check could miss.
The topology fix at `4eb8e05` refused the constructed cases and accepted
all 3,511 real features without repair. The
[native replays](../../verification/continuation-20261219/native-replays.json)
agree on both platforms. Land, island and population support belong to
PR-3. The earlier Landsat and control limitations still apply.

## TRACK-12-PR-2 — Empirical validation

Prerequisites: TRACK-12-PR-1.

Link actual event/outage/closure observations to supported
sites/roads/facilities; do not infer power/backhaul dependencies from
geographic proximity.

- [x] Separate status, forecast and restoration. Check missing inputs,
  repeated reports, dates and named limits with positive and negative cases.
- [x] Match the closed stretch to the controlled reopening at corridor scale.
  Keep service observations and electricity counts at their published units.
- [x] Replay the locked inputs on macOS and Linux. Retain methods and
  source fingerprints in the
  [road check](../../verification/track-12-20261219/road-window/verification.json).
- [x] Review the clock claims against the source dates and the two PDF
  readers. Preserve the earlier failed checks and limits below.
- [!] Verify geolocated segments and incident coverage, first access,
  unrestricted restoration and matched service or provider histories.
  Road access gives no evidence of backhaul or power topology.

### PR 2 acceptance on 18 December 2026

**Empirical event validation blocked.** Complete permitted outage/closure
histories, compatible asset identity, observation coverage, restoration and
power/backhaul topology are not available. A provider webpage preview does not
qualify validation.

## TRACK-12-PR-3 — Regional resilience

Prerequisites: TRACK-12-PR-2.

Run regional exposure and sensitivity analyses with complete supported
population; empirical person-hour/reliability estimates require observed outage
and restoration support.

- [x] Verify transition, boundary, spatial support and missingness rules.
- [x] Implement regional radar sensitivity with all blocks retained.
- [x] Run synthetic and native checks on both platforms. Review and fix
  invalid assignments on unavailable cells and record loss of support.
- [!] Link eligible PR-2 observations to time-specific population and
  travel support before the empirical resilience review.

### PR 3 acceptance on 18 December 2026

**Regional empirical resilience remains blocked.** Existing exposure/scenario
workflows remain accepted. Empirical reliability/person-hours and corridor
denominators require the sources above and compatible facilities/population
support.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Reject Boolean catalogue counts, incomplete scene identifiers and
  disagreement on eligibility between search windows in
  `tools/jasper_water.py`. Medium risk of accepting invalid observations.
  (6b244f6)

### Review report — 18 December 2026

The
[Jasper check](../../verification/continuation-20261218/hazards/jasper/qualification.json)
passed 13 unit and two native tests after 31 failing subcases and one error. No
matching Landsat water scenes covered the selected rainfall dates. Two readers
agreed across six later rasters. Each of three control pairs had zero shared
usable cells out of 654,718 centres.

Keep open for observable event and baseline support and remaining hazard
products. Missing imagery cannot establish a dry site, an outage or a
resilience effect. The Bureau chronology was readable online but direct
retrieval returned 403.

### Integration review on 19 December 2026

- [x] Preserve the 27 km named closure, the reopening forecast and the
  confirmed reopening as distinct records. The
  [source review](../../verification/track-12-20261219/review.md)
  prevents annual road volumes from becoming traffic lost.
- [x] Check the
      [QRA draft](../../verification/track-12-20261219/restoration/README.md)
  once across its two addresses. Correct the comparison window label
  and enforce alternate reader diagnostics at `357adad`.
- [!] PR-2 lacks a continuous, matched incident and restoration series.
  Aggregate electricity supply by 24 December may include generation.
  Mobile service restoration and permanent repairs remain unknown.
- [!] PR-3 cannot assign lost person-hours or reliability from the
  observed milestones, gauge maxima or radar classifications.

### Regional observation support on 19 December 2026

- [x] Freeze the
      [supplemental protocol](../../verification/track-12-20261219/support/protocol.json)
  before reading the geographic comparison. The earlier rectangle totals
  were known. Reconcile all 5,085 Mesh Blocks and 285,701 published usual
  residents. Keep water, zero-population and outside blocks in the ledger.
- [x] Inspect the
      [six sensitivity checks](../../verification/track-12-20261219/support/README.md).
  Under the primary rules, 865 blocks had a stable paired centre. With an
  additional boundary cell this fell to 642. All 19 Torres Strait Islands
  SA2 blocks were outside the rectangle. Independent review confirmed
  the datum fix and the original denominator. All five native checks
  passed again on Linux x86_64 under Rosetta.
- [!] The 67,885 residents counted in whole blocks with a paired centre
  do not establish where residents were inside each block. PR-3 still
  lacks individual exposure and linked service disruption observations.

### Fixed and mobile service observations on 19 December 2026

- [x] Match the
      [technical passages](../../verification/track-12-20261219/service-windows/verification.json)
  in both updates. Separate the December 2023 event, temporary fibre
  repair in March 2024, service reported during May 2024 fieldwork and
  publication in May 2025.
  Mobile service remained intermittent. No precise switch time is assigned.
- [x] Replay the nine tests and the offline extraction on macOS and Linux.
  Poppler produced identical results. MuPDF on macOS and PDFium on Linux
  independently located all 29 passages. The strict Linux MuPDF check
  failed on colour support and a damaged structure tree in the older
  report. The
  [record](../../verification/continuation-20261219/native-replays.json)
  retains that failure separately.
- [!] PR-2 still lacks matched provider logs and the first and permanent
  restoration times. PR-3 cannot infer continuity, exposure or reliability.

### Regional sensitivity on 19 December 2026

- [x] Verify the
      [sensitivity comparison](../../verification/track-12-20261219/sensitivity/README.md)
  against the original pixel grid. For a single eligible centre,
  865 blocks had an observation opportunity. Requiring a complete
  two-by-two square reduced this to 427. The other 4,658 remain unknown
  under the square rule. Ten and eight blocks respectively included the
  transition. Both blocks that lost it still had eligible squares.
- [x] Confirm the same report on both platforms with eight synthetic
  and five native checks each. Reject missing prior qualification.
- [!] The two-date screen cannot establish affected residents, duration
  or connectivity. PR-2 and the empirical part of PR-3 remain blocked.

## Public evidence and verification follow-up, 19 December 2026

- [x] Separate reported restoration from planned works and aggregate
  reporting. Verify geographic and temporal coverage.
- [x] Separate the two December storms in the carrier submission.
  Jasper affected 72 mobile sites. The separate power count covers 90
  network sites. The 358 and 373 figures concern the later storm.
  Keep the 33 days of Palmerston works distinct from the 50 and 38
  days measured from publication of the closure reports.
- [!] PR-2 needs dated, linked recovery logs. The 585 exclusion entries
  across 326 electricity event IDs cannot supply telecom restoration.
  PR-3 requires matched transport and population exposure.

[Verification files](./index.md#evidence-follow-up)

## Healthcare recovery evidence — 20 December 2026

- [x] Acquire the exact TCHHS 2023–24 report and verify its source-specific
  licence. Separate the damaged original asset, temporary care delivery,
  financial-year support and the unanchored 60-day programme claim.
- [x] Investigate primary alternatives. Retain Cook's earlier operational
  observation as reference-only; preserve forecast, ceremony and directory
  identity limitations. Prepare narrowly specified custodian requests.
- [x] Extend the existing restoration tool and test file with a bounded
  healthcare mode. Pass 16 regression and two native source checks, plus the
  offline CLI, under Python 3.15.1. Independently reproduce identical output;
  fix unknown source timezone and repeated-read verification findings.
- [x] Confirm receipt of the reviewed supplement in
  [PR #72](./index.md#receiving-evidence-checked-26-december-2026-utc).
  Keep the PR-2 and PR-3 scientific decisions open.
- [!] PR-2 still lacks matched provider/site episodes, continuous incident
  coverage, geolocated road segments and first/unrestricted restoration.
- [!] PR-3 still lacks time-specific population, healthcare capability and
  travel support. Independent empirical validation and resilience estimates
  remain unavailable.

See the
[source reconciliation and requests](../../verification/track-12-20261220/README.md)
and
[actual verification state](../../verification/track-12-20261220/qualification.json).
The new evidence does not change archived receipts or the native conditional
model. Shared Conductor metadata and maintenance paths remain with the existing
integrator; this contribution updates Track 12 local records only.

## Asset-disposition follow-through — 21 December 2026

- [x] Acquire and locally qualify the original TCHHS 2024–25 annual report as a
      separate edition.
  Preserve the reported Council notice, rebuilding restriction, accounting
  write-off and helipad use as different observations. Do not infer a clinical
  restoration date, cadastral match or outage duration.
- [x] Extend the existing offline restoration tool with a bounded asset mode.
  Pass 20 unit tests, two native asset tests and the two prior healthcare tests
  under Python 3.15.1. The prior healthcare CLI output is byte-identical.
  Two software readers agree on 11 source anchors; this is not peer review.
- [x] Repeat the [2024–25 asset check](../../../docs/archive-packet-checks.md#independent-check-of-the-later-report)
  with a separately pinned PDFium reader on trusted manual main.
  Check the four physical pages and compare the reported facts and
  unobserved fields with the locked Poppler result. No clinical or
  network recovery time follows from the asset evidence.

  [Both later-report runs](../../verification/track12-asset-reader-20261227/README.md)
  matched the same report. Both reproduced the original reader output
  and the same four PDFium page digests. Independent interpretation
  of the underlying report and clinical restoration remain unresolved.
- [!] Obtain independent review of the asset disposition
  evidence. The [original handoff](../../verification/track-12-20261221/qualification.json)
  predates the final receiving commit.
- [x] Preserve the original PR #72 binding failure and CodeQL finding
  in the handoff. Verify the final receiving tree separately below.
- [!] Keep PR-2/PR-3 and regional resilience acceptance blocked. A later asset
  disposition is not a matched clinical, telecom, population or road history.

## Review of the two healthcare reports, 26 December 2026 UTC

- [x] Verify [the receiving tree and hosted outcomes of #72](./index.md#receiving-evidence-checked-26-december-2026-utc).
  Preserve the earlier failed version, the neutral summary and the late result.
- [x] Repeat the [annual-report checks](../../../docs/archive-packet-checks.md#jasper-healthcare-reports)
  for both original editions on trusted manual main only. Require the
  earlier catalogue for the 2023–24 replay. Compare each successful
  offline output with its historical digest. Retain each separate
  failure. Do not infer a service interval from a building restriction,
  accounting entry or helipad observation.
- [x] Record [both 27 December runs](../../verification/track12-annual-checks-20261227/README.md).
  Both reports matched. The 2024–25 replay passed twice. The required
  earlier catalogue differed twice, so the combined jobs failed.
- [!] Recover the exact catalogue for 2023–24. Review any replacement
  separately. Keep the earlier qualification and both original locks.
  - [!] Review the [other observed catalogue edition](../../../docs/archive-packet-checks.md#alternative-jasper-catalogue)
    separately. Require its precise bytes, reporting year, issuer and a
    direct reference to the original report before checking that report
    on manual main. Do not substitute it in the historical replay.
    [Both checks](../../verification/track12-catalogue-review-20261227/README.md)
    received 25,337 bytes. Each digest differed from both registered
    values and from the other run. Neither requested the PDF.
