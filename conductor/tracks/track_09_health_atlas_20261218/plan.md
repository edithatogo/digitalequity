# TRACK-09 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-09-PR-1 — Regional outcomes

Prerequisites: TRACK-02, TRACK-06-MEDICARE.

Extend exact admitted AIHW archives from two Cairns SA3s to explicitly named
FNQ native areas and published Queensland/Australia comparators. Preserve
overlapping PPH groups and count/rate denominator distinctions.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### Current acceptance — 18 December 2026

**FNQ descriptive extraction passed.** 5,782 published source cells across six
SA3s and the available national comparator; PPH 2017–18 to 2023–24 and Medicare
2023–24/2024–25. Every cell and comparison independently checked. No synthetic
Queensland aggregate is constructed.

Evidence: [current receipts](../../verification/continuation-20261218/health/).

## TRACK-09-PR-2 — National description

Prerequisites: TRACK-09-PR-1.

Extract national published observations and stratified health-service measures
independently of causal design. Include missingness and uncertainty limits.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### PR 2 acceptance on 18 December 2026

**National descriptive extraction passed.** 292,922 cells and 138,782
comparisons from 340 true SA3s plus separately identified publisher groups.
Suppression and 43 missing latest all-person join cells remain explicit.
National execution is bound to final regional receipt and outputs.

Evidence: [current receipts](../../verification/continuation-20261218/health/).

## TRACK-09-PR-3 — Facilities and workforce

Prerequisites: TRACK-09-PR-2.

Admit freely reusable GP, pharmacy, urgent-care and workforce sources only with
identity, currency, capability and completeness evidence; licensed NHSD access
is optional and cannot block independent public outcome work.

- [x] Define/check preparation gate and failure invariants with synthetic fixtures.
- [x] Implement candidate checks and refusal rules for urgent care,
  pharmacies, schools, workforce, Medicare services and enrolments.
- [x] Replay the available sources and test exclusions. Retain commands,
  hashes and limits in the [source checks](../../verification/track-09-20261219/).
- [!] Verify permissions, operating premises, service capability,
  geographic coverage and the denominator for each intended use.
  The candidate checks leave the broader inventories incomplete.
- [x] Independently review the delivered adapters and apply fixes. Retain
  source-specific receipts and report hashes.
- [!] Complete the full facility and workforce review once the outstanding
  sources pass.

### PR 3 acceptance on 18 December 2026

**Preparation gate verified; actual facilities and workforce acceptance
blocked.** Complete GP/pharmacy/urgent-care inventories, service capability,
workforce denominators, modality-specific utilisation, PHIDU and further
outcome releases still require source admission and native qualification. No
numeric result, admission, completeness or publication claim is made.
Previously accepted outcome slices remain usable independently.

Evidence:
[preparation gate and candidate review](../../verification/track-09-20261218/README.md),
[focused test receipt](../../verification/track-09-20261218/qualification.json),
[prior accepted outcomes](../../verification/continuation-20261218/health/).

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Reject unrequested fields throughout query envelopes before saving data
  in `tools/medicare_ucc.py`. High priority for data minimisation. (238272e)

### Review report — 18 December 2026

Ten tests passed including nine altered responses. The
[Queensland replay](../../verification/track-09-20261218/medicare-ucc.json)
verified the retained digest, atlas decisions and source count. Both captures
reconcile 26 state records to the same 137-record national release. Only the
limited programme snapshot qualified.

Keep open for durable premises identifiers, service dates, capability, other
facilities, workforce and utilisation denominators. A layer record cannot
establish operating capacity.

### Workforce and utilisation review, 19 December 2026

- [x] Run the [candidate checks](../../verification/track-09-20261219/README.md).
  The Queensland and national practitioner profiles, GP audit and
  telehealth survey checks reproduced their original outputs.
- [x] Fix the high-priority verifier defect at 7017b24. Numerical agreement
  had allowed altered admission and uncertainty claims. Check the entire
  report digest before parsing and verify the ABS rounding indicators
  against the source cells. The three regression tests and all 18 altered
  public report refusals passed. The prior 65 checks remain traceable.
- [!] Keep PR-3 open. Registration does not establish current staffing.
  The 2024 GP headcount remains unresolved. Separate survey margins do
  not identify local joint utilisation. Facility capability, completeness
  and permitted use remain prerequisites for service estimates.

