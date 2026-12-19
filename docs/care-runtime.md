# Local care-access runtime

The production implementation is Rust. GDAL, PROJ, DuckDB Spatial and OSRM
perform the native spatial and routing operations; Python qualification drivers
construct inputs and inspect actual CLI outputs. The accepted platform is the
pinned Linux x86_64 runtime used by the foundation. Hosted CI checks Rust and
contracts; it does not independently qualify another native runtime.

## Four commands

```bash
dhe --runtime runtime.local.json --offline care import --job hospital-job.json \
  --output hospital-run
dhe --runtime runtime.local.json --offline care origins --job origins-job.json \
  --output origins-run
dhe --runtime runtime.local.json --offline run --job routing-job.json --output route-run
dhe --runtime runtime.local.json --offline care access --job access-job.json \
  --output access-run
dhe --runtime runtime.local.json --offline care report --job report-job.json \
  --output report-run
dhe --runtime runtime.local.json --offline manifest verify --input report-run/manifest.json
```

Each job declares `operation`, `assets`, `dependencies` and `parameters`.
Inputs are local files; dependency bundles have exact SHA256 values. Output
directories must be new. Failed candidates never publish a partial output. Run
identity binds source, dependency, code, runtime and scenario settings. A
manifest verifies hashes and execution lineage; it is not a licence or
clinical-validity certificate.

### Facility import

Use `operation: care-import`, asset roles `hospitals`, `locations` and
`mapping`, no analytical dependencies, and
`parameters: {"selected_codes": ["H0494"]}`. Location and mapping assets are
paired; source coordinates with unqualified datum remain raw. The currently
qualified public terms snapshots are pinned. Changed terms or contradictory
licence/redistribution/attribution metadata require source requalification.

The independently usable output contains `facility` rows, `admission.json`,
physical Parquet and a manifest. Closed or unlocated records retain their
admission history. See [source admission](track-02-sources.md) and the
[owned contracts](../contracts/track-02/0.1.0/README.md).

### Population origins and native routing

`care-origins` consumes verified population/area dependencies, with no new
assets. Select `area_type`, `geography_version`, explicit `area_codes`,
`population_concept`, `reference_period`, `population_basis` (`source_count` or
`population_estimate`) and `origin_method` (`point_on_surface` or `centroid`).
Each selected native area yields one declared representative point with
sampling weight1. Unknown population remains unavailable; source integers are
bounded before floating conversion. A centroid can lie outside a multipart area
and is disclosed as such.

The shared `route` operation accepts explicit `care_origin_ids` and exact
`facility_versions` from these dependency bundles. Alternatively, its original
qualified points-asset interface remains supported. Do not supply both
mechanisms. It preserves original OSRM source/profile/helper and CRS-operation
receipts, graph/scenario identity, direction and turn restrictions, snap bounds
and unknown/unreachable distinctions. It never substitutes straight-line travel
or a public routing service. The bounded road inventory uses batched native
geometry operations and indexed canonical row merges.

### Access settings and estimand

`care-access` consumes verified origin, route, facility, coverage and optional
crosswalk/context bundles. Declare exact graph/profile/route-scenario
identities, service type, facility versions, date, population grain, origin
method, snap bound, threshold and coverage definition. The
[frozen eight-scenario protocol](../conductor/protocols/track-02-fnq-hospital-20261215-v1.json)
is a complete real-source configuration example. The
[native qualification driver](../tests/qualify_care_access.py) supplies
synthetic examples with independent expected answers.

Thresholds are strictly `>1800` or `>3600` seconds. Coverage concern is
`Basic`/`No coverage`, with an optional `Moderate` sensitivity, from explicitly
compatible standard tiers. The full
source/operator/host/footprint/technology/regime/date tuple must match. Legacy,
absent or conflicting tiers remain unknown. Missing candidates make the minimum
travel time unknown; a known legal-path failure remains unreachable. No
eligible facility means unknown access.

Opening-hours policy is `reported_status` or `verified_24h`; freshness can
require a maximum age since actual facility verification. Unknown hours or
verification dates do not pass the corresponding requirement. Source upload
dates do not satisfy freshness. Facility validity and exact version identity
remain separate controls.

The six disjoint categories are joint concern, travel only, coverage only,
neither, unknown and unreachable. Their sum is the known selected population.
Separate diagnostic marginals can overlap and must not be added. Both
joint/evaluable and joint/total fractions retain their denominators; zero
denominators are unavailable. If any selected origin population is missing,
aggregate counts/fractions are unavailable and any known subtotal is explicitly
partial. All denominators describe admitted selected-origin support and
declared allocation, not automatically all residents of the reporting polygon.

Crosswalks allocate counts with declared basis/vintage/period and disclose
uncovered mass, including entirely zero-weight destinations. Optional
workforce, utilization, classifications and covariates join only at their exact
released area/time grain. FTE is separate from headcount, services from
patients, and telephone from video. This does not create observed small-area
patient outcomes.

### Method binding and local reports

An optional `protocol` object contains an absolute local path and exact SHA256.
If supplied, the declared scenario must exactly match normalized scientific
settings. The exact method document is copied into the output artifact closure.
Missing binding is labelled a local unqualified method. A matched document
proves byte-bound declared settings; the separate dated Git freeze establishes
the ordering of this project's real demonstration.

`care-report` takes verified access dependencies and parameters `title`,
`research_question`, `population`, `period`, `use_scope`, `export_geometry` and
optional `output_licence_url`. Default `use_scope` is `local_review`, with
geometry disabled and no output redistribution licence. It produces Markdown,
aggregate CSV, source-licence JSON and a portable manifest. Producing-run
identity is preserved. Optional physical GeoParquet requires a supported
explicit redistribution purpose and compatible source terms.

Reports compare30/60minute thresholds only when producing-input identity and
all other scientific controls match. Unknown and unreachable mass must stay
fixed; lower thresholds cannot have fewer joint flags. Changed profile, origin,
eligibility or coverage definitions remain separate sensitivities. The native
synthetic oracle produces50 versus20 joint flags,90 evaluable and30 unknown
among120 people.

## Qualification and limits

The real demonstration selects two2021 Mesh Blocks and Cairns Hospital from the
five admitted hospital locations. It uses a bounded local2026 OSM network and
a2025 carrier-legacy prediction. It is mixed-vintage, hospital-only and
incomplete at the reporting-area population level. It does not estimate
contemporary regional/national prevalence, GP/pharmacy access, appointment
availability, emergency response, observed connectivity, video readiness or
prescribing safety.

`tests/qualify_care_public.py --prepare-protocol` reads identifiers and hashes
to create a new immutable protocol before the first empirical
origin/routing/access run. Execution without that flag uses the Rust CLI for
every analytical operation, checks the exact graph hashes, runs eight scenarios
and verifies byte-identical portable replay and the outer manifest. Original
staged source assets and all native runtimes must remain available locally for
full verification.

Run the importer, origin, access and report qualification drivers with a frozen
built executable and pinned runtime. Keep their receipts distinct from
source-metadata checks and from hosted CI. Accepted evidence, remaining source
limits and clean integrated verification are indexed by the
[Track02 plan](../conductor/archive/track_02_care_access_20261214/plan.md).
