# TRACK-13 implementation plan

## Scientific execution handoff — 30 December 2026

- [x] Prepare precise mobile/indoor and travel evidence contracts in the
  [versioned scientific handoff](../../verification/scientific-readiness-20261230/empirical-handoffs-v1.json).
  Preserve independent measured references, repeated-device/journey clusters,
  disjoint geography/time blocks, planned observation denominators, precision
  targets and subgroup harm. Fixture cluster minima do not qualify empirical
  validation. Observed-packet checking exists; the current fit/score exercises
  remain fictional and require a separately qualified empirical adapter.
- [!] PR-2 and PR-3 remain scientifically blocked. No observations were
  acquired, no model was calibrated on real data and no accuracy was inferred.
  This continuation does not repeat the accepted synthetic arithmetic.

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-13-PR-1 — Evidence protocol

Prerequisites: TRACK-01, TRACK-02, TRACK-03, TRACK-05, TRACK-07, TRACK-09.

Specify paired indoor/outdoor upload and verified RTT, network/device/time
context, reference travel observations and consent/rights without inventing
measurements.

- [x] Define/check source, method and failure invariants with meaningful
      fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile
      registry/receipts.

### Current acceptance — 18 December 2026

**Evidence protocol verified on controlled fixtures.** The
[offline checker](../../../docs/calibration-protocol.md) verifies locked
public-use declarations, matched indoor/outdoor upload and round-trip timing,
observed trip timing and disjoint spatial and temporal assignments. The
[qualification receipt](../../verification/continuation-20261218/calibration/qualification.json)
covers synthetic cases only. The protocol uses no field data from upstream
tracks. Their source-specific approvals remain prerequisites for empirical
fitting. No real observations or empirical validation are claimed.

## TRACK-13-PR-2 — Calibration

Prerequisites: TRACK-13-PR-1.

Fit only to supported empirical measurements, freeze spatial/temporal holdouts
and compare against the current uncalibrated baseline.

- [x] Test fictional trip eligibility and reject missing repeat visits.
- [x] Freeze a training-only candidate and test replay against the
  prespecified fictional baseline.
- [x] Verify real summary refusals, review and fix the fixture writer.
- [x] Check the [paired mobile exercise](../../../docs/paired-mobile-calibration.md)
  against the three Track 05 thresholds. Freeze the training-only
  probabilities, compare them with the outdoor rating on separate
  blocks and dates, and repeat after omitting each cluster.
  Preserve the empirical measurement and validation holds.
  See the [software checks](../../verification/service-constraints-20261228/README.md).
- [!] Qualify actual measurements, holdouts and the real baseline before
  empirical fitting or scientific review.

### PR 2 acceptance on 18 December 2026

**Calibration blocked by measurements.** No admitted paired indoor/outdoor or
reference-travel dataset supports calibration. Current
building/terrain/entry-loss scenarios remain explicitly uncalibrated.

## TRACK-13-PR-3 — Validation

Prerequisites: TRACK-13-PR-2.

Report residuals, uncertainty, sample/independence coverage and leakage checks.
Retain scenario-only scores until independent validation succeeds.

- [x] Check geographic, temporal, instrument and cluster separation.
- [x] Compare errors within strata and under cluster deletion. Keep the
  failed fictional diagnostic visible.
- [x] Run independent residual checks and fix incomplete visit coverage.
- [!] Require a qualified real fit and independent validation evidence
  before reporting any measured model performance.

### PR 3 acceptance on 18 December 2026

**Independent empirical validation blocked.** Require spatial/temporal
holdouts, residual and uncertainty assessment, sample independence and leakage
checks. No validated service score is emitted.

## Measurement qualification continuation — 20 December 2026

- [x] Acquire and qualify original indoor radio and GPS trajectory measurements,
  including source rights, units, sampling, repeated releases and overlapping
  observations. Keep the existing fit and validation refusals until relevant
  independent measurements and holdouts are admitted.
