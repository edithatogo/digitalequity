//! Track04 invariants after composed field, key and missingness validation.
//!
//! This boundary checks evidence consistency. It does not reconstruct serving
//! links, perform overlay, route on a graph, or validate failure assumptions.
use crate::contracts::rows;
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, Utc};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

type Index<'a> = BTreeMap<&'a str, &'a Value>;

fn text<'a>(row: &'a Value, field: &str) -> &'a str {
    row[field].as_str().expect("schema-validated text")
}

fn array<'a>(row: &'a Value, field: &str) -> &'a [Value] {
    row[field].as_array().expect("schema-validated array")
}

fn instant(value: &str) -> Result<DateTime<Utc>> {
    Ok(DateTime::parse_from_rfc3339(value)?.with_timezone(&Utc))
}

fn close(left: f64, right: f64) -> bool {
    left.is_finite()
        && right.is_finite()
        && (left - right).abs() <= 1e-8_f64.max(right.abs() * 1e-12)
}

fn number(row: &Value, field: &str) -> Result<f64> {
    row[field]
        .as_f64()
        .filter(|n| n.is_finite())
        .with_context(|| format!("disaster contract requires finite {field}"))
}

fn source_in_run(id: &str, row: &Value, sources: &Index<'_>, runs: &Index<'_>) -> Result<()> {
    let source = sources.get(id).context("disaster source is absent")?;
    ensure!(
        source["receipt_status"] == "verified_asset"
            && source["analysis_eligibility"] == "eligible"
            && source["reuse_status"] == "permitted",
        "disaster source is not admitted for reuse"
    );
    if let Some(run_id) = row["run_id"].as_str() {
        let run = runs
            .get(run_id)
            .context("disaster producing run is absent")?;
        ensure!(
            array(run, "inputs")
                .iter()
                .any(|input| input["source_release_id"] == id),
            "disaster source is outside the producing run's input closure"
        );
    }
    Ok(())
}

fn check_hazard(row: &Value) -> Result<()> {
    if row["temporal_status"] == "valid_interval" {
        let start = instant(text(row, "observed_start"))?;
        let end = instant(text(row, "observed_end"))?;
        ensure!(start < end, "empty or reversed hazard interval");
        if row["time_basis"] == "source_epoch_ms_utc_declared" {
            let raw = &row["source_time_fields"];
            ensure!(
                raw["encoding"] == "epoch_milliseconds"
                    && raw["declared_timezone"] == "UTC"
                    && row["source_timezone"] == "UTC"
                    && raw["start_raw"].as_i64() == Some(start.timestamp_millis())
                    && raw["end_raw"].as_i64() == Some(end.timestamp_millis()),
                "canonical hazard times differ from retained native UTC epochs"
            );
        }
    }
    if row["fire_type_raw"] == "Unknown" {
        ensure!(
            row["fire_type"] == "unknown",
            "unknown fire type was inferred from another label"
        );
    }
    Ok(())
}

fn reported_duration(raw: &str, encoding: &str) -> Result<Option<f64>> {
    match encoding {
        "ambiguous" | "unknown" => Ok(None),
        "hh:mm" => {
            let (hours, minutes) = raw
                .split_once(':')
                .context("invalid declared hours/minutes")?;
            ensure!(
                !hours.is_empty()
                    && hours.bytes().all(|v| v.is_ascii_digit())
                    && minutes.len() == 2
                    && minutes.bytes().all(|v| v.is_ascii_digit()),
                "invalid declared hours/minutes"
            );
            let hours: u64 = hours.parse()?;
            let minutes: u64 = minutes.parse()?;
            ensure!(minutes < 60, "invalid declared hours/minutes");
            let seconds = hours
                .checked_mul(3600)
                .and_then(|n| minutes.checked_mul(60).and_then(|m| n.checked_add(m)))
                .context("reported duration overflow")?;
            Ok(Some(seconds as f64))
        }
        "seconds" | "decimal_hours" => {
            let value: f64 = raw.parse()?;
            let seconds = value
                * if encoding == "decimal_hours" {
                    3600.0
                } else {
                    1.0
                };
            ensure!(
                seconds.is_finite() && seconds >= 0.0,
                "invalid reported duration"
            );
            Ok(Some(seconds))
        }
        _ => anyhow::bail!("unknown reported duration encoding"),
    }
}

