# TRACK-06 — Infrastructure interventions and health outcomes

Status: **[~] In progress — implementation authorised 15 December 2026.** This is GAP-06. P1 contracts and fixtures are qualified; later phases retain their own implementation and scientific gates. The requirements below originated in the architecture-approved bootstrap.

## Overview and research question

Did independently verified commissioning of new mobile infrastructure change telehealth uptake, potentially preventable hospitalisations (PPH) or avoidable mortality in comparable populations, allowing for staggered rollout, outcome lags and other changes in access to care?

The policy hypothesis is that improved usable connectivity can support access and reduce some health disparities. Infrastructure is allocated selectively, and mobile connectivity is only one determinant of health. Descriptive association and causal attribution must therefore be separate outputs. A completed pipeline may correctly conclude that a particular effect is not identifiable from available open data.

The initial analytic geography is the finest native common support justified by the actual outcome, likely annual SA3 for the verified AIHW PPH product. PHA, LGA and IARE analyses are outcome-specific extensions; a usable ILOC outcome panel has not been established. No small-area health outcomes will be fabricated by distributing larger-area rates across a fine grid.

## Scope, ownership and dependencies

TRACK-00 owns `source_release`, `run_manifest`, `area`, `area_crosswalk`, `population`, `covariate`, `classification`, `coverage_prediction` and `intervention`. This track owns `outcome_panel`, `exposure_panel` and `event_study_estimate`. It may consume independently versioned outputs from other analytical tracks in later sensitivity analyses, but none is a mandatory dependency.

| Slice | Direct prerequisite IDs |
| --- | --- |
| TRACK-06-PR-1 | TRACK-00-PR-1 |
| TRACK-06-PR-2 | TRACK-06-PR-1; TRACK-00-PR-2; TRACK-00-PR-3; TRACK-00-PR-4; TRACK-00-PR-5; TRACK-00-PR-6; TRACK-00-PR-8 |
| TRACK-06-PR-3 | TRACK-06-PR-2 |
| TRACK-06-PR-4 | TRACK-06-PR-3 |

## Authoritative sources and actual feasibility

