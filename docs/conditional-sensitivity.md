# A confidence set can have a gap at zero

A reader who keeps only the two outside endpoints can reverse a
decision. In synthetic case 114 the conditional test accepts ticks
−42 through −24 and 1 through 4. It rejects zero. Reporting a single
interval from −42 to 4 would include zero. One tick is 1/32 of a
coefficient unit. The provider tested only the integer ticks. The
independent calculation below checks what happens between them.

This [comparison](../tests/verify_track20_conditional.py) complements
the [identified sets and fixed-length intervals](moderndid-bounds.md).
It compares two procedures on the **same finite grid**. It leaves
their different assumptions visible. All coefficients are invented.
There is no treatment estimate or causal admission.

## Fixed designs

The first 216 cases cross eight histories, three centres, three
correlations and three limits on curvature. Each history contains
one or two pre-period estimates. The omitted pre-period is zero.
The centre is −1/2, 0 or 1/2, split equally between the last
pre-period estimate and the single post-period estimate. With two
pre-periods, the earlier estimate equals twice the last plus a
curvature of 0, ±1/4, ±3/4 or ±1. Use limits of 0, 1/8 and 1/4.

Each observed coefficient has standard error 1/8. In estimate order
the conditional test assumes a Gaussian covariance matrix with
correlations `r^|i−j|` for `r` equal to −1/4, 0 or 1/4.
The final four cases have one pre-period with estimate zero,
independent errors and limit zero. Centres of ±4 put the accepted
region beyond the search window. Centres of ±5/2 touch its edge.
These check that a finite grid with no accepted point and a truncated
set remain distinguishable. Neither justifies extrapolation.

## Two calculations