fn area_key(row: &Value) -> Vec<Value> {
    ["area_type", "area_code", "geography_version"]
        .iter()
        .map(|field| row[field].clone())
        .collect()
}

fn check_outage(row: &Value, bundle: &Value) -> Result<()> {
    if row["interval_status"] == "valid" {
        let start = instant(text(row, "start_at"))?;
        let end = instant(text(row, "end_at"))?;
        ensure!(start < end, "empty or negative outage interval");
        let seconds = (end - start)
            .num_microseconds()
            .context("outage interval overflow")? as f64
            / 1_000_000.0;
        ensure!(
            close(number(row, "outage_duration_s")?, seconds),
            "outage duration is not UTC elapsed seconds"
        );
        for (raw, offset, endpoint) in [
            ("source_start_raw", "source_start_utc_offset", start),
            ("source_end_raw", "source_end_utc_offset", end),
        ] {
            if let Some(offset) = row[offset].as_str() {
                let raw = row[raw]
                    .as_str()
                    .context("retained UTC offset lacks a raw endpoint")?;
                let parsed = DateTime::parse_from_rfc3339(raw)?;
                ensure!(
                    parsed.with_timezone(&Utc) == endpoint
                        && (parsed.format("%:z").to_string() == offset
                            || (offset == "Z" && parsed.offset().local_minus_utc() == 0)),
                    "source outage offset or endpoint differs from canonical UTC time"
                );
            }
        }
    }
    if let Some(seconds) = row["reported_duration_s"].as_f64() {
        let expected = reported_duration(
            text(row, "reported_duration_raw"),
            text(row, "reported_duration_format"),
        )?
        .context("ambiguous reported duration was assigned seconds")?;
        ensure!(
            close(seconds, expected),
            "reported duration conflicts with its declared encoding"
        );
    }
    for key in array(row, "affected_area_keys") {
        ensure!(
            rows(bundle, "area")
                .iter()
                .any(|area| area_key(area) == area_key(key)),
            "outage area key is unadmitted"
        );
    }
    Ok(())
}

fn check_typed_reference(row: &Value, end: &str, bundle: &Value) -> Result<()> {
    let kind = text(row, &format!("{end}_asset_type"));
    let Some(id) = row[format!("{end}_asset_id")].as_str() else {
        return Ok(());
    };
    let version = &row[format!("{end}_asset_version")];
    let matched = match kind {
        "care_origin" => rows(bundle, "care_origin")
            .iter()
            .any(|r| r["origin_id"] == id),
        "facility" => rows(bundle, "facility")
            .iter()
            .any(|r| r["facility_id"] == id && r["facility_version"] == *version),
        "road_edge" => rows(bundle, "road_edge")
            .iter()
            .any(|r| r["edge_id"] == id && r["graph_version"] == *version),
        "radio_site" => rows(bundle, "radio_site")
            .iter()
            .any(|r| r["site_id"] == id),
        "radio_transmitter" => rows(bundle, "radio_transmitter")
            .iter()
            .any(|r| r["transmitter_id"] == id),
        // These asset types have no canonical inventory table. Their identity
        // is evidence/scenario-qualified, never inferred from proximity.
        "ran" | "backhaul" | "grid_supply" | "backup_supply" | "service" => true,
        _ => false,
    };
    ensure!(
        matched,
        "dependency typed asset reference is absent or has the wrong version"
    );
    Ok(())
}

