//! Native-support outcome contracts. Scientific identification belongs to the
//! qualified estimator producer and its external design and validation artifacts.
use crate::contracts::{rows, schema};
pub use crate::indoor_contracts::{HASH_ALGORITHM, definition_bytes, definition_sha256};
use anyhow::{Context, Result, ensure};
use chrono::{DateTime, Duration, FixedOffset, NaiveDate};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::OnceLock,
};

type Index<'a> = BTreeMap<&'a str, &'a Value>;
const IDENTITY: [&str; 4] = [
    "outcome_id",
    "outcome_definition_version",
    "measure_type",
    "subgroup_id",
];
const AREA: [&str; 3] = ["area_type", "area_code", "geography_version"];

fn text<'a>(row: &'a Value, name: &str) -> &'a str {
    row[name].as_str().unwrap_or("")
}
fn array<'a>(row: &'a Value, name: &str) -> &'a [Value] {
    row[name].as_array().map(Vec::as_slice).unwrap_or(&[])
}
fn instant(value: &str) -> Result<DateTime<FixedOffset>> {
    Ok(DateTime::parse_from_rfc3339(value)?)
}
fn known(status: &Value) -> bool {
    status == "observed" || status == "estimated"
}

/// Only the shared typed-JSON encoding is reused; no indoor scientific model,
/// imported indoor output, or RF qualification is required by this track.
pub fn network_scope_id(definition: &Value) -> Result<String> {
    let mut normalized = definition.clone();
    let members = normalized["members"]
        .as_array_mut()
        .context("outcome scope members absent")?;
    let mut sorted: Vec<_> = members
        .iter()
        .map(|member| Ok((definition_bytes(member)?, member.clone())))
        .collect::<Result<_>>()?;
    sorted.sort_by(|a, b| a.0.cmp(&b.0));
    *members = sorted.into_iter().map(|(_, member)| member).collect();
    Ok(format!(
        "outcomes-scope:{}",
        definition_sha256(&normalized)?
    ))
}

pub fn contains_outcomes_contracts(value: &Value) -> bool {
    if value["operation"]
        .as_str()
        .is_some_and(|v| v.starts_with("outcomes-"))
        || value["parameters"].get("outcomes_contracts").is_some()
        || crate::contracts::OUTCOMES_TABLES
            .iter()
            .any(|name| value["tables"].get(*name).is_some())
    {
        return true;
    }
    match value {
        Value::Object(values) => values.values().any(contains_outcomes_contracts),
        Value::Array(values) => values.iter().any(contains_outcomes_contracts),
        _ => false,
    }
}

fn validate_manifest_shape(block: &Value) -> Result<()> {
    static VALIDATOR: OnceLock<jsonschema::Validator> = OnceLock::new();
    let validator = VALIDATOR.get_or_init(|| {
        let definition = json!({"$schema":"https://json-schema.org/draft/2020-12/schema",
            "$defs":schema()["$defs"],"$ref":"#/$defs/outcomes_contract_manifest"});
        jsonschema::options()
            .should_validate_formats(true)
            .build(&definition)
            .expect("embedded outcomes manifest schema")
    });
    let errors: Vec<_> = validator
        .iter_errors(block)
        .take(20)
        .map(|e| e.to_string())
        .collect();
    ensure!(
        errors.is_empty(),
        "outcomes manifest contract: {}",
        errors.join("; ")
    );
    Ok(())
}

struct Support<'a> {
    scopes: Index<'a>,
    exposures: Index<'a>,
    designs: Index<'a>,
}

