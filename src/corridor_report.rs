//! Local aggregate reporting for exact, protocol-bound corridor producers.
use crate::temporal;
use crate::{
    connectivity_report::{cell, clean_text, csv_cell, source_licence_report},
    contracts,
    runtime::{Context, executable_sha256, sha256_bytes, sha256_file},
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

const SCIENTIFIC_STATE: &str =
    "descriptive_fixture_and_bounded_source_qualified_pending_external_scientific_review";
const ENGINE: &str = "native_duckdb_spatial_with_shared_routing";
const AREA: &[&str] = &["area_type", "area_code", "geography_version"];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    analysis_run_ids: Vec<String>,
    baseline_scenario_id: String,
    report_title: String,
}

// Context already verifies the complete dependency and its artifact tree.
// Deserialize only the report's tables on this second read, preserving every
// chosen row and its exact producer membership without another full graph.
#[derive(Default, Deserialize)]
struct ReportRows {
    rows: Vec<Value>,
}

#[derive(Deserialize)]
struct ReportTables {
    corridor_risk: ReportRows,
    #[serde(default)]
    crash_event: ReportRows,
    #[serde(default)]
    corridor_area_allocation: ReportRows,
    #[serde(default)]
    classification: ReportRows,
    #[serde(default)]
    population: ReportRows,
}

#[derive(Deserialize)]
struct ReportBundle {
    tables: ReportTables,
}

fn projected_bundle(path: &Path) -> Result<Value> {
    let ReportBundle { tables } = serde_json::from_reader(BufReader::new(fs::File::open(path)?))?;
    let mut selected = Map::new();
    for (name, table) in [
        ("corridor_risk", tables.corridor_risk),
        ("crash_event", tables.crash_event),
        ("corridor_area_allocation", tables.corridor_area_allocation),
        ("classification", tables.classification),
        ("population", tables.population),
    ] {
        let mut object = Map::new();
        object.insert("rows".into(), Value::Array(table.rows));
        selected.insert(name.to_owned(), Value::Object(object));
    }
    let mut root = Map::new();
    root.insert("tables".into(), Value::Object(selected));
    Ok(Value::Object(root))
}

fn selected(row: &Value, fields: &[&str]) -> Value {
    Value::Object(
        fields
            .iter()
            .map(|key| ((*key).to_owned(), row[*key].clone()))
            .collect(),
    )
}

fn text<'a>(value: &'a Value, field: &str) -> Result<&'a str> {
    value[field]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("corridor report requires {field}"))
}

fn finite(value: &Value) -> Result<f64> {
    value
        .as_f64()
        .filter(|n| n.is_finite())
        .context("corridor report requires a finite measure")
}

fn complete_count(rows: &[&Value], field: &str) -> Result<Option<u64>> {
    let mut sum = 0_u64;
    for row in rows {
        let Some(value) = row[field].as_u64() else {
            ensure!(
                row[field].is_null(),
                "corridor count is not an unsigned integer"
            );
            return Ok(None);
        };
        sum = sum
            .checked_add(value)
            .context("corridor aggregate count overflow")?;
    }
    Ok(Some(sum))
}

fn complete_number(rows: &[&Value], field: &str) -> Result<Option<f64>> {
    let mut sum = 0.0;
    for row in rows {
        if row[field].is_null() {
            return Ok(None);
        }
        sum += finite(&row[field])?;
    }
    ensure!(sum.is_finite(), "corridor aggregate measure overflow");
    Ok(Some(sum))
}

fn length_where(rows: &[&Value], predicate: impl Fn(&Value) -> bool) -> Result<f64> {
    let mut sum = 0.0;
    for row in rows.iter().filter(|r| predicate(r)) {
        sum += finite(&row["length_m"])?;
    }
    ensure!(sum.is_finite(), "corridor length overflow");
    Ok(sum)
}

/// Independent reporting arithmetic; counts never pass through floating point.
fn aggregate(rows: &[&Value]) -> Result<Value> {
    let count = |key: &str| -> Result<Value> {
        Ok(
            json!({"value":complete_count(rows,key)?,"unknown_segments":rows.iter().filter(|r|r[key].is_null()).count()}),
        )
    };
    let covered =
        complete_number(rows, "covered_length_m")?.context("unknown coverage partition")?;
    let uncovered =
        complete_number(rows, "uncovered_length_m")?.context("unknown coverage partition")?;
    let unknown =
        complete_number(rows, "unknown_length_m")?.context("unknown coverage partition")?;
    let crash_count = complete_count(rows, "crash_count")?;
    let total_casualties = complete_count(rows, "total_casualties")?;
    let exposure = complete_number(rows, "traffic_vehicle_km")?;
    let denominator = exposure.filter(|n| *n > 0.0);
    Ok(json!({
        "segment_count":rows.len(),"length_m":length_where(rows, |_|true)?,
        "covered_length_m":covered,"uncovered_length_m":uncovered,"unknown_length_m":unknown,
        "no_coverage_lower_length_m":uncovered,"no_coverage_upper_length_m":uncovered+unknown,
        "no_coverage_over_30min_length_m":length_where(rows, |r|r["reception_state"]=="predicted_no_host_coverage"&&r["over_30min"]==true)?,
        "no_coverage_over_60min_length_m":length_where(rows, |r|r["reception_state"]=="predicted_no_host_coverage"&&r["over_60min"]==true)?,
        "unreachable_length_m":length_where(rows, |r|r["route_status"]=="unreachable")?,
        "unknown_route_length_m":length_where(rows, |r|r["route_status"]=="unknown")?,
        "crash_count":crash_count,"fatal_crash_count":complete_count(rows,"fatal_crash_count")?,
        "fatalities":count("fatalities")?,"hospitalised_casualties":count("hospitalised_casualties")?,"total_casualties":count("total_casualties")?,
        "traffic_vehicle_km":exposure,"traffic_unknown_segments":rows.iter().filter(|r|r["traffic_vehicle_km"].is_null()).count(),
        "crash_rate_per_million_vehicle_km":denominator.zip(crash_count).map(|(d,c)|c as f64/d*1_000_000.0),
        "casualty_rate_per_million_vehicle_km":denominator.zip(total_casualties).map(|(d,c)|c as f64/d*1_000_000.0)
    }))
}

