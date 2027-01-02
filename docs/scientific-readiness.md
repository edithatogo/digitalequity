# Scientific readiness without new empirical datasets

Workstream 4, 30 December 2026. Baseline:
`0c3127c9e2ddecdb085865cce50257f5ceda0393`.

The existing methods have substantial bounded numerical qualification. The
useful additional work is a repeated-sampling audit of the accepted causal
bridge and precise empirical execution contracts. No estimator, dependency,
provider replacement, source acquisition or manuscript is introduced here.
The
[versioned handoff](../conductor/verification/scientific-readiness-20261230/empirical-handoffs-v1.json)
defines 13 analytical packages under the existing tracks, not new tracks.

All nine causal and eight economic evidence requirements remain unchanged.
Track 11 outputs remain `not_estimable`, with null causal effects, QALYs and
ICERs. A correct synthetic calculation supplies no empirical policy result.

## Six distinct questions

- **Dimension:** Mathematical correctness
  - **Evidence that addresses it:** Derivation, estimand definition, exact
    identities and assumptions
  - **What it cannot establish:** That the assumptions describe a population
- **Dimension:** Numerical correctness
  - **Evidence that addresses it:** Independent reference calculations,
    tolerances and stability
  - **What it cannot establish:** Sampling coverage or identification
- **Dimension:** Software correctness
  - **Evidence that addresses it:** Input/refusal contracts, reproducibility,
    exact-source checks
  - **What it cannot establish:** An admissible scientific design
- **Dimension:** Statistical operating characteristics
  - **Evidence that addresses it:** Repeated sampling under a stated generator,
    with Monte Carlo uncertainty
  - **What it cannot establish:** Uniform validity beyond those generators
- **Dimension:** Empirical identification
  - **Evidence that addresses it:** Accepted assignment, exposure, comparison,
    measurement and scientific evidence
  - **What it cannot establish:** Transportability to another population
- **Dimension:** External validity
  - **Evidence that addresses it:** Independently supported population, setting,
    time and measurement transport
  - **What it cannot establish:** Supplied by a software or synthetic pass

“Bounded synthetic qualified” below concerns the specific recorded calculation.
It does not imply that all six dimensions have passed. A method that explicitly
refuses observations is not ready for empirical execution merely because a
dataset becomes available.

## New causal operating-characteristic evidence

The accepted deterministic estimator examples already check known effects,
cluster variance, unequal weights and cluster sizes, event composition,
anticipation, not-yet-treated controls and bootstrap repeatability. Their
matched shocks across treatment groups deliberately make numerical answers
known. That does not measure repeated-sampling coverage with independent arms.

The [new opt-in driver](../tests/qualify_outcomes_operating_characteristics.py)
uses the unchanged ModernDiD 0.4.1 bridge. It makes four prespecified
experiments, each with 512 independently seeded panels and both supported
inference modes: **2,048 panels and 4,096 fits**. There are five observations,
three pre-periods, onset at index 3 and two post-periods. Each independent
assignment cluster contains two members sharing its cluster-period Gaussian
error; fixed member offsets do not create additional independent observations.
The true treatment effect is one invented outcome unit.

The reference experiments contain 20 or 60 total clusters, balanced across
treated and never-treated arms. Two separate 60-cluster experiments add a
differential untreated trend of 0.5 per period or exchange the treatment labels
of one fifth of the clusters in each arm. The latter changes the reported-group
contrast: coverage against the original treatment effect is an identification
stress test, not a claim that uncertainty should repair exposure
misclassification.

The bootstrap retains the conditional SAP choice of 9,999 multiplier draws and
seed 20261220. Panel seeds are `20261230 + 100000 * case_index + replication`,
with zero-based indices. All four nonreference group-time cells define the
simultaneous family. Dynamic summaries duplicate that one-cohort family and are
not counted again. No design, seed or repetition count was selected from the
coverage results.

### Exact analytical coverage law

For `n` independent clusters in each arm, independent standard Gaussian
cluster-period errors give change-score variance two. The contrast variance is
`4/n`. The existing influence-function variance convention has expectation
`4(n−1)/n²`, without a finite-sample degrees-of-freedom correction. Its
studentised contrast follows `sqrt(n/(n−1)) * t(2n−2)`. Consequently its
nominal 95% **pointwise analytical** coverage is

\[
C_n = 2 F_{t_{2n-2}}\left(z_{0.975}\sqrt{(n-1)/n}\right)-1.
\]

An independent numerical integration over the chi-square variance distribution
checks this expression. The first smoke run's unsplit infinite-interval
quadrature missed the concentrated mass at 200 total clusters. The failed
summary is retained. Splitting the integration at known distribution scales
fixed the reference calculation without changing tolerances or the estimator.
The added check in the existing estimator suite covers all five scales.

