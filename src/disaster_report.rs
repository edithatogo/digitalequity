//! Local aggregate reports for protocol-bound disaster scenarios.
//! Raw event locations, origin evidence and dependency topology stay outside
//! the portable aggregate directory. No redistribution permission is inferred.
use crate::temporal;
use crate::{
    connectivity_report::{cell, clean_text, csv_cell, source_licence_report},
    contracts,
    runtime::{Context, executable_sha256, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt::Write as _,
    fs,
    io::BufReader,
    path::Path,
};

const ENGINE: &str = "native_duckdb_spatial_with_shared_care";
const STATE: &str = "conditional_and_exposure_scenarios_not_empirically_validated";
const SUM_FIELDS: &[&str] = &[
    "baseline_population",
    "scenario_population",
    "partial_known_population",
    "exposed_population_lower",
    "exposed_population_upper",
    "mobile_loss_lower",
    "mobile_loss_upper",
    "ground_route_loss_lower",
    "ground_route_loss_upper",
    "joint_isolation_lower",
    "joint_isolation_upper",
    "unknown_population",
    "comparable_route_population",
    "conditional_person_hours_lower",
    "conditional_person_hours_upper",
    "vulnerability_union_lower",
    "vulnerability_union_upper",
];
const CONTROL_FIELDS: &[&str] = &[
    "scenario_id",
    "area_type",
    "geography_version",
    "service_id",
    "access_threshold_s",
    "vulnerability_stratum",
    "vulnerability_overlap_basis",
    "evidence_mode",
    "scenario_start",
    "scenario_end",
    "temporal_alignment",
    "population_concept",
    "reference_period",
    "population_basis",
    "origin_method",
    "exposure_population_basis",
    "dependency_version",
    "assumption_set_id",
    "failure_model_id",
    "facility_receipt_id",
    "facility_versions",
    "coverage_release_set_id",
    "coverage_regime",
    "required_host_ids",
    "graph_version",
    "profile_hash",
    "baseline_route_scenario_id",
    "disrupted_route_scenario_id",
    "route_change_basis",
    "uncertainty_kind",
    "all_modality_healthcare_isolation_verified",
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    analysis_run_ids: Vec<String>,
    baseline_scenario_id: String,
    report_title: String,
}

// Full input and artifact integrity are verified by Context. This second
// read streams past unrelated graph tables while retaining exact membership
// and complete rows for the report's own checks.
#[derive(Default, Deserialize)]
struct ReportRows {
    rows: Vec<Value>,
}
#[derive(Deserialize)]
struct ReportTables {
    isolation_scenario: ReportRows,
    care_origin: ReportRows,
    #[serde(default)]
    hazard_extent: ReportRows,
    #[serde(default)]
    infrastructure_dependency: ReportRows,
    #[serde(default)]
    covariate: ReportRows,
}
#[derive(Deserialize)]
struct ReportBundle {
    tables: ReportTables,
}
fn projected_bundle(path: &Path) -> Result<Value> {
    let ReportBundle { tables } = serde_json::from_reader(BufReader::new(fs::File::open(path)?))?;
    let mut selected = Map::new();
    for (name, table) in [
        ("isolation_scenario", tables.isolation_scenario),
        ("care_origin", tables.care_origin),
        ("hazard_extent", tables.hazard_extent),
        (
            "infrastructure_dependency",
            tables.infrastructure_dependency,
        ),
        ("covariate", tables.covariate),
    ] {
        let mut object = Map::new();
        object.insert("rows".into(), Value::Array(table.rows));
        selected.insert(name.to_owned(), Value::Object(object));
    }
    let mut root = Map::new();
    root.insert("tables".into(), Value::Object(selected));
    Ok(Value::Object(root))
}

fn text<'a>(value: &'a Value, field: &str) -> Result<&'a str> {
    value[field]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("disaster report requires {field}"))
}

fn number(value: &Value) -> Result<f64> {
    value
        .as_f64()
        .filter(|n| n.is_finite())
        .context("disaster report requires a finite measure")
}

fn selected(row: &Value, fields: &[&str]) -> Value {
    Value::Object(
        fields
            .iter()
            .map(|key| ((*key).to_owned(), row[*key].clone()))
            .collect(),
    )
}

fn equal_number(actual: &Value, expected: Option<f64>, field: &str) -> Result<()> {
    match expected {
        None => ensure!(
            actual.is_null(),
            "disaster producer invents unknown {field}"
        ),
        Some(expected) => ensure!(
            actual.as_f64().is_some_and(|actual| actual.is_finite()
                && (actual - expected).abs() <= 1e-8_f64.max(expected.abs() * 1e-12)),
            "disaster producer contradicts independent {field}"
        ),
    }
    Ok(())
}

fn tri(value: &Value, field: &str) -> Result<Option<bool>> {
    ensure!(value.get(field).is_some(), "origin evidence lacks {field}");
    ensure!(
        value[field].is_boolean() || value[field].is_null(),
        "origin evidence has an invalid tri-state"
    );
    Ok(value[field].as_bool())
}

fn and(a: Option<bool>, b: Option<bool>) -> Option<bool> {
    match (a, b) {
        (Some(false), _) | (_, Some(false)) => Some(false),
        (Some(true), Some(true)) => Some(true),
        _ => None,
    }
}

fn new_loss(baseline: Option<bool>, disrupted: Option<bool>) -> Option<bool> {
    and(baseline, disrupted.map(|value| !value))
}

fn artifact(directory: &Path, run: &Value, name: &str) -> Result<Value> {
    let record = run["parameters"]["artifact_files"]
        .as_array()
        .context("producing artifact inventory missing")?
        .iter()
        .find(|r| r["path"] == name)
        .with_context(|| format!("producing disaster artifact is absent: {name}"))?;
    let path = directory.join(name);
    ensure!(
        sha256_file(&path)? == record["sha256"],
        "producing disaster artifact hash mismatch: {name}"
    );
    contracts::read_json(&path)
}

