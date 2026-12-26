# Study 04. Are apparent digital thresholds reproducible?

**Question.** Does a nonlinear model improve prediction of the published
all-person total potentially preventable hospitalisation rate over a
linear model on unseen Australian areas and a later period? The target
is predictive accuracy at area support. A slope change cannot identify a
causal threshold or individual risk.

## Required panel

Use publisher-native ordinary ASGS2021 SA3s. The outcome is directly
age-standardised separations per 100,000, using the HPF76 definition.
Use independently verified, contemporaneous SA3 Access scores from a
compatible release. No LGA transfer, state proxy or assumed stable score.
Use Study 01 M3 as fixed 2021 context. Divide included usual residents
with SA1 IRSD below 900 by all scored usual residents of the SA3. Retain
the unscored and residual counts. Leave a zero denominator undefined.
Exclude non-numeric outcomes, unsupported definitions and suppressed or
unresolved exposures or covariates. Tabulate eligibility by period and
jurisdiction before viewing model errors.

Freeze the latest four consecutive compatible financial years, requiring
all four observations per SA3. Index the years 0 to 3. Reserve year 3
everywhere for temporal testing. In turn hold out each state or territory
across all years. Train only on years 0 to 2 in the other jurisdictions.
Use year 3 in the held-out jurisdiction for the primary test. Show years
0 to 2 there separately as a spatial diagnostic. Never tune on FNQ
examples or use any held-out outcome for fitting.

## Locked comparison

Fit ordinary least squares with intercept, Access, context and year index.
Add zero, one or two right hinges max(Access − knot, 0). Use no other
nonlinear terms or interactions. A specification indexes knots by ordered
deciles from 1 to 9. Recompute type 7 quantiles of pooled training
area-years **within each fit**. Require distinct increasing knots, a
full-rank design and at least ten distinct training areas strictly on
each side of each knot. If the linear reference cannot be fitted, stop.

Within each outer training set, leave out each remaining jurisdiction
in turn for validation on years 0 to 2. Require at least three training
jurisdictions per inner fit. Evaluate every specification feasible in
all folds on the same validation rows within that fold's training Access
range. Stop on an empty fold. Average absolute errors within SA3, then
across SA3s pooled over validation folds. Minimise this loss, breaking
exact ties by fewer knots then lexicographically earlier decile indices.
Among specifications also feasible on the complete outer training set,
refit the winner there using its recomputed knots. Archive all candidates,
folds, exclusions, fits and portable exports. Track 17 supplies the export
interface. Its row-shuffled RMSE fit cannot implement this design. Require
independent verification of a grouped fitter before execution.

## Stability decision

Compare equal-area mean absolute errors on identical year 3 rows. Report
hinge minus linear loss, pooled over SA3s and by jurisdiction. Report
training-range violations and their errors separately. Withhold national
comparison if any jurisdiction lacks a test observation in range or an
outer fit fails. As sensitivities, rescore the same predictions with
squared error and, separately, with absolute error keeping only test
scores within the training 10th and 90th percentiles inclusive.

Require lower primary error both pooled and in strictly more than half
of jurisdictions. Additionally, take each fitted outer knot with nonzero
hinge coefficient as a candidate anchor. Count outer fits with at least
one knot of the same coefficient sign within five Access points inclusive
of that anchor. Count each fit at most once per anchor, including the
anchor's own fit. Zero-knot fits remain in the denominator. Report all
anchors and counts. Call a slope change stable only if both loss tests
pass and at least one anchor occurs in at least three quarters of all
outer fits. This is a descriptive rule.

**Current decision.** No qualifying longitudinal SA3 Access series is
admitted. Track 17 owns model export and Track 23 owns spatial sensitivity.
A synthetic fit can test the implementation only.