fn same_measure(actual: &Value, expected: &Value, tolerance: f64) -> bool {
    if let Some(expected) = expected.as_object() {
        return expected
            .iter()
            .all(|(key, value)| same_measure(&actual[key], value, tolerance));
    }
    if let Some(expected) = expected.as_u64() {
        return actual.as_u64() == Some(expected);
    }
    if let Some(expected) = expected.as_f64() {
        return actual.as_f64().is_some_and(|actual| {
            actual.is_finite() && (actual - expected).abs() <= tolerance.max(expected.abs() * 1e-12)
        });
    }
    actual == expected
}

fn verify_summary(expected: &Value, diagnostics: &Value, tolerance: f64) -> Result<()> {
    for (key, value) in expected.as_object().unwrap() {
        let allowed = if key.ends_with("length_m") || key == "length_m" {
            tolerance
        } else {
            1e-9
        };
        ensure!(
            same_measure(&diagnostics["summary"][key], value, allowed),
            "corridor producer summary contradicts canonical {key}"
        );
    }
    Ok(())
}

fn artifact(directory: &Path, run: &Value, name: &str) -> Result<Value> {
    let record = run["parameters"]["artifact_files"]
        .as_array()
        .context("producing artifact inventory missing")?
        .iter()
        .find(|r| r["path"] == name)
        .with_context(|| format!("producing corridor artifact is absent: {name}"))?;
    let path = directory.join(name);
    ensure!(
        sha256_file(&path)? == record["sha256"],
        "producing corridor artifact hash mismatch: {name}"
    );
    contracts::read_json(&path)
}

fn increment(counts: &mut BTreeMap<String, u64>, key: &str) -> Result<()> {
    let value = counts.entry(key.to_owned()).or_default();
    *value = value.checked_add(1).context("report counter overflow")?;
    Ok(())
}

fn match_summary(
    evidence: &Value,
    diagnostics: &Value,
    cohort: &[Value],
    rows: &[&Value],
) -> Result<Value> {
    let evidence = evidence
        .as_array()
        .context("crash match evidence must be an array")?;
    let mut counts = BTreeMap::new();
    let mut reasons = BTreeMap::new();
    let mut identities = BTreeSet::new();
    for record in evidence {
        let status = text(record, "status")?;
        ensure!(
            ["matched", "unmatched", "ambiguous", "excluded"].contains(&status),
            "unknown crash-match state in qualified producer"
        );
        ensure!(
            identities.insert(text(record, "crash_key")?),
            "duplicate crash-match evidence identity"
        );
        increment(&mut counts, status)?;
        if status == "excluded" {
            let reason = text(record, "reason")?;
            ensure!(
                [
                    "severity_outside_protocol",
                    "location_not_admitted",
                    "unknown_event_interval",
                    "source_interval_not_fully_within_window",
                    "beyond_source_reporting_cutoff",
                    "provisional_revision_not_admitted"
                ]
                .contains(&reason),
                "unqualified crash exclusion reason"
            );
            increment(&mut reasons, reason)?;
        }
    }
    ensure!(
        evidence.len() == cohort.len(),
        "crash match evidence omits input records"
    );
    let cohort_ids: BTreeSet<_> = cohort
        .iter()
        .map(|r| json!([r["source_release_id"], r["source_crash_id"]]).to_string())
        .collect();
    ensure!(
        identities
            .iter()
            .map(|s| (*s).to_owned())
            .collect::<BTreeSet<_>>()
            == cohort_ids,
        "crash match evidence identities differ from the admitted cohort"
    );
    let number = |name: &str| counts.get(name).copied().unwrap_or(0);
    ensure!(
        complete_count(rows, "crash_count")? == Some(number("matched")),
        "matched crash total differs from canonical corridor counts"
    );
    let expected = json!({"input_crash_records":cohort.len(),"unmatched_crash_count":number("unmatched")+number("ambiguous"),
        "outside_match_tolerance_crash_count":number("unmatched"),"ambiguous_crash_count":number("ambiguous"),"excluded_crash_count":number("excluded")});
    verify_summary(&expected, diagnostics, 0.0)?;
    Ok(
        json!({"input_crash_records":cohort.len(),"matched_crash_count":number("matched"),
        "unmatched_crash_count":number("unmatched")+number("ambiguous"),"outside_match_tolerance_crash_count":number("unmatched"),
        "ambiguous_crash_count":number("ambiguous"),"excluded_crash_count":number("excluded"),"exclusion_reasons":reasons,
        "unmatched_includes_ambiguous":true,"unmatched_excludes_ineligible":true}),
    )
}

fn crash_access_summary(evidence: &Value, matching: &Value) -> Result<Value> {
    let entries = evidence
        .as_array()
        .context("crash-access evidence must be an array")?;
    ensure!(
        Some(entries.len() as u64) == matching["matched_crash_count"].as_u64(),
        "crash-origin access support differs from matched crashes"
    );
    let mut counts = BTreeMap::new();
    let mut over30 = 0_u64;
    let mut over60 = 0_u64;
    let mut minimum: Option<f64> = None;
    let mut maximum: Option<f64> = None;
    for row in entries {
        let status = text(row, "route_status")?;
        ensure!(
            ["reachable", "unreachable", "unknown"].contains(&status),
            "invalid crash-origin route state"
        );
        increment(&mut counts, status)?;
        if status == "reachable" {
            let duration = finite(&row["duration_s"])?;
            ensure!(duration >= 0.0, "negative crash-origin duration");
            over30 += u64::from(duration > 1800.0);
            over60 += u64::from(duration > 3600.0);
            minimum = Some(minimum.map_or(duration, |n| n.min(duration)));
            maximum = Some(maximum.map_or(duration, |n| n.max(duration)));
        } else {
            ensure!(
                row["duration_s"].is_null(),
                "nonfinite crash-origin route has a duration"
            );
        }
    }
    Ok(
        json!({"support":"Actual matched crash origins, separate from road-midpoint samples; aggregate only.",
        "total_matched_crashes":entries.len(),"reachable_crashes":counts.get("reachable").copied().unwrap_or(0),
        "unreachable_crashes":counts.get("unreachable").copied().unwrap_or(0),"unknown_route_crashes":counts.get("unknown").copied().unwrap_or(0),
        "finite_over_30min_crashes":over30,"finite_over_60min_crashes":over60,"minimum_finite_duration_s":minimum,"maximum_finite_duration_s":maximum,
        "ambulance_or_clinical_response_time_verified":false}),
    )
}