/// Recompute logical population bounds from per-origin baseline/scenario facts.
/// This is separate from the production dependency/route implementation.
fn verify_origin_totals(row: &Value, evidence: &[Value], bundle: &Value) -> Result<Value> {
    let origins: BTreeMap<_, _> = contracts::rows(bundle, "care_origin")
        .iter()
        .map(|r| (r["origin_id"].as_str().unwrap(), r))
        .collect();
    let expected: BTreeSet<_> = row["origin_ids"]
        .as_array()
        .context("isolation origins absent")?
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect();
    let records: Vec<_> = evidence
        .iter()
        .filter(|r| r["isolation_id"] == row["isolation_id"])
        .collect();
    let actual: BTreeSet<_> = records
        .iter()
        .map(|r| text(r, "origin_id"))
        .collect::<Result<_>>()?;
    ensure!(
        actual == expected && records.len() == expected.len(),
        "origin evidence differs from the exact output support"
    );
    let mut mass = 0.0;
    let mut missing = 0_u64;
    let mut ml = 0.0;
    let mut mu = 0.0;
    let mut rl = 0.0;
    let mut ru = 0.0;
    let mut jl = 0.0;
    let mut ju = 0.0;
    let mut el = 0.0;
    let mut eu = 0.0;
    let mut unknown = 0.0;
    let mut baseline_mobile_deficit = 0.0;
    let mut scenario_mobile_deficit = 0.0;
    let mut baseline_ground_deficit = 0.0;
    let mut scenario_ground_deficit = 0.0;
    let mut duration: Option<(Option<f64>, Option<f64>)> = None;
    let mut person_hours_lower = 0.0;
    let mut person_hours_upper = 0.0;
    let exposure_only = row["evidence_mode"] == "hazard_exposure_screening";
    for record in &records {
        let id = text(record, "origin_id")?;
        let origin = origins
            .get(id)
            .context("origin evidence references an absent canonical origin")?;
        equal_number(
            &record["population"],
            origin["population"].as_f64(),
            "canonical origin population",
        )?;
        ensure!(
            record["population_status"] == origin["population_status"],
            "origin evidence changes population status"
        );
        let bm = tri(record, "baseline_mobile_available")?;
        let sm = tri(record, "disrupted_mobile_available")?;
        let br = tri(record, "baseline_ground_eligible")?;
        let sr = tri(record, "disrupted_ground_eligible")?;
        let exposed = tri(record, "exposure_state")?;
        let lower = record["mobile_outage_duration_lower_s"].as_f64();
        let upper = record["mobile_outage_duration_upper_s"].as_f64();
        ensure!(
            lower.is_some() == upper.is_some(),
            "partial per-origin shared duration"
        );
        if let (Some(lower), Some(upper)) = (lower, upper) {
            ensure!(
                lower.is_finite() && upper.is_finite() && 0.0 <= lower && lower <= upper,
                "invalid shared duration interval"
            );
        }
        if let Some(window) = duration {
            ensure!(
                window == (lower, upper),
                "nonuniform duration model cannot claim one shared outage window"
            );
        } else {
            duration = Some((lower, upper));
        }
        let Some(population) = record["population"].as_f64() else {
            missing += 1;
            continue;
        };
        ensure!(
            population.is_finite() && population >= 0.0,
            "invalid origin population"
        );
        mass += population;
        if exposed == Some(true) {
            el += population;
        }
        if exposed != Some(false) {
            eu += population;
        }
        if bm == Some(false) {
            baseline_mobile_deficit += population;
        }
        if sm == Some(false) {
            scenario_mobile_deficit += population;
        }
        if br == Some(false) {
            baseline_ground_deficit += population;
        }
        if sr == Some(false) {
            scenario_ground_deficit += population;
        }
        if exposure_only {
            unknown += population;
            continue;
        }
        let mobile = new_loss(bm, sm);
        let ground = new_loss(br, sr);
        let joint = and(mobile, ground);
        let origin_lower = lower.map(|duration| {
            if mobile == Some(true) {
                population * duration / 3600.0
            } else {
                0.0
            }
        });
        let origin_upper = upper.map(|duration| {
            if mobile != Some(false) {
                population * duration / 3600.0
            } else {
                0.0
            }
        });
        equal_number(
            &record["conditional_person_hours_lower"],
            origin_lower,
            "origin person-hours lower",
        )?;
        equal_number(
            &record["conditional_person_hours_upper"],
            origin_upper,
            "origin person-hours upper",
        )?;
        person_hours_lower += origin_lower.unwrap_or(0.0);
        person_hours_upper += origin_upper.unwrap_or(0.0);
        if mobile == Some(true) {
            ml += population;
        }
        if mobile != Some(false) {
            mu += population;
        }
        if ground == Some(true) {
            rl += population;
        }
        if ground != Some(false) {
            ru += population;
        }
        if joint == Some(true) {
            jl += population;
        }
        if joint != Some(false) {
            ju += population;
        }
        if mobile.is_none() || ground.is_none() {
            unknown += population;
        }
    }
    ensure!(mass.is_finite(), "origin sum overflow");
    ensure!(
        row["unknown_population_origins"].as_u64() == Some(missing),
        "unknown origin count contradicts evidence"
    );
    equal_number(
        &row["partial_known_population"],
        Some(mass),
        "partial_known_population",
    )?;
    let known = missing == 0;
    for field in ["baseline_population", "scenario_population"] {
        equal_number(&row[field], known.then_some(mass), field)?;
    }
    for (field, value) in [
        ("exposed_population_lower", el),
        ("exposed_population_upper", eu),
        ("unknown_population", unknown),
    ] {
        equal_number(&row[field], known.then_some(value), field)?;
    }
    for (field, value) in [
        ("mobile_loss_lower", ml),
        ("mobile_loss_upper", mu),
        ("ground_route_loss_lower", rl),
        ("ground_route_loss_upper", ru),
        ("joint_isolation_lower", jl),
        ("joint_isolation_upper", ju),
    ] {
        equal_number(
            &row[field],
            (known && !exposure_only).then_some(value),
            field,
        )?;
    }
    let (duration_lower, duration_upper) = duration.unwrap_or((None, None));
    ensure!(
        !exposure_only || (duration_lower.is_none() && duration_upper.is_none()),
        "exposure-only origin evidence assigns an outage duration"
    );
    equal_number(
        &row["mobile_outage_duration_lower_s"],
        duration_lower,
        "shared outage duration lower",
    )?;
    equal_number(
        &row["mobile_outage_duration_upper_s"],
        duration_upper,
        "shared outage duration upper",
    )?;
    equal_number(
        &row["conditional_person_hours_lower"],
        (known && !exposure_only && duration_lower.is_some()).then_some(person_hours_lower),
        "person-hours lower",
    )?;
    equal_number(
        &row["conditional_person_hours_upper"],
        (known && !exposure_only && duration_upper.is_some()).then_some(person_hours_upper),
        "person-hours upper",
    )?;
    Ok(
        json!({"origin_count":records.len(),"unknown_population_origins":missing,
        "baseline_known_mobile_deficit_population":known.then_some(baseline_mobile_deficit),
        "scenario_known_mobile_deficit_population":known.then_some(scenario_mobile_deficit),
        "baseline_known_ground_deficit_population":known.then_some(baseline_ground_deficit),
        "scenario_known_ground_deficit_population":known.then_some(scenario_ground_deficit),
        "definition":"New loss requires baseline availability and scenario unavailability. Baseline/current known deficits are separate descriptive counts; unknown states remain unclassified."}),
    )
}

fn safe_row(row: &Value, origin_check: Value) -> Value {
    let mut result = selected(row, CONTROL_FIELDS).as_object().unwrap().clone();
    result.insert("area_code".into(), row["area_code"].clone());
    result.insert(
        "unknown_population_origins".into(),
        row["unknown_population_origins"].clone(),
    );
    result.insert("limitations".into(), row["limitations"].clone());
    for field in SUM_FIELDS.iter().copied().chain([
        "mobile_outage_duration_lower_s",
        "mobile_outage_duration_upper_s",
        "mean_route_change_s",
    ]) {
        result.insert(field.to_owned(), row[field].clone());
        result.insert(
            format!("{field}_status"),
            row[format!("{field}_status")].clone(),
        );
    }
    result.insert("independent_origin_check".into(), origin_check);
    Value::Object(result)
}

fn vulnerability_context(row: &Value, bundle: &Value, settings: &Value) -> Result<Value> {
    let selectors = settings["vulnerability_covariates"]
        .as_array()
        .context("frozen vulnerability selectors absent")?;
    let mut context = Vec::new();
    let mut marginals = Vec::new();
    let total = row["scenario_population"].as_f64();
    for selector in selectors {
        let matches: Vec<_> = contracts::rows(bundle, "covariate")
            .iter()
            .filter(|candidate| {
                ["area_type", "area_code", "geography_version"]
                    .iter()
                    .all(|field| candidate[field] == row[field])
                    && [
                        "variable_id",
                        "reference_period",
                        "definition_version",
                        "stratum_id",
                    ]
                    .iter()
                    .all(|field| candidate[field] == selector[field])
            })
            .collect();
        ensure!(matches.len() <= 1, "duplicate vulnerability context grain");
        let mut reason = "not_present_at_exact_native_support";
        let mut count = None;
        if let Some(candidate) = matches.first() {
            reason = "incompatible_denominator_unit_or_measure_status";
            let known = ["value_status", "numerator_status", "denominator_status"]
                .iter()
                .all(|field| matches!(candidate[field].as_str(), Some("observed" | "estimated")));
            if candidate["unit"] == "persons"
                && candidate["reference_period"] == row["reference_period"]
                && known
                && let (Some(value), Some(numerator), Some(denominator), Some(total)) = (
                    candidate["value"].as_f64(),
                    candidate["numerator"].as_f64(),
                    candidate["denominator"].as_f64(),
                    total,
                )
                && value.is_finite()
                && numerator.is_finite()
                && denominator.is_finite()
                && (value - numerator).abs() <= 1e-8
                && (denominator - total).abs() <= 1e-8
                && 0.0 <= numerator
                && numerator <= denominator
            {
                count = Some(numerator);
                reason = "exact_native_count_with_matching_denominator";
                marginals.push(numerator);
            }
        }
        context.push(json!({"selector":selected(selector,&["variable_id","reference_period","definition_version","stratum_id"]),"marginal_persons":count,"status":if count.is_some(){"available"}else{"unavailable"},"reason":reason}));
    }
    let complete = !selectors.is_empty() && marginals.len() == selectors.len() && total.is_some();
    let lower = complete.then(|| marginals.iter().copied().fold(0.0, f64::max));
    let upper = complete.then(|| marginals.iter().sum::<f64>().min(total.unwrap()));
    equal_number(
        &row["vulnerability_union_lower"],
        lower,
        "vulnerability union lower",
    )?;
    equal_number(
        &row["vulnerability_union_upper"],
        upper,
        "vulnerability union upper",
    )?;
    if complete {
        ensure!(
            row["vulnerability_overlap_basis"] == "supported_union_bounds",
            "vulnerability union lacks its overlap definition"
        );
    }
    Ok(
        json!({"native_marginal_context":context,"union_lower":lower,"union_upper":upper,"new_loss_reweighting_performed":false,"interpretation":"Overlapping marginal groups remain context. Bounds do not create additional unique people or reweight the service-loss denominator."}),
    )
}

