# TRACK-11 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

## TRACK-11-PR-1 — Readiness and design

Prerequisites: TRACK-08, TRACK-09, TRACK-10.

Create a machine-readable study readiness report that identifies actual
operational timing, untreated/not-yet-treated comparisons, independent
clusters, pre-periods, comparable outcome definitions, positivity and estimand
review.

- [x] Define/check source, method and failure invariants with meaningful
      fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile
      registry/receipts.

### Current acceptance — 18 December 2026

**Readiness contract passed.** Nine causal and eight economic gates produce
explicit missing/insufficient reasons; outputs remain null. Even all passed
gates only permit independent scientific review. Descriptive analysis remains
independent.

Evidence:
[current receipts](../../verification/continuation-20261218/readiness/).

### Evidence binding — 20 December 2026

- [x] Bind every passed causal or economic gate to locally verified evidence
  through the existing source lock and source root. Check absent evidence locks,
  unverified references, changed digests and the CLI path with synthetic inputs.

The continuation profile passed 214 tests in ten suites on Python 3.12.16 at
local implementation revision `a946aacc`. The retained missing/insufficient
study
output matched the preceding helper byte for byte. Hosted receiving checks
remain separate.

Missing and insufficient gates retain their existing results. Passing evidence
identity checks permits independent scientific review only; effects, ICERs and
QALYs remain null. Historical receipts retain their original source revision;
replay them with that revision rather than replacing their recorded digests.

## TRACK-11-PR-2 — Causal study

Prerequisites: TRACK-11-PR-1.

Freeze an estimand, design and sensitivity protocol only when evidence supports
it; reuse the qualified ModernDiD bridge. Demonstrate parallel-trend
sensitivity, spillover handling and design estimability before interpreting
effects.

- [x] Enumerate feasible pre-periods and check the source calendars.
- [x] Exercise exclusions and anticipation against independent enumeration.
- [x] Verify the refusal to infer a cohort from programme milestones.
- [!] Verify actual timing and counterfactual support before freezing
  the design, running an empirical analysis or reviewing effects.

### PR 2 acceptance on 18 December 2026

**Causal study blocked by evidence.** Require verified onsets/history, complete
untreated/not-yet-treated inventory, independent clusters, pre-period
alignment, overlap, spillover/reversal evidence and reviewed estimand/design.
Existing ModernDiD computation remains available without an identified public
study.

Evidence:
[current receipts](../../verification/continuation-20261218/readiness/).

## TRACK-11-PR-3 — Health economics

Prerequisites: TRACK-11-PR-2.

Require identified effects plus sourced resource quantities, unit-cost year,
perspective, horizon, discounting and outcome/utility mapping. Propagate effect
and cost uncertainty; distinguish scenario costing from empirical
cost-effectiveness.

- [x] Test pricing, discounting and paired uncertainty with fictional data.
- [x] Reconcile funded identities and verify that ratings cannot supply
  costs. Check the Queensland spending cells and suppression rules.
- [x] Review and fix ambiguous scope and incomplete inventory handling.
- [!] Identify benefits, resource use, prices, utilities and the joint
  model under a reviewed protocol before estimating cost-effectiveness.

### PR 3 acceptance on 18 December 2026

**Health economics blocked by evidence and unselected sources.** No identified
effects, sourced resource quantities, selected/admitted unit-cost or utility
datasets, perspective/horizon/discounting protocol or joint uncertainty model
are established. No empirical ICER or QALY result is produced.

Evidence:
[current receipts](../../verification/continuation-20261218/readiness/).

## Independent scientific qualification — 30 December 2026

- [x] Qualify the existing estimator's finite-sample operating characteristics
  in a prespecified synthetic domain, including a known analytical coverage
  law and the separately labelled simultaneous multiplier bootstrap. Keep the
  nine causal and eight economic requirements and all empirical holds intact.