| Source | Portal / endpoint | Cadence and support | Admission condition / limitation |
| --- | --- | --- | --- |
| ACCC historical coverage releases | [Report collection](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report), [previous reports](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/previous-mobile-infrastructure-reports), [data release](https://data.gov.au/data/dataset/accc-mobile-infrastructure-report-data-release) | Release-specific carrier footprints; requested 2018–2026 history must be inventoried, not presumed complete | Reuse TRACK-00's legal source receipts. Keep coverage as-of date, model version and pre/post-standard measurement regime. A newer map or changed category is not evidence of new infrastructure. |
| Mobile Black Spot Program | [Programme portal](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program), [funded-site layer](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1) | Quarterly funded-site snapshots; layer includes MBSP_ID, Site_Status and string Completion_Date | TRACK-00 verifies source terms, geometry scale and event evidence. Funded/planned/completed/live are distinct states. The date string must be resolved against documented operational status; uncertainty can be an interval. |
| PHIDU Social Health Atlas | [Workbooks](https://phidu.torrens.edu.au/social-health-atlases/data), [archive](https://phidu.torrens.edu.au/social-health-atlases/data-archive/data-archive-social-health-atlases-of-australia), [release notes](https://phidu.torrens.edu.au/help-and-information/latest-releases) | Indicator-specific reference periods and updates; PHA/LGA/PHN and Indigenous IARE products | **CC BY-NC-SA 3.0 AU**, [licence](https://phidu.torrens.edu.au/help-and-information/copyright-disclaimer/licensing-and-attribution-of-phidu-content). Apply non-commercial/share-alike and attribution terms to relevant data derivatives. Release archives are not automatically comparable annual panels. |
| PHIDU Indigenous notes | [Current notes PDF](https://phidu.torrens.edu.au/current/data/atsi-sha/notes/phidu_atsi_data_sources_notes.pdf) | Observed notes retain PPH 2017/18–2020/21 while 2019/20–2022/23 unavailable; indicators have different windows | Some Queensland IAREs are combined for confidentiality. Respect actual geography, standardisation and suppression; never infer current fine-area availability from another product. Recheck the release at import. |
| AIHW PPH | [2017–18 to 2023–24 data landing](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/data), [geography](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/geography), [suppression](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/suppression-and-non-published-results) | Annual reference periods 2017/18–2023/24; report 25 February 2026; SA3/PHN/RA/IRSD | Original HPF76 ZIP, metadata and terms now admitted and native-qualified for the bounded Cairns pilot; see [source admission](../../verification/track-06/p2-source-admission.json). CC BY4 exceptions remain explicit. Suppressions: rounded counts 1–4 or population <300; rates <20 events or population <2,500, plus consequential suppression. |
| AIHW avoidable mortality | [Deaths in Australia data](https://www.aihw.gov.au/reports/life-expectancy-deaths/deaths-in-australia/data), [summary](https://www.aihw.gov.au/reports/life-expectancy-deaths/deaths-in-australia/contents/summary) | Latest observed report June 2026, outcomes through 2024; national and priority-group summaries, some multi-year periods | Does not itself establish an annual local-area causal panel. Use the actual release's support; qualify a PHIDU/other authorised local series separately. [AIHW licence defaults and exceptions](https://www.aihw.gov.au/copyright) apply. |
| Medicare statistics | [Collection](https://www.health.gov.au/resources/collections/medicare-statistics-collection), [GP NRA workbook landing](https://www.health.gov.au/resources/publications/medicare-statistics-gp-non-referred-attendance-statistics?language=en), [service-type workbook landing](https://www.health.gov.au/resources/publications/medicare-statistics-primary-care-service-type-statistics?language=en), [notes](https://www.health.gov.au/resources/publications/explanatory-notes-for-medicare-statistics?language=en) | Quarterly/financial-year/year-to-date/rolling-year tables; restructured September 2026; geographic support varies by table | GP tables advertise SA3/PHN; service-type page advertises state/MMM. Full video/phone/in-person by SA3/PHN is conditional until the actual workbook is checked. Pin item-set era, licence and denominator. |
| AIHW Medicare geographic method | [Geography notes](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/geography) | Patient enrolment-postcode allocation to PHN/SA3 through population concordance | Location is not necessarily current residence and is not the provider's service location. Service counts are not workforce capacity or unique patient counts. |
| Staggered DiD methods | [Callaway and Sant'Anna primary paper](https://arxiv.org/abs/1803.09015), [Sun and Abraham primary paper](https://arxiv.org/abs/1804.05785) | Method references, not datasets | Group-time/interaction-weighted methods address heterogeneous staggered timing under their assumptions. Ordinary two-way fixed-effects event-study leads/lags can be contaminated. |

The source ledger must identify unavailable years, missing or uncertain dates, restricted licences and unresolved geographic cross-tabs. It must not fill these gaps with plausible-looking records.

## Canonical table contracts

Shared source/run envelopes, area keys and release references apply throughout. Area tables use the shared CRS contract; these panels use ordinary Parquet with canonical geographic keys; optional map exports join the matching area geometry and use GeoParquet. Raw geographical outcome support is preserved even where exposure is mapped to it.

| Table | Grain / key | Required fields and invariants |
| --- | --- | --- |
| `outcome_panel` | `source_release_id, area_type, area_code, geography_version, outcome_id, outcome_definition_version, measure_type, period_start, period_end, subgroup_id` | Outcome/item-set version; observation-window type annual/quarterly/rolling/multi-year; numerator and denominator with units; count/crude/direct-standardised/indirect-standardised measure; reference population; nullable value/variance/interval; source revision and suppression reason. A suppressed value is null, not zero. Geography and period describe observation, not file release. |
| `exposure_panel` | `run_id, area_type, area_code, geography_version, period_start, period_end, exposure_definition_version, network_scope_id` | Linked intervention IDs; actual/planned status; timing interval/precision; treatment cohort nullable; intensity and uncertainty; comparison eligibility; coverage measurement regime; eligible/unevaluated population; spatial allocation method and source hashes. Missing coverage is distinct from zero exposure. |
| `event_study_estimate` | `run_id, design_id, outcome_id, outcome_definition_version, measure_type, subgroup_id, estimand_id, cohort_id, event_time, aggregation_id` | `assessment_status` descriptive_only/identified_under_assumptions/not_estimable; nullable effect, SE and interval; estimator/version; units; number of units/clusters/cohorts; event-time support; pretrend/placebo/sensitivity receipt; weights; manifest hash and limitations. Missing causal support requires null causal effect, with a reason. |

`design_id` resolves to a versioned human-readable design record and machine-readable run manifest: treatment definition, event window, control rule, assumptions, covariates, estimator, inference procedure and gates. No separate bespoke orchestration framework is required.

### Typed field dictionary

The [accepted contract package](../../../contracts/track-06/0.1.0/README.md) implements these shared DuckDB types; `?` means nullable. All three tables are ordinary Parquet without geometry. Optional maps join exactly `(area_type TEXT, area_code TEXT, geography_version TEXT)` to the corresponding `area` release and export a separate GeoParquet artifact; they never redefine outcome support. Identifiers and codes are `TEXT`, retaining leading zeroes. All tables inherit `schema_version TEXT`, source-release dependencies and the shared analytical provenance fields; derived panels/estimates include `run_id TEXT`.

`period_start TIMESTAMPTZ` and `period_end TIMESTAMPTZ` define UTC half-open `[start,end)` reference intervals. `period_type TEXT`, `date_precision TEXT` and `source_period_label TEXT` preserve calendar/financial-year/quarterly/rolling/multi-year support and the original label. Calendar conversion records its source timezone where relevant; publication timestamps cannot substitute for reference periods. A treatment-date uncertainty interval follows the same bound convention and retains its precision.

Every nullable numerical measure has its own `<field>_status TEXT` from `{observed, estimated, suppressed, unknown, not_collected, not_applicable, access_unavailable}`. Scientific `assessment_status` is separate. The suffix rule applies individually to every numerical field named below, including interval bounds, variance, counts and interval level; a row-level flag cannot replace it.

| Table / field group | Typed fields and semantics |
| --- | --- |
| `outcome_panel` identity | Key fields listed above are `TEXT` except the two temporal bounds. `measure_type TEXT` is one of `{count, crude_rate, direct_standardised_rate, indirect_standardised_rate, standardised_ratio, proportion}`; `subgroup_id TEXT` identifies a versioned sex/age/Indigenous-status or other supported stratum, including an explicit all-persons stratum. A different outcome definition, measure type or subgroup creates a different row. |
| `outcome_panel` values and units | `value DOUBLE?`, `value_status TEXT`, `value_unit TEXT`; `numerator DOUBLE?`, `numerator_status TEXT`, `numerator_unit TEXT`; `denominator DOUBLE?`, `denominator_status TEXT`, `denominator_unit TEXT`; `rate_multiplier DOUBLE?`, `rate_multiplier_status TEXT`. Observed event/service counts are integer-valued; fractional allocations are labelled estimated. A rate specifies its denominator and multiplier, such as events per 100,000 persons; a standardised value is not recomputed as a crude numerator/denominator ratio. |
| `outcome_panel` definitions and uncertainty | `reference_population_id TEXT?`, `item_definition_version TEXT?`, `native_support TEXT`, `source_revision TEXT`, `suppression_reason TEXT?`; `variance DOUBLE?`, `variance_status TEXT`, `interval_lower DOUBLE?`, `interval_lower_status TEXT`, `interval_upper DOUBLE?`, `interval_upper_status TEXT`, `interval_level DOUBLE?`, `interval_level_status TEXT`, `uncertainty_type TEXT`. Variance units are the square of `value_unit`. Standardised measures require their stated reference population/method in `outcome_definition_version`; an unavailable published variance is null, not zero. |
| `exposure_panel` event identity and timing | `intervention_ids TEXT[]`, `treatment_status TEXT` in `{not_yet_treated, treated, study_never_treated, unknown}`; `treatment_date_lower TIMESTAMPTZ?`, `treatment_date_upper TIMESTAMPTZ?`, `treatment_date_precision TEXT`; `treatment_cohort_id TEXT?`, `cohort_status TEXT`. Each linked intervention retains its actual/planned/operational evidence through the shared `intervention` record. `study_never_treated` refers to the frozen study window, not an assertion about all future time. |
| `exposure_panel` measured exposure | `intensity DOUBLE?`, `intensity_status TEXT`, `intensity_unit TEXT`, `intensity_lower DOUBLE?`, `intensity_lower_status TEXT`, `intensity_upper DOUBLE?`, `intensity_upper_status TEXT`, `uncertainty_type TEXT`; `coverage_regime TEXT` in `{carrier_legacy, acma_2026, unknown}`, `regime_bridge_id TEXT?`, `allocation_method TEXT`. `exposure_definition_version` defines whether intensity is a proportion, percentage-point change, site count or other stated measure, including its admissible range. Incompatible regimes are not pooled without an approved bridge. |
| `exposure_panel` population and eligibility | `eligible_population_persons DOUBLE?`, `eligible_population_persons_status TEXT`, `unevaluated_population_persons DOUBLE?`, `unevaluated_population_persons_status TEXT`; `comparison_eligible BOOLEAN?`, `eligibility_reason TEXT`. Populations are nonnegative, fractional allocations are estimates, and unevaluated population cannot exceed a known eligible denominator. Missing exposure is not zero; eligibility false is distinct from unknown. |
| `event_study_estimate` identity and support | All key identifiers are `TEXT`; `event_time INTEGER` is the signed relative-period index, with `event_time_unit TEXT` fixed by the design to years, quarters or another explicit period. `outcome_definition_version`, `measure_type` and `subgroup_id` must match the admitted outcome panel. `cohort_id` may be the explicit `__pooled__` label only when `aggregation_id` defines cohort aggregation and weights. A total pooled-over-time effect needs a separately specified grain; it cannot use a null event-time primary key. |
| `event_study_estimate` effect and uncertainty | `effect DOUBLE?`, `effect_status TEXT`, `standard_error DOUBLE?`, `standard_error_status TEXT`, `interval_lower DOUBLE?`, `interval_lower_status TEXT`, `interval_upper DOUBLE?`, `interval_upper_status TEXT`, `interval_level DOUBLE?`, `interval_level_status TEXT`, `effect_unit TEXT`, `uncertainty_type TEXT`. Absolute ATT retains the outcome measure's units; any transform is identified by `estimand_id`. Standard errors are nonnegative; statistical interval levels lie in (0,1), with ordered bounds. |
| `event_study_estimate` qualification | `assessment_status TEXT` in `{descriptive_only, identified_under_assumptions, not_estimable}`; `estimator_name TEXT?`, `estimator_version TEXT?`, `n_units BIGINT?`, `n_units_status TEXT`, `n_clusters BIGINT?`, `n_clusters_status TEXT`, `n_cohorts BIGINT?`, `n_cohorts_status TEXT`; `cluster_definition_id TEXT?`, `diagnostics_receipt_uri TEXT`, `design_manifest_sha256 TEXT`, `validation_receipt_uri TEXT?`, `limitations TEXT`. Counts are nonnegative integers; repeated rows do not inflate unit/cluster counts. No qualified causal support means a null causal effect and a documented status/reason. |

`network_scope_id` resolves in the local run manifest to the versioned `(source_release_id, operator_id, host_network_id, footprint_id, technology, service_type)` member set and its aggregation/eligibility rule. This does not depend on TRACK-05 implementation. Different footprint or technology scopes cannot silently share the same exposure key. `design_id` binds the geographic support, outcome definition, measure type, subgroup, treatment scope, event-time unit and covariate specification; cross-definition or cross-subgroup pooling requires an explicitly new aggregation/design record.

Where present, lower bounds cannot exceed upper bounds. For `assessment_status=descriptive_only` or `not_estimable`, causal effect, standard-error and interval fields remain null; descriptive panels and reports stay available. If no cohort/event-time grain can be defined, emit the design-level failure receipt/report rather than inventing an estimate key. Suppression status is retained independently for values, numerators, denominators and uncertainty measures; a visible rate does not reveal a suppressed count. The common source manifest records every contributing release, while any optional map export preserves the original panel/estimate identity.

## Methodology and identification gates

### 1. Treatment and longitudinal exposure

Choose and preregister the estimand before examining estimated effects: infrastructure commissioning as a policy exposure, or a prespecified measured coverage gain. These are different treatments. A verified actual live date anchors commissioning; funding announcement, licence start and planned completion are not substitutes. A coverage-gain threshold and denominator must be justified and versioned rather than chosen to maximise a result.

Multiple sites within an area create treatment intensity and uncertainty. A binary first-treatment design is admissible only where its absorbing-treatment assumption is defensible. Shutdowns, repeated upgrades and declining coverage require a different exposure design or descriptive analysis. Do not treat everyone in a large SA3 as newly connected because one tower entered service.

Preserve the 2026 coverage-standard discontinuity, technology changes and shutdowns. Estimate exposure within comparable regimes or use an explicitly validated bridge; never label a cartographic reclassification as a tower effect. Retain date precision, interval censoring and outcome latency. Carrier/MVNO footprints sharing infrastructure are not independent interventions.

### 2. Geography and outcomes

Use a stable outcome boundary edition where possible. Apply audited population-weighted crosswalks to exposure, with conservation and unallocated population reported. Do not split published health rates into smaller areas and present the results as observed health outcomes. Recompute rates only from compatible counts, denominators and age strata; direct and indirect standardisation are distinct.

Keep overlapping multi-year mortality periods as overlapping windows, not independent annual observations. Preserve small-cell and consequential suppression. Neither interpolation nor subtraction may reconstruct suppressed counts. Review Indigenous geography aggregation, source-comparability restrictions and interpretation with appropriate First Nations governance before policy claims.

Telehealth analysis must separate telephone and video when data permit, with service versus unique-person denominators and versioned MBS item definitions. Policy changes around 2020 and later item revisions can confound a coverage association. The absence of an adequate modality cross-tab is a recorded feasibility result.

### 3. Causal design

For a qualified binary staggered design, target the group-time effect:

`ATT(g,t) = E[Y_t(g) - Y_t(0) | G=g]`.

Use valid never-treated or not-yet-treated controls, conditional parallel trends, a prespecified anticipation window and transparent event-time aggregation. Group-time DiD or an appropriate interaction-weighted event study is preferred over naive heterogeneous-treatment two-way fixed-effects leads/lags. Rust orchestrates the local pipeline; an established local statistical implementation may be used if required and justified. If no adequate Rust implementation meets the numerical reference contract, document a bounded local R fallback rather than hand-building a complex estimator for language uniformity.

Evaluate selective rollout, existing outcome trends, rural service openings/closures, workforce changes, migration, fixed-broadband access, affordability/prepaid restrictions, disaster shocks, COVID and billing-policy shifts. Spatial spillovers can contaminate comparison areas; define exclusion/transition buffers and alternative exposure specifications. An outcome fall alone is not proof that mobile infrastructure caused it.

### 4. Feasibility and validation requirements

- Require actual event evidence, common outcome support, compatible definitions, plausible controls and sufficient pre/post observations. A prespecified minimum of three pre-periods and two post-periods is a proposed operational gate, not a guarantee of identification or power; an approved design change must justify alternatives.
- Examine overlap/common support, event-time sample composition, pretrend patterns, placebo dates, alternative thresholds, outcome lags, spatial spillovers and sensitivity to unmeasured trend violations. Passing a pretrend test does not prove parallel trends.
- Choose inference at the treatment-assignment level, account for geographic dependence where justified, and flag too few independent clusters. Row count is not an independent sample size.
- When dates, controls, outcome windows or statistical support fail the design, return `not_estimable` or `descriptive_only` with the remaining evidence and requirements. Do not silently downgrade the method while retaining causal wording.

## Local CLI

`dhe outcomes import --manifest <path>` admits approved outcome assets. `dhe outcomes panel --manifest <path>` builds comparable exposure/outcome panels. `dhe outcomes estimate --design <path> --manifest <path>` runs the gated analysis. `dhe outcomes report --manifest <path>` writes local results, diagnostics and a clear feasibility status. These commands are delivered by the four ordered implementation phases; [the plan](plan.md) records their exact acceptance state.

All acquisition is bounded and reproducible. All spatial processing, statistical estimation and reporting run locally without cloud GIS, in-browser compute or external LLM APIs. Frozen manifests support offline reruns.

## Acceptance criteria and synthetic examples

Use a tiny synthetic panel with periods 0, 1, 2 and 3 and a common untreated trend of +10 per period:

| Synthetic group | Treatment starts | Period 0 | Period 1 | Period 2 | Period 3 |
| --- | --- | ---: | ---: | ---: | ---: |
| C | Never | 100 | 110 | 120 | 130 |
| A | 2 | 80 | 90 | 95 | 102 |
| B | 3 | 60 | 70 | 80 | 83 |

The known effects are **ATT(A,2) = -5**, **ATT(A,3) = -8**, **ATT(B,3) = -7**. Equal-weight event-time-zero aggregation is **-6**. This checks estimator arithmetic only; it intentionally does not meet the proposed production observation-window gate. A separate enlarged synthetic panel tests production feasibility rules. The contract must distinguish numerical qualification from permission to make an empirical causal claim.

Additional fixtures must reject funding-only dates as actual commissioning, preserve uncertain date intervals and suppressed values, flag duplicate area/outcome/windows, reject hidden boundary-edition mixing and show that a 2026 category-only change creates no commissioning event. No-control, insufficient-preperiod and nonabsorbing-exposure fixtures yield explicit non-estimability under the corresponding design. An overlapping three-year mortality series cannot become three independent annual values.

## Out of scope

No patient-level linkage, restricted records, tower-site verification contact or new paid access. The user authorised bounded source acquisition, code, fixtures and qualified local fitting on 15 December 2026. Original source assets and analytical outputs remain outside Git. No guarantee that all requested outcome/geography combinations admit causal inference. The existing architectural approval remains in force.
