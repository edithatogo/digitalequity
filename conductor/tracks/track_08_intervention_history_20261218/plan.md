# TRACK-08 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-08-PR-1 — Inventory

Prerequisites: TRACK-00, TRACK-04, TRACK-06.

Capture complete funded-site selections with stable counts and membership,
first regional then national; retain original status fields.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### Current acceptance — 18 December 2026

**Regional and national inventories passed.** 31 selected FNQ-context sites
from 258 Queensland source records; 1,338 national funded sites. Repeated
captures verify identity/count/geometry/attributes and preserve programme
status.

Evidence: [current receipts](../../verification/continuation-20261218/interventions/).

## TRACK-08-PR-2 — Timing adjudication

Prerequisites: TRACK-08-PR-1.

Classify actual start, bounded operational interval, forecast, funding and
current status separately. Record source excerpts, geography, conflicting
evidence, closure and reversal possibilities.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [~] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits. Software and conservative
  actual-source adjudication pass; qualified first-service intervals remain
  unavailable.
- [x] Independently review, apply verified fixes and reconcile
  registry/receipts for the delivered contract; retain substantive acceptance
  gaps below.

### PR 2 acceptance on 18 December 2026

**Inventory-bound, conflict-aware timing adjudication implemented and reviewed;
commissioning remains unavailable.** The new ledger retains 30 FNQROC claims
and one permission-blocked Telstra candidate. Seventeen historical records have
reviewed exact inventory identities, yielding 12 site-level operational upper
bounds and five unknown onsets. Thirteen historical identities remain
unresolved. The other ten operational observations keep unmatched upper-bound
evidence. No first-service intervals or eligible comparison areas are admitted.

Evidence:
[timing execution and independent review](../../verification/track-08-20261218/).
The prior
[inventory/history receipts](../../verification/continuation-20261218/interventions/)
remain immutable.

Remaining source acceptance: resolve the 13 historical identity differences
using original corroboration; obtain permitted source-backed first-service
intervals; qualify withdrawals, reversals and the relevant network-history
support. An administrative completion month cannot resolve these requirements.

## TRACK-08-PR-3 — Outage validation

Prerequisites: TRACK-08-PR-2.

Admit permitted provider outage records with native start/end, timezone, area
and network scope; only validate scenarios against outages with compatible
asset links and observation coverage.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded offline CSV qualification and explicit refusal states.
  Scenario validation remains gated by its required external evidence.
- [!] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits. Software and real-source quarantine
  checks pass; actual analytical admission remains blocked.
- [x] Independently review the delivered qualifier, apply verified fixes and
  reconcile registry/receipts; retain source/scientific blockers below.

### PR 3 acceptance on 18 December 2026

**Outage analytical admission blocked after expanded source qualification.**
Two identical complete Vodafone CSV responses contain seven records, all
missing timezone labels. Four durations disagree with unzoned clocks; one
publication date precedes its outage. The second response is cached.
Research-copy permission is separate from unreviewed
analytical-use/redistribution permission. Independent register completeness and
compatible asset/observation support remain unresolved. The original Optus
result remains a five-of-318 preview.

Evidence:
[current execution and review](../../verification/track-08-20261218/),
[blocker register](../../../docs/track-08-blockers.md), and immutable
[original preview receipts](../../verification/continuation-20261218/interventions/).

## Review and archive decision — 18 December 2026

The user authorised implementation, blocker resolution, review, fixes and then
archival. The bounded timing and outage qualification implementations pass
independent review after fixes, with explicit verification receipts. The source
and scientific gates above are still unmet, so the original track remains
`in_progress` and PR-3 remains `blocked`. No acceptance requirement is deleted,
deferred to a new track or re-labelled complete to make archival possible.
Archive only after actual-source timing and permitted outage/scenario
acceptance are verified.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Require reconciled claim counts, literal pass status and unique, complete
  timing membership by site, operator and service in
  `tools/intervention_windows.py`. High risk of incorrect attribution.
  (c7a3818)

### Review report — 18 December 2026

Nine tests passed after rejecting impossible counts and cross-service matches.
Two offline replays preserved 12 upper bounds and five unbounded sites among 17
matches. The
[Cape Tribulation challenge](../../verification/track-08-20261218/cape-tribulation-challenge.json)
matched the Optus ID in both government captures, excluded the nearby Telstra
record and preserved the difference between an operator report and an
administrative month (efc6b9f).

Keep open. The announcement and programme table come from one operator. Neither
independent first-service evidence, a control population nor a permitted outage
scenario follows from this match.

### Timing review, 19 December 2026

- [x] Bind operational observations to distinct operators and inventory
  editions. Retain five disagreements among the 17 regional matches.
  Twelve positive observations are upper bounds only. Review fixes
  landed at c615366 and eaa115d. All 78 focused tests passed.