fn manifest_support<'a>(
    run: &'a Value,
    block: &'a Value,
    bundle: &'a Value,
) -> Result<Support<'a>> {
    validate_manifest_shape(block)?;
    let mut scopes = BTreeMap::new();
    for item in array(block, "network_scopes") {
        let id = text(item, "network_scope_id");
        let definition = &item["definition"];
        ensure!(
            scopes.insert(id, definition).is_none(),
            "duplicate outcome network scope"
        );
        ensure!(
            id == network_scope_id(definition)?,
            "outcome scope membership hash mismatch"
        );
        let members = array(definition, "members");
        if definition["scope_status"] == "not_assessed" {
            ensure!(
                members.is_empty()
                    && definition["aggregation_rule"] == "not_assessed"
                    && definition["retail_wholesale_eligibility"] == "unknown",
                "unassessed outcome scope cannot assert membership"
            );
        } else {
            ensure!(
                !members.is_empty() && definition["aggregation_rule"] != "not_assessed",
                "assessed outcome scope needs members and rule"
            );
            if definition["aggregation_rule"] == "single_member" {
                ensure!(
                    members.len() == 1,
                    "single-member outcome scope has multiple members"
                );
            }
        }
        for member in members {
            ensure!(
                array(run, "inputs")
                    .iter()
                    .any(|input| input["source_release_id"] == member["source_release_id"]),
                "outcome scope source absent from producer inputs"
            );
            ensure!(
                rows(bundle, "coverage_prediction").iter().any(|row| member
                    .as_object()
                    .unwrap()
                    .iter()
                    .all(|(key, value)| &row[key] == value)),
                "outcome scope member does not resolve to exact coverage prediction"
            );
        }
    }
    let mut exposures = BTreeMap::new();
    for definition in array(block, "exposure_definitions") {
        ensure!(
            exposures
                .insert(text(definition, "exposure_definition_version"), definition)
                .is_none(),
            "duplicate outcome exposure definition"
        );
        ensure!(
            instant(text(definition, "study_start"))? < instant(text(definition, "study_end"))?,
            "outcome study window must be nonempty"
        );
        if let (Some(lo), Some(hi)) = (
            definition["intensity_minimum"].as_f64(),
            definition["intensity_maximum"].as_f64(),
        ) {
            ensure!(lo <= hi, "reversed exposure intensity range");
        }
    }
    let mut designs = BTreeMap::new();
    for registration in array(block, "designs") {
        let id = text(registration, "design_id");
        let definition = &registration["definition"];
        ensure!(
            designs.insert(id, registration).is_none(),
            "duplicate outcome design"
        );
        ensure!(
            definition["design_id"] == id,
            "outcome design registration identity mismatch"
        );
        ensure!(
            scopes.contains_key(text(definition, "network_scope_id")),
            "outcome design scope is absent"
        );
        ensure!(
            exposures.contains_key(text(definition, "exposure_definition_version")),
            "outcome design exposure definition is absent"
        );
        let file = &run["parameters"]["design"];
        ensure!(
            !text(file, "path").is_empty()
                && file["sha256"] == registration["design_manifest_sha256"],
            "outcome design must bind the external input bytes"
        );
        if definition["qualification_kind"] == "production" {
            // JSON Schema integer includes decimal/exponent tokens such as
            // 3.0. These bounds are numerical comparisons, not Rust-token casts.
            let pre = definition["minimum_pre_periods"]
                .as_f64()
                .context("minimum pre-period count is not numerical")?;
            let post = definition["minimum_post_periods"]
                .as_f64()
                .context("minimum post-period count is not numerical")?;
            ensure!(
                pre >= 3.0 && post >= 2.0,
                "production design requires at least three pre and two post periods"
            );
        }
    }
    Ok(Support {
        scopes,
        exposures,
        designs,
    })
}

fn source_hashes(row: &Value, run: &Value, sources: &Index<'_>) -> Result<()> {
    let mut observed = BTreeMap::new();
    for feature in array(row, "feature_source_hashes") {
        let id = text(feature, "source_release_id");
        ensure!(
            observed.insert(id, text(feature, "sha256")).is_none(),
            "duplicate outcome feature source"
        );
        let source = sources.get(id).context("outcome feature source absent")?;
        ensure!(
            source["receipt_status"] == "verified_asset"
                && source["analysis_eligibility"] == "eligible",
            "outcome feature source is not admitted"
        );
        ensure!(
            source["sha256"] == feature["sha256"],
            "outcome feature source hash mismatch"
        );
    }
    let expected: BTreeMap<_, _> = array(run, "inputs")
        .iter()
        .map(|input| (text(input, "source_release_id"), text(input, "sha256")))
        .collect();
    ensure!(
        observed == expected && !observed.is_empty(),
        "outcome features must bind the exact contributing input set"
    );
    Ok(())
}

fn bounds(row: &Value, lower: &str, upper: &str) -> Result<()> {
    let lo = row[lower].as_f64();
    let hi = row[upper].as_f64();
    if let (Some(lo), Some(hi)) = (lo, hi) {
        ensure!(lo <= hi, "outcome lower bound exceeds upper bound");
    }
    Ok(())
}

