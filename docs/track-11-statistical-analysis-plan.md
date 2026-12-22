# Track 11 conditional statistical analysis plan

Status: **conditional preparatory freeze; independent technical review passed**.
Date: 20 December 2026, Australia/Brisbane.
Accepted source baseline: `221369dba5d91396bc1950e50d7378754b9dec5f`.

This plan freezes the admission rules and the choices that can be specified
without inventing exposures or effects. It is not an admitted empirical design,
a claim of prospective preregistration, or scientific approval. The available
outcomes and earlier descriptive analyses have already been inspected. All nine
causal requirements remain missing or insufficient. No cohort, causal effect,
standard error, confidence interval or economic benefit is supplied.

The companion
[conditional protocol](../conductor/protocols/track-11-conditional-sap-20261220.json)
retains machine-readable decisions. The existing
[readiness contract](../tools/source_readiness.py),
[Track 06 contracts](../contracts/track-06/0.1.0/README.md) and
[qualified estimator bridge](../tools/outcomes_estimator.py) remain
authoritative.
A passing checklist permits independent scientific review; it does not identify
an effect. A separate reviewing agent checked this preparatory plan against the
accepted source receipts and production implementation. That technical review
does not approve an identified empirical estimand or design.

## 1. Decision question and candidate estimand

The candidate question is whether a verified change in publicly available mobile
service changes published potentially preventable hospitalisation (PPH) outcomes
among residents of the affected native health areas, compared with the outcomes
those areas would have had without that change.

The candidate estimand is the group-time average treatment effect on treated
areas, `ATT(g,t)`, where `g` is the financial year containing a verified first
qualifying operational event. It is an effect of the prespecified area-level
service intervention. It is not an effect of individual adoption, handset use,
telehealth use, population coverage or a particular technology unless those
exposures are separately identified.

The historical HPF50 count series is a calendar candidate. If subsequently
admitted as the primary outcome, its unit is published PPH separations per
native
SA3-year. It is neither a patient-level risk nor a count of distinct patients.
Count effects cannot be divided by an unrelated population, multiplied by
national average costs, or converted directly to QALYs.

The exact primary outcome, exposure rule, units, comparison support and estimand
must be accepted together in a reviewed design amendment before fitting. A new
outcome chosen after inspecting estimated effects requires a new labelled
exploratory analysis, not a replacement primary specification.

## 2. Current evidence and nine causal requirements

The
[historical feasibility receipt](../conductor/verification/track-11-20261219/feasibility.json)
and
[source interpretation](../conductor/verification/track-11-20261219/README.md)
support bounded calendar and source comparisons. The
[commissioning sensitivity](../conductor/verification/track-08-20261219/commissioning/verification.json)
preserves competing asset attribution.

- **Requirement:** Operational timing
  - **Current state:** Insufficient
  - **Required evidence before admission:** Asset, operator, technology and
    service identity; verified first-service or commissioning interval;
    continued operation and reversal history.
- **Requirement:** Comparison support
  - **Current state:** Missing
  - **Required evidence before admission:** Complete, source-backed service
    histories for the same study window and scope; absence from a funding list
    is insufficient.
- **Requirement:** Independent clusters
  - **Current state:** Missing
  - **Required evidence before admission:** An assignment and interference map
    of genuinely independent native outcome units; repeated years or towers
    cannot multiply units.
- **Requirement:** Pre-intervention outcomes
  - **Current state:** Insufficient
  - **Required evidence before admission:** Accepted cohorts aligned to at least
    three clean native pre-periods and two post-periods, including the onset
    period.
- **Requirement:** Outcome comparability
  - **Current state:** Insufficient
  - **Required evidence before admission:** One admitted definition, measure,
    subgroup, native geography and edition, or a separately qualified
    measurement bridge.
- **Requirement:** Positivity
  - **Current state:** Missing
  - **Required evidence before admission:** Treated and eligible comparison
    histories with defensible common support and no structural assignment
    separation.
- **Requirement:** Spillovers and reversals
  - **Current state:** Missing
  - **Required evidence before admission:** Service footprints, neighbouring
    exposure and withdrawal/restoration histories, with a reviewed interference
    rule.
