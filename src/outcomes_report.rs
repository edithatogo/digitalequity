//! Passive local reports retaining exact native outcomes and causal feasibility.
use crate::{
    connectivity_report::{cell, clean_text, csv_cell, source_licence_report},
    contracts,
    outcomes_analysis::{Assessment, Design, assess},
    runtime::{Context, FileRef, Job, sha256_file, verify_file, verify_manifest},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt::Write as _,
    fs,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    analysis: FileRef,
    title: String,
    research_question: String,
    population: String,
    use_scope: String,
    output_licence_url: Option<String>,
}
fn html(value: &str) -> String {
    value
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&#39;")
}
fn save_csv(path: &std::path::Path, fields: &[&str], rows: &[Value]) -> Result<()> {
    let mut writer = csv::Writer::from_path(path)?;
    writer.write_record(fields)?;
    for row in rows {
        writer.write_record(fields.iter().map(|field| csv_cell(&row[*field])))?;
    }
    writer.flush()?;
    Ok(())
}
fn near(a: &Value, b: &Value) -> bool {
    match (a.as_f64(), b.as_f64()) {
        (Some(a), Some(b)) => {
            a.is_finite()
                && b.is_finite()
                && (a - b).abs() <= 1e-10_f64.max(1e-10 * a.abs().max(b.abs()))
        }
        (None, None) => a.is_null() && b.is_null(),
        _ => false,
    }
}

fn native_index(row: &Value, field: &str) -> Result<i64> {
    row[field]
        .as_i64()
        .with_context(|| format!("native {field} is not an integer"))
}

fn native_fields(row: &Value, expected: &Value, label: &str) -> Result<()> {
    for (field, value) in expected
        .as_object()
        .context("expected native fields missing")?
    {
        ensure!(row[field] == *value, "native {label} differs at {field}");
    }
    Ok(())
}

fn native_uncertainty(row: &Value, reference: bool, alpha: f64) -> Result<()> {
    let effect = row["estimate"]
        .as_f64()
        .filter(|value| value.is_finite())
        .context("native effect is unavailable")?;
    if reference {
        ensure!(
            effect.abs() <= 1e-12
                && row["estimate_status"] == "normalized_reference"
                && row["inference_status"] == "not_applicable"
                && ["standard_error", "ci_low", "ci_high", "interval_level"]
                    .iter()
                    .all(|field| row[*field].is_null()),
            "native normalized reference must retain zero normalization and no inference"
        );
    } else {
        let number = |field: &str| {
            row[field]
                .as_f64()
                .filter(|value| value.is_finite())
                .with_context(|| format!("native {field} is unavailable"))
        };
        let se = number("standard_error")?;
        let low = number("ci_low")?;
        let high = number("ci_high")?;
        ensure!(
            row["estimate_status"] == "estimated"
                && row["inference_status"] == "available"
                && se > 0.0
                && low <= effect
                && effect <= high
                && near(&row["interval_level"], &json!(1.0 - alpha))
                // Compare half-widths at their own scale. Reconstructing a
                // small midpoint from wide endpoints loses floating precision.
                && near(
                    &json!(effect / 2.0 - low / 2.0),
                    &json!(high / 2.0 - effect / 2.0),
                ),
            "native uncertainty differs from the frozen inference contract"
        );
    }
    Ok(())
}