fn validate_outcomes(outcomes: &[Value]) -> Result<()> {
    for row in outcomes {
        let support = AREA
            .iter()
            .map(|field| text(row, field))
            .collect::<Vec<_>>()
            .join("/");
        ensure!(
            row["native_support"] == support,
            "outcome support differs from native geographic key"
        );
        let suppressed = row
            .as_object()
            .unwrap()
            .iter()
            .any(|(key, value)| key.ends_with("_status") && value == "suppressed");
        ensure!(
            !suppressed || row["suppression_reason"].as_str().is_some(),
            "suppressed outcome measure requires a reason"
        );
        for field in ["numerator", "denominator"] {
            if row[format!("{field}_status")] == "observed"
                && let Some(value) = row[field].as_f64()
            {
                ensure!(
                    value.fract() == 0.0,
                    "observed outcome count must be integral"
                );
            }
        }
        if row["measure_type"] == "count" && row["value_status"] == "observed" {
            ensure!(
                row["value"].as_f64().unwrap().fract() == 0.0,
                "observed outcome count must be integral"
            );
        }
        if matches!(
            text(row, "measure_type"),
            "direct_standardised_rate" | "indirect_standardised_rate" | "standardised_ratio"
        ) {
            ensure!(
                row["reference_population_id"].as_str().is_some(),
                "standardised outcome requires its reference population"
            );
        }
        if matches!(text(row, "measure_type"), "crude_rate" | "proportion")
            && !row["value"].is_null()
        {
            ensure!(
                row["rate_multiplier"].as_f64().is_some_and(|v| v > 0.0),
                "outcome rate requires a positive multiplier"
            );
            if let Some(value) = row["denominator"].as_f64() {
                ensure!(value > 0.0, "outcome rate denominator must be positive");
            }
            if row["measure_type"] == "proportion" {
                ensure!(
                    row["value"].as_f64().unwrap() <= row["rate_multiplier"].as_f64().unwrap(),
                    "outcome proportion exceeds its scale"
                );
                if let (Some(n), Some(d)) = (row["numerator"].as_f64(), row["denominator"].as_f64())
                {
                    ensure!(n <= d, "outcome proportion numerator exceeds denominator");
                }
            }
        }
        // Published rounded and standardised values are retained; an equality
        // with the crude numerator/denominator ratio would change the measure.
        bounds(row, "interval_lower", "interval_upper")?;
    }
    // Compare only the same source/definition/stratum. A boundary change may
    // never be disguised as a second independent observation in the same window.
    let mut groups: BTreeMap<Vec<&str>, Vec<&Value>> = BTreeMap::new();
    for row in outcomes {
        let key = ["source_release_id", "area_type", "area_code"]
            .into_iter()
            .chain(IDENTITY)
            .map(|field| text(row, field))
            .collect();
        groups.entry(key).or_default().push(row);
    }
    for group in groups.values() {
        for (index, left) in group.iter().enumerate() {
            for right in &group[index + 1..] {
                let overlap = instant(text(left, "period_start"))?
                    .max(instant(text(right, "period_start"))?)
                    < instant(text(left, "period_end"))?.min(instant(text(right, "period_end"))?);
                if overlap {
                    ensure!(
                        left["geography_version"] == right["geography_version"],
                        "outcome window hides a boundary edition change"
                    );
                    ensure!(
                        [*left, *right]
                            .iter()
                            .all(|row| row["window_dependency"] == "overlapping"
                                && matches!(
                                    text(row, "observation_window_type"),
                                    "rolling" | "multi_year"
                                )),
                        "overlapping outcome windows must retain their dependency"
                    );
                }
            }
        }
    }
    Ok(())
}

#[derive(Clone)]
struct EventInterval {
    lower: DateTime<FixedOffset>,
    upper: DateTime<FixedOffset>,
    precision: String,
}
fn day(value: &str) -> Result<DateTime<FixedOffset>> {
    let date = NaiveDate::parse_from_str(value, "%Y-%m-%d")?;
    instant(&format!("{date}T00:00:00Z"))
}
fn intervention_interval(intervention: &Value) -> Result<Vec<EventInterval>> {
    for event in ["service_start", "commissioned"] {
        let mut intervals = Vec::new();
        if let Some(date) = intervention[format!("{event}_date")].as_str() {
            let lower = day(date)?;
            intervals.push(EventInterval {
                lower,
                upper: lower + Duration::days(1),
                precision: "day".into(),
            });
        }
        for interval in array(intervention, "date_intervals")
            .iter()
            .filter(|item| item["event"] == event)
        {
            intervals.push(EventInterval {
                lower: day(text(interval, "start"))?,
                upper: day(text(interval, "end"))?,
                precision: text(interval, "date_precision").into(),
            });
        }
        if !intervals.is_empty() {
            return Ok(intervals);
        }
    }
    Ok(vec![])
}

