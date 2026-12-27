# Evidence for the two consumer exchanges

The [Voiage worker](../../../docs/voiage-runtime.md#what-crosses-the-process-boundary)
and the [local Dapane bridge](../../../docs/dapane-runtime.md#typed-request-and-response)
passed their synthetic request and reply checks. Both require a JSON
Schema 2020-12 manifest and a typed Arrow IPC stream. Each manifest
identifies the provider, method, direction, original request and payload.
Both describe a Gold `modelled_scenario` and retain the public promotion hold.

| Consumer | What the comparison established | What stays separate |
| --- | --- | --- |
| [Voiage](../../../tests/verify_track20_voiage_cli.py) | Four methods produced eight packet hashes. Two CLI runs agreed byte for byte. The independent JSON control checked 27 exchanges, including 25 distributional comparisons. | The worker refuses plain JSON. The control, library API and optional Parquet output have their own contracts. |
| [Dapane](../../../tests/verify_track20_dapane_discount_interop.py) | The verifier replayed 17 ledger, 25 discount and two interval requests directly against the pinned executable. Each reply matched. Amounts and rational components remained text. | The native executable takes JSON and performs the calculations. Its binary identity must match the manifest. No local fallback is authorised. |

The count of four covers one request and reply for each Voiage method,
including a batched grid. The 27 comparisons check individual calls.
The exchange evidence adds no formal expected value of sample information,
observed costs, treatment effects, CARE approval or publication authority.
The [earlier Stage B decision](../track20-stage-b1/README.md) and the
remaining [Track 20 gates](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
stand.

## Receiving history

All times below are UTC on 27 December 2026. Each row identifies the
first attempt of the provider workflow. Each reviewed head, temporary
test merge and received commit had the same Git tree within that row.

| Change | Provider job finished | Merged | Evidence |
| --- | --- | --- | --- |
| [#255](https://github.com/edithatogo/digitalequity/pull/255) | [10:35:42](https://github.com/edithatogo/digitalequity/actions/runs/52095290326/job/161083347181) | 10:39:43 | Voiage worker before the reader was shared |
| [#256](https://github.com/edithatogo/digitalequity/pull/256) | [10:55:04](https://github.com/edithatogo/digitalequity/actions/runs/52097509546/job/161090498459) | 10:54:29 | Dapane bridge and both users of the shared reader |
| [#261](https://github.com/edithatogo/digitalequity/pull/261) | [12:47:03](https://github.com/edithatogo/digitalequity/actions/runs/52110123792/job/161130938325) | 12:56:26 | Repeat on the same nine exchange files |

All eleven required checks passed before each merge. The provider job
on #256 completed **35 seconds after merge**. The cohort, Innovate and
Kairos jobs also finished after that merge. All four eventually passed.
On #261 all seven provider jobs finished before merge. This later run
confirms the same consumer code without changing the timing of #256.

The first Voiage review exposed installation order and batch metadata
problems. The Dapane review exposed a digest with a trailing newline.
The accepted versions reject unexpected batch metadata, including
empty maps, and malformed digests. Keep the failed controls and the
independent numerical checks in both receiving PRs.

## Check the record

1. Use [runs.json](./runs.json) to match the head, two parents of the
   test merge, single parent of the received commit and all three trees
   for each row. Compare the Git blob IDs at the recorded revisions.
   The worker and its verifier changed between #255 and #256 when the
   reader moved into [a shared module](../../../frontier/provider_ipc.py).
2. Match the run, job, attempt and archive ID against the job log.
   Check the original ZIP size and SHA-256 before reading any member.
   Use the retained original if GitHub has expired the artifact. Leave
   the check unresolved if no matching archive is available.
3. Match `track20-voiage-cli.json` and its log on all three runs.
   Require the four named packet pairs, independent calls and holds
   recorded here. For #256 and #261 also check the `exchange` section
   of `track20-dapane-discount.json`, its log, the 44 direct comparisons and the
   exact provider revision. For each checked pair the log must end with `driver_exit=0`
   and `exit=0` on separate lines. Check each source digest against the
   corresponding Git edition. The local verification digests refer to
   separate software receipts for the reviewed heads.
4. Reopen the affected comparison if its code, provider, manifest or
   ordered replies change. To withdraw this record, revert its directory
   and the links and checklist together. Preserve the runs and the
   original Stage A and Stage B records.
