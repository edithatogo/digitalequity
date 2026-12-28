# Track 15 · Register and weekly results, 28 December 2026

**Operational acceptance remains on hold.** At 2026-12-28 02:30:19 UTC,
[main](https://github.com/edithatogo/digitalequity/tree/01e37dedf2b670433747f78f11373d68b2338f80)
was protected. The active
[rule set](https://github.com/edithatogo/digitalequity/rules/30015852)
named all eleven required
checks from GitHub Actions (integration 15368) and required a current
base. It still had one pull request bypass entry.
The [approved configuration](../../../.github/operational-acceptance.json)
requires an empty list. Owner reconciliation remains open.

This readback compared the declared configuration and branch protection
flag. The effective rule endpoint was unavailable. This check made no
settings changes and did not attempt a failing merge. A successful pull
request cannot prove that the bypass is absent.

## Original schedules

The times are UTC. Brisbane is ten hours ahead. These are the original
first attempts on the default branch. The first two rows report the
required schedules. The last row reports the observer. Its own job status
records whether it ran.

| Workflow | Run | Created UTC | Main | Result | Passed | Skipped | Other |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| Repository maintenance | [52185110994](https://github.com/edithatogo/digitalequity/actions/runs/52185110994) | 2026-12-27 23:02:01 | [cd2551b8a409](https://github.com/edithatogo/digitalequity/commit/cd2551b8a4092e977ecf798b6972aae4c19ef1fb) | success | 4 | 0 | 0 |
| Standards automation | [52186676091](https://github.com/edithatogo/digitalequity/actions/runs/52186676091) | 2026-12-27 23:15:10 | [cd2551b8a409](https://github.com/edithatogo/digitalequity/commit/cd2551b8a4092e977ecf798b6972aae4c19ef1fb) | failure | 12 | 3 | 4 |
| Operational observation | [52199714442](https://github.com/edithatogo/digitalequity/actions/runs/52199714442) | 2026-12-28 01:06:09 | [5bd152efefdc](https://github.com/edithatogo/digitalequity/commit/5bd152efefdc94279e085d28344e11607e3f7ea9) | success | 1 | 0 | 0 |

The observer reported **completed** collection and
**hold** acceptance. The standards schedule failed the job checks.
The machine record lists each missing or unsuccessful group.
Treat the [earlier schedules and manual runs](../operational-readback-20261226/README.md)
as separate observations. The December 20 privacy and evidence failures
remain part of that history.

### Cross-checks

For each run, compare the repository ID, workflow path and ID, event,
attempt, branch, head and job set. Check the original job groups and
permitted skips against the [operational policy](../../../.github/operational-acceptance.json).
Compare the standards evidence job's 17 recorded inputs
with the jobs it received. The following inputs did not report success.

dependency-review (skipped), privacy (failure), codecov (skipped),
universal-health (failure), dependency-policy (failure)

| Evidence | Job | Job result | Archive ID | ZIP bytes |
| --- | --- | --- | ---: | ---: |
| source-contract | [161371488035](https://github.com/edithatogo/digitalequity/actions/runs/52185110994/job/161371488035) | success | 18005259111 | 17510 |
| continuation-contracts | [161371487978](https://github.com/edithatogo/digitalequity/actions/runs/52185110994/job/161371487978) | success | 18005448067 | 74175 |
| ci-observation | [161371487765](https://github.com/edithatogo/digitalequity/actions/runs/52185110994/job/161371487765) | success | 18006970120 | 2236 |
| evidence | [161377517249](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161377517249) | failure | 18006109268 | 933 |
| observe | [161418455610](https://github.com/edithatogo/digitalequity/actions/runs/52199714442/job/161418455610) | success | 18011317632 | 26597 |

All five ZIPs matched the published byte counts and digests. The
software receipts matched all 103 listed files and the scheduled
checkout. The aggregate profile reproduced all 17 job inputs and
the failure. The CI observation authorised no writes. The observer's
own record matched both run identities and all 23 jobs. It reported
that the bypass configuration was unobservable. The separate readback
of the ruleset provides the evidence for that setting.
The [machine record](checks.json) contains all 24
jobs and the archive identities. A separate check rejected twelve
single changes, including a repeated attempt, an altered privacy result
and an archive from a different run.

At each observed commit and the readback head, all five installed files,
the policy and the observer matched the earlier
[installation](../operational-readback-20261226/binding-20261227.json)
and [readback](../operational-readback-20261226/receipt.json).
The five files contained 28 bindings to
[`44a0142a952b3829d3a6fd3a3cad492c93413879`](https://github.com/edithatogo/repository-standards/commit/44a0142a952b3829d3a6fd3a3cad492c93413879).
An installed reference alone cannot establish the result of a job.

## Why the standards schedule failed

The [aggregate job](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161377517249)
failed after receiving 17 inputs. It recorded three failed inputs and
two skipped ones. The three failed inputs require different decisions.
The aggregate is the fourth failed job.

### Shell diagnostics

The [health job](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376563615)
stopped at actionlint. It reported SC2016 at lines 306, 313, 326, 332
and 374 of [the intake workflow](https://github.com/edithatogo/digitalequity/blob/cd2551b8a4092e977ecf798b6972aae4c19ef1fb/.github/workflows/publish-hf.yml#L306).
The single quotes intentionally passed literal dollar signs to `jq`.
The five SC2155 warnings in [the provider comparison](https://github.com/edithatogo/digitalequity/blob/cd2551b8a4092e977ecf798b6972aae4c19ef1fb/.github/workflows/track20-dapane-discount-receiving.yml#L166)
at lines 166, 218, 226, 489 and 641 pointed to a separate problem.
A successful export could mask a failed binary checksum. Later checks
for Markdown, shell files, spelling and YAML have no passing result
from this job.

[PR #309](https://github.com/edithatogo/digitalequity/pull/309)
repaired both scripts in `cf1b31317f3e98c3bec3e93ea9b20a94ac4f192d`.
All eleven required checks and three reviews passed. The
[workflow tests](../../../docs/verification.md#workflow-shell-checks)
check all seven steps, compare all five original arguments and
require exit 73 on a simulated checksum failure. The provider
comparison also exercised the normal path.

| Check | Job | Result | Archive ID |
| --- | --- | ---: | ---: |
| contracts | [161424142503](https://github.com/edithatogo/digitalequity/actions/runs/52201514145/job/161424142503) | 27 | 18012168771 |
| continuation | [161424144176](https://github.com/edithatogo/digitalequity/actions/runs/52201514646/job/161424144176) | 93 | 18012692285 |
| estimator | [161424142333](https://github.com/edithatogo/digitalequity/actions/runs/52201514135/job/161424142333) | 7 | 18011389193 |
| Provider pricing | [161424142782](https://github.com/edithatogo/digitalequity/actions/runs/52201514140/job/161424142782) | passed | 18013601115 |

### Privacy review

The [full-history job](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376563711)
reported 44 Gitleaks detections. Forty had existing reviews. For the
other four, the following comparison uses only the
[public checksum file at the scheduled revision](https://github.com/edithatogo/digitalequity/blob/cd2551b8a4092e977ecf798b6972aae4c19ef1fb/conductor/verification/maintenance-repair-20261220/track15-current-source.json#L47).
Each SHA-256 matches the named source at that revision.

| Line | Source at the run head |
| ---: | --- |
| 47 | `frontier/dapane_exchange.py` |
| 48 | `frontier/feeder_reliability.py` |
| 60 | `frontier/paignia_provider.py` |
| 99 | `tests/interop/flci.schema.json` |

The redacted findings omit the historical commit IDs. A line number
can refer to different material across revisions. Keep all four
open until the producer can bind each occurrence to its original
file, commit and independently verified digest. Keep all other
detections in scope.

Presidio reported 222 advisory findings and zero blocking findings.
It scanned 1,612 of 1,620 selected files. Six binaries, one submodule
and one symlink account for the difference. Coverage was incomplete.

### Rust dependency policy

The [dependency job](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376564296)
ran cargo-deny 0.22.2 with all features. Advisories, bans and sources
passed. The [licence rules at the time](https://github.com/edithatogo/digitalequity/blob/cd2551b8a4092e977ecf798b6972aae4c19ef1fb/deny.toml)
rejected these five versions. The lockfile checksums matched the
[crates.io index](https://github.com/rust-lang/crates.io-index) and
none was yanked at review.

| Crate | Version | Required by | Declared expression |
| --- | --- | --- | --- |
| `ar_archive_writer` | `0.5.5` | `psm` | Apache-2.0 WITH LLVM-exception |
| `xxhash-rust` | `0.8.21` | `polars-core` | BSL-1.0 |
| `zstd` | `0.13.6` | `polars-arrow` | BSD-3-Clause |
| `zstd-safe` | `7.4.2` | `zstd` | BSD-3-Clause |
| `zstd-sys` | `2.2.0+zstd.1.6.0` | zstd-safe | BSD-3-Clause AND BSD-2-Clause |

Review the exact [SPDX texts](https://github.com/spdx/license-list-data/tree/v3.26.0/text)
alongside the notices in the actual packages before distribution.
The LLVM exception names specific compiled uses. Keep the applicable
Apache licence, change notices and attributions. BSL-1.0 is the
Boost Software License. Its notice condition has a narrow exception
for machine-executable object code. For BSD distributions retain
the copyright, conditions and disclaimer with source and in the
materials accompanying binaries. The three-clause version also limits
endorsement. Review both licences for `zstd-sys`.

These checks identify the affected versions for an owner decision.
They grant no licence exception and do not authorise redistribution.
Keep the original failure and require fresh evidence for any change.

## Register reconciliation

[PR #300](https://github.com/edithatogo/digitalequity/pull/300)
corrected the metadata status of Track 02
and checked the [whole register](../../stacked-prs.md) against
[the plan](../../architecture-plan.json). Its four completed packages
and archive decision stand. The merged commit
`b241da22e099807db7c596a31a9e1c7c39a52f40`
had the same source tree as the tested merge.
All eleven required checks passed before merge and three independent
reviews passed.

| Verification profile | Job | Passed | Archive ID |
| --- | --- | ---: | ---: |
| contracts | [161353182227](https://github.com/edithatogo/digitalequity/actions/runs/52179463470/job/161353182227) | 27 | 18003378947 |
| continuation | [161353183945](https://github.com/edithatogo/digitalequity/actions/runs/52179463748/job/161353183945) | 92 | 18004965022 |
| estimator | [161353181697](https://github.com/edithatogo/digitalequity/actions/runs/52179463358/job/161353181697) | 7 | 18004880744 |

Each of the 98 packages had one owner and one register row. The 29
metadata files covered 26 numbered tracks and three Track 06 extensions.
Twelve numbered tracks were complete, two archived, seven in progress
and five blocked. Of the packages, 75 were complete, 13 in progress,
nine blocked and one planned.

To reproduce the inventory digest at the readback commit, combine the
two register paths above and the 29 metadata paths from the plan. Use
repository-relative paths in byte order. For each file write its
lowercase SHA-256, two spaces, path and LF. Hash those 31 lines with
SHA-256. Keep the dated source decisions separate from this count.

No controller execution, new source admission, scientific decision,
publication or release follows from this record. Keep the outstanding
privacy review and the controller decision separate. To withdraw this
entry revert this directory, the new plan entry and its matching source
binding together. Preserve the original runs and earlier decisions.
