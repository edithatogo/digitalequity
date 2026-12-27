# Shutdown comparisons on invented areas

[Track 23 PR 2](../../tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md)
remains active. The [verification record](checks.json) gives the tested
revision, signed merge, software hashes, hosted archives and three
independent reviews of each candidate. The first three counts are checks
inside each software profile. The last two count GitHub checks completed
before merge. Successful checks include the required ones. Skips are
excluded.

| PR | Signed merge | Contracts | Continuation | Estimator | Required | Successful |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#284](https://github.com/edithatogo/digitalequity/pull/284) | [`cb1f74712691`](https://github.com/edithatogo/digitalequity/commit/cb1f74712691ec45351eb7eb3d8deecee776a80c) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52145306866/job/161243453417) | [88](https://github.com/edithatogo/digitalequity/actions/runs/52145307158/job/161243455107) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52145306852/job/161243453061) | 11 | 19 |
| [#285](https://github.com/edithatogo/digitalequity/pull/285) | [`3234cc6ed99b`](https://github.com/edithatogo/digitalequity/commit/3234cc6ed99b9ade683143e38a02ee4044cabfb0) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52146832860/job/161248331641) | [89](https://github.com/edithatogo/digitalequity/actions/runs/52146833580/job/161248333756) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52146832850/job/161248331750) | 11 | 19 |

## Effects defined by the generator

The [dose example](../../../docs/shutdown-dose.md) measures the effect
of a known spillover on an estimated curve. On 1,400 observations in
140 invented areas, the average contrast was 0.0673828125 after removing
the 56 neighbours. Including the neighbours reduced the contrast by
13/960. The slope stayed at 1/8. Direct averaging within each of the
seven dose groups reproduced the curve. The simulation includes a
difference in trends. Observations are not equally spaced in calendar
time.

At one observation past the hypothetical onset, the two cohorts gave an
average contrast of 17/256. The sensitivity example admits zero at a
relative magnitude of 17. It does not give a confidence interval.
A separate bounded comparison with missing observations in both arms
had width 1.25. Neither result identifies an effect of an actual
operator shutdown.

The first version passed the numerical tests but dropped two labels.
The corrected version explicitly marks the normalised zero at event
−1 and carries the partial identification label on every sensitivity
bound. A ninth test checks that altered or missing labels stop the
comparison.

## When a comparison is withheld

The [Study 06 exercise](../../../docs/shutdown-frame.md) uses residents
and five monthly rates per area. A share of sites cannot substitute for
the share of residents dependent on a service.

In the original design 64 of 68 areas had complete population shares.
The first version used all 64 to choose quartiles. The cuts were 63/320
and 189/320 and only three national comparisons passed. The governance
review identified one early and one unknown local timing history. The corrected
comparison excludes both areas and their 160 residents before fixing the
national cuts. All original dates, populations and service counts remain
unchanged. Among the 62 eligible areas, the quartiles were 69/320 and
191/320. Areas 16 and 17 joined the low group. Those cuts stayed fixed
across all twelve comparisons.

* For video, the original neighbour set gave 24 components. The counts
  after excluding shared boundaries and overlapping coverage separately
  were 22 and 21. For phone, the corresponding counts were 23, 21 and 20.
* All six national comparisons passed the support checks. An additional
  phone example that removed one more independent component withheld
  the contrast at 19.
* None of the six regional comparisons passed. Mixed components count
  once overall and do not contribute to either arm's minimum.

Independent interpolation and graph traversal checked 795 quartile
calculations and 504 graphs. A separate computation with fractions
checked the six supported differences and the six required omissions.
All 2,176 single-field changes were refused.

## What remains open

Follow the [verification guide](../../../docs/verification.md) for
the estimator and continuation profiles. GitHub Actions provided the
test logs and archive metadata. Local process exhaustion prevented a
second extraction of the hosted archives in this workspace.

Require verified dependence, compatible geography, timing, service
and activity records, and explicit scientific and governance decisions
before using observations. Track 22 PR 1 and PR 2 remain open. Neither
example supplies an empirical design, a causal or economic estimate,
CARE approval or permission to publish.
