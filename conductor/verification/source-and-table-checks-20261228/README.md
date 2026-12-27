# Receiving checks for annual summaries, retained tables and source cells

The three checks below use invented values. They establish what the
software can reproduce and what it must refuse. None resolves an
unavailable Australian source. The independent preflight attempts at
the end of this note all failed.

[Machine record](checks.json) · [Track 22](../../tracks/track_22_expanded_public_australian_datasets_20261223/plan.md)
· [Track 21](../../tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md)
· [Track 25](../../tracks/track_25_research_execution_and_manuscripts_20261223/plan.md)

## Accepted software checks

Each signed receiving commit has the same tree as the reviewed head
and test merge. The record binds those revisions, the three review
IDs for each head, changed software digests and job and archive
identities. The links below point to the accepting jobs.

| Check and receiving commit | Contracts | Continuation | Estimator | Additional replay |
| --- | --- | --- | --- | --- |
| [Annual reliability #301](https://github.com/edithatogo/digitalequity/pull/301) · [`cd2551b8a`](https://github.com/edithatogo/digitalequity/commit/cd2551b8a4092e977ecf798b6972aae4c19ef1fb) | [27 passes · 161363168081](https://github.com/edithatogo/digitalequity/actions/runs/52182537599/job/161363168081) | [93 passes · 161363169098](https://github.com/edithatogo/digitalequity/actions/runs/52182537973/job/161363169098) | [7 passes · 161363167889](https://github.com/edithatogo/digitalequity/actions/runs/52182537593/job/161363167889) | 11 feeder tests in continuation |
| [Retained batch #302](https://github.com/edithatogo/digitalequity/pull/302) · [`0a0ef6f00`](https://github.com/edithatogo/digitalequity/commit/0a0ef6f00eb933b34b7d6d3bcdc47239cff41304) | [27 passes · 161376612484](https://github.com/edithatogo/digitalequity/actions/runs/52186693718/job/161376612484) | [93 passes · 161376613912](https://github.com/edithatogo/digitalequity/actions/runs/52186694158/job/161376613912) | [7 passes · 161376612805](https://github.com/edithatogo/digitalequity/actions/runs/52186693762/job/161376612805) | [23 tests · 161376612430](https://github.com/edithatogo/digitalequity/actions/runs/52186693767/job/161376612430) |
| [Study 01 cells #303](https://github.com/edithatogo/digitalequity/pull/303) · [`07deba6ba`](https://github.com/edithatogo/digitalequity/commit/07deba6ba433260d770ba7db04a95f16df0bd735) | [27 passes · 161382176213](https://github.com/edithatogo/digitalequity/actions/runs/52188423695/job/161382176213) | [93 passes · 161382178982](https://github.com/edithatogo/digitalequity/actions/runs/52188424316/job/161382178982) | [7 passes · 161382176027](https://github.com/edithatogo/digitalequity/actions/runs/52188423727/job/161382176027) | [20 tests · 161382175921](https://github.com/edithatogo/digitalequity/actions/runs/52188423677/job/161382175921) |

### What can annual averages tell us?

The [first continuation attempt](https://github.com/edithatogo/digitalequity/actions/runs/52181935398/job/161361225651)
failed the feeder case. Archive `18003464890` retains its evidence.
Two replacement assertions expected `ValueError` for locked fields.
[Python 3.15.1](https://github.com/python/cpython/blob/v3.15.1/Lib/dataclasses.py#L1810-L1812)
raises `TypeError` and identifies the field. The correction checked
both field names and the exception type. It left the arithmetic,
implementation and numerical expectations unchanged.

The [feeder example](../../../docs/feeder-reliability.md) uses a fixed
number of customers, whole customer-minutes and interruptions, and
rounding to the nearest hundredth with ties rounded up. Independent
forward enumeration checked 133,407 integer pairs against 10,000
combinations of denominator and displayed labels. Of those label
combinations, 6,455 are impossible and 3,545 admit a solution.
Among the latter, 2,354 admit different totals. An additional 13,540
short-period cases check the time constraint, with 5,200 feasible.

For the two disjoint example feeders the pooled interruption duration
is between 0.028 and 0.034 minutes per customer. Averaging the displayed
figures would give 0.065. Moving a single interruption from November
to December preserves the annual figures but can change the count in
the example Jasper window from zero to 60 customer-minutes. An annual
average cannot date an event. The operating definitions and exposure
denominators still need independent source review.

### Which retained tables belong to the same run?

The [first Silver job](https://github.com/edithatogo/digitalequity/actions/runs/52184529237/job/161369588503)
passed all 21 batch tests. Independent review found that two Linux
spellings of a directory could hide a nested input or output.
The revision resolves both roots after the existing path checks.
Two additional tests use physical Parquet files and require the
specific refusal in each direction. The [record](checks.json) keeps
the first panel's decision and the subsequent review separate.

The [retained batch check](../../../docs/track16-batch.md#verify-a-retained-batch)
replays pinned input and terms in a separate temporary directory and
compares the retained inventory, receipt and files. The full fixture
covers three adapters, 14 families, 15 tables and 54 rows. The tests
also check missing tables, extra files, changed terms, altered receipt
types and a relabelled table accompanied by a new receipt pin. Both
protected partitions stay held. This establishes synthetic replay
behaviour only. Real catalogue registration still requires the
[separate handoff](../../../docs/medallion-registration-handoff.md).

### Can a regional result be traced back to its original cell?

The [Study 01 archive check](../../../docs/study01-source-cells.md)
reads invented records through ZIP members, quoting, embedded line
breaks and the selection rules. The six-area pass selects 5,782
observations and the 340-area pass selects 292,922. The same
hospital and Medicare records end on physical lines 1,211 and 9.
The record ordinals are 605 and 4. The independently assembled
231-byte and 189-byte records match the expected hashes. A change
in line endings changes the identity even when the displayed number
is the same. The paired summaries check coverage, direct references
and all five quantiles while preserving an increment of 10⁻¹⁸.

These counts describe fixtures. Study 01 still requires complete
source editions, rights review, authorised replay and independent
scientific review.

## Separate real-source attempts

On 27 December 2026 UTC four trusted manual main runs each had a
second attempt more than 24 hours after the original job finished.
Each retry used the original commit and producer. All four stopped
at the source check. Each run has two distinct aggregate archives.

| Source group | First failed job | Second failed job | Second archive |
| --- | --- | --- | --- |
| Queensland Census | [First · 160682254986](https://github.com/edithatogo/digitalequity/actions/runs/51969925330/job/160682254986) | [Retry · 161306390833](https://github.com/edithatogo/digitalequity/actions/runs/51969925330/job/161306390833) | `17998016268` |
| Ergon reliability | [First · 160699635542](https://github.com/edithatogo/digitalequity/actions/runs/51975435641/job/160699635542) | [Retry · 161306889732](https://github.com/edithatogo/digitalequity/actions/runs/51975435641/job/161306889732) | `17998805182` |
| Carrier site years | [First · 160715548187](https://github.com/edithatogo/digitalequity/actions/runs/51980479103/job/160715548187) | [Retry · 161308336889](https://github.com/edithatogo/digitalequity/actions/runs/51980479103/job/161308336889) | `17998476330` |
| ABS geography | [First · 160589386085](https://github.com/edithatogo/digitalequity/actions/runs/51940392541/job/160589386085) | [Retry · 161309790375](https://github.com/edithatogo/digitalequity/actions/runs/51940392541/job/161309790375) | `17998800740` |

Hosted logs and artifact metadata identify both archives for each
run. The replacement attempts did not supply a new accepted input.
The retry ZIP contents were unavailable for separate local readback.
The record therefore makes no claim about a specific response code,
changed publisher location or cause of the second failures. Prior
source decisions and access limits continue to apply.

Do not infer CARE approval, empirical admission, a Track 11 estimate,
an operational allocation or publication authority from these checks.
Keep the original failures. Reopen the three software checklist entries
if a bound tree, source, test result or review decision changes.