| Total clusters | Exact analytical pointwise coverage |
| ---: | ---: |
| 20 | 0.920601759357 |
| 40 | 0.936342084521 |
| 60 | 0.941119633980 |
| 100 | 0.944778378361 |
| 200 | 0.947428771843 |

This law does not describe the multiplier-bootstrap bands. It demonstrates
why a cluster-count floor cannot guarantee nominal analytical coverage, even
under a favourable balanced Gaussian model. Cluster leverage, imbalance and
dependence also matter [1]. No alternative estimator or arbitrary new cluster
threshold is selected here.

### Executed results

All 4,096 fits returned. Every point contrast agreed with an independently
computed difference of cluster means; the largest absolute discrepancy was
`1.333e-15`. Every analytical variance agreed with the independent within-arm
sum-of-squares formula to at most `3.331e-16`. These are numerical findings,
separate from the coverage findings below.

- **Synthetic experiment:** Parallel trends, 20 clusters
  - **Selected-cell bias (Monte Carlo SE):** −0.00996 (0.02655)
  - **Analytical selected-cell coverage:** 471/512 = 91.99%
  - **Bootstrap whole-family coverage (95% Wilson Monte Carlo interval):**
    464/512 = 90.63% (87.79–92.86%)
- **Synthetic experiment:** Parallel trends, 60 clusters
  - **Selected-cell bias (Monte Carlo SE):** −0.00963 (0.01610)
  - **Analytical selected-cell coverage:** 482/512 = 94.14%
  - **Bootstrap whole-family coverage (95% Wilson Monte Carlo interval):**
    482/512 = 94.14% (91.76–95.87%)
- **Synthetic experiment:** Differential trend, 60 clusters
  - **Selected-cell bias (Monte Carlo SE):** 0.47778 (0.01612)
  - **Analytical selected-cell coverage:** 367/512 = 71.68%
  - **Bootstrap whole-family coverage (95% Wilson Monte Carlo interval):**
    29/512 = 5.66% (3.97–8.02%)
- **Synthetic experiment:** Misclassified exposure, 60 clusters
  - **Selected-cell bias (Monte Carlo SE):** −0.42235 (0.01569)
  - **Analytical selected-cell coverage:** 401/512 = 78.32%
  - **Bootstrap whole-family coverage (95% Wilson Monte Carlo interval):**
    402/512 = 78.52% (74.75–81.85%)

The bootstrap's selected-cell coverage differs from simultaneous coverage:
it was 96.68% at 20 clusters and 98.24% at 60 clusters. A favourable selected
cell must not be reported as successful coverage of the full family. Likewise,
covering all four cells with analytical pointwise intervals is not the
pointwise method's nominal promise; those results are retained only as a
diagnostic. Monte Carlo intervals quantify simulation uncertainty, not
uncertainty about Australian outcomes.

The 20-cluster simultaneous result is a retained negative finding. The
60-cluster result does not certify uniform coverage or adequate power. The
experiments do not assess unequal/influential clusters, non-Gaussian errors,
multiple cohorts, realistic serial/spatial dependence or arbitrary treatment
mechanisms. Those should be designed around an admitted empirical study,
not expanded into an unbounded synthetic campaign now. Existing warnings
and every planned replication remain in the evidence.

## Readiness by method

- **Method:** Binary staggered DiD
  - **Retained bounded qualification:** Independent numerical/inference checks;
    new bounded operating characteristics
  - **Real-data position and next evidence:** Existing native workflow and
    bridge; complete treatment/control producer, compatible source support and
    nine causal gates still required
- **Method:** Continuous dose and interference
  - **Retained bounded qualification:** Known fixed dose, cohort, quantile,
    graph and spillover calculations
  - **Real-data position and next evidence:** Fixed synthetic examples;
    empirical adapter and stronger cross-dose/interference identification remain
    unqualified
- **Method:** Sensitivity and partial identification
  - **Retained bounded qualification:** Exact scalar/binary-treatment bounds and
    provider comparisons
  - **Real-data position and next evidence:** Require target, support,
    restrictions and compatible full covariance; plug-in sets are not confidence
    regions
- **Method:** Conditional spatial BYM2
  - **Retained bounded qualification:** 448 parameter sets and 3,072 independent
    rate comparisons
  - **Real-data position and next evidence:** Synthetic-only binomial model;
    choose a valid empirical likelihood and prior before any adapter
- **Method:** Spatial posterior integration
  - **Retained bounded qualification:** Independent small-graph integration and
    covariance checks
  - **Real-data position and next evidence:** At most 12 available leaves, three
    per component and 20 trials/leaf; moments only, no national fit or
    interval-coverage qualification
