# TRACK-23 — Plan

Status: **in_progress**. All fixtures in the software comparisons are
synthetic. The [Track 21 and 22 inputs](../../stacked-prs.md) remain
prerequisites for any application to actual areas. No study is admitted
by the presence of a working example.

## Slice 1 — `TRACK-23-PR-1`: `BYM2` Spatial Smoothing & Equity Decomposition
- [x] Retain the initial synthetic smoothing and decomposition examples
  as the baseline. The neighbour iteration did not establish a scaled
  BYM2 fit or full support through the parent chain.
- [x] Fit a [conditional binomial model](../../../docs/spatial-equity.md)
  at fixed hyperparameters. Check the covariance scale, independent
  reference solver, population rollups and missingness and disclosure
  rules. Keep ILOC and IARE outside the fitted sample.
- [x] Qualify the weighted inequality indices, tied payment ranks and
  counterfactual decompositions separately from spatial smoothing.
  The SII, RII and Kakwani comparisons use ordered strata. The
  [decomposition checks](../../../docs/spatial-equity.md#equity-indices)
  require matching categories and compare a known three-factor design.
  No factor is interpreted as a cause.
- [x] Compare [posterior rates](../../../docs/spatial-posterior.md)
  against independent integration on a small synthetic graph.
  Include the covariance of siblings and shared parameter uncertainty.
  Retain convergence diagnostics and withhold unsupported estimates.
  The [three comparisons](../../verification/track23-spatial-20261228/README.md)
  cover synthetic calculations and their independent checks.
- [ ] Require admitted source support, boundary reconciliation,
  governance and disclosure decisions before any application beyond
  the invented examples.

- [x] Exercise the [Study 04 grouped fitter](../../../docs/grouped-hinges.md)
  with invented Access scores. Keep the linear model, all eligible
  and rejected decile models, training-only knots, validation support
  and equal-area loss. Verify portable predictions separately.
- [x] Verify [jurisdiction and year holdouts](../../../docs/outer-holdouts.md)
  on invented panels. Compare the same observations, report missing
  support and test the descriptive stability rule. Preserve the
  empirical and publication holds. No longitudinal Access series
  is admitted for the [Study 04 protocol](../track_25_research_execution_and_manuscripts_20261223/portfolio/study-04.md).
  The [Study 04 checks](../../verification/track23-study04-20261228/README.md)
  cover training, outer comparison and compiled prediction.

## Slice 2 — `TRACK-23-PR-2`: Continuous-Dose & Staggered DiD with Spillovers
- [ ] Implement `moderndid` + HonestDiD using RRL 3G-only reliance for the
  Oct 2024 3G shutdown with spatial spillover controls and Manski partial-ID
  bounds.
- [ ] Preserve `TRACK-11` identification holds wherever assumptions fail.

## Slice 3 — `TRACK-23-PR-3`: `N-k` Network Percolation & Dynamic/Robust VOI
- [ ] Build `N-k` cascading reliability analysis across power, backhaul,
  MNHP-battery, and road layers.
- [ ] Implement multi-period/staged EVSI and minimax-regret robust
  decision-making linking `paignia` credal payoff hulls into `voiage` DCEA/VOI.
