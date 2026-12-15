# TRACK-03 specification — Emergency retrieval and road corridors

**Implementation status:** all four bounded slices and final review are accepted. Final source `e8bc478` passes 19 native report checks and the six-scenario public report. Receiving delivery and archival are recorded separately. The source-specific limits below remain part of the acceptance boundary.

## Overview and research question

**GAP-03:** Emergency retrieval, road-corridor blackspots and trauma/acute-care vulnerability.

Which highway and arterial-road segments combine recorded fatal or hospitalised-injury crash burden, long modelled ground access to an appropriate emergency facility, and evidence of gaps across terrestrial mobile carriers? How do those intersections vary by geography, road class, infrastructure vintage and source completeness?

**Policy hypothesis:** Some rural and remote corridors have overlapping transport and communications disadvantages that warrant investigation or infrastructure prioritisation. This is an ecological planning hypothesis; association cannot establish that mobile reception caused a crash, delayed treatment or worsened survival.

The headline is **modelled multi-network reception gap**, not verified inability to call Triple Zero. Government guidance explains emergency camp-on to another available carrier; ACMA also describes core-network and wilting requirements. Ordinary coverage polygons alone cannot establish emergency-call success. See [emergency calling](https://www.infrastructure.gov.au/media-communications/phone/triple-zero/how-call-triple-zero-000) and [ACMA outage/camp-on guidance](https://www.acma.gov.au/access-emergency-call-service-during-network-outages-faqs-industry).

## Scope and dependencies

The national aggregate design remains a future source-specific extension. The implemented first case is the qualified bounded Queensland geocoded pilot. Additional jurisdictions are admitted with their own injury definitions and release windows. All processing and routing is local/CLI.

Shared TRACK-00 contracts: `source_release`, `run_manifest`, `area`, `area_crosswalk`, `population`, `classification`, `coverage_prediction`, `radio_site`, `radio_transmitter`, `intervention`, `road_edge`, `route_time`. All area references use `(area_type, area_code, geography_version)`. TRACK-02-PR-2 supplies `facility` keyed by `(facility_id, facility_version)`, including location, service type, capability status and provenance; `route_time` retains `facility_version`. A facility point never implies staffed emergency capacity.

This track owns `crash_event`, `corridor_risk` and the separate nonspatial `corridor_area_allocation` table. It reuses routing and facility imports; TRACK-04 is not a dependency. Optional RFDS inventories must not block the ground-access pilot.

## Authoritative source mapping

The table preserves the original source-design map reviewed on 14 December 2026. Actual admission is now narrower and explicit: the complete returned Cairns Region/2025 Queensland CKAN response is acquired and qualified (435 crashes), with shared graph/facility/context dependencies and a separately reviewed Cairns emergency-capability mapping. Other candidate families below are not implied to be ingested. The [P2 receipt](../../verification/track-03/p2-crash-import.json) and [P3 receipt](../../verification/track-03/p3-corridor-analysis.json) govern actual hashes, rights and scope.

| Source ID and primary entry point | Spatial/temporal grain and cadence | Admission limits |
|---|---|---|
| `QTM_CRASHES` — [Queensland crash data](https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads), [location resource](https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads/resource/e88943c0-5968-4972-a15f-38e120d72ec0) | Crash points and casualty counts; explicitly GDA2020; non-regular releases and fatal/non-fatal reporting lags. | CC-BY 4.0. Preserve time precision, revisions and injury definitions. Hospitalised does not automatically equal a nationally standardised serious-injury definition. |
| `BITRE_ARDD` — [catalogue](https://catalogue.data.infrastructure.gov.au/dataset/australian-road-deaths-database), [data hub](https://datahub.roadsafety.gov.au/reporting/monthly-road-deaths) | National monthly fatalities; 2021 RA/SA4/LGA and road type, no lat/lon in December 2025 dictionary. | Aggregate reference only. Each row is a death; distinct Crash ID counts crashes. Separate fatal-crash CSV ceased May 2025, but crash counts remain derivable. Catalogue CC Attribution version requires asset confirmation. |
| `VIC_CRASHES` — [Transport Victoria](https://opendata.transport.vic.gov.au/dataset/victoria-road-crash-data) | Accident and Node lat/lon tables; monthly with seven-month lag; 2012 onward. | Candidate next jurisdiction. Verify asset licence and severity definitions; no national completeness claim. |
| `INFRA_MBSP_LAYER` — [funded layer](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1), [programme](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program) | National points, EPSG:4326, 2015-current, quarterly; stated suitable scale 1:500,000. | Consume TRACK-00-PR-8. Funding, Site_Status and string Completion_Date are not verified commissioning. [Catalogue](https://catalogue.data.infrastructure.gov.au/dataset/rdh-mobileblackspotprogram) supplies no licence; establish an asset-specific reuse basis. |
| `INFRA_RRAMP` — [Regional Roads Australia Mobile Program](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/regional-roads-australia-mobile-program) | National programme and state pilots; milestone updates. | No universal operational-point extract verified. Approved records enter the shared intervention contract. |
| `ACMA_RRL_LICENSE` — [RRL download/terms](https://www.acma.gov.au/radiocomms-licence-data) | Technical site/device/frequency records; current full download and daily changes. | TRACK-00-PR-7 technical-only fields; bespoke licence, not CC-BY. Omit licensee client personal/contact data. A licensed assignment is not proof of active service. |
| `RFNSA_PORTAL` — [RFNSA](https://www.rfnsa.com.au/) | Public site search separates active/proposed technology. | No verified bulk export/licence. Optional corroboration pending rights; no scraper planned. |
| `QLD_EMERGENCY_FACILITIES` — [catalogue](https://www.data.qld.gov.au/dataset/built-features-queensland-series), [point service](https://services1.arcgis.com/0BLakgVcDpWpuh4i/ArcGIS/rest/services/emergency_services_facilities_point/FeatureServer) | Generalised emergency-facility points, GDA2020; non-regular. | CC-BY 4.0. Use through TRACK-02-PR-2 with capability validation. Historical QAS 2017 coordinates do not establish current staffing or response times. |
| `RFDS_RETRIEVAL` — [RFDS Queensland](https://www.flyingdoctor.org.au/qld/what-we-do/aeromedical-retrieval/) | Published base/service/airstrip context; no complete open dispatch network verified. | Public airstrip location does not establish RFDS use, runway suitability, weather availability or response time. |
| Shared coverage / roads / geography | TRACK-00-PR-3–P9: dated carrier polygons, ASGS/health classifications, local OSM/OSRM receipts. | Exact licence and vintage, including ODbL obligations. Carrier service availability is distinct from independent physical infrastructure. |

The former GA [National HealthDirect Health Facilities service](https://services.ga.gov.au/gis/rest/services/National_HealthDirect_Health_Facilities/MapServer) carries a 30 November 2026 decommissioning notice; replacement Health Services access is government-only and excludes hospitals/aged care. TRACK-02 owns the durable replacement decision.

The [ACCC Mobile Infrastructure Report 2026](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026) includes TPG access through the Optus–TPG MOCN. Distinct host-network IDs are therefore not proof of independent RAN, backhaul or power. Preserve shared-infrastructure group evidence and leave independence unknown where unverified.

## Canonical output contracts

GeoParquet with declared CRS and queryable DuckDB schemas; shared schema/provenance rules apply. Geographic geometry is normalised to EPSG:7844 using a real datum transformation. Area derivatives use the approved Australian Albers CRS. Physical lengths use geodesic calculations or a documented local MGA2020 zone; an Albers-distance approximation requires a quantified local tolerance. Travel time comes from the directed graph, never straight-line distance. Native CRS must not be relabelled.

### `crash_event`

**Key/grain:** one jurisdictional crash per `source_release_id + source_crash_id`, with identifiers preserved as strings. Fatality-grain national input is explicitly grouped by Crash ID for aggregate counts, never force-geocoded.

Required fields: source key, jurisdiction, reference interval and time precision, point or full area key, coordinate precision/uncertainty, severity-definition version, nullable non-negative fatality/hospitalised-casualty counts, completeness/revision state and provenance. Each nullable measure has its own `<measure>_status`; one global flag cannot represent a known fatality count and an unknown hospitalised count. Do not invent a day from year/month/hour/weekday fields. Unknown, suppressed and source sentinels such as -9 remain documented missingness, not zero.

Point-to-road matching needs a justified tolerance; ambiguous candidates remain flagged. Missing coordinates are valid evidence of incomplete coverage, not an invitation to manufacture a point.

### `corridor_risk`

**Key/grain:** road subsegment × crash window × coverage-release set × route profile × facility receipt. Segmentation must conserve the parent line's length within the shared tolerance.

Required fields: segment/parent IDs; length; available-host count bounds; shared-infrastructure group/independence evidence; reception state; `coverage_regime` (`carrier_legacy`, `acma_2026`, `unknown`); covered/uncovered/unknown shares; distinct crash and separate casualty counts with per-measure missingness; `(facility_id, facility_version)` and capability receipt; nullable route time; `route_status` (`reachable`, `unreachable`, `unknown`); >30/>60-minute flags; full area key/population context; uncertainty/completeness; source/run IDs. Optional traffic exposure carries its source, unit, time interval and its own missingness state.

`reception_state` is `predicted_any_host_coverage`, `predicted_no_host_coverage`, or `unknown`. The second requires complete explicit no-coverage evidence for all relevant carrier services over that segment/time. Missing carriers, polygons or map extent remain unknown. MVNO brands sharing one host do not increase the available-host count; distinct hosts sharing RAN may increase service count while retaining one physical failure group. The table name does not authorise a risk-rate claim: without compatible vehicle-km exposure, report burden/counts.

## Mathematical and spatial method

### Implemented typed field dictionary

The executable contracts are [schema.json](../../../contracts/track-03/0.1.0/schema.json), [catalogue.json](../../../contracts/track-03/0.1.0/catalogue.json) and their [contract notes](../../../contracts/track-03/0.1.0/README.md). They supersede the bootstrap field sketch and are the authority for required fields, closed enums and per-measure statuses. String identifiers preserve leading zeroes. Native UTC-encoded calendar envelopes do not invent occurrence timestamps.

| Table | Actual key and support | Physical output |
|---|---|---|
| `crash_event` | PK `(source_release_id, source_crash_id)`; source crash grain, original severity/time fields, separate casualty counts/statuses, completeness and revision state; source-only missing-location evidence retained outside the located import | `crash_event.parquet`, Point GeoParquet; the schema permits nullable geometry, while this adapter emits located rows only and preserves exclusions in local evidence |
| `corridor_risk` | PK `corridor_id`; unique natural grain `(run_id, scenario_id, segment_id, crash_window_id, coverage_release_set_id, graph_version, profile_hash, facility_receipt_id)`; graph-qualified physical parent/aliases and exact facility version | `corridor_risk.parquet`, LineString GeoParquet |
| `corridor_area_allocation` | PK `(corridor_id, area_type, area_code, geography_version)`; explicit length, overlap/uncovered weights and allocation method; no arbitrary single area assignment | `corridor_area_allocation.parquet`, ordinary nonspatial Parquet |

Every nullable numeric or Boolean measure retains its own status. `matched_crash_refs` exists for local canonical integrity and single counting, but is excluded from the aggregate report. Canonical geometry is EPSG:7844; physical length and matching operations record their actual native engines and CRS paths.

For source rows without a defensible coordinate, preserve a nonspatial Parquet evidence/rejection record; admit to the point GeoParquet only with `location_status=located`. Do not force an area-grain observation into a point. Corridor outputs are GeoParquet; event counts are BIGINT and allocated population context, when present, is DOUBLE. Area allocations are separate `corridor_id × (area_type,area_code,geography_version)` records, retaining `segment_id`, with `overlap_weight DOUBLE` rather than a single arbitrary area for a boundary-crossing segment.

`route_status` is `reachable`, `unreachable` or `unknown`. An unknown facility receipt or snap cannot certify unreachable status. Route durations are nonnegative seconds; threshold flags are null unless their comparison is supported. Coverage lengths are mutually exclusive and sum to segment length within tolerance. Host lower/upper bounds are ordered, and carrier service count never implies physical independence.

For each segment s, L(s) is validated length, N(s)=1 only for complete modelled no-host coverage, and U(s)=1 for unknown reception. Report separate sums of L(s)N(s) and L(s)U(s). For thresholds tau = 30 and 60 minutes, T(s) is directed travel time to the nearest facility with the required confirmed service. Report the N(s) intersection with T(s)>tau, and separate unreachable/unknown route strata. Never coerce unknown to covered or unreachable to a large finite travel time.

Every route time binds to an explicit routable origin. Crash-access summaries use eligible matched crash origins. Road-length summaries must use declared subsegment endpoint bounds or a fixed sampling rule with spacing recorded; a single centroid time cannot silently classify an entire long road. Mixed threshold intervals remain bounded/unknown until resolved. Numerical fixtures deliberately assign constant subsegment travel times.

Count unique crash IDs after spatial/temporal eligibility; sum deaths separately. With a compatible traffic exposure E(s), rates can be reported per million vehicle-km. Zero/unknown exposure produces an undefined rate. Resident population is not a substitute traffic denominator.

Freeze coverage/service/crash vintages and keep pre-/post-30-June-2026 model regimes separate. H3 may accelerate candidate selection, but exact geometry and graph connectivity determine final attribution. Cell centroids cannot replace road-boundary intersections.

Sensitivity covers road matching, coordinate and coverage-boundary uncertainty, travel speeds, ferry/seasonal/access restrictions, source lags and missing carriers. Stratify by road class, geography, remoteness/MMM and study window. Emergency call success, ambulance dispatch and RFDS flight/transfer times require evidence beyond these inputs.

## Functional requirements and acceptance criteria

- [x] Preserve predicted, measured, unknown and operationally verified evidence separately.
- [x] Reuse shared imports/routing and exact facility receipts; no circular dependencies.
- [x] Report length, crash burden, casualties and access with explicit denominators/completeness.
- [x] Reject unsupported commissioning, injury-equivalence, physical-independence or emergency-call claims.
- [x] Reproduce the numerical cases in the [plan](./plan.md) locally from frozen inputs.
- [x] Emit an attributed CLI report and machine-readable output with visible source omissions.

## Non-functional requirements and out of scope

Rust-first thin orchestration of shared local DuckDB Spatial/GDAL/OSRM; stable IDs, deterministic sorting, bounded memory and immutable source receipts. Restricted sources remain unadmitted optional inputs.

This implementation remains a bounded local research workflow. It provides no real-time navigation, dispatch advice, test Triple Zero calls, patient-level linkage, inferred aircraft response times, invented BITRE points or causal claims about injury outcomes. Architecture approval and implementation authorisation are recorded in Conductor; final review is accepted, and root records receiving delivery and archival separately.

## Implemented command and report boundary

`dhe --runtime runtime.local.json --offline corridor import-crashes|analyse|report --job <job.json> --output <new-directory>` consumes explicit frozen jobs. `dhe contracts validate --fixture emergency-corridor-small` checks the independent contract fixture, and `dhe --runtime runtime.local.json --offline manifest verify --input <manifest.json>` checks full local receipt/output closure. The original proposed `corridor validate --run` interface is superseded by these implemented validators.

The report is fixed to `local_review` and emits five aggregate files under `report/`; its parent bundle remains local audit evidence. No raw crash IDs, coordinates, geometry or raw engineering identities appear in the portable report. ODbL, conditional CC BY-ND and all source attributions remain visible; numeric CSV does not bypass rights. No redistribution or publication is performed.

The report-scale correction fully validates every dependency and geometry before retaining only referenced road rows; it preserves all-road conflict checks and exact producing outcomes. Its final clean 19-check native gate and six-producer report both pass; [the native receipt](../../verification/track-03/p4-report-native.json) and [six-scenario receipt](../../verification/track-03/p4-six-scenario-report.json) preserve the actual proof.

Broader sources and validation are recorded in [follow-ons](./follow-ons.md). Their deferral does not change the accepted bounded estimand or silently claim national or operational completeness.