- **Method:** Equity indices/decompositions
  - **Retained bounded qualification:** Exact rational/rank/conservation and
    independent SVD checks
  - **Real-data position and next evidence:** Point algebra available on
    admitted compatible support; sampling uncertainty and causal interpretation
    are not supplied
- **Method:** Threshold/digital-cliff prediction
  - **Retained bounded qualification:** 6,624 candidate checks and 1,720 outer
    predictions
  - **Real-data position and next evidence:** Synthetic-only; longitudinal
    compatible Access input and empirical admission missing; stability is
    descriptive
- **Method:** Mobile/indoor and travel calibration
  - **Retained bounded qualification:** Training/holdout and independent score
    arithmetic; subgroup harm retained
  - **Real-data position and next evidence:** Observed-packet checker exists;
    fit/score drivers are fictional; independent measurements and qualified
    empirical fitting/validation needed
- **Method:** Network resilience
  - **Retained bounded qualification:** Independent static/timed graph and
    service-window comparisons
  - **Real-data position and next evidence:** Deterministic scenarios only until
    actual dependencies, backup state and observed interruptions are verified
- **Method:** Health economics
  - **Retained bounded qualification:** Exact resource accounting and accepted
    provider comparisons
  - **Real-data position and next evidence:** Adequate arithmetic, absent
    identified effects/resources/prices/utilities; eight economic requirements
    remain binding
- **Method:** DCEA
  - **Retained bounded qualification:** Paired synthetic health and
    high-precision welfare comparisons
  - **Real-data position and next evidence:** Study 07 has no empirical input
    route; baseline health, displacement, normative choices and economic
    evidence needed
- **Method:** EVPI/EVPPI/perspective
  - **Retained bounded qualification:** Received bounded finite-law and provider
    checks
  - **Real-data position and next evidence:** Priors and conditional response
    models unvalidated for real decisions; a new local large-offset reference
    defect is handed to workstream 3
- **Method:** Sequential/robust decisions
  - **Retained bounded qualification:** Exact finite policy enumeration and
    timing comparisons
  - **Real-data position and next evidence:** Bounded solver callable for a
    scientifically admitted model; study likelihoods, costs, dependence and
    timing still absent

The existing
[spatial](../conductor/verification/track23-spatial-20261228/README.md) ,
[Study 04](../conductor/verification/track23-study04-20261228/README.md),
[shutdown](../conductor/verification/track23-shutdown-20261228/README.md) and
[timing/decision](../conductor/verification/track23-timing-20261228/README.md)
receipts remain unchanged. The estimator profile reran its established seven
checks because its numerical qualification entry point changed; this is
regression verification, not a new qualification claim for those methods.

## Scientific conditions that must reach the data and manuscript owners

The versioned handoff gives each package its variables, native unit, geographic
and temporal support, assumptions, exclusions, minimum support, validation,
sensitivities, non-estimability conditions, interface and expected evidence.
It requires these distinctions in particular:

- **Dose and interference:** ordinary parallel trends can identify dose-specific
  treatment-on-treated quantities while between-dose comparisons retain
  selection on treated outcomes [2]. Spatial interference can affect both
  controls and treated outcomes [3]. Excluding neighbours alone does not
  identify every direct or total effect.
- **Partial identification:** the local scalar and plug-in calculations are not
  a substitute for full covariance and reviewed restrictions in established
  Rambachan–Roth inference [4]. An assumed pre-period SE must not be described
  as a measured conservative bound.
- **Spatial likelihood:** successes and trials must refer to the same binary
  units and period. Repeated hospital episodes, age-standardised rates and
  provider predictions are not automatically binomial observations. The model
  fits leaves and aggregates ancestors; it does not fit observed counts at
  several geographic levels simultaneously. BYM2 scaling and disconnected
  component handling matter [5,6], but they cannot repair a wrong likelihood.
- **Spatial confounding:** the current smoother has no exposure regression
  coefficient. Adding another spatial estimator now is unjustified. A future
  effect model needs exposure-scale, confounder and residual-dependence
  assessment; recent smoothness-misspecification results reinforce that
  caution [7].
- **Prediction and calibration:** disjoint geography/time blocks must reflect
  repeated devices, journeys and areas. Fixture cluster minima are not
  empirical sample-size criteria. Precision targets, event support and
  calibration require explicit planning [8]. A stable hinge is neither a
  causal threshold nor a calibrated significance test.
- **Equity and economics:** grouped inequality omits unobserved within-group
  inequality. Decomposition terms are algebraic, not causal mechanisms. DCEA
  needs baseline health, identified effects, opportunity-cost displacement and
  explicit normative choices [9]. Recent Queensland feasibility work uses
  adult IRSAD support and existing cost-effectiveness estimates; it supplies
  neither Digital Equity effects nor a transferable threshold [10].
