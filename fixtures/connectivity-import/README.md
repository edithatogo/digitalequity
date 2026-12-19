# Ookla-shaped synthetic import qualification

These files contain fabricated measurements. They exercise the first Track01
adapter's source boundary; they are not a public-source download or an empirical
finding. The complete public 2025 Q1 file and its licence snapshots remain outside
Git.

`source.parquet` is a native Parquet file with the **actual 11-column physical
schema** observed in the pinned public release. `source-rows.json` is its readable
synthetic source. `build-source.sql` records the native DuckDB construction; run
it in a new directory containing a copy of the JSON when reproducing the file.
The native tool version and exact source bytes are pinned by the job/runtime
receipts, not inferred from a filename.

`selection-bundle.json` contains shared-contract synthetic source and area rows,
including the text key `00123`. The selected area is a rectangle in canonical
EPSG:7844. A second rectangle, `00000`, has no observed source tile. The source
declaration is `selection-source.txt`; its exact bytes supply both its source
hash and its synthetic terms hash. The direct observation asset has separate
`terms.txt`. `job.json` supplies a quarter and a complete versioned area triple.

## Independent expected values

There are three distinct records and one exact duplicate of the first. Each
unique record has one whole zoom16 source tile; the import promotes Polygon to
MultiPolygon and records the qualified WGS84-ensemble operation. It does not
clip, subdivide or replace tiles with points.

Suffix identifies the quadkey. Down and up are in Mbps. Source, loaded download
(DL) and loaded upload (UL) are latencies in milliseconds.

| Suffix | Down | Up | Source | Loaded DL | Loaded UL | Tests | Devices |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1302` | 10 | 5 | 100 | 800 | 900 | 2 | 1 |
| `1303` | 9 | 4.999 | 101 | unknown | 1000 | 2 | 1 |
| `1312` | 0, observed | 5.001 | unknown | 90 | unknown | 1 | 1 |

The unit divisor is **1000**, so 5000 kbps is 5 Mbps. Numeric zero is observed;
null is unknown. The loaded value of 90 ms on the third row must not fill its
missing ordinary source latency. RTT is unknown on every row: `avg_lat_ms` is
retained as `source_latency_ms`, and the adapter does not certify its exact RTT
or unloaded measurement semantics from a column name.

The three means describe marginal tile aggregates. They provide no individual
joint upload/latency successes, test-level variance or independent sample count.
Tests total 5 arithmetically across the three fabricated records, but 3 devices
cannot be asserted to mean 3 unique devices across tiles. Per-metric valid-test
denominators, including those for loaded latency, are unavailable.

The time interval is `[2025-01-01T00:00:00Z, 2025-04-01T00:00:00Z)`.
`calendar_interval_utc` names this calendar normalization. Individual test times,
capture time and publisher per-test timezone remain unknown. Carrier, host,
network-sharing group, brand, footprint, technology and indoor/outdoor setting
are also unknown. The source layer alone supplies mobile access-mode evidence.

Duplicate policy is deterministic: reject redundant **identical** source rows,
retain one record per source release/quadkey/support, and fail when the same
quadkey has conflicting contents. Four input records therefore produce three
observations and one duplicate rejection. Source order does not change their
scientific content. Different raw file bytes still receive different run
provenance; that change must not be hidden by a content-hash claim.

The unobserved selection produces zero observation rows and an explicit unknown
empirical-support interpretation. It never becomes a no-coverage observation.

## Acceptance driver

Run from the repository root after the local native runtime is qualified:

```sh
.venv/bin/python tests/qualify_connectivity_import.py \
  --binary target/debug/dhe \
  --runtime runtime.local.json \
  --output /absolute/new/qualification-directory
```

The driver invokes the Rust CLI with `--offline`. It checks actual Parquet
bytes, binary WKB/CRS metadata and geometry equality with the original native
tiles, alongside values and missingness. Native DuckDB creates tiny malformed
source candidates for schema, duplicate, geometry, count, CRS, period, licence,
hash and bounded-selection rejection tests. Failed-candidate receipts are
written separately by the qualification driver; accepted outputs are checked
for unchanged hashes. This is not a claim that a failed production run publishes
a canonical output.

For the separately acquired pinned public file, add both
`--real-source-dir /absolute/ookla-mobile-2025q1` and
`--area-bundle /absolute/verified/sa2/bundle.json`. The dependency must have a
verified manifest and original source/terms closure. The frozen public check
expects 11 whole observed tiles intersecting Brinsmead SA2 `306011138`, ASGS2021,
and an arithmetic source tile test sum of 236. Those are import checks only;
they are not a coverage discrepancy, population estimate or individual failure
rate.

## Public source qualification

The source schema and rights are documented by
[Ookla's pinned README](https://github.com/teamookla/ookla-open-data/blob/71a1575a5bd5d9d805307ba01d43fe032098c102/README.md).
The selected [2025 Q1 mobile object](https://ookla-open-data.s3.amazonaws.com/parquet/performance/type=mobile/year=2025/quarter=1/2025-01-01_performance_mobile_tiles.parquet?versionId=toeN6T.jsHhEfy.W5SzPiYXNf0.IlMeH)
is 186,490,624 bytes, SHA256
`d4449428743a4a64a96be8b23738cfba4cfa1b3aa54e7cf4491bcdf3c68fccae`.
Its 3,388,115 source records are not a complete geography or a representative
sample of residents. Public data can be reaggregated; the pinned S3 version and
hash, rather than the quarter filename, identify the admitted snapshot.

The source uses [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
The immutable external `terms-snapshot.json` contains the exact pinned publisher
licence declaration and full licence legalcode, with each original document's
URL and hash. Its compound hash is the admitted `terms_sha256`; the original
separately acquired documents are also retained.
The local receipt qualifies noncommercial research use and retains attribution
and share-alike conditions. It does not establish commercial reuse or authorize
external redistribution. No public observations or source geometry have been
copied into this synthetic fixture directory.
