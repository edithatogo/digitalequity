# Conductor reconciliation on 29 December 2026 UTC

**Track 15 has received the native milestone. Operational acceptance stays
on hold.** This [record](./record.json) covers the three changes after
[#330](https://github.com/edithatogo/digitalequity/pull/330) through
[main at #333](https://github.com/edithatogo/digitalequity/tree/886bbd0ab385da01d9c4ed2db2eb8cf5f118c509).
The [work register](../../stacked-prs.md) still has 75 completed slices
and 23 open. The [current position](../../index.md) lists each open decision.

## Track 15 decisions

The [dependency graph](../../dependencies.json) now agrees with the
[architecture plan](../../architecture-plan.json) on all six milestones,
including the second milestone as a prerequisite of the fourth. The
[controller manifest](../../work-packages.json) records the existing
PR-6 decision as received. It links the earlier catalogue reception, the
[two native executions and acceptance decision](../native-reception-20261226/README.md).
This covers the seven synthetic Linux families on the qualified revisions.
It grants no additional platform qualification. PR-5 remains held and the
[controller](../../cycle.json) remains disabled.

All three pull requests below received eleven passing required checks
before merge. Each head had 17 passing and 12 skipped checks in total.
Each signed merge has the same tree as its reviewed head. Separate
software checks passed 138 of 138 at both #330 and #333.

| Change | Evidence | Decision |
| --- | --- | --- |
| [#331](https://github.com/edithatogo/digitalequity/pull/331) | Four licence declarations added to the project policy | Owner decision received. Preserve applicable notices and distribution terms. |
| [#332](https://github.com/edithatogo/digitalequity/pull/332) | [Producer adoption](../maintenance-20261228/privacy-track15-source-adoption.json) across 28 pins in five files | Manual standards run passed. Keep the earlier failures and cancelled runs. |
| [#333](https://github.com/edithatogo/digitalequity/pull/333) | [Candidate workflow](../../../docs/verification.md#owner-maintenance-candidates) | A README heading patch passed validation. Branch and pull request publication were skipped. |

### Licences and historical findings

The [policy](../../../deny.toml) applies across the dependency graph.
The comparison used Cargo 1.100.1 and cargo-deny 0.22.2 with the lockfile.
It tested all 16 subsets of the four additions for each of three feature
selections. All default selections passed, with one unused-licence warning
in the eight containing `BSD-3-Clause`. Only the full set passed with
`tabular` or all features. The previous policy failed on five packages.
`zstd-sys` needed both BSD declarations. The PR checks skipped dependency
policy, which ran in the later manual workflow.

The [earlier diagnostic](../maintenance-diagnostic-20261228/README.md)
identified four checksum findings. Upstream
[review #722](https://github.com/edithatogo/repository-standards/pull/722)
added four identities to the registry, from 408 to 412. The received
producer is `28404ad0`. This decision covers those exact identities only.
It leaves the earlier #173 checks and failed
[manual run](https://github.com/edithatogo/digitalequity/actions/runs/52244484769)
unchanged.

### What the manual runs established

- [Standards on #332](https://github.com/edithatogo/digitalequity/actions/runs/52285254276)
  passed 16 jobs including privacy, dependency policy, health and evidence.
  Codecov and dependency review were expected skips in the profile.
  The controller job was also skipped. The earlier
  [push](https://github.com/edithatogo/digitalequity/actions/runs/52282732449)
  and [dispatch](https://github.com/edithatogo/digitalequity/actions/runs/52282778355)
  were cancelled. Keep their evidence failures.
- [Maintenance candidate on #333](https://github.com/edithatogo/digitalequity/actions/runs/52310806671)
  passed two jobs and skipped three. The candidate and diagnostic
  archives bind the patch and its before and after checks. The job
  results demonstrate a preview. They do not establish the dispatch
  input values or exercise either publication job.
- [Ruleset 30015852](https://github.com/edithatogo/digitalequity/rules/30015852)
  was active with eleven required checks and an empty bypass list at
  readback. This resolves the discrepancy seen in the
  [earlier inspection](../operational-readback-20261228/README.md).
  The original Monday runs on 28 December in Brisbane still show maintenance
  passing, standards failing and the observer reporting a hold.
  Review both original schedules on the adopted editions at the next
  weekly window on 4 January 2027. Community policy and controller
  commissioning require separate decisions.

## Replays retained from #330

The software replay used CPython 3.15.1 and Rust 1.101.0. The wheel
check covered 36 locked distributions and 8,634 installed file records.
Local inventories remain outside Git. The 21 synthetic provider replays
bound 250 source references, some repeated. Voiage EVPPI has separate
hosted evidence. No consumer pin changed.

[Hosted #324](https://github.com/edithatogo/digitalequity/actions/runs/52220107712)
and local #324 and #326 each covered 26 steps, 139 files and 23 bindings.
Only the two local runs supplied tables for comparison.

The local comparison matched 10,735 synthetic rows across 451 Parquet
files, including 8,015 rows in 427 declared outputs. It preserved
multiplicity and exact numeric values. The other 24 files comprised
15 connectivity fixtures with 47 rows and nine indoor map files with
2,673 rows, including negative test copies. None of these observations
extends native qualification to a different binary or to macOS or Windows.

## Track 20 provider comparison

[Populate #22](https://github.com/edithatogo/populate/pull/22) received the
binary64 largest-remainder allocator and Python binding. Its merged tree
matches `a4b4a297`. The separate exact-rational proposal is outside this
merge. A locked, offline build at `36e7d6f0` passed 19 core tests.

For the synthetic replay, take the Cartesian product of the three lists
in `allocate.synthetic_replay.factors` in order, last index fastest.
Multiply each triple and divide by the sum of the 48 products. For each
listed total, multiply by these exact shares. Take the floor of each
weight, then assign the remaining units by descending exact remainder
and ascending index. Pass the weights rounded to binary64 as a JSON
array to `integerize_largest_remainder_json`. All 240 counts matched.
The reference hash covers the compact JSON array of `[total, counts]`
pairs in the listed order, encoded as UTF-8 without a final newline.

A separate one-unit control distinguishes the policies. Weights of
`1/2 − 1/10^18` and `1/2 + 1/10^18` give exact counts `[0, 1]`.
Both round to `0.5` and the binding returns `[1, 0]`. Keep the existing
consumer pins and local references. Stage A still needs exchange and
parity evidence, including shared outcome bounds. No mirror retires.

## Tracks 21 and 22 source checks

| Evidence | Completed jobs | Passed | Failed |
| --- | ---: | ---: | ---: |
| [First jobs and four further attempts](../source-check-index-20261228/README.md) | 68 | 11 | 57 |
| [Sequential preflights](../source-preflights-20261228/README.md) | 11 | 0 | 11 |
| [Further SA2 check on #332](https://github.com/edithatogo/digitalequity/actions/runs/52282783371/job/161686900963) | 1 | 0 | 1 |
| Total | 80 | 11 | 69 |

Two concurrent runs were cancelled without jobs and are excluded.
The latest SA2 IRSD check received HTTP 503 on the terms request.
It stopped before the workbook request and uploaded zero bytes to the
Hub. GitHub Actions retained a 619-byte diagnostic archive.
A passing document or diagnostic check conveys no source rights.
The original public inputs and matching terms still govern each replay.

## Tracks 23 and 25 research limits

The [conditional sensitivity comparison](../../../docs/conditional-sensitivity.md)
found that checking only integer ticks overstates containment in six
of 216 synthetic designs. Preserve the four separate boundary controls
and the [service timing checks](../track23-timing-20261228/README.md).
The [offline atlas](../atlas-execution-20261226/README.md) also uses
invented features. These checks supply no estimate of a clinical effect.

The [first study](../../tracks/track_25_research_execution_and_manuscripts_20261223/plan.md)
still needs the original health archives and terms, denominator checks,
suppression review and regional then national replay. Internal
feasibility work does not complete the snapshot or the manuscript.
Disclosure, CARE, scientific acceptance and publication authority stay
separate. No research release is authorised here.