/// Verify support bookkeeping against the selected panel, without refitting
/// effects or implementing a statistical estimator in the report consumer.
/// Sensitivity fits live inside diagnostics and need the same admission as the
/// baseline result; checking only their outer eligibility leaves their native
/// counts, settings and event composition unchecked.
fn validate_native_result(result: &Value, design: &Design, assessment: &Assessment) -> Result<()> {
    ensure!(
        result["schema_version"] == "outcomes-estimator-1"
            && result["status"] == "ok"
            && result["estimator"]["package"] == "moderndid"
            && result["estimator"]["version"] == "0.4.1"
            && result["estimator"]["method"] == "att_gt_dr_intercept_and_aggte_dynamic",
        "native estimator identity or status is unqualified"
    );
    ensure!(
        result["options"]
            == json!({"control_group":design.control_group,"anticipation":design.anticipation,
                "base_period":"universal","bootstrap_iterations":design.bootstrap_iterations,
                "seed":design.seed,"alpha":design.alpha,"inference":design.inference})
            && result["interval_type"]
                == if design.inference == "multiplier_bootstrap" {
                    "simultaneous_multiplier_bootstrap"
                } else {
                    "pointwise_analytical"
                },
        "native estimator options differ from the frozen design"
    );
    struct SupportUnit {
        cohort: i64,
        cluster: i64,
        weight: f64,
    }
    let mut units = BTreeMap::new();
    for row in &assessment.composition {
        ensure!(
            units
                .insert(
                    native_index(row, "unit_id")?,
                    SupportUnit {
                        cohort: native_index(row, "cohort")?,
                        cluster: native_index(row, "cluster_id")?,
                        weight: row["weight"]
                            .as_f64()
                            .context("native unit weight missing")?,
                    },
                )
                .is_none(),
            "independent assessment repeats a unit"
        );
    }
    let times: BTreeSet<_> = assessment
        .rows
        .iter()
        .map(|row| native_index(row, "time"))
        .collect::<Result<_>>()?;
    let cohorts: BTreeSet<_> = units.values().map(|unit| unit.cohort).collect();
    let selected_cohort = |cohort: i64| -> BTreeSet<i64> {
        units
            .iter()
            .filter_map(|(id, unit)| (unit.cohort == cohort).then_some(*id))
            .collect()
    };
    let cluster_count = |ids: &BTreeSet<i64>| {
        ids.iter()
            .map(|id| units[id].cluster)
            .collect::<BTreeSet<_>>()
            .len()
    };
    let cohort_mass: BTreeMap<_, f64> = cohorts
        .iter()
        .map(|cohort| {
            (
                *cohort,
                units
                    .values()
                    .filter(|u| u.cohort == *cohort)
                    .map(|u| u.weight)
                    .sum(),
            )
        })
        .collect();
    native_fields(
        &result["support"],
        &json!({"n_units":assessment.n_units,"n_clusters":assessment.n_clusters,
            "n_cohorts":assessment.n_cohorts,"periods":times}),
        "overall support",
    )?;
    let native_cohorts = result["support"]["cohorts"]
        .as_array()
        .context("native cohort support missing")?;
    ensure!(
        native_cohorts.len() == cohorts.len(),
        "native cohort inventory differs"
    );
    let mut seen = BTreeSet::new();
    for row in native_cohorts {
        let cohort = native_index(row, "cohort")?;
        ensure!(
            cohorts.contains(&cohort) && seen.insert(cohort),
            "native cohort inventory differs"
        );
        let selected = selected_cohort(cohort);
        native_fields(
            row,
            &json!({"n_units":selected.len(),"n_clusters":cluster_count(&selected)}),
            "cohort support",
        )?;
        ensure!(
            near(&row["total_weight"], &json!(cohort_mass[&cohort])),
            "native cohort weight differs"
        );
    }
    let treated_cohorts: BTreeSet<_> = cohorts
        .iter()
        .copied()
        .filter(|cohort| *cohort > 0)
        .collect();
    let group_rows = result["group_time"]
        .as_array()
        .context("native group-time rows missing")?;
    ensure!(
        group_rows.len() == treated_cohorts.len() * times.len(),
        "native group-time grain differs"
    );
    let mut cells = BTreeMap::new();
    for row in group_rows {
        let cohort = native_index(row, "cohort")?;
        let time = native_index(row, "time")?;
        ensure!(
            treated_cohorts.contains(&cohort) && times.contains(&time),
            "native group-time grain differs"
        );
        let base = cohort - design.anticipation as i64 - 1;
        let threshold = time.max(base) + design.anticipation as i64;
        let treated = selected_cohort(cohort);
        let controls: BTreeSet<_> = units
            .iter()
            .filter_map(|(id, unit)| {
                (unit.cohort == 0
                    || (design.control_group == "notyettreated"
                        && unit.cohort > threshold
                        && unit.cohort != cohort))
                    .then_some(*id)
            })
            .collect();
        let selected: BTreeSet<_> = treated.union(&controls).copied().collect();
        native_fields(
            row,
            &json!({"event_time":time-cohort,"base_time":base,
            "n_units":selected.len(),"n_clusters":cluster_count(&selected),"n_cohorts":1,
            "n_treated_units":treated.len(),"n_control_units":controls.len(),
            "n_treated_clusters":cluster_count(&treated),"n_control_clusters":cluster_count(&controls)}),
            "group-time support",
        )?;
        native_uncertainty(row, time == base, design.alpha)?;
        ensure!(
            cells.insert((cohort, time), (row, selected)).is_none(),
            "native group-time grain differs"
        );
    }
    let events: BTreeSet<_> = cells.keys().map(|(cohort, time)| time - cohort).collect();
    let dynamic = result["dynamic"]
        .as_array()
        .context("native dynamic rows missing")?;
    ensure!(
        dynamic.len() == events.len(),
        "native dynamic grain differs"
    );
    let mut seen = BTreeSet::new();
    for row in dynamic {
        let event = native_index(row, "event_time")?;
        ensure!(
            events.contains(&event) && seen.insert(event),
            "native dynamic grain differs"
        );
        let contributors: BTreeMap<_, _> = cells
            .iter()
            .filter(|((cohort, time), _)| time - cohort == event)
            .map(|(key, value)| (*key, value))
            .collect();
        let selected: BTreeSet<_> = contributors
            .values()
            .flat_map(|(_, ids)| ids.iter().copied())
            .collect();
        native_fields(
            row,
            &json!({"n_units":selected.len(),"n_clusters":cluster_count(&selected),"n_cohorts":contributors.len()}),
            "dynamic support",
        )?;
        let total_mass: f64 = contributors
            .keys()
            .map(|(cohort, _)| cohort_mass[cohort])
            .sum();
        let weights = row["cohort_weights"]
            .as_array()
            .context("native dynamic composition missing")?;
        ensure!(
            weights.len() == contributors.len(),
            "native dynamic composition differs"
        );
        let mut seen_weights = BTreeSet::new();
        for weight in weights {
            let key = (
                native_index(weight, "cohort")?,
                native_index(weight, "time")?,
            );
            ensure!(
                contributors.contains_key(&key) && seen_weights.insert(key),
                "native dynamic composition differs"
            );
            let mass = cohort_mass[&key.0];
            ensure!(
                near(&weight["weight"], &json!(mass / total_mass))
                    && near(&weight["total_unit_weight"], &json!(mass))
                    && weight["n_units"] == selected_cohort(key.0).len(),
                "native dynamic composition differs"
            );
        }
        native_uncertainty(
            row,
            event == -(design.anticipation as i64) - 1,
            design.alpha,
        )?;
        let weighted_effect: f64 = contributors
            .iter()
            .map(|((cohort, _), (cell, _))| {
                cell["estimate"].as_f64().unwrap() * (cohort_mass[cohort] / total_mass)
            })
            .sum();
        ensure!(
            near(&row["estimate"], &json!(weighted_effect)),
            "native dynamic effect differs from its declared cohort weights"
        );
    }
    Ok(())
}

