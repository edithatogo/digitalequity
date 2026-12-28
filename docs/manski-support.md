# Bounded outcomes with incomplete observations

The [Track 17 calculation](../frontier/quasi_experimental_frontier.py)
returns an interval for a sensitivity analysis. A scenario supplies
the support `[L, U]`, treatment share `p`, the two observed arm means
and the fractions missing in each arm. The result cannot identify
treatment timing, applicability of an assumption, or a causal effect.
Keep empirical decisions on hold. Never infer withheld counts or
supply zero for a missing value.

## What the assumptions do

Use four conditional means. Write `a` for treated outcomes in the treated
group, `b` for control outcomes in the control group, `c` for treated
outcomes in the control group and `d` for control outcomes in the treated
group. The contrast is `p(a − d) + (1 − p)(c − b)`.

An observed mean `y` and missing fraction `r` support the interval
`[(1 − r)y + rL, (1 − r)y + rU]`. Apply this separately to `a` and `b`.
Both counterfactual means start with the full outcome support. Both arms
must have an observed component and positive mass.

* Monotone treatment selection (MTS) requires `a ≥ c` and `d ≥ b`. The upper
  limit is therefore the highest possible `a` minus the lowest possible
  `b`. Set `c = a` and `d = b` to attain it. The worst lower bound still
  uses `c = L` and `d = U`.
* Nonnegative monotone treatment response (MTR) requires `a ≥ d` and
  `c ≥ b`. The lower limit is at least zero. If even the highest `a` is
  below the lowest `b`, combining MTS and this MTR is impossible.
* Nonpositive MTR reverses the response inequalities. The upper limit
  is at most zero. Equal potential outcomes within each group attain
  zero whenever allowed by the remaining conditions.

## Offline command

Supply a `manski` object in a complete frontier bundle. Then run the
following command.

```bash
.venv/bin/python -I -B frontier/quasi_experimental_frontier.py --offline \
  --input INPUT --output OUTPUT
```

The required keys are `y_treated_obs`, `y_control_obs`, `treated_share`,
`y_min` and `y_max`. Optional `p_missing_treated` and `p_missing_control`
each default to zero. Use `assume_mts` as a boolean (default false) and
`assume_mtr` as `"nonnegative"`, `"nonpositive"` or null (default null).
Unknown keys in this object or incompatible restrictions cause a
failure. The CLI previously ignored the two optional assumptions.
Recheck any earlier runs intended to use these restrictions.

## Precision and independent comparison

Each validated float enters the arithmetic through its shortest decimal
representation. The offline command rejects decimal tokens anywhere
in a bundle if parsing would change their decimal value. Write
unambiguous numbers such as those produced by Python's JSON encoder.
For both sensitivity methods, refuse an integer if conversion in the
bound calculations would change it. Keep
rational values through the support checks and calculate interval widths
before reporting endpoints as floats. Reject inconsistent assumptions
even for gaps below `1e-12`. Reject a positive-width interval if both
endpoints would print as one float. Do not interpret an empty set as an
effect of zero.

Run `.venv/bin/python --version` to confirm Python 3.15.1. Then use
`.venv/bin/python -I -B tests/test_track17_quasi_experimental.py -v`.
The independent enumeration considers 432 synthetic cases. At each
vertex, every group of equal means must be fixed at an interval boundary.
Otherwise it could move some distance in either direction. Enumerating
the six possible levels therefore covers all extrema of the linear
contrast. The tests also check large common offsets, near contradictions
and exact equality.

This is a local reference check for Track 20. Retain the separate
[ModernDiD comparison](moderndid-bounds.md) and its narrower scope.
No upstream Manski provider, estimation on observed populations,
scientific approval or publication follows from these tests.
Withdraw the affected comparisons together if the assumptions change.
