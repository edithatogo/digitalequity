# Fitting the synthetic household example

The [local scenario](../frontier/kairos_populate_fnq_twin.py) generates
48 combinations of four age bands, four household types and three tenures
per illustrative area. Each combination starts with unit weight. The
example uses invented mixes, area labels and identifiers. It neither reads
household records nor represents Australian population estimates.

## Count contract

`ipf_synthesize` takes a positive integer total and one exhaustive margin
per dimension. Use a nonnegative decimal string, finite Decimal or a pair
of integer strings named `numerator` and `denominator` for each target.
The denominator must be positive. Each margin must sum exactly to the
same total. Seed rows must belong to declared categories. An absent seed
category can support only a zero count.

The illustrative age weights sum to 1,800. Household type and tenure
weights each sum to 1,700. These are relative weights on three axes.
`generate_fnq_population` multiplies each by the requested area total and
divides by the sum on its own axis before fitting. It rejects ambiguous area
identifiers, missing or extra totals and empty frames. It never rescales
an externally supplied count margin to make an inconsistent input fit.

Preserve an explicit `geography_type` through fitting. Unknown labels
are invalid. The default labels identify synthetic areas only. Rows
marked ILOC or IARE retain the cascade and strategy hold without a
structurally valid governance receipt. Checking for a receipt identifier
and signer does not authenticate a signature or authorise release.

## Iteration and allocation

One sweep adjusts every category in dimension order by the ratio of its
target to its current weight. Recheck **all** margins after the sweep,
since later adjustments can undo earlier ones. The default maximum absolute
category error is 0.0000001 household before rounding. The reference uses
fractions. Stop with a failure on loss of positive support, a weight
denominator over 16,384 bits, or exhaustion of the 1,000 default sweeps.
These bounds limit the reference computation. A failure to converge does
not prove infeasibility.

Take the floor of each fitted weight, then allocate the remaining total
one unit at a time in descending order of exact fractional remainder.
Earlier seed rows win ties. The six-decimal diagnostic is display only.
The result preserves the area total. Individual integer margins can change.
Keep seed order and count representation with the replay. This deterministic
allocation differs from stochastic truncate-replicate-sample integerisation.
Qualification of a provider needs a separate comparison of the fractional
fit and each allocation policy.

## Independent checks

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B tests/test_track19_kairos_populate_fnq_twin.py
.venv/bin/python -I -B tests/verify_track19_kairos_populate_fnq_interop.py
```

For the full cross product, multiply the three marginal shares by the
area total and compare with an independent integer calculation for 1, 48,
111, 500 and 5,209 households. A sparse three-cell example must fail after
one sweep and converge to counts 2, 4 and 4 with the default limit.
Other tests cover conflicting diagonal margins, unsupported positive mass
below tolerance, exact ties and near ties. The historical five-area scenario
before the [cascade correction](weighted-cascade.md) contained 2,500
households and had replay SHA-256
`145c5d92e1d4f6c86d8e40daea77100de22f986ca93a0b697f1a8d1bec22e90a`.

Keep the modelled-scenario label, Track 11 holds and CARE review. If
the comparison fails, hold the household outputs and restore the prior
reference and its tests together for historical reproduction only.
Resource totals need separate validation. The earlier cascade emitted
events even for rows allocated zero households. It cannot provide a
resource-use estimate on the strength of the fitting checks.
