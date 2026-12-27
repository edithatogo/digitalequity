# Operational readback on 26 and 27 December 2026

**Track 15 PR 5 remains open.** At 13:50 UTC the [installed observer](../../../tools/operational_acceptance.py)
completed all 15 read requests on
[`c04c37f`](https://github.com/edithatogo/digitalequity/commit/c04c37f95e96c13e5717c4d78866d534dff62d40).
The [compact record](receipt.json) separates the active rules,
both original schedules and an independently verified manual repair.
The [22 December evidence](../track15-native-and-schedule-20261222/receipt.json)
stands for its own versions.

## Branch rules

[Ruleset 30015852](https://github.com/edithatogo/digitalequity/rules/30015852)
was active for main. The observer verified deletion protection,
non-fast-forward protection, resolved review threads, current-base
enforcement and eleven named GitHub Actions checks from App 15368.
Authenticated readback reported one pull-request bypass entry. The
[approved configuration](../../../.github/operational-acceptance.json)
specifies none. The ruleset was last updated on 25 December at
05:08:09 UTC. The timestamp does not identify which fields changed.

Keep the configuration on hold pending owner reconciliation and another
readback. No settings changed during this inspection. No identity or
raw API response appears in this record. Do not infer that any particular
person used a bypass. Treat merge times and job conclusions as separate
observations.

For example, [#173](https://github.com/edithatogo/digitalequity/pull/173)
merged after its privacy failure and before the aggregate evidence
failure. Both failures stand. The
[correction](https://github.com/edithatogo/digitalequity/pull/174)
merged at 13:25:19 UTC. Its last required check, the
[evidence job](https://github.com/edithatogo/digitalequity/actions/runs/51951296741/job/160628872687),
finished at 13:37:17. All eleven eventually succeeded on that head.
An eventual pass cannot establish that checks were complete at merge.
The historical privacy decision remains with the standards producer.

## Runs and recovery

| Evidence | Observed result | Effect on current acceptance |
| --- | --- | --- |
| [Maintenance, 20 December](https://github.com/edithatogo/digitalequity/actions/runs/50689537702) | First natural event succeeded in all four jobs. | The workflow bytes have since changed. The historical success is preserved. |
| [Standards, 20 December](https://github.com/edithatogo/digitalequity/actions/runs/50690804293) | First natural event failed privacy and evidence. Fourteen other jobs passed and three skipped. | Failure and change of workflow edition both remain recorded. |
| [Standards, 22 December](https://github.com/edithatogo/digitalequity/actions/runs/50934365925) | Manual repair on `ee85239` passed all 16 executed jobs with three expected skips. | The matching managed workflow and aggregate receipt verify the earlier repair. They cannot substitute for a scheduled event or clear later history. |

For the manual run, the job inventory includes the separate conductor
configuration and cycle jobs and the final evidence job. The aggregate
profile combines the conductor group, excludes the final collector and
records no unexpected skips. The 932-byte archive had exactly one member,
`profile.json`. The ZIP and member digests, two managed workflow hashes,
producer pin, revision, event and attempt matched the reviewed evidence.

## Installed files and second observation

At 03:58 UTC on 27 December the observer made 15 more reads at
[#230](https://github.com/edithatogo/digitalequity/pull/230). The ruleset
and the two scheduled results matched the earlier reading. The
[second record](binding-20261227.json) identifies the earlier receipt,
the new main revision and the two changes behind the manual result.
Neither read changes the requirement to reconcile the bypass entry.

[PR #102](https://github.com/edithatogo/digitalequity/pull/102)
installed the [reviewed producer](../maintenance-20261222/privacy-tile-y-adoption.json).
[PR #103](https://github.com/edithatogo/digitalequity/pull/103) supplied
the spelling correction. In both cases the reviewed tree matched the
squash. Sixteen jobs passed, twelve were skipped and one was neutral.
Each of the eleven checks required today had completed before the
corresponding merge. Rust analysis finished 190 and 129 seconds after
the respective merges. Those times do not establish the protection
settings in force on 22 December.

The five installed files and 28 references to the producer were identical
at both merged revisions and both observations. The pinned generator
reported no drift in either managed workflow. The receipt schema matched
the producer byte for byte. Run these checks with a clean copy of
[the pinned producer](https://github.com/edithatogo/repository-standards/tree/44a0142a952b3829d3a6fd3a3cad492c93413879)
in `$PRODUCER`, from the corresponding consumer checkout.

```sh
set -eu
pin=44a0142a952b3829d3a6fd3a3cad492c93413879
test "$(git -C "$PRODUCER" rev-parse HEAD)" = "$pin"
test -z "$(git -C "$PRODUCER" status --porcelain)"
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B "$PRODUCER/scripts/maintenance_profile.py" \
    --repo edithatogo/digitalequity --pin "$pin" --check "$PWD"
cmp "$PRODUCER/schemas/verification-receipt.schema.json" \
    tools/standards/verification-receipt.schema.json
```

## Next scheduled observations

The next original weekly times are **27 December at 19:23 UTC** for
maintenance and **19:47 UTC** for standards, or 05:23 and 05:47 on
28 December in Brisbane. These are nominal times. Check the actual
default-branch run, first attempt, source digest, job inventory and
aggregate evidence. A delayed trigger or a successful manual dispatch
does not settle the [open schedule issue](https://github.com/edithatogo/digitalequity/issues/90).
The controller remains uncommissioned. No schedule, retry, permission,
workflow, producer revision or review policy is changed by this record.

Reproduce the observation with the [read-only collector](../../../docs/operational-acceptance.md)
and its pinned upstream checkout. Store the raw result privately outside
Git. Compare the job IDs against the Actions API and the two workflow
editions against their Git blobs. A fresh answer needs its own dated
record. To withdraw this assessment revert the summary, tests, links and
active source binding together and preserve every earlier receipt.
