# TRACK-04 specification — Disaster healthcare continuity

## Implementation status and bounded acceptance

All four bounded implementation slices are accepted in their separate [receipts](../../verification/track-04/). The [P4 local report](../../verification/track-04/p4-disaster-report.json) passed 24 native checks, and the [completion receipt](../../verification/track-04-completion.json) records completed status. The track is reviewed and archived.

The implemented modes are `hazard_exposure_screening` and `conditional_infrastructure_scenario`. A real carrier-outage importer, retrospective observed-outage comparison and raster import are later source/method work; their contract examples are not evidence of implementation. Exact field names, statuses, keys and geometry are authoritative in the composed [schema/catalogue](../../../contracts/track-04/0.1.0/README.md), not in the earlier illustrative field dictionary below.

The public exposure pilot retains the complete 19-feature GA source response, admits 15 valid historical features and audits four exclusions. It uses two native ASGS2021 Mesh Block origins with populations 94 and observed zero, five hospital-ground points and 110 directed road-context rows. Native intersections find no overlap with any of the 15 admitted footprints. All loss/duration/person-hour/route-change methods remain null/not_applicable, with an empty host selection and empty physical dependency table. The result does not establish regional hazard absence, household exposure, working connectivity or clinical readiness.

See [completion scope](../../../docs/track-04-completion.md), [runtime](../../../docs/disaster-runtime.md) and [follow-ons](./follow-ons.md).

## Overview and research question

**GAP-04:** Climate hazard, power-outage resilience and disaster healthcare continuity.

Under documented natural-hazard and infrastructure-failure scenarios, which populations could lose mobile connectivity, ground access to appropriate healthcare, or both? How does the result change when shared RAN, backhaul, power, backup duration and road/facility availability are uncertain?

**Policy hypothesis:** Infrastructure concentration and overlapping transport/communications hazards can increase vulnerability for older people living alone, people needing assistance and people with chronic conditions. This is a conditional planning hypothesis; a tower intersecting a hazard footprint is not an observed outage or measured failure probability.

## Scope and dependency boundary

National contracts with an accepted bounded Queensland historical-fire vector pilot. Implemented vector operations, graph evaluation and reports run locally from frozen source snapshots; raster adapters remain deferred. No cloud GIS processing, browser computation or external LLM API.

Consumes TRACK-00 `source_release`, `run_manifest`, `area`, `area_crosswalk`, `population`, `covariate`, `classification`, `coverage_prediction`, `radio_site`, `radio_transmitter`, `intervention`, `road_edge`, `route_time`; all area references use `(area_type, area_code, geography_version)`. TRACK-02-PR-2 provides `facility` keyed by `(facility_id, facility_version)` with service/capability evidence; `route_time` preserves that facility version. `coverage_regime` is `carrier_legacy`, `acma_2026` or `unknown`. No dependency on TRACK-03. Shared imports/routing remain in their existing owners.

Three analysis modes remain distinct:

1. **Observed retrospective outage — deferred:** a later admitted source and validated method would associate published outage intervals and coarse affected geography with compatible hazard observations and healthcare access. This supports ecological comparisons, not a declaration that every premise inside a named postcode was offline.
2. **Hazard exposure screening — implemented:** report exposed sites, roads/facilities and overlapping population vulnerability without assigning an asset failure.
3. **Conditional infrastructure scenario — implemented:** evaluate declared asset failures and backup/restore assumptions only over documented or explicitly assumed serving/dependency links. Incomplete topology yields uncertainty/bounds, not invented links or definitive outage predictions.

## Authoritative source mapping

The original candidate-source audit was reviewed on 14 December 2026. GA historical-fire source bytes were subsequently admitted and qualified; see [source admission](../../../docs/track-04-sources.md). Other listed hazard/outage candidates retain their individual metadata-only or existing shared-track status. No real carrier-outage or raster source has been imported by Track04.

