# When is a second study worth buying?

[Track 23](../conductor/tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md)
compares decisions in a small, invented state space. The [exact
calculation](../frontier/percolation_robust_voi.py) asks whether to
stop and commit to an action or pay for the next observation. All
payoffs and charges are hypothetical utility units. There is no
Australian cost, health effect, fitted prior or purchasing decision.

## Timing and assumptions

A row of the payoff matrix describes the value of every action in one
state. Nonnegative integer weights define the prior and each study's
outcome distribution conditional on state. Normalise each distribution
separately. Given the state, outcomes of the studies are independent.
A study may only be bought after all earlier studies. Stopping is final.
All action payoffs arrive at the horizon, even for early decisions.
Study charges are paid at the start of the corresponding stage.
The discount factor per stage is 10,000 divided by 10,000 plus the
rate in basis points, with the addition in the denominator.

The benchmark allows at most 16 states, 16 actions, 16 outcomes per
study, eight studies and 4,096 full paths. It refuses malformed weights,
zero mass, unequal matrix widths or a schedule outside these bounds.
No random sampling is used.

## Expected value of sample information

Propagate joint state and outcome masses. At each node, calculate the
largest mass-weighted payoff from stopping. For sampling, add the values
of the optimal children. Deduct the node's charge weighted by its
probability and the downstream charges, all discounted to time zero.
Prefer stopping on a tie, then the first optimal action. A zero-mass
path has no recommendation.

The fixed schedules buy exactly the first zero, one or more studies.
Their gross expected value of sample information (EVSI) is the expected
payoff after learning minus the best current expected payoff. The
expected value of perfect information (EVPI) is the upper bound. Report
gross EVSI at the horizon, the present value of charges, and the present
value of the incremental payoff after charges. The adaptive rule must
match or exceed the best fixed net value.

In the two-state example the correct action earns 12 and the other
earns zero. Both states are equally likely. The first signal identifies
the first state with probability one half in that state, and never in
the other. A second study reveals the state perfectly. Their charges
are 1 and 2. At 1,000 basis points the current value and EVPI are both
6. Order the second study only after the ambiguous result, which occurs
three quarters of the time.

| Schedule | Gross EVSI | Present charges | Net present gain |
| --- | ---: | ---: | ---: |
| Stop immediately | 0 | 0 | 0 |
| First only | 3 | 1 | 179/121 |
| Both regardless of signal | 6 | 31/11 | 259/121 |
| Second only after an ambiguous result | 6 | 26/11 | 314/121 |

## Regret under incomplete information

Minimax regret is a separate decision rule. In each scenario its interval
version allows any combination inside the supplied payoff intervals.
For a given action take the highest upper endpoint of another action
less its own lower endpoint, with a floor of zero. Minimise the maximum
regret across scenarios. Compare endpoints exactly before converting
the displayed numbers to floating point. Break ties by action name.

To preserve dependence between strategies, submit each joint vertex
as its own scenario with point payoffs. With paired payoffs (2, 1) and
(9, 8), the first action always wins by one. Its regret is zero. The
box formed from the marginal ranges instead allows the unattained
combination (2, 8), raising that action's maximum regret to six.
No conversion from a marginal box to joint probabilities is implied.

## Checks

With Python 3.15.1 run `make verify VERIFY_PROFILES=continuation`.
The [tests](../tests/test_track23_percolation_robust_voi.py)
score 38 deterministic policies forward for each of 48 two-stage
designs, then compare the optimum with the recursive calculation.
Additional controls cover eight studies, impossible paths, zero prior
mass on one state, ties and precision at large payoff values.

The earlier staged heuristic discounts supplied totals. It does not
model learning. Keep its existing label. Qualification of any linked
provider, clinical inference, governance and publication remains
separate. Revert the exact solver, guards, tests, documentation, plan
entry and source bindings together to withdraw this comparison.
