# Canonical data contracts — accepted 0.1.0

The approved shared catalogue is encoded in
[JSON Schema](../contracts/0.1.0/schema.json) and the
[key/measure catalogue](../contracts/0.1.0/catalogue.json). See
[format and validation boundaries](../contracts/0.1.0/README.md). TRACK-00 PR-1
qualified synthetic JSON row representations, explicit GeoParquet metadata and
relational invariants. PR-2 through PR-9 now qualify physical
Parquet/GeoParquet, bounded sources and native processing; see the
[completion receipt](./verification/track-00-completion.json). Track 01 has
accepted its two
[owned 0.1.0 contracts](../contracts/track-01/0.1.0/README.md), composed with
the unchanged shared contracts. Tracks 02 and 03 have accepted owned contracts
composed with the unchanged shared definitions. Track04 has accepted four owned
0.1.0 contracts plus native hazard/scenario qualification and independently
verified local reports. Its
[P1 review addendum](./verification/track-04/p1-review-fixes.json) and
[P4 report receipt](./verification/track-04/p4-disaster-report.json) preserve
subsequent fixes separately from the original contract evidence. Track05 is
complete and archived. Track06 has accepted
[outcome/exposure/estimand contracts](../contracts/track-06/0.1.0/README.md),
native source/panel qualification, qualified estimation and verified local
reports. It is completed and archived; the
[formal review](./verification/track-06-archive-review.json) supplements
unchanged historical phase evidence. DuckDB SQL type annotations describe
interchange semantics.

## 1. Rules shared by every table

- Every table has a declared grain and primary key and `schema_version TEXT`.
  Data rows explicitly carry nullable `source_release_id` and `run_id`, with at
  least one nonnull; derived crosswalks/routes require a run. Source-specific
  area, coverage-domain/prediction and facility rows require a source release.
  Source and run receipts use their own identities. Primary keys are unique
  within each immutable artifact bundle; IDs lacking a separate version field
  must be release-qualified when multiple source versions are combined. Raw
  publisher identifiers remain separate fields.
- `TEXT` identifiers retain leading zeroes. Never use names as geographic keys.
  Every area key is `(area_type, area_code, geography_version)`.
- `TIMESTAMPTZ` means UTC; local timezone is separately recorded where
  meaningful. Time intervals are `[start, end)`. Calendar, financial-year,
  quarterly, multi-year and instantaneous support have explicit `period_type`
  and `date_precision`.
- Units are part of the field name or a required enum: Hz, Mbps, ms, seconds,
  metres, square metres, persons, services, FTE, events or an explicitly
  defined rate denominator. Counts and rates cannot share an untyped `value`
  column.
- Numeric missingness uses SQL null plus a per-measure status (for example
  `fte_status`, `headcount_status`, `services_status`, `patients_status`,
  `upload_status` or `rtt_status`); a row-level `value_status` cannot replace
  these when measures differ. Allowed status values are `{observed, estimated,
  suppressed, unknown, not_collected, not_applicable, access_unavailable}`.
  Zero is valid data. Nulls never become zero by a default join or aggregation.
- Geography-native support and observation support are immutable. A derived
  area allocation retains `allocation_method` and uncertainty and is not
  relabelled as a direct observation.
- Geometry-bearing tables are GeoParquet `.parquet`, WKB at the root `geometry`
  column, explicit PROJJSON CRS and geometry types, x/y longitude/latitude or
  easting/northing. Core canonical geometry is 2D EPSG:7844. Nonspatial tables
  are ordinary Parquet.
