# Track 01 synthetic contract cases

These files qualify the shape and meaning of the two Track 01 row contracts.
Every observation, source identity, network setting and numerical result here is
synthetic. The data do not describe real subscribers, carriers or clinical
suitability.

`minimal.json` contains 11 `connectivity_observation` rows and six
`coverage_discrepancy` rows. `expectations.json` identifies each numerical case
and the relational checks that the production runtime must supply.

The file deliberately contains only the two owned tables. Its shared source,
run and area references resolve against `fixtures/contracts/minimal.json`:
`fixture_source_v1`, `fixture_run_v1`, and the full area key
`(SA1, 00001, ASGS2021)`. A runtime integration test must compose these dependencies
and extend the run's contract/output declarations and synthetic
`minimum_independent_units=2` policy; the two-table file alone is
not a provenance-closed production bundle. The leading zero in the area code is
significant.

## Contract composition

The extension lives at `contracts/track-01/0.1.0/schema.json`. It contains only
the `connectivity_observation` and `coverage_discrepancy` row definitions and
two helpers with the `connectivity_` prefix. References to shared types resolve
after its `$defs` is combined in memory with `contracts/0.1.0/schema.json`.
There is no replacement shared contract, source receipt or manifest definition.

The companion catalogue preserves the shared primary-key, foreign-key and
measure/status format. `coverage_discrepancy.unique_keys` adds the natural
comparison grain. In addition to area, interval, method and scenario, that grain
retains the exact native metric support, network and technology, setting,
coverage release/model and stratum. Two tile flags in one area therefore remain
two distinct support-specific results.

All properties in a row are required. Optional measures use explicit JSON null
and a separate status; `observed` or `estimated` requires a numeric value, and
every other measure status requires null. An observed zero stays zero.
Observation-level `value_status` describes overall row quality and does not
replace any metric's own status. A correction recorded in `setting_correction`
requires overall status `estimated`.

The catalogue's observation `geometry_type` array is the allowed set:
`Point`, `MultiPolygon`, and `LineString`. GeoParquet metadata must identify the
types actually present in each emitted file. Tile aggregates require their
polygon support; their centroids cannot replace it. The fixture metadata uses
the complete shared EPSG:7844 PROJJSON. Source `native_crs` records the input
CRS, independently of canonical geometry. Header validation is only structural;
native spatial validation must establish valid WKB, finite coordinates and CRS
transform provenance.

## Metric cases

- **Case** Four individual tests
  - **Source-native evidence** Upload/verified RTT pairs `(5,100)`, `(4.9,90)`,
    `(6,101)`, `(null,80)`
  - **Expected result** One pass, two failures, one unknown; `2/3` among three
    evaluable tests; unknown share `1/4` among all four
- **Case** Latency boundary
  - **Source-native evidence** Upload `5 Mbps`, verified RTT `100.1 ms`
  - **Expected result** Failure under the declared `<=100 ms` scenario
- **Case** Repeated sampling
  - **Source-native evidence** First two tests share `repeat-cluster-1`
  - **Expected result** Two tests, one independent cluster; no summing row
    independence counts
- **Case** Tile marginal means
  - **Source-native evidence** Source upload `5000 kbps`, source-default
    average latency `100 ms`, ten tests
  - **Expected result** Canonical upload `5 Mbps`; passing mean flag `0`;
    individual joint success count and verified RTT remain unknown
- **Case** Separate loaded latency
  - **Source-native evidence** Source-default latency `100 ms`, loaded-download
    `150 ms`, loaded-upload `200 ms`
  - **Expected result** Three separate values; no substitution into verified
    RTT
- **Case** Population screening
  - **Source-native evidence** Failing support `100` people, passing `300`,
    unknown `100`
  - **Expected result** Numerator `100`, evaluated `400`, unknown `100`, total
    `500`; exposure `0.25` among evaluated; known flagged share `0.20` among
    all
