# One hypothetical investment and the value of information

The [Study 03 protocol](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-03.md)
asks whether more information could change the choice to build one site.
This software exercise compares two options over one year, in constant
2026 AUD per project. No price, service or health input is an observation.
The check supplies no estimate for a place, operator or population.

## What counts as a cost

The existing trajectory has zero **incremental** cost and value. Ordinary
service, background maintenance and competing networks are identical in
both options and cancel. Building incurs one capital expense at the start
of the year and 100 extra technician hours at $200 an hour during the year.
There is no discounting. Dapane prices those two resource lines once each.
The Commonwealth covers half of capital, the state a quarter and the
operator the rest plus maintenance. These are separate cash outflows.
Their sum reconciles to the resource bill. Adding the three payments to
that bill would count the same resources twice.

At year end the site retains either zero or half its original capital
value. This is an economic credit with no end-of-year cash transfer.
For capital price C and retained fraction r, incremental net benefit is

```text
additional service bundles × health points per bundle × value per point
− $20,000 − (1 − r) × C
```

A point is an invented unit without a clinical interpretation. Vary its
value across $1,000, $17,500, $35,000, $70,000 and $350,000. Each case
uses all 32 equally likely combinations of three independent quantities.

| Quantity | Levels |
| --- | --- |
| Additional service bundles | 2, 4, 8, 10 |
| Health points per additional bundle | 1, 3 |
| Capital cost in 2026 AUD | 180,000, 300,000, 500,000, 620,000 |

Under this design expected benefit before costs is 12 times the value per
point. Subtract maintenance and divide by 1 − r to obtain the highest
capital price at which the expected net benefit is nonnegative. Prefer
the existing trajectory at equality. At $1,000 per point, even a free
site fails this test. Retain the negative threshold.

## How the checks work

Each distinct triple is a draw identifier shared by both options. The
[finite calculation](../tools/study03_thresholds.py) compares the best
expected action with the mean of the best actions in each state. Their
difference is EVPI. It must also equal the mean loss from taking the
current best action in each state. For each of uptake, health effect
and cost, compute EVPPI by choosing once per observed level, averaging
over the other two quantities. Partial values may overlap.

For example, at $35,000 per point with no terminal value the capital
threshold is $400,000. At the average capital price the two options tie.
The mean regret is $149,687.50. Uptake and effect each yield $105,000 of
partial information value. Cost yields $80,000. Their sum would exceed
perfect information value. Never use it to rank a package of studies.

The [provider comparison](../tests/verify_study03_investment.py) uses
the Dapane totals and sends Voiage one two-action matrix per case.
Divide the 32 states between two interleaved folds. Pair the inner and
outer levels of price and uptake so their means agree. Use the parity of
those two groups and the effect level to assign folds. Every state occurs
once. Both folds retain the exact conditional means for each level of
each individual quantity. Test these properties explicitly.

Compare the value of decisions made from the other fold's group means
with exact enumeration. Keep this comparison unbounded. Compare both
values with Voiage's reported cross-fitted polynomial ridge result.
Voiage bounds the reported partial value between zero and EVPI. Its
reply gives the current action and aggregate values. It does not give
the raw regression value before bounding or individual fitted choices.

**Equal values can conceal different choices.** At $70,000 per point
with zero recovery and one point per bundle, expected incremental value
is 6 × $70,000 − $20,000 − $400,000 = $0. The group rule retains the
trajectory in all 16 such states. Ridge favours building. In each
training fold the standardised effect is −1 or +1. The intercept is
$420,000 and the slope shrinks by the factor 16 / (16 + 0.000001).
The low-effect prediction is therefore $420,000 / 16,000,001, about
2.6 cents above zero. The gains in those 16 states sum to zero, so
both rules give zero EVPPI for effect. The regression test derives
these choices separately from the model formula on the balanced grid.

Reject disagreements in the current action or reported values, nonfinite
values and mismatched gates. Check the complete reply. Expect descending
partial values and alphabetical gate identifiers at ties. This
deterministic tie rule conveys no study priority.
Set the illustrative study cost and assumed capture fraction to zero.
Require zero heuristic value and net benefit, a false
`positive_heuristic_enbs` flag and a null benefit-cost ratio.
Reject added claims and missing keys. Never treat these settings as
a study design or evidence that sampling is free.

The grid is exhaustive. There is no Monte Carlo sampling error for this
finite exercise. The balanced folds test arithmetic on a known population
of states. They cannot establish predictive performance on new data.
No real uptake distribution, causal effect, project quote or costed
observation design has been admitted. EVSI and net benefit of sampling
remain unavailable.

## Reproduce and withdraw

From a clean consumer checkout use `make verify VERIFY_PROFILES=continuation`
for the [known-answer and refusal checks](../tests/test_study03_thresholds.py).
With the locked [Dapane](./dapane-runtime.md) and [Voiage](./voiage-runtime.md)
runtimes provisioned separately, the native comparison uses the same
`DHE_DAPANE_ROOT`, `DHE_DAPANE_BINARY_SHA256` and `DHE_VOIAGE_ROOT`
settings as those consumers.

```sh
test "$(.venv/bin/python --version)" = "Python 3.15.1" &&
  .venv/bin/python -I -B tests/verify_study03_investment.py --offline
```

The synthetic comparison reports hashes, hypothetical costs and the ten
decisions. Withdraw this driver, its focused suite, cost example,
receiving step and live bindings together if a comparator changes. Keep
the study protocol and earlier evidence decisions intact.