[Independent review and revision mapping](../../verification/continuation-20261219/evidence-review.json)

### School programmes on 19 December 2026

- [x] Reproduce both lists and compare the roster with the five site layers.
  The [programme review](../../verification/track-09-20261219/schools/README.md)
  retains 66 candidate centres and four campus holds. Five of seven
  Far North Queensland education region listings have one candidate.
- [x] Correct two independent review findings at `c181082`. Bind every
  campus disposition and its candidate codes. Verify the separate
  programme and site rights review before passing the local reuse check.
  The [receipt](../../verification/track-09-20261219/schools/execution.json)
  retains the previous edition. Thirteen school tests and 17 refusal
  checks passed. The integrated output digest matches the reviewed report.
- [!] Nine entries specify a nurse practitioner. Provider type for 61
  remains unknown. No site point is a verified clinic location. Full
  GP and pharmacy coverage, staffing and appointments remain unverified.

### Pharmacy approval review on 19 December 2026

- [x] Verify the [approval table checks](../../verification/track-09-20261219/pharmacy/verification.json)
  using two readers. All eight jurisdictions and the national total agree
  in 2025 but rely on shared approval records. In 2017 NSW and Victoria
  differences offset in the national total. Tasmania conflicts with
  the metropolitan footnote. Withhold the 2017 geographic breakdown.
- [x] Apply the [source-specific review](../../verification/track-09-20261219/pharmacy/source-lock.json).
  Keep the public PBS personal reference separate. No values or workbook
  derivatives are released. The integrated XML verifier rejected a changed
  release flag at the same file length.
- [!] None of the six facility checks establishes an operating premises
  inventory or service capacity. PR-3 remains open.

### GP headcount review on 19 December 2026

- [x] Match all 279 [workbook and CSV cells](../../verification/track-09-20261219/headcount/verification.json)
  and 135 overlapping values from 2019 to 2023. Recheck the key cells
  directly in XML. Nine tests and the replay passed on both platforms.
- [x] Compare the 2024 national value with Health Workforce Data.
  The state conventions and differences diverge. The national sources
  share Medicare data and provide no independent adjustment.
- [x] Check the [sign of the difference](../../verification/track-09-20261219/headcount/allocation.json).
  If all GPs enter at least one jurisdiction, extra assignments can only
  raise the sum. The territory note concerns two later service tables.
- [!] Keep the net difference of one unresolved in PR-3. No provider
  allocation, staffing, appointment capacity or service estimate follows.

### Joint Medicare dimensions on 19 December 2026

- [x] Confirm the [published cells](../../verification/track-09-20261219/mbs-modality/verification.json)
  for two items, eight State categories and 12 processing months.
  A separate SQLite read agreed on all 192 cells. The 96 repeated cells
  in the half-year file are from the same supplier. Count each once.
- [x] Check item and subgroup against five schedules. Ten synthetic
  tests passed on each platform and the offline reports matched.
  The processing date gives no exact date of service.
- [!] PR-3 still lacks the release's State allocation method,
  suppression rules and denominator. Do not derive a provider location,
  service rate, patient count or FNQ estimate.

### Population denominator review on 19 December 2026

- [x] Identify the eligible-person field in 12 month-end enrolment tables.
  The [replay and review](../../verification/track-09-20261219/enrolment/verification.json)
  matched all 96 State-months to the two items by label. Count each
  snapshot once. A second reader checked six rounded national totals.
- [x] Reject multiple-card subtraction. It disagreed in every State-month.
  Both platforms passed nine fixtures and returned the same report.
- [!] The historical help text predates the current files. PR-3 still needs
  a link between the eligible-person count and the service denominator,
  consistent State attribution and the disclosure rules. Do not infer
  patient residence, provider location or a regional rate.

## Public evidence and verification follow-up, 19 December 2026

- [x] Check public workforce, facility and Medicare documentation for
  consistent denominator and service geography.
- [x] Cross-check all 27 GP support fields using a second reader.
  Eleven of 14 regional GP total series are complete. Three are fully
  withheld. Of 120 shared facility names, 82 also match on address.
  The 44 positive emergency department quarters measure activity.