- [x] Verify the [source reconciliation](../../verification/track-08-20261219/README.md).
  Independent replay matched the exact report. Changed membership and
  duplicate output tests produced no replacement result.
- [~] Resolve the 13 remaining regional identities and verify first public
  service. The 19 dated on-air sites fall outside the selected region.
  Neither the documented programme withdrawal nor the variation confirms
  that an existing service ceased.
- [!] Verify outage reporting rights, zoned clocks, completeness,
  network identity and asset observation support before validation.

[Independent review and revision mapping](../../verification/continuation-20261219/evidence-review.json)

### Jasper restoration review on 19 December 2026

- [x] Verify the [recovery draft and both reader modes](../../verification/track-12-20261219/restoration/review.md).
  The [receipt](../../verification/track-12-20261219/restoration/qualification.json)
  keeps peak users, households and electricity customers separate.
- [!] Up to 30,000 mobile users offline is an aggregate bound. PR-3
  needs linked providers, assets, event intervals and observation coverage.
  An electricity supply milestone cannot date mobile recovery.

### Programme identity review on 19 December 2026

- [x] Reconcile [13 unresolved observations](../../verification/track-08-20261219/identity/README.md)
  using original award records, gazetted names and current localities.
  The Hutchinson Street project corroborates the Cooktown identity.
  The observed transmitter remains unknown. Keep the Eliot Falls conflict
  and the different carrier at Musgrave River Roadhouse separate.
- [x] Refuse self-crossing locality rings. Both point decisions and evidence
  hashes reproduced after the fix. See the [review](../../verification/track-08-20261219/identity/review.md).
- [!] PR-2 retains 17 regional matches, including 12 one-sided bounds and
  five conflicts. No additional first public-service date or eligible
  untreated comparison emerged.

### Jasper source comparison on 19 December 2026

- [x] Check the [Wujal Wujal update](../../verification/track-12-20261219/service-windows/verification.json)
  against the prior edition and the report's press source. The ABC account
  shares the update's evidence. A later account of a working tower lacks
  a matched site and radio generation. Telstra co-funded the field study.
- [!] PR-3 still needs matched asset identities and independently
  supported outage and recovery intervals. A temporary fibre repair
  cannot date the return of mobile service.

### Annual deployment records on 19 December 2026

- [x] Rebuild the 17-site selection and check 175,380 records from
  18 [annual inventories](../../verification/track-08-20261219/carrier-editions/README.md).
  Exclude 20 rows from the wrong year. Review contested identities and
  incompatible funding rounds. Nine fixture and two retained tests passed
  on each platform. The results agreed byte for byte.
- [x] Keep the two Optus cases within the 17. Nine sites match at five
  decimal places and 13 in a separate four-place comparison. The same
  Cape Tribulation identifier disagrees in 2021 and agrees in 2022.
  No qualifying match predates its programme completion month.
- [!] A January deployment snapshot cannot establish first retail service.
  Retain the five timing conflicts. Thirteen of the 30 report observations
  lack an exact regional match. Keep outage checks separate.

### Conflicting observations on 19 December 2026

- [x] Revisit all five disagreements in the
  [public source review](../../verification/track-08-20261219/commissioning/sources.json).
  The federal table gives completion months. Regional equipment,
  planning approval and variation records do not identify a first
  operational date. The Wonga Beach proposal matches at five decimal
  places under one tie rule and misses under another.
- [x] Reconcile the four earlier positive reports to the
  [annual inventory screen](../../verification/track-08-20261219/commissioning/verification.json).
  Two have qualifying later records at five decimal places. Three
  match at four. Neither comparison establishes an earlier record.
  Preserve the remaining negative observation after completion.
- [!] PR-2 still lacks verified service intervals. Failure to receive a
  signal cannot distinguish the footprint, a temporary outage or a
  withdrawal. No comparison site was added.

### Review of two early reception reports on 19 December 2026

- [x] Check all 258 programme points against the two
  [proposed parcels](../../verification/track-08-20261219/parcels/verification.json)
  and two comparison lots. Check 21 historical records before selecting
  the planning, observation and completion windows. The Injinoo result
  depends on the coordinate operation and precision. Wonga Beach is
  consistent with its proposed parcel across the tested cases.
- [x] Recheck the location identifiers in the carrier inventories. Count
  the account of limited local reception once. Exclude the Killcare
  disclosure as evidence of the Far North installation.
- [x] Nine tests, the complete replay and 49 refusal checks passed
  on each platform. A second calculation agreed on every comparison.
- [!] The later records cannot establish first use. Neither the
  reported signal nor a missing annual match identifies the asset
  carrying service in June 2019.

## Public evidence and verification follow-up, 19 December 2026

- [x] Reconcile award history and commissioning against dated reports.
  Test duplicate names and missing identities.
- [x] Compare 1,229 historical awards with 1,161 current records.
  The 1,105 shared identifiers leave 124 absent and 56 added. Keep
  proposals, awards and observed service distinct. Require all six
  carrier years and reject a repeated year. The shared Cape Tribulation
  site cannot supply two independent interventions.
