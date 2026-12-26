# A prediction check for three synthetic MARS models

Track 20 PR 3 checks whether two implementations of multivariate adaptive
regression splines (MARS) agree on a fixed prediction task. The previous
[five-row comparisons](../conductor/verification/track-20-20261223/pr3-pymars-parity.json)
remain intact. The new [consumer](../tests/verify_track20_mars.py) uses
Python 3.15.1. The [worker](../tests/interop/mars_worker.py) uses Python
3.14.10, mars-earth 1.0.4 and the compiled provider. Both use PyArrow 27.0.0.

## Reproduce the check

Use a clean checkout of [the provider](https://github.com/edithatogo/mars/tree/dfc8a8c0139c00a55296e2994e97d1b1a029b202).
Follow the `mars-parity` job in [the receiving workflow](../.github/workflows/track20-dapane-discount-receiving.yml).
Check the two locks, use the pinned Rust toolchain and install the upstream
project from its locked environment with a non-editable build. Add only
the hash-checked Arrow wheel to the provider. Both the upstream SciPy
lock and the separate consumer lock remain intact. The initial 3.15
attempt entered a SciPy source build that failed without a Fortran
compiler. The supported 3.14 environment uses the locked wheels. The
consumer requires the Arrow and JSON Schema wheels used by the cohort test.

From the consumer checkout, check its interpreter version and run the
driver against the installed provider in a trusted directory.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/verify_track20_mars.py \
  --provider-root /absolute/path/to/mars \
  --provider-python /absolute/path/to/mars/.venv/bin/python
```

The driver checks the checkout and compares the installed Python modules
to that checkout. A verified build environment remains necessary for the
native binary. The provider can silently use its Python evaluator when
the extension is absent. A negative experiment reproduced that fallback.
The worker now requires the compiled module, exactly one native call per
model and all design rows in the same order.

## What is checked

Only invented values cross the process boundary. Use the 90 fixed
synthetic examples from Track 17 plus a grid of 25 pairs of travel times
and index scores. The grid covers both sides of the two specified knots
and equality at each knot. Exclude outcomes. Exercise one locally fitted
model and two hand-built models, with single hinges and a degree-two
interaction. Only the fitted model retains fit statistics.

Exchange a [versioned manifest](../tests/interop/mars.schema.json), the
predictive fields of Earth model spec 1.0 and a typed Arrow file in each
direction. Preserve each row identifier. Bind the response to the
original request and verify re-export of the model type, version,
parameters, feature order, basis terms, coefficients, metrics and
imputer. Scenario metadata, local cross-validation results and
scientific holds remain in the consumer.

Evaluate every expected prediction with rational arithmetic on the
exact binary input values before rounding once. Compare all 345 local,
native and re-imported predictions with an absolute tolerance of
`1e-9`. Require an identical receipt on a second run using
`--check-receipt`. Retain diagnostics and the aggregate receipt only.
Any missing provider, substitution or difference above tolerance fails
the comparison. Revert the synthetic job, verifier, worker, schema,
tests and inventory changes together if the exchange changes.

Agreement checks prediction and export for the three examples only.
It supplies no independent validation of fitting, knot discovery,
clinical effects, geographical thresholds or policy benefits. Both
Track 11 decisions remain `not_estimable`. Keep the offline reference
until the complete Stage A and consumer migration gates pass.