- **Information and networks:** EVSI needs a study-specific observation model,
  costs and timing [11]. A capture-fraction heuristic is not formal EVSI/ENBS.
  Exact sequential calculations assume fixed study order, conditional
  independence given state and a common terminal payoff; they do not model
  every benefit lost while waiting. N-k enumeration supplies no outage
  probabilities or clinical capacity.

No additional broad data-independent qualification was justified for the
already accepted spatial, threshold, network or exact decision calculations.
Their unresolved empirical assumptions cannot be resolved by adding more
invented examples. Future expansion should answer a named admitted problem.

## Cross-workstream negative finding

The
[EVPI handoff](../conductor/verification/scientific-readiness-20261230/negative-findings-v1.json)
records an exact-rational counterexample for the active local reference
`compute_evpi`. Two strategies with payoffs `1e16` and `1e16 + 2` in
opposite states have exact EVPI one. The local reference returns two for two
rows and zero when those rows are repeated to sizes 20, 40 or 200. Centring
gives one. The provider response is checked against this reference, so the
error can reject a correct provider answer. The installed provider was not
executed on this counterexample and its behavior is not asserted.

Workstream 3 owns the correction and active-provider comparison. Historical
bounded benchmarks are not rewritten. This workstream retains the failure,
source hash, exact input, oracle and acceptance requirements; it does not
replace or retire another owner's implementation.

## Replay and receiving

Use the physical, repository-local CPython 3.15.1 and the existing locked
environment. Provision before offline execution. From the repository root:

```sh
.venv/bin/python --version
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -I -B \
  tests/qualify_outcomes_operating_characteristics.py \
  --output-dir /absolute/fresh-external-evidence
make verify PYTHON=.venv/bin/python VERIFY_PROFILES=estimator
```

The default run retains exact compressed inputs, every returned fit or failure,
seeds, specification, environment/code identities, comparisons and artifact
digests. Smaller runs are software smoke checks, not replacements for the
recorded 512 repetitions. The new deterministic known-answer test is already
within the existing estimator inventory; no workflow changes are needed.

The
[evidence index](../conductor/verification/scientific-readiness-20261230/README.md)
separates executed local evidence, failed attempts, exact-source review and
protected receiving. Native platform qualification, source admission,
scientific model acceptance and publication remain separate.

## Primary methodological sources

1. MacKinnon, Nielsen and Webb (2023). Cluster-robust inference: a guide to
   empirical practice.
   [doi:10.1016/j.jeconom.2022.04.001](https://doi.org/10.1016/j.jeconom.2022.04.001)
   .
2. Callaway, Goodman-Bacon and Sant'Anna (2026). Difference-in-differences
   with a continuous treatment. *AER* 116(12), 4437–4483.
   [doi:10.1257/aer.20240137](https://doi.org/10.1257/aer.20240137).
3. Butts (2023 version). Difference-in-differences estimation with spatial
   spillovers. [arXiv:2105.03737v3](https://arxiv.org/abs/2105.03737v3).
4. Rambachan and Roth (2023). A more credible approach to parallel trends.
   [doi:10.1093/restud/rdad018](https://doi.org/10.1093/restud/rdad018).
5. Riebler et al. (2016). An intuitive Bayesian spatial model for disease
   mapping that accounts for scaling.
   [arXiv:1601.01180](https://arxiv.org/abs/1601.01180) .
6. Freni-Sterrantino, Ventrucci and Rue (2017 preprint). A note on intrinsic
   conditional autoregressive models for disconnected graphs.
   [arXiv:1705.04854](https://arxiv.org/abs/1705.04854).
7. Bolin and Wallin (2026; online 2025). Spatial self-confounding:
   smoothness-related estimation bias in spatial regression models.
   [doi:10.1093/biomet/asaf076](https://doi.org/10.1093/biomet/asaf076).
8. Riley et al. (2024). Evaluation of clinical prediction models, part 3:
   calculating the sample size required for an external validation study.
   [doi:10.1136/bmj-2023-074821](https://doi.org/10.1136/bmj-2023-074821).
9. Asaria, Griffin and Cookson (2016). Distributional cost-effectiveness
   analysis: a tutorial.
   [doi:10.1177/0272989X15583266](https://doi.org/10.1177/0272989X15583266) .
10. Moriarty et al. (2026, ahead of print 28 September). Routine distributional
    analysis of health inequality impact by socioeconomic group: technical
    feasibility study in Queensland, Australia.
    [doi:10.1016/j.vhri.2026.102127](https://doi.org/10.1016/j.vhri.2026.102127)
    .
11. Rothery et al. (2020). Value of information analytical methods: Report 2
    of the ISPOR Value of Information Analysis Emerging Good Practices Task
    Force.
    [doi:10.1016/j.jval.2020.01.004](https://doi.org/10.1016/j.jval.2020.01.004)
    .
