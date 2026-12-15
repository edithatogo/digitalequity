//! Prespecified panel eligibility and an isolated, pinned established estimator.
//! No difference-in-differences estimator is implemented in Rust here.
use crate::{
    contracts,
    runtime::{Context, FileRef, run_tool, sha256_file},
};
use anyhow::{Context as _, Result, ensure};
use serde::{Deserialize, Deserializer, Serialize, de};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

// JSON Schema integers include integral decimal/exponent tokens. Decode only
// the typed field, leaving the exact external design and its registration
// unchanged. Test integer tokens before f64 so full-width integers stay exact.
fn deserialize_integral_u64<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> std::result::Result<u64, D::Error> {
    let number = serde_json::Number::deserialize(deserializer)?;
    if let Some(value) = number.as_u64() {
        return Ok(value);
    }
    let value = number
        .as_f64()
        .ok_or_else(|| de::Error::custom("expected a nonnegative integral number"))?;
    // u64::MAX rounds up to 2^64 in f64, which must remain excluded.
    if value.is_finite() && value.fract() == 0.0 && (0.0..u64::MAX as f64).contains(&value) {
        Ok(value as u64)
    } else {
        Err(de::Error::custom("expected an integral number within u64"))
    }
}

fn deserialize_integral_usize<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> std::result::Result<usize, D::Error> {
    usize::try_from(deserialize_integral_u64(deserializer)?).map_err(de::Error::custom)
}