fn source_time_support(cohort: &[Value]) -> Value {
    let unique = |field: &str| cohort.iter().map(|r| r[field].clone()).collect::<Vec<_>>();
    let mut result = Map::new();
    for field in [
        "period_type",
        "date_precision",
        "time_basis",
        "source_timezone",
        "revision_status",
        "fatalities_reporting_cutoff",
        "hospitalised_reporting_cutoff",
        "fatalities_completeness",
        "hospitalised_completeness",
    ] {
        let mut values = unique(field);
        values.sort_by_key(Value::to_string);
        values.dedup();
        result.insert(field.to_owned(), json!(values));
    }
    result.insert(
        "unknown_time_records".into(),
        json!(
            cohort
                .iter()
                .filter(|r| r["time_status"] == "unknown")
                .count()
        ),
    );
    result.insert(
        "unknown_coordinate_accuracy_records".into(),
        json!(
            cohort
                .iter()
                .filter(|r| r["coordinate_accuracy_m"].is_null())
                .count()
        ),
    );
    result.insert("interpretation".into(),json!("Calendar support is not an incident day or instant; reporting-window eligibility is separate from finality."));
    Value::Object(result)
}

fn safe_settings(settings: &Value) -> Value {
    let mut output = selected(
        settings,
        &[
            "scenario_id",
            "metric_definition_version",
            "crash_window_id",
            "window_start",
            "window_end",
            "required_host_ids",
            "required_service_type",
            "required_technologies",
            "coverage_release_set_id",
            "coverage_reference_date",
            "coverage_regime",
            "capability_scenario_date",
            "required_capability_code",
            "facility_versions",
            "sampling_spacing_m",
            "length_tolerance_m",
            "crash_match_tolerance_m",
            "crash_ambiguity_margin_m",
            "matching_crs",
            "context_radius_m",
            "allowed_severity_classes",
            "allow_provisional",
            "temporal_alignment",
            "route",
        ],
    );
    output["coverage_feature_selection_count"] = json!(
        settings["coverage_inputs"]
            .as_array()
            .map(Vec::len)
            .unwrap_or(0)
    );
    output["facility_versions"] = json!(
        settings["facility_versions"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|r| selected(r, &["facility_id", "facility_version"]))
            .collect::<Vec<_>>()
    );
    output["road_selection"] = json!({"method":if settings["road_selection"]["edge_ids"].is_array(){"explicit_inventory_edges"}else{"highway_classes"},
        "explicit_edge_count":settings["road_selection"]["edge_ids"].as_array().map(Vec::len),"highway_classes":settings["road_selection"]["highway_classes"]});
    output
}

fn road_strata(rows: &[&Value], parents: &Value) -> Result<Value> {
    let parents = parents
        .as_array()
        .context("road parent evidence must be an array")?;
    let classes: BTreeMap<_, _> = parents
        .iter()
        .map(|r| {
            (
                r["parent_edge_id"].as_str().unwrap_or(""),
                r["road_class"].as_str().unwrap_or("unknown"),
            )
        })
        .collect();
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    for row in rows {
        groups
            .entry(
                classes
                    .get(text(row, "parent_edge_id")?)
                    .context("corridor parent evidence absent")?
                    .to_string(),
            )
            .or_default()
            .push(*row);
    }
    groups
        .into_iter()
        .map(|(class, rows)| Ok(json!({"road_class":class,"summary":aggregate(&rows)?})))
        .collect::<Result<Vec<_>>>()
        .map(|v| json!(v))
}

fn network_support(rows: &[&Value]) -> Result<Value> {
    let fields = [
        "available_host_lower",
        "available_host_upper",
        "documented_ran_group_count",
        "independence_status",
    ];
    let mut groups: BTreeMap<String, (Value, f64)> = BTreeMap::new();
    for row in rows {
        let support = selected(row, &fields);
        let key = support.to_string();
        groups.entry(key).or_insert((support, 0.0)).1 += finite(&row["length_m"])?;
    }
    Ok(json!(
        groups
            .into_values()
            .map(|(support, length)| json!({"support":support,"length_m":length}))
            .collect::<Vec<_>>()
    ))
}

fn measure_status_counts(rows: &[&Value]) -> Result<Value> {
    let mut output = Map::new();
    for field in [
        "crash_count",
        "fatal_crash_count",
        "fatalities",
        "hospitalised_casualties",
        "total_casualties",
        "traffic_vehicle_km",
        "documented_ran_group_count",
    ] {
        let mut counts = BTreeMap::new();
        for row in rows {
            increment(&mut counts, text(row, &format!("{field}_status"))?)?;
        }
        output.insert(field.to_owned(), json!(counts));
    }
    Ok(Value::Object(output))
}

fn area_context(bundle: &Value, rows: &[&Value]) -> Result<Value> {
    let risks: BTreeMap<_, _> = rows
        .iter()
        .map(|r| (r["corridor_id"].as_str().unwrap(), r))
        .collect();
    let mut groups: BTreeMap<String, (Value, f64)> = BTreeMap::new();
    let mut geographies = BTreeSet::new();
    let mut assigned: BTreeMap<(String, String, String), f64> = BTreeMap::new();
    for allocation in contracts::rows(bundle, "corridor_area_allocation") {
        let Some(risk) = risks.get(text(allocation, "corridor_id")?) else {
            continue;
        };
        let area = selected(allocation, AREA);
        let key = area.to_string();
        let group = groups.entry(key).or_insert((area, 0.0));
        group.1 += finite(&allocation["overlap_length_m"])?;
        let kind = text(allocation, "area_type")?.to_owned();
        let version = text(allocation, "geography_version")?.to_owned();
        geographies.insert((kind.clone(), version.clone()));
        *assigned
            .entry((text(risk, "corridor_id")?.to_owned(), kind, version))
            .or_default() += finite(&allocation["overlap_length_m"])?;
    }
    let mut contexts = Vec::new();
    for (_, (area, length)) in groups {
        let exact = |row: &&Value| selected(row, AREA) == area;
        let mut classification: Vec<_> = contracts::rows(bundle, "classification")
            .iter()
            .filter(exact)
            .cloned()
            .collect();
        let mut population: Vec<_> = contracts::rows(bundle, "population")
            .iter()
            .filter(exact)
            .cloned()
            .collect();
        classification.sort_by_key(Value::to_string);
        population.sort_by_key(Value::to_string);
        contexts.push(json!({"area":area,"allocated_road_length_m":length,"native_classification_context":classification,"native_population_context":population,
            "interpretation":"Exact-area native context only; population is not traffic exposure and is not allocated to crashes."}));
    }
    let mut residuals = Vec::new();
    for (kind, version) in geographies {
        let mut length = 0.0;
        for row in rows {
            length += (finite(&row["length_m"])?
                - assigned
                    .get(&(
                        text(row, "corridor_id")?.to_owned(),
                        kind.clone(),
                        version.clone(),
                    ))
                    .copied()
                    .unwrap_or(0.0))
            .max(0.0);
        }
        residuals.push(json!({"area_type":kind,"geography_version":version,"unallocated_road_length_m":length}));
    }
    Ok(
        json!({"areas":contexts,"unallocated_length_by_geography":residuals,"no_area_context_status":if contexts.is_empty(){"unavailable"}else{"available_at_listed_native_grain"},
        "borrowed_finer_or_neighbouring_classification":false}),
    )
}

