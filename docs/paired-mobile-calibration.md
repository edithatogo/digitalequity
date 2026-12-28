# Synthetic indoor and outdoor comparisons

The [mobile exercise](../frontier/calibration_mobile.py) asks whether the
outdoor result predicts the indoor result in an invented set of visits.
The [protocol command](calibration-protocol.md) is unchanged. It leaves
the empirical fit, accuracy, population prevalence and clinical
interpretation unavailable.
The exercise has no file inputs and uses the existing pair checks.

## Define the comparison before scoring

Use the three [Track 05 examples](indoor-validation-report.md#scientific-limits-and-future-empirical-validation).
Count a success only when the transfer and direct probe in the same
episode meet both limits. Include equality and compare the integer
counters before rounding.

| Tier reached | Minimum upload | Maximum round trip |
| --- | ---: | ---: |
| 1 | 3 Mbps | 150 ms |
| 2 | 5 Mbps | 100 ms |
| 3 | 10 Mbps | 50 ms |

The tier is the number of limits met jointly. Tier zero meets none.
The four outdoor tiers are equally frequent within each block.
Two fictional strata, A and B, each have three blocks in January 2024
and three different blocks in February. A block has one site and one
instrument. Allocate all visits from that block to the same cluster.
The three clusters per stratum have two, four and six visits at each
outdoor tier. Alternate position order on successive visits. The
two starts in a pair are ten seconds apart and use the same endpoint,
host, operator and technology. Each two-second episode has its own
upload and round trip.

For each outdoor tier, estimate three probabilities of reaching the
indoor thresholds. Within each stratum, find the proportion reaching
each threshold in each January cluster. Average the proportions with
equal cluster weights. At outdoor tier 1 in A, for example, the first
threshold gets `(1/2 + 2/4 + 2/6) / 3 = 4/9`. Pooling the visits
would give `5/12` and would give the busiest device more influence.
Require a match with the separate training calculation before
constructing a February pair. Keep the thresholds fixed.

The baseline predicts the outdoor tier with certainty indoors.
For every February pair, subtract the predicted probability at
each threshold from the observed indoor indicator. Keep the mean
signed residual and the mean squared error (Brier score) separately.
Average visits within each cluster and clusters within each stratum.
The normalised ranked probability score averages the three Brier
scores. Give each stratum half the weight in the overall score.
Report the change from the baseline. A negative change means lower
error. Repeat after leaving out each of the twelve clusters in turn.
A training omission requires refitting on the other January clusters
in that stratum. A validation omission leaves the predictions fixed.

Require lower error at **every** threshold in both strata in the
full comparison and all twelve omissions to count a consistent
improvement in this exercise. The omissions measure sensitivity.
They provide no empirical confidence limits.

## Independent reference values

A separate calculation reads the four digit strings for each block.
Each string gives the indoor results for one outdoor tier in visit
order. Count indoor successes at a threshold. For `c` successes in
`n` visits and a forecast `p`, the squared errors sum to
`c (1 − p)² + (n − c) p²`. Use these counts directly for all seven
training forecasts and thirteen comparisons. Probabilities are
multiples of 1/72. For a stratum with `K` clusters, scale each
forecast and indicator by 72. Weight each sum of squared errors
for one cluster and one tier by `288/(4 K n)`.
Divide the weighted sum of scaled squared errors by `288 × 72²`.

| Full comparison | Change in ranked score |
| --- | ---: |
| A | −2299/15552 |
| B | 55/3888 |
| Both strata | −77/1152 |

All thirteen overall scores improve, yet B gets worse every time.
Of 78 comparisons by stratum and threshold, 51 improve and 27 worsen.
The consistency requirement fails. A lower average error would hide
this difference.

The [tests](../tests/test_calibration_mobile.py) compare both
training and comparison digests using exact fractions as strings, JSON keys in
sorted order, compact separators and no final newline. Run
`make verify VERIFY_PROFILES=continuation` with the pinned runtime.
To withdraw this comparison remove the exercise, tests, verification
entry and new bindings together. Keep the original protocol and all
measurement holds.
