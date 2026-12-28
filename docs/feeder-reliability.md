# What annual feeder indices can tell us

A single customer on a four-customer feeder loses power for an hour.
The interruption could begin at noon on 11 November 2023 or at noon on
13 December. In either history the annual System Average Interruption
Duration Index (SAIDI) is 15.00 minutes per customer. The System Average
Interruption Frequency Index (SAIFI) is 0.25 interruptions per customer.
The [fixed six days in December](../conductor/verification/track-12-20261219/power/protocol.json)
contain zero customer-minutes in the first history and 60 in the second.
Even exact annual totals leave the event window unresolved.

## Assumptions for the example

The [calculator](../frontier/feeder_reliability.py) uses invented values
and one reporting rule. The year starts on 1 July 2023 and runs up to
1 July 2024, exclusive. Customers stay on a single feeder throughout
the year. The declared frame lists every feeder and its fixed customer
count. All interruptions fall entirely within the year, count once
per affected customer and last a positive whole number of minutes.
No exclusions or overlapping outages for a customer are included.
No minimum recovery interval is assumed. The indices are rounded
half up to two decimal places.

These are assumptions for testing the arithmetic. No claim is made
that any operator uses this convention. A list of distinct feeder
names cannot prove that customer populations are disjoint.

## Recover compatible totals before pooling

Let `n` denote the customer count. Write the displayed number in
hundredths as the integer `k`. A nonnegative integer total `t`
gives that display exactly when

```text
(2k - 1)n <= 200t < (2k + 1)n.
```

Apply this test separately to customer-minutes `M` and interruptions
`I`. Then require `I <= M <= L * I` and `M <= L * n`, where `L` is
527,040 minutes in this leap year. In particular a printed frequency
of zero can coexist with a positive duration.

Start with the two integer intervals. Cap the upper duration by both
the total available minutes and the longest time possible at the
upper frequency. Raise the lower interruption count to cover the
minimum duration. Each interruption must contribute at least one
minute, which can raise the duration minimum and lower the frequency
maximum. Empty intervals reject the report. Otherwise the two lower
endpoints together and the two upper endpoints together satisfy all
the inequalities. The reported ranges are coordinate bounds under
these constraints. Other combinations of endpoints can be impossible.

The example uses invented feeders.

| Test feeder | Customers | SAIDI | SAIFI | Customer-minutes | Interruptions |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 400 | 0.01 | 0.00 | 2–5 | 1 |
| B | 100 | 0.12 | 0.04 | 12 | 4 |

Independent feeder totals add to 14–17 customer-minutes and five
interruptions. Divide by 500 customers once. This gives 0.028–0.034
minutes and 0.01 interruptions per customer. The simple average
of the two duration labels, 0.065, falls outside the interval.

## When to withhold a result

The [checks](../tests/test_track22_feeder.py) compare every display
pair from 0.00 to 0.24 at 16 customer counts against forward rounding
of integer totals. A second grid checks the duration cap for periods
from one to eight minutes. Run `make verify VERIFY_PROFILES=continuation`
from the project root.

The calculator refuses mismatched definitions, extra or duplicate
feeders, invalid denominators and malformed observed values. A missing
feeder, a protection flag or any status other than observed withholds
the whole result before rate arithmetic. Keep the original reason
with the input. No partial average, suppression recovery or event
allocation is available.

