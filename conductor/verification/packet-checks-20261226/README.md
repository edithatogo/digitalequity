# Remaining original archive checks

On 26 December 2026 UTC, the read-only [source workflow](../../../docs/archive-packet-checks.md)
tested the remaining nine original objects and 13 terms or supporting
objects in four groups. Three of the 22 matched the recorded size and
SHA-256. Every group failed. All five attempts remain failed, including
a repeat of the five ABS requests. No files went to the Hub and no
data entered an analysis.

| Group | GitHub Actions | Receipt | Outcome |
| --- | --- | --- | --- |
| ABS geography | [51938301586](https://github.com/edithatogo/digitalequity/actions/runs/51938301586) | [Five checks](./51938301586.json) | HTTP 503 for all three boundary archives, the counts workbook and the terms |
| Mobile Black Spot Program | [51938449865](https://github.com/edithatogo/digitalequity/actions/runs/51938449865) | [Eight checks](./51938449865.json) | HTTP 403 for the Queensland and national objects and all six supporting or terms objects |
| PHIDU | [51938507012](https://github.com/edithatogo/digitalequity/actions/runs/51938507012) | [Four checks](./51938507012.json) | Both original workbooks and notes matched. The terms digest differed |
| AIHW mortality | [51938814022](https://github.com/edithatogo/digitalequity/actions/runs/51938814022) | [Five checks](./51938814022.json) | HTTP 403 for the workbook, metadata and terms. HTTP 400 for the definitions and their terms |
| ABS geography repeat | [51940392541](https://github.com/edithatogo/digitalequity/actions/runs/51940392541) | [Five checks](./51940392541.json) | All five requests again returned HTTP 503 |

PHIDU returned 44,196 bytes for the terms, the expected length, but
the SHA-256 was different. The receipt establishes a byte difference
only. It cannot determine whether permissions changed. Preserve both
identities and require review of the actual terms, embedded exceptions,
attribution and destination. Failed HTTP requests establish no conclusion
about the availability or licence of the underlying material elsewhere.

## Effect on the register

These observations supplement the [dated register](../archive-inventory-20261226/README.md).
They cover nine of the 13 originals pending verified public readback.
The earlier [health, SEIFA and mobile attempts](../public-replay-20261226/README.md)
cover the other four. The four held objects remain excluded. No object
moves to original readback on the strength of a download. Keep the
remaining 14 Track 16 mappings conditional. The PHIDU terms failure also
prevents treating that group as an accepted input.

The [attempt index](./actions.json) records the first attempt of each
dispatch, its job, artifact and SHA-256 hashes. Match each archive digest
to Actions and the unmodified receipt to its digest in the index. The first
four runs used `19fe848` and the repeat used `a19a639`. Both commits
have identical workflow, reader and intake packet bytes. A later successful
check needs a distinct record and its own review. Neither a new download
nor an updated terms pin can substitute for an approved transfer and
independent readback.

Run `make verify VERIFY_PROFILES=continuation` to check the aggregate
records against their packet identities offline. To withdraw the decision,
revert this index, its link and the matching test. Preserve the failed
attempts. No source bytes, research tables or publication rights accompany
this record.
