# Read-only original edition checks

The [preservation inventory](../conductor/verification/archive-inventory-20261226/README.md)
distinguishes missing readback from a verified transfer. The
[archive workflow](../.github/workflows/publish-hf.yml) checks whether a
publisher still serves each exact original and supporting edition.
It neither archives nor analyses the response.

Run the workflow manually on trusted `main`. Select one group per run.
Allow each run to finish before requesting the next because the workflow
shares a concurrency group. Use the original packet identities and the
same source-specific terms in any independent review.

| Input | Original files | Additional comparisons |
| --- | ---: | --- |
| `abs-geography` | 4 | 2021 MB, SA1 and SA2 GDA2020 boundaries and Census MB counts share one [terms edition](../conductor/verification/continuation-20261218/sources/track07-geography-national.json). |
| `mbsp` | 2 | Compare Queensland and national funded-programme responses with one layer description, one terms file, two counts and two ID lists. |
| `phidu` | 2 | Check the Queensland and national LGA workbooks, notes and non-commercial licence separately from ABS. |
| `aihw-deaths` | 1 | Compare PHE 229, search metadata, METEOR definitions and both terms editions. |

The existing SEIFA, September mobile CSV and AIHW health choices stay
separate. In particular, the geography and SEIFA terms have the same
length and distinct SHA-256 values. Changing live ArcGIS results cannot
replace the dated programme responses. The AIHW search URL is checked
as recorded, with a public GET. If the publisher requires additional
parameters, retain the failure until the original request can be verified.

## Interpreting a receipt

The static packet checks run on pull requests and manual dispatches.
Live checks require this repository's default branch and the matching
offline receipt. The four new choices use only the nine selected originals
from the [first](../conductor/protocols/hf-raw-archive-intake-20261223.json)
and [second](../conductor/protocols/hf-raw-archive-intake-tranche2-20261223.json)
packets. They exclude all four held objects.

Each response must return HTTP 200 and match both the expected size and
SHA-256. A mismatch fails the group. Every completed attempt is recorded
before the next download starts. Only a digest, byte count, object label
and status are retained for each comparison. Separate flags record matches
for originals, associated terms and supporting records. A null support flag
means no further supporting object was selected. The temporary bytes stay
outside the evidence directory. Interrupted work remains pending.

Review attribution, embedded exceptions and destination separately even
when all checks pass. An independent readback from an immutable Hub
revision remains necessary. There is no write credential, transfer,
scientific approval or permission to use suppressed or CARE-held data.

The [26 December attempts](../conductor/verification/packet-checks-20261226/README.md)
cover 22 distinct objects. Three PHIDU objects matched. Its terms page
differed and no group cleared the check.

Run the synthetic tests under `make verify VERIFY_PROFILES=contracts`.
Revert the four choices, reader, tests and forward hashes together to
withdraw this extension. Keep prior receipts and both packet editions.
