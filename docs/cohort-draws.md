# Propagating an invented population through a decision

The [Track 20 comparison](../tests/verify_track20_draws.py) checks
whether the same two group weights reach the same decision in different
providers. Everything here is synthetic. There are no individuals,
places, health units, prices or empirical probabilities.

## Keep each draw together

Use the [same revision](https://github.com/edithatogo/populate/tree/88024d12691a0284a912bd4aef2b55e8ba138593)
as the household comparison. Both the protected and unprotected runs
use the typed household request and reply. The `draw_id` must match
the row number before a reply is accepted. Keep the source public
promotion flag distinct from a release decision. Even the open test
result has no publication permission.

Use seed 42 for Populate's interval synthesis on two seed rows, one per
group. Their independent targets lie in [10, 90] and [20, 80]. Leave
the overall total unconstrained. The first two rows of the ensemble
are the joint low and joint high targets. They do not bracket every
possible group share. Use these two examples only to check the welfare
calculation and the stream order. The remaining 32 rows have distinct
identifiers from 2 to 33.

Run the protected example first. Require the exact held response and
stop it before conversion to a Silver file or a decision request.
Only the separate unheld example may form the [manifest](../tests/interop/draws.schema.json)
and in-memory Arrow file. Check the exact 34-row response, column types,
values, identifiers and order again. Pair each welfare request and
response digest with its identifier. For matrix methods bind the ordered
identifiers, payoffs, signals and gate result together. Providers never infer the correspondence using a population total or a row sort.

The provider's input digest now includes the draw identifier and
interval design. An earlier local comparison with the
[prior revision](https://github.com/edithatogo/populate/tree/677760ec781889c6d6b6b6cc4a09969dab4b9602)
found the same weights, order, holds and other result fields on all
68 rows. Keep the old unheld response hash
`1d1399d7acf13db4f5a166463023f8e4b111ce626979026fbfff0a358aeb0b58`
separate from the current one
`6075698b5ff7a63454883660046573b87650d7c8a07dfe3caec545bc9de71028`.
The separate protected response and the two calls have their own
checks. Only the current revision runs in the receiving job.

## Check three methods

1. Use scores (5, 10) before a change and (6, 9) after it. Pass each
   pair of weights separately to Voiage. Compare weighted means, the
   geometric mean for Atkinson aversion 1, and the exponential equivalent
   for Kolm aversion 0.1. The equity change removes the mean change
   from the change in the equally distributed equivalent. Check both
   quadrants and require the same unrounded subtractions on the
   transmitted arm summaries.
2. Give equal mass to the 32 interior cases for a separate, finite
   test decision. Round the first share to the nearest thousandth. If
   it is `k` thousandths, the change scores `2k − 1000` and retention
   scores zero. Neither action ties. Reveal only which group is larger.
   Each of two alternating training folds contains both signs. Knowing
   the sign resolves this particular decision, so cross-fitted EVPPI
   should equal EVPI. Include no study costs or capture benefit.
3. Use those same cases and payoffs in Voiage's Rust sequential sample
   information calculation. The first signal reports the right sign
   with probability 3/4. The second reveals it perfectly. Independently
   sum the unnormalised payoffs by observed signal, taking the better
   action within each branch. Compare all three prefixes as fractions.

| Signal available | Expected score | Gain over current | Branches inspected |
| --- | ---: | ---: | ---: |
| None | 721/16 | 0 | 0 |
| Noisy sign | 5221/64 | 2337/64 | 2 |
| Both signals | 1125/8 | 1529/16 | 6 |

These gains are test scores. Equal mass, the signals and the utilities
are assumptions used to detect wiring errors. No fitted distribution,
economic result, study recommendation or population release follows.

## Repeat or withdraw

Use the locked [cohort](cohort-interop.md) and
[Voiage](voiage-runtime.md) installations and prefetch the dependencies
of the pinned Voiage Rust workspace. Use Python 3.15.1, PyArrow 27.0.0,
Rust 1.100.1 and the separate Voiage Python 3.15.2 environment.
Prefetch the DHE workspace under its lock as well as both providers. Point
`providers` to the parent of the `populate` checkout and `voiage` to the
Voiage checkout. Use a new directory for evidence.

```sh
export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_draws.py
bash tests/interop/record_parity.sh "$evidence/track20-draws.json" stdout \
  .venv/bin/python -I -B tests/verify_track20_draws.py --offline \
  --provider-root "$providers" --voiage-root "$voiage"
```

Both replays must agree within a run. The quantitative tolerance for
each welfare comparison is an absolute difference below 10⁻¹¹. Do
not assume the last bits of elementary functions match across platforms.
The Rust runner accepts only the exact Arrow requests for this design
and the [two earlier games](credal-information.md). The second design
has 32 rows and three replies. Switch the reply across designs, change
each byte in turn, and change the length and stream ending. All must
be refused.

Keep protected cases, CARE decisions, Track 11 and publication holds
separate. Revert the draw driver, schema, checks, workflow additions
and bindings together to withdraw this comparison. Keep the existing
provider comparisons and source evidence.