| Source ID and primary entry point | Resolution/cadence | Admission and interpretation |
|---|---|---|
| `DEA_WATER_LANDSAT` — [DEA Water Observations](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-landsat/) | 30 m, 1986-present, daily processing; multiple native UTM CRSs. | CC-BY 4.0. Wet/dry/invalid observations are separate; cloudy/no-data is not dry. Observation is not flood depth or return-period probability. |
| `DEA_WATER_SENTINEL_NRT` — [Sentinel-2 NRT](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-sentinel-2-nrt/) | 10 m, March 2023-present, daily processing. | CC-BY 4.0; explicitly provisional, unvalidated and unknown accuracy. Preserve product quality and acquisition time. |
| `GA_FIRE_HISTORY` — [national portal](https://digital.atlas.gov.au/pages/8b124790a8f54ccd9b3288288e21cfd2), [official historical metadata](https://www.arcgis.com/sharing/rest/content/items/8f7e2ae98cdd40feacfc06e001615243/info/metadata/metadata.xml?format=default&output=html) | Jurisdictional polygons, July 2020–June 2025, as-needed updates, GDA94; accuracy depends on capture method. | CC-BY 4.0. Prescribed burns/unplanned fires separate; NT layer differs, cross-border duplicates possible. Historical burns are not prospective hazard probabilities. |
| `DEA_BURNT_AREA_HISTORICAL` — [provisional burnt-area product](https://knowledge.dea.ga.gov.au/data/product/dea-burnt-area-characteristic-layers-sentinel-2-near-real-time/) | 10 m, July 2021–August 2023; **no further updates**. | CC-BY 4.0. Historical optional corroboration only; its name must not classify it as a current feed. |
| `QLD_BUSHFIRE_PRONE` — [Queensland series](https://www.data.qld.gov.au/dataset/bushfire-prone-area-queensland-series), [QFD use](https://www.fire.qld.gov.au/compliance-and-planning/bushfire-planning/brc) | Regional planning polygons; non-regular; per-pack scale/version to verify. | CC-BY 4.0 stated, but catalogue directs contact/QSpatial for some packs. Verify actual downloadable asset and currency before admission. |
| `GA_TCHA18` — [GA TCHA](https://www.ga.gov.au/scientific-topics/community-safety/data-and-products/tcha), [derived dataset](https://pid.geoscience.gov.au/dataset/ga/130944), [official metadata](https://www.arcgis.com/sharing/rest/content/items/28dc9bad0eb24177838f14cbdef721f7/info/metadata/metadata.xml?format=default&output=html) | Versioned cyclone-wind recurrence-interval layers; derived extent approximately 5–35°S; resolution from selected asset metadata. | CC-BY 4.0 on verified metadata. Not a live cyclone/storm-surge product; preserve event/AEP/scenario distinctions. Do not infer newer releases from nominal cadence. |
| `QLD_STORM_TIDE` — [storm-tide series](https://www.data.qld.gov.au/dataset/storm-tide-queensland-series) | High/medium hazard polygons; version 4 advertised, non-regular. | CC-BY 4.0. Includes projected impacts to 2100: retain horizon/scenario and avoid treating future hazard as observed inundation. |
| `ACMA_RRL_LICENSE` — [technical-site licence/download](https://www.acma.gov.au/radiocomms-licence-data) | Current register, full CSV ZIP and daily differences. | Consume TRACK-00-PR-7. Bespoke licence, no client personal/contact fields. Frequency/site authorisation does not prove active service, serving footprint or battery runtime. |
| `INFRA_MNHP` — [Mobile Network Hardening Program](https://www.infrastructure.gov.au/media-communications/phone/mobile-network-hardening-program) | Project/site lists and quarterly map; battery/generator/transmission/physical-hardening interventions. | Consume admitted TRACK-00-PR-8 intervention evidence. Programme targets, completed installations and verified operational runtime are separate states; asset terms require confirmation. |
| `ACMA_OUTAGE_REGISTER_RULES` — [current requirements](https://www.acma.gov.au/industry-rules-outage-registers), [commencement](https://www.acma.gov.au/articles/2026-03/telcos-required-publish-outage-registers-30-june) | Public downloadable CSVs required from 30 June 2026 for qualifying outages resolved from 31 March 2026. | Start/end/duration, areas, services and cause/weather flag; visibility qualifiers, revisions and supply-chain duplicates. This is selective reporting, not every outage or tower state. |
| `TELSTRA_OUTAGE_REGISTER`, `OPTUS_OUTAGE_REGISTER`, `TPG_OUTAGE_REGISTER` — [Telstra](https://www.telstra.com.au/outages/outage-register), [Optus](https://www.optus.com.au/living-network/service-status/national-outage-register), [Vodafone/TPG](https://www.vodafone.com.au/network/status/outage-register) | Historical event registers; geography often town/postcode rather than engineering footprint. | Public access/export verified; carrier-specific reuse terms still need admission. Keep provider vs responsible network, raw duration and timezone fields; missing cause/location stays unknown. |
| `AEIC_ENERGY_SOURCES` — [official infrastructure directory](https://www.aeic.gov.au/energy-infrastructure-locations) | Links to GA/AEMO power-asset maps; source-specific cadence. | Static infrastructure candidate; full feeder-to-tower/backhaul dependency graph not verified. Spatial proximity is not a dependency. |
| Shared Census/coverage/roads/facilities | TRACK-00-PR-3–P9; TRACK-02-PR-2. | Dated population, disability/need-for-assistance, chronic conditions and older-alone covariates. Groups overlap; no patient-level inference. |

The [ACCC Mobile Infrastructure Report 2026](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026) includes TPG access via Optus–TPG MOCN. Multiple host IDs therefore do not establish independent RAN/backhaul/power. Preserve documented common-failure groups and unknown physical independence.

## Canonical output contracts

Canonical vector geometry is EPSG:7844. Area derivatives use the approved Australian Albers CRS in a separate artifact with a real datum transform. Physical lengths use geodesic calculations or a documented local MGA2020 zone; an Albers-distance approximation requires a quantified tolerance. Travel times use the directed network. Raster inputs remain immutable native grid assets with CRS, resolution, quality masks and checksums in `source_release`; avoid converting national rasters into billions of table rows. Only bounded validated footprints enter the vector table.

### `hazard_extent`

**Grain/key:** source release × hazard observation/event/scenario × feature/grid asset. Fields include geometry or referenced raster asset, hazard type, evidence kind (`observed_extent`, `susceptibility`, `probabilistic`, `scenario`), observation/validity intervals, horizon/AEP when applicable, severity units, quality/no-data, native resolution/capture uncertainty, fire type when applicable and provenance. Unknown/invalid is never the safe state. Projected future scenarios never share an observed-event label.

### `outage_event`

**Grain/key:** carrier source release × provider outage reference. Fields: provider and responsible network, source event ID, start/end/timezone/time precision, computed duration seconds plus raw reported duration, nullable affected-service counts with missingness per service/measure, service types, cause/weather flag, affected-area references and spatial precision, first/last publication, duplicate/common-event evidence and source receipt. Affected areas can be a list of full `(area_type, area_code, geography_version)` keys; a coarse envelope is explicitly an overbound, not a precise outage footprint. Unknown counts are not zero.

### `infrastructure_dependency`

**Grain/key:** versioned dependency edge × evidence/scenario. Fields: typed upstream/downstream asset references; relation (serving coverage, RAN, backhaul, grid, backup or access); evidence state (`known`, `assumed`, `unknown`); common-failure group; relation logic (`required`, `alternative`); valid interval; topology-completeness status; assumption/scenario ID; nullable backup-duration interval in seconds; source/run receipt. Assumed links require a scenario ID; known links require primary evidence. An incomplete graph's disconnection is unknown service state, not proof of failure. No nearest-neighbour serving or fibre links are invented.

### `isolation_scenario`

**Grain/key:** scenario/run × `(area_type, area_code, geography_version)` × service/access threshold × vulnerability stratum. Fields: evidence mode; baseline and scenario population denominators; mobile-loss lower/upper counts; new-ground-access-loss lower/upper counts; intersection lower/upper counts; travel-time change on comparable reachable routes; unknown population; scenario/restore/backup assumptions; source/quality provenance. Each nullable measure has its own missingness/reason, with facility-version and coverage-regime receipts retained. `mobile_and_road_isolated` is not automatically total healthcare isolation because fixed broadband, satellite, Wi-Fi calling and household power are separate unmeasured modalities.

## Method and invariants

### Typed field dictionary and dependency logic

The following is the original abbreviated field guide. The implemented [0.1.0 schema and catalogue](../../../contracts/track-04/0.1.0/README.md) govern exact field names, nullable types and keys. In particular, the implemented raw outage field is `reported_duration_raw`, and `isolation_scenario` includes explicit native-origin support, baseline/new-loss and partial-mass fields. All nullable numeric measures carry an independent `<field>_status TEXT` using the shared status enum. Counts of observed events are BIGINT; allocated population and scenario bounds are DOUBLE. Nonspatial records use ordinary Parquet; only explicit vector exports use GeoParquet.

| Table | Executable grain and principal nullable measures |
| --- | --- |
| `hazard_extent` | Source release × hazard identity × feature identity; 45 fields; nullable EPSG:7844 MultiPolygon or admitted raster reference; event/feature identity, time precision, severity/AEP, native resolution and accuracy remain explicit |
| `outage_event` | Source release × provider outage reference; 42 fields; nullable geometry with native spatial-support description; elapsed seconds, raw duration, affected counts and statuses. No real carrier adapter is claimed |
| `infrastructure_dependency` | Dependency version × edge identity; 33 fields; typed upstream/downstream versions, group rule/completeness, evidence/scenario/assumption references and nullable LineString |
| `isolation_scenario` | Run × scenario × full native area key × service × threshold × vulnerability stratum; 80 fields, including 20 numeric measures/status pairs, exact origin support, partial known mass and missing-origin count; exact shared-area MultiPolygon |

Every lower/upper measure is a separate nullable numeric field with its own status. Baseline/scenario totals are null when selected source population is incomplete; an observed zero remains zero. Event times use UTC; source-local timezone is retained. Bounds must be ordered, nonnegative and no larger than their eligible population. A hazard record must reference an admitted raster or have valid vector geometry. Observed extents cannot carry a future-scenario evidence label.

An asset's availability requires **all required dependency groups** to be satisfied. Within a group, `all_of` requires all members and `any_of` requires one. Alternatives from different groups cannot substitute for each other. Thus `RAN AND (grid OR battery) AND (backhaul A OR backhaul B)` uses separate RAN, power and backhaul groups. Group rule is consistent for all edges in a group. Unknown or incomplete membership remains unknown unless the result is already determined by known true/false members. Shared failure-group assumptions apply across the affected assets; different operator IDs do not imply independent probabilities.

The duration fixture must convert a 10-hour grid outage and 4-hour backup to 36,000 seconds and 14,400 seconds before calculating 21,600 seconds (6 hours) of the stipulated mobile outage. It is a scenario calculation, not evidence of a site's actual battery life.

For origin j with population p(j), let M(j,s) be newly lost mobile availability (baseline available AND scenario unavailable), and R(j,s) newly lost eligible directed ground access under the declared threshold. Existing baseline deficits are reported separately; unknown baseline does not become an assumed connection. Report sum p(j)M(j,s), sum p(j)R(j,s), and sum p(j)M(j,s)R(j,s) separately. The third is an intersection, not the sum of two risks. Unknown serving/dependency/route facts propagate to lower/upper bounds and an unknown denominator. Any population interpolation uses the foundation's validated weights and preserves mass; fine geometry does not create fine-resolution health observations.

Apply hazard exposure first; apply failure only through observed evidence or a declared scenario. Convert all input durations to seconds. The bounded simplified model requires grid/backup leaves paired exactly within complete required `any_of` power groups, a common start, stipulated load/recharge/restoration assumptions and no additional failure mechanism. For a specified grid outage and evidenced/assumed backup, the simplified window is `mobile_outage_duration_s = max(0, grid_outage_duration_s - backup_duration_s)`. Preserve any raw hours separately and report recharge, load and restoration assumptions. Shared sites, MOCN RAN, common backhaul and grid links fail together when the same scenario targets their shared asset. Independent-failure probabilities are not assigned merely because carriers differ.

Directed routing excludes declared closed edges/facilities and respects one-way, ferry, seasonal and capability constraints. Removing edges cannot improve static shortest-path reachability. Do not infer road closure from a broad water polygon without the chosen closure rule, uncertainty and structure elevation evidence.

Keep event timestamps, weather windows, population vintage and coverage regime aligned. Use observed outage registers for a separately named retrospective association/validation arm, respecting selective thresholds and coarse spatial reporting. Overlapping vulnerability groups are reported separately or with supported union bounds, never summed as distinct people.

## Acceptance criteria and out of scope

- [x] Distinguish exposure and stipulated failure in accepted P1–P3 outputs; observed-outage mode remains unavailable.
- [x] Preserve incomplete-topology uncertainty, shared infrastructure and non-independent carrier failures.
- [x] Enforce temporal/CRS/licence/quality provenance and population conservation.
- [x] Pass the [plan's](./plan.md) bounded P1–P3 numerical examples, separately from public exposure and report acceptance.
- [x] Qualify the local report, including exact producer/protocol checks, missingness, aggregate-only privacy and source rights. The separate [P4 native receipt](../../verification/track-04/p4-disaster-report.json) preserves actual results and clean build identity.

The approved bounded implementation does not provide operational dispatch/evacuation guidance, real-time life-safety decisions, invented fibre/grid topology, clinical outcome causation, patient-level inference, default probabilistic failure rates or automatic publication. Observed validation and further sources remain explicit follow-ons. P4 acceptance completes only the bounded implementation; the track is reviewed and archived.
