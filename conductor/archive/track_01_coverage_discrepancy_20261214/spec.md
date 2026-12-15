# TRACK-01 — Coverage prediction and observed performance discrepancy

## Overview and research question

For an Australian location, period, network footprint and measurement scenario, how often does independently observed mobile performance fall below the project's upload/latency thresholds despite predicted coverage, and how does the discrepancy vary by SA1/SA2, MMM and SEIFA IRSD? The policy hypothesis is that aggregate advertised coverage conceals unequal service experience in disadvantaged and remote communities. This is a hypothesis to evaluate, not an assumed finding.

Primary target: nationwide comparable evidence, with a bounded Queensland/Far North Queensland development slice. Measurement support determines reporting resolution: a coarse observation is never made precise by intersecting it with SA1 or an H3 cell. All outputs describe their observed support, unavailable inputs and uncertainty.

Architecture was approved and all four bounded slices were implemented and qualified on 15 December 2026. Execution is local CLI only. The acceptance result and remaining source gates are recorded in [the completion receipt](../../verification/track-01-completion.json); a permitted download does not authorize hosted analysis.

## Source and availability map

The source IDs below correspond to the project source register. Check each release's actual metadata and rights before admission; the table is not a claim that every input has been acquired.

| Source | Authoritative locator | Cadence and support | Admission limit |
|---|---|---|---|
| `ACMA_MAP_STANDARD` | [F2026L00381, binding text](https://www.legislation.gov.au/F2026L00381/asmade/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html) and [ACMA guide](https://www.acma.gov.au/mobile-network-coverage-maps-standard) | Maps reviewed at least every three months; 100 m modelling grid; outdoor ground-level 4G/5G tiers | Instrument commencement is 1 April 2026; public-map deadline is 30 June 2026. Section 8(6) requires geospatial extraction for specified organizations; it does not establish unrestricted public bulk reuse. |
| `ACCC_MIR` | [2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026); [official data release](https://data.gov.au/data/dataset/accc-mobile-infrastructure-report-data-release) | Annual 31 January snapshots, 2018–2026; carrier/RAT polygons and sites | The 2026 report expressly says its polygons are not standardized under the new regime. Preserve outdoor versus external-antenna assumptions and release-specific license. |
| `ACCC_2025_REST` | [Department ArcGIS REST mirror](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer) | January 2025 reference; historical polygons/sites | [Layer metadata](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer/8/iteminfo) specifies CC BY 2.5 AU; do not relabel CC BY 4.0. |
| `CARRIER_TIER_MAPS` | [Telstra](https://www.telstra.com.au/coverage-networks/our-coverage), [Telstra Wholesale](https://www.telstrawholesale.com.au/products/mobiles/coverage.html), [official carrier links](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage) | Current public web maps; documented retail/wholesale footprints and 4G/5G modes | Licensed local extract is conditional. No scraping assumption. MVNO identity, wholesale entitlement, 5G SA eligibility and physical network must remain distinct. |
| `MOBILE_AUDIT` | [National Audit](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage); [methodology](https://www.infrastructure.gov.au/sites/default/files/documents/national-audit-of-mobile-coverage-methodology-fact-sheet-october2025.pdf) | Road/static results monthly and crowdsourced aggregates quarterly; audit through June 2027 | Full bulk measurement access/rights unverified. Keep in-vehicle observations, corrected outdoor scenarios and static tests distinct. Crowd-source fields differ from drive/static measurements. |
| `AUDIT_NONALIGNMENT` | [Official download page](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments); [September 2026 CSV](https://www.infrastructure.gov.au/sites/default/files/documents/national_audit_of_mobile_coverage_non-alignment_data_september_2026.csv) | Road-segment categories; published 18 September 2026 | Actual download/schema/terms remain admission checks. Comparison is to January 2025 ACCC predictions. Outage/development/feedback categories are not direct telehealth pass/fail measurements. |
| `OOKLA_MOBILE_TILES` | [Publisher documentation](https://github.com/teamookla/ookla-open-data) | Quarterly from 2019; z16 tile aggregates, approximately 611 m at equator; mobile cellular layer | CC BY-NC-SA 4.0. Public fields provide mean upload/latency, test/device counts, no operator ID. Freeze object hash because historical quarters may be reaggregated. |
| `MLAB_NDT` | [Dataset](https://www.measurementlab.net/data/ndt/); [location caveats](https://www.measurementlab.net/frequently-asked-questions/) | Continuous, with raw downloadable archives and aggregate products; city/region IP geolocation | CC0. Regional sensitivity source; ASN is not sufficient proof of mobile access. No BigQuery requirement and no SA1-level pseudo-observations. |
| `OPENCELLID` | [Downloads](https://docs.opencellid.org/docs/downloads/overview); [license](https://wiki.opencellid.org/docs/attribution) | Daily country/full/delta exports; cells observed within last 18 months | Token-gated, CC BY-SA 4.0, incomplete community observations. Cell-position corroboration only; no throughput or RTT fields that establish telehealth viability. |
| Foundation context | TRACK-00 `area`, `area_crosswalk`, `population`, `covariate`, `classification`, `coverage_prediction` | ASGS and census/classification vintages explicitly carried | Use ABS Mesh Block counts only for supported population weighting. MMM/IRSD and source geography versions are independent attributes. |

## Dependencies and bounded scope

TRACK-00 owns all shared contracts, coverage normalization, boundaries, population and classifications. This track owns only `connectivity_observation` and `coverage_discrepancy`. No other analytical track is a prerequisite. TRACK-02 may optionally consume an approved discrepancy product later; this track never depends on TRACK-02.

P1 depends on TRACK-00-PR-1. P2 depends on P1 and TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-6. P3 additionally requires TRACK-00-PR-4, TRACK-00-PR-5. P4 follows P3. The precise PR stack is in [plan.md](./plan.md). Parallel work can use synthetic shared-contract fixtures after TRACK-00-PR-1 merges.

Open baseline: historical ACCC predictions plus a legally usable empirical release. Post-standard carrier attribution remains conditional until tier extract rights and time alignment are satisfied. If only Ookla is admitted, the output is network-agnostic mean-performance screening, not a carrier-specific failure rate. Token/API-bound sources can stay unavailable without blocking other sources.

## Owned contracts

Both tables use GeoParquet for a geometry-bearing export and corresponding DuckDB relational types. Shared provenance fields reference `source_release`; runs reference `run_manifest`. Every area reference uses `(area_type, area_code, geography_version)`. Dates and times use ISO 8601/UTC; measurements retain their source reporting timezone and interval semantics. Canonical geographic geometry is EPSG:7844; the foundation's explicit projected/geodesic operations apply. Never change a CRS label without transforming coordinates. Each nullable numerical measure retains its own status/reason; row-level `value_status` describes overall quality and never replaces per-measure status.

### `connectivity_observation` 0.1.0

Grain: one source-native observation or aggregate for one metric support, period, method and footprint. Primary key `(source_release_id, source_record_id, metric_support_id)`.

| Field group | Required meaning / invariant |
|---|---|
| Identity | `observation_id`, source keys, `method_id`, `method_version`, `evidence_kind`: `individual_test`, `tile_aggregate`, `road_segment`, `region_aggregate`, or `cell_location_only` |
| Support | `geometry`, `native_crs`, `native_resolution_m`, `location_method`, nullable `location_uncertainty_m`, support area/road ID; coarse support never becomes a point measurement |
| Time | `observed_start`, `observed_end`, `captured_at`, valid/unknown temporal precision; end-exclusive intervals |
| Network | nullable `operator_id`, `host_network_id`, `network_sharing_group`, `brand_id`, `footprint_id`, `technology`, technology mode, `access_mode`, `access_mode_evidence`; shared identities match `coverage_prediction`; absence remains null/unknown, not an inferred carrier |
| Performance | nullable nonnegative `upload_mbps`, `rtt_ms`, individual `upload_status` and `rtt_status`, source-native metric names, `statistic_kind` and nullable quantile with its status; original units retained; 1000 kbps = 1 Mbps |
| Sampling | nullable `n_tests`, `n_devices`, `n_independent_units` with individual `n_tests_status`, `n_devices_status`, `n_independent_units_status`, nullable `cluster_id`, denominator basis and sample-filter version; positive count when a computed rate requires it |
| Measurement setting | `setting` (`outdoor`, `in_vehicle`, `indoor`, `unknown`), `setting_correction` provenance and `value_status`; corrected outdoor evidence remains marked derived |
| Rights | `source_release_id`, permitted use/export status and exact attribution carried through release metadata |

Do not construct upload/RTT pairs from different tests without a documented joint-support rule. Source duplicates and reused quarter objects must not inflate counts. Device counts are not additive across tiles or quarters without evidence that their contributing devices are distinct. Two tests from one known cluster count as two tests and one independent cluster; otherwise `n_independent_units` remains null with its own unknown status.

### `coverage_discrepancy` 0.1.0

Grain: `(area_type, area_code, geography_version)` × native `metric_support_id` × `stratum_id` × time interval × source/method × footprint/technology × threshold scenario × metric ID. The [owned catalogue](../../../contracts/track-01/0.1.0/catalogue.json) defines the complete natural key, including network and map identity. Include that area key, denominator/support definition, `coverage_regime` in `{carrier_legacy, acma_2026, unknown}`, map model ID, classification versions, numerator, evaluated denominator, unknown denominator, sample counts, statistic, uncertainty method/bounds/status, population-weighting method, native support resolution, time-gap limit and exclusion counts. Nullable numerical measures carry individual status/reason fields.

Metric IDs distinguish `observed_test_failure_fraction`, `mean_tile_threshold_flag`, `population_weighted_screening_exposure`, and `audit_nonalignment_length`. No metric can silently substitute for another. Values are nullable when non-estimable. Rates require positive denominator, lie in [0,1], and retain unknown support separately.

## Methodology

1. Match coverage predictions and evidence on compatible spatial support, time interval, footprint, RAT and measurement setting. The coverage regime is taken from documented modelling metadata, not file publication date. Legacy coverage has a nullable tier and its source-native label; it is never assigned `Good` from binary inclusion.
2. Apply a versioned research scenario, initially upload ≥5 Mbps **and** RTT ≤100 ms. This is a project screening threshold, not a guarantee of clinically suitable video or electronic prescribing. Missing either variable gives `unknown`. Preserve unloaded versus loaded latency and RTT/one-way distinctions.
3. For eligible individual observations, estimate failure among jointly evaluable tests in predicted-covered support: `failure_fraction = failures / (passes + failures)`. Report unknown tests and geographic observation coverage alongside it. Do not use samples that were unable to run a speed test as observed successes or discard known failed attempts without explanation.
4. For Ookla, apply thresholds only to the published tile means and name the result accordingly. Two marginal means cannot determine the probability that an individual test meets both thresholds. No carrier-specific estimator is available from the public tile schema.
5. Aggregate spatial screening exposure using shared Mesh Block population weights. Intersect original supports before aggregation; use H3 only as an optional candidate index. Report mass-conservation error, unknown population and weight provenance. An area-weighted assignment within a Mesh Block is an approximation, with sensitivity to population concentration; it is not household truth.
6. Stratify by SA1/SA2, MMM and IRSD at a justified resolution. Compare source-specific results before any harmonized summary. Use blocked resampling by independent location/time clusters when available; aggregate products without sampling variances do not acquire manufactured confidence intervals. Set minimum independent-support rules before real analysis and return `value=null` with `value_status=unknown` and an explicit uncertainty status such as `insufficient_independent_support` or `unavailable` when unmet.

## Caveats and non-functional requirements

Self-selected speed tests overrepresent connected devices and particular users; no test is not no coverage. Congestion, device, plan, mobility, indoor use and server distance can explain discrepancies. Report temporal mismatches, 3G closure and coverage-model changes. Affordability, prepaid data limits and digital ability can prevent use despite technically sufficient reception; these are distinct confounders, not inferred from SEIFA alone. Area-level disadvantage cannot identify an individual's circumstances.

The [ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026) describes Optus–TPG Multi-Operator Core Network sharing. Preserve retail brand, host network and known sharing/failure-domain group separately. Two MNO labels or overlapping footprints do not demonstrate two independent towers, backhauls or outage paths; unknown sharing remains unknown.

Licensed input artifacts remain local and immutable. Output export requires release-specific compatibility checks for share-alike/noncommercial terms. No individual IP address or exact personal test location appears in policy reports. Source coverage gaps must be visible in the same report as the metric. A source outage must not overwrite an accepted prior release.

## Acceptance criteria

- Contract validation rejects unknown CRS, unsupported temporal/measurement joins, conflicting keys, negative speeds/latency and unauthorized export.
- A four-test fixture `(5,100)`, `(4.9,90)`, `(6,101)`, `(null,80)` produces one pass, two failures, one unknown; failure fraction is 2/3 of three evaluable tests, and unknown share 1/4 of all tests.
- A tile with means `(5000 kbps,100 ms)` passes the **mean** screening only; ten tests in that tile cannot become ten confirmed successes.
- Three supports with populations 100 failing, 300 passing and 100 unknown produce evaluated population 400, unknown 100 and screening exposure 100/400 = 0.25; known flagged share of all population is 0.20. Both denominators are labelled.
- January 2026 ACCC maps retain `coverage_regime=carrier_legacy` after a September 2026 download. Null carrier cannot enter a carrier-specific result. M-Lab city-level support cannot be emitted as SA1 observations.
- Two synthetic tests from one cluster produce `n_tests=2` and `n_independent_units=1`. Counts of devices from two tiles cannot be summed as distinct devices without overlap evidence. Observed upload plus uncollected RTT retains `upload_status=observed` and `rtt_status=not_collected`.
- A repeated local run with pinned inputs and policy yields identical normalized table content, ordered report values and receipt hashes under the documented reproducibility policy.

## Out of scope

Acquiring private subscriber records, testing live networks, emergency-call validation, clinical certification, radio propagation reconstruction, hosted analytics, proprietary-map scraping and causal health-effect attribution. TRACK-06 owns the latter research question. The bounded implementation described above is complete; broader source acquisition and analysis retain their follow-on gates.
