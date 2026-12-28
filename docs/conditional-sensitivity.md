# A confidence set can have a gap at zero

A reader who keeps only the two outside endpoints can reverse a
decision. In synthetic case 114 the conditional test accepts ticks
−42 through −24 and 1 through 4. It rejects zero. Reporting a single
interval from −42 to 4 would include zero. One tick is 1/32 of a
coefficient unit. The intervening continuous parameter values have
not been tested.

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

## Reproduce the comparison

Use the same clean provider checkout and the isolated, locked
provider interpreter as in the [bounds replay](moderndid-bounds.md#reproduce-the-comparison).
Run from a committed checkout after provisioning.

```sh
.venv/bin/python --version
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
