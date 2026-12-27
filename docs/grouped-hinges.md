# Choosing Access knots without using the test areas

[Study 04](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-04.md)
asks whether adding a change in slope improves prediction in a different
jurisdiction and a later year. [Track 23](../conductor/tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md)
owns this spatial check. The [grouped fitter](../frontier/grouped_hinges.py)
tests the training calculation with invented area numbers and rates.
No longitudinal Access release, hospital series or empirical comparison
is admitted.

## One outer training set

Exclude the test jurisdiction and the fourth year before calling
`select`. Supply the same three training years per area. Each area has
one jurisdiction and one fixed share of scored residents in the lower
context category. The fitter requires exact rational values for that
share, Access and the outcome, including exact integers. Row checks
cannot verify source eligibility or detect a falsely labelled year.

1. Fit an intercept, Access, context share and year. Keep this linear
   reference. A rank failure stops the exercise.
2. Compare it with the nine possible single right hinges and 36 pairs.
   A right hinge at a knot contributes the amount by which Access exceeds
   the knot, or zero below it. Compute the nine deciles of all training
   area-years by type 7 interpolation at positions `(n − 1) × d / 10`
   starting from zero. Require distinct knots and at least ten distinct
   areas strictly on each side of each knot. Leave an ineligible or
   rank-deficient candidate empty.
3. Hold out one of the remaining jurisdictions at a time. Recompute
   every decile, support screen and coefficient from the other training
   rows. Require at least three jurisdictions per inner training fit.
   Score only validation rows inside its training Access range including
   the endpoints. Stop on an empty validation jurisdiction.
4. Compute mean absolute error within each validation area. Average
   those errors across all scored areas, irrespective of how many
   scores remained in each. Only compare specifications fitted in every
   fold and on the full outer training set. Break exact ties by fewer
   knots and then earlier deciles in order. Use the winner's full
   training fit for prediction.

The fitter scales each column to integers and solves the normal
equations with exact rational arithmetic. One cross-product matrix
suffices for the 46 candidate subsets **within one training fold**.
The returned record keeps fits, unavailable candidates, scored and
excluded keys, area losses and selection. The portable export uses the
[Track 17 prediction format](../frontier/quasi_experimental_frontier.py).
The export converts the exact knots, coefficients and residual sum
of squares to binary64. Provider settings describe how to load the
model. The consumer fits a fixed design and leaves the forward-search
and pruning scores, mean squared error and generalised cross-validation
null. The provider plays no part in choosing knots.

## Portable predictor checks

`export(model, support)` checks Access from 0 to 100, a context share
from zero to one and integer year indices 0–3. Include all training
and test predictors in `support`. Prediction never uses the outcome.
Supply an empty sequence only for a check without study rows. The
export rejects knots that merge after conversion, overflow, nonzero
subnormal inputs to the predictor and unsupported probe points.

With intercept `b`, linear coefficients `x, c, t` and up to two hinge
coefficients `h`, let

```text
M = |b| + 100 (|x| + sum |h|) + |c| + 3 |t|
```

Refuse a model if `32 (1 + M) / 2^53` exceeds `1e-9`. This is a
conservative screen for cancellation under ordinary binary64
round-to-nearest evaluation. The positive part is 1-Lipschitz.
Each hinge subtraction has at most two input rounding errors
and one subtraction error at the Access scale. Each term then has
one coefficient conversion, one multiplication and at most six
additions. Keep the separate direct comparison at the endpoints,
knots, corner values of context and year, and every supplied point.
Withhold the export if any absolute prediction error exceeds `1e-9`.
The exact fit is retained separately.

## Verification boundary

The [synthetic tests](../tests/test_study04.py)
cover support, exact coefficients, eligibility, leakage, ties, held
rows and portable predictions. Preserve the existing
[provider checks](mars-prediction.md) and the original Track 17 routine.
Revert this fitter, its tests, documentation, plan entry and receiving
bindings together to withdraw it.

The [numerical comparison](../tests/verify_study04_fits.py) uses
NumPy's linearly interpolated quantiles and singular value decomposition
on 24 invented panels. Each has five jurisdictions, one full training
fit and five validation folds. Across all 6,624 candidate checks,
compare the exclusions, coefficients, residual sums of squares, support,
area errors, pooled errors and 24 choices. On these grids the deciles
are multiples of 0.05. A tolerance of `1e-9` groups numerically equal
scores in the independent comparison only. The fitter uses exact ties.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
make verify VERIFY_PROFILES="continuation estimator"
```

Independent verification of this calculation must precede the separate
outer test and stability assessment. Passing it cannot establish a
threshold, causal effect or individual risk. The scientific, disclosure,
CARE and publication decisions remain separate.