fn optional_bounds(row: &Value, prefix: &str, maximum: Option<f64>) -> Result<Option<(f64, f64)>> {
    let lower = &row[format!("{prefix}_lower")];
    let upper = &row[format!("{prefix}_upper")];
    ensure!(
        lower.is_null() == upper.is_null(),
        "partial disaster bounds: {prefix}"
    );
    if lower.is_null() {
        return Ok(None);
    }
    let lower = number(row, &format!("{prefix}_lower"))?;
    let upper = number(row, &format!("{prefix}_upper"))?;
    ensure!(
        lower >= 0.0 && lower <= upper,
        "unordered disaster bounds: {prefix}"
    );
    ensure!(
        maximum.is_none_or(|limit| upper <= limit + 1e-8_f64.max(limit.abs() * 1e-12)),
        "disaster bounds exceed eligible population: {prefix}"
    );
    Ok(Some((lower, upper)))
}

/// Feasibility of the documented per-origin true/false/unknown loss aggregate.
/// This admits every possible overlap; it does not infer one from marginals.
fn check_loss_partition(
    total: f64,
    mobile: (f64, f64),
    ground: (f64, f64),
    joint: (f64, f64),
    unknown: f64,
) -> Result<()> {
    let (ml, mu) = mobile;
    let (rl, ru) = ground;
    let (jl, ju) = joint;
    let tolerance = 1e-8_f64.max(total.abs() * 1e-12);
    ensure!(
        jl + tolerance >= (ml + rl - total).max(0.0) && jl <= ml.min(rl) + tolerance,
        "joint lower bound is not an intersection"
    );
    ensure!(
        ju + tolerance >= (mu + ru - total).max(0.0) && ju <= mu.min(ru) + tolerance,
        "joint upper bound is not an intersection"
    );
    let mobile_unknown = mu - ml;
    let ground_unknown = ru - rl;
    ensure!(
        mobile_unknown.max(ground_unknown).max(ju - jl) <= unknown + tolerance,
        "uncertainty width exceeds unknown population"
    );
    // Unknown population is the union of the two unknown-state marginals.
    // Their intersection is therefore fixed by inclusion/exclusion.
    let both_unknown = mobile_unknown + ground_unknown - unknown;
    let mixed_joint = ju - jl - both_unknown;
    let mobile_true_ground_unknown = (ml - jl).min(ground_unknown - both_unknown);
    let mobile_unknown_ground_true = (rl - jl).min(mobile_unknown - both_unknown);
    ensure!(
        both_unknown >= -tolerance
            && both_unknown <= mobile_unknown.min(ground_unknown) + tolerance
            && mixed_joint >= -tolerance
            && mobile_true_ground_unknown >= -tolerance
            && mobile_unknown_ground_true >= -tolerance
            && mixed_joint <= mobile_true_ground_unknown + mobile_unknown_ground_true + tolerance,
        "infeasible per-origin ternary loss partition"
    );
    Ok(())
}

fn check_dependencies(bundle: &Value) -> Result<()> {
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    for row in rows(bundle, "infrastructure_dependency") {
        for end in ["upstream", "downstream"] {
            check_typed_reference(row, end, bundle)?;
        }
        if let (Some(start), Some(end)) = (row["valid_from"].as_str(), row["valid_to"].as_str()) {
            ensure!(
                instant(start)? < instant(end)?,
                "empty or reversed dependency validity"
            );
        }
        let lower = row["backup_duration_lower_s"].as_f64();
        let upper = row["backup_duration_upper_s"].as_f64();
        ensure!(
            lower.is_some() == upper.is_some(),
            "partial backup duration bounds"
        );
        if let (Some(lower), Some(upper)) = (lower, upper) {
            ensure!(lower <= upper, "reversed backup duration bounds");
        }
        let key: Vec<_> = [
            "dependency_version",
            "downstream_asset_type",
            "downstream_asset_id",
            "downstream_asset_version",
            "dependency_group_id",
        ]
        .iter()
        .map(|field| row[field].clone())
        .collect();
        groups
            .entry(serde_json::to_string(&key)?)
            .or_default()
            .push(row);
    }
    for group in groups.values() {
        for field in ["group_rule", "group_required", "topology_complete"] {
            ensure!(
                group.iter().all(|row| row[field] == group[0][field]),
                "inconsistent dependency-group rule or completeness"
            );
        }
    }
    Ok(())
}

