# Local disaster-scenario runtime

Track04 imports a bounded historical fire-vector source and computes local
exposure and conditional infrastructure scenarios. All four bounded slices are
accepted. The requested formal review adds the input and uncertainty checks
below; archive and receiving status are recorded in the dated review receipt.
This guide separates source admission, analysis, report qualification and later
scientific work. Rust handles admission, contracts and provenance; GDAL/PROJ,
DuckDB Spatial and the shared OSRM producer handle native spatial and route
operations. Use the pinned Linux environment described in
[Foundation runtime](foundation-runtime.md). Source acquisition is a separate
step; analysis reads local, hash-verified files with networking disabled.

## Qualification boundary

The [P1 receipt](../conductor/verification/track-04/p1-contracts.json) records
accepted contracts, 37 independent Python checks and 74 CLI comparisons. It
does not claim native geometry qualification. The
[P2 receipt](../conductor/verification/track-04/p2-hazard-import.json) records
55 native importer checks: 44 synthetic and 11 public. Its clean executable was
built from `537251a6110db7b15995a23827d4400338dc0481`.

The [P3 receipt](../conductor/verification/track-04/p3-disaster-analysis.json)
records clean source `252c2ce38343b2e884026dad4a665603b2336bd9`, executable
SHA256 `ee170d5a4a0ff83a0c01ba8e05a4a8eea37bd8a3e1deb96a6b4bb358873d7cff`, 143
Rust tests and 38 native checks. All 49 producing manifests (48 distinct run
IDs plus retained replay) match that clean code/binary. The separately frozen
public pilot and native spatial oracle also passed. The separate
[P4 receipt](../conductor/verification/track-04/p4-disaster-report.json)
records 24 native report checks (21 synthetic/negative and 3 public), 160 Rust
tests, formatting and Clippy with warnings denied; its native tests use the
exact accepted producers. See [completion evidence](track-04-completion.md).

Exposure-only permits `required_host_ids: []`. Conditional scenarios require a
nonempty selection, and every supplied identity must be distinct and nonblank.
The native positive exposure and negative conditional controls passed. Empty
host selection means the mobile-service universe was not assessed; no host is
invented.

## Jobs and commands

Every job has `operation`, `assets`, `dependencies` and `parameters`. An asset
includes its local `path`, complete `source_release` receipt and `terms_path`
when terms are separate. A dependency identifies an exact canonical
`bundle.json` and SHA256. Preserve its producing manifest, ancestor
source/terms files and private artifacts. Use a new output directory for every
run.

- **Operation** `disaster-import-hazard`
  - **CLI alias** `disaster import-hazard`
  - **Inputs and scope** One `fires` asset; the qualified GA response, terms
    and fixed datum-operation parameters
- **Operation** `disaster-analyse`
  - **CLI alias** `disaster analyse`
  - **Inputs and scope** Required `protocol`, optional explicitly labelled
    `assumptions`, and canonical dependencies selected by exact keys
- **Operation** `disaster-report`
  - **CLI alias** `disaster report`
  - **Inputs and scope** Required `protocol`; direct verified analysis
    producers; `analysis_run_ids`, `baseline_scenario_id`, `report_title`

The importer, analysis and report aliases are qualified in their respective
accepted builds. The generic `run --job` command dispatches the same operation
names. These examples assume reviewed jobs and the appropriate qualified
executable:

```sh
dhe --runtime runtime.local.json --offline disaster import-hazard \
  --job jobs/fire-import.json --output runs/fire-import
dhe --runtime runtime.local.json --offline disaster analyse \
  --job jobs/exposure.json --output runs/exposure
dhe --runtime runtime.local.json --offline disaster report \
  --job jobs/report.json --output runs/report
dhe --runtime runtime.local.json --offline manifest verify \
  --input runs/report/manifest.json
```

The GA importer preserves all 19 original selected features in its audit and
admits 15; three invalid geometries and one reversed interval are excluded
without repair or date swapping. It performs the reviewed EPSG:8048 conversion
from GDA94/EPSG:4283 to GDA2020/EPSG:7844. Half-open source intervals may end
exactly at the product end, but may not start at that excluded endpoint or
extend beyond it. Source boundary and operational time precision remain
unknown. See [source admission](track-04-sources.md) for the exact cohort,
rights and hashes.

## Freeze the scientific settings

The protocol shape is
`{protocol_id, created_at, scope, scenarios:[{scenario_id, settings}]}`. The
selected `settings` must equal the original job's complete parameter object.
Matching bytes establish declared settings; they do not establish prospective
preregistration.

Setting group — Required decisions

- **Evidence and time** — `evidence_mode`, scenario interval,
  `temporal_alignment`, exact `hazard_refs`, `hazard_time_rule`
