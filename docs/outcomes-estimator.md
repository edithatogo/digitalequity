# Local outcome estimator

The Track 06 runner uses **ModernDiD 0.4.1**, an established implementation of
Callaway–Sant'Anna group-time difference-in-differences, through a small local
Python bridge. Rust owns source admission, the declared design, eligibility,
manifests, hashes and artifact writing. The Python bridge calls the upstream
`att_gt` and `aggte` routines. It does not implement a replacement estimator or
decide that a real comparison identifies a causal effect.

## Why this implementation

The [official `att_gt` reference](https://moderndid.readthedocs.io/en/stable/api/generated/multiperiod/moderndid.att_gt.html)
documents never-treated and not-yet-treated comparisons, anticipation,
analytical and multiplier-bootstrap inference, and assignment clustering.
The [official `aggte` reference](https://moderndid.readthedocs.io/en/stable/api/generated/multiperiod/moderndid.aggte.html)
documents dynamic aggregation. This supplies the required established local
method while retaining Rust orchestration and avoiding another R toolchain.

The upstream [saved R comparison](https://moderndid.readthedocs.io/en/stable/r_comparisons/r_staggered.html)
contains results from R 4.3.3 / `did` 2.5.1 and ModernDiD 0.3.1. Our qualification
checks the installed **0.4.1** against eight of those published numbers at their
six-decimal precision. R was **not** executed in this environment. This limited
external check supplements exact synthetic effects and an independently
calculated clustered variance; it does not establish equivalence of every
package option. The reference fit uses a varying base and log-population
covariate; that dependency check does not add those options to this bridge.

## Qualified operating envelope

The bridge accepts a balanced panel with consecutive integer periods, one
absorbing binary first-treatment cohort per unit, and a time-invariant
assignment cluster and positive sampling weight. Treatment cohort zero means
untreated throughout the frozen study window. Positive cohorts must occur in
the panel with an observed untreated reference period. It rejects incomplete
panels instead of allowing upstream preprocessing to remove units.

The fitted specification is fixed: `est_method="dr"`, `xformla="~1"`,
`panel=True`, `allow_unbalanced_panel=False`, `base_period="universal"`,
`weightsname="weight"`, `clustervars=["cluster_id"]`, `backend="numpy"`,
and `n_jobs=1`. There are **no adjustment covariates** in this first bridge.
Consequently its design requires unconditional parallel trends for the admitted
comparison. Naming the package's estimator “doubly robust” does not supply
adjustment for selective rollout, rural service changes, COVID, migration,
workforce, affordability or other confounders.

The Rust design must determine whether this specification is appropriate before
running it. Actual commissioning evidence, stable native outcome geography,
nonoverlapping observation windows, suppression, comparable coverage regimes,
adequate pre/post observations, assignment clusters, plausible controls and
spillover exclusions remain scientific gates. A successful numerical result is
not a substitute for those gates. Unsupported designs retain descriptive
information and a reason for non-estimability rather than changing estimator
silently.

Every sensitivity must preserve the declared outcome unit. For the commissioning
design, a site-count threshold that moves the first-exposure cohort is explicitly
non-estimable: an earlier operating site cannot silently become part of an
untreated baseline. Such a change needs a separately qualified exposure design.
The ledger preserves the original operational cohort. Alternative native
geography also requires a separately admitted panel; excluding existing areas
is a sample restriction under the spillover sensitivity, not a new geography.

## JSON input and output

Run the estimator from the repository root.

```sh
.venv/bin/python -I -B tools/outcomes_estimator.py \
  --input input.json --output output.json
```

Without the corresponding argument, the bridge reads stdin or writes stdout.
`--version` returns the bridge schema and pinned estimator version. Exit zero
means a complete JSON result was written; exit two reports a validation or
estimation error on stderr. The output file is replaced atomically only after a
successful complete result. Callers must check the exit status.

Input has exactly `schema_version`, `rows` and `options`.
`schema_version` is `outcomes-estimator-1`. Every row has exactly these fields:

Field — Required representation

- `unit_id` — Nonnegative integer, identifying the original panel unit
- `time` — Nonnegative consecutive integer period index
- `cohort` — Positive first-treatment period, or zero for study-window
  untreated
- `value` — Finite observed outcome in the design's unchanged units
- `cluster_id` — Nonnegative integer assignment cluster; constant within unit;
  a cluster has one cohort
- `weight` — Finite positive sampling weight; constant within unit

Integers must be exactly representable within `2^53-1`. Unknown columns,
duplicate unit/period keys, null/nonfinite values, time gaps, changing unit
attributes and invalid controls are rejected. Null or suppressed outcomes are
not converted into zero before invocation. At least two treated and comparison
units per required group-time cell are a low-level computational check, **not**
the production cluster or observation-window requirement.

Every option is explicit; the bridge supplies no hidden input defaults:

```json
{
  "control_group": "nevertreated",
  "anticipation": 0,
  "base_period": "universal",
  "bootstrap_iterations": 999,
  "seed": 20261215,
  "alpha": 0.05,
  "inference": "multiplier_bootstrap"
}
```

`control_group` can instead be `notyettreated`; `inference` can instead be
`analytical`. In a not-yet-treated comparison, controls must remain untreated
through the later comparison period plus anticipation. The treated cohort is
excluded. The bridge requires the complete declared group/time grid to remain
estimable, so an all-treated panel with no valid late-period controls fails
instead of silently dropping its last cohort or period.

The result contains `status="ok"`, exact `estimator` and dependency versions,
the options, `support`, `group_time`, `dynamic`, `pretrend`, `interval_type`,
and upstream warnings. Group-time rows include cohort, time, event time,
reference time, effect, standard error, bounds, interval level, statuses and
distinct treated/control unit and cluster counts. Every effect retains the
outcome's original scale. Dynamic rows include the same effect/uncertainty
fields and explicit `cohort_weights` entries with cohort, contributing time,
normalised weight, total sampling-weight mass and treated-unit count.

The universal reference is `time = cohort - anticipation - 1`. Its effect is a
normalisation, labelled `estimate_status="normalized_reference"`; standard
error, interval bounds and level are null with
`inference_status="not_applicable"`. This is not an observed zero treatment
effect. Nonreference effects must have finite positive standard errors and
finite ordered intervals. Nonfinite output, missing/duplicate cells, altered
support and inconsistent dynamic weights cause failure. The bridge never
replaces a failed estimate or standard error with zero.

## Aggregation and inference

Dynamic aggregation uses the upstream `aggte(type="dynamic")` result. At each
event time, contributing cohorts receive their share of total treated-unit
sampling-weight mass. Equal unit weights therefore give cohort-size weights;
equal cohort weights arise only when their sizes match. The bridge validates
the upstream point aggregation against those disclosed weights. It emits the
entire available event-time support and documents its changing composition;
it does not claim the same cohorts contribute at every event time.

`n_units` and `n_clusters` count distinct identifiers, including the corresponding
controls. Dynamic counts are unions across that event's contributing
comparisons. `n_cohorts` counts contributing treated cohorts; control cohorts do
not inflate it. No pooled-over-time effect is exported under a null event-time
key.

Analytical inference uses the upstream influence-function covariance and
pointwise normal intervals. Multiplier inference uses the declared seed and
iteration count, clustered at `cluster_id`, with uniform bands. Group-time and
dynamic bands are separate families; they are not a joint simultaneous band
across both tables. These are asymptotic procedures, without a claim of reliable
inference from a handful of clusters. The operational cluster minimum belongs
to the preregistered Rust design.

ModernDiD 0.4.1 deliberately omits the Wald pretrend test when clusters contain
multiple units. The bridge retains null statistic/p-value/degrees of freedom
with `status="unavailable_clustered_wald"`, and exposes the pre-treatment
effects and whether any corresponding interval excludes zero. For a unit-level
fit, an upstream Wald result is retained when available; with positive
anticipation its scope is explicitly labelled. A pretrend not detected by these
diagnostics is not proof of parallel trends. A placebo, lag or spillover
sensitivity must use its declared alternative design and the same eligibility
gates; unsupported sensitivities remain explicit limitations. A timing placebo
uses the common panel prefix strictly before the earliest actual treatment and
its anticipation window. Its shifted pseudo-cohorts must still satisfy pre/post
and comparison gates inside that prefix. Outcomes after actual exposure cannot
enter a placebo result.

The first `outcome_lag` sensitivity has a narrower, explicit interpretation:
its positive `shift_periods=L` selects **delayed event horizons `e >= L`** from
the qualified fit. Actual cohorts, treatment dates, baseline and control rules
remain unchanged. Every cohort must retain the declared minimum number of
delayed post-periods. The result retains the full fit, a `delayed_dynamic` view
with each event's cohort weights, and `horizon_restriction` metadata. This does
not assume that early treatment effects are absent or redefine earlier exposed
observations as untreated controls.

## Runtime pinning and offline replay

[requirements-outcomes.txt](../requirements-outcomes.txt) pins the complete
19-package dependency closure for CPython **3.15.1**, ModernDiD **0.4.1**,
NumPy **2.5.5**, SciPy **1.18.1** and pandas **3.1.2**. Require binary wheels
and exact hashes. The macOS arm64 replay passed all 14 numerical checks.
Linux x86_64 has the same resolved versions and requires its own execution.
Resolve both targets again and run the qualification suite after any change.

Provisioning is a separate bounded acquisition step. Create an isolated venv
without system site packages and with a physical interpreter copy: the shared
runner canonicalizes executable paths, so a symlink would resolve to the base
interpreter and lose the venv. Acquire the declared wheels, then install with
hash verification. Once the wheels exist locally, the install is offline:

```sh
python3.15 -m venv --copies .venv
uv pip install --python .venv/bin/python \
  --no-index --find-links /path/to/qualified/wheels \
  --only-binary=:all: --require-hashes -r requirements-outcomes.txt
.venv/bin/python -I -B tests/qualify_outcomes_estimator.py \
  --receipt /path/to/qualification.json \
  --write-fixtures /path/to/synthetic-fixtures
```

The local provisioning receipt records every wheel's source URL, size and
SHA-256. A separate runtime receipt records installed package files, the Python
interpreter/configuration, standard-library files and loaded native libraries.
The Rust runner must verify this closure before execution as well as the bridge
script and interpreter; the bridge's own version report is descriptive evidence,
not a trusted integrity check. Use isolated Python mode and disabled bytecode
writes so user site directories, `PYTHONPATH` and newly generated caches cannot
silently change the replay. A Python audit guard blocks socket operations, in
addition to the shared runner's operating-system offline guard. No package
installation or network acquisition occurs during estimation.

## Qualification and its limits

[qualify_outcomes_estimator.py](../tests/qualify_outcomes_estimator.py) performs
14 focused checks. The supplied three trajectories yield ATT values **-5, -8,
-7** and event-zero **-6** after equal fivefold copying solely to satisfy the
upstream minimum comparison-group check. The original three-unit call fails;
the copied noiseless panel still fails bridge inference because its uncertainty
is degenerate. Neither is a production qualification or a source of independent
replicates.

A separate synthetic panel has 120 units, 60 assignment clusters, nine periods
and treatment cohorts 4 and 6. Correlated observations within a cluster have
nondegenerate variance, while matched untreated group means retain exact known
effects. Checks include independent closed-form clustered variance, unequal
cluster sizes, the change from clustered to unit-level uncertainty, fixed-seed
multiplier replay, unequal aggregation weights, changing event composition,
anticipation and not-yet-treated controls, absent controls, malformed/nonfinite
input and output, and prohibited network access. The external R-reference
check is described above. These checks qualify computation; real outcomes
still require source and design eligibility and a defensible causal argument.
