# When does Study 06 have enough support?

[The fixed example](../frontier/shutdown_frame.py) exercises the
[Study 06 comparison](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-06.md)
for [Track 23 PR 2](../conductor/tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md). It describes
invented billing counts in Australia. A higher dependence area has a
larger share of residents whose only supported service was 3G. Both groups
contain areas with service losses. A difference between the two groups
cannot tell us what would have happened without closure.

## Before looking at outcomes

Treat the 68 invented areas as ordinary ASGS 2021 SA3s with a common
definition of service, device type and eligible networks. Assume the
origin classifications and baseline populations refer to 31 August 2023.
The exercise starts with counts by support category. It cannot infer
service from spectrum assignments or measure dependence from a map.

The first 64 areas have fully resolved shares from 0/80 through 63/80.
Two more yield intervals. Add all unresolved residents only to the
upper numerator, keeping the full population in both denominators.
The two intervals are [1/4, 1/2] and [0, 1]. The `partial_id_bound`
label applies to residential dependence. It describes uncertainty about
the baseline population share. Report the zero population
and the missing population separately. None of these four areas enters
either quartile.

Use unweighted type 7 interpolation across the 64 ordered complete values.
The zero-based positions 15.75 and 47.25 give 63/320 and 189/320.
Use the frozen values for the ten-area regional run. Before reading
any monthly counts, check both cuts and the assignments against the
national frame.
Include ties at the thresholds, withhold on coincident thresholds and
keep the continuous bounds. Run no classification on observed records.
The two fixed input hashes cover the design and the monthly panel.

## How support changes

Use video and phone separately. Assume one fixed item definition and
residence geography throughout. Keep only areas with a complete count and
positive midpoint population on the 15th of each month from September to
November 2023 and November to December 2024. Require first anticipation
after November 2023 and completion before November 2024. The excluded
interval contains no comparison months. A zero count contributes a rate
of zero. A suppressed or absent count removes the area for that outcome.
For each comparison report one exclusion per area, checking group,
neighbourhood, timing and monthly support in that order.

Fix connected components of shared assignment or failure before looking
at outcomes. Retain paths through excluded areas but count components
only if some extreme areas remain. A mixed component counts once overall
and towards neither five-component floor. The overall minimum is 20.
For each neighbour definition independently remove low areas adjacent
to a baseline high area, then repeat the checks without moving the cuts.

| Invented national comparison | Low only | High only | Mixed | Total | Difference available |
| --- | ---: | ---: | ---: | ---: | --- |
| Video, original | 10 | 11 | 1 | 22 | Yes |
| Video, exclude shared boundaries | 8 | 11 | 1 | 20 | Yes |
| Video, exclude overlapping coverage | 7 | 11 | 1 | 19 | No |
| Phone, original | 10 | 10 | 1 | 21 | Yes |
| Phone, exclude shared boundaries | 8 | 10 | 1 | 19 | No |
| Phone, exclude overlapping coverage | 7 | 10 | 1 | 18 | No |

All regional comparisons are withheld. For each supported comparison use
1,000 times monthly attendances divided by that month's residents. In
each area subtract the mean of three earlier rates from the mean of two
later rates. Subtract the low-group mean change from the high-group mean
change with equal weight for every area within its group.

The [continuation checks](../tests/test_study06.py) compare 795
quartile calculations with inclusive interpolation and 504 constructed
graphs with a separate depth-first traversal. They check all twelve
support decisions with rational arithmetic and alter each of the
2,176 input fields in turn. Require every change to be refused.
Use Python 3.15.1 and `make verify VERIFY_PROFILES=continuation`.
To withdraw, revert the example, its tests, the plan, this page and its
verification bindings together. Preserve the separate
[dose simulation](shutdown-dose.md). The five-month contrast cannot
address seasonality or establish service dates, item comparability,
absence of shocks, identification, CARE approval or permission to
publish. Both Track 11 decisions remain `not_estimable`.
