# Comparing population weights, games and welfare

This [comparison](../tests/verify_track20_draw_enclosures.py) follows
invented weights from Populate through Paignia to Voiage. It tests
whether the draw identity and the dependence between payoffs survive
the two exchanges. All units are invented utility scores. No payment,
health effect, empirical probability or release is inferred.

## Carry the weights through a game

1. Repeat the [34 interval draws](cohort-draws.md). The first two use
   simultaneous low and high targets. Neither is an extreme bound on a
   population share. Reject any changed protected response and end that
   run before the game. Only the independently verified unheld example
   continues. It still has no publication permission.
2. In each row divide the first weight by the sum of both weights and
   round to the nearest thousandth, with ties to even. Call the
   numerator of this fraction over 1,000 `k`. The ranges admit integers
   111 to 818. Reject 500 because the priority rule requires a strict
   majority. Verify the decision weights of all 32 interior draws
   against the earlier decision comparison.
3. The first player prefers its first action if `k > 500`. The other
   player prefers its first action if `k < 500`. Choosing the less
   preferred action reduces the respective score by 80 or 40, regardless
   of the opponent. At the preferred pair the payoffs are
   `2000 + k + t` and `3000 − k − t`. One common transfer `t` ranges
   from −24 to 24. Pass the two endpoint games to the pinned Paignia
   solver in the [existing exchange](paignia-runtime.md).
4. Both actions are strictly ranked at both vertices and throughout
   their convex hull. Only the closed 1/4 by 1/4 cell touching the
   dominant pair can survive. In every other cell at least one player
   can strictly improve throughout the cell. The maximum gain within
   the retained cell is 20. The two marginal payoff intervals are
   `[1956 + k, 2024 + k]` and `[2966 − k, 3024 − k]`. Require the
   complete native response to match these bounds and both action shares.

## Compare the two kinds of support

For example, at `k = 333` the two endpoint pairs are (2357, 2643) and
(2309, 2691). The equilibrium sum is always 5000. The four corners of
the rectangle from the marginal bounds sum to 4922, 4980, 4990 and
5048. None is an attainable equilibrium pair. Report the two sets
separately. No weights are assigned to vertices or corners. Endpoints
alone need not bound nonlinear welfare over the whole segment.

For each pair divide both utility scores by 1,000 and compare with
the constant 2.5 under weights `k` and `1000 − k`. Use the [locked
Voiage worker](voiage-runtime.md) at Atkinson aversion one. Its mean,
equally distributed equivalent and inequality index must agree within
an absolute error below 10⁻¹¹. Require exact subtraction on the returned
arm values. Classify differences of magnitude at most 10⁻¹¹ as ties.
Check the directions separately with integers. The weighted geometric
mean exceeds 2.5 exactly when `x^k × y^(1000−k) > 2500^1000` using
the two unscaled payoffs. The Kolm series is outside this comparison.

### Independent controls

An independent calculation enumerated each grid cell, its four corners
and both game vertices for all 707 permitted numerators. It checked
90,496 profiles and all 4,242 comparisons. Of these, 3,637 increase
both summaries, 572 decrease both, 31 increase the mean and decrease
the geometric mean, and two tie on both. The ties occur at 476 and
524. These counts describe the exhaustive arithmetic control.
A second check uses the two boundary targets and the 32 action scores
from the [draw tests](../tests/test_track20_draws.py). It reconstructs
the game and query hashes. Of 68 endpoint comparisons, 64 should
increase both summaries and four should decrease both. Of 136
rectangle comparisons, 91 should increase both, 43 should decrease
both and two should reverse. Both reversals occur at unattainable
corners. For example, the lower bounds at `k = 646` give the pair
(2602, 2320). The weighted mean is 2.502172 and the weighted geometric
mean is about 2.498453. These lie on opposite sides of 2.5, yet the sum of
the two unscaled payoffs is 4922 and cannot result from any shared
transfer at equilibrium. No frequency here estimates the probability
of a decision.

The [eight tests](../tests/test_track20_draw_enclosures.py) cover
dominant actions, both supports, pairing and altered utilities. On
every native run try the next result within the same draw under the
original request. Refuse all 204 substitutions even without relying
on a stale identity. Replay twice, retaining counts, component and
source hashes, the consumer commit and the provider revisions.

## Running the comparison

Provision the same locked wheels and Rust libraries as the
[provider workflow](../.github/workflows/track20-dapane-discount-receiving.yml).
Use Python 3.15.1 and Rust 1.100.1, with Voiage in its separate locked
Python environment. Fetch the pinned Populate lock during provisioning.
Point `providers` at the parent of its checkout and `evidence` at a
fresh directory.

```sh
.venv/bin/python --version
export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0 RUSTUP_TOOLCHAIN=1.100.1
.venv/bin/python -I -B tests/test_track20_draw_enclosures.py -v
bash tests/interop/record_parity.sh \
    "$evidence/track20-draw-enclosures.json" stdout \
  .venv/bin/python -I -B tests/verify_track20_draw_enclosures.py --offline \
  --paignia "$paignia" --uogto "$uogto" \
    --provider-root "$providers" --voiage-root "$voiage"
```

Revert the comparison, tests, workflow additions and source bindings
as a unit to withdraw it. The earlier [game examples](credal-information.md)
and household comparisons remain independent. Track 11, CARE and
publication decisions remain on hold.
