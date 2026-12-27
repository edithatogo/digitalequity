# Track 08 receiving checks for the December handover

[PR 74](https://github.com/edithatogo/digitalequity/pull/74) changed
eight documentation and evidence files. Its head, the temporary merge
used for testing and the squash on main share the same Git tree.
[The check record](reception.json) identifies all three commits and
the preceding main commit. This is a retrospective check of the
[December handover](../track-08-20261220/evidence-followthrough/README.md).

## What finished before the merge

The merge occurred on 21 December 2026 at 00:23:03 UTC. Fifteen Actions
jobs had succeeded, including
[continuation contracts](https://github.com/edithatogo/digitalequity/actions/runs/50700121783/job/156446814375).
The sixteenth successful job,
[Rust analysis](https://github.com/edithatogo/digitalequity/actions/runs/50700118784/job/156446810277),
completed 128 seconds later. Twelve checks were skipped and the CodeQL
summary was neutral. The timing exception remains. This review cannot
establish that every check passed before the merge or reconstruct the
branch protection rules at that time.

The continuation run used CPython 3.15.1. All 68 checks passed.
The source inventory was clean and identical before and after testing.
Four logs cover the following cases.

| Suite | Tests passed |
| --- | ---: |
| Intervention history | 62 |
| Intervention windows | 9 |
| Continuation registry | 52 |
| Operating observations | 13 |

The earlier local check on `a98e4d27` used 50 registry tests. Preserve
its separate total of 121 along with the prior interrupted, disk-space
and shallow-history failures. Neither the later
[map tests](../track-08-20261226/README.md) nor an independent reading
of the original map can be inferred from this earlier run.

## Recheck

Compare the head and received tree IDs with `git rev-parse COMMIT^{tree}`
and check the temporary merge's two parents against the base and head.
Read the checks on the head and compare every completion time with the
PR merge time in UTC. From the Actions run verify artifact 17396017583
against its recorded SHA-256. Compare the receipt, all 67 artifact
digests, both source snapshots and the four log counts. The archive is
subject to GitHub retention. If it expires, the saved hashes alone cannot
establish a new replay.

No original sources were opened in this review. All 13 asset identities
and five service dates under dispute remain unresolved. There is no new
exposure assignment, comparison group, provider authorisation or outreach.
To withdraw this record, remove the retrospective entry and restore
the previous [plan](../../tracks/track_08_intervention_history_20261218/plan.md)
marker. Keep the historical handover and source records intact.
