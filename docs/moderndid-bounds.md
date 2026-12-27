# Checking sensitivity to pre-treatment trends

The [comparison](../tests/verify_track20_bounds.py) uses the MIT-licensed
[ModernDiD 0.4.1 release](https://github.com/jordandeklerk/moderndid/pull/408)
and the original [Track 17 routine](../frontier/quasi_experimental_frontier.py).
Both evaluate the identified set for the last post-treatment coefficient.
Every coefficient is invented. There is no Australian shutdown estimate.

## What is comparable

Fix the omitted pre-period coefficient at zero. The relative-magnitudes
restriction limits each future step by a multiplier of the largest absolute
past step. The smoothness restriction limits the absolute change in slope
throughout the path, including the pre-periods. A path whose historical
curvature exceeds this limit yields an empty plug-in set. ModernDiD returns
two NaNs for that case. The adapter requires both, the exact oracle must
agree on infeasibility, and JSON carries a null. Earlier code marked an
inconsistent path but still printed endpoints by extrapolating its final
slope. Consumers now receive null endpoints and a null exclusion decision.
The minimum restriction admitting zero must also admit the past path.

Use the full grid values and thresholds for decisions. The maximum is
the last sorted value, even when two entries coincide to six decimals.
Take the shortest decimal rendering of each validated input float as the
coefficient, error or restriction. Compute curvature, slopes, widths,
centres and zero inclusion as rational numbers. The normal quantiles
remain numerical approximations. Their decimal values enter the same
arithmetic. The output uses floating-point numbers without six-place
rounding. A positive lower limit, including the curvature floor, is moved
to the next representable value if the nearest decimal readback falls
below the exact boundary. This preserves the threshold on replay
when all accompanying intervals can be represented. A positive
threshold can be too small to display two distinct endpoints of
the companion interval. In that case the threshold remains the
boundary, but replay at that grid value fails. Evaluate a larger
restriction separately and label it with the value actually used.

For noisy relative magnitudes, the critical value at zero can
differ from the one used for every positive restriction. In this case
`breakdown_m_robust_ci_open_at_zero` is true if every positive restriction
admits zero while the zero-restriction interval excludes it. The reported
infimum of zero is then unattained. Evaluate the positive side with
a restriction large enough to report the resulting interval. If a
nonzero bias would round to zero, a result would overflow, or the
two ends of a positive-width interval would print as a single value,
the routine now rejects the calculation. A true singleton remains
valid. The [input guidance](manski-support.md#precision-and-independent-comparison)
also applies to this method.

When the earlier coefficients are known, the same check applies to the
conditional interval. With noisy earlier estimates the estimated curvature
can exceed the restriction on the true path. The conservative interval
that propagates pre-period error therefore stays available. This exercise
does not validate those confidence intervals against the package.

The independent check enumerates all signs of permitted post-period
increments or changes of slope with exact rational arithmetic. The target
is linear in these increments, so its extreme values occur at vertices.
Four pre-paths, three terminal horizons, four restriction sizes and two
methods give 96 tests including 15 incompatible cases. The remaining 81
must have both endpoints within `1e-9` of this oracle. The exact test
values are representable in both the local and provider calculations.

## Reproduce the comparison

Use the `bounds-parity` steps in the [receiving workflow](../.github/workflows/track20-dapane-discount-receiving.yml).
The consumer runs on Python 3.15.1. ModernDiD's optional solver dependencies
could not be resolved entirely as 3.15 wheels. The separate Python 3.14.10
Linux x86-64 environment uses [33 locked binary distributions](../tests/interop/moderndid.lock).
The ModernDiD wheel digest is also in the existing estimator lock.
Both sides use PyArrow 27.0.0. The [exchange manifest](../tests/interop/bounds.schema.json)
binds the provider revision, fixed design and typed Arrow IPC file to a
synthetic Gold scenario with a public promotion hold. Each response also
binds its request. The [worker](../tests/interop/bounds_worker.py) rejects
any other design or row order. Require one batch in each direction.
Reject additional file, schema, field or batch metadata before using
the rows. Rebuild the typed rows and require byte-for-byte equality to
catch noncanonical framing even with an updated digest. A single null
endpoint fails the comparison.
Compare all 26 installed `didhonest` Python modules with the pinned checkout,
retain failures and repeat the receipt offline.

This is a bounded Track 20 PR 3 check of an external provider. Manski
restrictions, confidence set procedures, data admission and identification
remain separate. Keep the offline reference and both Track 11 holds.
Roll back the new check and worker together if the source or solver
changes. Preserve the empty-set correction independently.

## Known-path coverage

Choose `--known-path-coverage` for the additional check. The
[version 2 contract](../tests/interop/bounds-known.schema.json)
binds the same 96 paths, a completely known pre-treatment path, a
Gaussian sampling error with known standard deviation 0.125 on the
last post-period estimate, and a 95% confidence level. The Arrow
response adds one nullable double, `folded_radius`. Its missingness must
match both endpoints. Version 1 remains available without this option.
Both versions require the pinned release and the public promotion hold.

For each feasible case write the enumerated interval as
`[center − b, center + b]`. The observed center has Gaussian error
because the pre-treatment coefficients are fixed. Track 17 adds the
usual two-sided normal margin to both ends. Its half-width is
`b + 1.959963984540054 × 0.125`. This covers the entire true identified
set with probability 0.95 under these assumptions.

Coverage of a single possible effect is smallest at either endpoint.
For a proposed half-width `r` the minimum is

```text
Φ((r − b) / 0.125) − Φ((−r − b) / 0.125)
```

Here Φ is the standard normal cumulative distribution. For a point closer
to the center, less probability lies outside the interval because the
normal density decreases with distance from its mean. The pinned
ModernDiD `folded_normal_quantile` function supplies the radius for
which the displayed expression is 0.95. Evaluate the two omitted tails
separately using the complementary error function. Require absolute error
below 1e-10 in the probability and at most 1e-12 at each local interval
endpoint. Check the local decision about zero separately.

The 27 singleton sets have equal radii. The conservative interval is
strictly wider for the 54 nonzero widths. Across the feasible design,
the worst endpoint coverage of the local interval ranges from 0.95 to
0.975 at reporting precision. All 15 incompatible paths must retain
null endpoints, null radius and no decision about zero. These checks
do not apply to uncertain earlier estimates. They exercise one critical
value function. `confidence_sets_compared` stays false because neither
the full ModernDiD optimization nor a full confidence-set procedure
is reproduced. There is no empirical coverage claim.

The receiving job runs version 2 twice, including a byte-for-byte
receipt replay. To withdraw the extra check, restore the earlier
worker and its consumer together, remove the second schema and
restore the previous tests, receiving call and current bindings.
Preserve both the original and the extended evidence.

## Two noisy pre-periods

The optional `--noisy-pre-coverage` check also requires
`--known-path-coverage`. It adds one [separate exchange](../tests/interop/flci.schema.json).
Keep the 96 earlier paths and their two versions unchanged. The new
request fixes two pre-treatment coefficients at −0.5 and −0.125
and a single post-treatment coefficient at 0.625. These are invented
estimates. The omitted period at zero has coefficient zero. The three
estimates have jointly normal errors with known standard deviation
1/8 and common pairwise correlation −0.25, 0 or 0.5. Check seven limits
on absolute second differences from 0 to 1. The observed curvature
is 0.25. Twelve plug-in sets are therefore empty. The corresponding
confidence intervals still account for sampling uncertainty.

### Independent optimum

Compare the ModernDiD `compute_flci` solution with an
[independent calculation](../tests/interop/flci.py). Give the post
estimate weight 1. Every affine estimator cancelling an arbitrary
linear trend then has pre-period weights `u` and `1 − 2u`. An intercept
cannot improve the worst absolute bias because the restrictions are
symmetric. The remaining trend contribution is the sum of the last
second difference and `u` times the first. With smoothness limit M,
correlation ρ, worst absolute bias b and standard error s,

```text
b = M (1 + |u|)
s² = [(5 − 4ρ)u² − 4u + 2 + 2ρ] / 64
```

For a given u use bisection in the preceding coverage formula
with s replacing 0.125 to find the half-width r at 95% coverage.
Neither bias nor standard error decreases beyond the minimum
variance weight `2 / (5 − 4ρ)`. Both are at least as large for
negative u as at zero. Search only between those weights.

The derivative of r with respect to b is `tanh(rb/s²)` by implicit
differentiation. It increases with b, so r is convex in b at fixed s.
Since r is homogeneous in b and s, it is the convex perspective of
the unit-noise function. It increases with s, with derivative
`(r − b tanh(rb/s²)) / s`. Composing with b and s, both convex in u,
gives a convex objective in u. Bisect its slope on the positive
interval, including a possible minimum at either boundary.

### Numerical limits and the local rule

The provider sends the raw weights, half-width and endpoints.
Require optimal status, unit post weight, a trend residual no larger
than 1e−9, endpoint reconstruction within 1e−12, first weight within
1e−4 of the independent optimum and half-width within 1e−6.
Apply these limits to exact fractions of the decoded binary64 values
and the decimal thresholds. Round only the reported maxima. Retain
the raw response digest and largest residual. Any nonzero
residual can matter for an unbounded linear trend. No claim of uniform
coverage attaches to those raw floating-point weights.

For the independent interval, round u to a multiple of 2⁻³².
Set the second weight to 1 − 2u, verify exact trend cancellation as
a rational identity and recompute the half-width. Use the upper
bisection limit plus 1e−12. Require both endpoints to move by at most
1e−6 and the numerical worst-case coverage to lie between 0.95
and 0.95 + 1e−10. Hold a decision if an original endpoint is within
1e−4 of zero or this correction changes whether the interval covers
zero. The recorded coverage is calculated under the stated model.

Track 17 uses u = 0 and a conservative standard error of 1/4 under
unknown correlation. Its half-width is M plus 1.959963984540054 / 4.
Check its complete result, including the method, uncertainty, holds
and classification. An empty plug-in set has a null decision about
zero. Compare the one grid row with its summary and require the same
restriction, confidence limits and decisions as the independent rule.
Each run checks its source hashes before and after the comparison.
Combine the two receipts only when the common fields and source hashes
agree and each source inventory still matches the files on disk.
The local interval is wider in each of the 21 examples. Counting the
differences in zero inclusion makes the consequences of the distinct
assumptions visible. Keep `confidence_sets_compared` false for the
general problem. This benchmark leaves empirical coverage, adoption,
the shared Manski implementation and model retirement open.

Revert the additional command option, independent calculation, worker
changes, version 3 manifest, receiving step, tests and active bindings
together. Keep both earlier exchange versions available.