The [provider worker](../tests/interop/conditional_worker.py) calls
[ModernDiD's conditional smoothness procedure](https://github.com/jordandeklerk/moderndid/blob/1c2b59220f6ccb8fbae15717136b0599396eacca/moderndid/didhonest/delta/sd/sd.py)
with the ARP test, one post-period and no hybrid pretest. It returns
one Boolean per point. Keep the grid from −80 to 80 inclusive in
integer ticks and retain the mask in order.

For the independent calculation, write `a,b` for the earlier and last
pre-period estimates, `c` for the post-period estimate and `θ` for the
candidate value. The changes in slope are `a − 2b` when available
and `b + c − θ`. In units of the common standard error their variances
are `5 − 4r` and `2 + 2r`, with covariance `r² − r − 2`.
For each change take both signs, subtract the curvature limit and
divide by that change's standard deviation.

Accept when the largest standardised excess `w` is nonpositive.
Otherwise hold the orthogonal residuals fixed. When this excess takes
value `u`, a competitor with excess `v` and correlation `q` becomes
`v + q(u − w)`. Selection requires `u ≥ (v − qw)/(1 − q)` for every
competitor, including the opposite sign. Write `L` for the largest
such bound. Accept if the standard normal upper-tail probability at
`w` divided by the one at `L` is at least 0.05. The
[tests](../tests/test_track20_conditional.py) also solve the single
pre-period case by a normal quantile, reverse every sign and verify
a tie. Hold a comparison within 0.0001 of the probability threshold.

The [local method](../frontier/quasi_experimental_frontier.py)
allows unknown dependence. Its conservative interval is centred at
`b + c` with half-width equal to the curvature limit plus the
97.5th standard normal percentile divided by four. Check both
endpoints, the implied zero decision, the separate plug-in
compatibility decision and the empirical holds for every case.

## Expected finite-grid results

| Diagnostic | Count |
| --- | ---: |
| Points checked | 35,420 |
| Points accepted by the conditional rule | 6,180 |
| Points inside the conservative interval | 8,456 |
| Different decisions | 4,208 |
| Grids with two separate accepted ranges | 102 |
| Grids where the outer interval hides exclusion of zero | 56 |
| Grids accepting zero only under the conditional rule | 16 |
| Grids accepting zero only under the conservative rule | 60 |
| Grids with no accepted point | 2 |
| Grids accepting a search boundary | 2 |

These counts describe an enumerated design, with no empirical
coverage or ranking of the procedures. Case 114 has `a = 1/4`,
`b = c = −1/4`, `r = 1/4` and curvature limit zero. Its conservative
interval also excludes zero. The outer interval error concerns the
representation of the conditional decisions.

## Does containment survive between ticks?

No, in six of the 216 main designs. Consider case 66. The conditional
rule accepts ticks −15 to 11. Every one is also in the conservative
range of −15 to 15. But at **−15.75 ticks** the ideal conditional
rule accepts and the conservative rule rejects. Their left endpoints
are about −15.83132 and −15.67971 ticks respectively.

The [independent calculation](../tests/conditional_ranges.py)
applies both mathematical rules to the same synthetic coefficients.
It reconstructs the original grid from their continuous boundaries.
The provider reported only the integer decisions. These continuous
ranges describe the ideal Gaussian calculation under the assumptions
above. They do not extend the provider's reported output or measure
coverage.

| Conditional set relative to conservative interval | On the grid | Continuous |
| --- | ---: | ---: |
| Entirely inside | 102 | 96 |
| Overlaps with neither containing the other | 108 | 114 |
| Disjoint | 6 | 6 |

Only cases 57, 66, 75, 84, 93 and 102 change classification.
Cases 168, 177, 186, 195, 204 and 213 are disjoint on both readings.
In case 168 the conservative ticks −31 to −1 sit in the gap between
−47 to −33 and 8 to 10. The different assumptions of the two rules
matter even with no rounding.

The table excludes the four search-window controls. All four have
one continuous conditional interval inside the conservative one.
For 216 and 217 both intervals lie outside the search window.
For 218 and 219 a boundary of the search window cuts each interval.
No main design touches the limits of the window. All 102 gaps in
the main designs are visible on the grid.

### Counting the crossings

Use eighths of a coefficient unit for this argument. Let `x` denote
the final change in slope, `m` the curvature limit and `s` the standard
deviation of the final change. Write `Q` for the standard normal upper
tail. If a historical change exists, let `A` be the larger of its two
signed standardised excesses and `t` its standard deviation.

On either outer side the selected excess `w = (|x| − m)/s` grows
with distance from the centre. Once it is positive and wins, each
historical competitor contributes an affine lower bound with slope
`−q/(1 − q) < 1` in `w`. The opposite sign contributes the constant
`−m/s`. Their maximum `L` never exceeds `w`. On each piece,
`log(Q(w)/Q(L))` has derivative `−h(w) + L′ h(L) < 0`, since the
normal hazard `h` is positive and increasing. Indeed
`h′(w) = h(w)(h(w) − w)` and `h(w)` is the conditional mean of a
standard normal above `w`. The ratio starts at one for a positive
tie, or at least one half just above zero, and tends to zero since
every slope is below one. Each outer side therefore crosses 0.05 once.

If there is no positive historical excess, the centre is accepted.
Otherwise the historical score `A` wins centrally, so the numerator
is fixed. The final signs give one increasing and one decreasing
affine bound in `x`. If `q` is the correlation of the winning
historical sign with the positive final sign, those lines meet at
`x = q(m + sA)` with value `−m/s`. The opposite historical sign
adds `−m/t`. Thus the lowest central ratio is
`Q(A) / Q(max(−m/s, −m/t))`. It is one at the two outer ties.
Only a minimum below 0.05 opens a gap, and that gap is unique.

### Checking all 220 designs

Floating-point searches only propose endpoints. Each of the 644
conditional and 440 conservative crossings must change the decision
within a bracket of width 10⁻⁸ ticks. Integer square roots bound
the standard deviations. Rational arithmetic bounds the scores and
selection constraints. The normal tail uses 48 decimal places with
outward rounding, Machin's identity for π and 180 terms of the
integrated exponential series. For arguments up to eight in absolute
value the omitted terms decrease, so the first bounds the remainder.
The check stops on unresolved signs or overlapping brackets.

The [tests](../tests/test_track20_ranges.py) compare the design with
the original schema, then reconstruct all 35,420 paired decisions
and all conditional components. The [received comparison](../conductor/verification/track20-clocks-and-sets-20261228/checks.json)
supplies the three expected digests. Its Stage A and scientific holds
still apply.

## Reproduce the comparison

Use the same clean provider checkout and the isolated, locked
provider interpreter as in the [bounds replay](moderndid-bounds.md#reproduce-the-comparison).
Run from a committed checkout after provisioning.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_ranges.py -v
.venv/bin/python -I -B tests/test_track20_conditional.py -v
.venv/bin/python -I -B tests/verify_track20_conditional.py --offline \
  --provider-root "$MODERNDID" --provider-python "$PROVIDER_PYTHON"
```

The [manifest](../tests/interop/conditional.schema.json) binds the
design, pin, normalisation, holds and Arrow stream. The consumer
compares all 26 provider modules, two byte-identical replies,
every conditional decision and the ordered component digest.
The original identified-set and fixed-length comparisons still run.
Keep Stage A open for the separate shared Manski implementation and
retain all Track 11, CARE and publication holds.
