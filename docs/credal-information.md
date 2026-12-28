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

First and Both give the gross gains from the first observation and both
observations. Perfect gives the gross gain from perfect information.

| Game | Agreement (4 states) | Current value | First | Both | Perfect |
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
gross values, branch counts or welfare reports. The continuation checks use
constructed replies. The comparison below requires the pinned builds.

## Verified exchanges

Both routes carry held Gold scenarios. For gross information the
[consumer](../frontier/sequential_exchange.py) sends the two binary
designs as a single Arrow IPC batch with one row per state. Its nine
integer columns identify the study and state, prior mass, utilities
under both actions and two pairs of signal weights. The [manifest](../frontier/sequential-exchange.schema.json)
binds the locked provider, direction, row count and stream identity.
A line feed separates it from the stream.

The [Rust runner](../frontier/voiage_sequential.rs) checks the full
reviewed stream and header before reading either study. It returns
one row per prefix with the study and stage indices, branch count
and three exact rational values in text. Check each row against the
independent calculation. Change each of the 18 utility
fields separately in a valid stream with an updated identity. The
consumer must read the changed field and reject the result against
its independent arithmetic. Costs and timing stay with the consumer.

For distributional comparisons use the [isolated Voiage worker](voiage-runtime.md#what-crosses-the-process-boundary)
and check each of the eight paired results against its own request.
The provider installation, checkout and lock are checked separately.
Neither method can establish probabilities for the payoff corners
or the economic value of an intervention.

The [transport tests](../tests/test_track23_sequential_exchange.py)
need the locked Arrow and JSON Schema wheels in the
[Paignia job](../.github/workflows/track20-dapane-discount-receiving.yml).
Run them in the consumer with Python 3.15.1. The provider's Python
installation stays separate at 3.15.2. For the Rust comparison use
1.100.1, fetch both locked dependency sets before offline execution
and keep the provider checkouts at the recorded revisions. Use the
same job to run the complete comparison twice. The receipt covers
the linked provider outputs, source identities, independent rational
checks and refusal counts. Retain the original comparison logs.

Revert the runner, schema, consumer, job, tests and current bindings
together to withdraw the exchange. Keep the earlier software examples
and their explicit tests.

Use Python 3.15.1 and `make verify VERIFY_PROFILES=continuation` as
described in the [verification guide](verification.md). Withdraw the
comparison, tests, plan entry and verification bindings together.
No actual game, joint distribution, intervention, empirical effect,
CARE decision or policy recommendation is established.

## Timing the hypothetical studies

[Check the choice to stop](../tests/verify_track23_timing.py) after the
paired game comparison. The following calculation applies only to the
two fixed examples above. Require the exact 17,105-byte output. Bind the
provider evidence, both games and scientific holds to the accepted value
digest. Recheck the consuming revision and all 23 source bindings against
the checkout. Reject a one-bit alteration at every byte position. Retain the
output and the
execution log even if the timing comparison fails.

At either first observation a policy can choose one of two actions
or take another observation and specify one of four possible response
rules. This gives 36 policies that sample first and two that stop
immediately. Enumerate all 38 in each game. Evaluate every path forward
under the four equal prior masses. The first observation identifies the
correct pair three quarters of the time. The second reveals
the parity of the state number, starting at zero. No random draw is
needed.

Use [Dapane](dapane-runtime.md) to price each distinct charge stream
and the value of one unit paid at the start of year three. Use a 5%
test rate. The first study requires eight units today. Each of its two
outcomes has probability one half. A second study takes 16 more units
a year later, so the expected second charge is zero, eight or 16.
Compare the three fixed prefixes with the gross Voiage results. Check
that the adaptive rule attains the highest net score over all 38
possibilities. Perform every comparison with exact fractions and
repeat the five native valuations. No dollar, health or service
interpretation follows.

With the pinned Dapane environment active and the earlier comparison
in `$evidence`, use a fresh destination.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track23_timing.py
bash tests/interop/record_parity.sh \
    "$evidence/track20-study-timing.json" stdout \
  .venv/bin/python -I -B tests/verify_track23_timing.py \
  --linked "$evidence/track20-linked.json"
```

To withdraw this comparison remove only the additional timing reader,
tests, job steps and active bindings. Retain the earlier controls.