- **Case** Audit length
  - **Source-native evidence** Declared synthetic nonalignment `120 m`,
    surveyed `200 m`
  - **Expected result** Length metric `120 m`; no throughput failure fraction
- **Case** Cell position
  - **Source-native evidence** Source point without performance fields
  - **Expected result** Location corroboration only
- **Case** City aggregate
  - **Source-native evidence** Regional support without a fine boundary
  - **Expected result** No SA1 observation or invented point assignment

For `mean_tile_threshold_flag`, `1` means the published means fail the scenario,
`0` means they pass, and null means the required means are not evaluable. Its
denominator is one native support, never the underlying number of tests. An
unknown tile has evaluated denominator `0`, unknown denominator `1`, and total
denominator `1`.

The tile fixtures use synthetic polygons and source-shaped field names; they
are not genuine Ookla quadkeys or raw public observations. Source-native adapter
qualification has separate fixtures. Similarly, the audit's declared length is
a contract example, not a native length calculation from its display geometry.

## Threshold and latency semantics

The baseline research scenario selects `rtt_ms`, upload `>=5 Mbps`, and RTT
`<=100 ms`. Its interpretation is explicitly `research_screening`. These
thresholds are not a clinical validation.

An unspecified source average latency belongs in `source_latency_ms`, with its
original source name and unit. It does not populate `rtt_ms`. The tile example
therefore uses a separate scenario selecting `source_latency_ms` and
`source_default` context. Loaded download and upload latencies retain their own
fields. The selected latency measure and context are included in
`threshold_scenario` and its hash.

For fixture hashes, serialize the complete scenario with sorted object keys,
compact separators, UTF-8, no ASCII escaping and the JSON numbers as declared;
then compute SHA-256. The fixture uses integer threshold literals. Production
must apply one pinned serialization rule consistently rather than hashing
human-facing labels or treating two different latency contexts as one scenario.

Quarter boundaries are encoded as a UTC half-open calendar interval with
`time_normalization=calendar_interval_utc` and unknown `source_timezone=null`.
This is an explicit normalization convention, not a claim that the publisher
provided individual UTC test timestamps. Synthetic individual tests explicitly
declare UTC and a one-second half-open interval.

## What remains a runtime check

JSON Schema checks field presence, closed objects, units/categories, bounds,
status/null consistency, metric-specific denominator shape, research-only
scenarios and several evidence-kind restrictions. It cannot establish dynamic
arithmetic, cross-row uniqueness or source semantics from raw bytes.

Runtime qualification must also check source admission and matching run inputs
for both source references, full-vintage foreign keys, catalogue `unique_keys`,
strictly increasing intervals, scenario hash, numeric ratio/mass conservation,
native support, network/technology/setting/time compatibility, exclusion priority
and independent-cluster counts. Unknown-carrier means remain network agnostic;
carrier names and shared physical networks cannot be counted as independent
redundancy. Coarse support remains coarse even where it intersects a smaller
area. Population allocation within Mesh Blocks is an approximation, not a
household measurement.

The closed `exclusion_counts` object uses mutually exclusive first-applicable
reasons. Its reason order is a versioned run parameter. Missing performance
remains in the unknown denominator. Aggregate device counts are not assumed to
refer to different devices across tiles or quarters. Unavailable uncertainty has
null bounds; tile means without a sampling variance do not acquire individual
confidence intervals merely because a test count is present.

## Development checks

Run from the repository root:

```sh
.venv/bin/python -m unittest discover -s tests \
  -p test_connectivity_contracts.py -v
```

The test file was created and run before the extension: the initial run failed
because the Track 01 schema did not exist. The implemented extension and fixture
then passed 35 targeted checks. Four additional adversarial cases were first observed
to fail, then closed: fractional individual-test counts, out-of-range fraction
intervals, invented tile-flag confidence intervals and conflicting loaded-latency
scenario context. These are contract checks, not evidence that a
public-source importer, spatial comparison or uncertainty engine has executed.
The shared source/manifest validators and subsequent native CLI acceptance gates
remain the authority for those capabilities.
