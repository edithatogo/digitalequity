# Track 13 heavy-vehicle evidence, 19 December 2026

Can 2022 heavy-vehicle speeds around Cairns validate individual journey times?
The
[BITRE feature service](https://spatial.infrastructure.gov.au/server/rest/services/Hosted/BITRE_Congestion_Median_Speed_WFL1/FeatureServer)
supplies aggregate speeds. It lacks directed trips, departures, arrivals and
independent vehicle counts. The
[travel protocol](../../../../docs/calibration-protocol.md#reference-travel)
therefore leaves calibration and validation scores unset.

## What the source supports

The
[hour map](https://spatial.infrastructure.gov.au/portal/home/item.html?id=5bb45df217f648d9bbf73fc4806e2204)
and
[month map](https://spatial.infrastructure.gov.au/portal/home/item.html?id=3492542e99b74337bf06c41acca4a6bd)
identify the speed unit as km/h. Both summaries use 2022 telematics. The
publisher warns that the sample is small. A separate
[weekday map](https://spatial.infrastructure.gov.au/portal/home/item.html?id=843075bc51c54d57961a64072e683bd8)
returned 3,949 IDs, but queries including the weekday field failed with service
error 500. The [exclusion record](weekday-exclusion.json) pairs each retained
request with its response fingerprint. The explicit field list and the wildcard
failed at both offsets. The error number comes from ArcGIS. HTTP status was
unavailable. A three-row query omitted weekday and changed other parameters, so
it cannot establish the cause. No weekday observations entered the summaries.

Both admitted views returned the same 608 OpenStreetMap IDs. One ID had
fragments with two local government labels and agreeing speeds. Count each
parent once per hour or month, record absent combinations separately and retain
published zeros.

| Support | Hours | Months |
| --- | ---: | ---: |
| Source rows | 8,711 | 6,108 |
| Extra rows for split fragments | 21 | 12 |
| Available parent and period pairs | 8,690 | 6,096 |
| Absent pairs | 5,902 | 1,200 |
| Reported zero speeds | 81 | 12 |
| Parents with every period represented | 45 | 323 |
| Parents with every period positive | 45 | 321 |

Only 39 parents had complete profiles in both summaries. The median
within-parent ranges among complete positive profiles were 31.69 km/h by hour
and 15.09 km/h by month. These subsets differ. The ranges describe variation
among published medians and have no individual travel-time interpretation.
Using one view for training and the other for validation would reuse the same
roads and calendar period.

The service selected intersecting lines using a WGS84 rectangle at
145.65°–145.85° E and 16.8°–17.05° S. The native service layer uses EPSG:3857.
The denominator is the union of observed IDs across the two views. Selection
does not establish municipal coverage, capture all roads or clip lengths at the
rectangle. Both the Cairns and Mareeba labels occur. No parent was matched to a
TMR traffic segment.

## Replay

The [source inventory](bitre-lock.json) preserves both item configurations,
provider counts, ID lists, all nine attribute pages and rights references. Set
`INPUTS` to the exact public snapshots outside Git. Run from the repository
root in the qualified local Python 3.15.1 environment. The
[receipt](bitre_support.json) records the output and code fingerprints. A
second implementation uses in-memory SQLite to check duplicate handling,
coverage and median ranges.

```sh
.venv/bin/python -IB tests/test_bitre_support.py
.venv/bin/python -IB tools/bitre_support.py --offline --source-root "$INPUTS"
.venv/bin/python -IB tests/native_bitre_support.py --source-root "$INPUTS"
```

To check the excluded responses and request text separately, run the following
from the same directory with `jq` and `shasum`. The 14 files include the base
query, the ID response, four complete page requests, their four service errors,
the small control response and three metadata files. The limited control URL
was reconstructed. No full request text for that control was retained.

```sh
weekday=conductor/verification/track-13-20261219/bitre/weekday-exclusion.json
jq -r '.. | objects | select(.bytes and .path and .sha256) |
  "\(.sha256)  \(.path)"' "$weekday" |
  (cd "$INPUTS" && shasum -a 256 -c -)
```

© Commonwealth of Australia (Department of Infrastructure, Transport, Regional
Development, Communications, Sport and the Arts)
2023. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ©
[OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Local selection and
summary by this project. Redistribution of underlying or derived databases
remains unassessed.
