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