The [workbook screen](archive-packet-checks.md#ergon-energy-reliability-workbook)
and the Track 12 exclusions schedule answer different questions.
Neither establishes these input assumptions. Verify the edition,
rights, customer basis, event definitions, exclusions, reporting
precision and independent workbook readback before considering
empirical use. Event timing would still require separate evidence.
No service loss, telecom interruption, calibration or publication
decision follows from this example.

## How many minutes could fall inside a window?

Consider a two-minute window in the middle of the invented year.
There are 263,519 minutes on either side. A single customer loses
263,522 minutes in one interruption. Neither outer part is long
enough to contain it, even with one extra minute. The interruption
must cover both minutes of the window. With **two** interruptions
the same annual duration permits anything from zero to two minutes.

Give another customer on a separate feeder one interruption lasting
one minute. The original one-interruption case now gives two to three
lost customer-minutes in the window across the two feeders. Pooling
the annual data before the calculation would give zero to four.
Keep the feeder that experienced each interruption.

Use `event_window_bounds` with the same feeder frame, basis and rows
as `summarise`. The keyword arguments `start` and `stop` are minute
offsets from the beginning of the year. Include the start and exclude
the stop. Leave the result unavailable when the annual inputs are
incomplete or protected. Even a single possible value under the
invented assumptions remains a hypothetical result.

### Why the limits are attainable

Use the annual integer projections for **one** feeder. Let `m` and
`M` bound lost customer-minutes, let `I` be the upper interruption
count, and set `q = min(n, I)` for the `n` customers. Write `w` for
the window length and `p ≥ s` for the lengths of the two outer parts.

The maximum is `min(M, q w)`. With at most `I` interruptions, at most
`q` customers can lose service. Fill the window for those customers
up to the available duration. Extend the intervals into the two
outer parts as needed. The annual bounds allow `M` minutes with
`I` interruptions, so there is enough room. Split lost runs into
adjacent interruptions to reach `I` if necessary. This uses the
assumption of no minimum recovery interval.

For the minimum, suppose at most `z` customer-minutes may fall in the
window, where `0 ≤ z ≤ q w`. The most that can then be lost in the
year with at most `I` interruptions is

```text
q p + s min(q, I − q + floor(z / w)) + z.
```

Each affected customer can lose up to `p` minutes on one side.
To lose service on both sides requires an extra interruption or
one interruption spanning the entire window. With `a` affected
customers the number using both sides is at most
`min(a, I − a + floor(z / w))`. Raising `a` by one up to `q` adds
`p` minutes and loses at most `s`. Thus the displayed total is
an upper bound.

To attain it, cover the longer outer part for each of the `q`
customers. Spend complete windows first, extending those same runs
through the shorter part. Spend the remaining budget on a partial
window next to the longer part. Use remaining interruptions to cover
the shorter part for other customers. This also works if an outer
part is empty, by omitting intervals of length zero.

Find the smallest integer budget with capacity at least `m` by
binary search. Trim intervals from their ends or drop whole ones to
reach exactly `m` minutes. This can only reduce the in-window loss,
and a smaller budget was impossible. Split runs to reach
`min(I, m)` interruptions. This count is at least the annual lower
count and at most the number of minutes available. The zero-loss
case needs no intervals. Finally sum the bounds across the fixed
disjoint feeders. Their timelines have no shared constraints in
this example.

### Independent checks

The [tests](../tests/test_track22_feeder.py) enumerate every binary
loss pattern and every possible interruption count within a pattern.
For periods of one to seven minutes and one to four customers, the
84 windows give 38,976 feasible combinations of time, frame and
annual totals. A separate enumeration generated histories minute
by minute, allowing a new interruption, continuing one already in
progress or restoring service. Sorting the eight integer fields
`length,start,stop,customers,minutes,interruptions,minimum,maximum`
numerically and hashing their comma-separated ASCII rows with LF
endings gave SHA-256
`ebae53f5a42ff85d326a8fc417a5c8aca0b62e4aa087141b525ee4a36198e99f`.

A second test applies forward rounding at five larger frame sizes.
The labels cover 0.00 through 0.04. All feasible labels require at
most eleven lost minutes, so at most eleven customers can contribute.
The 1,968 feasible groups include 1,496 with more than one annual
pair. Compare both endpoints over every group. To withdraw the
window calculation revert its helper, tests, plan entry and bindings
together. Retain the annual comparison and all source holds.