fn check_isolation(row: &Value, bundle: &Value, origins: &Index<'_>) -> Result<()> {
    let area = rows(bundle, "area")
        .iter()
        .find(|area| area_key(area) == area_key(row))
        .context("isolation area is absent")?;
    ensure!(
        row["geometry"] == area["geometry"],
        "isolation geometry differs from exact shared-area support"
    );
    let scenario_start = instant(text(row, "scenario_start"))?;
    let scenario_end = instant(text(row, "scenario_end"))?;
    ensure!(
        scenario_start < scenario_end,
        "empty or reversed scenario interval"
    );
    let scenario_duration_s = (scenario_end - scenario_start).to_std()?.as_secs_f64();
    let mut mass = 0.0;
    let mut missing = 0_u64;
    for id in array(row, "origin_ids") {
        let origin = origins
            .get(id.as_str().unwrap())
            .context("isolation origin is absent")?;
        for field in [
            "area_type",
            "area_code",
            "geography_version",
            "population_concept",
            "reference_period",
            "population_basis",
            "origin_method",
        ] {
            ensure!(
                origin[field] == row[field],
                "isolation origin has incompatible native support or population basis"
            );
        }
        if let Some(population) = origin["population"].as_f64() {
            mass += population;
        } else {
            missing = missing
                .checked_add(1)
                .context("unknown origin count overflow")?;
        }
    }
    ensure!(mass.is_finite(), "origin population sum overflow");
    ensure!(
        row["unknown_population_origins"].as_u64() == Some(missing),
        "missing population origin count differs from support"
    );
    ensure!(
        close(number(row, "partial_known_population")?, mass),
        "partial known population does not conserve origin mass"
    );
    for facility in array(row, "facility_versions") {
        ensure!(
            rows(bundle, "facility")
                .iter()
                .any(|r| r["facility_id"] == facility["facility_id"]
                    && r["facility_version"] == facility["facility_version"]),
            "isolation facility version is absent"
        );
    }
    // Duration and static-route ordering do not depend on population mass.
    let dl = row["mobile_outage_duration_lower_s"].as_f64();
    let du = row["mobile_outage_duration_upper_s"].as_f64();
    ensure!(
        dl.is_some() == du.is_some(),
        "partial outage-duration bounds"
    );
    if let (Some(lower), Some(upper)) = (dl, du) {
        ensure!(lower <= upper, "reversed outage-duration bounds");
        ensure!(
            upper <= scenario_duration_s + 1e-8_f64.max(scenario_duration_s * 1e-12),
            "outage duration exceeds scenario window"
        );
    }
    if row["route_change_basis"] == "closures_only_same_static_graph"
        && let Some(delta) = row["mean_route_change_s"].as_f64()
    {
        ensure!(
            delta >= 0.0,
            "closures improved the same static shortest route"
        );
    }
    if missing > 0 {
        for field in [
            "baseline_population",
            "scenario_population",
            "unknown_population",
            "comparable_route_population",
            "exposed_population_lower",
            "exposed_population_upper",
            "mobile_loss_lower",
            "mobile_loss_upper",
            "ground_route_loss_lower",
            "ground_route_loss_upper",
            "joint_isolation_lower",
            "joint_isolation_upper",
            "conditional_person_hours_lower",
            "conditional_person_hours_upper",
            "vulnerability_union_lower",
            "vulnerability_union_upper",
        ] {
            ensure!(
                row[field].is_null(),
                "missing population promoted to a known area total: {field}"
            );
        }
        return Ok(());
    }
    let total = number(row, "scenario_population")?;
    ensure!(
        close(total, mass) && close(number(row, "baseline_population")?, total),
        "baseline or scenario population does not conserve origin mass"
    );
    let unknown = number(row, "unknown_population")?;
    ensure!(
        unknown >= 0.0 && unknown <= total,
        "unknown population exceeds eligible population"
    );
    if let Some(value) = row["comparable_route_population"].as_f64() {
        ensure!(value <= total, "comparable population exceeds total");
    }
    for prefix in [
        "exposed_population",
        "mobile_loss",
        "ground_route_loss",
        "joint_isolation",
        "vulnerability_union",
    ] {
        optional_bounds(row, prefix, Some(total))?;
    }
    let mobile = optional_bounds(row, "mobile_loss", Some(total))?;
    let ground = optional_bounds(row, "ground_route_loss", Some(total))?;
    let joint = optional_bounds(row, "joint_isolation", Some(total))?;
    if let (Some(mobile), Some(ground), Some(joint)) = (mobile, ground, joint) {
        check_loss_partition(total, mobile, ground, joint, unknown)?;
    }
    if let Some((_, upper)) = optional_bounds(row, "conditional_person_hours", None)? {
        // A necessary ceiling, not a claim that every possible mobile loss
        // lasts the full window. Exact qualified arithmetic is rechecked by
        // the report against private per-origin evidence.
        let affected_population = mobile.map_or(total, |(_, upper)| upper);
        let duration = du.unwrap_or(scenario_duration_s);
        let maximum = affected_population * (duration / 3600.0);
        ensure!(maximum.is_finite(), "person-hour support overflow");
        ensure!(
            upper <= maximum + 1e-8_f64.max(maximum.abs() * 1e-12),
            "person-hours exceed mobile population and time support"
        );
    }
    Ok(())
}