- [x] Prepare versioned evidence requirements and method limitations for the
  source and manuscript owners. Shared Conductor registers remain with the
  receiving integrator; no provider replacement or source acquisition is owned
  by this continuation. See the
  [ownership record](../../verification/scientific-readiness-20261230/ownership-v1.json).
- [x] Complete the three-role independent panel for the corrected frozen
  candidate. The [reconciled review](../../verification/scientific-readiness-20261230/reviews-v2.json)
  records three passes and preserves the initial required corrections.
- [x] Complete protected receiving through
  [PR #335](https://github.com/edithatogo/digitalequity/pull/335).
  All eleven required contexts passed on reviewed head `f67aed33`; protected
  squash receiving completed as `0a22a74d963ad92607f5dad7b99dfe8ca6e907f9`
  at 22:29 Brisbane on 30 December. The completed remote branch was pruned.
  The [receiving receipt](../../verification/scientific-readiness-20261230/receiving.json)
  binds the actual merge, identical reviewed tree, checks and preserved holds.

The unchanged bridge completed 4,096 fits. Independent point and analytical
variance comparisons passed; bounded simultaneous coverage at the 20-cluster
floor was 464/512 (90.63%, Monte Carlo Wilson interval 87.79–92.86%). This is a
retained limitation, not an estimator replacement or a new empirical result.
The [scientific handoff](../../../docs/scientific-readiness.md) preserves the
conditional SAP, all nine causal and eight economic requirements, and null
effects, QALYs and ICERs.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Apply the actual estimator minimum of three clean pre-periods and two
  post-periods to `tools/study_calendar.py`. High risk of mistaking one
  contrast for study readiness. (f39295e)

### Review report — 18 December 2026

Ten tests passed, including period boundaries. An independent check covered
4,536 calendar cases for reference and contrast arithmetic. The
[calendar replay](../../verification/track-11-20261218/README.md) against the
corrected timing evidence changed only input and tool hashes (78bf547). Even
the latest possible onset for the 12 bounded sites would require observations
starting by 2015–16, or 2014–15 with a year of anticipation.

Keep both studies blocked. Neither observed calendar meets the production
requirement. Earlier series alone would still leave assignment, controls and
identification unresolved. No estimates or economic extrapolation.

### Historical and cost review, 19 December 2026

- [x] Check each outcome edition in its own geography. Preserve the
  smallest correspondence weights and compare currency to cents after
  the eb65908 fix. The
  [feasibility checks](../../verification/track-11-20261219/README.md)
  passed 59 focused tests and independent enumeration of 400 missing-year
  and anticipation combinations. Substituted editions were rejected.
- [x] HPF 50 alone provides enough calendar years. Without anticipation,
  2015–16 and 2016–17 qualify for timing review. With one year of
  anticipation only 2016–17 remains. No treatment cohort was assigned.
- [x] Check 480 HWE 108 expenditure rows and preserve 40 unavailable
  Queensland episode counts. All seven overlapping national denominators
  disagree with HPF 76. Do not transfer average costs between releases.
- [!] Both studies remain blocked. The nine causal and eight economic
  requirements still prevent effect, ICER and QALY estimates.

[Independent review and revision mapping](../../verification/continuation-20261219/evidence-review.json)

### Conditional calendar exclusions on 19 December 2026

- [x] Check the first reported national activations in December 2015,
  on 8 March 2017 and in June 2018. The
  [round screen](../../verification/track-11-20261219/round-calendar/verification.json)
  assumes complete first-activation reporting, consistent definitions
  and correct project identities.
- [x] Among 12 positive June 2019 records, rule out seven candidates
  in 2015–16 and two in 2016–17 for the funded build or upgrade.
  Ten of the remaining 15 site-years permit only partial-year exposure.
  With a year of anticipation, only 2016–17 remains. The same two
  Round 3 records are excluded in both calendars. Ten fixture tests
  passed on each platform. The native reports matched.
- [!] PR-2 remains unidentifiable. No local date, cohort, untreated
  comparator or health-area assignment follows from this exclusion.
  PR-3 still lacks an identified benefit for economic analysis.

### Health economics review on 19 December 2026

- [x] Match 77 Queensland Stage 1 sites in both registers against all
  258 funded sites. An independent SQL join on the repeat capture
  reproduced nine matches among 31 regional sites, all within the 19
  from rounds 1 and 2. The other sites have unknown treatment histories.
- [x] Check the
      [economic calculation](../../verification/track-11-20261219/economic-support/verification.json)
  with 12 fixtures on each platform. The two fictional outputs matched.
  The public outputs also matched, including all eight unresolved gates.
- [!] Six lead-acid and three zinc-bromine labels identify upgrade
  types only. The registers give post-upgrade ratings. They omit the
  change in capacity, observed runtime, battery counts and local prices.
  Descriptive hospital spending cannot supply those costs. PR-3 remains
  blocked and the estimated effect, incremental cost, ICER and QALY
  gain remain absent.

### Attribution sensitivity on 19 December 2026

- [x] Hold eight reports fixed and vary attribution of the four signals
  observed before completion. All 16 subsets give nine distinct round
  profiles. Each of the two Priority Locations is excluded in both
  candidate financial years. The two disputed Round 2 sites can add at
  most two compatible site-years between them.
- [x] Verify
      [both calendars](../../verification/track-08-20261219/commissioning/verification.json)
  by direct enumeration. Without anticipation, 13 to 15 site-years
  remain compatible, including eight to ten partial years. With one
  year of anticipation, eight to ten remain, including three to five
  partial years. The 11 fixture tests passed on both platforms.
- [!] These are conditional counts under selected attribution rules.
  Even the eight fixed reports may reflect other equipment. No
  probability, exposure, comparison area or effect follows from them.

## Public evidence and verification follow-up, 19 December 2026

- [x] Verify funding scope, timing and cost units before using
  any amount as a health economics input.
- [x] Recalculate all feasible denominators at published and wider
  precision. Four of eight rounds have no integer solution at printed
  precision. In the wider analysis, 103 and 181 remain inconsistent
  with 102 and 182 funded projects in Rounds 3 and 5.
- [!] PR-2 needs supported onsets, comparison histories, independent
  clusters and a reviewed design. Nominations alone supply no controls.
  PR-3 needs effects, local quantities, marginal prices, utility inputs
  and uncertainty. Effects, ICERs and QALYs remain unestimated.

[Verification files](./index.md#evidence-follow-up)

## Reviewed conditional preparation — 20 December 2026

This continuation uses accepted bounded receipts from Tracks 07, 08, 09, 12
and 13. It does not require unrelated upstream work to finish. The nine causal
and eight economic requirements remain scientific acceptance gates.

- [x] Reconcile 18 accepted receipt identities, source-specific support and
  the actual native estimator constraints. Six historical FNQ SA3 units do
  not meet the current 20-cluster floor; site counts and repeated years do
  not create independent units.
- [x] Freeze the reviewed conditional statistical analysis plan and economic
  preparation protocol. Include the decision tree, uncertainty workflow,
  estimation and model-selection boundaries, source candidate dispositions,
  sensitivity requirements and explicit activation conditions.
- [x] Independently verify the existing readiness and economic refusal
  helpers: 20 and 12 tests passed under Python 3.15.1. Independently
  enumerate all 16 attribution subsets and nine round profiles. These checks
  confer neither empirical design acceptance nor a new native qualification.
- [x] Resolve the four preparatory review findings: DOI formatting, IHACPA
  update metadata, immutable rejected-library references and effect-unit
  requirements for net monetary benefit.
- [x] Prepare the additive contribution and reproducibility commands for
  the existing integrator. Shared registries, harness composition and
  receiving acceptance remain with that owner.
- [!] The full continuation verification was interrupted by executor loss.
  Completed individual observations are retained separately; no full-profile
  pass is claimed. A later provisioning attempt could not obtain a compatible
  PyYAML wheel and was not substituted with another Python version.
- [x] Integrator: receive the exact contribution, reconcile shared status
  under existing ownership and perform the applicable composed checks.
  [PR #79](https://github.com/edithatogo/digitalequity/pull/79) received the
  original 13 paths; see the
  [bounded receiving receipt](../../verification/track-11-20261221/receiving-main.json).
- [!] Empirical design, effects, incremental costs, QALYs, ICERs, net monetary
  benefit and value of information require admissible evidence and separate
  scientific acceptance. Conditional preparation does not complete this track.

[Preparation, evidence and replay](../../verification/track-11-20261220/README.md)
retains the protocols, independent reviews, source identities and execution
limits. Existing source helpers and estimators are unchanged.

## Protected technical reception — 21 December 2026

- [x] [PR #79](https://github.com/edithatogo/digitalequity/pull/79)
  protected-squash merged as `9f0cdb7e905cb9cd47f2c2abcaf2298a2084c5ee`,
  tree `ef28f7ced9cade29586cad7d3444e00f3a511b82`. The reviewed 13 source blobs
  and the
  intervening main files were preserved without conflict or force push.
- [x] Verify all eleven required contexts on the actual receiving-main SHA;
  record those checks and the finished code/security reviews in the
  [receiving receipt](../../verification/track-11-20261221/receiving-main.json).
- [!] Independent Track-15 `observe-startup` maintenance checks failed on
  receiving main. Their retained failures belong to the existing maintenance
  owner and are not Track-11 required receiving checks.
- [!] Subsequently received Track-13 radio/trajectory diagnostics and pending
  Track-08 KMZ qualification cannot supply local first-service dates, untreated
  comparison histories, independent outcome panels or observed marginal costs.

**Result:** Conditional causal/economic preparation is technically received.
All nine causal and eight economic scientific gates remain unresolved;
TRACK-11-PR-2 and TRACK-11-PR-3 stay blocked with no empirical effect, QALY,
ICER or value-of-information estimate.

## Public-data agent review and outreach close-out — 22 December 2026

- [x] Close out unsent external custodian requests (`emails_sent: 0`). Further
  work uses public data and independent agent review only unless the user
  explicitly consents to outreach.
- [x] Complete two-agent read-only public-data audit (Public Data Scout and
  Independent Scientific Reviewer), recorded in
  [public-data-agent-review.json](../../verification/track-11-20261222/public-data-agent-review.json).
  Across the 17 gates: 5 are passable via public data plus agent review
  (national clusters, outcome comparability, descriptive estimand, perspective
  and horizon, discounting), 5 are partial or scenario-only, and 7 remain
  blocked under public-data-only.
- [!] Preserve `causal.status=not_estimable`, `economic.status=not_estimable`,
  and null effect, QALY and ICER outputs. Recommended next public-data step:
  `PR-2a` (national AIHW HPF76 SA3 suppression audit, IHACPA NEP26
  scenario-only threshold framing, and agent-reviewed governance freeze).
- [x] Route the 22 December follow-on to
  [Track 17](../track_17_dapane_voiage_decision_analytics_20261222/plan.md).
  Its [PR-2a receipt](../../verification/track-17-20261222/pr1-dapane-and-pr2a.json)
  covers synthetic HPF76 suppression checks, NEP26 scenario framing
  and the three protocol choices. Dapane supersedes standalone
  `mchs`. The [current provider checks](../../verification/track20-stage-b1/README.md)
  cover Dapane and Voiage on bounded examples.

## Evidence status on 28 December 2026

The [two health intake attempts](../../verification/track25-observation-selection-20261227/README.md)
did not recover the required originals and terms. Keep all nine
causal and eight economic gates unresolved. Neither the
[shutdown comparison](../../verification/track23-shutdown-20261228/README.md)
nor the [synthetic decisions](../../verification/track23-timing-20261228/README.md)
provide an observed treatment effect or a project cost.
