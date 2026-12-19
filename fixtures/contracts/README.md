# Shared-contract synthetic fixtures

`minimal.json` is a small contract example for version `0.1.0`: 17 tables and
41 rows. All codes, people counts, facilities, network identifiers, dates,
graph costs and geometries are synthetic. The Australian geography names are
version labels used to exercise keys; these are not actual ABS areas. No
external dataset was acquired to produce this bundle, and no production
ingestion, routing, spatial allocation or health analysis was executed.

The bundle is ordinary JSON. Its spatial rows contain hexadecimal WKB as a
transport convention for tests. It is not a GeoParquet file, and validating it
does not establish Parquet physical types or metadata encoding. Every spatial
table carries the full checked-in EPSG:7844 PROJJSON object under its
GeoParquet-style `geo` declaration. Coordinates inside WKB are longitude,
latitude in XY order; the authority's latitude/longitude axis declaration is
preserved in PROJJSON. Geometry is two-dimensional ISO WKB without an embedded
SRID.

## Files and provenance

`source.txt` is the tiny, project-authored source statement for the fixture.
Its SHA-256 is:

```text
4d103da72ab45aabb31190da817e4eff593e0622b3fcf8683cae934523c4f8b4
```

The verified synthetic receipt, its terms hash and the run's single input all
refer to those exact bytes. The source statement itself grants local
contract-test use; redistribution remains explicitly unassessed. The source's
eligibility concerns synthetic tests only.

The second receipt, `fixture_metadata_only`, has no asset, retrieval time or
checksum. It is a deliberately isolated candidate: no canonical data row or run
input refers to it. Changing it to an eligible source, or using it as a data
source while leaving it metadata-only, must fail admission checks.

`fixture_run_v1` is a manifest example with fixed UTC time, the repository's
pre-implementation commit, an authoring environment, one verified input and no
outputs. Its command and validation result explicitly say that an analytical
pipeline was not executed. The example quality profile declares upload of at
least 5 Mbit/s and round-trip time of at most 100 ms as scenario thresholds.
The other four quality dimensions are absent. It cannot support a clinical
reliability claim.

`spatial-reference.json` is a separate, independently authored reference set
for CRS transforms and projected areas. Its projected rectangles belong to
EPSG:9473 and must not be inserted into the EPSG:7844 canonical rows. The
canonical table coordinates here are schematic; their numeric graph costs and
allocation weights are independently declared inputs, not measurements inferred
from the drawn lines or degree-based polygon areas.

## Table grains

- **Table** `source_release`
  - **Rows** 2
  - **What each row represents** One versioned source receipt: one verified
    synthetic asset and one metadata-only candidate
- **Table** `run_manifest`
  - **Rows** 1
  - **What each row represents** One explicitly non-executed synthetic run
    example
- **Table** `area`
  - **Rows** 4
  - **What each row represents** One
    `(area_type, area_code, geography_version)` identity
- **Table** `area_crosswalk`
  - **Rows** 2
  - **What each row represents** One source/target area link for a declared
    weight basis and reference period
- **Table** `population`
  - **Rows** 3
  - **What each row represents** One population concept, area identity and
    period: one source count and two allocated estimates
- **Table** `covariate`
  - **Rows** 2
  - **What each row represents** One variable, stratum, area identity and
    period
- **Table** `classification`
  - **Rows** 2
  - **What each row represents** One classification version assigned to one
    area identity
- **Table** `coverage_domain`
  - **Rows** 4
  - **What each row represents** One source/operator/technology/footprint
    publication domain
- **Table** `coverage_prediction`
  - **Rows** 4
  - **What each row represents** One source coverage feature with its own host,
    brand, regime and domain
- **Table** `radio_site`
  - **Rows** 2
  - **What each row represents** One source technical site identity; equal
    coordinates do not collapse the two IDs
- **Table** `radio_transmitter`
  - **Rows** 2
  - **What each row represents** One technical transmitter linked to a site
- **Table** `intervention`
  - **Rows** 1
  - **What each row represents** One funded synthetic project with no evidence
    of construction or operation
- **Table** `road_edge`
  - **Rows** 3
  - **What each row represents** One directed edge in one graph version
- **Table** `route_time`
  - **Rows** 5
  - **What each row represents** One
    graph/origin/facility-version/scenario/profile tuple
- **Table** `facility`
  - **Rows** 2
  - **What each row represents** One facility version: the same facility has
    versions `v1` and `v2`
- **Table** `workforce_area`
  - **Rows** 1
  - **What each row represents** One
    area/profession/role/employment-basis/period observation
- **Table** `service_use_area`
  - **Rows** 1
  - **What each row represents** One area/modality/item-group/basis/period
    observation

The schema and catalogue are the authoritative complete lists of fields and
keys. The list above explains the examples.

## Independent expected values

### Area identity and vintages

There are exactly four area identities. Code `00123` occurs twice, once as an
MB in `ASGS2021` and once as an MB in `ASGS2026`. The text retains its leading
zeros. All four rows deliberately share an area name, so neither the name nor
the code alone is a valid join key.

Only `(MB, 00123, ASGS2021)` has a source population count. The 2026 MB has no
population row. A join that duplicates the count through both vintages is
wrong; it must not produce 200 residents from the 100-person source.

### Crosswalk and population conservation

The source count is 100 persons. The two 2021 SA1 targets, `00001` and `00002`,
have declared weights of 0.25 and 0.75. The independent arithmetic is:

```text
0.25 + 0.75 + 0 = 1
100 × 0.25 = 25 estimated persons in SA1 00001
100 × 0.75 = 75 estimated persons in SA1 00002
25 + 75 = 100 persons allocated; 0 persons unallocated
```