fn hazard_support(bundle: &Value, settings: &Value) -> Result<Value> {
    let mut types: BTreeMap<String, u64> = BTreeMap::new();
    let mut precision: BTreeMap<String, u64> = BTreeMap::new();
    let mut evidence: BTreeMap<String, u64> = BTreeMap::new();
    let mut proxy = 0_u64;
    let mut unknown_accuracy = 0_u64;
    let mut source_intervals = BTreeSet::new();
    let refs = settings["hazard_refs"]
        .as_array()
        .context("frozen hazard selectors absent")?;
    for reference in refs {
        let row = contracts::rows(bundle, "hazard_extent")
            .iter()
            .find(|row| {
                ["source_release_id", "hazard_id", "feature_id"]
                    .iter()
                    .all(|field| row[field] == reference[field])
            })
            .context("selected hazard feature absent")?;
        *types.entry(text(row, "fire_type")?.to_owned()).or_default() += 1;
        *precision
            .entry(text(row, "date_precision")?.to_owned())
            .or_default() += 1;
        *evidence
            .entry(text(row, "evidence_kind")?.to_owned())
            .or_default() += 1;
        proxy += u64::from(row["identity_kind"] == "source_feature_proxy");
        unknown_accuracy += u64::from(row["coordinate_accuracy_m"].is_null());
        source_intervals.insert(
            json!([
                row["observed_start"],
                row["observed_end"],
                row["temporal_status"]
            ])
            .to_string(),
        );
    }
    Ok(
        json!({"selected_feature_count":refs.len(),"source_feature_proxy_count":proxy,"unknown_coordinate_accuracy_count":unknown_accuracy,"fire_type_counts":types,"time_precision_counts":precision,"evidence_kind_counts":evidence,"distinct_source_time_supports":source_intervals.len(),"hazard_time_rule":settings["hazard_time_rule"],"interpretation":"Selected admitted source features, not independent incidents, complete regional hazards, asset failures or observed outages. Source timestamps do not establish operational temporal precision."}),
    )
}

#[derive(Default, serde::Serialize)]
struct ExposureCounts {
    object_count: usize,
    geometric_intersection_count: usize,
    no_geometric_intersection_count: usize,
    unknown_geometry_count: usize,
    exposure_positive_count: usize,
    exposure_negative_count: usize,
    exposure_unknown_count: usize,
}

/// Only counts leave the private native-intersection evidence. A geometric hit
/// and a positive exposure state differ when time, quality or wet/dry support
/// changes the interpretation of an intersecting feature.
fn exposure_support(evidence: &Value, settings: &Value) -> Result<Value> {
    ensure!(
        evidence["hazard_failure_inferred"] == false
            && evidence["hazard_time_rule"] == settings["hazard_time_rule"],
        "exposure evidence changes the declared hazard interpretation"
    );
    let key = |asset: &Value| {
        json!([
            asset["asset_type"],
            asset["asset_id"],
            asset["asset_version"]
        ])
        .to_string()
    };
    let mut expected = BTreeSet::new();
    for id in settings["origin_ids"]
        .as_array()
        .context("frozen origin selection absent")?
    {
        ensure!(
            expected.insert(key(
                &json!({"asset_type":"care_origin","asset_id":id,"asset_version":null})
            )),
            "duplicate frozen exposure origin"
        );
    }
    for asset in settings["exposure_assets"]
        .as_array()
        .context("frozen exposure selection absent")?
    {
        ensure!(
            expected.insert(key(asset)),
            "duplicate frozen exposure object"
        );
    }
    let feature_count = settings["hazard_refs"]
        .as_array()
        .context("frozen hazard selection absent")?
        .len();
    let objects = evidence["objects"]
        .as_array()
        .context("native exposure objects absent")?;
    let mut actual = BTreeSet::new();
    let mut counts: BTreeMap<String, ExposureCounts> = BTreeMap::new();
    for object in objects {
        let asset_type = text(&object["asset"], "asset_type")?;
        ensure!(
            ["care_origin", "radio_site", "facility", "road_edge"].contains(&asset_type),
            "unqualified exposure asset type"
        );
        ensure!(
            actual.insert(key(&object["asset"])),
            "duplicate native exposure object"
        );
        let hits = object["intersecting_feature_count"]
            .as_u64()
            .context("native exposure intersection count absent")?;
        ensure!(
            hits <= feature_count as u64,
            "native intersection count exceeds selected features"
        );
        let geometry = object["geometry_available"]
            .as_bool()
            .context("native geometry availability absent")?;
        let state = tri(object, "exposure_state")?;
        ensure!(
            geometry || (hits == 0 && state.is_none()),
            "missing geometry invents an exposure outcome"
        );
        ensure!(
            state != Some(true) || hits > 0,
            "positive exposure lacks a geometric intersection"
        );
        let item = counts.entry(asset_type.to_owned()).or_default();
        item.object_count += 1;
        if !geometry {
            item.unknown_geometry_count += 1;
        } else if hits > 0 {
            item.geometric_intersection_count += 1;
        } else {
            item.no_geometric_intersection_count += 1;
        }
        match state {
            Some(true) => item.exposure_positive_count += 1,
            Some(false) => item.exposure_negative_count += 1,
            None => item.exposure_unknown_count += 1,
        }
    }
    ensure!(
        actual == expected,
        "native exposure support differs from frozen objects"
    );
    Ok(json!({
        "object_count":objects.len(),"selected_feature_count":feature_count,
        "by_asset_type":counts,"hazard_time_rule":settings["hazard_time_rule"],
        "interpretation":"Counts refer only to selected objects and admitted features. Geometric intersection is separate from exposure after time/quality/observation checks. A negative result is not absence of all hazards or proof of safety; no asset failure or service loss is inferred.",
        "object_identities_exported":false,"topology_exported":false
    }))
}

fn complete_sum(rows: &[&Value], field: &str) -> Result<Option<f64>> {
    let mut total = 0.0;
    for row in rows {
        if row[field].is_null() {
            return Ok(None);
        }
        total += number(&row[field])?;
    }
    ensure!(total.is_finite(), "disaster report sum overflow");
    Ok(Some(total))
}

/// Each group has one native geography type/vintage, denominator, stratum and
/// scenario. We never combine overlapping strata into a distinct-person total.
fn aggregate_disjoint(ctx: &Context, rows: &[&Value]) -> Result<Vec<Value>> {
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    for row in rows {
        groups
            .entry(serde_json::to_string(&selected(row, CONTROL_FIELDS))?)
            .or_default()
            .push(*row);
    }
    let mut output = Vec::new();
    for group in groups.values() {
        let mut seen_origins = BTreeSet::new();
        let mut seen_areas = BTreeSet::new();
        for row in group {
            ensure!(
                seen_areas.insert(text(row, "area_code")?),
                "duplicate area in report aggregate"
            );
            for origin in row["origin_ids"].as_array().unwrap() {
                ensure!(
                    seen_origins.insert(origin.to_string()),
                    "overlapping origin population in report aggregate"
                );
            }
        }
        // Native interior intersection is a topology check only. No planar
        // degree-area value is exported as physical area or population.
        for (index, left) in group.iter().enumerate() {
            for right in &group[index + 1..] {
                let sql = format!(
                    "SELECT ST_Area(ST_Intersection(ST_GeomFromHEXWKB({}),ST_GeomFromHEXWKB({})))>0 AS overlapping;",
                    sql_literal(text(left, "geometry")?),
                    sql_literal(text(right, "geometry")?)
                );
                let result = ctx.query(&sql)?;
                ensure!(
                    result.first().and_then(|r| r["overlapping"].as_bool()) == Some(false),
                    "overlapping areas cannot form a distinct-person aggregate"
                );
            }
        }
        let mut result = selected(group[0], CONTROL_FIELDS)
            .as_object()
            .unwrap()
            .clone();
        result.insert("area_codes".into(), json!(seen_areas));
        result.insert("area_count".into(), json!(group.len()));
        result.insert(
            "aggregation_basis".into(),
            json!("same_native_area_type_vintage_stratum_disjoint_support"),
        );
        for field in SUM_FIELDS {
            result.insert((*field).to_owned(), json!(complete_sum(group, field)?));
        }
        let missing = group.iter().try_fold(0_u64, |sum, r| {
            sum.checked_add(r["unknown_population_origins"].as_u64().unwrap())
                .context("unknown origin count overflow")
        })?;
        result.insert("unknown_population_origins".into(), json!(missing));
        // Durations are retained per area. Adding them would have no meaningful
        // population interpretation; person-hours are additive when qualified.
        result.insert(
            "duration_aggregation".into(),
            json!("not_summed_see_per_area_bounds"),
        );
        output.push(Value::Object(result));
    }
    Ok(output)
}

