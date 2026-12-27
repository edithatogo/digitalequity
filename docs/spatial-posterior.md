# Posterior uncertainty for small synthetic areas

This [Track 23 comparison](../frontier/spatial_posterior.py) uses the
[scaled BYM2 model](spatial-equity.md) on invented counts only. It
integrates the binomial probabilities over latent effects and a discrete
hyperprior. The conditional-mode routine remains available for larger
synthetic components. Its plug-in estimate is a different estimand.

## Model and prior

An eligible leaf contributes an event count and a population. The event
probability is the logistic transform of an intercept plus a local effect.
For neighbours in one connected component the joint Gaussian effect
has covariance `((1 - phi) I + phi S) / tau`, using the same centred,
scaled intrinsic covariance `S` as the conditional model. An island uses
a unit value of `S`. The benchmark assigns equal prior mass to each of
12 triples.

| Quantity | Support |
| --- | --- |
| Intercept on the log odds scale | −1, 0, 1 |
| Spatial mixing fraction phi | 0, 0.7 |
| Precision tau | 1, 4 |

These are illustrative choices. The intercept is uncertain and shared
across the available leaves. Each triple induces conditional independence
between disconnected components. Multiply component marginal likelihoods
before normalising the posterior probabilities of the triples. Binomial
coefficients cancel in these ratios. No intercept uses sample prevalence.

## Integration

At each triple, locate Gaussian quadrature nodes using the component
posterior mode and inverse negative Hessian. Transform standard normal
nodes to this proposal. Multiply their weights by the likelihood times
the original Gaussian density divided by the proposal density. This
includes the determinant ratio. Integrate the probabilities and their
joint second moments. For any submitted parent let `w` denote the vector
of leaf population shares. For conditional means `m` and covariance
`V`, the posterior variance of its rate is the posterior average of
`wᵀ V w` plus the posterior variance of `wᵀ m`. This retains dependence
through both the spatial effects and the shared triple. Compute each
reported mean and variance with a fixed summation order. Hiding a
parent row must not affect the final bit of a supported child estimate.

Use 12, 20, 32, 48 and at most 64 nodes per dimension. Stop at the first
successive pair whose largest absolute change across all means, standard
deviations and hyperparameter probabilities is at most 1e-8. Return that
difference and the final order. This is a numerical diagnostic, with no
guarantee of the true integration error. Nonfinite results or exhausted
refinements fail the calculation.

## Limits and checks

Each record must explicitly declare `synthetic=True`. Allow up to 48
submitted rows with at most 12 available leaves, all on one level, 20
trials per leaf and three leaves per connected component. The supplied
SA1 → SA2 → SA3 → PHN links are an invented hierarchy. Only submitted
children contribute. A parent total never adds a likelihood term.
If a parent is identified only by a child link, leave its vintage null.
Only the parent's own record can supply that metadata.
Reuse the existing CARE, suppression and missing-support exclusions
before building the graph. A held area has no mean or standard deviation.
With no eligible leaves, return no posterior or refinement diagnostic.
The result gives modelled rate uncertainty only. It does not establish
prediction of new counts, causal effects, service coverage, real
geographic nesting, disclosure approval or publication rights.

Run the [estimator tests](../tests/test_track23_spatial_posterior.py)
under the repository's locked outcomes environment.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -I -B tests/test_track23_spatial_posterior.py
make verify VERIFY_PROFILES=estimator
```

An independent two-area check integrates against two standard normals
using adaptive Gauss–Kronrod cubature on [−9, 9]². For these two adjacent
areas the scaled intrinsic correlation is −1. The reference calculates
the variance of the parent directly on the transformed rates. For observed fractions 1/3
and 3/4, the reference values should be as follows.

| Area | Mean | Standard deviation |
| --- | ---: | ---: |
| First | 0.47198131 | 0.18803448 |
| Second | 0.61407871 | 0.17193383 |
| Parent | 0.55317982 | 0.14521037 |

To check these values directly, sum the joint standard normal density
on a grid from −10 to 10 along each axis with spacing 1/16. At each
prior triple transform a point `(x, y)` to log odds by adding
`x / sqrt(tau)` and `(y sqrt(1 − phi²) − phi x) / sqrt(tau)` to
the intercept, respectively. Weight by the product of the two binomial
likelihoods. Normalise over both coordinates and the 12 triples
together. For the parent, use the 3:4 weighted mean at each point
before computing its first and second moments.

A separate regression compares 38 generated examples at fixed order 56.
It reuses the estimator and only tests refinement. The tests
also cover an isolated pair, a three-area path, complement symmetry,
order invariance and complete suppression. If the comparison fails,
withhold the posterior results. To roll back, remove the new estimator
and its checks and restore the earlier verification bindings. Keep the
original conditional model and its evidence.
