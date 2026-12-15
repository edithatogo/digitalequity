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
    ensure!(
        instant(text(row, "scenario_start"))? < instant(text(row, "scenario_end"))?,
        "empty or reversed scenario interval"
    );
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
    if let (Some((ml, mu)), Some((rl, ru)), Some((jl, ju))) = (mobile, ground, joint) {
        ensure!(
            jl + 1e-8 >= (ml + rl - total).max(0.0) && jl <= ml.min(rl) + 1e-8,
            "joint lower bound is not an intersection"
        );
        ensure!(
            ju + 1e-8 >= (mu + ru - total).max(0.0) && ju <= mu.min(ru) + 1e-8,
            "joint upper bound is not an intersection"
        );
        ensure!(
            (mu - ml).max(ru - rl).max(ju - jl) <= unknown + 1e-8,
            "uncertainty width exceeds unknown population"
        );
    }
    optional_bounds(row, "conditional_person_hours", None)?;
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
