# Coverage import qualification

These are project-authored synthetic files. They make no statement about actual
Australian service. Run the importer with the pinned local runtime:

```sh
target/debug/dhe --runtime runtime.local.json --offline import coverage --job \
  fixtures/foundation/coverage/job.json --output \
  /absolute/new/output-directory
```

`coverage.geojson` contains four explicit domains and six source predictions.
The domains distinguish exhaustive `true`, nonexhaustive `false`, and unknown
`null`. The shared contract requires a domain geometry; a domain can have no
prediction rows, which remains unknown when completeness is unknown. No
complement polygon is invented by this importer.

The principal rectangle was specified independently in EPSG:9473: x=1,000,000
to 1,001,000 m, y=-2,000,000 to -1,999,000 m. Its area is 1,000,000 m². A 250 m
wide Good strip is duplicated in the source, and a Moderate polygon covers the
whole rectangle. After union and best-tier-first subtraction, the independent
expectations are 250,000 m² Good and 750,000 m² Moderate. A second brand uses
the same HOST-A, so the two brands count as one distinct host. HOST-A and
HOST-B share a declared infrastructure group; host counts do not establish
independent failure risks.

`tiers-four.geojson` uses the same 1,000 m height and nested widths 250, 500,
750 and 1,000 m. `job-four-tiers.json` therefore has 250,000 m² each of Good,
Moderate, Basic and No coverage after subtraction. These tier labels are
synthetic qualification inputs. The legacy fixture has reference date 31
January 2026 and publication date 22 September 2026; its later publication does
not reclassify it into the ACMA standard regime.

Native GDAL inspects the input CRS, and native spatial checks reject null,
empty, invalid, Z or M source geometry before any dimension normalization.
Standard tier overlay uses Australian Albers, with a declared 1 µm projected
precision grid to remove numerical round-trip edge discrepancies. A feature
collapsed by that grid fails. Invalid source polygons are never repaired.
Results return to GDA2020 and carry typed operation receipts. Area expectations
allow 1 m² to accommodate native projection/overlay precision; the current
frozen fixture gives the exact declared areas.

## Bounded source interfaces

`canonical_geojson` accepts one locally admitted FeatureCollection with
`record_type` equal to `coverage_domain` or `coverage_prediction`, the shared
field names, and an independently readable EPSG:7844 or EPSG:4326 CRS. Source
IDs are qualified with the receipt ID. A structured `source_threshold` remains
structured and may be null. The importer preserves host, sharing-group, brand,
original label, model, reference date, publication date, regime evidence and
domain completeness.

`accc_arcgis` accepts a bounded positive-polygon GeoJSON extract with
`OBJECTID`. It labels the map `carrier_legacy`, leaves standard tiers null, and
records a nonexhaustive positive-polygon domain. The qualified public example
is the Department of Infrastructure republisher's
[TPG January 2025 layer 23](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer/23),
with asset-specific
[CC BY 2.5 Australia terms](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer/23/iteminfo?f=pjson).
One candidate, OBJECTID 336, was quarantined after native OGR reported a ring
self-intersection; OBJECTID 337 is the admitted valid bounded example.
Acquisition receipts and actual source bytes remain outside Git.

EPSG:4326 input uses the explicitly qualified inverse EPSG:8450 noop operation
with at least 3 m operation uncertainty. WGS84 ensemble and source epoch
limitations remain explicit; operation accuracy is not map accuracy. Other
pipelines and grids fail until separately qualified. Provider acquisition of
complete ACMA standard tiers remains conditional on a legitimate reusable
asset. Ordinary predicted coverage does not establish Triple Zero reachability.

The development driver `tests/qualify_pr6_8.py` checks the numerical
expectations, all four tiers, host and brand distinctions, domain-only unknown
data, native CRS disagreement, source Z geometry, invalid rings, legacy tier
relabelling and unqualified grid rejection. All failed jobs must leave no
published output.