- Canonical and projected geometries live in separate named artifacts. A
  `geometry` column never mixes CRSs. GeoParquet missing-CRS defaults are not
  permitted in this project. Source geometries remain unchanged in their raw
  snapshots.
  [GeoParquet specification](https://geoparquet.org/releases/v1.1.0/)
- Geometry repairs, dropped geometries and unmatched rows are reported with
  counts and reasons. An invalid or empty spatial geometry is quarantined
  rather than silently removed from the denominator.
- Every artifact carries a source/licence dependency manifest. Access and reuse
  permissions are distinct; a field being publicly visible does not prove bulk
  reuse rights.

## 2. Source and execution receipts

### `source_release` — one exact source release / asset

**PK:** `source_release_id TEXT`. Required: `source_id TEXT`, `publisher TEXT`,
`landing_url TEXT`, `asset_uri TEXT?`, `release_label TEXT`,
`retrieved_at TIMESTAMPTZ?`, `published_at TIMESTAMPTZ?`,
`observed_start TIMESTAMPTZ?`, `observed_end TIMESTAMPTZ?`,
`reference_period TEXT`, `date_precision TEXT`, `sha256 TEXT?`,
`source_crs TEXT?`, `native_geography TEXT`, `native_resolution TEXT`,
`licence_name TEXT`, `licence_url TEXT?`, `terms_sha256 TEXT?`,
`attribution TEXT`, `receipt_status TEXT` (`metadata_only`/`verified_asset`),
`analysis_eligibility TEXT` (`pending`/`eligible`/`conditional`/`ineligible`),
`analysis_eligibility_reason TEXT`, `access_status TEXT`, `reuse_status TEXT`,
`redistribution_status TEXT`, `evidence_url TEXT`, `limitations TEXT`.

Catalogue-only records have `receipt_status=metadata_only`; their asset
checksum and retrieval time are null. They cannot masquerade as downloaded
assets. Acquisition changes the receipt to `verified_asset` only after byte
hash and licence checks. A verified asset requires nonnull asset URI, SHA256
and retrieval timestamp plus admitted source terms. Only `verified_asset` with
`analysis_eligibility=eligible` can enter an analytical run;
conditional/pending/ineligible records remain unavailable, with their reason
retained. Never store tokens or signed URLs in a public receipt.

### `run_manifest` — one immutable analytical run

**PK:** `run_id TEXT`. Required: `created_at TIMESTAMPTZ`, `code_commit TEXT`,
`contract_versions JSON`, `inputs JSON` (release IDs, paths, byte hashes),
`outputs JSON` (paths, byte hashes and stable content hashes), `command TEXT`,
`parameters JSON`, `environment JSON`, `crs_operations JSON`,
`random_seed BIGINT?`, `network_mode TEXT`, `thread_policy TEXT`,
`quality_profile JSON`, `source_licence_report JSON`,
`validation_results JSON`, `feasibility_status TEXT`.

`quality_profile` records service,
upload/download/RTT/jitter/packet-loss/availability requirements and whether
each is measured, absent or scenario-only. Missing reliability measurements do
not imply a pass. The baseline video research scenario specifies upload >=5
Mbps and RTT <=100 ms; these two conditions alone are not a certificate of
clinical service reliability.

## 3. Spatial spine

- **Table / grain and PK** `area`: one area of one geography version; PK area
  key
  - **Required data fields (nullable fields end `?`)** `area_name TEXT`,
    `valid_from DATE`, `valid_to DATE?`, `publisher TEXT`,
    `boundary_version TEXT`, `source_release_id TEXT`, `is_spatial BOOLEAN`
  - **Geometry** MultiPolygon; null only for explicitly nonspatial statistical
    codes
  - **Invariants** Valid topology; no type/code/vintage collision; no data join
    on area name
- **Table / grain and PK** `area_crosswalk`: one source-to-target link; PK
  source key + target key + `weight_basis` + `reference_period`
  - **Required data fields (nullable fields end `?`)**
    `source_area_type/code/version TEXT`, `target_area_type/code/version TEXT`,
    `weight DOUBLE`, `weight_basis TEXT`, `reference_period TEXT`,
    `method TEXT`, `uncovered_weight DOUBLE`, `quality_status TEXT`
  - **Geometry** None
  - **Invariants** Weights in [0,1]; for each source key + target area
    type/version + basis/period, outgoing weights + one uncovered weight = 1
    within 1e-8; repeated residual fields must agree and are counted once;
    cannot sum mixed weight bases
- **Table / grain and PK** `population`: one area/population concept/reference;
  PK area key + `population_concept` + `reference_period`
  - **Required data fields (nullable fields end `?`)**
    `population_concept TEXT`, `reference_period TEXT`, `source_count BIGINT?`,
    `source_count_status TEXT`, `population_estimate DOUBLE?`,
    `population_estimate_status TEXT`, `value_status TEXT`,
    `allocation_method TEXT?`
  - **Geometry** None
  - **Invariants** Counts nonnegative; estimates nonnegative; usual residence
    vs enumeration/ERP distinguishable; fractional allocated persons not
    presented as observed counts
- **Table / grain and PK** `covariate`: area × variable × reference × stratum;
  PK that combination
  - **Required data fields (nullable fields end `?`)** `variable_id TEXT`,
    `reference_period TEXT`, `stratum_id TEXT`, `value DOUBLE?`, `unit TEXT`,
    `numerator DOUBLE?`, `denominator DOUBLE?`, `value_status TEXT`,
    `native_support TEXT`, `definition_version TEXT`
  - **Geometry** None
  - **Invariants** Denominator and rate definition explicit; suppression
    survives derivation; no individual inference
- **Table / grain and PK** `classification`: area × classification version; PK
  area key + `classification_id` + `classification_version` + `class_code`
  - **Required data fields (nullable fields end `?`)**
    `classification_id TEXT`, `classification_version TEXT`, `class_code TEXT`,
    `class_label TEXT?`, `assignment_method TEXT`, `assigned_weight DOUBLE?`,
    `value_status TEXT`
  - **Geometry** None
  - **Invariants** MMM integer1–7 only when provided by the relevant release;
    IRSD national vs state deciles distinct; multiple intersecting classes may
    require fractions; reserved `__unknown__` class_code means an unknown
    status, never a real MMM class

Supported area types: MB, SA1, SA2, SA3, SA4, LGA, IARE, ILOC, RA, PHN, PHA and
explicitly versioned health-service/administrative catchments where permitted.
MMM is a classification with a boundary/allocation release, not a parent of
SA1. PHN/PHA structures are not assumed perfectly nested in every ASGS vintage.

Population-weighted intersection uses `p(m,a)=P_m × area(m ∩ a)/area(m)` on the
eligible support, with the uniform-within-Mesh-Block assumption explicit. If a
defensible inhabited-land mask is available, use its denominator and record it;
never apply a mask without showing conservation and the changed assumption.
SA1/SA2 totals sum contributions without rounding until final display. Report
residual support rather than renormalising missing areas away. A finer H3 index
does not create more precise population observations.

Census uncertainty includes perturbation, nonresponse and representativeness;
it is not exhausted by numerical intersection precision. Zero-population land
can contribute geographic coverage, but not to a resident-weighted denominator.
Derive national deciles from the published classification, not an average of
local decile numbers.
[SEIFA methodology](https://www.abs.gov.au/methodologies/socio-economic-indexes-areas-seifa-australia-methodology/2021)

## 4. Coverage and infrastructure

### `coverage_domain` — the area within which a release can make a coverage claim

**PK:** `coverage_domain_id TEXT`; unique natural key
`(source_release_id, operator_id, technology, footprint_id)`. Fields:
`operator_id TEXT`, `technology TEXT`, `footprint_id TEXT`,
`is_exhaustive BOOLEAN?`, `domain_basis TEXT`,
`observed_start/end TIMESTAMPTZ?`, `geometry MultiPolygon`.

Outside a declared domain, or inside a nonexhaustive product where no feature
is present, status is unknown. Only an explicit complete-domain rule can derive
No Coverage from the complement of positive coverage. A coastal clip or
national boundary is not sufficient evidence of an exhaustive carrier product.

### `coverage_prediction` — one provider polygon, tier and release

**PK:** `coverage_feature_id TEXT`. Fields: `operator_id TEXT`,
`host_network_id TEXT`, `network_sharing_group TEXT?`, `brand_id TEXT?`,
`footprint_id TEXT`, `technology TEXT` (4G/5G/legacy explicit),
`service_type TEXT`, `coverage_regime TEXT`, `regime_evidence_url TEXT`,
`original_label TEXT`, `standard_tier TEXT?`, `source_threshold JSON?`,
`map_reference_date DATE?`, `publication_date DATE?`, `model_version TEXT?`,
`coverage_domain_id TEXT`, `indoor_outdoor TEXT`, `geometry MultiPolygon`.

`standard_tier` is `{good,moderate,basic,no_coverage}` only for documented
ACMA-standard products. It is null for legacy labels unless a separately
reviewed mapping is supplied. Unknown is a data status, not a fifth regulatory
tier. Preserve raw tier case/text.

Evaluate mutually exclusive tiers within an
operator/technology/footprint/release; dissolve duplicate features and resolve
nested coverage with a recorded rule to avoid double counting. Distinct
technologies and providers may legitimately overlap. Retail/wholesale
footprints are separately versioned. MVNOs sharing a host network are not
counted as separate host networks; distinct hosts are also not assumed
physically independent because of MOCN, co-location or common power/backhaul;
do not assume every MVNO has the host's whole retail footprint.

### Technical inventory and intervention tables

- **Table / PK** `radio_site` / `site_id`
  - **Required fields** `source_site_id TEXT`, `site_group_id TEXT?`,
    `operator_id TEXT?`, `position_accuracy_m DOUBLE?`, `site_status TEXT`,
    `valid_from/to DATE?`, `geometry Point`
  - **Key constraints** Licence location is not confirmed service; co-location
    grouping retains evidence/uncertainty; no natural-person client/contact
    details
- **Table / PK** `radio_transmitter` / `transmitter_id`
  - **Required fields** `site_id TEXT`, `licence_id TEXT`,
    `frequency_hz DOUBLE?`, `bandwidth_hz DOUBLE?`, `eirp_dbm DOUBLE?`,
    `antenna_height_m DOUBLE?`, `azimuth_deg DOUBLE?`, `downtilt_deg DOUBLE?`,
    `parameter_status JSON` (map of each nullable parameter field to the shared
    status enum), `valid_from/to DATE?`
  - **Key constraints** Hz positive; azimuth in [0,360); missing power/antenna
    values remain null; licence conditions not live-cell telemetry
- **Table / PK** `intervention` / `intervention_id`
  - **Required fields** `program_id TEXT`, `round_id TEXT?`,
    `funded_site_id TEXT`, `operator_id TEXT?`, `site_id TEXT?`,
    `award_date DATE?`, `construction_date DATE?`, `commissioned_date DATE?`,
    `service_start_date DATE?`, `date_precision TEXT`, `status TEXT`,
    `status_evidence_url TEXT`, `position_accuracy_m DOUBLE?`,
    `geometry Point?`
  - **Key constraints** Award, construction, on-air and activation distinct; no
    treatment date manufactured from funding; unknown exact date can be an
    interval in supplemental fields

Register/client privacy and licence restrictions apply before ingestion and
export, not just to reports.
[ACMA RRL terms](https://www.acma.gov.au/radiocomms-licence-data)

## 5. Routing and service receipts

- **Table / grain and PK** `road_edge`: directed graph edge; PK
  `graph_version, edge_id`
  - **Required fields** `from_node TEXT`, `to_node TEXT`, `osm_way_id TEXT`,
    `length_m DOUBLE`, `duration_s DOUBLE?`, `access_class TEXT`,
    `surface TEXT?`, `ferry BOOLEAN`, `seasonal_status TEXT`,
    `speed_source TEXT`, `profile_hash TEXT`
  - **Geometry and invariants** LineString; lengths >=0; turn
    restrictions/connectivity retained; missing speed/access flagged
- **Table / grain and PK** `route_time`: origin to facility under a scenario;
  PK `graph_version, origin_id, facility_id, facility_version, scenario_id,
  profile_hash`
  - **Required fields** `duration_s DOUBLE?`, `distance_m DOUBLE?`,
    `route_status TEXT`, `origin_snap_distance_m DOUBLE?`,
    `destination_snap_distance_m DOUBLE?`, `closure_set_hash TEXT?`
  - **Geometry and invariants** Optional LineString; null for
    `unreachable`/`unknown`, never 0; direction and profile explicit
- **Table / grain and PK** `facility`: source-defined service site; PK
  `facility_id, facility_version`
  - **Required fields** `source_facility_id TEXT`, `source_service_id TEXT`,
    `source_location_id TEXT`, `service_type TEXT`, `capability_code TEXT?`,
    `capability_status TEXT`, `telehealth_modality TEXT?`,
    `opening_hours TEXT?`, `hours_status TEXT`, `operational_status TEXT`,
    `verification_date DATE?`, `location_accuracy_m DOUBLE?`, `geometry Point`
  - **Geometry and invariants** TRACK-02 owns import; facility_id identifies a
    service at a location, facility_version identifies its validity/coordinate
    revision; a point does not imply 24-hour service, workforce or emergency
    capacity; no confidential sites exposed
- **Table / grain and PK** `workforce_area`: area/profession/period; PK area
  key + `profession` + `role` + `employment_basis` + `reference_period`
  - **Required fields** `profession TEXT`, `role TEXT`, `headcount DOUBLE?`,
    `headcount_status TEXT`, `fte DOUBLE?`, `fte_status TEXT`,
    `employment_basis TEXT`, `value_status TEXT`, `native_support TEXT`
  - **Geometry and invariants** Area FTE not assigned to individual facilities
    without evidence; resident/provider practice geographies distinguished
- **Table / grain and PK** `service_use_area`: area/modality/item group/period;
  PK area key + `modality` + `item_group` + `reference_period` +
  `residence_or_provider_basis`
  - **Required fields** `services BIGINT?`, `services_status TEXT`,
    `patients BIGINT?`, `patients_status TEXT`, `denominator DOUBLE?`,
    `modality TEXT`, `residence_or_provider_basis TEXT`,
    `item_definition_version TEXT`, `value_status TEXT`
  - **Geometry and invariants** Patients vs services distinct;
    audio/video/in-person item definitions time-versioned; no invented
    modality-by-geography cross-tab

OSRM is invoked locally through its native addon; any hazard-specific edge
restriction is incorporated into a versioned scenario graph/profile and route
recomputation. Arbitrary closures are not assumed to be an existing public API
option. Network access time excludes dispatch, scene time, clinical
stabilisation, aircraft availability and queueing unless separately evidenced.

## 6. Analytical result extensions

Each owned schema declares its exact natural key, run/source provenance,
evidence/method fields, numeric measures/statuses, population support and
limitations. Those fields are not forced into one generic result shape; the
schema and key/measure catalogue are authoritative.

| Owner | Additional inputs | Output contract | Definition authority |
| --- | --- | --- | --- |
| TRACK-01 | `connectivity_observation` | `coverage_discrepancy` | Accepted 0.1.0 [schema](../contracts/track-01/0.1.0/schema.json), [catalogue](../contracts/track-01/0.1.0/catalogue.json) and [spec](./archive/track_01_coverage_discrepancy_20261214/spec.md) |
| TRACK-02 | Accepted shared `facility`, `workforce_area`, `service_use_area`; owned `care_origin` | `care_access` | Accepted 0.1.0 [schema](../contracts/track-02/0.1.0/schema.json), [catalogue](../contracts/track-02/0.1.0/catalogue.json) and [spec](./archive/track_02_care_access_20261214/spec.md) |
| TRACK-03 | `crash_event` | `corridor_risk`, `corridor_area_allocation` | [Spec](./archive/track_03_emergency_corridors_20261214/spec.md) |
| TRACK-04 | `hazard_extent`, `infrastructure_dependency`; `outage_event` contract with real-source adapter deferred | `isolation_scenario` | Accepted 0.1.0 [schema](../contracts/track-04/0.1.0/schema.json), [catalogue](../contracts/track-04/0.1.0/catalogue.json) and [spec](./archive/track_04_disaster_continuity_20261214/spec.md) |
| TRACK-05 | `terrain_tile`, `building` | `indoor_viability` | [Spec](./archive/track_05_indoor_reception_20261214/spec.md) |
| TRACK-06 | `outcome_panel`, `exposure_panel` | `event_study_estimate` | [Spec](./archive/track_06_intervention_outcomes_20261214/spec.md) |

The `corridor_risk` contract reports predicted multi-host coverage gap or
observed failed tests at recorded locations/times; it cannot assert zero
triple-zero reachability. `indoor_viability` is a proxy/scenario unless
independent indoor measurements calibrate its probability.
`event_study_estimate` stays unavailable if treatment timing, longitudinal
outcome support or comparison design fails feasibility checks.

## 7. Acceptance examples for the shared contract

These acceptance cases drive the
[synthetic fixtures](../fixtures/contracts/README.md) and executable checks.
Geometric overlay, host-network aggregation and actual Parquet integration
remain with their owning later slices; fixed-reference geometry and relational
cases are exercised in PR-1.

Fixture — Expected result

- **MB with 100 residents split by equal-area 25%/75% target intersections** —
  Allocations 25 and 75; sum100; origin reference/vintage retained
- **Same MB with only 90% mapped support** — 90 allocated and 10 unallocated;
  no rescaling to100 in observed target areas
- Source code `00123` occurs in two ASGS versions — Two distinct area keys;
  join without version rejected
- **Same host has two MVNO brands** — Distinct-host count1, not2; physical
  independence remains a separate evidenced attribute
- **Positive footprint absent in a release whose completeness is unknown** —
  `value_status=unknown`; cannot manufacture No Coverage
- **Same coverage has nested Good and Moderate polygons** — Population counted
  once per host/technology/footprint/time after documented tier partitioning
- **Suppressed count and explicit zero** — Null/suppressed remains distinct
  from0/observed in output
- **Route has no legal graph path** — Null duration with unreachable status,
  never a zero-minute trip
- **Source says EPSG3577 but metadata labels GDA2020** — Contract rejection
  before spatial overlay
- **Source published September2026 describes January2026 carrier predictions**
  — `carrier_legacy`, not inferred `acma_2026`

The [spatial reference fixture](../fixtures/contracts/spatial-reference.json)
freezes independently evaluated ellipsoidal Albers coordinates and exact
rectangle areas. Its forward/inverse checks use EPSG:7844 and the approved
EPSG:9473 with explicit XY mapping; no production normalisation or overlay path
is claimed from these fixture checks.

## 8. Executable clarifications in version 0.1.0

- Numeric missingness is per measure, including numerator/denominator, position
  accuracy, routing times/distances/snap distances and classification weights.
  Fields with no earlier status name use `<full_field_name>_status`; the
  catalogue lists every exact mapping. RRL uses `parameter_status.<parameter>`.
  A summary `value_status` never replaces these fields.
- Every reference-period row explicitly records `period_type` and
  `date_precision`. Date-time values are UTC. Validity/observation intervals
  are half-open and have increasing endpoints.
- `area_crosswalk` uses full `source_geography_version` and
  `target_geography_version` field names. It conserves mass separately for each
  source key, target geography type/version, basis and reference period.
  Different target geographies do not share a denominator.
- Facility versions include `valid_from` and nullable `valid_to`. A reachable
  route may have zero time/distance at a colocated origin and destination. An
  unreachable route uses null values with `not_applicable` status; an unknown
  route uses null values with `unknown` status.
- Intervention date intervals preserve uncertain timing as
  `{event,start,end,date_precision}`. One event cannot simultaneously claim an
  exact date and an interval. Funding alone never supplies service activation.
- Run inputs/outputs, tool versions, CRS operations, quality requirements and
  licence/validation records have typed nested contracts. Only the documented
  `parameters` map is intentionally extensible. The synthetic example manifest
  is not a claim that a production run occurred.
- Ordinary Parquet and binary WKB remain the production interchange. Hex WKB is
  only the explicit JSON-fixture representation. Structural metadata validation
  does not establish byte integrity, actual Parquet physical typing, complete
  source rights or analytical validity.

The PR-1 review also requires row/run provenance agreement and a one-to-one
licence report for the run's input sources, preserving the receipt's
eligibility, reuse, redistribution and attribution fields. A run used to
explain canonical rows must declare input sources. All JSON numbers must be
finite in the interchange numeric range; BIGINT fields additionally enforce
signed 64-bit bounds. Malformed envelopes return structured failure reports.
See the [acceptance receipt](./verification/track-00-pr-1.json).

## 9. Track04 accepted semantic boundary

The four owned tables have 45/42/33/80 fields respectively.
`isolation_scenario` retains 20 numeric measures with separate statuses, exact
native area/origin support and baseline/scenario definitions. Any missing
source population leaves full population-dependent totals null while retaining
`partial_known_population` and `unknown_population_origins`; observed zero is
valid. Method applicability comes first, so exposure-only losses remain
null/not_applicable even if population is missing.

Mobile and ground loss mean newly lost baseline availability/eligible access.
Their joint count is an intersection, with logical lower/upper bounds rather
than probabilities or confidence intervals. Dependency groups distinguish
required groups from alternatives and preserve incomplete topology. The
qualified shared backup-duration model requires complete required any-of pairs
of grid/backup leaves and explicit timing/load/restoration assumptions.

Physical P3 outputs are `isolation_scenario.parquet` and
`infrastructure_dependency.parquet`, with explicit GeoParquet metadata even
when the dependency table is empty. The accepted public pilot has empty hosts
and edges; it does not imply zero service loss. Report/source licence policies
do not change these data contracts. See the
[P3 receipt](./verification/track-04/p3-disaster-analysis.json).