/// Called only after the composed JSON Schema and generic keys/status guards.
pub fn validate(bundle: &Value) -> Result<()> {
    let sources: Index<'_> = rows(bundle, "source_release")
        .iter()
        .map(|r| (text(r, "source_release_id"), r))
        .collect();
    let runs: Index<'_> = rows(bundle, "run_manifest")
        .iter()
        .map(|r| (text(r, "run_id"), r))
        .collect();
    let origins: Index<'_> = rows(bundle, "care_origin")
        .iter()
        .map(|r| (text(r, "origin_id"), r))
        .collect();
    for table in [
        "hazard_extent",
        "outage_event",
        "infrastructure_dependency",
        "isolation_scenario",
    ] {
        for row in rows(bundle, table) {
            if let Some(id) = row["source_release_id"].as_str() {
                source_in_run(id, row, &sources, &runs)?;
            }
            if table == "hazard_extent"
                && let Some(id) = row["raster_asset_id"].as_str()
            {
                source_in_run(id, row, &sources, &runs)?;
            }
        }
    }
    for row in rows(bundle, "hazard_extent") {
        check_hazard(row)?;
    }
    for row in rows(bundle, "outage_event") {
        check_outage(row, bundle)?;
    }
    check_dependencies(bundle)?;
    let mut output_grains = BTreeSet::new();
    for row in rows(bundle, "isolation_scenario") {
        let key: Vec<_> = [
            "run_id",
            "scenario_id",
            "area_type",
            "area_code",
            "geography_version",
            "service_id",
            "access_threshold_s",
            "vulnerability_stratum",
        ]
        .iter()
        .map(|field| row[field].clone())
        .collect();
        ensure!(
            output_grains.insert(serde_json::to_string(&key)?),
            "duplicate isolation analysis grain"
        );
        check_isolation(row, bundle, &origins)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn fixture() -> Value {
        serde_json::from_str(include_str!("../fixtures/disaster/minimal.json")).unwrap()
    }
    fn mutation(table: &str, field: &str, value: Value) -> Value {
        let mut bundle = fixture();
        bundle["tables"][table]["rows"][0][field] = value;
        bundle
    }
    fn rejected(bundle: Value, message: &str) {
        assert!(validate(&bundle).unwrap_err().to_string().contains(message));
    }

    fn missing_population_fixture() -> Value {
        let mut bundle = fixture();
        let population = &mut bundle["tables"]["population"]["rows"][0];
        population["source_count"] = Value::Null;
        population["source_count_status"] = json!("unknown");
        population["value_status"] = json!("unknown");
        for origin in bundle["tables"]["care_origin"]["rows"]
            .as_array_mut()
            .unwrap()
        {
            origin["population"] = Value::Null;
            origin["population_status"] = json!("unknown");
        }
        bundle["tables"]["isolation_scenario"]["rows"]
            .as_array_mut()
            .unwrap()
            .truncate(1);
        let row = &mut bundle["tables"]["isolation_scenario"]["rows"][0];
        row["unknown_population_origins"] = json!(3);
        row["partial_known_population"] = json!(0);
        for field in [
            "baseline_population",
            "scenario_population",
            "unknown_population",
            "comparable_route_population",
            "exposed_population_lower",
            "exposed_population_upper",
            "mobile_loss_lower",
            "mobile_loss_upper",
            "ground_route_loss_lower",
            "ground_route_loss_upper",
            "joint_isolation_lower",
            "joint_isolation_upper",
            "conditional_person_hours_lower",
            "conditional_person_hours_upper",
            "vulnerability_union_lower",
            "vulnerability_union_upper",
        ] {
            row[field] = Value::Null;
            if row[format!("{field}_status")] != "not_applicable" {
                row[format!("{field}_status")] = json!("unknown");
            }
        }
        bundle
    }

    fn with_duration(mut bundle: Value, lower: Value, upper: Value) -> Value {
        let row = &mut bundle["tables"]["isolation_scenario"]["rows"][0];
        for (field, value) in [
            ("mobile_outage_duration_lower_s", lower),
            ("mobile_outage_duration_upper_s", upper),
        ] {
            row[format!("{field}_status")] = json!(if value.is_null() {
                "unknown"
            } else {
                "estimated"
            });
            row[field] = value;
        }
        bundle
    }

    #[test]
    fn missing_population_preserves_valid_independent_duration() {
        for (lower, upper) in [
            (json!(3600), json!(7200)),
            (json!(0), json!(0)),
            (Value::Null, Value::Null),
        ] {
            let bundle = with_duration(missing_population_fixture(), lower, upper);
            crate::contracts::validate(&bundle).unwrap();
        }
    }

    #[test]
    fn missing_population_cannot_bypass_duration_bounds() {
        for (lower, upper, message) in [
            (json!(7200), json!(3600), "reversed outage-duration bounds"),
            (json!(3600), Value::Null, "partial outage-duration bounds"),
            (Value::Null, json!(7200), "partial outage-duration bounds"),
        ] {
            let bundle = with_duration(missing_population_fixture(), lower, upper);
            let error = crate::contracts::validate(&bundle).unwrap_err().to_string();
            assert!(error.contains(message), "{error}");
        }
    }

    #[test]
    fn missing_population_cannot_skip_independent_route_monotonicity() {
        let mut bundle = missing_population_fixture();
        bundle["tables"]["isolation_scenario"]["rows"][0]["mean_route_change_s"] = json!(-1);
        rejected(bundle, "closures improved the same static shortest route");
    }

    #[test]
    fn missing_population_does_not_certify_exposure_or_other_area_totals() {
        let mut bundle = fixture();
        bundle["tables"]["care_origin"]["rows"][0]["population"] = Value::Null;
        let row = &mut bundle["tables"]["isolation_scenario"]["rows"][0];
        row["unknown_population_origins"] = json!(1);
        row["partial_known_population"] = json!(60);
        for field in [
            "baseline_population",
            "scenario_population",
            "unknown_population",
            "comparable_route_population",
        ] {
            row[field] = Value::Null;
        }
        rejected(bundle, "known area total: exposed_population_lower");
    }

    #[test]
    fn authored_known_unknown_and_exposure_contracts_are_consistent() {
        validate(&fixture()).unwrap();
    }

    #[test]
    fn joint_population_cannot_add_overlapping_losses() {
        rejected(
            mutation("isolation_scenario", "joint_isolation_upper", json!(110)),
            "bounds exceed",
        );
    }

    #[test]
    fn incomplete_population_cannot_become_a_known_total() {
        rejected(
            mutation("care_origin", "population", Value::Null),
            "missing population origin count",
        );
    }

    #[test]
    fn exact_native_area_geometry_is_required() {
        rejected(
            mutation("isolation_scenario", "geometry", json!("00")),
            "exact shared-area",
        );
    }

    #[test]
    fn empty_hazard_interval_is_not_a_source_duration() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["hazard_extent"]["rows"][0];
        row["observed_end"] = row["observed_start"].clone();
        rejected(bundle, "empty or reversed hazard interval");
    }

    #[test]
    fn utc_epochs_cannot_be_silently_reinterpreted() {
        let mut bundle = fixture();
        bundle["tables"]["hazard_extent"]["rows"][0]["source_time_fields"]["start_raw"] = json!(0);
        rejected(bundle, "native UTC epochs");
    }

    #[test]
    fn reported_duration_requires_its_declared_encoding() {
        assert_eq!(reported_duration("02:21", "hh:mm").unwrap(), Some(8460.0));
        assert_eq!(reported_duration("2.21", "ambiguous").unwrap(), None);
        rejected(
            mutation("outage_event", "reported_duration_s", json!(7956)),
            "declared encoding",
        );
    }

    #[test]
    fn group_members_cannot_redefine_alternatives() {
        let mut bundle = fixture();
        bundle["tables"]["infrastructure_dependency"]["rows"][4]["group_rule"] = json!("all_of");
        rejected(bundle, "inconsistent dependency-group");
    }

    #[test]
    fn typed_origin_and_facility_references_are_real_admitted_keys() {
        let mut bundle = fixture();
        bundle["tables"]["infrastructure_dependency"]["rows"][0]["upstream_asset_type"] =
            json!("facility");
        rejected(bundle, "typed asset reference");
    }

    #[test]
    fn unknown_population_covers_the_uncertain_range() {
        let mut bundle = fixture();
        bundle["tables"]["isolation_scenario"]["rows"][1]["unknown_population"] = json!(0);
        rejected(bundle, "uncertainty width");
    }

    #[test]
    fn unknown_union_and_joint_require_a_feasible_ternary_partition() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["isolation_scenario"]["rows"][0];
        row["joint_isolation_lower"] = json!(10);
        row["unknown_population"] = json!(25);
        rejected(bundle, "infeasible per-origin ternary loss partition");

        // The same 25 people must occupy both unknown marginal sets, hence
        // they necessarily enter the possible joint loss as well.
        assert!(check_loss_partition(100.0, (0.0, 25.0), (0.0, 25.0), (0.0, 0.0), 25.0).is_err());
        for overlap in [10.0, 20.0, 35.0] {
            check_loss_partition(100.0, (75.0, 75.0), (35.0, 35.0), (overlap, overlap), 0.0)
                .unwrap();
        }
    }

    #[test]
    fn ternary_guard_matches_independent_exhaustive_small_populations() {
        // Directly enumerate each person's 3x3 outcome pair. The oracle never
        // uses the production feasibility algebra or a dependency engine.
        for population in 0_u32..=3 {
            let mut feasible = BTreeSet::new();
            for mut assignment in 0..9_u32.pow(population) {
                let mut tuple = [0_u32; 7];
                for _ in 0..population {
                    let pair = assignment % 9;
                    assignment /= 9;
                    let mobile = pair / 3; // false=0, true=1, unknown=2
                    let ground = pair % 3;
                    tuple[0] += u32::from(mobile == 1);
                    tuple[1] += u32::from(mobile != 0);
                    tuple[2] += u32::from(ground == 1);
                    tuple[3] += u32::from(ground != 0);
                    tuple[4] += u32::from(mobile == 1 && ground == 1);
                    tuple[5] += u32::from(mobile != 0 && ground != 0);
                    tuple[6] += u32::from(mobile == 2 || ground == 2);
                }
                feasible.insert(tuple);
            }
            let intervals: Vec<_> = (0..=population)
                .flat_map(|lower| (lower..=population).map(move |upper| (lower, upper)))
                .collect();
            for &(ml, mu) in &intervals {
                for &(rl, ru) in &intervals {
                    for &(jl, ju) in &intervals {
                        for unknown in 0..=population {
                            let candidate = [ml, mu, rl, ru, jl, ju, unknown];
                            assert_eq!(
                                check_loss_partition(
                                    f64::from(population),
                                    (f64::from(ml), f64::from(mu)),
                                    (f64::from(rl), f64::from(ru)),
                                    (f64::from(jl), f64::from(ju)),
                                    f64::from(unknown),
                                )
                                .is_ok(),
                                feasible.contains(&candidate),
                                "population={population}, candidate={candidate:?}"
                            );
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn person_hours_are_bounded_by_possible_mobile_loss_and_time() {
        for (duration, hours, valid) in [
            (Some(14400.0), 300.0, true),
            (Some(14400.0), 10000.0, false),
            (Some(0.0), 0.0, true),
            (Some(0.0), 1.0, false),
            (None, 1200.0, true),
            (None, 1201.0, false),
        ] {
            let mut bundle = with_duration(fixture(), json!(duration), json!(duration));
            let row = &mut bundle["tables"]["isolation_scenario"]["rows"][0];
            row["conditional_person_hours_lower"] = json!(0);
            row["conditional_person_hours_upper"] = json!(hours);
            row["conditional_person_hours_lower_status"] = json!("estimated");
            row["conditional_person_hours_upper_status"] = json!("estimated");
            let result = crate::contracts::validate(&bundle);
            if valid {
                result.unwrap();
            } else {
                assert!(
                    result
                        .unwrap_err()
                        .to_string()
                        .contains("person-hours exceed mobile population and time support")
                );
            }
        }
    }

    #[test]
    fn outage_duration_cannot_exceed_the_scenario_even_with_unknown_population() {
        for missing in [false, true] {
            for (seconds, valid) in [(57600.0, true), (57600.5, false)] {
                let bundle = with_duration(
                    if missing {
                        missing_population_fixture()
                    } else {
                        fixture()
                    },
                    json!(seconds),
                    json!(seconds),
                );
                let result = crate::contracts::validate(&bundle);
                if valid {
                    result.unwrap();
                } else {
                    assert!(
                        result
                            .unwrap_err()
                            .to_string()
                            .contains("outage duration exceeds scenario window")
                    );
                }
            }
        }
    }

    #[test]
    fn source_receipt_cannot_fall_outside_the_run_closure() {
        let mut bundle = fixture();
        bundle["tables"]["run_manifest"]["rows"][0]["inputs"] = json!([]);
        rejected(bundle, "input closure");
    }

    #[test]
    fn permutation_keeps_every_invariant_unchanged() {
        let mut bundle = fixture();
        for table in bundle["tables"].as_object_mut().unwrap().values_mut() {
            table["rows"].as_array_mut().unwrap().reverse();
        }
        validate(&bundle).unwrap();
    }
}
