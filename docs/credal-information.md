# What is a second observation worth?

[Track 23 PR 3](../conductor/tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md)
takes the [two Track 19 games](track-19-paignia-cofunding.md) as
invented examples of decisions under uncertainty. Each provides a range
for each of the two players' payoffs. Pair the two endpoints of one
range with the two endpoints of the other. This creates an outer box
with four corners. Some corners may be impossible in the original game.

## Inputs and decisions

The [comparison](../frontier/credal_information.py) requires the exact
32 by 32 grid enclosure for each game. The Commonwealth and state game
retains all 1,024 cells. The disclosure game retains 42. The equally
weighted corners are a hypothetical prior. The game provides no evidence
about their probabilities.

For the gross information calculation use 64 integer units per point.
The fallback gives a total of 512 units. Agreement gives the sum of the
row and column payoffs multiplied by 64. Read each row of the following
table in order of increasing row payoff, then increasing column payoff.
The gross gains are relative to choosing an action with no observations.

| Game | Agreement in four states | Current value | First observation | Both observations | Perfect information |
| --- | --- | ---: | ---: | ---: | ---: |
| Commonwealth and state | 160, 576, 608, 1024 | 592 | 16 | 64 | 88 |
| Disclosure | 373, 636, 697, 960 | 1333/2 | 0 | 29/2 | 139/4 |

The first observation records the row endpoint correctly three times
in four. The second reveals the column endpoint. Conditional on the
state, the observations are independent. The [sequential calculation](sequential-information.md)
charges 8 units at the start, another 16 one period later if sampling
continues, and discounts at 5% per period. Both actions pay after two
periods. The charges are abstract utility units. Nothing is costed
in dollars.

For the first game the adaptive policy continues only after a low
first observation. Its gross gain is 60 and its net present gain is
5704/147. Buying both observations unconditionally gives 15352/441
net. For the second game the optimal choice is to stop immediately.
The separate worst-case regret calculation favours agreement in both
boxes. It uses no probabilities.

## Paired welfare check

Also compare each corner with the pair (4, 4), with equal weights.
For positive scores x and y the Atkinson equivalent at inequality
aversion 1 is the geometric mean. For Kolm aversion 1/2 the equivalent
is minus twice the natural logarithm of the mean of exp(−x/2) and
exp(−y/2). Both functions increase with each argument. The lowest
and highest corners therefore enclose each welfare measure. The
function names in the provider refer to health. The actual inputs
here are invented utility scores. No clinical outcome is modelled.

The [pinned Voiage definition](https://github.com/edithatogo/voiage/blob/e69341fa6e38c41a9f7fa4b8ea094c699041c24d/voiage/methods/dcea.py#L110-L126)
uses the change in the mean for efficiency. For equity, subtract that
mean change from the change in the welfare measure. A gain in the mean
with an equity loss is `efficiency_tradeoff`. A loss in the mean with
an equity gain is `equity_tradeoff`. Two losses give `lose_lose` and
two gains give `win_win`. A change of at most 10⁻¹² in magnitude on
either dimension gives `neutral`. In particular (8, 8) improves the
mean while keeping inequality at zero. The [worker's subtractions](https://github.com/edithatogo/voiage/blob/e69341fa6e38c41a9f7fa4b8ea094c699041c24d/voiage/methods/dcea.py#L275-L279)
use the same double-precision values carried by the exchange. Require
exact equality when repeating these operations, including the difference
between the two reported changes. Individually small discrepancies
can add up to a change outside the tie region. Compare the independent
formulas to the reported differences with absolute errors below 10⁻¹².
Both calculations must give the provider's classification.

The [tests](../tests/test_track23_credal_information.py) reconstruct both
boxes from explicit limits, verify the five possible study purchase
rules by repeating each state four times and check both welfare formulas
at every corner. Rebuild each study from its verified enclosure before
comparing reports. Check both means and inequality indices, refuse
Boolean parameters and test every other recognised label for each
quadrant. The tests reject changes to the game, reference, holds,
gross values, branch counts or welfare reports. These checks use
constructed replies. A live provider comparison needs its own evidence.

Use Python 3.15.1 and `make verify VERIFY_PROFILES=continuation` as
described in the [verification guide](verification.md). Withdraw the
comparison, tests, plan entry and verification bindings together.
No actual game, joint distribution, intervention, empirical effect,
CARE decision or policy recommendation is established.
