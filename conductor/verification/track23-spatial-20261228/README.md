# Synthetic spatial and equity checks

Track 23 PR 1 remains active. These software comparisons use invented
counts and strata. The [evidence record](checks.json) identifies the
commits, changed software, three independent reviews per accepted
candidate, profile jobs and archive digests. It also records the
superseded candidates. The local command runner could no longer
start processes. The receiving checks ran on GitHub Actions. The
record compares checkout and upload logs with GitHub metadata and
does not claim an independent local extraction of those archives.

The first three counts in each row refer to checks within profiles.
The last two count GitHub checks before merge. Required checks are
a subset of all successful checks. Skipped jobs are excluded.

| PR | Signed merge | Contracts | Continuation | Estimator | Required | Successful |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#276](https://github.com/edithatogo/digitalequity/pull/276) | [`53b09ca6dc7c`](https://github.com/edithatogo/digitalequity/commit/53b09ca6dc7c027917c5b0ad097e68f152a68619) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52135069155/job/161210609136) | [87](https://github.com/edithatogo/digitalequity/actions/runs/52135069587/job/161210610885) | [3](https://github.com/edithatogo/digitalequity/actions/runs/52135069067/job/161210608722) | 11 | 19 |
| [#277](https://github.com/edithatogo/digitalequity/pull/277) | [`3f4e988aa036`](https://github.com/edithatogo/digitalequity/commit/3f4e988aa03621c589f0089328ea73523e526bb0) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52136740217/job/161215994517) | [87](https://github.com/edithatogo/digitalequity/actions/runs/52136740883/job/161215997101) | [3](https://github.com/edithatogo/digitalequity/actions/runs/52136740248/job/161215994762) | 11 | 17 |
| [#278](https://github.com/edithatogo/digitalequity/pull/278) | [`0565f34d4f1f`](https://github.com/edithatogo/digitalequity/commit/0565f34d4f1f1caa97652dfb27c9e0f531f47d22) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52139232909/job/161224003748) | [87](https://github.com/edithatogo/digitalequity/actions/runs/52139233262/job/161224005437) | [4](https://github.com/edithatogo/digitalequity/actions/runs/52139232904/job/161224003632) | 11 | 19 |

## Interpretation

1. The [conditional benchmark](../../../docs/spatial-equity.md)
   estimates a binomial mode with a fixed offset and supplied
   hyperparameters. A spectral solver checked 28 graph cases and
   448 parameter combinations. All 3,072 rate differences had to be
   below `1e-8` and the largest covariance difference below `1e-11`.
   The first candidate failed the historical harness comparison. The
   next version binds the new test separately, refuses nonfinite
   systems and rejects unrecognised status fields. Missingness and
   suppression are distinguished consistently at both levels.
2. For the [equity checks](../../../docs/spatial-equity.md#equity-indices),
   the original passing profile missed precision loss and a mixed
   geography rejection that did not isolate protection. Exact rational
   projections preserved the expected unit contributions and exact zero
   slopes. Three methods each rejected 720 single-level protected
   examples. Pairwise contrasts and two replacement orders gave
   9,204 comparisons. The examples included 634 tied ranks and 70
   withheld ratios. An independent singular value decomposition
   checked 36 designs. The three-factor example partitions 9/64
   into a 5/64 endowment term and a 1/16 coefficient term.
3. The [integrated model](../../../docs/spatial-posterior.md)
   uses an illustrative 12-point prior and reports means and standard
   deviations. Independent integration of a linked pair checked both
   leaves and the 3:4 parent. The latter had mean 0.55317982 and
   standard deviation 0.14521037. The additional 38 comparisons at
   order 56 test refinement only. The first head assigned an unrelated
   boundary vintage to an implicit parent. The corrected version
   leaves the vintage null unless the parent supplies one. That second head failed the
   posterior suite. Its assertion trace could not be extracted. An
   independent calculation showed last-bit sensitivity to summation
   order. The third version uses a fixed reduction for each output
   and checks 12 layout comparisons without relaxing any tolerances.
   No model is selected for real areas.

## Remaining conditions

Require source admission under Track 21 PR 2 and Track 22 PR 2,
verified boundary correspondence and coverage, a scientific review
of the population, prior and estimand, and the relevant suppression,
CARE and disclosure decisions before applying these methods. A
structural receipt cannot supply approval. No causal or economic
identification, empirical rate or publication is authorised.

Use the [verification guide](../../../docs/verification.md) and both
profiles named in the linked calculations. Keep the earlier evidence
when reverting the software or updating the guide.
