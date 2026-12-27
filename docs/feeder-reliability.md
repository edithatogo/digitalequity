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

| Invented feeder | Customers | SAIDI | SAIFI | Customer-minutes | Interruptions |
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
