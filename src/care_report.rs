//! Local aggregate care-access reports with source conditions and explicit support.
use crate::{
    connectivity_report::{cell, clean_text, csv_cell, source_licence_report},
    contracts,
    runtime::{
        Context, executable_sha256, sha256_bytes, sha256_file, sql_ident, sql_literal, sql_type,
    },
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt::Write as _,
    fs,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    title: String,
    research_question: String,
    population: String,
    period: String,
    #[serde(default)]
    export_geometry: bool,
    #[serde(default = "local_use")]
    use_scope: String,
    output_licence_url: Option<String>,
}
fn local_use() -> String {
    "local_review".into()
}

fn selected(value: &Value, fields: &[&str]) -> Value {
    Value::Object(
        fields
            .iter()
            .map(|field| ((*field).into(), value[*field].clone()))
            .collect(),
    )
}

const AREA: &[&str] = &["area_type", "area_code", "geography_version"];
const CONTROLS: &[&str] = &[
    "area_type",
    "area_code",
    "geography_version",
    "population_concept",
    "reference_period",
    "population_basis",
    "service_type",
    "facility_scope",
    "as_of_date",
    "coverage_definition",
    "coverage_source_release_id",
    "coverage_scope",
    "coverage_regime",
    "route_profile_hash",
    "graph_version",
    "route_scenario_id",
    "origin_method",
];
const POPULATIONS: &[&str] = &[
    "total_population",
    "finite_route_evaluable_population",
    "joint_evaluable_population",
    "joint_flagged_population",
    "travel_only_population",
    "coverage_only_population",
    "neither_population",
    "unknown_population",
    "unreachable_population",
    "unknown_route_population",
    "unknown_coverage_population",
    "travel_concern_population",
    "coverage_concern_population",
];

/// Compare thresholds only inside a verified producing-input identity. Identical
/// thresholds are coalesced only when their complete population measures agree.
fn comparisons(rows: &[Value], runs: &[Value]) -> Result<Value> {
    let runs: BTreeMap<_, _> = runs
        .iter()
        .map(|r| (r["run_id"].as_str().unwrap(), r))
        .collect();
    let mut groups: BTreeMap<String, BTreeMap<u64, Vec<&Value>>> = BTreeMap::new();
    let mut unqualified = 0;
    for row in rows {
        let run = runs
            .get(row["run_id"].as_str().unwrap())
            .context("care producing manifest is missing")?;
        if run["qualified_method"] != true || !run["comparison_identity"].is_string() {
            unqualified += 1;
            continue;
        }
        let key = json!([run["comparison_identity"], selected(row, CONTROLS)]).to_string();
        groups
            .entry(key)
            .or_default()
            .entry(
                row["threshold_s"]
                    .as_u64()
                    .context("care threshold is missing")?,
            )
            .or_default()
            .push(row);
    }
    let mut checks = Vec::new();
    for thresholds in groups.values() {
        for same in thresholds.values() {
            for row in same.iter().skip(1) {
                ensure!(
                    selected(row, POPULATIONS) == selected(same[0], POPULATIONS)
                        && row["population_status"] == same[0]["population_status"],
                    "identical care inputs and threshold produced conflicting population measures"
                );
            }
        }
        let representatives: Vec<_> = thresholds
            .iter()
            .map(|(threshold, group)| (*threshold, group[0], group.len()))
            .collect();
        for pair in representatives.windows(2) {
            let (lower_threshold, lower, lower_count) = pair[0];
            let (higher_threshold, higher, higher_count) = pair[1];
            let mut check = json!({"area":selected(lower, AREA),"lower_access_id":lower["access_id"],"higher_access_id":higher["access_id"],
                "lower_run_id":lower["run_id"],"higher_run_id":higher["run_id"],"lower_threshold_s":lower_threshold,"higher_threshold_s":higher_threshold,
                "lower_equivalent_rows":lower_count,"higher_equivalent_rows":higher_count,
                "lower_threshold_joint_flagged_population":lower["joint_flagged_population"],
                "higher_threshold_joint_flagged_population":higher["joint_flagged_population"],"unknown_population":lower["unknown_population"],
                "comparison_basis":"same producing-input comparison_identity and exact reporting-area/scientific controls; matched method protocols"});
            if !matches!(
                lower["population_status"].as_str(),
                Some("observed" | "estimated")
            ) || !matches!(
                higher["population_status"].as_str(),
                Some("observed" | "estimated")
            ) || lower["joint_flagged_population"].is_null()
                || higher["joint_flagged_population"].is_null()
            {
                check["status"] = json!("unavailable_population");
                checks.push(check);
                continue;
            }
            let tolerance = 1e-9 * lower["total_population"].as_f64().unwrap().max(1.0);
            for field in [
                "total_population",
                "finite_route_evaluable_population",
                "joint_evaluable_population",
                "unknown_population",
                "unreachable_population",
                "unknown_route_population",
                "unknown_coverage_population",
                "coverage_concern_population",
                "unknown_population_origins",
            ] {
                let a = lower[field]
                    .as_f64()
                    .context("threshold comparison measure missing")?;
                let b = higher[field]
                    .as_f64()
                    .context("threshold comparison measure missing")?;
                ensure!(
                    (a - b).abs() <= tolerance,
                    "threshold-only comparison changed {field}"
                );
            }
            ensure!(
                lower["joint_flagged_population"].as_f64().unwrap() + tolerance
                    >= higher["joint_flagged_population"].as_f64().unwrap(),
                "care threshold monotonicity failed: lower threshold has fewer joint flags"
            );
            check["status"] = json!("passed");
            checks.push(check);
        }
    }
    let status = if checks.is_empty() {
        "unavailable_no_qualified_threshold_pairs"
    } else if checks.iter().any(|r| r["status"] != "passed") {
        "unavailable_population"
    } else {
        "passed"
    };
    Ok(
        json!({"status":status,"checks":checks,"unqualified_rows":unqualified,
        "scope":"Only otherwise identical scenarios are threshold comparisons. Other settings are separate model sensitivities, never monotonicity evidence."}),
    )
}