fn infrastructure_summary(context: &Value) -> Result<Value> {
    let mut distinct: BTreeMap<(String, String), &Value> = BTreeMap::new();
    for entry in context["infrastructure_context"]
        .as_array()
        .into_iter()
        .flatten()
    {
        let table = text(entry, "table")?;
        ensure!(
            ["intervention", "radio_site"].contains(&table),
            "unexpected corridor infrastructure table"
        );
        let source = &entry["source_record"];
        let key = if table == "intervention" {
            json!([source["source_release_id"], source["intervention_id"]])
        } else {
            json!([source["source_release_id"], source["site_id"]])
        };
        distinct.insert((table.to_owned(), key.to_string()), source);
    }
    let mut programs = BTreeMap::new();
    let mut sites = BTreeMap::new();
    for ((table, _), source) in distinct {
        let field = if table == "intervention" {
            "status"
        } else {
            "site_status"
        };
        let status = source[field].as_str().unwrap_or("unknown");
        increment(
            if table == "intervention" {
                &mut programs
            } else {
                &mut sites
            },
            status,
        )?;
    }
    Ok(
        json!({"context_radius_m":context["context_radius_m"],"distinct_programme_records_by_source_status":programs,"distinct_licensed_sites_by_source_status":sites,
        "ambiguous_allocation_groups":context["ambiguous_allocations"].as_array().map(Vec::len).unwrap_or(0),
        "interpretation":"Nearby programme/licensed-site context only. Funded, planned, operational and unknown states stay separate; neither active serving-cell coverage nor infrastructure independence is established."}),
    )
}

fn changes(baseline: &Value, scenario: &Value) -> Vec<String> {
    let keys: BTreeSet<_> = baseline
        .as_object()
        .unwrap()
        .keys()
        .chain(scenario.as_object().unwrap().keys())
        .filter(|k| k.as_str() != "scenario_id")
        .collect();
    keys.into_iter()
        .filter(|key| baseline[*key] != scenario[*key])
        .cloned()
        .collect()
}