- **Requirement:** Reviewed estimand
  - **Current state:** Missing
  - **Required evidence before admission:** Scientific review of the identified
    target population, intervention, comparator, outcome, weighting and
    interpretation.
- **Requirement:** Reviewed design
  - **Current state:** Missing
  - **Required evidence before admission:** Scientific review of assignment,
    assumptions, support, source admission and the exact frozen design passed to
    the native producer.

Accepted bounded receipts can satisfy their own evidential questions
immediately.
There is no requirement that every task in Tracks 07, 08, 09, 12 or 13 finish
first. Conversely, completion of an upstream source check cannot confer a
different scientific property.

## 3. Timing and exposure admission

Keep funding, award, nomination, construction, programme completion,
commissioning, first public service, observed service, temporary outage,
restoration, withdrawal and reversal as different events. A positive signal can
come from other equipment. A negative observation does not prove absence of
prior service or uninterrupted non-exposure.

Use the exact operator, host, technology and service members in the canonical
network scope. Point membership of a tower in an SA3 does not establish
population exposure or the radio service boundary. Do not label an entire area
treated from a nearest-tower join or an unreviewed radius.

Preserve half-open operational intervals and their source precision. The full
first-event interval must fall inside one native annual outcome period for the
current bridge to assign a cohort. Do not use its midpoint, the latest possible
date, a funding month or a national first activation as the local onset.
Unresolved area-period exposure remains unknown and ineligible as a comparator.
The onset-year effect concerns the observed partial-year availability. It is not
a full-year effect and is not prorated from assumed service days. Later event
horizons remain separate.

The production bridge assumes absorbing binary treatment. A withdrawal,
interruption, restoration or changing dose must not be recoded as uninterrupted
first adoption. Such histories require a separately justified and qualified
design. A coverage reclassification or a changed prediction edition is not an
intervention.

Primary anticipation is provisionally zero annual periods, conditional on
evidence supporting no earlier behavioural or service response. One annual
period is the prespecified timing sensitivity. Neither choice fills missing
dates. If substantive evidence requires another anticipation window, amend and
review the protocol before fitting; do not choose the window from the result.

## 4. Calendar, independent units and comparison histories

The current historical screen contains six native FNQ SA3s. HPF50 has six
financial years, 2012–13 through 2017–18. Under the existing three-pre/two-post
floor, only 2015–16 and 2016–17 are calendar candidates with zero anticipation;
only 2016–17 remains with one year. These are possible calendar positions, not
assigned cohorts.

The accepted production implementation also requires at least 20 independent
clusters overall, five treated clusters per cohort and five eligible comparison
clusters at every relevant post-period. Six native areas cannot meet the total
cluster floor. Twelve site records, 36 area-years and repeated outcome measures
do not create additional independent units. These software floors are not a
power calculation or proof of independence.

Additional native outcome areas may provide comparison support only after their
histories, selection process, measurement and interference are accepted. Do not
expand the region merely to reach a numerical minimum. Freeze all unit IDs,
cluster membership, periods and weights before an empirical fit. A cluster
cannot contain different treatment cohorts in the current implementation.

The primary comparison rule is study-never-treated within the exact frozen
window, conditional on a complete inventory. Not-yet-treated comparisons are
eligible as a separately prespecified sensitivity only when their entire
relevant untreated and anticipation histories are verified. Do not switch
comparison rules because one produces significance or clears an empty cell.

