# Household assignments and protected file readback

Two checks in [Track 20 PR 3](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
passed on synthetic inputs. The [receipt](checks.json) records the
two signed trees, job and archive identifiers, reviews, failed attempts
and input hashes. The [reproduction guide](../../../docs/cohort-interop.md)
includes the pinned revisions, dependency locks and offline commands.

| Received change | Focused tests | Calls in each of two replays | Result |
| --- | ---: | ---: | --- |
| [#267](https://github.com/edithatogo/digitalequity/pull/267) | 13 | 39 | [Joint counts and capacity](https://github.com/edithatogo/digitalequity/actions/runs/52118531194/job/161157743006) |
| [#268](https://github.com/edithatogo/digitalequity/pull/268) | 17 | 39 | [Protected file readback](https://github.com/edithatogo/digitalequity/actions/runs/52122676511/job/161170959889) |

## Counts, places and holds

The four shared-area counts are 3, 1, 1 and 3. They put four people in
each area. Grouping consecutive pairs across the age boundary gives
four households of two. The previous extensions produced households of
sizes 1, 1, 3 and 3. The new pair also respects the shared facility pool
of one school place, two work places and three shared places. A second
school has zero capacity. Unassigned places remain null. These checks
cover capacity and age eligibility. They provide no distance, travel or
household composition estimates.

Both protected examples stop before the reference diary, the native
diary and the scheduler. All four non-converged fits withhold promotion
even with unprotected inputs. Only the separate unheld example of 100
people in 50 households reaches the scheduler. Its three hours still
produce 300 events in the original order. The two accepted jobs also
ran the separate quantity comparison with test rates. Those figures
remain ineligible for valuation.

## Why the two summaries differ

In [the shared example](../../../docs/cohort-interop.md#reopen-the-held-files)
the consumer writes one manifest and one Arrow file at each stage.
It checks both files against the expected names, schema, provider,
digest and hold before using the recovered values. The eight-person
population now identifies its upstream cohort by the digest of that
manifest. The original comparison used the digest of the ordered
strata. The name of the summary field changed from `strata` to
`manifest`. The native population digest also changes because the
parent is part of the population record. The assigned places are the
same. Neither provider is assumed to read the temporary files itself.

* The [first attempt](https://github.com/edithatogo/digitalequity/actions/runs/52120129285/job/161162829263)
  stopped at the combined replay check. The log cannot distinguish a
  difference between the replays from a disagreement with the pilot.
  All three reviewers required changes. The new check reports both
  digests and verifies the three unaffected components separately
  against the earlier aggregate.
* The [second attempt](https://github.com/edithatogo/digitalequity/actions/runs/52121367701/job/161166781360)
  passed that historical control and showed that both replays agreed.
  They still differed from the pilot. Occupancy was skipped in both
  failed jobs. The pilot representation was unavailable for inspection.
* The [regression test](../../../tests/test_track20_households.py)
  uses the eight expected agents to reconstruct each population with
  its own parent. The [native driver](../../../tests/verify_track20_cohort.py)
  checks all four file digests. An independent calculation reproduced
  both manifests, both populations and both aggregates. A wrong
  aggregate still fails. The earlier pilot remains unresolved and is
  excluded from the acceptance claim.

To check the two aggregates in the receipt, combine the three stable
components with each version of `shared`, one at a time. Serialize
recursively sorted JSON with compact separators and no final newline.
The two SHA-256 values must equal the corresponding
`aggregate_replay_sha256` values. This verifies the summary arithmetic.
The native jobs establish the separate file, schedule and replay checks.
The full receipt checks used 14 source hashes for #267 and 15 for #268.
The archive metadata matched the upload logs. The local process limit
prevented a new local extraction of the ZIP files.

## Remaining decisions

The two methods still allocate some integer counts differently. At
seed 42 their outputs for weights 1.9, 2.1, 1.9 and 2.1 are 1, 2, 2, 3
for native sampling and 2, 2, 2, 2 for largest remainders. Both total
eight. The shared-area example has exact counts and cannot resolve
that difference. The wider Stage A comparison remains open. No local
solver is retired. Neither this comparison nor the transport checks
grant scientific admission, CARE approval or publication rights.
