# TRACK-05 — Terrain, buildings and indoor reception

Status: **[x] Completed — all four bounded implementation slices qualified.** This is GAP-05. The [completion report](../../../docs/track-05-completion.md) and [receipt](../../verification/track-05-completion.json) bind implementation to actual evidence. The original scenario-only acceptance remains in force: no empirical indoor adequacy calibration is asserted.

## Overview and research question

Which SA1s have the greatest plausible indoor mobile-connectivity disadvantage after accounting for outdoor coverage, terrain, frequency, building form and missing information? Are areas with more older people, people requiring core-activity assistance or people reporting chronic conditions disproportionately affected?

The policy hypothesis is that outdoor coverage categories conceal indoor disadvantages relevant to access from home. It is a hypothesis to test. A dwelling footprint, radio licence or outdoor coverage polygon cannot establish that an individual can complete a telehealth consultation.

The requested **Indoor Telehealth Viability Score** is reserved for a validated service-performance model. The first feasible result is an **indoor attenuation scenario** with uncertainty. Without matched indoor measurements, `calibrated_score` stays null and the report describes susceptibility or scenario bounds. The project's 5 Mbps uplink / 100 ms RTT scenario is not asserted to be a universal clinical standard.

## Scope and dependencies

TRACK-00 owns `source_release`, `run_manifest`, `area`, `area_crosswalk`, `population`, `covariate`, `classification`, `coverage_prediction`, `radio_site` and `radio_transmitter`. This track owns only `building`, `terrain_tile` and `indoor_viability`; it reuses the shared release, uncertainty, suppression, CRS and licensing fields.

The design has no mandatory dependency on another analytical track. TRACK-01 empirical summaries may improve calibration later if their measurement contexts are suitable. Absence of that optional evidence yields an explicit uncalibrated output, never a fictional probability.

| Slice | Direct prerequisite IDs |
| --- | --- |
| TRACK-05-PR-1 | TRACK-00-PR-1 |
| TRACK-05-PR-2 | TRACK-05-PR-1; TRACK-00-PR-2; TRACK-00-PR-3; TRACK-00-PR-4; TRACK-00-PR-6; TRACK-00-PR-7 |
| TRACK-05-PR-3 | TRACK-05-PR-2 |
| TRACK-05-PR-4 | TRACK-05-PR-3 |

## Authoritative sources and admission conditions