- **Population** — Exact `origin_ids`, optional `origin_run_id`, concept,
  reference period, population basis and origin method
- **Exposure** — `origin_hazard_intersection` or
  `declared_serving_asset_context`; explicit typed `exposure_assets`
- **Infrastructure** — Host selection, coverage release/regime, dependency
  version/scenario, assumption and failure-model identities
- **Facilities** — Exact declared bundle SHA in `facility_receipt_id`, facility
  ID/version pairs, service/capability/date/hours/freshness controls
- **Routing** — Baseline/disrupted graph, profile and scenario identities;
  threshold in seconds, snap bound, route-change basis
- **Vulnerability** — Exact native covariate variable, period, definition and
  stratum selectors, or an empty list

`same_period_evidence` requires source population support containing the
scenario and qualified hazard overlap with that window. Use
`mixed_vintage_declared_scenario` for historical footprints combined with other
population or infrastructure vintages. `selected_historical_footprints`
describes membership in selected historical extents, not continuously active
hazard during the scenario.

## Interpret exposure and new loss separately

`hazard_exposure_screening` reports native intersections with the selected
admitted footprints. Loss, outage-duration and person-hour fields remain null
with `not_applicable` statuses. It cannot assign a failure model or certify
route loss. An origin outside the selected footprints is not proven free of
every hazard.

`conditional_infrastructure_scenario` requires explicit assumptions and a
failure-model identity. For each origin, new loss is **baseline availability
AND NOT disrupted availability**. Existing baseline deficits remain separate. A
known baseline failure contributes zero new loss; unknown baseline availability
can produce a lower/upper interval. Joint mobile/ground loss is their
intersection, never the sum of the two counts. These are logical evidence
bounds, not confidence intervals or independent failure probabilities. Fixed
broadband, satellite, Wi-Fi calling and household power are not established by
this result.

### Graph and backup preconditions

Conditional jobs must bind every selected `required_host_ids` entry through the
hashed assumptions asset's `host_service_bindings`. Each binding names an
explicitly assumed versioned service node, or has `service_asset: null` with
`evidence_state: unknown` and a reason. Known bindings must cover the reachable
service nodes; missing bindings, unmatched hosts and unversioned service nodes
reject. Several hosts may share one service node without implying independence.
Any explicitly unknown host binding makes mobile baseline and disrupted
availability unknown and cannot use the uniform backup model. Historical
accepted outputs retain their original producer identity; rerunning a
conditional job with the reviewed executable requires these explicit bindings.

All required dependency groups must hold. Within a group, `all_of` requires
every member and `any_of` requires one. A known false member determines
`all_of`; a known true member determines `any_of`. Otherwise incomplete
membership remains unknown. Empty/disconnected graphs do not prove failure.
Preserve versioned typed edges, validity, common-failure groups and evidence
states; no nearest-neighbour serving/backhaul link is created. Direct origin
availability may support baseline only. Disrupted mobile state must follow the
serving graph.

The first backup model assumes one shared outage start, fixed load, no recharge
and a stated restoration interval. Grid and backup targets must be leaves
paired exactly within complete, required `any_of` power groups. An unbacked
branch, `all_of` power group, upstream target dependency or additional failure
mechanism is outside this model.

With all inputs in seconds, duration bounds are `max(0, grid - backup_upper)`
through `max(0, grid - backup_lower)`. Sixteen hours of grid loss and twelve
hours of backup give four conditional outage hours; 75 people newly losing
mobile access give 300 person-hours. Eight hours with twelve hours of backup
give zero. These are stipulated calculations, not measured battery endurance.
Do not add durations across areas. The outage upper bound cannot exceed the
actual scenario interval. Person-hours cannot exceed supported lost-mobile
population multiplied by the supported duration. Unknown mobile/ground and
joint counts must be feasible under the per-origin three-valued outcome
partition; independent marginal bounds cannot certify an impossible overlap.

### Routes, missing mass and native vulnerability

Ground eligibility requires an eligible exact facility version and a finite
directed route within the threshold, with acceptable known snaps. A
hospital-ground point or a source label not_marked_closed does not establish an
emergency entrance, staffing or clinical readiness. Unknown and unreachable
stay distinct. `closures_only_same_static_graph` requires matching original OSM
bytes, base/helper profile identities and hashes, algorithm, and native tool
pins; its closure set may only grow. Comparable finite routes cannot improve
after closures. Model changes require `declared_route_model_change`.
`not_assessed` keeps route-change measures unassessed, including within
conditional scenarios.

Every consumed native route must also resolve to its direct verified producer,
original hashed job and native query input. Origin IDs must bind to the
selected canonical population point, and destination ID/version/geometry must
match exactly. Qualified point inputs are compared after the declared native
CRS operation with a `1e-9` degree computational tolerance; this is not a
source-accuracy claim. A reused origin label at a different point cannot
certify access for the original population.

