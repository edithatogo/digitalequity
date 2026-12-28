# Track 15 · Maintenance checks on 28 December 2026

[The six repairs](checks.json) reached main in order from
[PR #319](https://github.com/edithatogo/digitalequity/pull/319)
through [PR #324](https://github.com/edithatogo/digitalequity/pull/324).
The [weekly failure and observer hold](../operational-readback-20261228/README.md)
still stand. These checks grant no privacy, licence, controller or schedule
clearance. They admit no research source, empirical estimate or release.

## What changed

PR #319 repaired three references on the atlas source page. Assembly now
rejects each missing or duplicated anchor. All six faults were caught.
The hosted browser checked six synthetic areas, ten status cases and two
refusals with no remote requests. The 13 assembled files matched across
PRs #313, #319 and #324. The spelling check had reported 43 occurrences
at #318. After the changes, all 15 deliberately similar errors in the
control set were still detected.

Of 431 earlier Markdown diagnostics on 96 pages, 39 belonged to the
[five unchanged editions](../markdown-reception-20261228/README.md)
protected by PR #320. The remaining 392 belonged to the pages below.
These counts describe that earlier scan. The protected editions still
undergo identity, spelling and link checks.

| PR | Scope | Pages | Diagnostics | Targets | Fenced blocks |
| --- | --- | ---: | ---: | ---: | ---: |
| #321 | Current guides and PR template | 30 | 95 | 317 | 45 |
| #322 | Decision guides | 35 | 115 | 483 | 27 |
| #323 | Project and track instructions | 26 | 182 | 427 | 1 |

The rendered link and image targets matched each parent. PR #322 corrected
two references to former tables after their content moved to bulleted lists.
PR #323 retained the diagram and decision holds.

PR #324 used the checked-in Rust toolchain in three installation steps.
The first panel found that a toolchain-only change could skip the Silver
workflow. A regression check failed on that candidate. The revised head
added the missing trigger, passed 246 focused checks and received a new
panel review. The contracts receipts showed Rust 1.101.0. The isolated
Voiage build retains its own version.

## What ran

The pinned [health checker](https://github.com/edithatogo/repository-standards/blob/44a0142a952b3829d3a6fd3a3cad492c93413879/.github/actions/universal-health/check.sh)
returned identical output on the revised candidate and its received tree.
It linted 303 Markdown files with zero diagnostics and checked 75 protected
identities separately. It counted 1,643 spelling paths and left out six
binary bodies and three configuration bodies. The offline link check passed
2,629 checks with 1,486 excluded. This result says nothing about availability
of external resources.

Each pull request received three independent passes on the final candidate.
The eleven required checks passed before each merge. The record identifies
the final heads, test merges, received commits, panel runs and archive
digests. For each change, the three archived profiles cover 27 contract,
94 continuation and seven estimator commands. The PR descriptions retain the
review scopes, findings and earlier results.

The [PR platform checks](https://github.com/edithatogo/digitalequity/actions/runs/52219196962)
and the [manual main run](https://github.com/edithatogo/digitalequity/actions/runs/52220107712)
each exercised three refusal cases on Windows and three on macOS.
Only the manual run qualified the synthetic Linux producers. The build
passed 29 checks. Seven profiles passed 26 steps and verified 139 files.
Neither event qualifies a native producer for Windows or macOS.

## Recheck the record

Use the exact commits and job IDs in the record. Compare the parents of
each test merge to the preceding base and reviewed head. Compare the trees
of the head, test merge and received commit. Check the archive digest before
inspecting each manifest. A missing archive leaves that check unresolved.

For the local counts, start in a clean checkout of the last received
commit below. Provision the tools from the pinned producer in a separate
directory, set `STANDARDS` to its absolute path and put those tools on
`PATH`. These inputs match the [managed workflow](../../../.github/workflows/standards-automation.yml).

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = 369c95a01de02f53fca2c353eafae2aee0683f63
checker="$STANDARDS/.github/actions/universal-health/check.sh"
digest=0c3b8cad0e0c8dbe4eeb68034efd8b9e7800d1e922996c9b57302d34e50565c1
printf '%s  %s\n' "$digest" "$checker" | sha256sum --check -
test "$(python --version)" = 'Python 3.15.1'
export HEALTH_REVIEWED_GITLINK='skills/conductor@6e8f9a860bcdd6a2c423473c12e745200688c633'
export HEALTH_REVIEWED_GITLINK_ALIAS='.agents/plugins/conductor'
export HEALTH_REVIEWED_IMMUTABLE_MARKDOWN='.github/health-immutable-markdown.json'
bash "$checker"
```

Run [the software checks](../../../docs/verification.md) separately.
The original schedule, privacy findings, licence decisions and observer
still require their own evidence.