fn safe_source_vintages(sources: &[Value]) -> Value {
    let mut values: Vec<_> = sources
        .iter()
        .map(|row| {
            selected(
                row,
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
    values.sort_by_key(|r| r["source_release_id"].to_string());
    json!(values)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        ctx.job.assets.len() == 1 && ctx.job.assets[0].role == "protocol",
        "corridor report requires exactly one protocol asset"
    );
    ensure!(
        !p.report_title.trim().is_empty() && p.report_title.len() <= 2000,
        "corridor report title must be bounded and nonempty"
    );
    ensure!(
        !p.baseline_scenario_id.trim().is_empty()
            && !p.analysis_run_ids.is_empty()
            && p.analysis_run_ids.len() <= 100,
        "corridor report requires selected analyses and a baseline"
    );
    let requested: BTreeSet<_> = p.analysis_run_ids.iter().cloned().collect();
    ensure!(
        requested.len() == p.analysis_run_ids.len(),
        "duplicate selected corridor analysis run"
    );
    let protocol_asset = ctx.asset("protocol")?;
    let protocol = contracts::read_json(&protocol_asset.path)?;
    let protocol_hash = sha256_file(&protocol_asset.path)?;
    ensure!(
        protocol_asset.receipt["sha256"] == protocol_hash,
        "corridor protocol bytes differ from receipt"
    );
    let protocol_id = text(&protocol, "protocol_id")?;
    temporal::Instant::parse(text(&protocol, "created_at")?)?;
    let scenarios = protocol["scenarios"]
        .as_array()
        .context("corridor protocol has no scenarios")?;
    let mut declared = BTreeMap::new();
    for scenario in scenarios {
        ensure!(
            declared
                .insert(text(scenario, "scenario_id")?.to_owned(), scenario)
                .is_none(),
            "duplicate corridor protocol scenario"
        );
    }
    let all_runs = contracts::rows(&ctx.bundle, "run_manifest");
    let mut reports = Vec::new();
    let mut scientific_settings = BTreeMap::new();
    let mut seen_scenarios = BTreeSet::new();
    for run_id in &requested {
        let producer = all_runs
            .iter()
            .find(|r| r["run_id"] == *run_id)
            .context("selected corridor producing run is absent")?;
        ensure!(
            producer["command"] == "dhe run corridor-analyse --offline",
            "corridor report requires an exact corridor-analyse producer"
        );
        let mut admitted = None;
        for dependency in &ctx.job.dependencies {
            let directory = dependency
                .path
                .parent()
                .context("corridor dependency has no directory")?;
            let path = directory.join("manifest.json");
            if !path.exists() {
                continue;
            }
            let manifest = contracts::read_json(&path)?;
            if manifest["run_id"] == *run_id {
                ensure!(
                    manifest == *producer,
                    "corridor dependency manifest differs from selected producer"
                );
                ensure!(
                    admitted.is_none(),
                    "duplicate direct dependency for selected corridor producer"
                );
                admitted = Some((
                    directory.to_path_buf(),
                    projected_bundle(&dependency.path)?,
                    dependency.sha256.clone(),
                ));
            }
        }
        let (directory, bundle, bundle_hash) = admitted
            .context("corridor report requires a direct verified producing analysis dependency")?;
        let parameters = &producer["parameters"];
        let diagnostics = &parameters["adapter_diagnostics"];
        ensure!(
            diagnostics["engine"] == ENGINE
                && diagnostics["scientific_review_state"] == SCIENTIFIC_STATE,
            "unqualified corridor analysis diagnostic identity"
        );
        ensure!(
            diagnostics["protocol_sha256"] == protocol_hash
                && diagnostics["protocol_id"] == protocol_id,
            "corridor producer protocol hash or identity mismatch"
        );
        ensure!(
            producer["inputs"]
                .as_array()
                .context("producer input receipts missing")?
                .iter()
                .any(|i| i["sha256"] == protocol_hash),
            "protocol is outside producer input closure"
        );
        let scenario_id = text(diagnostics, "scenario_id")?;
        let scenario = declared
            .get(scenario_id)
            .context("produced scenario is absent from frozen protocol")?;
        let settings = scenario["settings"]
            .as_object()
            .context("protocol settings must be an object")?;
        ensure!(
            !settings.is_empty() && scenario["settings"]["scenario_id"] == scenario_id,
            "protocol scenario identity is inconsistent"
        );
        let original = artifact(&directory, producer, "job.original.json")?;
        ensure!(
            original["operation"] == "corridor-analyse"
                && original["parameters"] == scenario["settings"],
            "original producing job differs from the exact frozen protocol"
        );
        ensure!(
            original["assets"]
                .as_array()
                .context("original corridor assets missing")?
                .iter()
                .any(|a| a["role"] == "protocol" && a["receipt"]["sha256"] == protocol_hash),
            "original producer did not use the selected protocol asset"
        );
        for (field, value) in settings {
            ensure!(
                parameters[field] == *value,
                "producer differs from frozen protocol field {field}"
            );
        }
        ensure!(
            seen_scenarios.insert(scenario_id.to_owned()),
            "multiple selected runs use the same corridor scenario ID"
        );
        let mut rows: Vec<_> = contracts::rows(&bundle, "corridor_risk")
            .iter()
            .filter(|r| r["run_id"] == *run_id)
            .collect();
        ensure!(
            !rows.is_empty() && rows.len() <= 1_000_000,
            "selected corridor producer has no bounded result rows"
        );
        rows.sort_by_key(|r| r["corridor_id"].to_string());
        let mut merged: Vec<_> = contracts::rows(&ctx.bundle, "corridor_risk")
            .iter()
            .filter(|r| r["run_id"] == *run_id)
            .collect();
        merged.sort_by_key(|r| r["corridor_id"].to_string());
        ensure!(
            rows == merged,
            "selected corridor rows differ from their producing dependency"
        );
        ensure!(
            rows.iter().all(|r| r["scenario_id"] == scenario_id
                && r["metric_definition_version"] == parameters["metric_definition_version"]
                && r["graph_version"] == parameters["route"]["graph_version"]
                && r["profile_hash"] == parameters["route"]["profile_hash"]),
            "corridor row identity differs from producer settings"
        );
        let summary = aggregate(&rows)?;
        let tolerance = finite(&parameters["length_tolerance_m"])?;
        verify_summary(&summary, diagnostics, tolerance)?;
        let cohort = contracts::rows(&bundle, "crash_event");
        let matching = match_summary(
            &artifact(&directory, producer, "corridor-match-evidence.json")?,
            diagnostics,
            cohort,
            &rows,
        )?;
        let crash_access = crash_access_summary(
            &artifact(&directory, producer, "corridor-crash-access.json")?,
            &matching,
        )?;
        let parents = artifact(&directory, producer, "corridor-parent-inputs.json")?;
        let mut support: Vec<_> = parents
            .as_array()
            .context("road parents missing")?
            .iter()
            .map(|r| selected(r, &["geometry", "road_class"]))
            .collect();
        support.sort_by_key(Value::to_string);
        let support_hash = sha256_bytes(&serde_json::to_vec(&support)?);
        let context = artifact(&directory, producer, "corridor-context.json")?;
        let request = artifact(&directory, producer, "corridor-request-evidence.json")?;
        let mut capability: Vec<_> = request["capability_reviews"]
            .as_array()
            .context("qualified capability reviews absent")?
            .iter()
            .map(|r| {
                selected(
                    r,
                    &[
                        "facility_id",
                        "facility_version",
                        "capability",
                        "capability_status",
                        "capability_evidence_id",
                        "source_document_modified_at",
                        "operational_valid_from",
                        "operational_valid_to",
                        "hours_status",
                    ],
                )
            })
            .collect();
        capability.sort_by_key(Value::to_string);
        let mut source_hashes: Vec<_> = producer["inputs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|r| r["sha256"].clone())
            .collect();
        source_hashes.sort_by_key(Value::to_string);
        source_hashes.dedup();
        scientific_settings.insert(scenario_id.to_owned(), scenario["settings"].clone());
        reports.push(json!({"scenario_id":scenario_id,"analysis_run_id":run_id,"source_bundle_sha256":bundle_hash,
            "code_commit":producer["code_commit"],"executable_sha256":parameters["executable_sha256"],"build_source_dirty":parameters["build_source_dirty"],
            "settings_sha256":sha256_bytes(&serde_json::to_vec(&scenario["settings"])?),"settings":safe_settings(&scenario["settings"]),
            "source_asset_sha256":source_hashes,"physical_road_support_sha256":support_hash,"physical_parent_count":parents.as_array().unwrap().len(),
            "summary":summary,"measure_status_counts":measure_status_counts(&rows)?,"crash_matching":matching,"crash_origin_access":crash_access,"source_time_support":source_time_support(cohort),
            "network_service_and_ran_support":network_support(&rows)?,
            "road_class_strata":road_strata(&rows,&parents)?,"area_context":area_context(&bundle,&rows)?,"infrastructure_context":infrastructure_summary(&context)?,
            "capability_receipts":capability,"sampling":selected(&diagnostics["sampling"],&["method","spacing_m","continuous_road_travel_time_verified"]),
            "coverage":selected(&diagnostics["coverage"],&["required_host_ids","required_service_type","required_technologies","reference_date","regime","missing_service_or_polygon_is_no_coverage","host_service_count_proves_independent_infrastructure"]),
            "scientific_review_state":SCIENTIFIC_STATE}));
    }
    reports.sort_by_key(|r| r["scenario_id"].to_string());
    let baseline = reports
        .iter()
        .find(|r| r["scenario_id"] == p.baseline_scenario_id)
        .context("baseline scenario was not selected")?
        .clone();
    let baseline_settings = &scientific_settings[&p.baseline_scenario_id];
    for report in &mut reports {
        let id = text(report, "scenario_id")?.to_owned();
        let same_support =
            report["physical_road_support_sha256"] == baseline["physical_road_support_sha256"];
        let same_inputs = report["source_asset_sha256"] == baseline["source_asset_sha256"];
        let fields = changes(baseline_settings, &scientific_settings[&id]);
        let mut delta = Map::new();
        if same_support {
            for field in [
                "covered_length_m",
                "uncovered_length_m",
                "unknown_length_m",
                "no_coverage_over_30min_length_m",
                "no_coverage_over_60min_length_m",
                "unreachable_length_m",
                "unknown_route_length_m",
            ] {
                delta.insert(
                    field.to_owned(),
                    json!(
                        finite(&report["summary"][field])? - finite(&baseline["summary"][field])?
                    ),
                );
            }
        }
        report["comparison_to_baseline"] = json!({"status":if id==p.baseline_scenario_id{"baseline"}else if same_support{"predeclared_sensitivity_same_physical_road_support"}else{"separate_scenario_different_road_support"},
            "same_source_asset_hashes":same_inputs,"same_physical_road_support":same_support,"changed_setting_fields":fields,"length_delta_m":delta,
            "interpretation":"Descriptive, predeclared model sensitivity only. Different input identities remain explicit; no causal, sampling-uncertainty or otherwise-identical intervention claim."});
    }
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
    let admissions:Vec<_>=all_runs.iter().filter(|r|r["command"]=="dhe run corridor-import --offline").map(|r|json!({"run_id":r["run_id"],"summary":selected(&r["parameters"]["adapter_diagnostics"],&["source_release_id","source_record_count","canonical_record_count","nonspatial_record_count","exclusion_counts","complete_selected_response","source_filters","source_crs","revision_status","time_basis"])})).collect();
    let dependency_projection = ctx
        .dependency_projection()
        .context("corridor report dependency admission receipt is absent")?;
    let summary = json!({"schema_version":"track03-local-aggregate-report-1","report_title":p.report_title,"baseline_scenario_id":p.baseline_scenario_id,
        "scientific_review_state":SCIENTIFIC_STATE,"scope":"Local descriptive research report; no policy, emergency-call reliability, ambulance response or clinical service guarantee.",
        "protocol":{"protocol_id":protocol_id,"sha256":protocol_hash,"created_at":protocol["created_at"],"matched_exact_producing_settings":true,"prospective_preregistration_verified":false,"declared_scenarios":declared.len(),"reported_scenarios":reports.len(),"not_reported_scenario_ids":not_reported},
        "scenarios":reports,"source_admission_summaries":admissions,"source_vintages":safe_source_vintages(&sources),
        "canonical_dependency_admission":dependency_projection,
        "source_licence_report":licences,"publication_performed":false,"geometry_included":false});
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
    fs::write(
        directory.join("sensitivity.csv"),
        sensitivity_csv(&summary)?,
    )?;
    let mut files = Vec::new();
    for name in [
        "report.md",
        "summary.json",
        "sensitivity.csv",
        "source-licences.json",
    ] {
        files.push(json!({"path":name,"sha256":sha256_file(&directory.join(name))?}));
    }
    let manifest = json!({"schema_version":"track03-portable-report-1","report_run_id":ctx.run_id,"files":files,
        "executable_sha256":executable_sha256()?,"code_commit":env!("DHE_BUILD_COMMIT"),"build_source_dirty":env!("DHE_BUILD_SOURCE_DIRTY")=="true",
        "analysis_run_ids":requested,"scenario_count":reports.len(),"baseline_scenario_id":p.baseline_scenario_id,"protocol":summary["protocol"],
        "source_vintages":summary["source_vintages"],"source_licence_report":licences,"scientific_review_state":SCIENTIFIC_STATE,
        "canonical_dependency_admission":dependency_projection,
        "network_mode":"offline","geometry_included":false,"publication_performed":false,
        "scope":"Only report/ is the aggregate deliverable. The parent canonical bundle and diagnostic evidence remain local audit artifacts.",
        "excluded_fields":["source_crash_id","crash_key","matched_crash_refs","source_coordinates","geometry","origin_id","route_origin_id","corridor_id","segment_id","parent_edge_id","raw_record","facility_point"],
        "csv_text_policy":"All fields quoted; formula-like source text stays literal. Canonical JSON values are unchanged."});
    fs::write(
        directory.join("manifest.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    Ok(
        json!({"report_directory":"report","portable_manifest":"report/manifest.json","analysis_count":requested.len(),"geometry_included":false,
        "source_licence_decision":licences["decision"],"scientific_review_state":SCIENTIFIC_STATE,"canonical_rows_reestimated":false,
        "dependency_projection":dependency_projection}),
    )
}

fn markdown(summary: &Value) -> Result<String> {
    let mut out = format!("# {}\n\n", clean_text(text(summary, "report_title")?));
    out.push_str("**Local descriptive research report.** Reported crash burden, modelled carrier reception and modelled ground access are separate evidence. External scientific review is pending; this report does not establish policy effectiveness, successful Triple Zero calls, ambulance response or current clinical readiness.\n\n");
    writeln!(
        out,
        "Frozen protocol: {}; SHA256 {}. Exact producing settings matched. A matched protocol is not proof of prospective preregistration.\n",
        cell(&summary["protocol"]["protocol_id"]),
        cell(&summary["protocol"]["sha256"])
    )?;
    out.push_str("## Scenario sensitivity\n\nAll lengths below are metres. Known uncovered and unknown reception stay separate. The possible no-coverage upper bound adds unknown length; it is a support bound, not a confidence interval. Unreachable length has no finite travel time. The >30/>60 columns count finite road samples with known no-host coverage.\n\n| Scenario | Road length | Known uncovered | Unknown reception | No coverage >30min | No coverage >60min | Unreachable | Unknown route | Matched crashes | Fatal crashes | Deaths | Sent to hospital |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n");
    for scenario in summary["scenarios"].as_array().unwrap() {
        let s = &scenario["summary"];
        writeln!(
            out,
            "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |",
            cell(&scenario["scenario_id"]),
            cell(&s["length_m"]),
            cell(&s["uncovered_length_m"]),
            cell(&s["unknown_length_m"]),
            cell(&s["no_coverage_over_30min_length_m"]),
            cell(&s["no_coverage_over_60min_length_m"]),
            cell(&s["unreachable_length_m"]),
            cell(&s["unknown_route_length_m"]),
            cell(&s["crash_count"]),
            cell(&s["fatal_crash_count"]),
            cell(&s["fatalities"]["value"]),
            cell(&s["hospitalised_casualties"]["value"])
        )?;
    }
    out.push_str("\nUnknown casualty measures are unavailable; zero is printed only for a known zero. A fatal crash and a fatality are different counts. Queensland's hospitalised-casualty field means persons sent to hospital, without verification of admission or a nationally harmonised serious-injury definition.\n\n## Scenario support and exclusions\n\n");
    for scenario in summary["scenarios"].as_array().unwrap() {
        let s = &scenario["summary"];
        let m = &scenario["crash_matching"];
        let p = &scenario["settings"];
        writeln!(
            out,
            "### {}\n\nAnalysis {}; code {}; dirty build: {}.\n",
            cell(&scenario["scenario_id"]),
            cell(&scenario["analysis_run_id"]),
            cell(&scenario["code_commit"]),
            cell(&scenario["build_source_dirty"])
        )?;
        writeln!(
            out,
            "Crash window {} to {} (half-open), coverage reference {}, regime {}, required hosts {}, technologies {} and service {}. Capability scenario date {}. Temporal alignment: {}.\n",
            cell(&p["window_start"]),
            cell(&p["window_end"]),
            cell(&p["coverage_reference_date"]),
            cell(&p["coverage_regime"]),
            cell(&p["required_host_ids"]),
            cell(&p["required_technologies"]),
            cell(&p["required_service_type"]),
            cell(&p["capability_scenario_date"]),
            cell(&p["temporal_alignment"])
        )?;
        writeln!(
            out,
            "Input crash records: {}; matched: {}; unmatched including ambiguous: {}; outside tolerance: {}; ambiguous: {}; excluded as ineligible: {}. Exclusion reasons: {}.\n",
            cell(&m["input_crash_records"]),
            cell(&m["matched_crash_count"]),
            cell(&m["unmatched_crash_count"]),
            cell(&m["outside_match_tolerance_crash_count"]),
            cell(&m["ambiguous_crash_count"]),
            cell(&m["excluded_crash_count"]),
            cell(&m["exclusion_reasons"])
        )?;
        writeln!(
            out,
            "Known/possible no-coverage length: {} / {}m. Traffic exposure: {} vehicle-km; unknown-exposure segments: {}. Crash rate per million vehicle-km: {}; casualty rate: {}. Population and road length are not substitutes for missing traffic exposure.\n",
            cell(&s["no_coverage_lower_length_m"]),
            cell(&s["no_coverage_upper_length_m"]),
            cell(&s["traffic_vehicle_km"]),
            cell(&s["traffic_unknown_segments"]),
            cell(&s["crash_rate_per_million_vehicle_km"]),
            cell(&s["casualty_rate_per_million_vehicle_km"])
        )?;
        writeln!(
            out,
            "Sampling: {} at {}m spacing; continuous road travel time verified: {}. Crash-origin route summaries are computed separately: {} reachable, {} unreachable and {} unknown. Road-midpoint times are not assigned to individual crash origins.\n",
            cell(&scenario["sampling"]["method"]),
            cell(&scenario["sampling"]["spacing_m"]),
            cell(&scenario["sampling"]["continuous_road_travel_time_verified"]),
            cell(&scenario["crash_origin_access"]["reachable_crashes"]),
            cell(&scenario["crash_origin_access"]["unreachable_crashes"]),
            cell(&scenario["crash_origin_access"]["unknown_route_crashes"])
        )?;
        writeln!(
            out,
            "Comparison with baseline: {}; same source hashes: {}; changed setting fields: {}. Different physical support is displayed as a separate scenario. No cross-scenario causal or monotonicity claim is made.\n",
            cell(&scenario["comparison_to_baseline"]["status"]),
            cell(&scenario["comparison_to_baseline"]["same_source_asset_hashes"]),
            cell(&scenario["comparison_to_baseline"]["changed_setting_fields"])
        )?;
        writeln!(
            out,
            "Source time precision and revisions: {}. Calendar envelopes are not occurrence dates; unknown source timezone and coordinate accuracy remain unknown. Reporting cutoffs do not certify finality.\n",
            cell(&scenario["source_time_support"])
        )?;
        writeln!(
            out,
            "Measure status counts: {}. Host-service and documented RAN-group length support: {}. Missing RAN evidence remains unknown; host-service counts are not independent infrastructure counts.\n",
            cell(&scenario["measure_status_counts"]),
            cell(&scenario["network_service_and_ran_support"])
        )?;
        writeln!(
            out,
            "Road-class strata: {}. Native area/classification/population context: {}. Nearby programme/licensed-site context: {}.\n",
            cell(&scenario["road_class_strata"]),
            cell(&scenario["area_context"]),
            cell(&scenario["infrastructure_context"])
        )?;
    }
    out.push_str("## Interpretation and uncertainty\n\nObserved-data incompleteness, reported revisions and unmatched locations are separate from model sensitivity. These bounded inputs do not establish national completeness or sampling confidence intervals. MVNO labels do not add host networks. Multiple hosts, including shared RAN arrangements, do not establish independent power, backhaul or failure modes. Missing carrier or polygon evidence remains unknown.\n\nFacility receipts document capability eligibility at a stated scenario date; entrance, staffing, capacity, current opening, real-time road conditions and emergency readiness remain unverified. RFDS flight, weather, transfer and dispatch capability is not estimated. Native area population and remoteness/MMM context remain at their original geography; no neighbouring or finer classification is borrowed. Source omissions and programme states remain explicit in the JSON report.\n\n## Source receipts and use conditions\n\nThis report is for local review only. It grants no redistribution licence and performs no publication. ODbL, attribution, no-derivatives and other conditional source terms remain in the receipt closure; aggregate outputs do not erase them. Only this report directory is an aggregate deliverable; its parent bundle is a local audit artifact.\n\n| Source | Reference period | Source SHA256 | Terms SHA256 | Licence | Redistribution | Attribution |\n| --- | --- | --- | --- | --- | --- | --- |\n");
    for source in summary["source_licence_report"]["sources"]
        .as_array()
        .unwrap()
    {
        writeln!(
            out,
            "| {} | {} | {} | {} | {} | {} | {} |",
            cell(&source["source_release_id"]),
            cell(&source["reference_period"]),
            cell(&source["source_sha256"]),
            cell(&source["terms_sha256"]),
            cell(&source["licence_url"]),
            cell(&source["redistribution_status"]),
            cell(&source["attribution"])
        )?;
    }
    out.push_str("\nThe complete producer bundles, source and terms receipts, output hashes, and every admitted native geometry were checked before selecting report support. The parent audit bundle retains the graph-qualified roads required by its corridor rows; unused road inventory is omitted unless another semantic dependency requires it. Conflicting identities are still checked across every original road row. The complete immutable producer bundles remain the routing evidence; this report does not provide a complete graph. Per-dependency retained and omitted counts are recorded in summary.json.\n");
    writeln!(
        out,
        "\nSource admission summaries (including candidates excluded before spatial analysis): {}.\n",
        cell(&summary["source_admission_summaries"])
    )?;
    writeln!(
        out,
        "Declared protocol scenarios not included in this report: {}.\n",
        cell(&summary["protocol"]["not_reported_scenario_ids"])
    )?;
    Ok(out)
}

fn sensitivity_csv(summary: &Value) -> Result<String> {
    let fields = [
        "scenario_id",
        "analysis_run_id",
        "length_m",
        "covered_length_m",
        "uncovered_length_m",
        "unknown_length_m",
        "no_coverage_lower_length_m",
        "no_coverage_upper_length_m",
        "no_coverage_over_30min_length_m",
        "no_coverage_over_60min_length_m",
        "unreachable_length_m",
        "unknown_route_length_m",
        "crash_count",
        "fatal_crash_count",
        "fatalities",
        "hospitalised_casualties",
        "total_casualties",
        "traffic_vehicle_km",
        "crash_rate_per_million_vehicle_km",
        "casualty_rate_per_million_vehicle_km",
        "unmatched_crash_count",
        "ambiguous_crash_count",
        "excluded_crash_count",
    ];
    let quoted = |value: &Value| format!("\"{}\"", csv_cell(value).replace('"', "\"\""));
    let mut out = fields
        .iter()
        .map(|s| quoted(&json!(s)))
        .collect::<Vec<_>>()
        .join(",");
    out.push('\n');
    for scenario in summary["scenarios"]
        .as_array()
        .context("report scenarios absent")?
    {
        let values = fields
            .iter()
            .map(|field| {
                let value = if ["scenario_id", "analysis_run_id"].contains(field) {
                    &scenario[*field]
                } else if ["fatalities", "hospitalised_casualties", "total_casualties"]
                    .contains(field)
                {
                    &scenario["summary"][*field]["value"]
                } else if field.ends_with("matched_crash_count")
                    || *field == "ambiguous_crash_count"
                    || *field == "excluded_crash_count"
                {
                    &scenario["crash_matching"][*field]
                } else {
                    &scenario["summary"][*field]
                };
                quoted(value)
            })
            .collect::<Vec<_>>();
        out.push_str(&values.join(","));
        out.push('\n');
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn projected_read_keeps_exact_selected_rows_and_skips_unrelated_tables() {
        let rows = json!([{"marker":"exact-selected-row","count":9_007_199_254_740_993_u64}]);
        let input = json!({"tables":{"corridor_risk":{"rows":rows.clone()},"road_edge":{"rows":[{"geometry":"unrelated-graph-payload"}]}}});
        let file = tempfile::NamedTempFile::new().unwrap();
        fs::write(file.path(), serde_json::to_vec(&input).unwrap()).unwrap();
        let projected = projected_bundle(file.path()).unwrap();
        assert_eq!(projected["tables"]["corridor_risk"]["rows"], rows);
        assert!(projected["tables"].get("road_edge").is_none());
        assert!(!projected.to_string().contains("unrelated-graph-payload"));
        assert!(contracts::rows(&projected, "crash_event").is_empty());
        fs::write(file.path(), b"{\"tables\":{\"road_edge\":{\"rows\":[]}}}").unwrap();
        assert!(projected_bundle(file.path()).is_err());
    }
    fn rows() -> Vec<Value> {
        serde_json::from_str::<Value>(include_str!("../fixtures/corridor/minimal.json")).unwrap()["tables"]["corridor_risk"]["rows"].as_array().unwrap().iter().filter(|r|r["scenario_id"]=="baseline").cloned().collect()
    }
    #[test]
    fn independent_known_length_and_crash_answers() {
        let s = aggregate(&rows().iter().collect::<Vec<_>>()).unwrap();
        assert_eq!(s["length_m"], 10000.0);
        assert_eq!(s["no_coverage_over_30min_length_m"], 3000.0);
        assert_eq!(s["no_coverage_over_60min_length_m"], 0.0);
        assert_eq!(s["unknown_length_m"], 5000.0);
        assert_eq!(s["fatal_crash_count"], 1);
        assert_eq!(s["fatalities"]["value"], 2);
        assert!(s["crash_rate_per_million_vehicle_km"].is_null());
    }
    #[test]
    fn count_above_float_integer_precision_stays_exact() {
        let mut r = rows();
        r[0]["fatalities"] = json!(9_007_199_254_740_993_u64);
        let s = aggregate(&r.iter().collect::<Vec<_>>()).unwrap();
        assert_eq!(
            s["fatalities"]["value"].as_u64(),
            Some(9_007_199_254_740_995)
        );
    }
    #[test]
    fn partial_exposure_does_not_produce_aggregate_rate() {
        let mut r = rows();
        r[0]["traffic_vehicle_km"] = json!(1_000_000);
        assert!(
            aggregate(&r.iter().collect::<Vec<_>>()).unwrap()["crash_rate_per_million_vehicle_km"]
                .is_null()
        );
    }
    #[test]
    fn missing_casualties_are_not_partial_known_totals() {
        let mut r = rows();
        r[1]["fatalities"] = Value::Null;
        let s = aggregate(&r.iter().collect::<Vec<_>>()).unwrap();
        assert!(s["fatalities"]["value"].is_null());
        assert_eq!(s["fatalities"]["unknown_segments"], 1);
    }
    #[test]
    fn contradictory_producing_summary_is_rejected() {
        let s = aggregate(&rows().iter().collect::<Vec<_>>()).unwrap();
        let mut d = json!({"summary":s.clone()});
        d["summary"]["fatalities"]["value"] = json!(1);
        assert!(verify_summary(&s, &d, 0.02).is_err());
    }
    #[test]
    fn support_change_fields_do_not_include_scenario_label() {
        let a = json!({"scenario_id":"baseline","sampling_spacing_m":500.0,"coverage_regime":"unknown"});
        let b = json!({"scenario_id":"changed","sampling_spacing_m":1000.0,"coverage_regime":"unknown"});
        assert_eq!(changes(&a, &b), vec!["sampling_spacing_m"]);
    }
}