fn validate_estimates(
    rows: &[Value],
    native: Option<&Value>,
    alpha: f64,
    inference: &str,
) -> Result<()> {
    let Some(native) = native else {
        ensure!(
            rows.is_empty(),
            "ineligible outcome report contains a causal estimate"
        );
        return Ok(());
    };
    let (interval_type, uncertainty_type) = if inference == "multiplier_bootstrap" {
        (
            "simultaneous_multiplier_bootstrap",
            "simultaneous_cluster_multiplier_bootstrap",
        )
    } else {
        (
            "pointwise_analytical",
            "pointwise_cluster_robust_analytical",
        )
    };
    ensure!(
        native["options"]["alpha"] == json!(alpha)
            && native["options"]["inference"] == inference
            && native["interval_type"] == interval_type,
        "native inference settings differ from the frozen report design"
    );
    let mut expected = BTreeMap::new();
    for (group, aggregation) in [
        ("group_time", "group_time"),
        ("dynamic", "cohort_weighted_event_time"),
    ] {
        for r in native[group]
            .as_array()
            .context("estimator report rows absent")?
        {
            if r["estimate_status"] == "normalized_reference" {
                continue;
            }
            let cohort = if group == "group_time" {
                r["cohort"].to_string()
            } else {
                "__pooled__".into()
            };
            let event = r["event_time"]
                .as_i64()
                .context("estimator event time missing")?;
            ensure!(
                expected.insert((cohort, event, aggregation), r).is_none(),
                "duplicate estimator result grain"
            );
        }
    }
    ensure!(
        rows.len() == expected.len(),
        "canonical estimate selection differs from native estimator output"
    );
    for r in rows {
        let key = (
            r["cohort_id"]
                .as_str()
                .context("cohort missing")?
                .to_string(),
            r["event_time"].as_i64().context("event time missing")?,
            r["aggregation_id"]
                .as_str()
                .context("aggregation missing")?,
        );
        let e = expected
            .remove(&key)
            .context("unexpected or duplicated canonical estimate")?;
        ensure!(
            e["estimate_status"] == "estimated" && e["inference_status"] == "available",
            "canonical estimate has no qualified native uncertainty"
        );
        for (c, n) in [
            ("effect", "estimate"),
            ("standard_error", "standard_error"),
            ("interval_lower", "ci_low"),
            ("interval_upper", "ci_high"),
            ("interval_level", "interval_level"),
        ] {
            ensure!(
                near(&r[c], &e[n]),
                "canonical {c} differs from the exact estimator result"
            );
            ensure!(
                r[format!("{c}_status")] == "estimated",
                "canonical {c} status changed"
            );
        }
        ensure!(
            near(&r["interval_level"], &json!(1.0 - alpha)),
            "canonical confidence level differs from the frozen design"
        );
        for field in ["n_units", "n_clusters", "n_cohorts"] {
            ensure!(
                e[field].as_u64().is_some_and(|n| n > 0)
                    && r[field] == e[field]
                    && r[format!("{field}_status")] == "observed",
                "canonical {field} differs from the exact native support"
            );
        }
        ensure!(
            r["uncertainty_type"] == uncertainty_type
                && r["assessment_status"] == "identified_under_assumptions",
            "canonical inference type or assessment status differs from native design"
        );
    }
    Ok(())
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        !p.title.trim().is_empty()
            && !p.research_question.trim().is_empty()
            && !p.population.trim().is_empty(),
        "report title, question and population are required"
    );
    ensure!(
        ctx.job.assets.is_empty(),
        "outcome report consumes exact qualified producers, not new source assets"
    );
    let analysis = ctx.resolve_parameter_file(&p.analysis)?;
    ensure!(
        ctx.job.dependencies.len() == 1
            && ctx.job.dependencies[0].path == analysis.path
            && ctx.job.dependencies[0].sha256 == analysis.sha256,
        "outcome report must select exactly one direct analysis producer"
    );
    let parent = analysis.path.parent().context("analysis parent missing")?;
    let manifest = contracts::read_json(&parent.join("manifest.json"))?;
    ensure!(
        manifest["command"] == "dhe run outcomes-estimate --offline",
        "report requires the outcome estimation producer"
    );
    let bundle = contracts::read_json(&analysis.path)?;
    let job: Job =
        serde_json::from_value(contracts::read_json(&parent.join("job.original.json"))?)?;
    let design_bytes = fs::read(parent.join("design.json"))?;
    let design_value = contracts::parse_json(std::str::from_utf8(&design_bytes)?)?;
    let design: Design = serde_json::from_value(design_value)?;
    let eligibility = contracts::read_json(&parent.join("outcomes-eligibility.json"))?;
    let diagnostics = contracts::read_json(&parent.join("outcomes-diagnostics.json"))?;
    let design_sha = sha256_file(&parent.join("design.json"))?;
    ensure!(
        eligibility["design_manifest_sha256"] == design_sha
            && diagnostics["design_manifest_sha256"] == design_sha
            && job.parameters["design"]["sha256"] == design_sha,
        "report design identity changed"
    );
    let panel_sha = job.parameters["panel"]["sha256"]
        .as_str()
        .context("original panel reference absent")?;
    ensure!(
        eligibility["panel_sha256"] == panel_sha && diagnostics["panel_sha256"] == panel_sha,
        "report panel identity changed"
    );
    let inputs: Vec<_> = job
        .dependencies
        .iter()
        .filter(|r| r.sha256 == panel_sha)
        .collect();
    ensure!(
        inputs.len() == 1,
        "original analysis does not select an exact panel dependency"
    );
    verify_file(inputs[0])?;
    let panel_parent = inputs[0].path.parent().context("panel directory missing")?;
    verify_manifest(&panel_parent.join("manifest.json"))?;
    let panel_manifest = contracts::read_json(&panel_parent.join("manifest.json"))?;
    ensure!(
        panel_manifest["command"] == "dhe run outcomes-panel --offline",
        "report panel is not a qualified panel producer"
    );
    let panel = contracts::read_json(&inputs[0].path)?;
    let recomputed = assess(&panel, &design, None)?;
    let mut expected = serde_json::to_value(&recomputed)?;
    expected.as_object_mut().unwrap().remove("rows");
    for (k, v) in expected.as_object().unwrap() {
        ensure!(
            eligibility[k] == *v,
            "reported eligibility field {k} disagrees with independent panel review"
        );
    }
    ensure!(
        diagnostics["eligibility_sha256"]
            == sha256_file(&parent.join("outcomes-eligibility.json"))?,
        "report eligibility receipt binding changed"
    );
    let can_estimate = recomputed.reasons.is_empty();
    let expected_status = if can_estimate {
        "identified_under_assumptions"
    } else {
        "not_estimable"
    };
    ensure!(
        diagnostics["assessment_status"] == expected_status
            && diagnostics["source_kind"] == design.source_kind
            && diagnostics["no_empirical_claim"]
                == (!can_estimate || design.source_kind == "synthetic"),
        "reported causal status or empirical claim differs from independent eligibility"
    );
    let estimates: Vec<_> = contracts::rows(&bundle, "event_study_estimate")
        .iter()
        .filter(|r| r["run_id"] == manifest["run_id"])
        .cloned()
        .collect();
    let native = if can_estimate {
        Some(contracts::read_json(&parent.join("estimator-result.json"))?)
    } else {
        None
    };
    validate_estimates(&estimates, native.as_ref(), design.alpha, &design.inference)?;
    if let Some(result) = &native {
        validate_native_result(result, &design, &recomputed)?;
    }
    ensure!(
        diagnostics["pretrend"]
            == native
                .as_ref()
                .map_or(Value::Null, |r| r["pretrend"].clone())
            && diagnostics["event_time_composition"]
                == native
                    .as_ref()
                    .map_or(Value::Null, |r| r["dynamic"].clone())
            && diagnostics["estimator_warnings"]
                == native.as_ref().map_or(json!([]), |r| r["warnings"].clone()),
        "reported diagnostics or warnings differ from the exact native result"
    );
    let sensitivity_rows = diagnostics["sensitivities"]
        .as_array()
        .context("sensitivity evidence absent")?;
    ensure!(
        sensitivity_rows.len() == design.sensitivities.len(),
        "sensitivity count differs from frozen design"
    );
    let mut seen = BTreeSet::new();
    for s in &design.sensitivities {
        let matches: Vec<_> = sensitivity_rows
            .iter()
            .filter(|r| r["id"] == s.id)
            .collect();
        ensure!(
            matches.len() == 1 && seen.insert(&s.id),
            "sensitivity identity is missing or duplicated"
        );
        let r = matches[0];
        let check = assess(&panel, &design, Some(s))?;
        ensure!(
            r["specification"] == serde_json::to_value(s)?
                && r["status"] == check.status
                && r["reasons"] == json!(check.reasons)
                && r["n_units"] == check.n_units
                && r["n_clusters"] == check.n_clusters
                && r["n_cohorts"] == check.n_cohorts
                && r["estimation_periods"] == json!(check.estimation_periods)
                && r["composition"] == json!(check.composition),
            "sensitivity changed frozen assumptions or eligibility"
        );
        ensure!(
            r["result"].is_null() == !check.reasons.is_empty(),
            "sensitivity result contradicts feasibility"
        );
        if !r["result"].is_null() {
            validate_native_result(&r["result"], &design, &check)
                .with_context(|| format!("sensitivity {} native result is inconsistent", s.id))?;
        }
        if s.kind == "outcome_lag" && !r["result"].is_null() {
            let expected: Vec<_> = r["result"]["dynamic"]
                .as_array()
                .context("lag sensitivity dynamic result missing")?
                .iter()
                .filter(|row| {
                    row["event_time"]
                        .as_i64()
                        .is_some_and(|e| e >= s.shift_periods)
                })
                .cloned()
                .collect();
            ensure!(
                r["result"]["delayed_dynamic"] == json!(expected)
                    && r["result"]["horizon_restriction"]
                        == json!({
                            "kind":"delayed_event_horizons",
                            "minimum_event_time":s.shift_periods,
                            "minimum_delayed_post_periods_per_cohort":design.minimum_post_periods,
                            "actual_treatment_timing":"unchanged",
                            "baseline_and_control_eligibility":"unchanged",
                            "cohort_composition":"reported_separately_at_each_event_time"
                        }),
                "delayed-horizon sensitivity changed timing, baseline or disclosed event selection"
            );
        }
    }
    let sources = contracts::rows(&bundle, "source_release");
    let licences = source_licence_report(
        sources,
        &p.use_scope,
        false,
        p.output_licence_url.as_deref(),
    )?;
    let panel_outcomes = contracts::rows(&panel, "outcome_panel");
    let panel_exposures = contracts::rows(&panel, "exposure_panel");
    let selected_units: BTreeSet<_> = design
        .units
        .iter()
        .map(|unit| unit.area_code.as_str())
        .collect();
    let in_window = |row: &Value| {
        row["area_type"] == design.area_type
            && row["geography_version"] == design.geography_version
            && selected_units.contains(row["area_code"].as_str().unwrap_or(""))
            && design.periods.iter().any(|period| {
                row["period_start"] == period.start && row["period_end"] == period.end
            })
    };
    let outcomes: Vec<_> = panel_outcomes
        .iter()
        .filter(|row| {
            in_window(row)
                && row["outcome_id"] == design.outcome_id
                && row["outcome_definition_version"] == design.outcome_definition_version
                && row["measure_type"] == design.measure_type
                && row["subgroup_id"] == design.subgroup_id
        })
        .cloned()
        .collect();
    let exposures: Vec<_> = panel_exposures
        .iter()
        .filter(|row| {
            in_window(row)
                && row["exposure_definition_version"] == design.exposure_definition_version
                && row["network_scope_id"] == design.network_scope_id
        })
        .cloned()
        .collect();
    let omitted_outcomes = panel_outcomes.len() - outcomes.len();
    let omitted_exposures = panel_exposures.len() - exposures.len();
    let mut value_status_counts = BTreeMap::<String, usize>::new();
    for row in &outcomes {
        *value_status_counts
            .entry(row["value_status"].as_str().unwrap_or("unknown").into())
            .or_default() += 1;
    }
    let limitations = [
        "A non-estimable causal result is not a demonstrated null effect.",
        "Outcomes retain published patient-residence geography; service counts and population denominators do not measure workforce capacity or unique patients.",
        "Commissioning is a policy exposure; a site within a large SA3 does not establish that every resident became connected.",
        "Selective rollout, pandemic/billing changes, migration, workforce changes, fixed broadband, affordability and spillovers may confound interpretation.",
        "Passing a pretrend test does not prove parallel trends; unavailable diagnostics remain unavailable.",
        "Telephone/video distinctions require an admitted modality cross-tab and versioned item definitions; this PPH pilot does not establish such a cross-tab.",
        "No suppressed count or rate is reconstructed by interpolation, disaggregation, or subtraction. Standardised rates are not recomputed as crude rates.",
        "Source windows, outcome definitions, boundary editions and independent assignment clusters remain explicit. First Nations interpretation requires appropriate governance before policy-grade conclusions.",
    ];
    let summary = json!({"schema_version":"outcomes-report-1","title":p.title,"research_question":p.research_question,"population":p.population,"assessment_status":expected_status,"causal_estimate_available":can_estimate,"source_kind":design.source_kind,"empirical_causal_claim":can_estimate&&design.source_kind=="public","design_manifest_sha256":design_sha,"analysis_bundle_sha256":analysis.sha256,"panel_bundle_sha256":panel_sha,"data_support":{"count_basis":"declared_design_units_and_assignment_clusters","qualified_for_causal_estimation":can_estimate,"n_units":recomputed.n_units,"n_clusters":recomputed.n_clusters,"n_cohorts":recomputed.n_cohorts,"outcome_rows":outcomes.len(),"exposure_rows":exposures.len(),"omitted_outcome_rows":omitted_outcomes,"omitted_exposure_rows":omitted_exposures,"value_status_counts":value_status_counts,"area_type":design.area_type,"geography_version":design.geography_version,"periods":design.periods,"outcome_id":design.outcome_id,"outcome_definition_version":design.outcome_definition_version,"measure_type":design.measure_type,"subgroup_id":design.subgroup_id,"effect_unit":design.effect_unit},"eligibility":eligibility,"assumptions":design.assumptions,"estimator_warnings":diagnostics["estimator_warnings"],"diagnostics":diagnostics,"estimates":estimates,"outcomes":outcomes,"exposures":exposures,"limitations":limitations,"source_licences":licences,"publication_performed":false});
    let report = ctx.output.join("report");
    fs::create_dir(&report)?;
    fs::write(
        report.join("summary.json"),
        serde_json::to_vec_pretty(&summary)?,
    )?;
    fs::write(
        report.join("source-licences.json"),
        serde_json::to_vec_pretty(&licences)?,
    )?;
    save_csv(
        &report.join("outcomes.csv"),
        &[
            "area_type",
            "area_code",
            "geography_version",
            "outcome_id",
            "outcome_definition_version",
            "measure_type",
            "subgroup_id",
            "period_start",
            "period_end",
            "source_period_label",
            "value",
            "value_status",
            "value_unit",
            "numerator",
            "numerator_status",
            "denominator",
            "denominator_status",
            "suppression_reason",
        ],
        &outcomes,
    )?;
    save_csv(
        &report.join("estimates.csv"),
        &[
            "design_id",
            "cohort_id",
            "event_time",
            "event_time_unit",
            "aggregation_id",
            "effect",
            "effect_unit",
            "standard_error",
            "interval_lower",
            "interval_upper",
            "interval_level",
            "uncertainty_type",
            "n_units",
            "n_clusters",
            "n_cohorts",
            "assessment_status",
            "limitations",
        ],
        &estimates,
    )?;
    let mut md = format!(
        "# {}\n\n{}\n\nPopulation: {}\n\n**Assessment: {}.** {}\n\n",
        clean_text(&p.title),
        clean_text(&p.research_question),
        clean_text(&p.population),
        clean_text(expected_status),
        if can_estimate {
            "Effects are conditional on the frozen assumptions; synthetic results are numerical qualification only."
        } else {
            "Causal effects are unavailable. This is not evidence of no effect."
        }
    );
    writeln!(
        md,
        "## Native outcome support\n\n{} declared design units; {} declared assignment clusters; {} selected native outcome rows; {} selected exposure rows. Geography: {} / {}. Measure: {} ({}).\n",
        recomputed.n_units,
        recomputed.n_clusters,
        outcomes.len(),
        exposures.len(),
        clean_text(&design.area_type),
        clean_text(&design.geography_version),
        clean_text(&design.measure_type),
        clean_text(&design.effect_unit)
    )?;
    md.push_str("Declared design counts include units whose outcome or exposure support may be missing. Qualified per-comparison unit and cluster counts appear only alongside an available estimate.\n\n");
    writeln!(
        md,
        "Only rows matching the frozen outcome definition, subgroup, units and period pairs are displayed. {} outcome rows and {} exposure rows outside that selection remain in the original panel and are omitted here.\n",
        omitted_outcomes, omitted_exposures
    )?;
    if design.source_kind == "synthetic" {
        md.push_str("**Synthetic qualification only; these are not observed health outcomes or empirical treatment effects.**\n\n");
    }
    md.push_str(
        "| Area | Native period | Value | Status | Unit |\n| --- | --- | ---: | --- | --- |\n",
    );
    for row in &outcomes {
        writeln!(
            md,
            "| {} | {} | {} | {} | {} |",
            cell(&row["area_code"]),
            cell(&row["source_period_label"]),
            cell(&row["value"]),
            cell(&row["value_status"]),
            cell(&row["value_unit"])
        )?;
    }
    md.push_str("\n## Identification and missing support\n\n");
    for reason in &recomputed.reasons {
        writeln!(md, "- {}", clean_text(reason))?;
    }
    md.push_str("\n## Estimates and event composition\n\n");
    let inference_label = if design.inference == "multiplier_bootstrap" {
        "simultaneous cluster multiplier-bootstrap bands, separately for the group-time and dynamic families"
    } else {
        "pointwise cluster-robust analytical normal intervals"
    };
    writeln!(
        md,
        "Prespecified inference: **{:.1}% {}**. Effects retain the declared outcome unit ({}). Counts identify distinct contributing units and assignment clusters, including controls; cohort counts identify treated cohorts. Dynamic event composition can change with the relative year.\n",
        100.0 * (1.0 - design.alpha),
        inference_label,
        clean_text(&design.effect_unit)
    )?;
    if estimates.is_empty() {
        md.push_str("No causal estimates are available for the admitted panel. Descriptive values remain in outcomes.csv with their original missingness states.\n");
    } else {
        md.push_str("| Cohort | Relative year | Aggregation | Effect | Standard error | Lower | Upper | Units | Clusters | Treated cohorts |\n| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n");
        for row in &estimates {
            writeln!(
                md,
                "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |",
                cell(&row["cohort_id"]),
                cell(&row["event_time"]),
                cell(&row["aggregation_id"]),
                cell(&row["effect"]),
                cell(&row["standard_error"]),
                cell(&row["interval_lower"]),
                cell(&row["interval_upper"]),
                cell(&row["n_units"]),
                cell(&row["n_clusters"]),
                cell(&row["n_cohorts"])
            )?;
        }
    }
    md.push_str("\n## Prespecified sensitivity checks\n\nThe displayed dynamic contrast is event year 0 for each available specification, and the declared minimum delayed horizon for the lag check. Bounds use the inference level and method stated above. All available horizons and cohort weights remain in summary.json.\n\n| Check | Status | Event year | Effect | Lower | Upper | Treated cohorts | Reasons | Estimator warnings |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |\n");
    for row in sensitivity_rows {
        let horizon = if row["kind"] == "outcome_lag" {
            row["specification"]["shift_periods"].as_i64().unwrap()
        } else {
            0
        };
        let selected = row["result"]["dynamic"]
            .as_array()
            .and_then(|rows| rows.iter().find(|r| r["event_time"] == horizon));
        let shown =
            |field: &str| selected.map_or_else(|| "Unavailable".into(), |r| cell(&r[field]));
        writeln!(
            md,
            "| {} | {} | {} | {} | {} | {} | {} | {} | {} |",
            cell(&row["id"]),
            cell(&row["status"]),
            horizon,
            shown("estimate"),
            shown("ci_low"),
            shown("ci_high"),
            shown("n_cohorts"),
            clean_text(&row["reasons"].to_string()),
            if row["result"].is_null() {
                "Unavailable".into()
            } else {
                clean_text(&row["result"]["warnings"].to_string())
            }
        )?;
    }
    md.push_str("\nTiming placebos use a common window strictly before actual treatment and its anticipation window. Delayed event-horizon checks retain actual treatment timing, baseline and control eligibility, and select the prespecified later event years; their cohort weights remain explicit in summary.json.\n");
    writeln!(
        md,
        "\nPretrend diagnostics: {}. The exact cohort weights and event-time composition are retained in summary.json.\n",
        clean_text(&diagnostics["pretrend"].to_string())
    )?;
    let estimator_warnings = diagnostics["estimator_warnings"]
        .as_array()
        .context("estimator warning list missing")?;
    if !estimator_warnings.is_empty() {
        md.push_str("## Estimator warnings\n\n");
        for warning in estimator_warnings {
            writeln!(
                md,
                "- {}",
                clean_text(warning.as_str().context("invalid estimator warning")?)
            )?;
        }
        md.push('\n');
    }
    md.push_str("## Assumptions and interpretation\n\n");
    for (k, v) in &design.assumptions {
        writeln!(md, "- **{}:** {}", clean_text(k), clean_text(v))?;
    }
    md.push('\n');
    for limitation in limitations {
        writeln!(md, "- {}", clean_text(limitation))?;
    }
    md.push_str("\n## Attribution and permitted use\n\n");
    writeln!(
        md,
        "Use scope: {}. No external publication was performed.\n",
        clean_text(&p.use_scope)
    )?;
    for s in licences["sources"]
        .as_array()
        .context("source licence list missing")?
    {
        writeln!(
            md,
            "- **{}:** {}. Licence: {}. Redistribution: {}.",
            cell(&s["source_release_id"]),
            cell(&s["attribution"]),
            cell(&s["licence_url"]),
            cell(&s["redistribution_status"])
        )?;
    }
    fs::write(report.join("report.md"), &md)?;
    let page = format!(
        "<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\"><title>{}</title><style>body{{max-width:76rem;margin:2rem auto;padding:0 1rem;color:#14283a;background:#fff;font:16px/1.55 system-ui}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}}</style><main><pre>{}</pre></main></html>",
        html(&p.title),
        html(&md)
    );
    fs::write(report.join("report.html"), page)?;
    // Retain exact selected estimates in the canonical bundle; no redefinition.
    ctx.bundle["tables"]["event_study_estimate"]["rows"] = json!(estimates);
    ctx.write_table("event_study_estimate", vec![])?;
    Ok(
        json!({"assessment_status":expected_status,"causal_estimate_available":can_estimate,"source_kind":design.source_kind,"outcome_rows":outcomes.len(),"estimate_rows":estimates.len(),"independent_eligibility_recomputed":true,"canonical_estimates_match_native_output":true,"files":6,"publication_performed":false}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wide_native_intervals_preserve_small_effects_without_accepting_asymmetry() {
        for effect in [0.1, -0.1] {
            let radius = 2e9;
            let mut row = json!({
                "estimate":effect,"estimate_status":"estimated",
                "standard_error":1e9,"ci_low":effect-radius,"ci_high":effect+radius,
                "interval_level":0.95,"inference_status":"available"
            });
            assert!(native_uncertainty(&row, false, 0.05).is_ok());
            row["ci_high"] = json!(effect + radius + 10.0);
            assert!(native_uncertainty(&row, false, 0.05).is_err());
        }
    }

    #[test]
    fn csv_preserves_literal_multiline_cells_and_numeric_effects() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("literal.csv");
        let text = "\n=1+1,\"quoted\"\r\nnext line";
        let row = json!({"source_period_label":text,"effect":-5.0});
        save_csv(
            &path,
            &["source_period_label", "effect"],
            std::slice::from_ref(&row),
        )
        .unwrap();
        let mut reader = csv::Reader::from_path(path).unwrap();
        let rows: Vec<_> = reader
            .records()
            .collect::<std::result::Result<_, _>>()
            .unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(&rows[0][0], format!("'{text}"));
        assert_eq!(&rows[0][1], "-5.0");
        assert_eq!(row["source_period_label"], text);
    }
    #[test]
    fn literal_html_title_cannot_create_active_markup() {
        assert_eq!(
            html("<svg onload='x'>&\""),
            "&lt;svg onload=&#39;x&#39;&gt;&amp;&quot;"
        );
    }
    #[test]
    fn failed_eligibility_cannot_publish_any_effect() {
        assert!(validate_estimates(&[json!({"effect":0})], None, 0.05, "analytical").is_err());
        assert!(validate_estimates(&[], None, 0.05, "analytical").is_ok());
    }

    fn result_pair() -> (Value, Value) {
        let native = json!({"group_time":[{"cohort":5,"event_time":0,"estimate":-5.0,"standard_error":1.0,"ci_low":-7.0,"ci_high":-3.0,"interval_level":0.95,"estimate_status":"estimated","inference_status":"available","n_units":40,"n_clusters":20,"n_cohorts":1}],"dynamic":[],"options":{"alpha":0.05,"inference":"analytical"},"interval_type":"pointwise_analytical"});
        let mut row = json!({"cohort_id":"5","event_time":0,"aggregation_id":"group_time","effect":-5.0,"standard_error":1.0,"interval_lower":-7.0,"interval_upper":-3.0,"interval_level":0.95,"n_units":40,"n_clusters":20,"n_cohorts":1,"uncertainty_type":"pointwise_cluster_robust_analytical","assessment_status":"identified_under_assumptions"});
        for field in [
            "effect",
            "standard_error",
            "interval_lower",
            "interval_upper",
            "interval_level",
        ] {
            row[format!("{field}_status")] = json!("estimated");
        }
        for field in ["n_units", "n_clusters", "n_cohorts"] {
            row[format!("{field}_status")] = json!("observed");
        }
        (native, row)
    }

    #[test]
    fn report_must_bind_exact_native_effect_and_grain() {
        let (native, mut row) = result_pair();
        assert!(validate_estimates(&[row.clone()], Some(&native), 0.05, "analytical").is_ok());
        row["effect"] = json!(0.0);
        assert!(validate_estimates(&[row], Some(&native), 0.05, "analytical").is_err());
        assert!(validate_estimates(&[], Some(&native), 0.05, "analytical").is_err());
    }

    #[test]
    fn report_cannot_inflate_support_or_relabel_uncertainty() {
        let (native, row) = result_pair();
        for (field, replacement) in [
            ("n_units", json!(41)),
            ("n_clusters", json!(19)),
            ("n_cohorts", json!(2)),
            ("interval_level", json!(0.90)),
            (
                "uncertainty_type",
                json!("simultaneous_cluster_multiplier_bootstrap"),
            ),
            ("assessment_status", json!("descriptive_only")),
            ("standard_error_status", json!("observed")),
            ("n_clusters_status", json!("estimated")),
        ] {
            let mut changed = row.clone();
            changed[field] = replacement;
            assert!(
                validate_estimates(&[changed], Some(&native), 0.05, "analytical").is_err(),
                "{field}"
            );
        }
        assert!(
            validate_estimates(
                std::slice::from_ref(&row),
                Some(&native),
                0.10,
                "analytical"
            )
            .is_err()
        );
        assert!(validate_estimates(&[row], Some(&native), 0.05, "multiplier_bootstrap").is_err());
    }
}
