# Conditional spatial smoothing with a scaled BYM2 model

Track 23 PR 1 is a synthetic Australian benchmark. Its [implementation](../frontier/spatial_equity_decomposition.py)
uses invented binomial counts and a supplied hierarchy. The estimates describe
the model. They do not locate households, estimate a policy effect or
authorise publication.

## Model

The original neighbour iteration mixed a global rate with neighbouring rates.
It could count both an observed parent and its children, including a parent
with suppressed children. It also returned zero for an unsupported frame.
Use each eligible leaf once. Each level's observed rate divides eligible
events by the corresponding population. Missing support gives null.

For events `y` among `n` with fixed hyperparameters, use

```text
p_i = logistic(offset + f_i)
y_i | f_i ~ Binomial(n_i, p_i)
f ~ Normal(0, C)
C = ((1 - phi) I + phi S) / tau
```

The offset is the log of the level's observed odds with half an event
added to each outcome category. It remains fixed during fitting.
`S` is the Moore–Penrose inverse of the component graph Laplacian, scaled
to unit geometric mean marginal variance. Centre each component separately.
Use unit variance on an island. At `phi=1` each nontrivial connected
component has a zero-sum effect. See [Riebler et al., 2016](https://doi.org/10.1177/0962280216660421)
for the scaled BYM2 parametrisation.

Report the rate at the conditional posterior mode. Hyperparameters are
supplied. This exercise does not estimate them, integrate over uncertainty
or give posterior credible intervals. For the dense benchmark, limit each
connected component to 64 vertices. Solve the likelihood score using
`f=Cv`, where `v=y−np`, and damp Newton steps against the penalised
log likelihood. A non-finite linear system,
non-finite solution or failure to converge stops the calculation.

## Support and disclosure

Use a single boundary vintage per level and a declared tree of disjoint
children. A supplied parent denotes an aggregation, never another fitting
observation. Parent rates use the fitted child populations. They cover only
the children supplied. No correspondence, containment or completeness of
real Australian geographies is established here. In particular this
benchmark cannot establish that every SA3 nests within a PHN.

Remove held areas and their links before constructing spatial weights.
An unavailable child withholds the whole parent chain. If a parent total
is supplied or a parent is suppressed, mask its constituents when that
parent is held. This conservative rule prevents a remaining sibling and
a total from revealing the hidden count. Distinguish unavailable reasons
and zero denominators from genuine zero events. Exclude ILOC and IARE
from the fit, regardless of the technical CARE receipt indicator.
A receipt shape cannot grant real approval.

The fixture accepts only `area_id`, `parent_id`, `observed_count`,
`population`, `country_code` (AU), `synthetic` (true), `suppressed`,
`value_status` and the geography, vintage and hold fields listed
below. Original invented examples may omit `synthetic`. Refuse other
fields, including alternative status labels such as `epistemic_class`,
even when a second label would describe the cell as observed.
A held label on a parent cannot be discarded while fitting its children.

A missing vintage denotes an unspecified fixture vintage. If one area
declares a vintage, all others at that level must declare the same one.
`vintage`, `geography_vintage` and `boundary_vintage` must agree when
combined. The level defaults to SA2 for the original examples. Explicit
`geography_level` and `geography_type` must agree. Supplied population
and event totals of an eligible parent must match its children.
A held parent is never checked by subtraction. An explicit total on a
held branch withholds every child of that branch. Each area and
rollup distinguishes a general `held` flag from `suppressed`, which
marks only primary or complementary suppression. The `value_status`
records the reason for a hold. All held rates are null.

The receipt shape check is reported separately. A populated receipt
cannot lift a hold or admit a protected area to the model. The optional flags
`care_governed_stratum`, `care_public_promotion_hold` and
`public_promotion_hold` must be boolean. A hold removes the row from
fitting. An area can still be listed with null rates to show
why it was excluded. If more than one level has fitted leaves the
global rate is null. Inspect `observed_rate_by_level` for the separate
rates. These display rules apply only to the synthetic benchmark.

## Reproduction

Use the [project environment](verification.md) with Python 3.15.1 and
the complete [numerical dependency set](../requirements-outcomes.txt).

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
make verify VERIFY_PROFILES="continuation estimator"
```

The [unit tests](../tests/test_track23_spatial_equity.py) include an
independent scalar score for two sites, the exact three-site covariance,
suppression and missingness, parent totals, invalid graphs, protected
strata, aliases and convergence failures. The
[independent solver](../tests/verify_track23_spatial_reference.py)
uses a spectral factorisation and SciPy root finding. For a direct run
after installation, use the same interpreter and restrict BLAS threads.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -I -B tests/verify_track23_spatial_reference.py
```

Require all 28 graph cases, 448 sets of parameters and 3,072 rates.
The absolute rate tolerance is `1e-8` and the covariance tolerance
is `1e-11`. A failure to solve either system fails the comparison.
These tests do not establish a real geography, source rights, disclosure
clearance or model validation for policy use. Withdraw the model and
its associated tests, verification bindings and planning records together.
Preserve the original evidence.

## Equity indices

For each synthetic stratum supply the support fields above and the
relevant values of `outcome`, `ability`, `payment`, `category` and `rate`.
Identifiers, event counts and parent links belong only to the spatial
example. Reject any unrecognised field to avoid dropping a hold.

Use groups ordered from most to least disadvantaged for the slope
index. Each midpoint rank is the midpoint of the stratum's cumulative
population interval. The mean rank is one half. Fit a population-weighted
line and report its slope (SII) and the predicted value at rank zero.
Report the predicted rank-one to rank-zero ratio (RII) only when both
predictions are positive. A withheld ratio is null.

For Kakwani progressivity, order the rows from lowest to highest ability
to pay. Pool equal abilities before integrating the payment concentration
curve. Subtract the ability Gini. Swapping tied rows cannot change the
result. For either inequality index, report how many observations were
lost to suppression and other missingness. Any loss puts the result on
hold. Refuse protected strata. The indices refer to the observed support.

Kitagawa's decomposition requires the same categories on both sides
with positive populations and complete support. Its composition term
weights the change in shares by the mean rate. Its rate term weights
the change in rates by the mean share. All three calculations use
rational arithmetic on the submitted numbers until the final conversion
to binary64. The precision of an input float is unchanged.

### Counterfactual means

For the twofold Oaxaca–Blinder calculation, use group A coefficients.
For feature j the endowment term equals the difference in feature means
times the group A slope. The coefficient term compares the A prediction
at the B means with B's actual mean. Fit both groups with an intercept.
Use exact fractions for the centred columns, their orthogonal
projections and the contributions. Round only the reported numbers.
The design must have more rows than features. Reject constant columns
and any feature with a residual length at or below `1e-10` times its
original centred length after removing earlier columns. Compare
squared lengths so the rank check needs no rounding or square roots.
The calculation targets small synthetic designs. A ratio, gap or
contribution outside the finite output range stops the calculation.

The synthetic example varies infrastructure, affordability and digital
ability over the full two-level factorial. Group A shifts their means
by 1/8, 1/4 and -1/8. Its known slopes are 1/4, 1/4 and 1/8. The three
endowment contributions sum to 5/64. The coefficient contribution is
1/16. Together they explain a difference in model means of 9/64.
These are arithmetic contributions to an invented gap. There is no
attribution of causal effects.

The numerical profile above also compares 36 designs by singular value
decomposition. Separate tests compare the indices and decomposition
with pairwise contrasts and both orders of replacing distributions
and rates. The 720 designs include 634 with ties. Require 9,204 finite
comparisons, 70 withheld ratios and 2,160 protected-input refusals.
For each design, repeat all three stratum calculations on a single
protected level, alternating between ILOC and IARE. Check the reason
for refusal. A separate test rejects mixed geographies. Exact
zero-slope controls and inputs one floating-point step apart check
that the regression does not introduce or erase a contribution.