fn validate_exposure(row: &Value, support: &Support<'_>, interventions: &Index<'_>) -> Result<()> {
    let definition = support
        .exposures
        .get(text(row, "exposure_definition_version"))
        .context("exposure definition absent")?;
    ensure!(
        support.scopes.contains_key(text(row, "network_scope_id")),
        "exposure network scope absent"
    );
    ensure!(
        row["intensity_unit"] == definition["intensity_unit"],
        "exposure unit differs from definition"
    );
    ensure!(
        instant(text(row, "period_start"))? >= instant(text(definition, "study_start"))?
            && instant(text(row, "period_end"))? <= instant(text(definition, "study_end"))?,
        "exposure period is outside the frozen study window"
    );
    for field in ["intensity", "intensity_lower", "intensity_upper"] {
        if let Some(value) = row[field].as_f64() {
            if let Some(minimum) = definition["intensity_minimum"].as_f64() {
                ensure!(
                    value >= minimum,
                    "exposure intensity below admissible range"
                );
            }
            if let Some(maximum) = definition["intensity_maximum"].as_f64() {
                ensure!(
                    value <= maximum,
                    "exposure intensity above admissible range"
                );
            }
        }
    }
    bounds(row, "intensity_lower", "intensity_upper")?;
    if let (Some(unevaluated), Some(eligible)) = (
        row["unevaluated_population_persons"].as_f64(),
        row["eligible_population_persons"].as_f64(),
    ) {
        ensure!(
            unevaluated <= eligible,
            "unevaluated population exceeds eligible population"
        );
    }
    ensure!(
        known(&row["cohort_status"]) == row["treatment_cohort_id"].is_string(),
        "cohort identity contradicts its status"
    );
    let mut actual = Vec::new();
    for id in array(row, "intervention_ids") {
        let intervention = interventions
            .get(id.as_str().unwrap())
            .context("linked intervention absent")?;
        actual.extend(intervention_interval(intervention)?);
    }
    let lower = row["treatment_date_lower"]
        .as_str()
        .map(instant)
        .transpose()?;
    let upper = row["treatment_date_upper"]
        .as_str()
        .map(instant)
        .transpose()?;
    ensure!(
        lower.is_some() == upper.is_some(),
        "partial treatment date interval"
    );
    if let (Some(lower), Some(upper)) = (lower, upper) {
        ensure!(lower < upper, "empty treatment uncertainty interval");
        ensure!(
            actual.iter().map(|v| v.lower).min() == Some(lower)
                && actual.iter().map(|v| v.upper).min() == Some(upper),
            "treatment timing does not retain actual operational evidence"
        );
        let precisions: BTreeSet<_> = actual
            .iter()
            .filter(|v| v.lower == lower || v.upper == upper)
            .map(|v| v.precision.as_str())
            .collect();
        if precisions.len() == 1 {
            ensure!(
                precisions.contains(text(row, "treatment_date_precision")),
                "treatment precision differs from operational evidence"
            );
        } else {
            ensure!(
                row["treatment_date_precision"] == "unknown",
                "mixed treatment precision must remain unknown"
            );
        }
    } else {
        ensure!(
            row["treatment_date_precision"] == "unknown",
            "absent treatment timing cannot claim precision"
        );
    }
    match text(row, "treatment_status") {
        "treated" | "not_yet_treated" => {
            ensure!(
                definition["treatment_kind"] != "unresolved",
                "unresolved exposure cannot assert a treatment cohort"
            );
            // A measured-coverage-gain producer needs its own qualified timing
            // evidence. Commissioning dates cannot be replaced by category edits.
            ensure!(
                !actual.is_empty() && lower.is_some() && upper.is_some(),
                "funding or cartography does not establish commissioning"
            );
            ensure!(
                row["treatment_cohort_id"].is_string(),
                "known treatment requires an explicit cohort"
            );
            if row["treatment_status"] == "treated" {
                ensure!(
                    upper.unwrap() <= instant(text(row, "period_end"))?,
                    "future commissioning cannot be treated"
                );
            } else {
                ensure!(
                    lower.unwrap() >= instant(text(row, "period_end"))?,
                    "operational intervention cannot be not-yet-treated"
                );
            }
        }
        "study_never_treated" => {
            ensure!(
                row["treatment_cohort_id"].is_null() && row["cohort_status"] == "not_applicable",
                "study-never-treated cohort is not an observed event"
            );
            ensure!(
                actual
                    .iter()
                    .all(|v| v.lower >= instant(text(definition, "study_end")).unwrap()),
                "study-never-treated has an operational event inside the study"
            );
        }
        "unknown" => {
            ensure!(
                row["intensity"].is_null()
                    && row["treatment_cohort_id"].is_null()
                    && row["comparison_eligible"] != true,
                "unknown treatment cannot be zero or a qualified control"
            );
        }
        _ => unreachable!("row schema checks treatment status"),
    }
    Ok(())
}

