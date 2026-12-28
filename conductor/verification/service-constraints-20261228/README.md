# What survives aggregation?

Two checks on invented data show what goes missing when separate
measurements are combined. The first needs each feeder's annual
constraint. The second needs each stratum's results. Neither
calculation uses observed outages or mobile service records.

The [machine record](checks.json) binds each source tree to its
signed merge, tested checkout, three independent reviewer
dispositions, software profiles, published archives and independent
controls. The totals below refer to each merged change, excluding
skipped jobs.

- [#310](https://github.com/edithatogo/digitalequity/pull/310)
  merged at
  [`793a1a940f`](https://github.com/edithatogo/digitalequity/commit/793a1a940fc4a4ba2557223d15fb929ecc3746ea).
  All 17 active checks passed, including 11 required checks.
  - [27 contract checks](https://github.com/edithatogo/digitalequity/actions/runs/52203421830/job/161430251199)
  - [93 continuation checks](https://github.com/edithatogo/digitalequity/actions/runs/52203422187/job/161430252802)
  - [7 estimator checks](https://github.com/edithatogo/digitalequity/actions/runs/52203421822/job/161430251163)
- [#311](https://github.com/edithatogo/digitalequity/pull/311)
  merged at
  [`f25c2b338c`](https://github.com/edithatogo/digitalequity/commit/f25c2b338c1e79b4536b8474d14edd0a4e2adfc6).
  All 19 active checks passed, including 11 required checks.
  - [27 contract checks](https://github.com/edithatogo/digitalequity/actions/runs/52204545056/job/161433887034)
  - [94 continuation checks](https://github.com/edithatogo/digitalequity/actions/runs/52204545327/job/161433889377)
  - [7 estimator checks](https://github.com/edithatogo/digitalequity/actions/runs/52204545007/job/161433886887)

## Power interruptions

The [bounds](../../../docs/feeder-reliability.md#how-many-minutes-could-fall-inside-a-window)
use the [annual arithmetic](../source-and-table-checks-20261228/README.md)
before any pooling. In the two-customer example they give two to
three customer-minutes during the window. Summing the annual data
first loses information and permits zero to four.

The test works with binary timelines, counting possible interruptions
from the runs of lost service. The independent calculation steps through
each minute. It can start a new interruption, continue an existing one
or leave the customer connected. Combine the attainable duration, count
and in-window loss triples across customers. Take both extremes for
each annual pair and check the sorted digest in the guide.

| Exact short histories | Count |
| --- | ---: |
| Feasible combinations of window, frame and annual totals | 38,976 |
| Minimum and maximum agree | 7,096 |
| Minimum exceeds the duration-only minimum | 4,250 |
| Maximum falls below the duration-only maximum | 2,520 |

For this comparison, duration alone can use any of the customers for
every minute. At most one loss per customer per minute is counted.
The two improvements can overlap. Under forward rounding in five larger
frames, 5,847 combinations of windows, frames and totals give 1,968
different groups of rounded labels. Of those, 1,496 admit multiple
annual pairs. None supplies an observed time of loss or a network link.

## Mobile visits

The [joint comparisons](../../../docs/paired-mobile-calibration.md)
include 96 training and 96 validation visits. Each visit has an indoor
episode and an outdoor episode. Half start indoors. Six blocks in
each period have different sites and instruments from the other
period. Labels alone cannot prove independence.

The independent calculation uses counts from the fixed tier strings.
It checked seven training fits before comparing the full set and
all twelve single-cluster omissions. The episode-level calculation
keeps the upload and round trip together. Neither uses the separate
marginal success frequencies to estimate a joint success rate.

The overall change in ranked score was −77/1152. Changes in A and B
were −2299/15552 and 55/3888 respectively. Lower scores are better.
The opposing signs persisted in all twelve omissions. Of the 78
threshold comparisons, 51 improved and 27 worsened. **The consistent
improvement criterion failed.** The tests require that result.
No field calibration, population prevalence, clinical suitability,
CARE review or release is established.

Both checks use the existing continuation profile. Hosted archive
verification used job logs and published metadata. The ZIPs were
not unpacked locally. Keep the earlier annual and protocol checks
if this entry is withdrawn.
