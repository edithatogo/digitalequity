# Offline execution decisions for Track 21

On 26 December 2026 UTC all three atlas jobs below reproduced the same
2,496-byte PMTiles v3 archive of six invented areas. The independent
reader decoded 18 feature instances across four tiles at zoom levels
6 to 8 and passed 17 refusal checks. The [execution record](execution.json)
binds the results to the reviewed heads, squash trees and run identities.

| First attempt | Scope | Outcome |
| --- | --- | --- |
| [Initial #178](https://github.com/edithatogo/digitalequity/actions/runs/51963261317/job/160661136095) | Writer and independent reader | Passed |
| [Revised #178](https://github.com/edithatogo/digitalequity/actions/runs/51964285889/job/160664356788) | Same test with partial evidence retained on failure | Both receipts matched the first run byte for byte |
| [#179](https://github.com/edithatogo/digitalequity/actions/runs/51966156544/job/160670260581) | Writer, reader, build and browser | Both earlier receipts matched. Chromium launched from disk with no external requests. |

## What the atlas established

The browser opened the two zoom-8 tiles, decoded their vector records
and executed queries in DuckDB-Wasm 1.32.0 (engine v1.4.3). Two metrics
and five status selections exercised a genuine zero, empty denominators,
suppression and low support. Both altered resources were refused. No
observed local geography, individual health data or licensed analytical
layer was loaded. No mapping of ADII values onto synthetic areas occurred.

To reproduce, follow the [writer and reader procedure](../../../tools/australian-atlas/README.md#build-and-verify-a-complete-pmtiles-v3-archive)
and [browser procedure](../../../tools/australian-atlas/README.md#run-the-offline-area-explorer).
The evidence ZIP digest for each run covers the complete Actions artifact.
The member digests cover the uncompressed reports. Check each member
before interpreting it. The build report lists 13 file hashes. All 13
matched the independently unpacked local kit. The local memory test agreed
apart from the launch mode. Only the hosted browser test verifies disk
launch. Keep compiled bundles outside Git and retain third-party notices.

The [Rust report transforms](../tabular-replay-20261226/README.md) from
#162 used the [bounded ADII replay](../public-replay-20261226/README.md)
under Track 21 PR 2. Both main runs verified all 44 published cells at
their reported geography. These are the prerequisite input and output
contracts used here. Together with Track 18's inspector and the browser
test above, this completes the **software** scope of Track 21 PR 3.
Bronze, Silver and Gold remain the three storage tiers. The real Track 16
batch, analytical joins, CARE review, Track 11 identification and
publication remain separate holds. No new real layer or release is approved.

## Installation

The [packaging decision](python.json) records #161. Five existing Python
dependency groups are reconciled to one lock. On Linux x86-64 and Python
3.15.1 two clean offline installations matched 36 distributions. The
[wheel check](../../../docs/verification.md#complete-python-wheelhouse)
reproduced the selected requirements digest at this decision. Preserve
the individual profile files and separate, pinned sibling runtimes.
Other platforms need their own checks. This verifies the installation
item only. The proposed conductor schedule remains deferred under Track 15.

## Receiving order and withdrawal

For #161 all eleven required checks passed before merge. For #178 and
#179 all eleven finished **after** merge. Each atlas head ultimately had
20 successful checks. The final required results were at 15:07:32 and
15:43:50 UTC respectively. This record distinguishes eventual software
verification from enforcement at merge time. The run on the initial #178
head is evidence for the tile comparison only. The revised candidate
also retained an earlier writer receipt in a deliberately failed reader
test. No failed check is credited as a success.

If any hash, result or authority changes, record a superseding decision,
reopen the affected item and preserve this history. Revert a faulty
producer with its receiving checks and live pins. Do not overwrite
historical receipts.