- [x] Reconcile the CCI inventory's repeated and conflicting trial labels, its
  unresolved distance units and incomplete timing. Retain seven original files
  and the complete source tree; do not count 361 paths as independent trials.
- [x] Qualify the original GoTrack archive, methods and licence. Preserve the
  documented duration-unit conflict, repeated trajectory contents and 55
  same-device overlapping interval pairs; do not invent reference journeys.
- [x] Run seven radio fixtures, eleven journey fixtures, two original-source
  checks and forty existing calibration/holdout checks on CPython 3.15.1.
- [!] Independent empirical acceptance remains blocked. No fitted model,
  unseen holdout, prediction error or measured accuracy is available.

See the [measurement report](../../verification/track-13-20261220/README.md),
[source screening](../../verification/track-13-20261220/source-screening.json),
[verification](../../verification/track-13-20261220/verification.json) and
[independent review](../../verification/track-13-20261220/review.md).

This contribution owns its source-specific tools, tests and dated Track 13
receipts. The existing integration agent retains shared registry/source-register
composition and receiving authority. No maintenance or other track paths are
owned by this contribution.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Parse the same verified bytes in `tools/calibration_protocol.py`, bind
  the original collection plan separately and reject inconsistent instrument,
  site and route identities. High priority for evidence integrity and holdout
  separation. (fb38829)

### Review report — 18 December 2026

