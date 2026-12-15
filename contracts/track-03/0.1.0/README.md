# Track03 contract extension 0.1.0

This extension adds `crash_event`, `corridor_risk` and the nonspatial
`corridor_area_allocation` table. It does not replace or alter a shared0.1.0
definition. The executable field dictionary is [schema.json](schema.json);
[catalogue.json](catalogue.json) declares primary keys, foreign keys, unique
grains, geometry types and each measure/status pair.

## Identity, geometry and missing values

| Table | Row identity | Physical representation |
| --- | --- | --- |
| `crash_event` | `(source_release_id, source_crash_id)` | Nullable Point; retained source ID is text, including leading zeroes |
| `corridor_risk` | `corridor_id`, plus the declared run/scenario/segment/window/coverage/graph/profile/facility-receipt unique grain | LineString for a homogeneous physical road subsegment |
| `corridor_area_allocation` | `(corridor_id, area_type, area_code, geography_version)` | Ordinary Parquet with no geometry column |

Canonical geometries are2D EPSG:7844 with explicit longitude/latitude ordering,
binary WKB and full GeoParquet CRS metadata. The JSON fixture uses WKB hexadecimal
solely as an interchange representation. Metadata and WKB validity do not prove
native point matching, length calculation or route computation. Those are
separate runtime qualification gates.

`observed` and `estimated` measures require a non-null numeric or Boolean value.
`suppressed`, `unknown`, `not_collected`, `not_applicable` and
`access_unavailable` require null. Counts are non-negative64-bit integers; no
missing sentinel is a count. Durations are seconds, lengths/coordinate accuracy
and snap distances are metres, and traffic exposure is vehicle-kilometres.
Fractional allocation weights are dimensionless. Area identity is the complete
`area_type/area_code/geography_version` triple; a source area name is not a code.

## Crash time and severity

An imported Queensland month is a half-open calendar envelope. For example,
`2025-02` becomes `[2025-02-01T00:00:00Z,2025-03-01T00:00:00Z)`, with
`time_basis=calendar_month_envelope_utc_encoding_not_incident_time`,
`time_status=estimated` and `source_timezone=null`. These boundaries encode
calendar support; they do not assert an occurrence day, occurrence instant or
publisher timezone. A year-only record uses the equivalent calendar-year
encoding. Raw year/month/day/weekday/hour/timestamp fields remain separately
visible. A monthly event may only enter a window that contains its full support.

`fatalities_reporting_cutoff` and `hospitalised_reporting_cutoff` are inclusive
calendar dates. `within_reporting_window` is a period-support statement, not a
finality claim; `revision_status` remains separate. Source records can be
`may_be_revised` despite meeting both cutoffs. Unknown time cannot certify a
complete reporting window.

`fatal_crash_count` counts distinct crash identities with fatal evidence;
`fatalities` counts people. Queensland's `hospitalised_casualties` retains the
publisher's **sent-to-hospital** definition, not a verified admission or a
harmonised serious-injury definition. `total_casualties` is the publisher total,
not an assumed sum of deaths and hospitalised casualties. One fatal crash with
two deaths therefore contributes1fatal crash and2fatalities.

Missing, invalid or unsupported coordinates have null geometry. The importer
may keep such candidates only in its nonspatial admission audit; it must retain
the source record and exclusion reason rather than invent a point. Decimal
coordinate precision does not establish positional accuracy.

## Host and road support

Each physical parent road has one canonical `parent_edge_id` and a nonempty set
of admitted directed `parent_edge_aliases`. Children cover the parent fraction
interval exactly once and conserve the recorded parent length within
`length_tolerance_m`. Coverage boundaries and fixed-spacing sampling create
children; they do not multiply parent road length.

`host_evidence` contains exactly one entry per `required_host_ids` member. Brands
are labels beneath hosts. `available_host_lower` counts distinct confirmed
covered hosts; `available_host_upper` adds hosts with unknown reception. A known
positive host establishes `predicted_any_host_coverage`. With no positive host,
any unknown member requires `reception_state=unknown`. Known no-host coverage
requires explicit no-coverage features or a qualified exhaustive domain for
every required host; absence from an ordinary map is not evidence of no service.

Every child has an explicit, conserved covered/uncovered/unknown length
partition. Unknown reception length is separate from known uncovered length.
Documented RAN group evidence can show two hosts share one RAN group. It cannot
establish independent power, backhaul or disaster resilience. Unknown RAN
grouping remains null, never the number of carrier labels.

`matched_crash_refs` retains the composite source/crash identities used for a
segment's counts. Each selected crash can be assigned at most once per scenario
and analysis support. This prevents split boundaries, repeated coordinates and
opposite road directions from duplicating a crash. These internal references
must be excluded from a shareable aggregate report. Coordinates and crash IDs
are not part of the aggregate reporting interface.

## Route support, exposure and allocation

Known route outcomes require an explicit origin, confirmed required capability
receipt, exact graph/profile/scenario identities and qualified snap distances.
`reachable` has finite seconds and strict `duration_s>1800` / `>3600` flags.
`unreachable` has null duration/flags with `not_applicable` statuses. Unknown
capability or unqualified route support remains `unknown`, never unreachable.
The separate capability receipt binds exact facility version and source hash;
it does not modify the shared facility record or establish real-time readiness.

`fixed_spacing_midpoint` records the positive spacing and an explicit midpoint
origin for each child no longer than that spacing. `constant_synthetic` is only
for an explicitly synthetic input; it is not an empirical route estimator.
Road-sample travel times do not represent crash-origin travel or ambulance and
clinical response times. Those limits must remain in the analysis/report.

A rate requires positive, admitted traffic vehicle-kilometres on the same
spatial and temporal support. The two supported numerators are distinct crashes
and source total casualties. Missing/zero exposure yields no numeric rate;
population or road length cannot silently substitute as the denominator.

Area allocation is a separate table. Within each target geography, overlap
weights plus a consistent uncovered residual sum to1; overlap lengths equal
weights times segment length. Allocation does not imply that a whole area's
nonlinear context applies to each road or crash.

## Validation boundary and known answers

The composed schema supplies closed field shapes and missingness/route-state
guards. `src/corridor_contracts.rs::validate` is called after shared structural
and foreign-key validation. It adds source/run closure, host bounds, retained
feature/domain references, exact casualty sums, crash-assignment uniqueness,
parent/child length conservation and allocation conservation. It does not
rebuild source-specific coverage semantics or capability evidence, or replace
native geometry/routing validation.

The project-authored [fixture](../../../fixtures/corridor/minimal.json) has
10km across2/3/5km physical roads, routes20/45minutes/unreachable, one fatal crash
with2deaths, a two-brand/one-host example and a two-host/one-RAN example. At30
minutes the known no-host/slow-route intersection is3km; at60minutes it is0km.
Another5km has unknown reception and remains separately unreachable. Independent
expected arithmetic is in [expectations.json](../../../fixtures/corridor/expectations.json).

The Python reference suite is deliberately independent of the Rust validator
and native analysis. Native lengths, intersections, snapping, OSRM, real source
admission, deterministic replay and report privacy are later qualification
requirements; passing this contract fixture makes none of those claims.