Current
[public panel admission](outcomes-sources.md#exposure-panel-and-interpretation)
does not yet qualify a complete empirical treatment/control inventory. The
existing complete-inventory producer has synthetic qualification only. Public
inventory evidence and its native producer require independent qualification;
a Boolean or a source hash cannot replace that work.

## 5. Outcomes, geography and missingness

Use usual-residence native health geography, not facility location or nominal
tower location. Retain source release, area code, boundary vintage, definition,
measure, subgroup, units, standardisation and reporting window in every key.
PPH counts, crude rates, standardised rates, bed days, GP services and mortality
are distinct outcomes.

HPF37, HPF50 and HPF76 remain separate editions. Their overlapping values,
population denominators, bed days and geography do not all agree. A population
correspondence or repeated code does not certify patient assignment, rates or
utilisation. Do not backfill, interpolate or pool the editions. HPF50 calendar
qualification also does not extend the native HPF76 importer automatically.

Retain missing, suppressed, not applicable, unknown and observed zero
separately. Do not reconstruct suppressed cells or infer denominators from
rounded rates. Report all excluded units, periods and reasons before fitting.
The qualified bridge requires a balanced panel and refuses silent unit loss.
A separately justified restricted panel must be frozen as a design amendment,
with its selection implications reported.

Assess whether availability or suppression changes with exposure, remoteness,
population size or outcome burden. Where that mechanism cannot be characterised,
retain the identification hold. No multiple imputation or reweighting engine is
added without an admitted missingness problem and separately qualified method.

## 6. Identification assumptions and confounding

Document the actual rollout decision process: nomination, eligibility,
prioritisation, co-funding, procurement and construction constraints. Funding
selection is not random assignment. A shortlist is neither an untreated control
group nor an instrument. Outcome-related investment can invalidate unconditional
parallel trends even if a pretrend test is not significant.

The existing bridge is intercept-only, with no covariate adjustment. Its
doubly robust implementation does not remove confounding when supplied only an
intercept. Admission therefore requires a defensible unconditional parallel
trends argument for the frozen comparisons. If adjustment is necessary, retain
the hold until a thin extension to an established estimator is justified,
independently qualified and reviewed.

Review changes in population composition, migration, workforce, healthcare
supply, pandemic conditions, billing and item definitions, affordability,
handset access and fixed broadband. Do not adjust for post-treatment mediators
as if they were baseline confounders. Document which factors are observed,
which are stable by evidence, and which remain unresolved.

Define interference from accepted service and dependency evidence. Shared
service areas, transport routes and health-service use can link otherwise
distinct SA3s. A geographic buffer is an analyst rule requiring justification,
not an observed network boundary. Freeze exclusions and cluster membership
before the effect fit. Retain unknown contamination and reversals explicitly.

Aboriginal and Torres Strait Islander data governance, community interpretation
and policy acceptance remain separate requirements. Technical review does not
supply those decisions.

## 7. Estimation, inference and multiplicity

Reuse `moderndid.att_gt` and `aggte` through the pinned Track 06 bridge and its
qualified runtime. Current settings are balanced panel, absorbing binary
treatment, intercept-only doubly robust estimation, universal base period
`g - anticipation - 1`, fixed positive unit weights and explicit assignment
clusters. Runtime qualification is version-specific; current online
documentation cannot qualify a different package or interpreter.

Use equal native-area weights for the conditional count estimand unless a
separately reviewed target population requires fixed baseline population
weights. Time-varying weights are unsupported by the current bridge. Report
cohort mass and contributing cohorts at every event time.

The preparatory inference choice is cluster multiplier bootstrap with 9,999
iterations, seed 20261220 and alpha 0.05, subject to the existing supported
range and a successful native qualification. The primary inferential family is
the full group-time set for one admitted primary outcome. Dynamic aggregation
is secondary and retains its own interval family and changing composition.
Separate simultaneous bands are not joint coverage across all outcomes and
summaries.

Additional PPH categories or outcomes are exploratory unless a reviewed
multiplicity strategy is frozen before fitting. A normalised reference-period
zero has no estimable standard error and is not evidence of a null effect.
Retain warnings, all attempts, changed support and failed or degenerate
uncertainty as failures, not missing successful runs.

## 8. Pretrends and sensitivity analysis

Show all available clean pre-treatment group-time contrasts and their
uncertainty. A non-significant pretest does not establish parallel trends; do
not select the reported design after screening on a pretest. With anticipation,
distinguish clean pre-periods from potentially affected anticipation periods.
The bridge can report an unavailable clustered Wald test; retain that
unavailability.

Use the existing seven sensitivity dispositions: placebo timing, outcome lag,
exposure threshold, spillover exclusion, native geography, measurement regime
and standardisation. Each sensitivity requires its own compatible inputs.
A failed or unsupported alternative remains unavailable; it is not a passing
robustness check.

Placebos use only uncontaminated pre-treatment outcomes. Lags retain original
treatment timing and comparator eligibility while restricting later event
horizons. Threshold changes cannot relabel earlier exposure as untreated.
Alternative geography or standardisation requires a qualified native outcome,
not an area exclusion or geometric allocation.

The anticipation and source-attribution calendar checks already executed remain
readiness evidence. They are not effect sensitivity analyses. If a study becomes
identified, prespecify substantively justified departures from parallel trends
and use an established implementation of Rambachan–Roth sensitivity analysis.
The restriction family, units, range, target contrast and complete covariance
input require review before that run. No assumed covariance, arbitrary trend
perturbation or custom estimator is introduced by this preparatory plan.

## 9. Alternative designs

No alternative currently remedies the missing exposure and comparison
histories. Interrupted time series requires a defensible interruption and
concurrent-change model. Regression discontinuity requires a documented
assignment threshold and running variable. Instrumental variables require an
independent instrument and defensible exclusion restriction. Synthetic control
requires a credible donor pool and adequate comparable prehistory. Methods for
repeated or reversible treatment require observed treatment histories.

A method may be reconsidered when its actual identifying evidence is admitted.
Keep the existing scientific hold instead of choosing a method solely because
it can return a number on a small or incomplete dataset.

## 10. Economic handoff and reporting boundary

An admitted estimate must retain outcome units, geography, effect horizon,
population weighting, uncertainty and source identity. It can enter an economic
model only when the decision problem and resource or utility mapping are
compatible. An area-level standardised rate is not a count of avoidable local
admissions, and a PPH separation does not have an assumed QALY value. A
reduction
in PPH separations is not automatically a health gain: changed access and
ascertainment can also alter utilisation.

Until those conditions hold, report `not_estimable`, explicit reasons and null
effects. Do not translate this into no effect, cost-effectiveness, no
cost-effectiveness or zero value of information. Descriptive source work can
continue independently.

## 11. Execution and independent review requirements

Before any empirical fit, retain an amendment containing the exact source and
terms locks, qualified native import and exposure producer receipts, full unit
and period inventories, estimand and design decisions, and frozen file hashes.
Record independent scientific review separately from automatic technical
review. Preserve the accepted preparatory version and all rejected candidates.

Run the existing source verification, native eligibility, estimator numerical
qualification and report validation for the accepted scope. Independently
recompute selected group-time contrasts from admitted inputs and compare the
unchanged support and uncertainty with an independently executed established
implementation. A hand-calculated point estimate alone does not verify
bootstrap uncertainty.

Retain actual commands, software and runtime identities, input/output hashes,
warnings, attempted runs, failed checks, correction decisions and the reviewer
record. New execution uses fresh external output directories. Original source
bytes and derived research tables remain outside Git; compact permitted
receipts belong in the repository.

The present plan records no new estimator run or local test pass. It does not
modify the qualified bridge, native contracts or historical evidence.

## 12. Primary method references

- [Callaway and Sant'Anna, group-time DiD](https://arxiv.org/abs/1803.09015):
  registered source `METHOD-G06-CS`; published DOI
  `10.1016/j.jeconom.2020.12.001`.
- [Sun and Abraham, heterogeneous event studies](https://arxiv.org/abs/1804.05785):
  registered source `METHOD-G06-SA`; published DOI
  `10.1016/j.jeconom.2020.09.006`.
- [Author-maintained att_gt documentation](https://bcallaway11.github.io/did/reference/att_gt):
  estimand, comparison, anticipation, weighting and inference semantics;
  methodological reference only.
- [Rambachan and Roth, parallel-trend sensitivity](https://economics.mit.edu/research/publications/more-credible-approach-parallel-trends):
  published DOI `10.1093/restud/rdad018`; candidate sensitivity method, with
  execution and runtime admission still required.
