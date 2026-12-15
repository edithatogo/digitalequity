# Track 01 contracts 0.1.0

This extension owns `connectivity_observation` and `coverage_discrepancy`, plus
their threshold-scenario and exclusion-count helper definitions. Shared `area`,
`source_release`, `coverage_prediction` and other foundation rows retain their
existing definitions in `contracts/0.1.0`.

The Rust runner composes both definition sets in memory. It adds owned table
envelopes and their permitted run-output/contract-version names without changing
historical contract files. The run records hashes of the composed schema and
catalogue. `dhe contract-schema` emits this production envelope.

`connectivity_observation` has composite identity
`(source_release_id, source_record_id, metric_support_id)`. Its geometry may be a
Point, MultiPolygon or LineString, or explicitly unknown. GeoParquet metadata lists
the actual non-null emitted types; an empty or all-null table has an empty type
list. Geometry validity, dimensions, finite coordinates and extents are checked
by the native spatial engine as well as the metadata validator.

`coverage_discrepancy` has a stable row ID and a natural uniqueness constraint
covering the area triple, interval, source/method, exact network identity and
setting, verified map tuple, scenario, metric support and stratum. Ratios and
denominator conservation are checked. Numeric measures each have their own
status; row-level quality cannot fill in absent performance or independence.

The four metrics have different denominators: evaluable individual tests,
original published-mean supports, Mesh Block population, and categorized surveyed
road metres. Their contracts prohibit interchangeability. An aggregate mean
cannot acquire an individual-test sampling interval.

Synthetic row examples and intentionally different boundary/missingness cases are
in `fixtures/connectivity/`. The independent Python oracle validates row
structure. Rust additionally verifies keys, eligible source/run ancestry,
declared cluster bounds, actual coverage metadata and scenario hashes.

See [the runtime guide](../../../docs/connectivity-runtime.md) for imports,
comparisons, report/export conditions and the native qualification commands.