fn context_entry(entry: &Value, table: &str, area: &Value) -> Result<Value> {
    let properties = contracts::schema()["$defs"][table]["properties"]
        .as_object()
        .context("context table schema missing")?;
    let mut rows = Vec::new();
    for row in entry["rows"].as_array().into_iter().flatten() {
        ensure!(
            selected(row, AREA) == *area,
            "native context does not match its declared reporting-area grain"
        );
        let projected: Map<String, Value> = properties
            .keys()
            .filter(|name| name.as_str() != "geometry")
            .map(|name| (name.clone(), row[name].clone()))
            .collect();
        rows.push(Value::Object(projected));
    }
    rows.sort_by_cached_key(Value::to_string);
    Ok(
        json!({"status":entry["status"],"selector":entry["selector"],"requested_reference_period":entry["requested_reference_period"],"rows":rows}),
    )
}

fn group_summaries(diagnostics: &Value) -> Result<Vec<Value>> {
    let mut output = Vec::new();
    for group in diagnostics["groups"].as_array().into_iter().flatten() {
        let area = selected(group, AREA);
        let context = &group["context"];
        let covariates = context["covariates"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|entry| context_entry(entry, "covariate", &area))
            .collect::<Result<Vec<_>>>()?;
        let classifications = context["classifications"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|entry| context_entry(entry, "classification", &area))
            .collect::<Result<Vec<_>>>()?;
        output.push(json!({"area":area,
            "origin_count":group["origin_count"],"partial_known_population":group["partial_known_population"],
            "partial_known_population_status":group["partial_known_population_status"],"unknown_population_origins":group["unknown_population_origins"],
            "missing_population_statuses":group["missing_population_statuses"],"route_counts":group["route_counts"],"coverage_counts":group["coverage_counts"],
            "context":{"workforce":context_entry(&context["workforce"],"workforce_area",&area)?,
                "service_use":context_entry(&context["service_use"],"service_use_area",&area)?,"covariates":covariates,"classifications":classifications}}));
    }
    output.sort_by_cached_key(Value::to_string);
    Ok(output)
}

fn analysis_run(run: &Value, rows: &[Value]) -> Result<Value> {
    let p = &run["parameters"];
    let d = &p["adapter_diagnostics"];
    let binding = &d["protocol_binding"];
    let actual_access = run["command"] == "dhe run care-access --offline"
        && d["method"] == "predicted_joint_care_access_concern";
    let matched = actual_access && binding["status"] == "matched";
    if matched {
        let settings_sha = sha256_bytes(&serde_json::to_vec(&d["normalized_parameters"])?);
        ensure!(
            binding["settings_sha256"] == settings_sha && d["scenario_hash"] == settings_sha,
            "care protocol settings hash differs from producer scenario"
        );
        ensure!(
            binding["protocol_id"].is_string() && binding["protocol_sha256"].is_string(),
            "matched care protocol lacks identity"
        );
        ensure!(
            p["artifact_files"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|f| f["path"] == "protocol/method.json"
                    && f["sha256"] == binding["protocol_sha256"]),
            "care method protocol is absent from producing artifact closure"
        );
        ensure!(
            rows.iter()
                .all(|row| row["scenario_hash"] == d["scenario_hash"]
                    && row["scenario_id"] == binding["scenario_id"]),
            "care result scenario differs from its bound method protocol"
        );
    }
    let settings = selected(
        &d["normalized_parameters"],
        &[
            "scenario_id",
            "graph_version",
            "profile_hash",
            "route_scenario_id",
            "facility_versions",
            "service_type",
            "facility_scope",
            "as_of_date",
            "origin_method",
            "population_basis",
            "population_concept",
            "reference_period",
            "threshold_s",
            "coverage_definition",
            "max_snap_distance_m",
            "opening_hours_policy",
            "freshness_max_days",
            "coverage_selection",
            "target_area_type",
            "target_geography_version",
            "crosswalk_weight_basis",
            "crosswalk_reference_period",
            "context",
        ],
    );
    Ok(
        json!({"run_id":run["run_id"],"code_commit":run["code_commit"],"command":run["command"],
        "executable_sha256":p["executable_sha256"],"build_source_dirty":p["build_source_dirty"],"contract_versions":run["contract_versions"],
        "runtime_inventory_sha256":p["runtime_inventory_sha256"],"dependency_bundle_sha256":p["dependency_bundle_sha256"],
        "qualified_method":matched,"method_status":if matched{"matched_method_protocol"}else{"local_unqualified_method_protocol_unavailable"},
        "protocol_binding":selected(binding,&["status","protocol_id","protocol_sha256","scenario_id","settings_sha256","artifact_path"]),
        "comparison_identity":d["comparison_identity"],"scientific_settings":settings,
        "facility_selection":selected(&d["facility_selection"],&["requested_count","eligible_count","excluded_counts","eligible_versions","national_service_completeness","validity_interval"]),
        "origins":selected(&d["origins"],&["count","run_id","partial_known_population","unknown_population_origins","population_mass_status"]),
        "route_summary":selected(&d["route_summary"],&["origin_counts","candidate_route_problem_counts","incompatible_route_rows_ignored","selected_exact_routes","no_eligible_facilities","closure_sets"]),
        "coverage_summary":selected(&d["coverage_summary"],&["selection","coverage_scope","coverage_regime","qualified_features","origin_counts","predicate","outside_maps_is_no_coverage"]),
        "allocation":selected(&d["allocation"],&["target_area_type","target_geography_version","weight_basis","reference_period","input_known_population","allocated_known_population","uncovered_known_population","unknown_population_origins","unallocated_origins"]),
        "groups":group_summaries(d)?,"limitations":d["limitations"]}),
    )
}

