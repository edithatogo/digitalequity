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

## Synthetic fit and held-out prediction

The same command also runs five separate one-feature checks. They use
a [second manifest](../tests/interop/mars-fit.schema.json). For each
curve choose a known knot from the intersection of the two search grids.
The fixed knots are −1.1875, −0.625, 0, 0.625 and 1.25. Each is an exact
binary fraction. At its knot the curve is 4. It has slope −2 to the left
and +3 to the right. These are dimensionless, noiseless examples.

Use 129 equally spaced points from −2 to 2. Fit the 65 even-indexed
points. Supply no outcome at any of the 64 intervening points. A null
in the Arrow target columns identifies each withheld point. Never pass
those feature rows or labels into fitting. Use them only to check
interpolation. The fit request carries no knots, coefficients or fitted
specification. The request schema pins the SHA-256 of the complete
Arrow file, including all training labels and withheld nulls. The
consumer and isolated worker check this independently. Recomputing
the manifest around altered outcomes must fail before fitting.

1. Fit in the consumer with degree one, three terms, ridge `1e-10`,
   penalty 2, five folds and seed 7. The 65 labelled observations alone
   enter the local fitting routine, including its internal CV.
2. Fit each target separately with the pinned Earth implementation,
   degree one, at most five terms, minimum and end spans one, no linear
   terms and penalty 2. This provider uses its Python fitting path.
   It does not advertise compiled training parity. Verify zero calls to
   the Rust fit entry point. Do not override that provider decision.
3. Require the native JSON exporter and the native prediction function
   once per fit. Reimport the exported model before predicting all 129
   points. In the export only, accept one adjacent floating-point step
   in a fitted coefficient or score. Count each such change and refuse
   larger differences, changed model structure, moved knots, altered
   parameters or altered types.
4. Check both reports independently against the complete typed provider
   configuration. Require the exact intercept and hinge fields, including
   the nested intercept. For the constant model before the first split
   use the sum of squared deviations from the training mean. Its GCV
   equals this sum times 65 divided by 64 squared. Both hinges must agree
   with those scores to relative tolerance `1e-12`. Require nonnegative
   finite errors. Check final MSE against RSS divided by 65 at `1e-14`
   relative tolerance. Require final RSS at most `65e-18`. Both MSE and GCV
   must be at most `1e-18` for the noiseless examples. Compare binary
   scores to the exact decimal bounds using fractions. This also
   avoids rounding the smallest nonzero RSS to zero on division. The final GCV comes from
   model selection and can differ from the refit MSE.
5. Verify the intercept, both directions, weights and exact knot
   before and after export. Compare
   predictions from both estimators and the consumer's re-import against
   the two exact lines with the same absolute tolerance of `1e-9`.
   Report errors separately for the 325 training and 320 withheld
   predictions across the five curves.

This comparison tests the shared one-knot case. It cannot establish
general agreement in variable selection, pruning, model training or
out-of-sample error. No threshold is estimated for an Australian area
or population. The production consumer and its original fit stay in
place. To withdraw this extension, remove the second exchange and
its schema, tests and live checksums together.