Any missing selected-origin population makes full population-dependent totals
unknown. `partial_known_population` remains a labelled subtotal, and observed
zero remains zero. Applicability is evaluated first: exposure-only loss fields
stay not applicable even when population is incomplete. Do not aggregate
different geographic vintages or overlapping strata as unique people.

Vulnerability union bounds require exact native person-count marginals with
matching period, area triple and denominator. For marginals 20 and 30 within 40
people, the supported union is 30–40: `max(marginals)` to
`min(population, sum(marginals))`. These counts do not reweight losses or
create finer observations. Missing or incompatible denominators leave the
bounds unavailable.

## Evidence and local reports

Analysis preserves `disaster-origin-evidence.json`,
`disaster-exposure-evidence.json`, `disaster-assumption-evidence.json` and a
sorted `disaster-scientific-projection.json`, alongside canonical tables and
the shared manifest. Reports require the exact direct analysis producers,
verify those artifacts and independently recompute population, new-loss,
duration and vulnerability bounds.

`report/` contains `report.md`, `summary.json`, `scenarios.csv`,
`source-licences.json` and its portable manifest. Markdown includes
exposed-population bounds and actual scenario/population periods. CSV includes
all 20 exported numeric measures with their per-measure statuses, partial known
population and missing-origin count. The safe asset summary counts geometric
intersections separately from assessed positive/negative/unknown exposure and
verifies exact frozen object membership. The count-only summary omits object
identifiers; the portable report omits geometry, origin/event coordinates and
network topology while retaining exact facility/version IDs as provenance.
These behaviours passed the separate P4 native gate. Authored titles and cell
text are escaped for Markdown, including HTML and link syntax; canonical JSON
and scientific CSV values retain their original semantics. `local-map/map.html`
stays outside that directory and is hashed by the parent run; it displays exact
reporting-area polygons in a nonmetric geographic view, with text equivalents
and no external resources. It is an analytical area view, not evacuation or
dispatch guidance.

The report uses fixed `local_review` rights handling. A portable directory is a
packaging boundary, not redistribution permission. ODbL,
conditional/no-derivatives terms and attribution remain in the source-licence
report; no output licence or automatic publication is supplied. The scientific
state remains `conditional_and_exposure_scenarios_not_empirically_validated`
until a separate observed-validation method and admitted evidence support a
different claim.

## Qualified public exposure example

The frozen `TRACK04_FNQ_HISTORICAL_FIRE_EXPOSURE_V2` protocol has SHA256
`5cc2f248fc7f88fc1c49c29cddd45b22ef66c4a4073e2e76f481ec726fdf4cda`. Its job
SHA256 is `fbae0bf6b007b21d1464e7876f051e25d0fd98be5950157b6717f665aec3ef45`.
The complete source/ancestor/terms closure is recorded in the P3 receipt;
relocation requires restoring exactly those bytes and manifests, not editing
the original receipt paths or hashes.

Selected support was frozen before metrics: two native ASGS2021 Mesh Block
origins (94 and observed zero), five admitted hospital-ground points and 110
directed road rows intersecting those Mesh Blocks. The GA cohort contributes 15
admitted historical features from the original 19-feature response. None of the
117 objects intersects those features. Independent native source-Parquet
intersections agree, and replay preserves scientific projection SHA256
`690783b3c3e710896adbdd8813549c2212612c29baa92d7e4f77face6f866be3`.

This is `mixed_vintage_declared_scenario` with
`selected_historical_footprints`, representative population support and unknown
operational hazard timing. It is not a regional fire census or observed
household exposure. The physical dependency table contains zero rows; host
selection is empty. Mobile/ground/joint losses, outage duration, person-hours
and route change are null/not_applicable. The 94-person unknown
scenario-outcome mass is not zero loss. Facilities have no inferred clinical
capability. Report compilation and source acquisition are separate from that
accepted analysis.

## Reproducible evidence and preservation

Keep the original source bytes, terms snapshots, protocol/job, ancestor
manifests and native artifacts outside Git with their recorded hashes. Source
code, contracts, synthetic fixtures and bounded qualification summaries belong
in Git. Verify a completed run with
`manifest verify --input <output>/manifest.json`; `--run` is not the report
interface. No `disaster import-outages` or retrospective `disaster validate`
command has been implemented. Use the actual job-based aliases above.

Original failed drivers and rejected source/protocol candidates remain separate
evidence. Do not rewrite old manifests to assign a newer build, relabel an
unknown as negative, or treat receiving CI as a native public replay. Final P4
acceptance and the
[completion receipt](../conductor/verification/track-04-completion.json) retain
the original completion boundary; the subsequent formal review and archive
receipt records lifecycle changes separately.