The target source counts remain null with status `not_collected`; 25 and 75 are
fractional-capable estimates with status `estimated`. These fixtures do not
convert allocated estimates into observed counts.

`uncovered_weight` is repeated on each link for the same source triple, target
type/version, weight basis and reference period. It is a group residual and is
counted once. An independent incomplete-support mutation can set the two
weights to 0.40 and 0.50 and set both repeated residual fields to 0.10. Its
expected outcome is 90 allocated and 10 unallocated persons, because
`0.40 + 0.50 + 0.10 = 1`. Counting the residual twice would incorrectly produce
110 percent. The baseline file contains the complete-support case; this
alternative is an expected-value recipe, not an additional source observation.

The separate projected reference suite uses a 1,000-metre square with an exact
area of 1,000,000 square metres. Its 101-person example intentionally yields
25.25 and 75.75 persons for a 25/75 split. That independent case exercises
retained fractional precision; it uses a different source count from this
canonical 100-person bundle.

### Zero, null and per-measure missingness

The zero covariate has value 0, numerator 0 and denominator 100, all observed.
The suppressed covariate has a null value and numerator, each suppressed, while
its denominator remains the observed value 100. A suppressed zero is invalid; a
known zero is valid.

The workforce example has an observed headcount of 0 and a suppressed, null
FTE. The service-use example has 0 observed services, an unknown, null patient
count and an estimated denominator of 100. A row-level status does not erase
these differences between measures. Unknown, suppressed and not-collected
values must not be filled with zero.

MMM classification `1` has observed assigned weight 1. The other classification
uses `__unknown__`, a null assigned weight and unknown status. Unknown is not
an eighth MMM category.

### Coverage labels and shared dependencies

The two synthetic MVNO features have distinct brands and wholesale footprints
but the same host, `MNO-A`. Counting these brands gives two; counting their
host gives one. A third feature belongs to host `MNO-B` but shares the explicit
group `SYN-RAN-SHARED`. Distinct hosts therefore do not establish independent
physical infrastructure or failure probabilities.

Two features use `acma_2026`, standard tier `good`, and outdoor ground-level
conditions. The legacy feature retains the original label `External antenna`,
regime `carrier_legacy` and null standard tier even though publication is dated
September 2026. Publication date alone does not convert it to the new regime.
The fourth feature has regime `unknown` and null standard tier.

Domains `DOM-1`, `DOM-2` and `DOM-3` have `is_exhaustive: true`. `DOM-4` has
`is_exhaustive: null`, meaning that completeness is unknown. It must not be
silently changed to `false`: false would record positive knowledge that the
supplied domain is non-exhaustive. Neither false nor unknown completeness
permits treating an absent prediction as known no coverage. The baseline
contains the true and unknown cases; false is the distinct contract
interpretation for a future known-incomplete source.

Absence outside `DOM-4`'s supplied prediction polygon cannot establish no
coverage. None of these ordinary coverage predictions, including a `good` tier,
establishes actual Triple Zero reachability, successful mobile fallback,
available capacity or clinical service quality.

### Directed routes and facility versions

The declared graph is directed. Its three edges have these supplied costs:

| Edge | Duration, seconds | Distance, metres |
| --- | ---: | ---: |
| A to B | 10 | 100 |
| B to C | 20 | 200 |
| C to D | 30 | 300 |

The five route rows have independent expected outcomes:

| Origin | Facility version | Status | Duration, seconds | Distance, metres |
| --- | --- | --- | ---: | ---: |
| A | `FAC-C/v1` | reachable | 30 | 300 |
| D | `FAC-C/v1` | unreachable | null | null |
| U | `FAC-C/v1` | unknown | null | null |
| C | `FAC-C/v1` | reachable | 0 | 0 |
| A | `FAC-C/v2` | reachable | 30 | 300 |

A to C is `10 + 20 = 30` seconds and `100 + 200 = 300` metres. D has no
outgoing edge, so the graph does not supply D to C. U has no usable origin
snap. These two null outcomes have different route statuses and measure
statuses: unreachable is `not_applicable`, while unknown remains `unknown`. The
co-located C route has valid numeric zeros and can have no path geometry, as a
matrix result can omit a drawn path.

The two A-to-C rows remain distinct because their destination facility versions
differ. Facility coordinates are equal across versions; that does not remove
the version from the foreign key. No capacity, emergency capability or
opening-hours assumption is inferred from facility location or an `open`
operational label.

### Funding and technical sites

The intervention has an award date but no commissioned date, service-start
date, matched site or geometry. It must remain funded-only. The two radio sites
are licensed technical records at the same point with separate IDs; the shared
site group records their synthetic co-location. Two transmitters link to them.
An azimuth of 0 degrees is a known numeric value, while absent EIRP and
downtilt preserve their distinct unknown and not-collected statuses. These
technical records do not prove active mobile service.

## Qualification scope

The development-only `tools/check_contracts.py` checker can validate this
bundle's strict JSON, schema, source admission, identities, foreign keys and
cross-row invariants. `tools/check_spatial_fixtures.py` separately decodes WKB
and qualifies the independent spatial reference cases when run with the
documented system Python that has GDAL bindings. Neither checker ingests a
production source or executes the future `dhe` CLI.

Useful negative mutations include removing a geography version, converting
`00123` to an integer, duplicating a primary key, referencing a nonexistent
facility version, feeding a metadata-only source into a canonical row,
assigning a number to a suppressed measure, assigning a standard tier to a
legacy feature, changing a feature's operator without its domain, or making an
unreachable route numerically zero. Each must fail at the relevant contract
boundary rather than being silently repaired.