fn validate_estimate(
    row: &Value,
    run: &Value,
    support: &Support<'_>,
    bundle: &Value,
) -> Result<()> {
    let registration = support
        .designs
        .get(text(row, "design_id"))
        .context("estimate design absent")?;
    let definition = &registration["definition"];
    ensure!(
        row["design_manifest_sha256"] == registration["design_manifest_sha256"]
            && row["design_manifest_sha256"] == run["parameters"]["design"]["sha256"],
        "estimate external design hash mismatch"
    );
    for field in IDENTITY.into_iter().chain([
        "area_type",
        "geography_version",
        "estimand_id",
        "event_time_unit",
    ]) {
        ensure!(
            row[field] == definition[field],
            "estimate identity differs from frozen design: {field}"
        );
    }
    let candidates: Vec<_> = rows(bundle, "outcome_panel")
        .iter()
        .filter(|candidate| {
            IDENTITY
                .into_iter()
                .chain(["area_type", "geography_version"])
                .all(|field| candidate[field] == definition[field])
        })
        .collect();
    ensure!(
        !candidates.is_empty(),
        "estimate lacks its exact native outcome panel"
    );
    let units: BTreeSet<_> = candidates
        .iter()
        .map(|candidate| AREA.map(|field| text(candidate, field)))
        .collect();
    // Schema has already required nonnegative integral values. Comparing as
    // f64 preserves 3 and 3.0 admission equally; accepted counts are bounded by
    // the actual finite in-memory unit/cohort sets below.
    if let Some(count) = row["n_units"].as_f64() {
        ensure!(
            count <= units.len() as f64,
            "repeated outcome rows cannot inflate unit count"
        );
    }
    if let (Some(clusters), Some(units)) = (row["n_clusters"].as_f64(), row["n_units"].as_f64()) {
        ensure!(
            clusters <= units,
            "cluster count exceeds independent unit count"
        );
    }
    let exposures: Vec<_> = rows(bundle, "exposure_panel")
        .iter()
        .filter(|candidate| {
            [
                "area_type",
                "geography_version",
                "network_scope_id",
                "exposure_definition_version",
            ]
            .iter()
            .all(|field| candidate[*field] == definition[*field])
        })
        .collect();
    let cohorts: BTreeSet<_> = exposures
        .iter()
        .filter_map(|candidate| candidate["treatment_cohort_id"].as_str())
        .collect();
    if let Some(count) = row["n_cohorts"].as_f64() {
        ensure!(
            count <= cohorts.len() as f64,
            "repeated exposure rows cannot inflate cohort count"
        );
    }
    let effect_unit = definition.get("effect_unit");
    if let Some(unit) = effect_unit {
        ensure!(
            &row["effect_unit"] == unit,
            "estimate unit differs from frozen estimand"
        );
    } else {
        ensure!(
            candidates
                .iter()
                .all(|candidate| candidate["value_unit"] == row["effect_unit"]),
            "absolute effect must retain outcome units"
        );
    }
    bounds(row, "interval_lower", "interval_upper")?;
    if row["assessment_status"] != "identified_under_assumptions" {
        ensure!(
            [
                "effect",
                "standard_error",
                "interval_lower",
                "interval_upper",
                "interval_level"
            ]
            .iter()
            .all(|field| row[*field].is_null()),
            "unqualified estimate must leave causal fields null"
        );
    } else {
        ensure!(
            run["command"] == "dhe run outcomes-estimate --offline",
            "identified estimate requires the actual qualified producer"
        );
        ensure!(
            row["estimator_name"] == "moderndid.att_gt" && row["estimator_version"] == "0.4.1",
            "unqualified outcome estimator identity"
        );
        ensure!(
            row["diagnostics_receipt_uri"] == "outcomes-diagnostics.json"
                && row["validation_receipt_uri"] == "outcomes-eligibility.json",
            "identified estimate requires actual local diagnostic and eligibility artifacts"
        );
        ensure!(
            definition["qualification_kind"] == "production",
            "tiny arithmetic does not qualify inference"
        );
        for field in [
            "effect",
            "standard_error",
            "interval_lower",
            "interval_upper",
            "interval_level",
        ] {
            ensure!(
                row[field].is_number() && row[format!("{field}_status")] == "estimated",
                "identified estimate requires an estimated {field}"
            );
        }
        ensure!(
            ["n_units", "n_clusters", "n_cohorts"]
                .iter()
                .all(|field| row[*field].as_f64().is_some_and(|v| v > 0.0)),
            "identified estimate requires independent support counts"
        );
        ensure!(
            row["cluster_definition_id"].is_string(),
            "identified estimate lacks assignment clusters"
        );
        if row["cohort_id"] == "__pooled__" {
            ensure!(
                row["aggregation_id"] == "cohort_weighted_event_time",
                "pooled cohort requires explicit weighted dynamic aggregation"
            );
        }
    }
    Ok(())
}