- [!] PR-3 needs verified operating sites, service availability, provider
  geography, permissions and denominator rules. The State headcounts
  fall one short of the national total. Do not impute the difference.

[Verification files](./index.md#evidence-follow-up)

## Inherited mortality outcome, 20 December 2026

The Tracks 01–09 review identified that T06-F02 explicitly carries avoidable
mortality forward, but this track's source dependency list omitted it. The
accepted PPH and Medicare slices keep their original scope and evidence.

- [x] Restore `SRC-G06-AIHW-DEATHS` to the owning track, source register and
  architecture plan, with the original native-support and suppression limits.
- [x] Identify and inspect the mortality sheets in the exact previously locked
  PHIDU Queensland workbook and its matching December notes. Preserve the
  [discovery checkpoint](../../verification/track-09-20261220/mortality-discovery.json).
- [x] Complete a mortality-specific review and supplemental source lock. The
  newly captured licence HTML differs from the historical bytes; the existing
  workforce and ED review does not qualify mortality methods.
- [x] Implement and independently verify the PHIDU by-sex descriptive source
  contract. Check all 78 Queensland LGAs and the fourteen-LGA FNQ selection
  before the 544-LGA national extension. Preserve fractions, linked suppression,
  uncertainty and the national blank significance marker. Eleven synthetic
  tests and both complete independent XML comparisons passed.
- [x] Acquire the exact AIHW workbook and supporting terms. Implement the
  national S6.3 reader, preserving all 84 sex/year observations, 336 measures
  and the registration-year/revision semantics. Fifteen synthetic tests and the
  complete independent XML comparison passed; twelve same-workbook S6.1 totals
  also agree. Keep direct and indirect rates separate.
- [x] Independently review both readers, apply the disclosure and verifier
  snapshot fixes, and retain exact source, code and output identities in the
  [PHIDU qualification](../../verification/track-09-20261220/mortality/qualification.json)
  and [AIHW qualification](../../verification/track-09-20261220/aihw-mortality/verification.json).
- [!] A national or overlapping multi-year table cannot close the annual local
  mortality or causal-identification gate. Preserve this requirement until a
  permitted source and a defensible design support it.
- [!] Resolve the interpretation of published fractional PHIDU numbers before
  treating them as individual deaths. The bounded reproduction does not supply
  full source admission, native `dhe` qualification or publication acceptance.

The initial discovery checkpoint records the earlier executor disconnection.
After recovery, both supplements and their actual-source replays completed as
documented in the [mortality guide](../../../docs/mortality-sources.md). Its raw
inputs and derived rows remain outside Git. The existing facility, workforce
and denominator holds remain, so Track 09 is not eligible for archive.

## Facility and workforce source follow-up, 20 December 2026

- [x] Inspect latest main, existing adapters, source register, facility
  contracts and open PR ownership before changing Track 09.
- [x] Review primary OSR/ACCHS, hospital, HWD and regional workforce sources.
  Preserve exact source pointers, rights limits, historical capture digests
  and unresolved OSR and hospital-workforce source-text discrepancies.
- [x] Clarify hospital and ACCHS coverage within existing facility acceptance.
  Organisation identity is not premise identity; registration, employment,
  capacity and utilisation remain distinct.
- [x] Check the four [public hospital workforce locations](../../../docs/archive-packet-checks.md#public-hospital-workforce)
  from the earlier review on trusted manual main. The
  [two attempts](../../verification/track09-hospital-references-20261227/README.md)
  each returned HTTP 403 at all four locations. Retain both failures.
- [!] Verify the hospital workbook, applicable terms and reporting
  levels before resolving the conflicting nurse FTE statements. Keep
  hospital network and state reporting separate from site staffing.
- [!] Acquire and retain current original OSR and hospital workforce tables,
  inspect embedded terms and independently reproduce source values.
  Browser/executor failures prevented this; no new admission is claimed.
- [!] Complete operating-premises, staffing, denominator and geography
  qualification for the actual atlas and Track 11 uses.
  Keep the existing GP, Medicare and PHIDU holds.
- [!] Execute applicable native verification and receiving after original
  sources and adapter changes exist. Keep PR-3 blocked and Track 09 open.

[Source findings and integration handover](../../verification/track-09-source-followup-20261220/README.md)