fn safe_sources(sources: &[Value]) -> Vec<Value> {
    let mut output: Vec<_> = sources
        .iter()
        .map(|r| {
            selected(
                r,
                &[
                    "source_release_id",
                    "source_id",
                    "publisher",
                    "landing_url",
                    "release_label",
                    "published_at",
                    "retrieved_at",
                    "observed_start",
                    "observed_end",
                    "reference_period",
                    "period_type",
                    "date_precision",
                    "native_geography",
                    "native_resolution",
                    "source_crs",
                    "sha256",
                    "terms_sha256",
                    "evidence_url",
                ],
            )
        })
        .collect();
    output.sort_by_key(|r| r["source_release_id"].to_string());
    output
}

fn safe_assumptions(bundle: &Value, rows: &[&Value], evidence: &Value) -> Result<Value> {
    let versions: BTreeSet<_> = rows
        .iter()
        .filter_map(|r| r["dependency_version"].as_str())
        .collect();
    let mut states: BTreeMap<String, u64> = BTreeMap::new();
    let mut relations: BTreeMap<String, u64> = BTreeMap::new();
    let mut groups = BTreeSet::new();
    let mut failure_groups = BTreeSet::new();
    for edge in contracts::rows(bundle, "infrastructure_dependency")
        .iter()
        .filter(|r| versions.contains(r["dependency_version"].as_str().unwrap()))
    {
        *states
            .entry(edge["evidence_state"].as_str().unwrap().to_owned())
            .or_default() += 1;
        *relations
            .entry(edge["relation_type"].as_str().unwrap().to_owned())
            .or_default() += 1;
        groups.insert(
            json!([
                edge["dependency_version"],
                edge["downstream_asset_type"],
                edge["downstream_asset_id"],
                edge["dependency_group_id"]
            ])
            .to_string(),
        );
        if let Some(group) = edge["common_failure_group"].as_str() {
            failure_groups.insert(group);
        }
    }
    ensure!(
        evidence["failure_probabilities_assigned"] == false,
        "unqualified failure-probability claim"
    );
    let declared = &evidence["declared_assumptions"];
    let mut model = Value::Null;
    if !declared["backup_model"].is_null() {
        let raw = &declared["backup_model"];
        let grid = number(&raw["grid_outage_duration_s"])?;
        let backup_lower = number(&raw["backup_duration_lower_s"])?;
        let backup_upper = number(&raw["backup_duration_upper_s"])?;
        ensure!(
            grid >= 0.0 && backup_lower >= 0.0 && backup_lower <= backup_upper,
            "invalid declared backup assumptions"
        );
        let lower = (grid - backup_upper).max(0.0);
        let upper = (grid - backup_lower).max(0.0);
        for row in rows
            .iter()
            .filter(|row| row["evidence_mode"] == "conditional_infrastructure_scenario")
        {
            equal_number(
                &row["mobile_outage_duration_lower_s"],
                Some(lower),
                "backup rule lower duration",
            )?;
            equal_number(
                &row["mobile_outage_duration_upper_s"],
                Some(upper),
                "backup rule upper duration",
            )?;
        }
        model = selected(
            raw,
            &[
                "grid_outage_duration_s",
                "backup_duration_lower_s",
                "backup_duration_upper_s",
                "grid_duration_raw",
                "backup_duration_raw",
                "assumption_note",
            ],
        );
        model["derived_outage_lower_s"] = json!(lower);
        model["derived_outage_upper_s"] = json!(upper);
        model["interpretation"] = json!(
            "One shared conditional window: common start, stipulated load/recharge/restoration assumptions; not measured engineering runtime. Durations are not summed across areas."
        );
    }
    Ok(
        json!({"dependency_versions":versions,"edge_count_by_evidence_state":states,"edge_count_by_relation":relations,"dependency_group_count":groups.len(),"documented_or_assumed_common_failure_group_count":failure_groups.len(),
        "assumption_set_id":declared["assumption_set_id"],"failure_model_id":declared["failure_model_id"],"purpose":declared["purpose"],
        "declared_asset_state_count":declared["asset_states"].as_array().map(Vec::len).unwrap_or(0),"declared_failed_common_group_count":declared["failed_common_groups"].as_array().map(Vec::len).unwrap_or(0),"backup_model":model,
        "logic":"All required groups must be satisfied; alternatives apply only inside their own group. Incomplete topology stays unknown unless known facts determine the result.","physical_independence_inferred_from_carrier_labels":false,"failure_probabilities_assigned":false,"topology_exported":false}),
    )
}

fn escaped(value: &str) -> String {
    value
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&#39;")
}

type PolygonRings = Vec<Vec<(f64, f64)>>;

fn map_coordinates(value: &Value) -> Result<Vec<PolygonRings>> {
    ensure!(
        value["type"] == "MultiPolygon",
        "local map requires exact MultiPolygon support"
    );
    value["coordinates"]
        .as_array()
        .context("map coordinates absent")?
        .iter()
        .map(|polygon| {
            polygon
                .as_array()
                .context("map polygon rings absent")?
                .iter()
                .map(|ring| {
                    ring.as_array()
                        .context("map ring coordinates absent")?
                        .iter()
                        .map(|point| {
                            let point = point.as_array().context("map point absent")?;
                            ensure!(point.len() == 2, "map coordinates must be 2D");
                            Ok((number(&point[0])?, number(&point[1])?))
                        })
                        .collect()
                })
                .collect()
        })
        .collect()
}