| Source | Portal / endpoint | Cadence and spatial support | Access, licence and caveats |
| --- | --- | --- | --- |
| GA ELVIS elevation discovery | [ELVIS information](https://www.ga.gov.au/scientific-topics/national-location-information/elvis-elevation-information-system), [ELVIS portal](https://elevation.fsdf.org.au/) | Acquisition-dependent LiDAR/DEM and limited DSM/height products; available resolution varies | Public discovery and download; most assets CC Attribution, but each asset's own licence must be checked. A national detailed DSM is not assumed. |
| GA SRTM baseline | [DEA product metadata](https://knowledge.dea.ga.gov.au/data/external-data/ga-srtm-1-second-dem/), [GA REST metadata](https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer) | Approximately 1 arc-second terrain; SRTM acquisition February 2000, later product revisions | Verified CC BY 4.0 and source EPSG:4326. Distinguish bare-earth, smoothed and hydrologically altered products; do not use publication year as capture year. |
| Microsoft global footprints | [GlobalMLBuildingFootprints](https://github.com/microsoft/GlobalMLBuildingFootprints) | Irregular versioned releases; building polygons with variable height/confidence availability | Current global product CDLA Permissive 2.0. Pin README commit and versioned manifest; Australia partition availability and imagery dates must be checked at import. Unknown height/confidence changed from -1 to null in the November 2026 release. |
| Microsoft legacy Australia footprints | [AustraliaBuildingFootprints](https://github.com/microsoft/AustraliaBuildingFootprints) | Legacy national polygon release | ODbL, distinct from the global product's licence. Optional fallback; do not combine licence assertions. |
| OpenStreetMap buildings | [OSM copyright and licence](https://www.openstreetmap.org/copyright) | Continuous voluntary edits; building and optional material tags | ODbL and attribution/share-alike conditions. Pin extract date, coverage completeness and tag provenance; absent tags mean unknown. |
| Geoscape Buildings | [Product documentation](https://docs.geoscape.com.au/en/stable/buildings.html), [licenced-download rules](https://api-docs.geoscape.com.au/guides/datasets/finding-datasets) | Release-dependent footprints and optional roof/height/facade products | Optional separately licensed enhancement. Downloads require an agreement covering product, region and release; a public catalogue is not an open-data entitlement. No purchase or credentials are assumed. |
| ABS Census dwelling structure | [2021 STRD dictionary](https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/housing/dwelling-structure-strd) | Census-cycle dwelling categories; analyse aggregate SA1/SA2 as actually available | STRD describes dwelling form, not wall/roof/glazing materials. No Census material variable has been verified. Use TRACK-00's pinned Census asset and licence. |
| ACMA RRL technical transmitters | [Register download and terms](https://www.acma.gov.au/radiocomms-licence-data), [RRL meaning](https://www.acma.gov.au/help-register-radiocommunications-licences-rrl) | Current-day register snapshot; technical sites/assignments/frequencies | Reuse TRACK-00. Bespoke register terms apply; identifiable client contact fields are excluded. Authorisation is not evidence that a mobile service is active. |
| Statistical building-entry loss | [ITU-R P.2109-2](https://www.itu.int/rec/R-REC-P.2109-2-202308-I/en) | Model recommendation, August 2023; not an Australian performance dataset | Freely readable reference. Traditional versus thermally efficient construction must not be inferred solely from age, storeys or dwelling form. Cite rather than redistribute the entire document. |

Source discovery is complete enough to specify adapters; it is not proof of complete nationwide assets or performance calibration. Raw research data are outside this bootstrap.

## Canonical contracts

`building` and the footprint-bearing `terrain_tile` manifest use GeoParquet with explicit CRS metadata and the shared versioned release/run envelope. `indoor_viability` is an ordinary Parquet result keyed to areas; an optional map export joins the matching `area` geometry and is a separate GeoParquet artifact. Source units and acquisition/validity periods remain available. Geographic geometry uses the approved TRACK-00 CRS contract; planar area calculations follow its Australian Albers rule, and terrain distances follow its metric/geodesic accuracy rule. Source rasters may stay at native resolution and CRS for reproducibility, with any normalized derivative separately identified. Every raster footprint is normalized as a vector.

| Owned table | Grain / key | Required fields and invariants |
| --- | --- | --- |
| `building` | One building feature per `source_release_id, source_building_id` | `geometry` Polygon/MultiPolygon; `acquired_from`, `acquired_to`; nullable `height_m`, `height_reference`, `residential_probability`, `source_confidence`, `material_class`; `material_evidence` observed/modelled/scenario/unknown; `duplicate_group_id`; source raw-ID mapping. Canonical null represents unknown; negative sentinels are preserved only in raw provenance. Never invent resident health attributes. |
| `terrain_tile` | One immutable raster asset/version | `asset_id`, asset hash/URI, `source_release_id`, footprint, capture interval, publication date, horizontal and vertical CRS, pixel sizes/units, nodata, product kind DEM/DSM/DEM-S/DEM-H, licence, uncertainty metadata. Raster absence is not flat terrain; nodata is not zero elevation. |
| `indoor_viability` | `run_id, area_type, area_code, geography_version, period_start, period_end, network_scope_id, scenario_id, model_version, metric_kind` | `assessment_status` scenario_only/calibrated/not_estimable; nullable attenuation/exposure bounds and `calibrated_score`; score units 0–100; eligible/evaluated/unevaluated population in persons; `weight_method`; uncertainty interval/type; feature/source hashes; model validation receipt. `scenario_only` implies null calibrated score. Unknown never becomes no coverage. |

### Typed field dictionary

These are documentation-only field definitions, using the shared DuckDB type notation; `?` means nullable. All three tables inherit `schema_version TEXT`, source-release dependencies and, for derived artifacts, `run_id TEXT`. Area references are exactly `(area_type TEXT, area_code TEXT, geography_version TEXT)`, with leading zeroes preserved. Temporal bounds use `TIMESTAMPTZ` in UTC, half-open `[start, end)` intervals and `date_precision TEXT`; coarse capture dates remain intervals of that precision. `period_type TEXT` distinguishes calendar, financial-year, quarterly or other documented support. A source's unknown date is null, never its publication date.

For every nullable numerical measure, `<field>_status TEXT` uses the shared enum `{observed, estimated, suppressed, unknown, not_collected, not_applicable, access_unavailable}`. Status and scientific evidence class are distinct: a scenario estimate can be numerically present while remaining uncalibrated. The following grouped rows name each required numerical status explicitly.

| Table / field group | Typed fields and semantics |
| --- | --- |
| `building` identity and shape | `source_release_id TEXT`, `source_building_id TEXT` form the key; `geometry BLOB` is WKB Polygon/MultiPolygon in EPSG:7844; `duplicate_group_id TEXT?`; `raw_id_mapping JSON`. |
| `building` time and measurements | `acquired_from TIMESTAMPTZ?`, `acquired_to TIMESTAMPTZ?`, `date_precision TEXT`; `height_m DOUBLE?`, `height_m_status TEXT`, `height_reference TEXT?`; `residential_probability DOUBLE?`, `residential_probability_status TEXT`; `source_confidence DOUBLE?`, `source_confidence_status TEXT`, `confidence_scale TEXT?`. Height is nonnegative with its source reference stated; residential probability is in [0,1]. A source confidence value requires its original scale, not an assumed probability interpretation. |
| `building` material evidence | `material_class TEXT?`, `material_status TEXT`, `material_evidence TEXT` in `{observed, modelled, scenario, unknown}`, `material_evidence_uri TEXT?`. These describe source/scenario evidence and do not imply that Census dwelling form reveals construction materials. |
| `terrain_tile` identity and asset | `asset_id TEXT` identifies one immutable asset/version and is the key; `source_release_id TEXT`, `asset_uri TEXT`, `asset_sha256 TEXT`; `geometry BLOB` is the EPSG:7844 WKB footprint. The analytical manifest resolves `asset_uri` to local bytes; a catalogue-only receipt is not an admitted raster. |
| `terrain_tile` grid and time | `acquired_from TIMESTAMPTZ?`, `acquired_to TIMESTAMPTZ?`, `published_at TIMESTAMPTZ?`, `date_precision TEXT`; `horizontal_crs TEXT`, `vertical_crs TEXT?`, `vertical_crs_status TEXT`, `height_unit TEXT?`, `height_unit_status TEXT`; `pixel_size_x DOUBLE`, `pixel_size_y DOUBLE`, `pixel_size_unit TEXT`; `nodata_encoding TEXT?`, `nodata_status TEXT`, `raster_mask_uri TEXT?`; `product_kind TEXT` in `{DEM, DSM, DEM-S, DEM-H}`, `uncertainty_metadata JSON`. Pixel sizes are positive; mask/nodata and unknown vertical reference are explicit admission/interpretation constraints. Licence details resolve through `source_release_id`. |
| `indoor_viability` identity and scope | All key identifiers are `TEXT`; `period_start TIMESTAMPTZ`, `period_end TIMESTAMPTZ`, `period_type TEXT`, `date_precision TEXT`. `metric_kind TEXT` is `attenuation_scenario` or `calibrated_viability`; `assessment_status TEXT` is `scenario_only`, `calibrated` or `not_estimable`; `weight_method TEXT`, `scenario_manifest_sha256 TEXT`, `validation_receipt_uri TEXT?`. |
| `indoor_viability` physical/scenario measures | `attenuation_lower_db DOUBLE?`, `attenuation_upper_db DOUBLE?`, `attenuation_lower_db_status TEXT`, `attenuation_upper_db_status TEXT`, `attenuation_statistic TEXT?`; `susceptibility_class TEXT?`, `susceptibility_status TEXT`; `exposed_population_lower_persons DOUBLE?`, `exposed_population_upper_persons DOUBLE?` and their respective `exposed_population_lower_persons_status TEXT`, `exposed_population_upper_persons_status TEXT`. The scenario manifest defines the exposure predicate and attenuation statistic. Ordinal susceptibility does not authorise numerical dB or population bounds without supporting inputs. |
| `indoor_viability` population support | `eligible_population_persons DOUBLE?`, `evaluated_population_persons DOUBLE?`, `unevaluated_population_persons DOUBLE?`, each with its respective `eligible_population_persons_status TEXT`, `evaluated_population_persons_status TEXT`, `unevaluated_population_persons_status TEXT`. Fractional allocated persons are estimates. When all are known, evaluated plus unevaluated equals eligible within the shared conservation tolerance. |
| `indoor_viability` calibrated estimate | `calibrated_score DOUBLE?`, `calibrated_score_status TEXT`, `score_lower DOUBLE?`, `score_upper DOUBLE?`, `score_lower_status TEXT`, `score_upper_status TEXT`, `uncertainty_type TEXT`, `interval_level DOUBLE?`, `interval_level_status TEXT`. Non-null scores/bounds lie in [0,100]; bounds are ordered. A statistical interval level lies in (0,1); scenario bounds do not acquire a confidence level. Non-null score requires `metric_kind=calibrated_viability`, `assessment_status=calibrated` and a validation receipt. Zero evaluated population produces a null score. |

`network_scope_id` resolves through the run/scenario manifest to an immutable, explicitly versioned set of `(source_release_id, operator_id, host_network_id, footprint_id, technology, service_type)` members, plus retail/wholesale eligibility and the aggregation rule. A pooled scope explicitly states whether any eligible technology/footprint suffices; otherwise each scope is separate. Changing membership or aggregation changes the scope ID. Two MVNO footprints on one host cannot silently collapse into the same result, and multiple host labels do not assert physical independence. This is a manifest reference, not a new runtime service or table.

All population/attenuation bounds have independent status fields. Where comparable population bounds are available, `0 <= exposed_population_lower_persons <= exposed_population_upper_persons <= eligible_population_persons`. Every result also carries the shared `metric_definition_version`, `evidence_class`, source support and limitations. Optional geometry exports must not change the numerical result grain.

`radio_transmitter` frequency, power, antenna and status fields are evidence with source uncertainty. Low/mid-band groupings are analysis labels; missing band evidence is not proof that only another band exists. Tower-to-building associations require an explicit method and confidence; nearest transmitter is not known serving cell.

## Methodology

### 1. Exposure and physical scenarios

Preserve outdoor-tier measurement regime, network and observation date; do not cross-map legacy carrier categories into standardised tiers. Terrain blockage, building form and authorized frequency are potential covariates. Validated received-power evidence can support the scenario equation:

`P_indoor = P_outdoor - L_entry(frequency, construction_scenario, elevation_angle)`.

This is an RF component, not a throughput model. Ordinal outdoor `Good/Moderate/Basic/No coverage` fields do not supply `P_outdoor` in dBm. Without quantitative power evidence, report ordinal susceptibility and sensitivity to explicit construction assumptions. Avoid pretending that 30 m terrain establishes building-scale line of sight. Do not double-count terrain or penetration loss already incorporated in a source model.

Use ITU-R building-entry-loss scenarios only within their stated applicability and with a documented parameter version. Keep traditional and thermally efficient scenarios separate when actual materials are unknown. Antenna patterns, orientation, clutter, indoor floor/position, user equipment and congestion remain uncertain.

### 2. Calibrated service adequacy, if feasible

Matched indoor observations must identify measurement time, indoor/outdoor status, network/technology and available upload/RTT endpoints. Validation uses spatial and temporal holdouts, including rural areas where feasible. Signal strength alone does not validate the joint event `upload >= 5 Mbps and RTT <= 100 ms`. Report sensitivity to alternate thresholds and measurement definition; phone/e-prescribing tasks have different requirements.

For genuinely calibrated adequacy probability `p_b` at origin/building b, define an SA1 score:

`S_a = 100 × sum_b(w_ba × p_b) / sum_b(w_ba)`.

This probability score is prohibited before calibration. Population weighting among residential footprints is an allocation model, not observation of household occupants. Conserve Mesh Block population, retain unallocated population and compare areal versus dwelling-weighted allocations. Do not multiply absence of footprints by zero population. Census dwelling counts, occupied status and building floors may not align.

### 3. Equity interpretation

Join SA1 results to pinned assistance/chronic-condition/older-adult covariates at their native support. Account for small-cell perturbation/suppression and ecological interpretation. Report population denominator, evaluated fraction and uncertainty before ranking areas. Treat affordability, prepaid limits, fixed broadband, digital literacy and device access as limitations/covariates, not residual proof of radio failure.

## Functional and non-functional requirements

- Implemented CLI: `dhe indoor import --manifest <path>`, `dhe indoor scenarios --manifest <path>`, `dhe indoor validate --manifest <path>`, `dhe indoor report --manifest <path>`. Each requires the pinned runtime, `--offline` and a new `--output` directory; see the [runtime guide](../../../docs/indoor-runtime.md).
- All computation is local/CLI; internet access is limited to authorized acquisition of pinned inputs. Offline reruns use the local content manifest, DuckDB Spatial/GDAL and Rust orchestration; no cloud GIS or LLM service is required.
- A single shared importer/provenance mechanism is reused. No separate service, bespoke RF engine or general plugin framework is introduced without demonstrated need.
- Every output includes source/model/scenario versions, evaluated support, assumptions, status and licences. Unknown construction, terrain or measurements remain explicit.

## Acceptance criteria and synthetic examples

- For a **calibrated synthetic fixture only**, weights 60 and 40 with adequacy probabilities 0.8 and 0.2 yield a score of **56**. If only the first 60 people are evaluated, report score **80 among 60 evaluated**, plus **40 unevaluated**; never call this 80 for the whole population or silently assign zero to the missing group.
- For an illustrative RF arithmetic fixture, outdoor power -90 dBm and stipulated entry loss 20 dB give -110 dBm. Increasing stipulated loss to 30 dB gives -120 dBm. This arithmetic test makes no clinical-performance claim.
- A polygon tier with no power/measurement data cannot produce a numeric received-power estimate or calibrated adequacy probability.
- The 2026 source missing sentinel -1 and null both become unknown height with preserved raw provenance. Nodata terrain triggers explicit incomplete support.
- An uncalibrated run emits `assessment_status=scenario_only` and null `calibrated_score`, even when a weighted scenario indicator is calculable.
- Output denominators conserve the admitted population within stated numerical tolerance; all bounds and probabilities have valid ranges; licences and source hashes are present.

## Out of scope

The 14 December architecture-only bootstrap restriction was superseded by architecture approval and the user’s subsequent explicit Track 05 implementation instruction. Bounded source admission, fixtures and code are now implemented and qualified. Field studies, individual health linkage, hidden handset tracking, nationwide calibrated indoor service estimates, precise construction-material inference and guaranteed telehealth readiness remain outside scope. Model fitting and empirical calibration were not performed.