- [!] PR-2 retains 13 unresolved survey identities and five timing
  conflicts. The State delivery list supplies no first-service dates.
  PR-3 needs dated outage records, asset links and adequate observation
  coverage with permission for analysis.

[Verification files](./index.md#evidence-follow-up)

## Capture chronology review — 20 December 2026

- [x] Refuse actual observations whose entire date interval begins after the
  possible local date of their own source capture. Preserve forecasts, coarse
  intervals overlapping capture and the distinction between capture and initial
  publication dates.
- [x] Run the focused regressions and applicable software verification, retain
  the original failure, and independently review the fix.
- [x] Recheck available source corrections and record the remaining acceptance
  limits without replacing the newer evidence work already on PR #52.

This is a bounded correction to the existing v2 timing contract. It supplies no
new first-service observations or outage admission and does not permit archival.
See the [review and source refresh](../../verification/track-08-20261220/README.md).

## Evidence acquisition follow-through — 20 December 2026

This continuation extends PR-2 and PR-3. The Track 15 integrator retains shared
registries and maintenance paths. The contributor owns only this track's plan,
metadata, guidance and bounded source-review receipts.

- [x] Reassess the 13 identities and five timing conflicts using additional
  original records. Preserve all unresolved identities, competing assets and
  unknown exposure states; no new first-service interval was established.
- [x] Refresh provider sources with the existing qualification tools. Preserve
  the private original-body checkpoint and distinguish final outputs produced
  after it. Review additional mobile, fixed and satellite programme leads.
- [x] Prepare [specific unsent information requests](../../../docs/track-08-information-requests.md)
  and a conservative eligibility handover for Tracks 11 and 12.
- [x] Independently review the identity, timing and programme interpretations.
  Incorporate the four minor findings and retain the verification limits in the
  [review record](../../verification/track-08-20261220/evidence-followthrough/review.md).
- [x] After the interrupted attempts, execute the existing intervention-history
  and intervention-window regressions under Python 3.15.1: 62 and nine tests
  passed. Re-run both on candidate a98e4d27 and pass all 50 registry tests after
  provisioning full Git history. Retain interrupted, ENOSPC and shallow-history
  failures alongside the 121 passing tests.
- [x] Verify the [receiving tree and hosted continuation checks](../../verification/track-08-reception-20261227/README.md)
  for PR 74 separately from the local runs. All 68 checks passed on
  the same tree that reached main.
- [!] The Rust analysis job completed 128 seconds after merge. Preserve
  the timing exception in the record of that handover.
- [x] Independently verify all nine retained provider source bodies, replay the
  existing Vodafone and Optus qualifiers, and reproduce NBN membership and
  review flags. Save new outputs separately; distinguish the retained NBN
  HTML edition from the later producer observation. Preserve original failures.
- [!] Retain all 13 identity discrepancies and five timing conflicts until
  permitted asset-specific evidence resolves them. No unknown comparison is
  untreated, and no provider dataset acquired analytical admission.

See the [follow-through receipt](../../verification/track-08-20261220/evidence-followthrough/README.md).
The track remains in progress. Deliver this contribution to the existing
integrator without merging, archiving or sending the information requests.

## Original FNQROC spatial attachment intake — 21 December 2026

- [x] Recover the exact author-linked `FNQROC_MobileCoverage_Final.kmz`; retain
  original bytes and HTTP receipt outside Git. Map and report denominators
  remain distinct, with no implicit test-to-site assignments.
- [x] Implement a narrowly scoped offline exact-edition replay verifier and
  synthetic refusals using the existing file-edition helper, with author tests
  and original-source execution. Wire tests through the existing explicit
  continuation suite without modifying shared Track 15 infrastructure.
- [x] Verify the [synthetic reader checks](../../verification/track-08-20261226/README.md)
  on hosted Python 3.15.1. Both continuation receipts match the original
  code and test digests. The earlier author run remains separate.
- [!] Independent review of the original attachment, author crosswalks
  and attachment-specific rights are outstanding.
- [!] Validate all 13 remaining identities and five first-service conflicts
  with dated asset-specific evidence. Missing outage timezones, denominator,
  service/network links and analytical rights still block PR-3 acceptance.

Evidence: [source intake and qualification receipts](../../verification/track-08-20261221/README.md).
Revert the new code/documentation commit if required while preserving all prior
immutable source receipts. The incumbent integrator retains shared metadata
and merge ownership; the track remains `in_progress`.

## External outreach close-out — 22 December 2026

- [x] Close out the unsent custodian request drafts in
  [track-08-information-requests.md](../../../docs/track-08-information-requests.md).
  Zero emails were sent. No external outreach occurs without explicit user
  consent.
- [!] Further Track 08 and Track 11 work uses public data and independent
  agent review only. Existing identity, timing and outage blockers remain open.
