# Testing Study 04 on invented areas

[Study 04](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-04.md)
asks whether slope changes improve predictions in a new jurisdiction
and a later year. This [exercise](../frontier/outer_holdouts.py) tests
that calculation on invented numbers. No qualifying longitudinal SA3
Access series is admitted. The exercise cannot establish a population
relationship, an individual risk or a causal threshold.

## Review eligibility first

Use `freeze` with compatible financial year starts, one invented roster
entry per area and its annual observations. Choose the latest consecutive
four years before examining coverage. Supply cells only for that window.
Repeated keys, off-roster observations and invalid values stop the check.
A missing observation is a coverage loss. Never substitute another year.

* The roster fixes each jurisdiction and the 2021 context. Divide residents
  of SA1s with IRSD below 900 by scored usual residents. Retain unscored
  counts and signed reconciliation differences separately. A zero
  denominator or absent context leaves the ratio null. No national
  residual is allocated to areas.
* Each cell represents a contemporaneous Access score and an all-person
  directly age-standardised HPF76 rate per 100,000. Use `None` for
  missing, unresolved, suppressed or nonnumeric inputs and
  `compatible=False` for an unsupported definition. The exercise
  cannot authenticate sources, determine comparability or transfer
  a different geography to SA3.
* Review exclusions and counts by year and jurisdiction. Count an eligible
  observation even when the same area is missing a different year. Only
  complete areas enter a fit. A jurisdiction with no complete area stops
  the comparison.

## Compare identical rows

Pass the frozen record back as `locked` to `compare`. It reconstructs the
panel and rejects a changed record before fitting. The record is an
in-memory consistency check. It grants no access to real data.

For each jurisdiction hold out all its years. Reserve year 3 everywhere.
Fit and tune the [grouped model](grouped-hinges.md) using years 0–2 of
the other jurisdictions. Require at least five jurisdictions to leave
three in each inner training fold. Stop on a failed fit or unreliable
export. Retain the exact fits, unavailable specifications, validation
losses and keys, selected knots, portable models and paired predictions.
Check portable models against their training and scoring predictors.
Compute losses using the exact fits.

The primary error is the mean absolute error on year 3 inside the outer
training range. Each area has one vote. Pool over areas and also report
each jurisdiction. Subtract linear error from selected model error.
Keep extrapolations separate. Repeat inside the training range with
squared error and between the training 10th and 90th percentiles with
absolute error. Include endpoints. Years 0–2 in the held jurisdiction
are separate spatial diagnostics. A missing jurisdiction in the primary
comparison suppresses all pooled differences. Missing central support
also suppresses the pooled central comparison. Empty cells have a zero
count and no loss.

Every nonzero hinge coefficient defines an anchor. Count each fit once
if any knot falls within five Access points of that anchor with a
matching slope-change sign. Include the anchor's own fit and keep linear
fits in the denominator. The descriptive stability flag requires lower
pooled primary error, lower error in strictly more than half of
jurisdictions and an anchor in at least three quarters of fits. It stays
null if the primary comparison is withheld.

The [tests](../tests/test_study04.py) cover held rows,
missing years, unscored populations, range violations, singular fits and
stability cutoffs. All scenario, CARE, disclosure and publication
restrictions remain. Revert the comparison, tests, documentation, plan
and source bindings together to withdraw the exercise.

## Independent comparison

Run `make verify VERIFY_PROFILES="continuation estimator"` after
[provisioning](verification.md) and checking Python 3.15.1. The
[reference](../tests/verify_study04_holdouts.py) takes the chosen
decile indices as inputs and refits both outer models by singular
value decomposition. It reconstructs the eligibility roster, 47
training sets, 1,720 predictions, 550 summaries and the anchor
decision across eight panels. Require 38 exclusions, 63 predictions
outside training support and one withheld national comparison.
Require absolute errors below `1e-7`. The [separate training check](grouped-hinges.md)
validates inner selection. Neither check can identify a causal effect.