pub fn validate(bundle: &Value) -> Result<()> {
    let sources: Index<'_> = rows(bundle, "source_release")
        .iter()
        .map(|row| (text(row, "source_release_id"), row))
        .collect();
    let runs: Index<'_> = rows(bundle, "run_manifest")
        .iter()
        .map(|row| (text(row, "run_id"), row))
        .collect();
    let interventions: Index<'_> = rows(bundle, "intervention")
        .iter()
        .map(|row| (text(row, "intervention_id"), row))
        .collect();
    let mut support = BTreeMap::new();
    for (id, run) in &runs {
        if let Some(block) = run["parameters"].get("outcomes_contracts") {
            support.insert(*id, manifest_support(run, block, bundle)?);
        }
    }
    for name in ["outcome_panel", "exposure_panel"] {
        for row in rows(bundle, name) {
            ensure!(
                instant(text(row, "period_start"))? < instant(text(row, "period_end"))?,
                "outcome/exposure reference period must be nonempty"
            );
        }
    }
    validate_outcomes(rows(bundle, "outcome_panel"))?;
    for row in rows(bundle, "exposure_panel") {
        let id = text(row, "run_id");
        let run = runs.get(id).context("exposure producer absent")?;
        source_hashes(row, run, &sources)?;
        validate_exposure(
            row,
            support
                .get(id)
                .context("exposure manifest declarations absent")?,
            &interventions,
        )?;
    }
    for row in rows(bundle, "event_study_estimate") {
        let id = text(row, "run_id");
        let run = runs.get(id).context("estimate producer absent")?;
        source_hashes(row, run, &sources)?;
        validate_estimate(
            row,
            run,
            support
                .get(id)
                .context("estimate manifest declarations absent")?,
            bundle,
        )?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture() -> Value {
        serde_json::from_str(include_str!("../fixtures/outcomes/minimal.json")).unwrap()
    }

    #[test]
    fn native_fixture_preserves_nonestimability() {
        crate::contracts::validate(&fixture()).unwrap();
    }
    #[test]
    fn actual_dates_cannot_be_replaced_by_funding() {
        let mut value = fixture();
        let intervention = &mut value["tables"]["intervention"]["rows"][0];
        intervention["service_start_date"] = Value::Null;
        intervention["commissioned_date"] = Value::Null;
        assert!(crate::contracts::validate(&value).is_err());
    }
    #[test]
    fn scope_membership_is_order_independent() {
        let a = json!({"members":[{"operator_id":"B"},{"operator_id":"A"}]});
        let b = json!({"members":[{"operator_id":"A"},{"operator_id":"B"}]});
        assert_eq!(network_scope_id(&a).unwrap(), network_scope_id(&b).unwrap());
    }
    #[test]
    fn support_cannot_count_periods_as_units() {
        let mut value = fixture();
        value["tables"]["event_study_estimate"]["rows"][0]["n_units"] = json!(12);
        assert!(crate::contracts::validate(&value).is_err());
    }
}