All 28 tests passed. The
[review and two CLI replays](../../verification/continuation-20261218/calibration/review-fixes.json)
cover synthetic mobile and travel examples.
[Victoria’s Bluetooth travel-time data](https://discover.data.vic.gov.au/dataset/bluetooth-travel-time)
cannot validate a Far North Queensland route or supply paired network
measurements.

Close the protocol slice only. Keep calibration and validation blocked for
relevant independent paired observations, permissions and holdout support. No
validated score.

### Travel evidence review, 19 December 2026

- [x] Verify 14,819
      [heavy-vehicle rows](../../verification/track-13-20261219/bitre/README.md)
  across 608 road identifiers. The hourly and monthly views share roads
  and year. Only 39 identifiers have complete profiles in both.
- [x] Reacquire both
      [Cairns surveys](../../verification/track-13-20261219/cairns-surveys.json).
  Verify the database fingerprints, 51 required field types and eight
  unweighted table sizes. Apply the acccaff review fixes to keep local
  paths out of errors and label the size metadata. Seven tests passed.
- [!] Neither source provides an eligible trip packet. No qualifying
  mobile pair, trained model or independent validation was obtained.
  PR-2 and PR-3 retain scenario-only results and null validated scores.

### Integration review on 19 December 2026

- [x] Verify the
      [excluded weekday queries](../../verification/track-13-20261219/bitre/weekday-exclusion.json)
  separately from the released profiles. No weekday observations entered
  the comparison. Both platforms reproduced the source and output hashes.
- [!] The two travel surveys and the speed profiles do not meet the
  [calibration protocol](../../../docs/calibration-protocol.md). Leave the
  validation score unknown until a separate holdout is eligible.

### Mobile measurement review on 19 December 2026

- [x] Check eight
      [RTR-NetTest views](../../verification/track-13-20261219/mobile-pair/verification.json)
  across two technologies and four upload filters. An independent
  histogram check agreed. Eleven tests passed on each platform and the
  macOS and Linux reports matched byte for byte.
- [x] Retain five distinct histogram vectors. Coarse and fine bins
  summarise the same responses. Stricter filters retain subsets.
- [!] Keep PR-2 and PR-3 open. No paired positions, measured reference
  trips or independent holdouts qualified. Report no fitted score.

### Trip independence checks on 19 December 2026

- [x] Reconcile the
      [two Brisbane releases](../../verification/track-13-20261219/route-times/README.md).
  All 216 peak times repeat across 108 common numeric site-month keys.
  A separate decimal calculation reproduced 247 of 3,420 speed and time
  combinations incompatible with a constant route length under both
  rounding checks. Route continuity is unknown. No values were changed.
- [x] Separate measurements from simulation in the Kuranda study.
  Nine fixture and three source tests passed on both platforms.
- [!] PR-2 still needs eligible reference journeys or matched mobile
  episodes. The same releases cannot independently validate a fit
  under PR-3. No travel or mobile accuracy is claimed.

### Training and holdout review on 19 December 2026

- [x] Check the
      [training and validation exercise](../../verification/track-13-20261219/holdout/verification.json)
  with twelve synthetic tests on each platform. The training receipt,
  held-out comparison and public refusals matched byte for byte.
- [x] Retain the fictional failure. Mean absolute error fell from 50 to
  45 seconds overall while remote error rose from 47.5 to 77.5 seconds.
  Deleting one cluster at a time is a sensitivity check only.
- [!] The constant-speed fixture cannot validate the routing engine.
  The public diary schema and heavy-vehicle profiles supplied no
  admissible reference journeys. PR-2 and PR-3 remain empirically blocked.

## Public evidence and verification follow-up, 19 December 2026

- [x] Check whether public travel times include independent regional
  observations and disjoint calibration and validation periods.
- [x] Reconcile 55,392 expected interval ends. Of 51,842 present,
  exclude one disputed end and retain 3,550 missing ends. Exclude one
  outside the calendar. Two rail deposits share three raw captures.
  Six thresholds in one study cannot provide six validation samples.
- [x] Compare the Australian mobile benchmark with the criteria for
  a measured pair. The Cairns label on the map does not connect
  national upload tests to individual crowd latency observations.
- [!] PR-2 needs permitted independent measurements with paired journeys
  or mobile observations. PR-3 needs a frozen model and genuinely
  disjoint spatial and temporal checks. No fitted score is available.

[Verification files](./index.md#evidence-follow-up)

## Received software and separate scientific holds, 21 December 2026

- [x] Existing source-qualification candidate and shared source/harness bindings
      were
  received through [PR #80](https://github.com/edithatogo/digitalequity/pull/80)
  at `df4abf699d7f664cf42db54e735809519f65e44b`. This exact main commit
  has tree `a5fdd7f6083569438da9862dc051ef974aebad74`; all 25
  composed source, test, receipt and current-binding paths are present.
- [x] `test_cci_measurements.py` and `test_gotrack_measurements.py`
  entered the explicit continuation inventory. The 101-tool current OpenGrep
  declaration retains the previous 99 tool entries and ten reviewed findings.
  The preceding failed continuation receipt remains historical evidence.
- [x] All twelve named pull-request required contexts passed and the actual
  receiving-main contracts, estimator, maintenance, standards, conflict and
  CodeQL push/dynamic workflows succeeded at the exact receiving commit.
- [!] Separate maintenance event observer refusals
  [50811987756](https://github.com/edithatogo/digitalequity/actions/runs/50811987756)
  and
  [50812254561](https://github.com/edithatogo/digitalequity/actions/runs/50812254561)
  are retained as operational Track 15 failures: the older centrally pinned
  producer did not recognise the two later approved workflow Git blobs.
  The producer-side reviewed correction reached
  [Repository Standards PR #645](https://github.com/edithatogo/repository-standards/pull/645)
  at `650cc11c63207b29dd4f3e674f4bc7ffd3c80826`; actual consumer
  adoption and future event qualification remain with the Track 15 integrator.
- [!] **Scientific PR-2 and PR-3 remain blocked** for source rights and
  identities, paired outside/mobile or properly instrumented reference trips,
  independent devices/journeys, prespecified spatial and temporal holdouts,
  actual training, uncertainty and separately reviewed validation. Neither
  source has been analytically admitted. No measured accuracy, prediction,
  fit, publication eligibility or archive acceptance is claimed.