fn deserialize_integral_i64<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> std::result::Result<i64, D::Error> {
    let number = serde_json::Number::deserialize(deserializer)?;
    if let Some(value) = number.as_i64() {
        return Ok(value);
    }
    let value = number
        .as_f64()
        .ok_or_else(|| de::Error::custom("expected an integral number"))?;
    // The negative endpoint is exact; positive 2^63 is outside i64.
    if value.is_finite()
        && value.fract() == 0.0
        && (i64::MIN as f64..i64::MAX as f64).contains(&value)
    {
        Ok(value as i64)
    } else {
        Err(de::Error::custom("expected an integral number within i64"))
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Period {
    pub start: String,
    pub end: String,
    pub label: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Unit {
    pub area_code: String,
    pub cluster_id: String,
    pub weight: f64,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Sensitivity {
    pub id: String,
    pub kind: String,
    #[serde(default, deserialize_with = "deserialize_integral_i64")]
    pub shift_periods: i64,
    pub threshold: Option<f64>,
    #[serde(default)]
    pub excluded_area_codes: Vec<String>,
    pub alternative_outcome_id: Option<String>,
    pub alternative_definition_version: Option<String>,
    pub alternative_measure_type: Option<String>,
    pub required_coverage_regime: Option<String>,
    pub rationale: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Design {
    pub schema_version: String,
    pub design_id: String,
    pub qualification_kind: String,
    pub source_kind: String,
    pub area_type: String,
    pub geography_version: String,
    pub outcome_id: String,
    pub outcome_definition_version: String,
    pub measure_type: String,
    pub subgroup_id: String,
    pub exposure_definition_version: String,
    pub network_scope_id: String,
    pub event_time_unit: String,
    pub estimand_id: String,
    pub effect_unit: String,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub minimum_pre_periods: usize,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub minimum_post_periods: usize,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub minimum_clusters: usize,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub minimum_treated_clusters: usize,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub minimum_control_clusters: usize,
    pub control_group: String,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub anticipation: usize,
    pub treatment_alignment: String,
    pub inference: String,
    #[serde(deserialize_with = "deserialize_integral_usize")]
    pub bootstrap_iterations: usize,
    #[serde(deserialize_with = "deserialize_integral_u64")]
    pub seed: u64,
    pub alpha: f64,
    pub periods: Vec<Period>,
    pub units: Vec<Unit>,
    pub assumptions: BTreeMap<String, String>,
    pub sensitivities: Vec<Sensitivity>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    design: FileRef,
    panel: FileRef,
    outcomes_contracts: Value,
}
#[derive(Clone, Debug, Serialize)]
pub(crate) struct Assessment {
    pub status: String,
    pub reasons: Vec<String>,
    pub rows: Vec<Value>,
    pub n_units: usize,
    pub n_clusters: usize,
    pub n_cohorts: usize,
    pub source_kind: String,
    pub composition: Vec<Value>,
    pub missingness: Vec<Value>,
    pub estimation_periods: Vec<Period>,
}
fn stamp(value: &str) -> Result<chrono::DateTime<chrono::FixedOffset>> {
    Ok(chrono::DateTime::parse_from_rfc3339(value)?)
}
fn text<'a>(v: &'a Value, field: &str) -> &'a str {
    v[field].as_str().unwrap_or("")
}
fn source_kind(bundle: &Value) -> Result<&'static str> {
    let sources = contracts::rows(bundle, "source_release");
    ensure!(!sources.is_empty(), "outcome panel has no sources");
    let synthetic = sources.iter().all(|v| v["access_status"] == "synthetic");
    ensure!(
        synthetic || sources.iter().all(|v| v["access_status"] != "synthetic"),
        "mixed synthetic and real outcome sources are not qualified"
    );
    Ok(if synthetic { "synthetic" } else { "public" })
}

pub(crate) fn validate_design(d: &Design) -> Result<()> {
    ensure!(
        d.schema_version == "outcomes-design-0.1.0",
        "unsupported outcome design version"
    );
    ensure!(
        matches!(
            d.qualification_kind.as_str(),
            "production" | "synthetic_arithmetic"
        ),
        "unknown qualification kind"
    );
    ensure!(
        matches!(d.source_kind.as_str(), "synthetic" | "public"),
        "unknown design source kind"
    );
    ensure!(
        d.event_time_unit == "years",
        "only annual outcome periods are qualified"
    );
    ensure!(
        matches!(d.control_group.as_str(), "nevertreated" | "notyettreated"),
        "unsupported control rule"
    );
    ensure!(
        d.treatment_alignment == "period_containing_verified_operation",
        "unsupported treatment alignment"
    );
    ensure!(
        matches!(d.inference.as_str(), "analytical" | "multiplier_bootstrap"),
        "unsupported inference"
    );
    ensure!(
        d.alpha.is_finite() && d.alpha > 0.0 && d.alpha < 1.0,
        "invalid inference alpha"
    );
    ensure!(
        (199..=10_000).contains(&d.bootstrap_iterations),
        "199..10000 bootstrap iterations must be prespecified"
    );
    if d.qualification_kind == "production" {
        ensure!(
            d.minimum_pre_periods >= 3 && d.minimum_post_periods >= 2,
            "production period gates cannot be weakened"
        );
        ensure!(
            d.minimum_clusters >= 20
                && d.minimum_treated_clusters >= 5
                && d.minimum_control_clusters >= 5,
            "independent cluster gates cannot be weakened"
        );
    } else {
        ensure!(
            d.source_kind == "synthetic",
            "arithmetic qualification requires synthetic sources"
        );
    }
    ensure!(
        d.periods.len() >= 2 && !d.units.is_empty(),
        "design has no panel support"
    );
    ensure!(
        d.anticipation < d.periods.len(),
        "anticipation must be shorter than the observed panel"
    );
    let mut codes = BTreeSet::new();
    for unit in &d.units {
        ensure!(
            !unit.area_code.is_empty()
                && !unit.cluster_id.is_empty()
                && codes.insert(&unit.area_code),
            "duplicate or empty design unit"
        );
        ensure!(
            unit.weight.is_finite() && unit.weight > 0.0,
            "invalid prespecified unit weight"
        );
    }
    for (i, p) in d.periods.iter().enumerate() {
        let start = stamp(&p.start)?;
        let end = stamp(&p.end)?;
        let days = (end - start).num_days();
        ensure!(
            matches!(days, 365 | 366),
            "outcome design periods must be annual"
        );
        ensure!(!p.label.trim().is_empty(), "period label missing");
        if i > 0 {
            ensure!(
                d.periods[i - 1].end == p.start,
                "outcome design periods are not contiguous"
            );
        }
    }
    for key in [
        "parallel_trends",
        "selective_rollout",
        "pandemic_and_billing",
        "migration_and_workforce",
        "affordability_and_fixed_broadband",
        "spillovers",
        "indigenous_governance",
        "patient_residence",
    ] {
        ensure!(
            d.assumptions.get(key).is_some_and(|v| !v.trim().is_empty()),
            "prespecified assumption missing: {key}"
        );
    }
    let mut ids = BTreeSet::new();
    let mut kinds = BTreeSet::new();
    for s in &d.sensitivities {
        ensure!(
            !s.id.is_empty() && ids.insert(&s.id) && !s.rationale.trim().is_empty(),
            "invalid sensitivity identity or rationale"
        );
        ensure!(
            matches!(
                s.kind.as_str(),
                "placebo_timing"
                    | "outcome_lag"
                    | "exposure_threshold"
                    | "spillover_exclusion"
                    | "geography"
                    | "measurement_regime"
                    | "standardisation"
            ),
            "unsupported sensitivity kind"
        );
        kinds.insert(s.kind.as_str());
        if let Some(t) = s.threshold {
            ensure!(t.is_finite() && t >= 0.0, "invalid exposure threshold");
        }
        if s.kind == "exposure_threshold" {
            ensure!(
                s.threshold.is_some(),
                "exposure threshold sensitivity lacks its threshold"
            );
        }
        if s.kind == "placebo_timing" {
            ensure!(
                s.shift_periods < 0 && s.shift_periods.unsigned_abs() < d.periods.len() as u64,
                "placebo timing must precede actual treatment within the observed panel"
            );
        }
        if s.kind == "outcome_lag" {
            ensure!(
                s.shift_periods > 0 && s.shift_periods.unsigned_abs() < d.periods.len() as u64,
                "outcome lag must specify a positive delayed event horizon within the panel"
            );
        }
        ensure!(
            s.excluded_area_codes.iter().all(|x| codes.contains(x)),
            "sensitivity names a unit outside the frozen cohort"
        );
    }
    for kind in [
        "placebo_timing",
        "outcome_lag",
        "exposure_threshold",
        "spillover_exclusion",
        "geography",
        "measurement_regime",
        "standardisation",
    ] {
        ensure!(
            kinds.contains(kind),
            "missing prespecified sensitivity: {kind}"
        );
    }
    Ok(())
}

/// A panel must be the exact direct output of the qualified panel command.
pub(crate) fn panel_bundle(ctx: &Context, reference: &FileRef) -> Result<Value> {
    let file = ctx.resolve_parameter_file(reference)?;
    ensure!(
        ctx.job
            .dependencies
            .iter()
            .any(|v| v.path == file.path && v.sha256 == file.sha256),
        "selected outcome panel is not a direct dependency"
    );
    let directory = file
        .path
        .parent()
        .context("outcome panel has no directory")?;
    let manifest = contracts::read_json(&directory.join("manifest.json"))?;
    ensure!(
        manifest["command"] == "dhe run outcomes-panel --offline",
        "outcome estimator requires a qualified panel producer"
    );
    let bundle = contracts::read_json(&file.path)?;
    ensure!(
        contracts::rows(&bundle, "run_manifest")
            .iter()
            .any(|r| r["run_id"] == manifest["run_id"] && r["command"] == manifest["command"]),
        "outcome panel producer identity missing"
    );
    Ok(bundle)
}

pub(crate) fn assess(
    bundle: &Value,
    d: &Design,
    sensitivity: Option<&Sensitivity>,
) -> Result<Assessment> {
    validate_design(d)?;
    let actual_source_kind = source_kind(bundle)?;
    ensure!(
        actual_source_kind == d.source_kind,
        "design source kind disagrees with actual source receipts"
    );
    let mut reasons = BTreeSet::new();
    let mut missing = Vec::new();
    if d.qualification_kind != "production" {
        reasons.insert("numerical_reference_is_not_production_permission".to_string());
    }
    let excluded: BTreeSet<_> = sensitivity
        .map(|s| s.excluded_area_codes.iter().cloned().collect())
        .unwrap_or_default();
    let outcome_id = sensitivity
        .and_then(|s| s.alternative_outcome_id.as_deref())
        .unwrap_or(&d.outcome_id);
    let definition = sensitivity
        .and_then(|s| s.alternative_definition_version.as_deref())
        .unwrap_or(&d.outcome_definition_version);
    let measure = sensitivity
        .and_then(|s| s.alternative_measure_type.as_deref())
        .unwrap_or(&d.measure_type);
    if let Some(s) = sensitivity {
        if s.kind == "geography" {
            reasons.insert("alternative_native_geography_unavailable".into());
        }
        if s.kind == "standardisation" && s.alternative_measure_type.is_none() {
            reasons.insert("alternative_standardisation_unavailable".into());
        }
        if s.kind == "measurement_regime" && s.required_coverage_regime.is_none() {
            reasons.insert("alternative_measurement_regime_unavailable".into());
        }
    }
    let unit_codes: BTreeSet<_> = d
        .units
        .iter()
        .filter(|u| !excluded.contains(&u.area_code))
        .map(|u| u.area_code.as_str())
        .collect();
    let outcomes: Vec<_> = contracts::rows(bundle, "outcome_panel")
        .iter()
        .filter(|r| {
            r["area_type"] == d.area_type
                && r["geography_version"] == d.geography_version
                && r["outcome_id"] == outcome_id
                && r["outcome_definition_version"] == definition
                && r["measure_type"] == measure
                && r["subgroup_id"] == d.subgroup_id
                && unit_codes.contains(text(r, "area_code"))
        })
        .collect();
    let exposures: Vec<_> = contracts::rows(bundle, "exposure_panel")
        .iter()
        .filter(|r| {
            r["area_type"] == d.area_type
                && r["geography_version"] == d.geography_version
                && r["exposure_definition_version"] == d.exposure_definition_version
                && r["network_scope_id"] == d.network_scope_id
                && unit_codes.contains(text(r, "area_code"))
        })
        .collect();
    // A timing placebo can use only outcomes before any selected unit could
    // respond to actual treatment. The prefix keeps a balanced common window;
    // its original 1-based period indices remain consecutive without shifting
    // calendar time. Operational evidence is still checked in the full panel.
    let placebo = sensitivity.is_some_and(|s| s.kind == "placebo_timing");
    let estimation_period_count = if placebo {
        let first_actual = exposures
            .iter()
            .filter(|row| row["treatment_status"] == "treated")
            .filter_map(|row| {
                d.periods
                    .iter()
                    .position(|period| {
                        row["period_start"] == period.start && row["period_end"] == period.end
                    })
                    .map(|index| index + 1)
            })
            .min();
        let count = first_actual.map_or(0, |g| g.saturating_sub(1 + d.anticipation));
        if count < 2 {
            reasons.insert("insufficient_uncontaminated_placebo_periods".into());
        }
        count
    } else {
        d.periods.len()
    };
    let clusters: BTreeMap<_, _> = d
        .units
        .iter()
        .filter(|u| !excluded.contains(&u.area_code))
        .map(|u| u.cluster_id.clone())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .enumerate()
        .map(|(i, c)| (c, i + 1))
        .collect();
    let mut rows = Vec::new();
    let mut composition = Vec::new();
    let mut cohorts = BTreeSet::new();
    let mut seen_regimes = BTreeSet::new();
    let mut seen_definitions = BTreeSet::new();
    for (unit_index, unit) in d
        .units
        .iter()
        .filter(|u| !excluded.contains(&u.area_code))
        .enumerate()
    {
        let mut values = Vec::new();
        let mut statuses = Vec::new();
        let mut first_treated = None;
        let actual_first_treated = exposures
            .iter()
            .filter(|row| {
                row["area_code"] == unit.area_code && row["treatment_status"] == "treated"
            })
            .filter_map(|row| {
                d.periods
                    .iter()
                    .position(|period| {
                        row["period_start"] == period.start && row["period_end"] == period.end
                    })
                    .map(|i| i + 1)
            })
            .min();
        let mut dates = BTreeSet::new();
        let mut incomplete = false;
        for (period_index, period) in d.periods.iter().enumerate() {
            let ys: Vec<_> = outcomes
                .iter()
                .filter(|r| {
                    r["area_code"] == unit.area_code
                        && r["period_start"] == period.start
                        && r["period_end"] == period.end
                })
                .collect();
            let es: Vec<_> = exposures
                .iter()
                .filter(|r| {
                    r["area_code"] == unit.area_code
                        && r["period_start"] == period.start
                        && r["period_end"] == period.end
                })
                .collect();
            ensure!(
                ys.len() <= 1 && es.len() <= 1,
                "ambiguous panel row selection"
            );
            if ys.is_empty() || es.is_empty() {
                reasons.insert("incomplete_balanced_panel".into());
                missing.push(json!({"area_code":unit.area_code,"period":period.label,"reason":"missing_outcome_or_exposure_row"}));
                incomplete = true;
                continue;
            }
            let y = ys[0];
            let e = es[0];
            if y["observation_window_type"] != "annual"
                || y["window_dependency"] != "nonoverlapping"
            {
                reasons.insert("nonindependent_or_nonannual_outcome_windows".into());
            }
            if y["value_unit"] != d.effect_unit {
                reasons.insert("outcome_units_disagree_with_estimand".into());
            }
            if !matches!(text(y, "value_status"), "observed" | "estimated")
                || y["value"].as_f64().is_none()
            {
                reasons.insert("outcome_missing_or_suppressed".into());
                missing.push(json!({"area_code":unit.area_code,"period":period.label,"reason":y["value_status"]}));
                incomplete = true;
                continue;
            }
            seen_definitions.insert((
                text(y, "outcome_definition_version").to_string(),
                text(y, "value_unit").to_string(),
            ));
            let status = text(e, "treatment_status");
            if e["comparison_eligible"] != true {
                reasons.insert("comparison_eligibility_unestablished".into());
            }
            if !matches!(
                status,
                "not_yet_treated" | "treated" | "study_never_treated"
            ) {
                reasons.insert("operational_timing_or_exposure_unknown".into());
            }
            if let (Some(a), Some(b)) = (
                e["treatment_date_lower"].as_str(),
                e["treatment_date_upper"].as_str(),
            ) {
                dates.insert((a.to_string(), b.to_string()));
            }
            let regime = text(e, "coverage_regime");
            seen_regimes.insert((
                regime.to_string(),
                e["regime_bridge_id"].as_str().map(str::to_string),
            ));
            if sensitivity
                .and_then(|s| s.required_coverage_regime.as_deref())
                .is_some_and(|r| r != regime)
            {
                reasons.insert("requested_measurement_regime_unavailable".into());
            }
            let treated = if let Some(threshold) = sensitivity
                .filter(|s| s.kind == "exposure_threshold")
                .and_then(|s| s.threshold)
            {
                if let Some(intensity) = e["intensity"].as_f64() {
                    intensity >= threshold && status == "treated"
                } else {
                    reasons.insert("threshold_exposure_unavailable".into());
                    false
                }
            } else {
                status == "treated"
            };
            if treated && first_treated.is_none() {
                first_treated = Some(period_index + 1);
            }
            if !treated && first_treated.is_some() {
                reasons.insert("nonabsorbing_treatment_or_reversal".into());
            }
            statuses.push(status.to_string());
            values.push((period_index + 1, y["value"].as_f64().unwrap()));
        }
        if dates.len() > 1 {
            reasons.insert("inconsistent_operational_date_support".into());
        }
        if let Some(g) = first_treated {
            if dates.is_empty() {
                reasons.insert("treated_unit_has_no_operational_interval".into());
            }
            if let Some((a, b)) = dates.first() {
                let a = stamp(a)?;
                let b = stamp(b)?;
                let containing: Vec<_> = d
                    .periods
                    .iter()
                    .enumerate()
                    .filter_map(|(i, p)| {
                        let start = stamp(&p.start).ok()?;
                        let end = stamp(&p.end).ok()?;
                        (a >= start && a < end && b <= end && a < b).then_some(i + 1)
                    })
                    .collect();
                if containing.len() != 1 {
                    reasons.insert("interval_censored_treatment_cohort".into());
                } else if sensitivity.is_none_or(|s| s.kind != "exposure_threshold")
                    && containing[0] != g
                {
                    reasons.insert("declared_cohort_disagrees_with_operational_period".into());
                }
            }
        } else if statuses.iter().any(|s| s != "study_never_treated") {
            reasons.insert("never_treated_inventory_not_established".into());
        }
        if sensitivity.is_some_and(|s| s.kind == "exposure_threshold")
            && first_treated != actual_first_treated
        {
            reasons.insert("threshold_changes_first_exposure_requires_separate_design".into());
        }
        let shift = sensitivity
            .filter(|s| s.kind == "placebo_timing")
            .map_or(0, |s| s.shift_periods);
        let shifted = first_treated.map(|g| g as i64 + shift);
        if shifted.is_some_and(|g| g <= 0 || g > estimation_period_count as i64) {
            reasons.insert("shifted_treatment_outside_study_window".into());
        }
        let g = shifted.map_or(0, |v| v.max(0) as usize);
        if g > 0 {
            cohorts.insert(g);
            let pre = g.saturating_sub(1 + d.anticipation);
            let post = estimation_period_count.saturating_add(1).saturating_sub(g);
            if pre < d.minimum_pre_periods {
                reasons.insert("insufficient_pre_periods".into());
            }
            if post < d.minimum_post_periods {
                reasons.insert("insufficient_post_periods".into());
            }
            if let Some(lag) = sensitivity.filter(|s| s.kind == "outcome_lag") {
                // A lag sensitivity selects later event horizons from the
                // original fit. Actual cohorts, clean baselines and controls
                // remain unchanged; no no-early-effect assumption is invented.
                if post.saturating_sub(lag.shift_periods as usize) < d.minimum_post_periods {
                    reasons.insert("insufficient_delayed_post_periods".into());
                }
            }
        }
        composition.push(json!({"unit_id":unit_index+1,"area_code":unit.area_code,"cluster_id":clusters[&unit.cluster_id],"cluster_label":unit.cluster_id,"cohort":g,"actual_cohort":actual_first_treated.unwrap_or(0),"weight":unit.weight}));
        if !incomplete {
            for (time, value) in values
                .into_iter()
                .filter(|(time, _)| *time <= estimation_period_count)
            {
                rows.push(json!({"unit_id":unit_index+1,"time":time,"cohort":g,"value":value,"cluster_id":clusters[&unit.cluster_id],"weight":unit.weight}));
            }
        }
    }
    if seen_definitions.len() != 1 {
        reasons.insert("incompatible_outcome_definitions_or_units".into());
    }
    let regimes: BTreeSet<_> = seen_regimes.iter().map(|(r, _)| r).collect();
    if regimes.len() > 1 {
        reasons.insert("coverage_measurement_regimes_not_comparable".into());
    }
    if clusters.len() < d.minimum_clusters {
        reasons.insert("too_few_independent_clusters".into());
    }
    let mut assignment_clusters = BTreeMap::<u64, BTreeSet<u64>>::new();
    for unit in &composition {
        assignment_clusters
            .entry(unit["cluster_id"].as_u64().unwrap())
            .or_default()
            .insert(unit["cohort"].as_u64().unwrap());
    }
    if assignment_clusters
        .values()
        .any(|cohorts| cohorts.len() > 1)
    {
        reasons.insert("assignment_cluster_crosses_treatment_cohorts".into());
    }
    if cohorts.is_empty() {
        reasons.insert("no_verified_treated_cohort".into());
    }
    for g in &cohorts {
        let treated: BTreeSet<_> = composition
            .iter()
            .filter(|u| u["cohort"] == *g)
            .map(|u| u["cluster_id"].as_u64().unwrap())
            .collect();
        if treated.len() < d.minimum_treated_clusters {
            reasons.insert("too_few_treated_clusters".into());
        }
        for t in *g..=estimation_period_count {
            let controls: BTreeSet<_> = composition
                .iter()
                .filter(|u| {
                    let ug = u["cohort"].as_u64().unwrap() as usize;
                    ug == 0 || (d.control_group == "notyettreated" && ug > t + d.anticipation)
                })
                .map(|u| u["cluster_id"].as_u64().unwrap())
                .collect();
            if controls.len() < d.minimum_control_clusters {
                reasons.insert("no_or_insufficient_eligible_control_clusters".into());
            }
        }
    }
    Ok(Assessment {
        status: if reasons.is_empty() {
            "eligible_under_prespecified_assumptions"
        } else {
            "not_estimable"
        }
        .into(),
        reasons: reasons.into_iter().collect(),
        rows,
        n_units: composition.len(),
        n_clusters: clusters.len(),
        n_cohorts: cohorts.len(),
        source_kind: actual_source_kind.into(),
        composition,
        missingness: missing,
        estimation_periods: d.periods[..estimation_period_count].to_vec(),
    })
}

pub(crate) fn estimate_native(ctx: &Context, d: &Design, a: &Assessment) -> Result<Value> {
    ensure!(
        a.reasons.is_empty(),
        "estimator cannot run on ineligible data"
    );
    let input = json!({"schema_version":"outcomes-estimator-1","rows":a.rows,"options":{"control_group":d.control_group,"anticipation":d.anticipation,"base_period":"universal","bootstrap_iterations":d.bootstrap_iterations,"seed":d.seed,"alpha":d.alpha,"inference":d.inference}});
    let output = run_tool(
        ctx.tool("outcomes_python")?,
        &[
            "-I".into(),
            "-B".into(),
            ctx.tool("outcomes_estimator")?
                .to_string_lossy()
                .into_owned(),
        ],
        Some(&serde_json::to_vec(&input)?),
    )?;
    let value = contracts::parse_json(&output)?;
    ensure!(
        value["status"] == "ok" && value["schema_version"] == "outcomes-estimator-1",
        "outcome estimator returned an invalid status"
    );
    ensure!(
        value["estimator"]["package"] == "moderndid" && value["estimator"]["version"] == "0.4.1",
        "unqualified outcome estimator version"
    );
    ensure!(
        value["support"]["n_units"] == a.n_units
            && value["support"]["n_clusters"] == a.n_clusters
            && value["support"]["n_cohorts"] == a.n_cohorts,
        "estimator changed independent panel support"
    );
    Ok(value)
}

fn diagnostics_receipt(
    source_kind: &str,
    native: Option<&Value>,
    design_sha256: &str,
    panel_sha256: &str,
    eligibility_sha256: &str,
    sensitivities: &[Value],
) -> Value {
    json!({
        "schema_version":"outcomes-diagnostics-1",
        "assessment_status":if native.is_some(){"identified_under_assumptions"}else{"not_estimable"},
        "design_manifest_sha256":design_sha256,
        "panel_sha256":panel_sha256,
        "eligibility_sha256":eligibility_sha256,
        "source_kind":source_kind,
        "no_empirical_claim":native.is_none() || source_kind == "synthetic",
        "pretrend":native.map(|v|v["pretrend"].clone()),
        "event_time_composition":native.map(|v|v["dynamic"].clone()),
        "estimator_warnings":native.map_or(json!([]),|v|v["warnings"].clone()),
        "sensitivities":sensitivities,
        "interpretation":"A non-estimable result is not a demonstrated null effect. No suppressed value is reconstructed; independent units and clusters are counted once."
    })
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    let file = ctx.resolve_parameter_file(&p.design)?;
    let value = contracts::read_json(&file.path)?;
    let d: Design = serde_json::from_value(value.clone())?;
    validate_design(&d)?;
    let definitions = p.outcomes_contracts["designs"]
        .as_array()
        .context("outcome design registrations missing")?;
    ensure!(
        definitions
            .iter()
            .filter(|x| x["design_id"] == d.design_id
                && x["design_manifest_sha256"] == file.sha256
                && x["definition"] == value)
            .count()
            == 1,
        "external design is not exactly registered in the producer manifest"
    );
    let bundle = panel_bundle(ctx, &p.panel)?;
    let a = assess(&bundle, &d, None)?;
    fs::write(ctx.output.join("design.json"), fs::read(&file.path)?)?;
    let mut eligibility = serde_json::to_value(&a)?;
    eligibility.as_object_mut().unwrap().remove("rows");
    eligibility["schema_version"] = json!("outcomes-eligibility-1");
    eligibility["design_manifest_sha256"] = json!(file.sha256);
    eligibility["panel_sha256"] = json!(p.panel.sha256);
    eligibility["synthetic_data_are_not_empirical_evidence"] = json!(d.source_kind == "synthetic");
    eligibility["assumptions"] = json!(d.assumptions);
    fs::write(
        ctx.output.join("outcomes-eligibility.json"),
        serde_json::to_vec_pretty(&eligibility)?,
    )?;
    let mut estimates = Vec::new();
    let native = if a.reasons.is_empty() {
        Some(estimate_native(ctx, &d, &a)?)
    } else {
        None
    };
    if let Some(native) = &native {
        fs::write(
            ctx.output.join("estimator-result.json"),
            serde_json::to_vec_pretty(native)?,
        )?;
        for (group, aggregation) in [
            ("group_time", "group_time"),
            ("dynamic", "cohort_weighted_event_time"),
        ] {
            for result in native[group]
                .as_array()
                .context("estimator result rows absent")?
            {
                // Universal-reference rows are not treatment effects with statistical intervals.
                if result["estimate_status"] == "normalized_reference" {
                    continue;
                }
                let effect = result["estimate"]
                    .as_f64()
                    .context("estimator effect is unavailable")?;
                let se = result["standard_error"]
                    .as_f64()
                    .context("estimator uncertainty is unavailable")?;
                let low = result["ci_low"]
                    .as_f64()
                    .context("estimator lower interval unavailable")?;
                let high = result["ci_high"]
                    .as_f64()
                    .context("estimator upper interval unavailable")?;
                ensure!(
                    [effect, se, low, high].iter().all(|x| x.is_finite())
                        && se >= 0.0
                        && low <= high,
                    "invalid estimator numerical result"
                );
                let mut row = ctx.row("event_study_estimate", None)?;
                for (k, v) in [
                    ("design_id", d.design_id.as_str()),
                    ("area_type", d.area_type.as_str()),
                    ("geography_version", d.geography_version.as_str()),
                    ("outcome_id", d.outcome_id.as_str()),
                    (
                        "outcome_definition_version",
                        d.outcome_definition_version.as_str(),
                    ),
                    ("measure_type", d.measure_type.as_str()),
                    ("subgroup_id", d.subgroup_id.as_str()),
                    ("estimand_id", d.estimand_id.as_str()),
                    ("aggregation_id", aggregation),
                    ("event_time_unit", d.event_time_unit.as_str()),
                    ("effect_unit", d.effect_unit.as_str()),
                ] {
                    if contracts::schema()["$defs"]["event_study_estimate"]["properties"]
                        .get(k)
                        .is_some()
                    {
                        row.insert(k.into(), json!(v));
                    }
                }
                row.insert(
                    "cohort_id".into(),
                    json!(if group == "group_time" {
                        result["cohort"].to_string()
                    } else {
                        "__pooled__".into()
                    }),
                );
                row.insert("event_time".into(), result["event_time"].clone());
                for (k, v) in [
                    ("effect", effect),
                    ("standard_error", se),
                    ("interval_lower", low),
                    ("interval_upper", high),
                    ("interval_level", 1.0 - d.alpha),
                ] {
                    row.insert(k.into(), json!(v));
                    row.insert(format!("{k}_status"), json!("estimated"));
                }
                for k in ["n_units", "n_clusters", "n_cohorts"] {
                    let v = result[k]
                        .as_u64()
                        .context("estimator per-cell support missing")?;
                    row.insert(k.into(), json!(v));
                    row.insert(format!("{k}_status"), json!("observed"));
                }
                row.insert(
                    "assessment_status".into(),
                    json!("identified_under_assumptions"),
                );
                row.insert("estimator_name".into(), json!("moderndid.att_gt"));
                row.insert("estimator_version".into(), json!("0.4.1"));
                row.insert(
                    "uncertainty_type".into(),
                    json!(if d.inference == "multiplier_bootstrap" {
                        "simultaneous_cluster_multiplier_bootstrap"
                    } else {
                        "pointwise_cluster_robust_analytical"
                    }),
                );
                row.insert(
                    "cluster_definition_id".into(),
                    json!(format!("{}:frozen-assignment-clusters", d.design_id)),
                );
                row.insert(
                    "diagnostics_receipt_uri".into(),
                    json!("outcomes-diagnostics.json"),
                );
                row.insert(
                    "validation_receipt_uri".into(),
                    json!("outcomes-eligibility.json"),
                );
                row.insert("design_manifest_sha256".into(), json!(file.sha256));
                row.insert("limitations".into(),json!(if d.source_kind=="synthetic"{"Synthetic qualification only; no empirical effect or policy inference. Cluster dependence and design assumptions are explicit."}else{"Conditional group-time ATT under prespecified assumptions; selective rollout, pandemic/billing changes, migration, workforce, fixed broadband and spillovers may confound interpretation. Passing pretrend diagnostics does not prove parallel trends."}));
                row.insert("feature_source_hashes".into(),json!(contracts::rows(&bundle,"source_release").iter().filter(|s|s["receipt_status"]=="verified_asset").map(|s|json!({"source_release_id":s["source_release_id"],"sha256":s["sha256"]})).collect::<Vec<_>>()));
                estimates.push(Value::Object(row));
            }
        }
    }
    let mut sensitivities = Vec::new();
    for s in &d.sensitivities {
        let check = assess(&bundle, &d, Some(s))?;
        let result = if check.reasons.is_empty() {
            let mut result = estimate_native(ctx, &d, &check)?;
            if s.kind == "outcome_lag" {
                let delayed: Vec<_> = result["dynamic"]
                    .as_array()
                    .context("lag sensitivity has no dynamic result")?
                    .iter()
                    .filter(|row| {
                        row["event_time"]
                            .as_i64()
                            .is_some_and(|e| e >= s.shift_periods)
                    })
                    .cloned()
                    .collect();
                result["delayed_dynamic"] = json!(delayed);
                result["horizon_restriction"] = json!({
                    "kind":"delayed_event_horizons",
                    "minimum_event_time":s.shift_periods,
                    "minimum_delayed_post_periods_per_cohort":d.minimum_post_periods,
                    "actual_treatment_timing":"unchanged",
                    "baseline_and_control_eligibility":"unchanged",
                    "cohort_composition":"reported_separately_at_each_event_time"
                });
            }
            Some(result)
        } else {
            None
        };
        sensitivities.push(json!({"id":s.id,"kind":s.kind,"specification":s,"status":check.status,"reasons":check.reasons,"n_units":check.n_units,"n_clusters":check.n_clusters,"n_cohorts":check.n_cohorts,"estimation_periods":check.estimation_periods,"composition":check.composition,"result":result}));
    }
    let diagnostics = diagnostics_receipt(
        &d.source_kind,
        native.as_ref(),
        &file.sha256,
        &p.panel.sha256,
        &sha256_file(&ctx.output.join("outcomes-eligibility.json"))?,
        &sensitivities,
    );
    fs::write(
        ctx.output.join("outcomes-diagnostics.json"),
        serde_json::to_vec_pretty(&diagnostics)?,
    )?;
    ctx.write_table("event_study_estimate", estimates)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unavailable_public_diagnostics_make_no_empirical_claim() {
        let unavailable =
            diagnostics_receipt("public", None, "design", "panel", "eligibility", &[]);
        assert_eq!(unavailable["assessment_status"], "not_estimable");
        assert_eq!(unavailable["source_kind"], "public");
        assert_eq!(unavailable["no_empirical_claim"], true);
        assert!(unavailable["pretrend"].is_null());
        assert!(unavailable["event_time_composition"].is_null());
        assert_eq!(unavailable["estimator_warnings"], json!([]));
        let native =
            json!({"pretrend":{"status":"available"},"dynamic":[],"warnings":["retained warning"]});
        let synthetic = diagnostics_receipt(
            "synthetic",
            Some(&native),
            "design",
            "panel",
            "eligibility",
            &[],
        );
        assert_eq!(
            synthetic["assessment_status"],
            "identified_under_assumptions"
        );
        assert_eq!(synthetic["no_empirical_claim"], true);
        assert_eq!(synthetic["estimator_warnings"], native["warnings"]);
        let public = diagnostics_receipt(
            "public",
            Some(&native),
            "design",
            "panel",
            "eligibility",
            &[],
        );
        assert_eq!(public["no_empirical_claim"], false);
        assert_eq!(public["pretrend"], native["pretrend"]);
    }

    fn fixture() -> (Value, Design) {
        let periods: Vec<_> = (2010..2020)
            .map(|y| Period {
                start: format!("{y}-07-01T00:00:00Z"),
                end: format!("{}-07-01T00:00:00Z", y + 1),
                label: format!("{y}/{}", y + 1),
            })
            .collect();
        let units: Vec<_> = (0..30)
            .map(|i| Unit {
                area_code: format!("AREA{i:02}"),
                cluster_id: format!("CLUSTER{i:02}"),
                weight: 1.0,
            })
            .collect();
        let assumptions = [
            "parallel_trends",
            "selective_rollout",
            "pandemic_and_billing",
            "migration_and_workforce",
            "affordability_and_fixed_broadband",
            "spillovers",
            "indigenous_governance",
            "patient_residence",
        ]
        .into_iter()
        .map(|k| {
            (
                k.into(),
                "Authored synthetic qualification; not an empirical assumption test.".into(),
            )
        })
        .collect();
        let sensitivities = [
            "placebo_timing",
            "outcome_lag",
            "exposure_threshold",
            "spillover_exclusion",
            "geography",
            "measurement_regime",
            "standardisation",
        ]
        .into_iter()
        .map(|k| Sensitivity {
            id: k.into(),
            kind: k.into(),
            shift_periods: if k == "placebo_timing" {
                -1
            } else if k == "outcome_lag" {
                1
            } else {
                0
            },
            threshold: (k == "exposure_threshold").then_some(1.0),
            excluded_area_codes: if k == "spillover_exclusion" {
                vec!["AREA00".into()]
            } else {
                vec![]
            },
            alternative_outcome_id: None,
            alternative_definition_version: None,
            alternative_measure_type: None,
            required_coverage_regime: None,
            rationale: "Prespecified sensitivity qualification".into(),
        })
        .collect();
        let d = Design {
            schema_version: "outcomes-design-0.1.0".into(),
            design_id: "synthetic_production_gate_v1".into(),
            qualification_kind: "production".into(),
            source_kind: "synthetic".into(),
            area_type: "SA3".into(),
            geography_version: "ASGS2021".into(),
            outcome_id: "synthetic_outcome".into(),
            outcome_definition_version: "v1".into(),
            measure_type: "count".into(),
            subgroup_id: "all_persons".into(),
            exposure_definition_version: "operational_sites_v1".into(),
            network_scope_id: "synthetic_network_v1".into(),
            event_time_unit: "years".into(),
            estimand_id: "commissioning_policy_att_v1".into(),
            effect_unit: "events".into(),
            minimum_pre_periods: 3,
            minimum_post_periods: 2,
            minimum_clusters: 20,
            minimum_treated_clusters: 5,
            minimum_control_clusters: 5,
            control_group: "nevertreated".into(),
            anticipation: 0,
            treatment_alignment: "period_containing_verified_operation".into(),
            inference: "analytical".into(),
            bootstrap_iterations: 199,
            seed: 42,
            alpha: 0.05,
            periods,
            units,
            assumptions,
            sensitivities,
        };
        let mut outcomes = Vec::new();
        let mut exposures = Vec::new();
        for (i, u) in d.units.iter().enumerate() {
            let g = if i < 10 {
                5
            } else if i < 20 {
                6
            } else {
                0
            };
            for (t, p) in d.periods.iter().enumerate() {
                outcomes.push(json!({"area_type":d.area_type,"area_code":u.area_code,"geography_version":d.geography_version,"outcome_id":d.outcome_id,"outcome_definition_version":d.outcome_definition_version,"measure_type":d.measure_type,"subgroup_id":d.subgroup_id,"period_start":p.start,"period_end":p.end,"observation_window_type":"annual","window_dependency":"nonoverlapping","value":100.0+i as f64+10.0*t as f64,"value_status":"observed","value_unit":"events"}));
                exposures.push(json!({"area_type":d.area_type,"area_code":u.area_code,"geography_version":d.geography_version,"exposure_definition_version":d.exposure_definition_version,"network_scope_id":d.network_scope_id,"period_start":p.start,"period_end":p.end,"comparison_eligible":true,"treatment_status":if g==0{"study_never_treated"}else if t+1>=g{"treated"}else{"not_yet_treated"},"treatment_date_lower":if g>0{json!(format!("{}-07-02T00:00:00Z",2009+g))}else{Value::Null},"treatment_date_upper":if g>0{json!(format!("{}-07-03T00:00:00Z",2009+g))}else{Value::Null},"coverage_regime":"carrier_legacy","regime_bridge_id":null,"intensity":if g>0&&t+1>=g{1.0}else{0.0}}));
            }
        }
        (
            json!({"tables":{"source_release":{"rows":[{"access_status":"synthetic"}]},"outcome_panel":{"rows":outcomes},"exposure_panel":{"rows":exposures}}}),
            d,
        )
    }

    #[test]
    fn integral_design_spellings_preserve_the_typed_design_and_assessment() {
        let (bundle, design) = fixture();
        let original = serde_json::to_value(&design).unwrap();
        let mut decimal = original.clone();
        for field in [
            "minimum_pre_periods",
            "minimum_post_periods",
            "minimum_clusters",
            "minimum_treated_clusters",
            "minimum_control_clusters",
            "anticipation",
            "bootstrap_iterations",
            "seed",
        ] {
            decimal[field] = json!(original[field].as_u64().unwrap() as f64);
        }
        for sensitivity in decimal["sensitivities"].as_array_mut().unwrap() {
            sensitivity["shift_periods"] =
                json!(sensitivity["shift_periods"].as_i64().unwrap() as f64);
        }
        let parsed: Design = serde_json::from_value(decimal.clone()).unwrap();
        validate_design(&parsed).unwrap();
        assert_eq!(serde_json::to_value(&parsed).unwrap(), original);
        assert_eq!(
            serde_json::to_value(assess(&bundle, &parsed, None).unwrap()).unwrap(),
            serde_json::to_value(assess(&bundle, &design, None).unwrap()).unwrap()
        );
        // Deserializing the typed copy must not normalize the raw registration.
        assert!(decimal["minimum_pre_periods"].is_f64());
        let exponent = serde_json::to_string(&original)
            .unwrap()
            .replace("\"minimum_pre_periods\":3", "\"minimum_pre_periods\":3e0")
            .replace("\"shift_periods\":-1", "\"shift_periods\":-1e0")
            .replace("\"shift_periods\":1", "\"shift_periods\":1e0");
        let parsed: Design = serde_json::from_str(&exponent).unwrap();
        assert_eq!(serde_json::to_value(parsed).unwrap(), original);
    }

    #[test]
    fn integral_design_numbers_preserve_full_width_tokens_and_reject_bad_bounds() {
        #[derive(Deserialize)]
        struct Unsigned(#[serde(deserialize_with = "deserialize_integral_u64")] u64);
        #[derive(Deserialize)]
        struct Signed(#[serde(deserialize_with = "deserialize_integral_i64")] i64);
        assert_eq!(
            serde_json::from_str::<Unsigned>("18446744073709551615")
                .unwrap()
                .0,
            u64::MAX
        );
        assert_eq!(
            serde_json::from_str::<Signed>("9223372036854775807")
                .unwrap()
                .0,
            i64::MAX
        );
        assert_eq!(
            serde_json::from_str::<Signed>("-9223372036854775808")
                .unwrap()
                .0,
            i64::MIN
        );
        assert_eq!(
            serde_json::from_str::<Unsigned>("18446744073709549568.0")
                .unwrap()
                .0,
            u64::MAX - 2047
        );
        assert_eq!(
            serde_json::from_str::<Signed>("-9223372036854775808.0")
                .unwrap()
                .0,
            i64::MIN
        );
        for input in ["1.5", "true", "null", "\"1\"", "[]", "{}", "1e400"] {
            assert!(serde_json::from_str::<Unsigned>(input).is_err(), "{input}");
            assert!(serde_json::from_str::<Signed>(input).is_err(), "{input}");
        }
        for input in ["-1", "-1.0", "18446744073709551616.0"] {
            assert!(serde_json::from_str::<Unsigned>(input).is_err(), "{input}");
        }
        for input in [
            "9223372036854775808",
            "9223372036854775808.0",
            "-9223372036854777856.0",
        ] {
            assert!(serde_json::from_str::<Signed>(input).is_err(), "{input}");
        }
        for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let number = de::value::F64Deserializer::<de::value::Error>::new(value);
            assert!(deserialize_integral_u64(number).is_err());
            let number = de::value::F64Deserializer::<de::value::Error>::new(value);
            assert!(deserialize_integral_i64(number).is_err());
        }
        let mut value = serde_json::to_value(fixture().1).unwrap();
        value["seed"] = json!(u64::MAX);
        assert_eq!(
            serde_json::from_value::<Design>(value).unwrap().seed,
            u64::MAX
        );
    }

    #[test]
    fn integral_design_spellings_cannot_weaken_existing_gates() {
        let original = serde_json::to_value(fixture().1).unwrap();
        for (field, too_small) in [
            ("minimum_pre_periods", 2.0),
            ("minimum_post_periods", 1.0),
            ("minimum_clusters", 19.0),
            ("minimum_treated_clusters", 4.0),
            ("minimum_control_clusters", 4.0),
            ("bootstrap_iterations", 198.0),
        ] {
            let mut value = original.clone();
            value[field] = json!(too_small);
            let design: Design = serde_json::from_value(value).unwrap();
            assert!(validate_design(&design).is_err(), "{field}");
        }
        for field in [
            "minimum_pre_periods",
            "minimum_post_periods",
            "minimum_clusters",
            "minimum_treated_clusters",
            "minimum_control_clusters",
            "anticipation",
            "bootstrap_iterations",
            "seed",
        ] {
            for invalid in [json!(-1), json!(3.5), json!(true), json!(2_f64.powi(64))] {
                let mut value = original.clone();
                value[field] = invalid;
                assert!(serde_json::from_value::<Design>(value).is_err(), "{field}");
            }
        }
        for (index, shift) in [(0, 0.0), (0, -10.0), (1, 0.0), (1, 10.0)] {
            let mut value = original.clone();
            value["sensitivities"][index]["shift_periods"] = json!(shift);
            let design: Design = serde_json::from_value(value).unwrap();
            assert!(validate_design(&design).is_err());
        }
    }

    #[test]
    fn enlarged_panel_qualifies_by_independent_units_not_rows() {
        let (b, d) = fixture();
        let a = assess(&b, &d, None).unwrap();
        assert!(a.reasons.is_empty(), "{:?}", a.reasons);
        assert_eq!(
            (a.rows.len(), a.n_units, a.n_clusters, a.n_cohorts),
            (300, 30, 30, 2)
        );
    }
    #[test]
    fn missing_operational_dates_cannot_become_a_causal_null() {
        let (mut b, d) = fixture();
        for r in b["tables"]["exposure_panel"]["rows"]
            .as_array_mut()
            .unwrap()
        {
            r["treatment_status"] = json!("unknown");
            r["comparison_eligible"] = Value::Null;
            r["treatment_date_lower"] = Value::Null;
            r["treatment_date_upper"] = Value::Null;
        }
        let a = assess(&b, &d, None).unwrap();
        assert_eq!(a.status, "not_estimable");
        assert!(
            a.reasons
                .contains(&"operational_timing_or_exposure_unknown".into())
        );
        assert!(a.reasons.contains(&"no_verified_treated_cohort".into()));
    }
    #[test]
    fn suppressed_value_is_not_zero_or_an_interpolation() {
        let (mut b, d) = fixture();
        let r = &mut b["tables"]["outcome_panel"]["rows"][0];
        r["value"] = Value::Null;
        r["value_status"] = json!("suppressed");
        let a = assess(&b, &d, None).unwrap();
        assert!(a.reasons.contains(&"outcome_missing_or_suppressed".into()));
        assert_eq!(a.missingness[0]["reason"], "suppressed");
        assert_eq!(a.rows.len(), 290);
    }
    #[test]
    fn nonabsorbing_treatment_and_uncertain_cohort_fail() {
        let (mut b, d) = fixture();
        b["tables"]["exposure_panel"]["rows"][8]["treatment_status"] = json!("not_yet_treated");
        let a = assess(&b, &d, None).unwrap();
        assert!(
            a.reasons
                .contains(&"nonabsorbing_treatment_or_reversal".into())
        );
        let (mut b, d) = fixture();
        for r in b["tables"]["exposure_panel"]["rows"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .take(10)
        {
            r["treatment_date_upper"] = json!("2016-07-01T00:00:00Z");
        }
        assert!(
            assess(&b, &d, None)
                .unwrap()
                .reasons
                .contains(&"interval_censored_treatment_cohort".into())
        );
    }
    #[test]
    fn no_controls_or_many_rows_in_few_clusters_fail() {
        let (b, mut d) = fixture();
        d.units.truncate(20);
        assert!(
            assess(&b, &d, None)
                .unwrap()
                .reasons
                .contains(&"no_or_insufficient_eligible_control_clusters".into())
        );
        let (b, mut d) = fixture();
        for u in &mut d.units {
            u.cluster_id = "one_cluster".into();
        }
        let a = assess(&b, &d, None).unwrap();
        assert_eq!(a.n_clusters, 1);
        assert!(a.reasons.contains(&"too_few_independent_clusters".into()));
    }
    #[test]
    fn overlapping_windows_and_measurement_breaks_do_not_pool() {
        let (mut b, d) = fixture();
        b["tables"]["outcome_panel"]["rows"][0]["window_dependency"] = json!("overlapping");
        b["tables"]["exposure_panel"]["rows"][1]["coverage_regime"] = json!("acma_2026");
        let a = assess(&b, &d, None).unwrap();
        assert!(
            a.reasons
                .contains(&"nonindependent_or_nonannual_outcome_windows".into())
        );
        assert!(
            a.reasons
                .contains(&"coverage_measurement_regimes_not_comparable".into())
        );
    }
    #[test]
    fn frozen_units_and_time_are_required() {
        let (b, mut d) = fixture();
        d.units.push(d.units[0].clone());
        assert!(assess(&b, &d, None).is_err());
        let (b, mut d) = fixture();
        d.periods[2].start = d.periods[1].start.clone();
        assert!(assess(&b, &d, None).is_err());
        let (b, mut d) = fixture();
        d.minimum_pre_periods = 2;
        assert!(assess(&b, &d, None).is_err());
    }
    #[test]
    fn arithmetic_permission_is_never_production_eligibility() {
        let (b, mut d) = fixture();
        d.qualification_kind = "synthetic_arithmetic".into();
        d.minimum_pre_periods = 0;
        d.minimum_post_periods = 0;
        assert!(
            assess(&b, &d, None)
                .unwrap()
                .reasons
                .contains(&"numerical_reference_is_not_production_permission".into())
        );
        d.source_kind = "public".into();
        assert!(assess(&b, &d, None).is_err());
    }
    #[test]
    fn sensitivities_keep_prespecified_support_and_record_missing_alternatives() {
        let (b, d) = fixture();
        let placebo = assess(&b, &d, Some(&d.sensitivities[0])).unwrap();
        assert!(
            placebo
                .reasons
                .contains(&"insufficient_post_periods".into())
        );
        assert_eq!(placebo.composition[0]["cohort"], 4);
        assert_eq!(placebo.estimation_periods.len(), 4);
        assert!(
            placebo
                .rows
                .iter()
                .all(|row| row["time"].as_u64().unwrap() <= 4)
        );
        let excluded = assess(&b, &d, Some(&d.sensitivities[3])).unwrap();
        assert!(excluded.reasons.is_empty());
        assert_eq!(excluded.n_units, 29);
        let unavailable = assess(&b, &d, Some(&d.sensitivities[6])).unwrap();
        assert!(
            unavailable
                .reasons
                .contains(&"alternative_standardisation_unavailable".into())
        );
    }

    #[test]
    fn excluding_units_is_not_an_alternative_native_geography() {
        let (b, mut d) = fixture();
        d.sensitivities[4].excluded_area_codes = vec![d.units[0].area_code.clone()];
        let geographic = assess(&b, &d, Some(&d.sensitivities[4])).unwrap();
        assert!(
            geographic
                .reasons
                .contains(&"alternative_native_geography_unavailable".into())
        );
        let spillover = assess(&b, &d, Some(&d.sensitivities[3])).unwrap();
        assert!(spillover.reasons.is_empty());
    }

    #[test]
    fn placebo_excludes_actual_and_anticipated_treatment_outcomes() {
        let (mut b, mut d) = fixture();
        d.anticipation = 1;
        d.sensitivities[0].shift_periods = -4;
        for (index, row) in b["tables"]["exposure_panel"]["rows"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .enumerate()
        {
            let unit = index / 10;
            let time = index % 10 + 1;
            let actual = if unit < 10 {
                9
            } else if unit < 20 {
                10
            } else {
                0
            };
            row["treatment_status"] = json!(if actual == 0 {
                "study_never_treated"
            } else if time >= actual {
                "treated"
            } else {
                "not_yet_treated"
            });
            row["treatment_date_lower"] = if actual == 0 {
                Value::Null
            } else {
                json!(format!("{}-07-02T00:00:00Z", 2009 + actual))
            };
            row["treatment_date_upper"] = if actual == 0 {
                Value::Null
            } else {
                json!(format!("{}-07-03T00:00:00Z", 2009 + actual))
            };
        }
        for (index, row) in b["tables"]["outcome_panel"]["rows"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .enumerate()
        {
            if index % 10 + 1 >= 8 {
                row["value"] = json!(999_999.0);
            }
        }
        let a = assess(&b, &d, Some(&d.sensitivities[0])).unwrap();
        assert!(a.reasons.is_empty(), "{:?}", a.reasons);
        assert_eq!(a.estimation_periods.len(), 7);
        assert_eq!(a.rows.len(), 30 * 7);
        assert!(a.rows.iter().all(|row| row["time"].as_u64().unwrap() <= 7));
        assert!(
            a.rows
                .iter()
                .all(|row| row["value"].as_f64().unwrap() < 999_999.0)
        );
        assert_eq!(a.composition[0]["actual_cohort"], 9);
        assert_eq!(a.composition[0]["cohort"], 5);
        assert_eq!(a.composition[10]["actual_cohort"], 10);
        assert_eq!(a.composition[10]["cohort"], 6);
    }

    #[test]
    fn delayed_horizons_keep_clean_baseline_and_controls() {
        let (b, mut d) = fixture();
        let baseline = assess(&b, &d, None).unwrap();
        let lag = assess(&b, &d, Some(&d.sensitivities[1])).unwrap();
        assert!(lag.reasons.is_empty());
        assert_eq!(lag.rows, baseline.rows);
        assert_eq!(lag.composition, baseline.composition);
        assert_eq!(lag.composition[0]["cohort"], 5);
        d.sensitivities[1].shift_periods = 4;
        let too_late = assess(&b, &d, Some(&d.sensitivities[1])).unwrap();
        assert!(
            too_late
                .reasons
                .contains(&"insufficient_delayed_post_periods".into())
        );
        assert_eq!(too_late.rows, baseline.rows);
    }

    #[test]
    fn invalid_timing_sensitivities_cannot_be_silent_noops_or_overflow() {
        let (_, mut d) = fixture();
        d.sensitivities[0].shift_periods = 0;
        assert!(validate_design(&d).is_err());
        let (_, mut d) = fixture();
        d.sensitivities[1].shift_periods = -1;
        assert!(validate_design(&d).is_err());
        let (_, mut d) = fixture();
        d.sensitivities[0].shift_periods = i64::MIN;
        assert!(validate_design(&d).is_err());
        let (_, mut d) = fixture();
        d.anticipation = usize::MAX;
        assert!(validate_design(&d).is_err());
        let (_, mut d) = fixture();
        d.sensitivities[2].threshold = None;
        assert!(validate_design(&d).is_err());
    }

    #[test]
    fn sensitivities_cannot_bypass_the_declared_effect_unit() {
        let (b, mut d) = fixture();
        d.effect_unit = "unregistered_measure_unit".into();
        assert!(
            assess(&b, &d, None)
                .unwrap()
                .reasons
                .contains(&"outcome_units_disagree_with_estimand".into())
        );
        for sensitivity in &d.sensitivities {
            if sensitivity.alternative_outcome_id.is_none()
                && sensitivity.alternative_definition_version.is_none()
                && sensitivity.alternative_measure_type.is_none()
            {
                assert!(
                    assess(&b, &d, Some(sensitivity))
                        .unwrap()
                        .reasons
                        .contains(&"outcome_units_disagree_with_estimand".into()),
                    "{}",
                    sensitivity.kind
                );
            }
        }
    }

    #[test]
    fn threshold_cannot_relabel_early_exposure_as_an_untreated_baseline() {
        let (mut b, mut d) = fixture();
        d.sensitivities[2].threshold = Some(2.0);
        for (index, row) in b["tables"]["exposure_panel"]["rows"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .enumerate()
        {
            let unit = index / 10;
            let period = index % 10 + 1;
            let first = if unit < 10 {
                5
            } else if unit < 20 {
                6
            } else {
                0
            };
            row["intensity"] = json!(if first == 0 || period < first {
                0.0
            } else if period == first {
                1.0
            } else {
                2.0
            });
        }
        let a = assess(&b, &d, Some(&d.sensitivities[2])).unwrap();
        assert!(
            a.reasons
                .contains(&"threshold_changes_first_exposure_requires_separate_design".into())
        );
        assert_eq!(a.composition[0]["actual_cohort"], 5);
        assert_eq!(a.composition[0]["cohort"], 6);
    }
}