fn context_markdown(markdown: &mut String, run: &Value) -> Result<()> {
    for group in run["groups"].as_array().unwrap() {
        writeln!(
            markdown,
            "- **{}** (producing run {}): {} origins; known mass **{}**, status **{}**; missing-population origins **{}**. Route counts `{}`; coverage counts `{}`.",
            cell(&group["area"]),
            cell(&run["run_id"]),
            cell(&group["origin_count"]),
            cell(&group["partial_known_population"]),
            cell(&group["partial_known_population_status"]),
            cell(&group["unknown_population_origins"]),
            cell(&group["route_counts"]),
            cell(&group["coverage_counts"])
        )?;
        for kind in ["workforce", "service_use", "covariates", "classifications"] {
            let context = &group["context"][kind];
            let entries = if context.is_array() {
                context.as_array().unwrap().iter().collect::<Vec<_>>()
            } else {
                vec![context]
            };
            if entries.is_empty() {
                writeln!(markdown, "  - {}: not requested.", kind)?;
            }
            for entry in entries {
                writeln!(
                    markdown,
                    "  - {}: **{}**; requested period {}; selector {}.",
                    kind,
                    cell(&entry["status"]),
                    cell(&entry["requested_reference_period"]),
                    cell(&entry["selector"])
                )?;
                for row in entry["rows"].as_array().unwrap() {
                    match kind {
                        "workforce" => writeln!(
                            markdown,
                            "    - {} {} ({}), period {}; {} / {} / {}: headcount **{} ({})**, FTE **{} ({})**; FTE definition {}; native support {}.",
                            cell(&row["area_type"]),
                            cell(&row["area_code"]),
                            cell(&row["geography_version"]),
                            cell(&row["reference_period"]),
                            cell(&row["profession"]),
                            cell(&row["role"]),
                            cell(&row["employment_basis"]),
                            cell(&row["headcount"]),
                            cell(&row["headcount_status"]),
                            cell(&row["fte"]),
                            cell(&row["fte_status"]),
                            cell(&row["fte_definition"]),
                            cell(&row["native_support"])
                        )?,
                        "service_use" => writeln!(
                            markdown,
                            "    - {} {} ({}), period {}; modality {}, item group {}, definition {}, basis {}: services **{} ({})**, patients **{} ({})**, denominator **{} ({})**.",
                            cell(&row["area_type"]),
                            cell(&row["area_code"]),
                            cell(&row["geography_version"]),
                            cell(&row["reference_period"]),
                            cell(&row["modality"]),
                            cell(&row["item_group"]),
                            cell(&row["item_definition_version"]),
                            cell(&row["residence_or_provider_basis"]),
                            cell(&row["services"]),
                            cell(&row["services_status"]),
                            cell(&row["patients"]),
                            cell(&row["patients_status"]),
                            cell(&row["denominator"]),
                            cell(&row["denominator_status"])
                        )?,
                        _ => writeln!(markdown, "    - Native context row: `{}`.", cell(row))?,
                    }
                }
            }
        }
    }
    Ok(())
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.assets.is_empty(),
        "care reports consume verified analysis dependencies, not new sources"
    );
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    for (name, value) in [
        ("title", &p.title),
        ("research_question", &p.research_question),
        ("population", &p.population),
        ("period", &p.period),
    ] {
        ensure!(
            !value.trim().is_empty() && value.len() <= 2000,
            "care report requires bounded nonempty {name}"
        );
    }
    let mut rows = contracts::rows(&ctx.bundle, "care_access").to_vec();
    ensure!(
        !rows.is_empty() && rows.len() <= 100_000,
        "care report requires 1..100000 aggregate care_access rows"
    );
    rows.sort_by_key(|row| row["access_id"].as_str().unwrap().to_owned());
    let source_run_ids: BTreeSet<_> = rows.iter().map(|r| r["run_id"].as_str().unwrap()).collect();
    let all_runs = contracts::rows(&ctx.bundle, "run_manifest");
    let mut analysis_runs = Vec::new();
    for id in &source_run_ids {
        let producer = all_runs
            .iter()
            .find(|r| r["run_id"].as_str() == Some(*id))
            .context("care producing manifest is missing")?;
        let produced: Vec<_> = rows
            .iter()
            .filter(|r| r["run_id"] == *id)
            .cloned()
            .collect();
        analysis_runs.push(analysis_run(producer, &produced)?);
    }
    let comparison = comparisons(&rows, &analysis_runs)?;
    let selected_versions: BTreeSet<String> = analysis_runs
        .iter()
        .flat_map(|run| {
            run["scientific_settings"]["facility_versions"]
                .as_array()
                .into_iter()
                .flatten()
        })
        .map(|facility| json!([facility["facility_id"], facility["facility_version"]]).to_string())
        .collect();
    let mut facility_details: Vec<_> = contracts::rows(&ctx.bundle, "facility")
        .iter()
        .filter(|facility| {
            selected_versions.contains(
                &json!([facility["facility_id"], facility["facility_version"]]).to_string(),
            )
        })
        .map(|facility| {
            selected(
                facility,
                &[
                    "source_release_id",
                    "run_id",
                    "facility_id",
                    "facility_version",
                    "service_type",
                    "capability_code",
                    "capability_status",
                    "telehealth_modality",
                    "opening_hours",
                    "hours_status",
                    "operational_status",
                    "verification_date",
                    "valid_from",
                    "valid_to",
                    "location_accuracy_m",
                    "location_accuracy_m_status",
                ],
            )
        })
        .collect();
    facility_details.sort_by_cached_key(Value::to_string);
    let sources: Vec<_> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|r| {
            r["receipt_status"] == "verified_asset" && r["analysis_eligibility"] == "eligible"
        })
        .cloned()
        .collect();
    let licence_report = source_licence_report(
        &sources,
        &p.use_scope,
        p.export_geometry,
        p.output_licence_url.as_deref(),
    )?;
    let mut source_vintages: Vec<_> = sources
        .iter()
        .map(|s| {
            selected(
                s,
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
    source_vintages.sort_by_cached_key(|s| s["source_release_id"].to_string());
    let mut lineage_runs: Vec<_> = all_runs.iter().map(|r|json!({"run_id":r["run_id"],"command":r["command"],"code_commit":r["code_commit"],"contract_versions":r["contract_versions"],
        "executable_sha256":r["parameters"]["executable_sha256"],"build_source_dirty":r["parameters"]["build_source_dirty"],"runtime_inventory_sha256":r["parameters"]["runtime_inventory_sha256"],
        "dependency_bundle_sha256":r["parameters"]["dependency_bundle_sha256"]})).collect();
    lineage_runs.sort_by_cached_key(|r| r["run_id"].to_string());
    let mut facility_admissions: Vec<_> = all_runs.iter().filter(|r|r["parameters"]["adapter_diagnostics"]["facility_scope"]=="selected_hospital_reporting_units_only").map(|r|{
        json!({"run_id":r["run_id"],"diagnostics":selected(&r["parameters"]["adapter_diagnostics"],&["source_record_count","selected_record_count","admitted_facility_count",
            "unlocated_selected_count","selected_closed_count","selected_private_count","unselected_record_count","source_closed_count","source_null_coordinate_pair_count",
            "facility_scope","location_method","raw_coordinate_admission","clinical_readiness"])})
    }).collect();
    facility_admissions.sort_by_cached_key(Value::to_string);
    let directory = ctx.output.join("report");
    fs::create_dir(&directory)?;
    // Closed aggregate-row schema only. No origin IDs, point/route geometries,
    // raw facility coordinates, admissions or patient records enter this CSV.
    let fields: Vec<_> = contracts::schema()["$defs"]["care_access"]["properties"]
        .as_object()
        .unwrap()
        .keys()
        .filter(|name| name.as_str() != "geometry")
        .cloned()
        .collect();
    let mut csv = csv::WriterBuilder::new()
        .terminator(csv::Terminator::Any(b'\n'))
        .quote_style(csv::QuoteStyle::Always)
        .from_path(directory.join("care-access.csv"))?;
    csv.write_record(&fields)?;
    for row in &rows {
        csv.write_record(fields.iter().map(|field| csv_cell(&row[field])))?;
    }
    csv.flush()?;

    let mut markdown = format!(
        "# {}\n\n## Question and scope\n\n{}\n\n**Population:** {}\n\n**Period:** {}\n\n",
        clean_text(&p.title),
        clean_text(&p.research_question),
        clean_text(&p.population),
        clean_text(&p.period)
    );
    markdown.push_str("This report describes **predicted joint care-access concern**, combining modelled car travel with a declared predicted-coverage concern. The admitted hospital selection is bounded: it does not establish complete GP, pharmacy or primary-care access. Clinical capability, appointment availability, capacity and readiness are not inferred. A facility marked `not_marked_closed` is a source snapshot, not independently verified open service. Unknown hours, verification dates and capabilities remain unknown. Synthetic service scenarios are identified in the CSV.\n\n");
    markdown.push_str("## Population partition\n\nThe six categories are disjoint: **joint + travel only + coverage only + neither + unknown + unreachable = total**. Travel concern means duration strictly greater than the declared threshold; equality does not exceed it. Known unreachable access is separate from unknown routes and is never assigned zero or infinite duration. A missing candidate route or no eligible facility leaves the minimum unknown.\n\n");
    markdown.push_str("All denominators refer to the admitted, selected origin support and declared allocation. A reporting-area polygon does not establish complete population enumeration.\n\n");
    markdown.push_str("| Area and vintage | Scenario | Threshold seconds | Joint | Travel only | Coverage only | Neither | Unknown | Unreachable | Total | Population status |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|\n");
    for row in rows.iter().take(200) {
        writeln!(
            markdown,
            "| {} {} ({}) | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |",
            cell(&row["area_type"]),
            cell(&row["area_code"]),
            cell(&row["geography_version"]),
            cell(&row["scenario_id"]),
            cell(&row["threshold_s"]),
            cell(&row["joint_flagged_population"]),
            cell(&row["travel_only_population"]),
            cell(&row["coverage_only_population"]),
            cell(&row["neither_population"]),
            cell(&row["unknown_population"]),
            cell(&row["unreachable_population"]),
            cell(&row["total_population"]),
            cell(&row["population_status"])
        )?;
    }
    if rows.len() > 200 {
        writeln!(
            markdown,
            "\nShowing 200 of {} rows; the CSV contains all rows.",
            rows.len()
        )?;
    }
    markdown.push_str("\n## Denominators and diagnostic marginals\n\nFinite-route evaluation can include people whose coverage is unknown. Joint evaluation requires a finite known minimum route and an explicit compatible coverage tier. The joint fraction of evaluable population and fraction of total population answer different questions. Joint/total describes flagged known support, not prevalence among unknown support. A zero joint numerator with zero jointly evaluable population is absence of evaluable evidence, not evidence that no resident has a concern. Zero denominators produce unavailable (`not_applicable`) fractions. If any origin population is unavailable, all aggregate populations and fractions are unavailable; diagnostic known mass is labelled partial. Unknown-route and unknown-coverage marginals can overlap and must not be added. Travel and coverage concern marginals are separate from the disjoint partition.\n\n");
    markdown.push_str("| Area / scenario | Finite-route denominator | Joint denominator | Total denominator | Joint / evaluable (status) | Joint / total (status) | Unknown route | Unknown coverage | Travel concern | Coverage concern | Missing-population origins |\n|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|\n");
    for row in rows.iter().take(200) {
        writeln!(
            markdown,
            "| {} {} / {} | {} | {} | {} | {} ({}) | {} ({}) | {} | {} | {} | {} | {} |",
            cell(&row["area_type"]),
            cell(&row["area_code"]),
            cell(&row["scenario_id"]),
            cell(&row["finite_route_evaluable_population"]),
            cell(&row["joint_evaluable_population"]),
            cell(&row["total_population"]),
            cell(&row["joint_fraction_evaluable"]),
            cell(&row["joint_fraction_evaluable_status"]),
            cell(&row["joint_fraction_total"]),
            cell(&row["joint_fraction_total_status"]),
            cell(&row["unknown_route_population"]),
            cell(&row["unknown_coverage_population"]),
            cell(&row["travel_concern_population"]),
            cell(&row["coverage_concern_population"]),
            cell(&row["unknown_population_origins"])
        )?;
    }
    markdown.push_str("\n## Method protocol, facilities and scenario comparison\n\nA matched protocol establishes a byte-bound declared method and exact scenario settings. It does not independently establish prospective preregistration or clinical validity. A missing binding is labelled **local unqualified**; no qualified method or monotonicity claim is made for it.\n\n");
    for run in &analysis_runs {
        writeln!(
            markdown,
            "- **Producing run {}:** {}. Protocol `{}`. Scientific settings `{}`. Facility selection `{}`. Route summary `{}`. Coverage summary `{}`. Population allocation `{}`.",
            cell(&run["run_id"]),
            if run["qualified_method"] == true {
                "matched method protocol"
            } else {
                "local unqualified: matched method protocol unavailable"
            },
            cell(&run["protocol_binding"]),
            cell(&run["scientific_settings"]),
            cell(&run["facility_selection"]),
            cell(&run["route_summary"]),
            cell(&run["coverage_summary"]),
            cell(&run["allocation"])
        )?;
    }
    markdown.push_str("\n### Selected facility source attributes\n\nThese source attributes do not establish appointment availability, verified operational readiness or a usable entrance. The admitted location can be a derived point within hospital grounds; unknown positional accuracy remains unknown. Dates and status values are reported as supplied.\n\n");
    if facility_details.is_empty() {
        markdown.push_str("Selected facility attributes are unavailable for this input; no completeness or readiness claim is made.\n\n");
    }
    for facility in &facility_details {
        writeln!(
            markdown,
            "- **{} / {}:** type {}; operational status {}; capability {} ({}); hours {} ({}); telehealth modality {}; verification date {}; validity {} to {}; positional accuracy **{} m ({})**; source {}.",
            cell(&facility["facility_id"]),
            cell(&facility["facility_version"]),
            cell(&facility["service_type"]),
            cell(&facility["operational_status"]),
            cell(&facility["capability_code"]),
            cell(&facility["capability_status"]),
            cell(&facility["opening_hours"]),
            cell(&facility["hours_status"]),
            cell(&facility["telehealth_modality"]),
            cell(&facility["verification_date"]),
            cell(&facility["valid_from"]),
            cell(&facility["valid_to"]),
            cell(&facility["location_accuracy_m"]),
            cell(&facility["location_accuracy_m_status"]),
            cell(&facility["source_release_id"])
        )?;
    }
    writeln!(
        markdown,
        "\n**Threshold comparison status:** {}. Only identical input identity and otherwise identical scientific settings support these checks. A changed origin method, graph/profile, service selection, hours/freshness rule, coverage definition or crosswalk is a separate model sensitivity.\n",
        cell(&comparison["status"])
    )?;
    for check in comparison["checks"].as_array().unwrap() {
        writeln!(
            markdown,
            "- {}: {} s versus {} s; joint flags **{} ≥ {}**; unknown population **{}**; status **{}**.",
            cell(&check["area"]),
            cell(&check["lower_threshold_s"]),
            cell(&check["higher_threshold_s"]),
            cell(&check["lower_threshold_joint_flagged_population"]),
            cell(&check["higher_threshold_joint_flagged_population"]),
            cell(&check["unknown_population"]),
            cell(&check["status"])
        )?;
    }
    markdown.push_str("\n## Native context and source completeness\n\nWorkforce and service-use context retains its exact native area and time grain. Headcount is distinct from FTE; services are distinct from patients; telephone and video remain separate. Suppressed values remain unavailable with their suppression status. Coarse contextual rates are not disaggregated to origins or interpreted as individual outcomes, unmet need or inferred patient flows.\n\n");
    if analysis_runs
        .iter()
        .all(|r| r["groups"].as_array().unwrap().is_empty())
    {
        markdown.push_str("Producing-run group context is unavailable for these inputs.\n\n");
    }
    for run in &analysis_runs {
        context_markdown(&mut markdown, run)?;
    }
    for admission in &facility_admissions {
        writeln!(
            markdown,
            "\nHospital admission counts and limits (run {}): `{}`. Unlocated, closed and unselected source units stay in the local admission audit and are not evidence of current accessible services.",
            cell(&admission["run_id"]),
            cell(&admission["diagnostics"])
        )?;
    }
    markdown.push_str("\n## Uncertainty, incompleteness and model sensitivity\n\n**Observed-data uncertainty:** facility verification, capability, opening hours and population measure statuses are retained. No sampling interval, clinical readiness or patient-level outcome is inferred from these aggregates.\n\n**Source incompleteness:** the selected hospitals are not a complete service network; missing workforce or utilisation data remains unavailable. Legacy, absent or conflicting predicted-coverage polygons remain unknown. Unknown coverage is not no coverage, and predicted ordinary mobile coverage does not establish actual emergency-call reachability.\n\n**Model sensitivity:** travel profile, graph vintage, closures, snapping, representative population points, facility selection/freshness/hours, strict 30/60-minute thresholds and coverage definitions affect this screening. Crosswalk weights allocate population mass only, with uncovered mass disclosed. These are separate assumptions, not uncertainty intervals.\n\n");
    markdown.push_str("## Source vintages, rights and provenance\n\nAll contributing admitted sources and terms remain in the parent audit closure. The portable manifest contains exact source hashes, terms hashes, actual source periods and producing code/runtime identities; retrieval dates do not certify operational or clinical verification. Conditional source rights still apply to numeric CSV.\n\n");
    for source in &source_vintages {
        writeln!(
            markdown,
            "- **{}:** publisher {}; release {}; reference period {} ({}; precision {}); observed {} to {}; published {}; retrieved {}; native geography {}; native resolution {}. Source SHA256 `{}`; terms SHA256 `{}`.",
            cell(&source["source_release_id"]),
            cell(&source["publisher"]),
            cell(&source["release_label"]),
            cell(&source["reference_period"]),
            cell(&source["period_type"]),
            cell(&source["date_precision"]),
            cell(&source["observed_start"]),
            cell(&source["observed_end"]),
            cell(&source["published_at"]),
            cell(&source["retrieved_at"]),
            cell(&source["native_geography"]),
            cell(&source["native_resolution"]),
            cell(&source["sha256"]),
            cell(&source["terms_sha256"])
        )?;
    }
    for source in licence_report["sources"].as_array().unwrap() {
        writeln!(
            markdown,
            "- **{}:** {} — {}; attribution: {}; analysis {}; redistribution {}; limitations {}.",
            cell(&source["source_release_id"]),
            cell(&source["licence_name"]),
            cell(&source["licence_url"]),
            cell(&source["attribution"]),
            cell(&source["reuse_status"]),
            cell(&source["redistribution_status"]),
            cell(&source["limitations"])
        )?;
    }
    writeln!(
        markdown,
        "\n**Report rights decision:** {}. Declared use: {}. Output licence: {}. Geometry included: {}. No publication was performed. Only `report/` is the portable report; the parent bundle remains a local audit artifact. Origin IDs, representative point coordinates, route geometries and raw facility admissions are excluded.\n",
        cell(&licence_report["decision"]),
        clean_text(&p.use_scope),
        cell(&json!(p.output_licence_url)),
        p.export_geometry
    )?;
    fs::write(directory.join("report.md"), markdown)?;
    fs::write(
        directory.join("source-licences.json"),
        serde_json::to_vec_pretty(&licence_report)?,
    )?;
    if p.export_geometry {
        let temporary = ctx.output.join("care-report-export.rows.json");
        fs::write(&temporary, serde_json::to_vec(&rows)?)?;
        let properties = contracts::schema()["$defs"]["care_access"]["properties"]
            .as_object()
            .unwrap();
        let columns = properties
            .iter()
            .map(|(name, s)| format!("{}:{}", sql_literal(name), sql_literal(&sql_type(s))))
            .collect::<Vec<_>>()
            .join(",");
        let projection = properties
            .keys()
            .map(|name| {
                if name == "geometry" {
                    "from_hex(geometry) AS geometry".into()
                } else {
                    sql_ident(name)
                }
            })
            .collect::<Vec<String>>()
            .join(",");
        let output = directory.join("care-access.parquet");
        let geo = contracts::geo("care_access").context("care geometry metadata missing")?;
        ctx.execute(&format!("COPY (SELECT {projection} FROM read_json({},format='array',columns={{{columns}}}) ORDER BY access_id) TO {} (FORMAT PARQUET,COMPRESSION ZSTD,KV_METADATA {{geo:{}}});",
            sql_literal(&temporary.to_string_lossy()),sql_literal(&output.to_string_lossy()),sql_literal(&geo.to_string())))?;
        let count = ctx.query(&format!(
            "SELECT count(*) AS n FROM read_parquet({});",
            sql_literal(&output.to_string_lossy())
        ))?;
        ensure!(
            count[0]["n"].as_u64() == Some(rows.len() as u64),
            "care geometry export row count changed"
        );
        fs::remove_file(temporary)?;
    }
    let mut files = Vec::new();
    for name in [
        "report.md",
        "care-access.csv",
        "source-licences.json",
        "care-access.parquet",
    ] {
        let path = directory.join(name);
        if path.exists() {
            files.push(json!({"path":name,"sha256":sha256_file(&path)?}));
        }
    }
    let manifest = json!({"schema_version":"track02-portable-report-1","report_run_id":ctx.run_id,"row_count":rows.len(),"files":files,
        "executable_sha256":executable_sha256()?,"code_commit":env!("DHE_BUILD_COMMIT"),"build_source_dirty":env!("DHE_BUILD_SOURCE_DIRTY")=="true",
        "source_run_ids":source_run_ids,"analysis_runs":analysis_runs,"lineage_runs":lineage_runs,"source_vintages":source_vintages,
        "source_licence_report":licence_report,"facility_admission_summaries":facility_admissions,"selected_facility_attributes":facility_details,"threshold_comparison":comparison,
        "geometry_included":p.export_geometry,"canonical_crs":"EPSG:7844 XY","network_mode":"offline",
        "qualified_method_scope":"Matched method protocol only; not proof of prospective preregistration or clinical validity.",
        "excluded_fields":["origin_id","representative_origin_geometry","route_geometry","raw_facility_coordinates","raw_admission_records","patient_identifiers"],
        "csv_text_policy":"All fields quoted; formula-like or leading-control text is prefixed with an apostrophe. Canonical values are unchanged. Spreadsheet editing/re-saving is outside this qualification."});
    fs::write(
        directory.join("manifest.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    let n = rows.len();
    ctx.write_table("care_access", rows)?;
    Ok(
        json!({"report_directory":"report","rows":n,"geometry_included":p.export_geometry,"portable_manifest":"report/manifest.json",
        "source_licence_decision":manifest["source_licence_report"]["decision"],"threshold_comparison_status":manifest["threshold_comparison"]["status"],
        "row_provenance":"preserved producing access run; report performs no new access estimation"}),
    )
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_context_retains_suppression_and_rejects_false_area_precision() {
        let bundle: Value =
            serde_json::from_str(include_str!("../fixtures/care/minimal.json")).unwrap();
        let mut workforce = bundle["tables"]["workforce_area"]["rows"][0].clone();
        workforce["patient_id"] = json!("must-not-export");
        workforce["geometry"] = json!("must-not-export");
        let area = selected(&workforce, AREA);
        let entry = json!({"status":"available","rows":[workforce]});
        let output = context_entry(&entry, "workforce_area", &area).unwrap();
        assert_eq!(output["rows"][0]["fte"], Value::Null);
        assert_eq!(output["rows"][0]["fte_status"], "suppressed");
        assert!(output["rows"][0].get("patient_id").is_none());
        assert!(output["rows"][0].get("geometry").is_none());
        assert!(
            context_entry(
                &entry,
                "workforce_area",
                &json!({"area_type":"MB","area_code":"00123","geography_version":"ASGS2021"})
            )
            .is_err()
        );
    }

    #[test]
    fn matched_protocol_claim_requires_actual_access_producer_and_hashed_artifact() {
        let settings = json!({});
        let hash = sha256_bytes(&serde_json::to_vec(&settings).unwrap());
        let mut producer = json!({"run_id":"producer","command":"dhe run canonical-table --offline",
            "parameters":{"adapter_diagnostics":{"method":"predicted_joint_care_access_concern",
                "normalized_parameters":settings,"scenario_hash":hash,"protocol_binding":{"status":"matched",
                    "protocol_id":"declared","protocol_sha256":"absent","settings_sha256":hash}}}});
        assert_eq!(
            analysis_run(&producer, &[]).unwrap()["qualified_method"],
            false
        );
        producer["command"] = json!("dhe run care-access --offline");
        assert!(analysis_run(&producer, &[]).is_err());
    }

    fn row(run: &str, threshold: u64, flagged: f64) -> Value {
        json!({"access_id":run,"run_id":run,"area_type":"MB","area_code":"00123","geography_version":"ASGS2021",
            "population_concept":"usual_residence","reference_period":"2026Q1","population_basis":"source_count",
            "population_status":"estimated","threshold_s":threshold,"joint_flagged_population":flagged,
            "total_population":120.0,"finite_route_evaluable_population":90.0,"joint_evaluable_population":90.0,
            "unknown_population":30.0,"unreachable_population":0.0,"unknown_route_population":30.0,
            "unknown_coverage_population":30.0,"coverage_concern_population":50.0,"unknown_population_origins":0,
            "service_type":"hospital","facility_scope":"synthetic_services","as_of_date":"2026-12-15",
            "coverage_definition":"basic_or_none","coverage_source_release_id":null,"coverage_scope":"synthetic",
            "coverage_regime":"acma_2026","route_profile_hash":"profile","graph_version":"graph",
            "route_scenario_id":"baseline","origin_method":"point_on_surface"})
    }
    fn run(id: &str, identity: &str) -> Value {
        json!({"run_id":id,"comparison_identity":identity,"qualified_method":true,
            "protocol_binding":{"status":"matched","protocol_sha256":"protocol"}})
    }
    #[test]
    fn known_30_and_60_minute_oracle_has_monotonic_flags_and_fixed_unknown_mass() {
        let result = comparisons(
            &[row("r30", 1800, 50.0), row("r60", 3600, 20.0)],
            &[run("r30", "same"), run("r60", "same")],
        )
        .unwrap();
        assert_eq!(result["checks"][0]["status"], "passed");
        assert_eq!(
            result["checks"][0]["lower_threshold_joint_flagged_population"],
            50.0
        );
        assert_eq!(
            result["checks"][0]["higher_threshold_joint_flagged_population"],
            20.0
        );
        assert_eq!(result["checks"][0]["unknown_population"], 30.0);
    }
    #[test]
    fn otherwise_identical_reversed_flags_fail_instead_of_publishing_plausible_report() {
        assert!(
            comparisons(
                &[row("r30", 1800, 20.0), row("r60", 3600, 50.0)],
                &[run("r30", "same"), run("r60", "same")]
            )
            .is_err()
        );
    }
    #[test]
    fn changed_dependencies_or_profile_are_not_threshold_only_comparisons() {
        let result = comparisons(
            &[row("r30", 1800, 20.0), row("r60", 3600, 50.0)],
            &[run("r30", "first"), run("r60", "other")],
        )
        .unwrap();
        assert!(result["checks"].as_array().unwrap().is_empty());
        let mut changed = row("r60", 3600, 50.0);
        changed["route_profile_hash"] = json!("different");
        let result = comparisons(
            &[row("r30", 1800, 20.0), changed],
            &[run("r30", "same"), run("r60", "same")],
        )
        .unwrap();
        assert!(result["checks"].as_array().unwrap().is_empty());
    }
    #[test]
    fn unknown_population_and_absent_protocol_cannot_claim_qualified_pass() {
        let mut unknown = row("r30", 1800, 50.0);
        unknown["joint_flagged_population"] = Value::Null;
        unknown["population_status"] = json!("unknown");
        let result = comparisons(
            &[unknown, row("r60", 3600, 20.0)],
            &[run("r30", "same"), run("r60", "same")],
        )
        .unwrap();
        assert_eq!(result["checks"][0]["status"], "unavailable_population");
        let mut unbound = run("r30", "same");
        unbound["qualified_method"] = json!(false);
        let result = comparisons(
            &[row("r30", 1800, 50.0), row("r60", 3600, 20.0)],
            &[unbound, run("r60", "same")],
        )
        .unwrap();
        assert!(result["checks"].as_array().unwrap().is_empty());
    }
    #[test]
    fn changing_unknown_or_unreachable_mass_is_not_a_monotonic_success() {
        let mut changed = row("r60", 3600, 20.0);
        changed["unknown_population"] = json!(31.0);
        assert!(
            comparisons(
                &[row("r30", 1800, 50.0), changed],
                &[run("r30", "same"), run("r60", "same")]
            )
            .is_err()
        );
    }
}
