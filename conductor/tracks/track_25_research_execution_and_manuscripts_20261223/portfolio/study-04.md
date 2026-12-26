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
Use 2021 SEIFA population below the Study 01 IRSD cutoff as a fixed
context covariate. Exclude non-numeric outcomes, unsupported or changed
definitions and suppressed or unresolved exposures. Tabulate eligibility
by period and spatial block before seeing model errors.

Require at least four consecutive compatible financial years. Reserve
the latest complete year for temporal testing. Keep all years for an
SA3 together in each spatial fold. Use leave-one-state-or-territory-out
outer folds, with entire held-out jurisdictions absent from training.
Evaluate the last-year observations in those held-out jurisdictions.
Report separate errors on earlier held-out years as a spatial diagnostic.
Do not use small FNQ examples to select knots or tune the model.

## Locked comparison

Fit the linear reference with an intercept, Access, fixed deprivation
context and linear financial-year trend. Compare an additive hinge model
with the same terms and zero, one or two Access knots using the pinned
MARS interface in Track 17. Choose knots and model size within the training
data using inner jurisdiction splits. Require at least ten distinct areas
on each side of every candidate knot and three training jurisdictions per
inner fit. Break ties in favour of fewer knots. Record every selected
feature, fold, transformation and versioned model specification.

Use equal-area mean absolute prediction error on the identical test rows.
Report the nonlinear minus linear error and all jurisdiction differences.
Exclude test exposures outside the training range from the primary metric
and report their frequency and errors separately. If any held-out
jurisdiction has no common support, withhold the national comparison.
Repeat with squared error and with the extreme supported Access deciles
removed using training-only cutoffs. Do not label a cliff unless the
error falls in both the pooled and majority-jurisdiction comparisons and
the same signed slope change recurs within five Access points in at least
three quarters of outer fits. Report the full knot distribution and
failure count. This is a descriptive stability rule.

**Current decision.** No qualifying longitudinal SA3 Access series is
admitted. Track 17 owns model export and Track 23 owns spatial sensitivity.
A synthetic fit can test the implementation only.