fn local_map(ctx: &Context, rows: &[&Value]) -> Result<()> {
    let directory = ctx.output.join("local-map");
    fs::create_dir(&directory)?;
    let mut html = String::from(
        "<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Local disaster scenario map</title><style>body{font:18px system-ui;max-width:1000px;margin:auto;padding:24px;color:#17212b;background:#fff}svg{width:100%;max-height:450px;border:1px solid #64748b}table{border-collapse:collapse}th,td{padding:8px;border:1px solid #64748b;text-align:left}.note{background:#fff4d4;padding:16px}</style><h1>Local disaster scenario map</h1><p class=\"note\">Local analytical view only. Exact reporting-area polygons are shown in a nonmetric geographic view. Areas are not household exposure, an operational evacuation map or an empirically validated outage. Redistribution permission has not been granted. Origin points, events and network topology are omitted.</p>",
    );
    writeln!(
        html,
        "<p>Parent report run: <code>{}</code>. This map is hashed by that run's local artifact manifest.</p>",
        escaped(&ctx.run_id)
    )?;
    for row in rows {
        let result = ctx.query(&format!(
            "SELECT CAST(ST_AsGeoJSON(ST_GeomFromHEXWKB({})) AS VARCHAR) AS feature;",
            sql_literal(text(row, "geometry")?)
        ))?;
        let feature: Value = serde_json::from_str(
            result
                .first()
                .and_then(|r| r["feature"].as_str())
                .context("native map conversion failed")?,
        )?;
        let polygons = map_coordinates(&feature)?;
        let points: Vec<_> = polygons.iter().flatten().flatten().copied().collect();
        ensure!(!points.is_empty(), "map area is empty");
        let (mut minx, mut miny, mut maxx, mut maxy) = (
            f64::INFINITY,
            f64::INFINITY,
            f64::NEG_INFINITY,
            f64::NEG_INFINITY,
        );
        for (x, y) in points {
            minx = minx.min(x);
            maxx = maxx.max(x);
            miny = miny.min(y);
            maxy = maxy.max(y);
        }
        ensure!(maxx > minx && maxy > miny, "map area has degenerate bounds");
        let sx = 760.0 / (maxx - minx);
        let sy = 360.0 / (maxy - miny);
        let scale = sx.min(sy);
        let label = format!(
            "{}: {} {} ({})",
            text(row, "scenario_id")?,
            text(row, "area_type")?,
            text(row, "area_code")?,
            text(row, "geography_version")?
        );
        let mut path = String::new();
        for polygon in polygons {
            for ring in polygon {
                for (index, (x, y)) in ring.iter().enumerate() {
                    write!(
                        path,
                        "{} {:.4} {:.4} ",
                        if index == 0 { "M" } else { "L" },
                        20.0 + (x - minx) * scale,
                        380.0 - (y - miny) * scale
                    )?;
                }
                path.push_str("Z ");
            }
        }
        writeln!(
            html,
            "<section><h2>{}</h2><svg viewBox=\"0 0 800 400\" role=\"img\" aria-label=\"{}\"><title>{}</title><desc>Exact shared-area polygon. The adjacent table gives scenario bounds; the fill does not imply every location has the same outcome.</desc><path d=\"{}\" fill=\"#9bbfd6\" stroke=\"#12334a\" stroke-width=\"2\" fill-rule=\"evenodd\"/></svg><table><caption>Aggregate scenario evidence</caption><thead><tr><th>Measure</th><th>Lower</th><th>Upper</th></tr></thead><tbody>",
            escaped(&label),
            escaped(&label),
            escaped(&label),
            path
        )?;
        for (name, prefix) in [
            ("Exposed population", "exposed_population"),
            ("New mobile loss", "mobile_loss"),
            ("New ground-access loss", "ground_route_loss"),
            ("Joint new loss", "joint_isolation"),
        ] {
            writeln!(
                html,
                "<tr><th>{}</th><td>{}</td><td>{}</td></tr>",
                name,
                escaped(&cell(&row[format!("{prefix}_lower")])),
                escaped(&cell(&row[format!("{prefix}_upper")]))
            )?;
        }
        writeln!(
            html,
            "</tbody></table><p>Evidence mode: {}. Unknown population: {}. Vulnerability stratum: {}. These are logical support bounds, not probabilities or confidence intervals.</p></section>",
            escaped(text(row, "evidence_mode")?),
            escaped(&cell(&row["unknown_population"])),
            escaped(text(row, "vulnerability_stratum")?)
        )?;
    }
    html.push_str("</html>");
    fs::write(directory.join("map.html"), html)?;
    Ok(())
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        ctx.job.assets.len() == 1 && ctx.job.assets[0].role == "protocol",
        "disaster report requires exactly one protocol asset"
    );
    ensure!(
        !p.report_title.trim().is_empty() && p.report_title.len() <= 2000,
        "disaster report title must be bounded and nonempty"
    );
    ensure!(
        !p.analysis_run_ids.is_empty()
            && p.analysis_run_ids.len() <= 100
            && !p.baseline_scenario_id.trim().is_empty(),
        "disaster report requires analyses and baseline"
    );
    let requested: BTreeSet<_> = p.analysis_run_ids.iter().cloned().collect();
    ensure!(
        requested.len() == p.analysis_run_ids.len(),
        "duplicate selected disaster analysis run"
    );
    let asset = ctx.asset("protocol")?;
    let protocol = contracts::read_json(&asset.path)?;
    let protocol_hash = sha256_file(&asset.path)?;
    ensure!(
        asset.receipt["sha256"] == protocol_hash,
        "protocol bytes differ from receipt"
    );
    let protocol_id = text(&protocol, "protocol_id")?;
    temporal::Instant::parse(text(&protocol, "created_at")?)?;
    let mut declared = BTreeMap::new();
    for scenario in protocol["scenarios"]
        .as_array()
        .context("protocol scenarios absent")?
    {
        ensure!(
            declared
                .insert(text(scenario, "scenario_id")?.to_owned(), scenario)
                .is_none(),
            "duplicate protocol scenario"
        );
    }
    let all_runs = contracts::rows(&ctx.bundle, "run_manifest");
    let mut seen_scenarios = BTreeSet::new();
    let mut reports = Vec::new();
    let mut all_map_rows = Vec::new();
    for id in &requested {
        let producer = all_runs
            .iter()
            .find(|r| r["run_id"] == *id)
            .context("selected disaster producer is absent")?;
        ensure!(
            producer["command"] == "dhe run disaster-analyse --offline",
            "disaster report requires an exact disaster-analyse producer"
        );
        let mut direct = None;
        for dependency in &ctx.job.dependencies {
            let directory = dependency
                .path
                .parent()
                .context("dependency directory absent")?;
            let manifest = directory.join("manifest.json");
            if !manifest.exists() {
                continue;
            }
            let candidate = contracts::read_json(&manifest)?;
            if candidate["run_id"] == *id {
                ensure!(
                    candidate == *producer,
                    "dependency manifest differs from selected producer"
                );
                ensure!(direct.is_none(), "duplicate direct producing dependency");
                direct = Some((
                    directory.to_path_buf(),
                    projected_bundle(&dependency.path)?,
                    dependency.sha256.clone(),
                ));
            }
        }
        let (directory, bundle, bundle_hash) =
            direct.context("report requires a direct verified producing analysis dependency")?;
        let diagnostics = &producer["parameters"]["adapter_diagnostics"];
        ensure!(
            diagnostics["engine"] == ENGINE && diagnostics["scientific_review_state"] == STATE,
            "unqualified disaster analysis diagnostic identity"
        );
        ensure!(
            diagnostics["protocol_sha256"] == protocol_hash
                && diagnostics["protocol_id"] == protocol_id,
            "disaster producer protocol hash or identity mismatch"
        );
        let scenario_id = text(diagnostics, "scenario_id")?;
        ensure!(
            seen_scenarios.insert(scenario_id.to_owned()),
            "duplicate selected scenario"
        );
        let scenario = declared
            .get(scenario_id)
            .context("produced scenario absent from frozen protocol")?;
        let original = artifact(&directory, producer, "job.original.json")?;
        ensure!(
            original["operation"] == "disaster-analyse"
                && original["parameters"] == scenario["settings"]
                && scenario["settings"]["scenario_id"] == scenario_id,
            "original producing job differs from exact frozen protocol"
        );
        ensure!(
            original["assets"]
                .as_array()
                .context("original assets absent")?
                .iter()
                .any(|a| a["role"] == "protocol" && a["receipt"]["sha256"] == protocol_hash),
            "original producer used a different protocol asset"
        );
        ensure!(
            producer["inputs"]
                .as_array()
                .context("producer input receipts absent")?
                .iter()
                .any(|r| r["sha256"] == protocol_hash),
            "protocol is outside producer input closure"
        );
        let origins = artifact(&directory, producer, "disaster-origin-evidence.json")?;
        let exposure = artifact(&directory, producer, "disaster-exposure-evidence.json")?;
        let assumptions = artifact(&directory, producer, "disaster-assumption-evidence.json")?;
        let projection = artifact(&directory, producer, "disaster-scientific-projection.json")?;
        ensure!(
            sha256_file(&directory.join("disaster-scientific-projection.json"))?
                == diagnostics["scientific_projection_sha256"],
            "scientific projection hash differs from diagnostics"
        );
        let exposure_counts = exposure_support(&exposure, &scenario["settings"])?;
        let _ = projection; // Private rows and locations are not copied into report/.
        let origins = origins["origins"]
            .as_array()
            .context("origin evidence must contain an origins array")?;
        let mut rows: Vec<&Value> = contracts::rows(&bundle, "isolation_scenario")
            .iter()
            .filter(|r| r["run_id"] == *id)
            .collect();
        ensure!(
            !rows.is_empty(),
            "selected disaster analysis has no outcomes"
        );
        rows.sort_by_key(|row| row.to_string());
        let mut merged: Vec<&Value> = contracts::rows(&ctx.bundle, "isolation_scenario")
            .iter()
            .filter(|row| row["run_id"] == *id)
            .collect();
        merged.sort_by_key(|row| row.to_string());
        ensure!(
            rows == merged,
            "selected outcome membership differs from exact admitted producer"
        );
        ensure!(
            rows.iter().all(|row| row["scenario_id"] == scenario_id),
            "selected outcome differs from admitted producer"
        );
        let evidence_count: usize = rows
            .iter()
            .map(|r| r["origin_ids"].as_array().unwrap().len())
            .sum();
        ensure!(
            origins.len() == evidence_count,
            "origin evidence omits or duplicates output support"
        );
        let mut areas = Vec::new();
        for row in &rows {
            let mut area = safe_row(row, verify_origin_totals(row, origins, &bundle)?);
            area["vulnerability_context"] =
                vulnerability_context(row, &bundle, &scenario["settings"])?;
            areas.push(area);
        }
        let mut source_hashes: Vec<_> = producer["inputs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|r| r["sha256"].clone())
            .collect();
        source_hashes.sort_by_key(Value::to_string);
        source_hashes.dedup();
        reports.push(json!({"scenario_id":scenario_id,"analysis_run_id":id,"source_bundle_sha256":bundle_hash,"code_commit":producer["code_commit"],"build_source_dirty":producer["parameters"]["build_source_dirty"],"executable_sha256":producer["parameters"]["executable_sha256"],"settings_sha256":sha256_bytes(&serde_json::to_vec(&scenario["settings"])?),"source_asset_sha256":source_hashes,"scientific_projection_sha256":diagnostics["scientific_projection_sha256"],"per_area":areas,"disjoint_area_aggregates":aggregate_disjoint(ctx,&rows)?,"dependency_assumption_catalogue":safe_assumptions(&bundle,&rows,&assumptions)?,"hazard_source_support":hazard_support(&bundle,&scenario["settings"])?,"asset_exposure_support":exposure_counts,"scientific_review_state":STATE}));
        all_map_rows.extend(merged);
    }
    ensure!(
        seen_scenarios.contains(&p.baseline_scenario_id),
        "baseline scenario was not selected"
    );
    reports.sort_by_key(|r| r["scenario_id"].to_string());
    all_map_rows.sort_by_key(|row| row.to_string());
    let sources: Vec<_> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|r| {
            r["receipt_status"] == "verified_asset" && r["analysis_eligibility"] == "eligible"
        })
        .cloned()
        .collect();
    let licences = source_licence_report(&sources, "local_review", false, None)?;
    let not_reported: Vec<_> = declared
        .keys()
        .filter(|id| !seen_scenarios.contains(*id))
        .cloned()
        .collect();
    let admissions:Vec<_>=all_runs.iter().filter(|r|r["parameters"]["adapter_diagnostics"]["adapter"]=="ga_historical_fire_esrijson_v1").map(|r|json!({"run_id":r["run_id"],"summary":selected(&r["parameters"]["adapter_diagnostics"],&["source_release_id","source_feature_count","admitted_feature_count","excluded_feature_count","exclusion_counts","source_type_counts","admitted_type_counts","analysis_mode","incident_identity","geometry_repair","limitations"])})).collect();
    let summary = json!({"schema_version":"track04-local-aggregate-report-1","report_title":p.report_title,"baseline_scenario_id":p.baseline_scenario_id,"scientific_review_state":STATE,
        "protocol":{"protocol_id":protocol_id,"sha256":protocol_hash,"created_at":protocol["created_at"],"matched_exact_producing_settings":true,"prospective_preregistration_verified":false,"declared_scenarios":declared.len(),"reported_scenarios":reports.len(),"not_reported_scenario_ids":not_reported},
        "scenarios":reports,"source_admission_summaries":admissions,"source_vintages":safe_sources(&sources),"source_licence_report":licences,"publication_performed":false,"geometry_included":false,"observed_outage_validation_available":false,
        "interpretation":"Conditional new service/access losses and hazard-exposure scenarios only. Bounds reflect unknown evidence, not confidence intervals or failure probabilities. These are not observed outages, validated resilience predictions or all-modality healthcare isolation."});
    let directory = ctx.output.join("report");
    fs::create_dir(&directory)?;
    fs::write(
        directory.join("summary.json"),
        serde_json::to_vec_pretty(&summary)?,
    )?;
    fs::write(
        directory.join("source-licences.json"),
        serde_json::to_vec_pretty(&licences)?,
    )?;
    fs::write(directory.join("report.md"), markdown(&summary)?)?;
    fs::write(directory.join("scenarios.csv"), csv(&summary)?)?;
    let mut files = Vec::new();
    for name in [
        "report.md",
        "summary.json",
        "scenarios.csv",
        "source-licences.json",
    ] {
        files.push(json!({"path":name,"sha256":sha256_file(&directory.join(name))?}));
    }
    let manifest = json!({"schema_version":"track04-portable-report-1","report_run_id":ctx.run_id,"files":files,"analysis_run_ids":requested,"scenario_count":reports.len(),"protocol":summary["protocol"],"scientific_review_state":STATE,"source_licence_report":licences,"source_vintages":summary["source_vintages"],"network_mode":"offline","geometry_included":false,"publication_performed":false,"observed_outage_validation_available":false,"executable_sha256":executable_sha256()?,"code_commit":env!("DHE_BUILD_COMMIT"),"build_source_dirty":env!("DHE_BUILD_SOURCE_DIRTY")=="true",
        "scope":"Only report/ is the portable aggregate directory. Parent canonical data, private evidence and the local map remain local analytical artifacts; redistribution permission is not granted.","local_map_included":false,
        "excluded_fields":["geometry","coordinates","origin_id","origin_ids","feature_id","source_event_id","source_properties","upstream_asset_id","downstream_asset_id","facility_point"],"csv_text_policy":"All fields quoted; formula-like source text stays literal."});
    fs::write(
        directory.join("manifest.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    local_map(ctx, &all_map_rows)?;
    Ok(
        json!({"report_directory":"report","portable_manifest":"report/manifest.json","local_map":"local-map/map.html","local_map_scope":"local_analytical_only_no_redistribution_permission","analysis_count":requested.len(),"scientific_review_state":STATE,"source_licence_decision":licences["decision"],"canonical_rows_reestimated":false,"observed_outage_validation_available":false}),
    )
}

fn markdown(summary: &Value) -> Result<String> {
    let mut out = format!("# {}\n\n", clean_text(text(summary, "report_title")?));
    out.push_str("**Local conditional research report. External scientific review is pending.** Hazard exposure, stipulated infrastructure failure and observed outage are separate evidence. No empirical outage validation is available. Mobile/ground-access isolation does not establish all-modality healthcare isolation.\n\n");
    writeln!(
        out,
        "Frozen protocol {}; SHA256 {}. Exact producing settings matched; prospective preregistration is not inferred.\n",
        cell(&summary["protocol"]["protocol_id"]),
        cell(&summary["protocol"]["sha256"])
    )?;
    out.push_str("## Area and scenario bounds\n\nPopulation and exposure/loss bounds use persons. Loss means a **new loss from baseline availability**. Existing baseline deficits are reported separately. Ground access uses each declared travel-time threshold. Logical bounds are not confidence intervals or failure probabilities; unknown population is explicit. Vulnerability strata may overlap and are not added together.\n\n| Scenario | Area / vintage | Stratum | Evidence mode | Population | Exposed population | New mobile loss | New ground loss | Joint new loss | Unknown | Conditional person-hours | Vulnerability union |\n| --- | --- | --- | --- | ---: | --- | --- | --- | --- | ---: | --- | --- |\n");
    for scenario in summary["scenarios"].as_array().unwrap() {
        for row in scenario["per_area"].as_array().unwrap() {
            let range = |prefix: &str| {
                if row[format!("{prefix}_lower")].is_null()
                    && row[format!("{prefix}_upper")].is_null()
                    && row[format!("{prefix}_lower_status")]
                        == row[format!("{prefix}_upper_status")]
                {
                    let status = row[format!("{prefix}_lower_status")]
                        .as_str()
                        .unwrap_or("unavailable")
                        .replace('_', " ");
                    return clean_text(&status);
                }
                format!(
                    "{}–{}",
                    cell(&row[format!("{prefix}_lower")]),
                    cell(&row[format!("{prefix}_upper")])
                )
            };
            writeln!(
                out,
                "| {} | {} {} / {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |",
                cell(&row["scenario_id"]),
                cell(&row["area_type"]),
                cell(&row["area_code"]),
                cell(&row["geography_version"]),
                cell(&row["vulnerability_stratum"]),
                cell(&row["evidence_mode"]),
                cell(&row["scenario_population"]),
                range("exposed_population"),
                range("mobile_loss"),
                range("ground_route_loss"),
                range("joint_isolation"),
                cell(&row["unknown_population"]),
                range("conditional_person_hours"),
                range("vulnerability_union")
            )?;
        }
    }
    out.push_str("\nExposure-only loss fields are not applicable; intersecting a hazard does not assign failure. Unknown denotes an applicable measure with insufficient evidence. The CSV preserves each measure's status, including estimated and observed values. Shared RAN, backhaul or power groups do not become independent because carriers have different names. Missing topology is not proof of an outage. Backup windows and person-hours are conditional assumptions, not measured runtime. Durations use seconds and are not summed across areas.\n\nOnly same-vintage, same-denominator, same-stratum disjoint areas can be aggregated. The JSON retains those grouped totals; no cross-stratum unique-person total is created. A separate local map uses exact shared-area polygons in a nonmetric geographic view, outside this portable directory. It is not an operational evacuation or dispatch map.\n\n## Source attribution and sharing\n\nThis report is for local review only. Source access does not grant redistribution permission. ODbL obligations and conditional/no-derivatives source terms remain in the pinned licence report; no output licence is assigned.\n\n");
    for scenario in summary["scenarios"].as_array().unwrap() {
        writeln!(
            out,
            "### {}: support and unknowns\n",
            cell(&scenario["scenario_id"])
        )?;
        for row in scenario["per_area"].as_array().unwrap() {
            writeln!(
                out,
                "Declared scenario interval: {} to {} ({}). Population reference: {} / {}, basis {}; origin method: {}. Exposure population basis: {}.\n",
                cell(&row["scenario_start"]),
                cell(&row["scenario_end"]),
                cell(&row["temporal_alignment"]),
                cell(&row["population_concept"]),
                cell(&row["reference_period"]),
                cell(&row["population_basis"]),
                cell(&row["origin_method"]),
                cell(&row["exposure_population_basis"])
            )?;
            writeln!(
                out,
                "- {} {} / {}: partial known population {}; origins with missing population {}; unknown scenario-outcome population {}. Known baseline mobile/ground deficits: {} / {}; known scenario mobile/ground deficits: {} / {}.\n",
                cell(&row["area_type"]),
                cell(&row["area_code"]),
                cell(&row["geography_version"]),
                cell(&row["partial_known_population"]),
                cell(&row["unknown_population_origins"]),
                cell(&row["unknown_population"]),
                cell(&row["independent_origin_check"]["baseline_known_mobile_deficit_population"]),
                cell(&row["independent_origin_check"]["baseline_known_ground_deficit_population"]),
                cell(&row["independent_origin_check"]["scenario_known_mobile_deficit_population"]),
                cell(&row["independent_origin_check"]["scenario_known_ground_deficit_population"])
            )?;
        }
        out.push_str("Selected-object exposure counts keep geometric intersections separate from the exposure state after source time, quality and observation checks. A negative result is limited to the selected admitted features; it is not absence of all hazards or proof of safety. No asset identities, locations or topology are included.\n\n| Asset type | Objects | Geometric intersection | No geometric intersection | Geometry unknown | Exposure positive | Exposure negative | Exposure unknown |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n");
        for (asset_type, counts) in scenario["asset_exposure_support"]["by_asset_type"]
            .as_object()
            .unwrap()
        {
            writeln!(
                out,
                "| {} | {} | {} | {} | {} | {} | {} | {} |",
                clean_text(asset_type),
                cell(&counts["object_count"]),
                cell(&counts["geometric_intersection_count"]),
                cell(&counts["no_geometric_intersection_count"]),
                cell(&counts["unknown_geometry_count"]),
                cell(&counts["exposure_positive_count"]),
                cell(&counts["exposure_negative_count"]),
                cell(&counts["exposure_unknown_count"])
            )?;
        }
        out.push('\n');
        let support = &scenario["hazard_source_support"];
        writeln!(
            out,
            "Selected hazard features: {}; feature proxies without incident identity: {}; unknown coordinate accuracy: {}. Source time precision: {}. Fire-type counts: {}. These are source features, not independent incident counts.\n",
            cell(&support["selected_feature_count"]),
            cell(&support["source_feature_proxy_count"]),
            cell(&support["unknown_coordinate_accuracy_count"]),
            cell(&support["time_precision_counts"]),
            cell(&support["fire_type_counts"])
        )?;
    }
    for admission in summary["source_admission_summaries"].as_array().unwrap() {
        let a = &admission["summary"];
        writeln!(
            out,
            "Source admission {}: {} original features, {} admitted, {} excluded. Exclusion counts: {}. Original source bytes and exclusions remain in the local audit; no geometry repair or date swapping is inferred.\n",
            cell(&a["source_release_id"]),
            cell(&a["source_feature_count"]),
            cell(&a["admitted_feature_count"]),
            cell(&a["excluded_feature_count"]),
            cell(&a["exclusion_counts"])
        )?;
    }
    for source in summary["source_licence_report"]["sources"]
        .as_array()
        .unwrap()
    {
        writeln!(
            out,
            "- **{}** — {}; terms SHA256 {}.\n",
            cell(&source["source_release_id"]),
            cell(&source["attribution"]),
            cell(&source["terms_sha256"])
        )?;
    }
    Ok(out)
}

fn csv(summary: &Value) -> Result<String> {
    let mut fields: Vec<String> = [
        "scenario_id",
        "area_type",
        "area_code",
        "geography_version",
        "service_id",
        "access_threshold_s",
        "vulnerability_stratum",
        "evidence_mode",
        "population_concept",
        "reference_period",
        "population_basis",
        "origin_method",
        "exposure_population_basis",
        "scenario_start",
        "scenario_end",
        "temporal_alignment",
        "unknown_population_origins",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    for field in SUM_FIELDS.iter().copied().chain([
        "mobile_outage_duration_lower_s",
        "mobile_outage_duration_upper_s",
        "mean_route_change_s",
    ]) {
        fields.push(field.to_owned());
        fields.push(format!("{field}_status"));
    }
    let quoted = |value: &Value| format!("\"{}\"", csv_cell(value).replace('"', "\"\""));
    let mut out = fields
        .iter()
        .map(|field| quoted(&json!(field)))
        .collect::<Vec<_>>()
        .join(",");
    out.push('\n');
    for scenario in summary["scenarios"].as_array().unwrap() {
        for row in scenario["per_area"].as_array().unwrap() {
            out.push_str(
                &fields
                    .iter()
                    .map(|field| quoted(&row[field]))
                    .collect::<Vec<_>>()
                    .join(","),
            );
            out.push('\n');
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn projection_preserves_exact_outcomes_without_loading_unrelated_graphs() {
        let outcomes = json!([{"marker":"chosen-outcome","population":40.0}]);
        let input = json!({"tables":{"isolation_scenario":{"rows":outcomes.clone()},"care_origin":{"rows":[]},"road_edge":{"rows":[{"geometry":"unused-graph-data"}]}}});
        let file = tempfile::NamedTempFile::new().unwrap();
        fs::write(file.path(), serde_json::to_vec(&input).unwrap()).unwrap();
        let projected = projected_bundle(file.path()).unwrap();
        assert_eq!(projected["tables"]["isolation_scenario"]["rows"], outcomes);
        assert!(projected["tables"].get("road_edge").is_none());
        assert!(!projected.to_string().contains("unused-graph-data"));
        fs::write(file.path(), b"{\"tables\":{\"care_origin\":{\"rows\":[]}}}").unwrap();
        assert!(projected_bundle(file.path()).is_err());
    }
    fn fixture() -> Value {
        serde_json::from_str(include_str!("../fixtures/disaster/minimal.json")).unwrap()
    }
    fn origin_evidence(bundle: &Value, row: &Value) -> Vec<Value> {
        contracts::rows(bundle,"care_origin").iter().enumerate().map(|(index,origin)|json!({
            "isolation_id":row["isolation_id"],"origin_id":origin["origin_id"],"population":origin["population"],"population_status":origin["population_status"],
            "baseline_mobile_available":true,"disrupted_mobile_available":index==2,
            "baseline_ground_eligible":true,"disrupted_ground_eligible":index!=1,"exposure_state":index!=2,
            "mobile_outage_duration_lower_s":null,"mobile_outage_duration_upper_s":null,
            "conditional_person_hours_lower":null,"conditional_person_hours_upper":null
        })).collect()
    }
    #[test]
    fn independently_recomputed_known_losses_are_75_35_35() {
        let bundle = fixture();
        let row = &contracts::rows(&bundle, "isolation_scenario")[0];
        let evidence = origin_evidence(&bundle, row);
        let check = verify_origin_totals(row, &evidence, &bundle).unwrap();
        assert_eq!(
            check["scenario_known_mobile_deficit_population"],
            json!(75.0)
        );
        assert_eq!(
            check["scenario_known_ground_deficit_population"],
            json!(35.0)
        );
        let mut impossible = row.clone();
        impossible["joint_isolation_upper"] = json!(110.0);
        assert!(verify_origin_totals(&impossible, &evidence, &bundle).is_err());
    }
    #[test]
    fn unknown_serving_relation_keeps_the_independent_40_75_interval() {
        let bundle = fixture();
        let row = &contracts::rows(&bundle, "isolation_scenario")[1];
        let mut evidence = origin_evidence(&bundle, row);
        evidence[1]["disrupted_mobile_available"] = Value::Null;
        verify_origin_totals(row, &evidence, &bundle).unwrap();
        let mut false_certainty = row.clone();
        false_certainty["mobile_loss_lower"] = json!(75.0);
        assert!(verify_origin_totals(&false_certainty, &evidence, &bundle).is_err());
    }
    #[test]
    fn four_hour_window_yields_300_person_hours() {
        let bundle = fixture();
        let mut row = contracts::rows(&bundle, "isolation_scenario")[0].clone();
        row["mobile_outage_duration_lower_s"] = json!(14400.0);
        row["mobile_outage_duration_upper_s"] = json!(14400.0);
        row["conditional_person_hours_lower"] = json!(300.0);
        row["conditional_person_hours_upper"] = json!(300.0);
        let mut evidence = origin_evidence(&bundle, &row);
        for (index, record) in evidence.iter_mut().enumerate() {
            record["mobile_outage_duration_lower_s"] = json!(14400.0);
            record["mobile_outage_duration_upper_s"] = json!(14400.0);
            let hours = [160.0, 140.0, 0.0][index];
            record["conditional_person_hours_lower"] = json!(hours);
            record["conditional_person_hours_upper"] = json!(hours);
        }
        verify_origin_totals(&row, &evidence, &bundle).unwrap();
        evidence[0]["conditional_person_hours_lower"] = json!(40.0);
        assert!(verify_origin_totals(&row, &evidence, &bundle).is_err());
    }
    #[test]
    fn native_vulnerability_marginals_produce_30_40_not_50() {
        let mut bundle = fixture();
        let mut row = contracts::rows(&bundle, "isolation_scenario")[0].clone();
        row["scenario_population"] = json!(40);
        row["vulnerability_union_lower"] = json!(30);
        row["vulnerability_union_upper"] = json!(40);
        row["vulnerability_overlap_basis"] = json!("supported_union_bounds");
        let selectors:Vec<_>=["older_alone","chronic"].iter().map(|id|json!({"variable_id":id,"reference_period":row["reference_period"],"definition_version":"synthetic-v1","stratum_id":"all"})).collect();
        let covariates: Vec<_> = selectors
            .iter()
            .enumerate()
            .map(|(index, selector)| {
                let mut value = selector.clone();
                for key in ["area_type", "area_code", "geography_version"] {
                    value[key] = row[key].clone();
                }
                for key in ["value", "numerator"] {
                    value[key] = json!([20, 30][index]);
                }
                value["denominator"] = json!(40);
                value["unit"] = json!("persons");
                for key in ["value_status", "numerator_status", "denominator_status"] {
                    value[key] = json!("observed");
                }
                value
            })
            .collect();
        bundle["tables"]["covariate"] = json!({"rows":covariates});
        let settings = json!({"vulnerability_covariates":selectors});
        let result = vulnerability_context(&row, &bundle, &settings).unwrap();
        assert_eq!(result["union_lower"], json!(30.0));
        assert_eq!(result["union_upper"], json!(40.0));
        bundle["tables"]["covariate"]["rows"][0]["unit"] = json!("percent");
        assert!(vulnerability_context(&row, &bundle, &settings).is_err());
    }
    #[test]
    fn loss_requires_previously_available_service() {
        assert_eq!(new_loss(Some(false), Some(false)), Some(false));
        assert_eq!(new_loss(None, Some(false)), None);
        assert_eq!(new_loss(Some(true), Some(false)), Some(true));
        assert_eq!(new_loss(None, Some(true)), Some(false));
    }
    #[test]
    fn joint_unknown_does_not_become_two_added_risks() {
        assert_eq!(and(Some(true), None), None);
        assert_eq!(and(Some(false), None), Some(false));
    }
    #[test]
    fn missing_aggregate_measure_stays_unknown() {
        let rows = [json!({"p":40}), json!({"p":null})];
        assert_eq!(
            complete_sum(&rows.iter().collect::<Vec<_>>(), "p").unwrap(),
            None
        );
    }
    #[test]
    fn portable_row_has_no_point_or_topology_fields() {
        let row = json!({"geometry":"secret-wkb","origin_ids":["private-origin"],"upstream_asset_id":"private-link","scenario_id":"x"});
        let safe = safe_row(&row, json!({"origin_count":1}));
        assert!(
            safe.get("geometry").is_none()
                && safe.get("origin_ids").is_none()
                && safe.get("upstream_asset_id").is_none()
        );
    }
    #[test]
    fn aggregate_exposure_keeps_geometry_and_assessed_state_distinct() {
        let settings = json!({"origin_ids":["private-x","private-y","private-z"],"exposure_assets":[],"hazard_refs":[{}],"hazard_time_rule":"overlap_window"});
        let objects: Vec<_> = [
            ("private-x", true, Some(true), 1),
            ("private-y", true, Some(false), 1),
            ("private-z", false, None, 0),
        ]
        .into_iter()
        .map(|(id, geometry, state, hits)| {
            json!({"asset":{"asset_type":"care_origin","asset_id":id,"asset_version":null},"geometry_available":geometry,"exposure_state":state,"intersecting_feature_count":hits})
        })
        .collect();
        let evidence = json!({"hazard_failure_inferred":false,"hazard_time_rule":"overlap_window","objects":objects});
        let summary = exposure_support(&evidence, &settings).unwrap();
        assert_eq!(
            summary["by_asset_type"]["care_origin"],
            json!({"object_count":3,"geometric_intersection_count":2,"no_geometric_intersection_count":0,"unknown_geometry_count":1,"exposure_positive_count":1,"exposure_negative_count":1,"exposure_unknown_count":1})
        );
        assert!(!summary.to_string().contains("private-"));
        let mut duplicate = evidence.clone();
        duplicate["objects"]
            .as_array_mut()
            .unwrap()
            .push(evidence["objects"][0].clone());
        assert!(exposure_support(&duplicate, &settings).is_err());
        let mut missing = evidence;
        missing["objects"].as_array_mut().unwrap().pop();
        assert!(exposure_support(&missing, &settings).is_err());
    }
    #[test]
    fn map_text_is_escaped() {
        assert_eq!(escaped("<script>\"&"), "&lt;script&gt;&quot;&amp;");
    }
    #[test]
    fn markdown_status_labels_are_humanized_before_escaping() {
        let mut row = json!({"scenario_id":"example_with_underscores"});
        for prefix in [
            "exposed_population",
            "mobile_loss",
            "ground_route_loss",
            "joint_isolation",
            "conditional_person_hours",
            "vulnerability_union",
        ] {
            row[format!("{prefix}_lower_status")] = json!("not_applicable");
            row[format!("{prefix}_upper_status")] = json!("not_applicable");
        }
        let summary = json!({"report_title":"Literal <svg> [link](target)",
            "protocol":{"protocol_id":"protocol_with_underscores","sha256":"abc"},
            "scenarios":[{"scenario_id":"example_with_underscores", "per_area":[row],
                "asset_exposure_support":{"by_asset_type":{}},"hazard_source_support":{}}],
            "source_admission_summaries":[], "source_licence_report":{"sources":[]}});
        let result = markdown(&summary).unwrap();
        assert!(result.contains("| not applicable |"));
        assert!(!result.contains("not\\ applicable"));
        assert!(result.contains("example\\_with\\_underscores"));
        assert!(!result.contains("`protocol\\_with\\_underscores`"));
        assert!(!result.contains("<svg>"));
    }
}
