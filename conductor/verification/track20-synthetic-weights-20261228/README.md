# From synthetic weights to decisions

[Track 20 PR 3](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
remains active. The [record](checks.json) binds four changes to their
test checkouts, signed merges, source hashes, hosted archives and
independent reviews. The first three counts below are checks in each
software profile. Successful GitHub checks include the eleven required
ones and exclude skipped jobs. All counts refer to the received revisions.

| PR | Signed merge | Contracts | Continuation | Estimator | Required | Successful |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#295](https://github.com/edithatogo/digitalequity/pull/295) | [`0c14b8e4446c`](https://github.com/edithatogo/digitalequity/commit/0c14b8e4446c3fc744bfcd7e928f403973dd4b49) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52166700464/job/161311981582) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52166700846/job/161311983417) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52166700453/job/161311981189) | 11 | 28 |
| [#296](https://github.com/edithatogo/digitalequity/pull/296) | [`cdc355f28687`](https://github.com/edithatogo/digitalequity/commit/cdc355f286871024d6bc2841867b5f86bbdee8d2) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52169449745/job/161320874710) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52169450037/job/161320876710) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52169449768/job/161320874031) | 11 | 28 |
| [#297](https://github.com/edithatogo/digitalequity/pull/297) | [`cf6168008cb4`](https://github.com/edithatogo/digitalequity/commit/cf6168008cb409a8c9797e51c03e43fd8cdd83b6) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52171535993/job/161327548401) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52171536271/job/161327549188) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52171536026/job/161327547978) | 11 | 28 |
| [#298](https://github.com/edithatogo/digitalequity/pull/298) | [`1cde67cc06e0`](https://github.com/edithatogo/digitalequity/commit/1cde67cc06e0f173d041f90c14f20558cede7050) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52173360164/job/161333422248) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52173360625/job/161333424238) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52173360218/job/161333422671) | 11 | 28 |

## What was carried into the decision?

The [interval comparison](../../../docs/cohort-draws.md) used two
invented groups. It stopped all 34 protected rows before forming
any welfare request. Only the separate unheld test case reached
Voiage. It still has a public promotion hold in this experiment.

The first two rows check the boundary targets. The remaining 32
carry the binary decision. Their positive payoffs sum to 4,500
and their negative payoffs to −3,058. The two training folds have
eight positive and eight negative scores, then eleven positive
and five negative scores. Both can learn the preferred action
on either side of zero.

Without a signal the value is 1,442/32. With a noisy signal the
two branches give the better of zero and their unnormalised
payoffs, 10,442 and −4,674, each over 128. Perfect information
gives 4,500/32. The resulting three gains are 0, 2,337/64 and
1,529/16. This deliberately simple comparison uses no observed
probabilities or study prices.

For the 32-state design, the runner refused 3,912 changed requests.
The reader refused 1,899 altered responses and the reply to a
different design. The earlier eight-state comparison retained its
own counts of 2,183 and 1,899, respectively.

## What can the margins identify?

For the [two-member households](../../../docs/household-person-fit.md)
independent enumeration of all 128 labelled assignments produced 20
pairs of child counts across two areas. For each pair the driver tested
the four household types in their original order and in reverse.
Twelve pairs had a unique whole solution and passed in both orders,
giving 24 accepted fits. The population comparison checked all 336
person assignments. These rows were held and ephemeral. No diary or
event scheduling followed.

The 16 boundary fits missed the residual limit at 128 iterations,
despite feasible whole counts. Conversely, a converged pooled fit
permitted four distinct allocations of three children across areas
and 35 labelled assignments. Both orderings therefore stopped.
A missing category and an iteration limit of one also stopped both
ways. Each replay made 46 fits and 24 population calls.

## Does changing the perturbation scale carry through to the fit?

The [perturbation comparison](../../../docs/protected-margins.md)
used 16 public test seeds. For each one, use the additional high-count
control to check the shifts at all four scale settings. Of the 512
invented targets, 106 were zero after clipping. The comparison
checks targets before rounding to a sixteenth and compares both fitting
paths against the rounded values. Each replay used 80 perturbation
calls and 64 fits by each method. The 32 fixed arithmetic controls
check the two equal scales and the two distinct scales separately.
The comparison cannot establish a privacy guarantee.

## Are marginal payoff limits jointly attainable?

The [coupled comparison](../../../docs/weight-enclosures.md) retained
the same 34 synthetic intervals and solved one two-player game per
draw. At both equilibrium endpoints one player receives what the
other gives up. The payoff sum remains 5,000. At each corner of
the enclosing rectangle it differs from 5,000.

Independent enumeration covered 707 rounded shares and 90,496
cell-corner and vertex combinations. Integer powers and logarithms
agreed on the direction of 4,242 paired welfare tests. A second
calculation using the 32 earlier scores and two target pairs
reproduced both the game and welfare request identities.

| Support in the 34 examples | Both higher | Both lower | Mean higher, geometric mean lower | Both unchanged |
| --- | ---: | ---: | ---: | ---: |
| Equilibrium endpoints | 64 | 4 | 0 | 0 |
| Rectangle corners | 91 | 43 | 2 | 0 |

Both reversals occurred at unattainable corners. The endpoints alone
do not describe every nonlinear summary of the segment. Each replay
also refused 204 substituted responses from the same draws.

### Check all feasible transfers

A separate calculation covers the continuous interval for these 34
examples. Let `k` denote the rounded share in thousandths. Use 333
and 529 and then `(1000 + score) / 2` for each of the 32 signed
[scores](../../../tests/test_track20_draws.py). Before scaling,
the payoffs are `x = 2000 + k + t` and `y = 5000 − x` for a common
transfer `t` from −24 to 24.

The sign of the derivative of the log geometric mean is the sign of
`k / x − (1000 − k) / y`. The only stationary point is at
`t = 4k − 2000`. All 34 shares lie more than six units from 500,
so this point is outside the interval. The geometric and arithmetic
means are both strictly increasing in 20 examples and both strictly
decreasing in 14. At each endpoint compare `x^k × y^(1000−k)` with
`2500^1000` and the weighted arithmetic mean with 2500.

In 30 examples both summaries exceed the benchmark throughout.
At `k` of 479, 484, 486 and 511 both cross at `t = 500 − k`, where
the payoffs coincide. This conclusion uses monotonicity on each
specific interval. It need not hold for other shares or preferences.
The hosted worker evaluated the endpoints and corners only.

## Limits

The independent reconstructions below used the checked sources,
the calculations described here and the hosted component hashes.
The resulting SHA-256 values match the corresponding job outputs.
These checks used the hosted logs and archive metadata. The ZIPs
could not be extracted locally while the Cloud workspace was offline.

| Provider job | Source files | Receipt bytes |
| --- | ---: | ---: |
| [#295 · 161311981376](https://github.com/edithatogo/digitalequity/actions/runs/52166700394/job/161311981376) | 20 | 4,898 |
| [#296 · 161320874413](https://github.com/edithatogo/digitalequity/actions/runs/52169449733/job/161320874413) | 8 | 2,124 |
| [#297 · 161327548307](https://github.com/edithatogo/digitalequity/actions/runs/52171535987/job/161327548307) | 9 | 2,020 |
| [#298 · 161333422429](https://github.com/edithatogo/digitalequity/actions/runs/52173360177/job/161333422429) | 18 | 4,132 |

The earlier job [161308123935](https://github.com/edithatogo/digitalequity/actions/runs/52165504064/job/161308123935) failed. The hand-written positive example put the fourth interior point at b = 20, a boundary. The strict interior guard correctly refused it. Use (75, 25) to preserve the three-to-one ratio and the expected score of 500. Reject every lower and upper endpoint explicitly. No producer, worker, guard, pinned ensemble or expected score changed.

The providers still differ on integer allocation and interval methods.
No mirror has been retired on these results. Keep causal and economic
estimates, protected populations, CARE clearance and release on hold.
