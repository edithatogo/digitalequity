# Medallion reception and native execution

## Decision on 26 December 2026 UTC

Complete TRACK-15-PR-6 for the existing catalogue, its three supported
Python receipt formats and the seven synthetic Linux producer families.
A changed source revision or binary requires its own qualification.
Keep TRACK-15-PR-5 operational acceptance open.

The [original catalogue checks](../medallion-20261220/README.md) cover
source and terms identities, native lineage, immutable inputs and replay.
The [receiving record](../infrastructure-acceptance-20261220/receiving-main-d550f352.json)
shows the reviewed tree from [#52](https://github.com/edithatogo/digitalequity/pull/52)
reached main with both parents and eleven enforced checks. This included
the earlier [#58](https://github.com/edithatogo/digitalequity/pull/58)
integration. The [#66 record](../maintenance-repair-20261220/receiving-main-221369d.json)
and [earlier native evidence](../infrastructure-acceptance-20261220/native-qualification-eaaf387.json)
remain independent. Keep the [incomplete routing delivery](https://github.com/edithatogo/digitalequity/actions/runs/50594581046)
and subsequent [December 22 result](https://github.com/edithatogo/digitalequity/actions/runs/50997260406)
in the evidence history.

## Two manual main runs

| Source, after reception | GitHub Actions | Verified aggregate |
| --- | --- | --- |
| [#157](https://github.com/edithatogo/digitalequity/pull/157) at `8e62cc2` | [51930238503](https://github.com/edithatogo/digitalequity/actions/runs/51930238503) | [Revision and digests](./51930238503.json) |
| [#162](https://github.com/edithatogo/digitalequity/pull/162) at `ebe056d` | [51935218267](https://github.com/edithatogo/digitalequity/actions/runs/51935218267) | [Revision and digests](./51935218267.json) |

Both jobs ran on the corresponding **received** commits. The PR histories
are separate. On #157 the macOS check ended after merge. On #162, GitHub
reported the merge at 10:31:44 UTC and completion of evidence and contracts
at 10:31:48 and 10:31:54 UTC. Both eventually passed. The later platform
and Rust analysis checks also passed. The runs here establish execution
on main without inferring a clean pre-merge observation for those PRs.

Each first attempt completed ten jobs. The Linux build passed 29 checks
and retained four qualified CLI receipts, including the native and Python
medallion checks. On each run, the same build digest matched every Linux
producer. The two runs have different binaries. Each independently retained
the following counts.

| Linux profile | Passed steps | Files in the verified inventory |
| --- | ---: | ---: |
| Routing | 1 | 9 |
| Connectivity | 3 | 17 |
| Care | 5 | 25 |
| Corridor | 4 | 21 |
| Disaster | 4 | 21 |
| Indoor | 5 | 25 |
| Outcomes | 4 | 21 |
| Total | 26 | 139 |

The separate macOS Intel and Windows jobs each demonstrated three
refusals. Native execution remains unsupported on those platforms.
The connectivity import and comparison examples are independent.
Preserve the [individual lineage limits](../../../docs/native-qualification.md)
and the [three Python adapter boundaries](../../../docs/medallion.md).

## Checks and limits

For each run, match the attempt, repository, branch, revision, job and
artifact IDs. Verify the ten evidence archives against the Actions digests.
Check the build receipt, checks and qualified CLI hashes. For each Linux
profile, unpack into a separate temporary directory outside Git, run
`validate_inventory` from the run revision of
[the retention tool](../../../tools/retain_native_evidence.py), and check
the expected compiled commit, binary and runtime hashes. Verify the
bootstrap result, Python version, orchestrator and driver hashes and each
step's exit code. Check each platform refusal independently. The binary
archive is separate. No binary distribution or real-source claim follows.

The aggregates contain counts and digests. They cannot reconstruct
expired artifacts. Run `make verify VERIFY_PROFILES=continuation` to
verify these records offline. Reproduce execution through
[the native workflow](../../../.github/workflows/native-qualification.yml)
on the exact source with a fresh evidence directory. If a required
check fails, restore the previous PR-6 status and preserve all receipts.

Keep the [operational issue](https://github.com/edithatogo/digitalequity/issues/90)
and controller restrictions separate. This decision admits no dataset,
scientific finding, empirical calibration, platform exemption or release.
