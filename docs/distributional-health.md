# Study 07 paired health comparisons

The
[protocol](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-07.md)
asks whether a gain in total health can accompany a loss in its distribution.
This exercise tests that calculation on invented health units. There is no
utility mapping, treatment effect, accepted displacement cost or investment
threshold. The Track 11 causal and economic decisions remain `not_estimable`.

## A worked comparison

Four cells cross two invented context labels with two remoteness labels. Each
partition describes the same 100 people. Results for the two partitions cannot
be added together. Each draw has the same weight. A protected or suppressed cell
withholds both partitions and every overlapping total. Positive baseline and
intervention health are required at cell level and after grouping.

At the beginning of 2026 the example uses 40 clinic hours at AUD 500 and a
single AUD 25,000 installation. Dapane values the two resources once. The
Commonwealth and state cash views of AUD 8,000 and 12,000 stay separate. All
flows occur at time zero in the same real price basis. There is no multi-year
discount assumption.

In draw 0 the context groups have populations 60 and 40 and gross changes of
−0.4 and 4.4 units. The synthetic monetary calculation gives AUD 15,000 from
four gross units at AUD 15,000 each less AUD 45,000 of resources. It does not
also deduct displaced health.

For the distributional calculation, the clinic hours alone displace two health
units at the invented cost of AUD 10,000 per unit. With 80% of displacement
assigned to the first group, the net changes are −2 and 4. Mean health increases
from 0.56 to 0.58 while the first group loses health. The population sensitivity
replaces 80% with 60%. Neither allocation represents an estimate.

## Verification

1. Construct both partitions from the same cells and the same four draws. Check
   that population-weighted changes conserve gross gains less displacement.
   Compare once with assigned shares and once with shares proportional to
   population.
2. For each pair of arms, compare Voiage's equally distributed equivalent health
   with the arithmetic, geometric and harmonic means at aversion 0, 1 and 2. Use
   exact rational totals and 50-digit decimal arithmetic. Check the Atkinson
   indices and paired mean, welfare and equity changes to within `1e-12`. The
   Kolm measures are outside this comparison.
3. Retain the losing groups and direction of the paired difference in each draw.
   Average the four paired differences at each aversion. A reversal requires
   strictly opposite directions relative to aversion zero. A magnitude of
   `1e-12` or less is a tie. Only the assigned context comparison reverses in
   the average, at aversion 2. This is a property of the example.
4. Replay the entire grid twice. Bind the receipt to both provider revisions,
   the local Dapane executable, the committed consumer sources and the protocol.
   The hosted discount job saves the synthetic receipt and exit log.

The [fourteen tests](../tests/test_track23_distribution.py) include all 24 input
orders and 192 protected or suppressed variants. The
[comparison](../tests/verify_track23_distribution.py) checks its 48 requests
against the fixed grid digest. It requires refusal of 1,120 changed replies in
each run. In 144 cases one of three differences changes by one floating-point
step. Each difference must reproduce the exact subtraction of the reported arm
values. Another 16 cases exchange results from two draws with identical mean
increments while retaining the original request identities. Separate a refusal
caused by an altered identity from a disagreement on paired health.

Use the project's isolated Python 3.15.1 with the locked schema and Arrow wheels
and the reviewed
[provider checkouts](../.github/workflows/track20-dapane-discount-receiving.yml).
Set `DHE_DAPANE_ROOT`, `DHE_DAPANE_BINARY_SHA256` and `DHE_VOIAGE_ROOT` from
those builds.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track23_distribution.py
.venv/bin/python -I -B tests/verify_track23_distribution.py --offline
```

The driver accepts no input files. It does not read an area index or infer any
household characteristic. Empirical QALY gains, ICERs, CARE clearance and
publication remain withheld.
