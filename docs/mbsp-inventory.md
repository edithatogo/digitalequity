# Queensland MBSP funded-site inventory

## Source scope

The original public pilot used the first five Queensland funded-site records. The source extension acquires the complete Queensland selection from the official Mobile Black Spot Program (MBSP) funded-sites layer, with membership checks surrounding the geometry request. It is a current programme inventory, not a historical inventory of all mobile networks.

The exact [layer](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1) describes a point feature service. Its [item information](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1/iteminfo) carries a polygon title, but the actual layer metadata and returned geometry are points; acquisition verifies the actual geometry type. Item information supplies CC BY 4.0 and publisher attribution. It describes grantee-supplied locations intended for mapping at 1:500,000. Neither that scale nor a coordinate transformation supplies metre-level source accuracy.

## Separate online preparation

```sh
python tools/acquire_mbsp_inventory.py --output /absolute/new-mbsp-snapshot
```

This explicitly online tool uses fixed official HTTPS requests. Analytical commands remain offline. The output must be new and outside the repository. The bounded tool refuses a selection exceeding the service limit, up to 2,000 records; it does not silently accept a truncated first page.

The directory contains original layer metadata and item terms, before/after service counts, before/after OBJECTID lists, before/after OBJECTID-to-MBSP_ID indexes, and the sorted geometry response `features.json`. `qualification.json` records exact request URLs, retrieval timestamps, byte counts and SHA-256 digests for all nine responses.

The count, object-ID set and funded-site mapping must agree before and after the geometry query. Duplicate identities, missing/extra records, transfer-limit flags, ArcGIS errors, malformed JSON, changed field types, missing terms, unknown CRS or unsupported geometry fail. Output is created only after validation, existing output is refused, and the qualification receipt is written last. Separate HTTP requests cannot provide a transactional source snapshot; the receipt preserves that limitation.

## Verify a restored snapshot offline

The saved acquisition can be checked without contacting the service or creating
another acquisition. Supply the receipt hash from a separately trusted
qualification record. For the admitted 258-record snapshot, the [P2 receipt](../conductor/verification/track-06-sources/p2-inventory.json)
records this exact identity:

```sh
python -I -B tools/verify_mbsp_inventory.py \
  --input /absolute/restored-mbsp-snapshot \
  --expected-receipt-sha256 \
  19784352f4263fa33d0a488cb214342771ceef825cb387095b2bb7d7660a29bc
```

The command checks `qualification.json` against that external hash before
parsing it. It then verifies the nine fixed response paths, request URLs,
retrieval-timestamp formats, byte counts and hashes. The same bytes are strictly
decoded and their source metadata, geometry, count, object IDs and funded-site
membership are requalified. Every derived v1 receipt field must match, including
its JSON type: integer zero cannot replace a false scope flag.

Inputs must be regular files of at most 8 MiB each. The command uses no-follow
directory descriptors, rejects symlinked directories or files, and checks for
input changes during verification. It requires platform support for those
operations and fails if they are unavailable. Only the receipt and its nine
named responses are verified. Success is JSON on stdout; failure produces a
diagnostic on stderr and a nonzero exit status. Verification performs no network
requests and writes no input or output files.

Obtain the expected hash independently of the copy being checked. A newly
authored receipt and its matching hash do not establish publisher authenticity
or a new source admission. Verification also leaves operational timing, complete
network inventory and untreated-control claims unavailable; native spatial and
analytical qualification remain separate.

## Admitted snapshot

The 16 December 2026 acquisition (Australia/Brisbane) contains 258 Queensland points. Independent checks reproduce the source count and membership agreement and verify every saved response hash.

| Asset | SHA-256 |
| --- | --- |
| Geometry-bearing ESRI JSON | `6ba99c38bf1653a34db2b05227291a0e81a4b46d31ae39762e1de2b8cd0a48d2` |
| Exact layer item information | `169d554110e4c11ba28f876f89f17bff55360d886e9c145bf00ce694b36602ff` |

The downloaded source reports 231 `Complete`, eight `In Progress` and 19 `On Hold` records. These are programme labels. `Completion_Date` is retained as a generic completion value, including nulls; it is not promoted to a commissioning or service-start event. Original grantee labels are retained in the raw source. The qualification does not map infrastructure grantees to retail operators.

## Native offline admission

Use the existing `interventions` operation with asset role `interventions`, the exact `features.json` bytes, the separate `terms.json` bytes and a source-specific receipt. Set `program=mbsp`, `source_crs=EPSG:4326` and a declared feature bound covering the complete snapshot. A source release ID identifies these immutable bytes, not a mutable service URL.

```sh
dhe --runtime runtime.json --offline import interventions --job mbsp-job.json --output new-mbsp-import
```

The existing importer qualifies the inverse EPSG:8450 operation with explicit `+proj=noop`, `operation_ballpark=false` and transformation uncertainty of at least three metres. WGS84 ensemble epoch and source positional accuracy remain unknown. The canonical geometry is GDA2020/EPSG:7844. Native point-in-polygon assignment uses admitted SA3/ASGS2021 boundaries and retains outside or ambiguous cases; an LGA label is not an SA3 assignment.

Native import retains all 258 points with zero commissioned/service-start dates and no inferred operator IDs. Native assignment and independent ray-casting against the admitted Cairns SA3 pair both place Goldsborough Valley and Fitzroy Island in Cairns – South (30602), with the other 256 sites outside the selected support. The source-labelled Cairns LGA record Pawngilly is outside both selected SA3 polygons, illustrating why source LGA text is not used for SA3 assignment. These are coordinate-membership results, not positional-accuracy claims.

The public panel does not accept programme completeness as complete treatment/control evidence. A funded location with generic completion still lacks independently admitted operational timing. The current source extension therefore cannot supply an untreated comparison, a measured coverage gain or a causal health effect.

## Verification and remaining requirements

The 15 offline acquisition tests cover membership drift, truncation/errors, duplicate/missing identities, geometry/CRS, source-byte retention, null completion values, request/write failures and no overwrite. The [P2 qualification receipt](../conductor/verification/track-06-sources/p2-inventory.json) records the native 258-site import, 1,290 independently matched ledger entries across five panels and all 15 passed panel/analysis/report commands. Each final report retains 14 unknown exposures and zero causal estimates. The [final review](reviews/track-06-sources-archive-review.md) separates acquisition, native execution and receiving delivery.

Original historical producer receipts are retained unchanged. Source-specific operational histories, complete network inventories, treatment reversals and defensible controls remain open under [T06-F01](../conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md). Source completeness at one retrieval is not completion of that broader requirement.
