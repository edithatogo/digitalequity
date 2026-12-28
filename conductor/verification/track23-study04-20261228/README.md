# Synthetic Study 04 verification

[Study 04](../../tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-04.md)
asks whether a change in slope improves prediction in a jurisdiction and
year excluded from training. The following checks use invented area
numbers and outcomes. There is no eligible longitudinal SA3 Access
series. Track 23 PR 1 and Track 20 PR 3 both remain active.

[The record](checks.json) binds each comparison to its signed merge, the
tested tree, changed software, three independent reviews and hosted
evidence. The first three counts are checks inside the named profiles.
The last two count GitHub checks before merge. Successful checks
include the required checks. Skips are excluded.

| PR | Signed merge | Contracts | Continuation | Estimator | Required | Passed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#280](https://github.com/edithatogo/digitalequity/pull/280) | [`aec2b07815ec`](https://github.com/edithatogo/digitalequity/commit/aec2b07815ecf8e88673c87d885b5f13f5e18c16) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52140768775/job/161228946093) | [88](https://github.com/edithatogo/digitalequity/actions/runs/52140769294/job/161228948502) | [5](https://github.com/edithatogo/digitalequity/actions/runs/52140768845/job/161228946561) | 11 | 19 |
| [#281](https://github.com/edithatogo/digitalequity/pull/281) | [`131bb09ae87d`](https://github.com/edithatogo/digitalequity/commit/131bb09ae87d5edac54eab70f3394ec6bcf70388) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52141615912/job/161231708117) | [88](https://github.com/edithatogo/digitalequity/actions/runs/52141616348/job/161231707943) | [6](https://github.com/edithatogo/digitalequity/actions/runs/52141615955/job/161231706159) | 11 | 19 |
| [#282](https://github.com/edithatogo/digitalequity/pull/282) | [`08836e2256a9`](https://github.com/edithatogo/digitalequity/commit/08836e2256a981ef91e90acbeeb8d8edf6d3c725) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52142586892/job/161234762833) | [88](https://github.com/edithatogo/digitalequity/actions/runs/52142587284/job/161234765055) | [6](https://github.com/edithatogo/digitalequity/actions/runs/52142586851/job/161234762586) | 11 | 28 |

## What was checked

* [Training](../../../docs/grouped-hinges.md) used exact rational
  least squares. On 24 invented panels, a singular value decomposition
  checked all 6,624 attempted specifications. Of those, 3,164 were
  ineligible. The comparison retained 494 pooled validation scores
  and checked all 24 choices. Independent QR calculations matched
  the counts. Excluding 68 validation rows outside their training
  ranges kept those rows from contributing to selection.
* [Held-out predictions](../../../docs/outer-holdouts.md) tested the
  same observations for both models. Across eight panels, 430
  complete areas contributed 1,720 paired predictions in 47 outer
  fits. The comparison tracked 38 exclusions, 550 summaries and 63
  extrapolations. A missing primary test group withheld one national
  comparison. This exercise checks the rule for reporting a result.
  It provides no evidence of a threshold in real data.
* The [prediction exchange](../../../docs/mars-prediction.md#grouped-study-04-predictions)
  used the
  [isolated provider job](https://github.com/edithatogo/digitalequity/actions/runs/52142586873/job/161234763201)
  with 45 consumer tests
  and 88 compiled prediction calls. Eight of the calls belong to
  earlier checks. Each of 80 eligible grouped models evaluated the
  same 201 points. The largest reported absolute discrepancy across
  the 16,080 predictions and their comparisons was `2.68904614827e-13`
  against a limit of `1e-9`. The integer reference matched the
  original exact consumer models and predictions. Re-export turns
  missing per-term search scores into numeric zeros. The consumer
  retains its original nulls. The provider did not train these models.

## Limits and replay

Follow the [verification guide](../../../docs/verification.md) for
the software profiles and the separate pinned provider instructions.
GitHub Actions supplied the run logs and archive metadata. The
consumer verified a byte-identical provider comparison receipt.
Process exhaustion in the local workspace prevented an independent
local extraction of these archives. Receipt digests refer to the
specified jobs and commits.

Require compatible releases, matched geography, period, population
and outcome definitions, and the applicable scientific, rights,
disclosure and CARE decisions before any empirical work. No
individual risk, causal effect, policy recommendation, release or
mirror retirement is approved.
