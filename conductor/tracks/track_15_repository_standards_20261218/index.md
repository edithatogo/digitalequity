# TRACK-15 — Repository standards and distribution automation

- [Specification](./spec.md)
- [Plan](./plan.md)
- [Metadata](./metadata.json)
- [Master registry](../../tracks.md)
- [Shared Python qualification and receipt boundaries](../../verification/continuation-20261219/shared-runtime.json)
- [Receiving Codecov verification](../../verification/continuation-20261219/receiving-codecov.json)
- [Medallion catalogue contract and commands](../../../docs/medallion.md)

## Status on 29 December 2026

The [controller and hosted evidence](../../verification/reconciliation-20261229/README.md)
record PR-6 as received and PR-5 as held. Ruleset 30015852 now has an
empty bypass list. The manual standards check passed. Both schedules,
community decisions and controller commissioning remain separate.

## Native reception on 26 December 2026

The [two main runs](../../verification/native-reception-20261226/README.md)
complete PR-6 for the catalogue and the seven synthetic Linux families.
PR-5 retains the separate operational requirements. See the
[earlier readback](../../verification/operational-readback-20261226/README.md)
for the ruleset discrepancy and the original schedules.

## Infrastructure priority — 20 December 2026

The native medallion catalogue and its synthetic Linux qualification were
received from [PR #58](https://github.com/edithatogo/digitalequity/pull/58) into
[PR #52](https://github.com/edithatogo/digitalequity/pull/52) at
`f4220dc726649fdd2cdb396f0862b1c709d30334`. PR #52 was received into main on
20 December at `d550f352435fca5fd7614a823660be37f7aa496b` through an ordinary
merge preserving both parents and the reviewed tree. All eleven enforced checks
passed and the finished integration branch was pruned. The PR-6 continuation adds
explicit
Python receipt adapters and separate native producer-family qualification;
its historical catalogue receipts retain their original scope.

The eleven required checks are now enforced by the active main ruleset with
no bypass actors. Current-base enforcement was restored and independently
verified before the merge. PR-5's full receiving maintenance, community and
natural scheduled-run requirements remain separate. The controlled controller
attempt is held after
its existing CLI failed to initialise on the managed read-only filesystem.
The [acceptance plan](./plan.md) and [operational evidence](../../../docs/operational-acceptance.md)
record these boundaries without changing scientific source gates.

The [receiving record](../../verification/infrastructure-acceptance-20261220/receiving-main-d550f352.json)
binds the merge, complete PR check inventory, ruleset observation and pruning.

Fresh execution on the received source is recorded by the
[native qualification run](https://github.com/edithatogo/digitalequity/actions/runs/50594581046)
and [full maintenance run](https://github.com/edithatogo/digitalequity/actions/runs/50594617061).
Their manual dispatch does not count as either original natural schedule.

PR #66 is received at `221369dba5d91396bc1950e50d7378754b9dec5f`; all eleven
enforced checks passed and its branch was pruned. The
[receiving maintenance repairs](../../verification/maintenance-repair-20261220/implementation.json)
continue PR-5 after the full manual attempt exposed Markdown, Zizmor and privacy
failures. Native routing computation also exposed incomplete artifact retention.
The current repairs preserve the original failures, evidence editions and
separate acceptance gates.

- [Executed medallion qualification](../../verification/medallion-20261220/README.md)

## Evidence follow-up

- [Producer and caller comparison](../../verification/followup-20261219/runtime.json)
- [Main, community and coverage](../../verification/followup-20261219/receiving.json)
- [Producer pull request](https://github.com/edithatogo/repository-standards/pull/606)
- [Three outstanding cases and full run accounting](../../verification/followup-20261219/producer-tests.json)
