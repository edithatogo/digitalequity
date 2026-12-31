# Synthetic MARS prediction and fitting checks

Track 20 PR 3 checks whether two implementations of multivariate adaptive
regression splines (MARS) agree on a fixed prediction task. The previous
[five-row comparisons](../conductor/verification/track-20-20261223/pr3-pymars-parity.json)
remain intact. The new [consumer](../tests/verify_track20_mars.py) uses
Python 3.15.1. The [worker](../tests/interop/mars_worker.py) uses Python
3.14.10, mars-earth 1.0.4 and the compiled provider. Both use PyArrow 27.0.0.

## Reproduce the check

Use a clean checkout of [the received provider](https://github.com/edithatogo/mars/tree/53c8a6aa0655a2a5410e9e343a621964efd5737a).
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
   avoids rounding the smallest nonzero RSS to zero on division. The final GCV
   comes from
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

## Grouped Study 04 predictions

The [grouped fitter](grouped-hinges.md) fits 48 invented areas over
three years. Compare the full training set and each of four smaller
training sets that exclude a jurisdiction. Each produces the linear
model, five single hinges and ten pairs of hinges. Use all 80 eligible
models. This is a software test. It does not select a model for an
actual area.

The [third manifest](../tests/interop/mars-study04.schema.json)
identifies the ordered cases and 201 test rows. Each row has an
unsigned index, Access equal to half the index, context share
`(index % 17) / 19` and year index 3. Include points outside training support to
exercise
the predictor. They provide no validation scores. The training
outcomes stay in the consumer. Only the three numerical predictors
enter the compiled evaluator.

Before provider execution, compare the knots, coefficients, residual
sum of squares and exact predictions with an independent integer
calculation. To reproduce the control, take training area `i = 0..47`,
jurisdiction `i % 4`, Access `x = 2i`, context `c = ((i²+1) % 13)/14`
and years `t = 0..2`. Set the outcome to
`700 − x + 3c + 2t + 5 max(x − 39, 0)`. Compute the training deciles
in each fold. Multiply Access and each right hinge by 10 and multiply
context and the response by 14 to obtain integer columns. For each
specification, solve the cross-product system by Cramer's rule,
expanding determinants by cofactors. Undo the column scaling and
evaluate each prediction directly as a fraction. The
[control](../tests/verify_track20_mars.py) uses reduced
`numerator/denominator` strings in manifest order and compact JSON
with no trailing newline. Any change in that exact digest stops
the comparison.

For each model compare the following predictions with the original
exact rational calculation to absolute tolerance `1e-9`.

1. Evaluate the exported model in the existing Track 17 predictor.
2. Load the model in the isolated provider and call the compiled
   predictor once. Check the complete model argument, the entire
   ordered matrix and the returned column. Compare this column
   with the consumer's predictions as well.
3. Export the provider model again and evaluate the result with
   the Track 17 predictor. The merged [missing-score correction](https://github.com/edithatogo/mars/pull/270)
   preserves unavailable per-term GCV and RSS scores as `null`.
   Require the returned scores to remain null and reject a substituted
   zero. The residual sum of squares for the whole fit is separate.

The historical `dfc8a8c0139c00a55296e2994e97d1b1a029b202` comparison
explicitly recorded null-to-zero substitution on the returned copy.
Its receipts remain unchanged. The current receiving comparison uses
`53c8a6aa0655a2a5410e9e343a621964efd5737a` and removes that accommodation;
it does not change the original fixed-design fits or their exact control.

The replay checks every byte of the receipt. It reports 88 compiled
prediction calls across the three exchanges. The 80 grouped models
account for 16,080 predictions. Keep the model digests, manifest
links, case errors and maximum discrepancy. This exercise does not
test provider training on the grouped data, establish an empirical
threshold or authorise publication. To withdraw it, revert the third
exchange, schema, path filters, tests and live source bindings together.

## Selected grouped-model prediction validation

The grouped exporter can explicitly select the received MARS native predictor
to check its portable model. The default route remains unchanged. This is a
bounded application integration after fitting and model selection. Exact
`Fit.predict` values still determine cross-validation losses, selected models,
reported outer-holdout predictions and scores. The local quantile, paired-hinge,
ridge and cross-validation fitter also remains in place. This route does not
depend on the unreceived raw-fitting correction in MARS PR #271.

Use the three keyword arguments together on `grouped_hinges.export`, or on
`outer_holdouts.compare` to forward the choice to all exported models:

```python
exported = grouped_hinges.export(
    fit, support,
    provider_root=Path("/absolute/clean/mars-53c8a6aa"),
    provider_python=Path("/absolute/clean/mars-53c8a6aa/.venv/bin/python"),
    provider_binary_sha256=verified_build_receipt["native_library_sha256"],
)
```

The checksum must come from the qualified build record. The consumer requires
Python 3.15.1 and PyArrow 27.0.0. The isolated provider retains Python 3.14.10,
the locked, non-editable `mars-earth==1.0.4` installation at
`53c8a6aa0655a2a5410e9e343a621964efd5737a`, Rust 1.100.1 and the matching Arrow
wheel. The source tree, both locks, installed runtime Python source and compiled
library identity are checked. A missing, changed or failed provider raises an
error; selecting this route never falls back to the local evaluator.

The [production boundary](../frontier/mars_prediction.py) uses the existing
public `pymars_runtime.predict_json` entry point. It starts one process for an
exported model's complete probe and support matrix, with no fit operation.
It reuses `provider_ipc` for typed Arrow streams and the versioned
[request/reply manifest](../frontier/mars-prediction.schema.json). Production
does not import the fixture-specific qualification worker. The provider has
not adopted a native Arrow ABI; typed transport ends at the isolated worker,
which calls the received numerical interface.

The selected contract accepts only the grouped export: Earth ModelSpec 1.0,
ordered Access/context/year features, a constant, three linear terms and zero
to two right Access hinges. Access stays in 0–100, context in 0–1 and the year
index in 0–3. Existing overflow, underflow, collapsed-knot and cancellation
guards remain. Predictors must be finite and complete; neither suppressed nor
missing predictors become zero. Only unlabelled predictors cross the boundary.

Each packet binds the full model, retained consumer metadata, quantity and
binary64 precision declarations, row order, provider revision/tree/library,
payload and IPC digests. The synthetic outcome unit is explicitly unspecified;
the exchange assigns no clinical, cost or QALY unit. All unavailable term
scores, MSE/GCV and scientific fields stay null. Source/protected markers,
scientific limitations and governance holds remain consumer metadata, which
the response must preserve exactly. The consumer retains the model it created
and adds a `prediction_validation` receipt; it does not replace its scientific
record with a provider re-export.

The [focused checks](../tests/test_track20_mars_prediction.py) exercise the
selected route, typed refusals and unchanged default behaviour. The separate
[hosted driver](../tests/verify_track20_mars_prediction.py) requires three new
known-answer models and a 15-area, five-jurisdiction affine application replay.
It checks 25 application exports without rerunning the historical 80-model or
five-fit benchmarks. An independent rational calculation checks native
predictions at an absolute tolerance of `1e-9`. PyArrow and Polars independently
decode original request/reply bytes, including a protected synthetic marker
and all retained nulls. Wrong binary identity, changed revision, removed
publication hold and missing provider controls must refuse.

```sh
.venv/bin/python -I -B tests/test_track20_mars_prediction.py
.venv/bin/python -I -B tests/verify_track20_mars_prediction.py \
  --provider-root /absolute/clean/mars-53c8a6aa \
  --provider-python /absolute/clean/mars-53c8a6aa/.venv/bin/python \
  --provider-binary-sha256 <verified-library-sha256> \
  --output-dir /absolute/external/fresh-mars-evidence
```

The output directory must be new and outside the consumer repository. It keeps
`receipt.json`, an artifact digest index, original packets, execution records
and provider logs, including failed attempts. A passing software receipt grants
no empirical identification, scientific acceptance, CARE approval or publication
authority. It does not establish general training parity or complete Track 20
Stage B, and this additive route retires no production implementation.

Rollback consists of explicitly deselecting the provider arguments, or reverting
the selected route and its typed contract, tests, driver and integration
registrations together. Preserve the earlier qualification receipts and every
failed attempt. The existing wider-domain predictor and exact fit controls
remain available throughout.
