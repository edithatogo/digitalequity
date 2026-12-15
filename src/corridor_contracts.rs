//! Track03 cross-row invariants after composed JSON Schema validation.
//!
//! These checks do not reconstruct geometry, route on a graph, or validate the
//! scientific adequacy of a capability receipt. Native analysis owns those
//! operations; this boundary prevents impossible or internally inconsistent
//! canonical results from being admitted as valid evidence.
use crate::contracts::rows;
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, NaiveDate, Utc};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

type Index<'a> = BTreeMap<&'a str, &'a Value>;
type CrashKey<'a> = (&'a str, &'a str);

fn text<'a>(row: &'a Value, field: &str) -> &'a str {
    row[field].as_str().expect("schema-validated text")
}

fn array<'a>(row: &'a Value, field: &str) -> &'a [Value] {
    row[field].as_array().expect("schema-validated array")
}

fn number(row: &Value, field: &str) -> f64 {
    row[field].as_f64().expect("schema-validated number")
}

fn instant(value: &str) -> Result<DateTime<Utc>> {
    Ok(DateTime::parse_from_rfc3339(value)?.with_timezone(&Utc))
}

fn close(left: f64, right: f64, tolerance: f64) -> bool {
    left.is_finite() && right.is_finite() && (left - right).abs() <= tolerance
}

fn eligible<'a>(id: &str, sources: &'a Index<'a>) -> Result<&'a Value> {
    let source = *sources.get(id).context("corridor source is absent")?;
    ensure!(
        source["receipt_status"] == "verified_asset"
            && source["analysis_eligibility"] == "eligible"
            && source["reuse_status"] == "permitted",
        "corridor source is not admitted for reuse: {id}"
    );
    Ok(source)
}

fn in_run(id: &str, row: &Value, sources: &Index<'_>, runs: &Index<'_>) -> Result<()> {
    eligible(id, sources)?;
    if let Some(run_id) = row["run_id"].as_str() {
        let run = runs
            .get(run_id)
            .context("corridor producing run is absent")?;
        ensure!(
            array(run, "inputs")
                .iter()
                .any(|input| input["source_release_id"] == id),
            "corridor source {id} is outside the producing run's input closure"
        );
    }
    Ok(())
}

fn event_interval(row: &Value) -> Result<Option<(DateTime<Utc>, DateTime<Utc>)>> {
    let (Some(start), Some(end)) = (row["observed_start"].as_str(), row["observed_end"].as_str())
    else {
        return Ok(None);
    };
    Ok(Some((instant(start)?, instant(end)?)))
}

fn check_event(row: &Value, sources: &Index<'_>, runs: &Index<'_>) -> Result<()> {
    in_run(text(row, "source_release_id"), row, sources, runs)?;
    if let Some((start, end)) = event_interval(row)? {
        ensure!(start <= end, "reversed crash time support");
        let basis = text(row, "time_basis");
        if basis.starts_with("calendar_") {
            let period = text(row, "reference_period");
            let (year, month) = if basis.starts_with("calendar_month_") {
                let (year, month) = period
                    .split_once('-')
                    .context("invalid crash month label")?;
                (year.parse::<i32>()?, month.parse::<u32>()?)
            } else {
                (period.parse::<i32>()?, 1)
            };
            let first = NaiveDate::from_ymd_opt(year, month, 1)
                .context("invalid crash calendar support")?;
            let next = if basis.starts_with("calendar_month_") && month < 12 {
                NaiveDate::from_ymd_opt(year, month + 1, 1)
            } else {
                NaiveDate::from_ymd_opt(year + 1, 1, 1)
            }
            .context("invalid crash next calendar boundary")?;
            ensure!(
                start == first.and_hms_opt(0, 0, 0).unwrap().and_utc()
                    && end == next.and_hms_opt(0, 0, 0).unwrap().and_utc(),
                "calendar crash interval invents an incident date"
            );
        } else if basis == "source_timestamp" {
            ensure!(start == end, "source timestamp is not an instant");
            let raw = row["source_time_fields"]["timestamp"]
                .as_str()
                .context("source timestamp is absent")?;
            ensure!(
                instant(raw)? == start,
                "source timestamp differs from retained source value"
            );
        }
        for (status, cutoff) in [
            ("fatalities_completeness", "fatalities_reporting_cutoff"),
            ("hospitalised_completeness", "hospitalised_reporting_cutoff"),
        ] {
            if row[status] == "within_reporting_window" {
                let boundary = NaiveDate::parse_from_str(text(row, cutoff), "%Y-%m-%d")?
                    .succ_opt()
                    .context("completeness date overflow")?
                    .and_hms_opt(0, 0, 0)
                    .unwrap()
                    .and_utc();
                ensure!(
                    if start == end {
                        start < boundary
                    } else {
                        end <= boundary
                    },
                    "crash period is beyond the reporting cutoff"
                );
            }
        }
    } else {
        ensure!(
            row["fatalities_completeness"] != "within_reporting_window"
                && row["hospitalised_completeness"] != "within_reporting_window",
            "unknown crash time cannot certify reporting completeness"
        );
    }
    if let Some(total) = row["total_casualties"].as_u64() {
        for field in ["fatalities", "hospitalised_casualties"] {
            ensure!(
                row[field].as_u64().is_none_or(|value| value <= total),
                "crash component exceeds total casualties"
            );
        }
    }
    Ok(())
}

fn controls(row: &Value) -> Vec<String> {
    [
        "run_id",
        "scenario_id",
        "crash_window_id",
        "coverage_release_set_id",
        "graph_version",
        "profile_hash",
        "facility_receipt_id",
    ]
    .into_iter()
    .map(|key| text(row, key).to_owned())
    .collect()
}

fn check_hosts(row: &Value, bundle: &Value, sources: &Index<'_>, runs: &Index<'_>) -> Result<()> {
    let required: BTreeSet<_> = array(row, "required_host_ids")
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect();
    let hosts = array(row, "host_evidence");
    let actual: BTreeSet<_> = hosts.iter().map(|h| text(h, "host_network_id")).collect();
    ensure!(
        actual == required && actual.len() == hosts.len(),
        "incomplete or duplicate host universe"
    );
    let mut positive = BTreeSet::new();
    let mut unknown = BTreeSet::new();
    for host in hosts {
        let id = text(host, "host_network_id");
        let host_sources: BTreeSet<_> = array(host, "source_release_ids")
            .iter()
            .map(|v| v.as_str().unwrap())
            .collect();
        for source in &host_sources {
            in_run(source, row, sources, runs)?;
        }
        let mut features = Vec::new();
        for feature in array(host, "coverage_feature_ids") {
            let matches: Vec<_> = rows(bundle, "coverage_prediction")
                .iter()
                .filter(|prediction| {
                    prediction["coverage_feature_id"] == *feature
                        && prediction["host_network_id"] == id
                        && host_sources.contains(text(prediction, "source_release_id"))
                })
                .collect();
            ensure!(
                !matches.is_empty(),
                "host evidence references an absent coverage feature"
            );
            features.extend(matches);
        }
        for domain in array(host, "coverage_domain_ids") {
            ensure!(
                rows(bundle, "coverage_domain")
                    .iter()
                    .any(|d| d["coverage_domain_id"] == *domain
                        && host_sources.contains(text(d, "source_release_id"))),
                "host evidence references an absent coverage domain"
            );
        }
        match text(host, "state") {
            "covered" => {
                positive.insert(id);
            }
            "unknown" => {
                unknown.insert(id);
            }
            "no_coverage" => {
                if host["no_coverage_basis"] == "explicit_no_coverage_feature" {
                    ensure!(
                        features.iter().any(|f| f["standard_tier"] == "no_coverage"),
                        "explicit no-coverage claim lacks a no-coverage feature"
                    );
                } else {
                    ensure!(
                        rows(bundle, "coverage_domain").iter().any(|d| {
                            array(host, "coverage_domain_ids")
                                .iter()
                                .any(|id| d["coverage_domain_id"] == *id)
                                && host_sources.contains(text(d, "source_release_id"))
                                && d["is_exhaustive"] == true
                        }),
                        "no-coverage complement lacks an exhaustive declared domain"
                    );
                }
            }
            _ => unreachable!("schema host state"),
        }
        if host["state"] == "covered" {
            ensure!(
                features.iter().any(|f| f["standard_tier"] != "no_coverage"),
                "positive host is backed only by explicit no-coverage features"
            );
        }
    }
    ensure!(
        row["available_host_lower"].as_u64() == Some(positive.len() as u64)
            && row["available_host_upper"].as_u64()
                == Some((positive.len() + unknown.len()) as u64),
        "host counts do not follow distinct confirmed/unknown hosts"
    );
    let state = if !positive.is_empty() {
        "predicted_any_host_coverage"
    } else if !unknown.is_empty() {
        "unknown"
    } else {
        "predicted_no_host_coverage"
    };
    ensure!(
        row["reception_state"] == state,
        "unknown reception promoted to known coverage or absence"
    );
    let length = number(row, "length_m");
    let tolerance = number(row, "length_tolerance_m");
    for (field, selected) in [
        ("covered_length_m", "predicted_any_host_coverage"),
        ("uncovered_length_m", "predicted_no_host_coverage"),
        ("unknown_length_m", "unknown"),
    ] {
        ensure!(
            row[field].as_f64().is_some_and(|value| close(
                value,
                if selected == state { length } else { 0.0 },
                tolerance
            )),
            "reception lengths are not a conserved homogeneous partition"
        );
    }
    let mut group_map: BTreeMap<&str, BTreeSet<&str>> = BTreeMap::new();
    let mut shared = false;
    for group in array(row, "ran_group_evidence") {
        in_run(text(group, "source_release_id"), row, sources, runs)?;
        let members: BTreeSet<_> = array(group, "host_network_ids")
            .iter()
            .map(|v| v.as_str().unwrap())
            .collect();
        ensure!(
            members.is_subset(&required),
            "RAN group names hosts outside the declared universe"
        );
        shared |= members.intersection(&positive).count() > 1;
        for member in members {
            group_map
                .entry(member)
                .or_default()
                .insert(text(group, "group_id"));
        }
    }
    if let Some(count) = row["documented_ran_group_count"].as_u64() {
        ensure!(
            positive
                .iter()
                .all(|host| group_map.get(host).is_some_and(|groups| groups.len() == 1)),
            "RAN count lacks a documented group for each available host"
        );
        let groups: BTreeSet<_> = positive
            .iter()
            .filter_map(|host| group_map.get(host))
            .flat_map(|g| g.iter())
            .collect();
        ensure!(
            count == groups.len() as u64,
            "RAN count confuses hosts or brands with physical groups"
        );
    }
    ensure!(
        row["independence_status"] != "documented_shared_ran" || shared,
        "shared-RAN claim lacks supporting host evidence"
    );
    Ok(())
}

fn check_route(row: &Value, sources: &Index<'_>) -> Result<()> {
    if row["route_status"] != "unknown" {
        ensure!(
            row["capability_status"] == "confirmed" && row["capability_receipt_id"].is_string(),
            "unknown capability cannot certify a route outcome"
        );
        for field in ["origin_snap_distance_m", "destination_snap_distance_m"] {
            ensure!(
                row[field]
                    .as_f64()
                    .is_some_and(|distance| distance <= number(row, "max_snap_distance_m")),
                "route snap is absent or beyond the admitted limit"
            );
        }
    }
    if row["route_status"] == "reachable" {
        let duration = number(row, "duration_s");
        ensure!(
            row["over_30min"].as_bool() == Some(duration > 1800.0)
                && row["over_60min"].as_bool() == Some(duration > 3600.0),
            "corridor travel thresholds must be strict"
        );
    }
    if row["route_support_method"] == "fixed_spacing_midpoint" {
        ensure!(
            number(row, "length_m")
                <= number(row, "sampling_spacing_m") + number(row, "length_tolerance_m"),
            "long-road centroid is not qualified fixed-spacing support"
        );
    }
    if row["route_support_method"] == "constant_synthetic" {
        for source in array(row, "crash_source_release_ids") {
            ensure!(
                eligible(source.as_str().unwrap(), sources)?["access_status"] == "synthetic",
                "constant synthetic routes cannot describe empirical crash input"
            );
        }
    }
    Ok(())
}

fn sum_counts(events: &[&Value], field: &str) -> Result<Option<u64>> {
    let mut total = 0_u64;
    for event in events {
        let Some(value) = event[field].as_u64() else {
            return Ok(None);
        };
        total = total
            .checked_add(value)
            .context("corridor casualty count overflow")?;
    }
    Ok(Some(total))
}

fn fatal_crashes(events: &[&Value]) -> Option<u64> {
    let mut count = 0;
    for event in events {
        if event["severity_class"] == "fatal" || event["fatalities"].as_u64().is_some_and(|n| n > 0)
        {
            count += 1;
        } else if event["severity_class"] == "unknown" && event["fatalities"].is_null() {
            return None;
        }
    }
    Some(count)
}

fn check_crashes<'a>(
    row: &'a Value,
    events: &BTreeMap<CrashKey<'a>, &'a Value>,
    assigned: &mut BTreeSet<Vec<String>>,
    sources: &Index<'_>,
    runs: &Index<'_>,
) -> Result<()> {
    let source_ids: BTreeSet<_> = array(row, "crash_source_release_ids")
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect();
    for source in &source_ids {
        in_run(source, row, sources, runs)?;
    }
    let refs = array(row, "matched_crash_refs");
    if row["crash_match_method"] == "not_performed" {
        ensure!(
            refs.is_empty()
                && [
                    "crash_count",
                    "fatal_crash_count",
                    "fatalities",
                    "hospitalised_casualties",
                    "total_casualties"
                ]
                .iter()
                .all(|field| row[*field].is_null()),
            "unperformed crash matching cannot supply event counts"
        );
        return Ok(());
    }
    let start = instant(text(row, "window_start"))?;
    let end = instant(text(row, "window_end"))?;
    ensure!(start < end, "empty or reversed corridor crash window");
    let mut selected = Vec::new();
    for reference in refs {
        let source = text(reference, "source_release_id");
        let crash_id = text(reference, "source_crash_id");
        ensure!(
            source_ids.contains(source),
            "matched crash source is outside the declared cohort"
        );
        let event = *events
            .get(&(source, crash_id))
            .context("matched crash does not exist")?;
        let mut identity = controls(row);
        identity.extend([source.to_owned(), crash_id.to_owned()]);
        ensure!(
            assigned.insert(identity),
            "crash assigned more than once in the same scenario"
        );
        ensure!(
            event["location_status"] == "located",
            "unlocated crash cannot be assigned to a road"
        );
        let (event_start, event_end) = event_interval(event)?
            .context("unknown crash time cannot be assigned to a time window")?;
        ensure!(
            event_start >= start && event_start < end && event_end <= end,
            "partial crash time support is not wholly inside the analysis window"
        );
        selected.push(event);
    }
    ensure!(
        row["crash_count"].as_u64() == Some(refs.len() as u64),
        "crash count differs from distinct matched identities"
    );
    for field in ["fatalities", "hospitalised_casualties", "total_casualties"] {
        ensure!(
            row[field].as_u64() == sum_counts(&selected, field)?,
            "corridor {field} does not equal retained source counts"
        );
    }
    ensure!(
        row["fatal_crash_count"].as_u64() == fatal_crashes(&selected),
        "fatal crash count is not a fatality count"
    );
    Ok(())
}

fn check_rates(row: &Value, sources: &Index<'_>, runs: &Index<'_>) -> Result<()> {
    if let Some(exposure) = row["traffic_vehicle_km"].as_f64().filter(|n| *n > 0.0) {
        in_run(
            row["traffic_source_release_id"]
                .as_str()
                .context("positive traffic exposure lacks source")?,
            row,
            sources,
            runs,
        )?;
        ensure!(
            instant(text(row, "traffic_period_start"))? == instant(text(row, "window_start"))?
                && instant(text(row, "traffic_period_end"))? == instant(text(row, "window_end"))?,
            "traffic and crash time support differ"
        );
        for (rate, count) in [
            ("crash_rate_per_million_vehicle_km", "crash_count"),
            ("casualty_rate_per_million_vehicle_km", "total_casualties"),
        ] {
            if let Some(numerator) = row[count].as_u64() {
                let expected = numerator as f64 * 1_000_000.0 / exposure;
                ensure!(
                    row[rate].as_f64().is_some_and(|value| close(
                        value,
                        expected,
                        1e-9_f64.max(expected.abs() * 1e-12)
                    )),
                    "corridor rate has wrong count or exposure"
                );
            } else {
                ensure!(row[rate].is_null(), "unknown count cannot provide a rate");
            }
        }
    } else {
        ensure!(
            row["crash_rate_per_million_vehicle_km"].is_null()
                && row["casualty_rate_per_million_vehicle_km"].is_null(),
            "zero or unknown exposure cannot provide a rate"
        );
    }
    Ok(())
}

/// Called only after composed row schemas and shared foreign-key validation.
pub fn validate(bundle: &Value) -> Result<()> {
    let sources: Index<'_> = rows(bundle, "source_release")
        .iter()
        .map(|row| (text(row, "source_release_id"), row))
        .collect();
    let runs: Index<'_> = rows(bundle, "run_manifest")
        .iter()
        .map(|row| (text(row, "run_id"), row))
        .collect();
    let events: BTreeMap<_, _> = rows(bundle, "crash_event")
        .iter()
        .map(|row| {
            (
                (text(row, "source_release_id"), text(row, "source_crash_id")),
                row,
            )
        })
        .collect();
    ensure!(
        events.len() == rows(bundle, "crash_event").len(),
        "duplicate crash identity"
    );
    for event in events.values() {
        check_event(event, &sources, &runs)?;
    }
    let road_keys: BTreeSet<_> = rows(bundle, "road_edge")
        .iter()
        .map(|row| (text(row, "graph_version"), text(row, "edge_id")))
        .collect();
    let mut assigned = BTreeSet::new();
    let mut parents: BTreeMap<Vec<String>, Vec<&Value>> = BTreeMap::new();
    let mut physical_aliases: BTreeMap<Vec<String>, &str> = BTreeMap::new();
    let risks: Index<'_> = rows(bundle, "corridor_risk")
        .iter()
        .map(|row| (text(row, "corridor_id"), row))
        .collect();
    for row in risks.values() {
        check_hosts(row, bundle, &sources, &runs)?;
        check_route(row, &sources)?;
        check_crashes(row, &events, &mut assigned, &sources, &runs)?;
        check_rates(row, &sources, &runs)?;
        let parent = text(row, "parent_edge_id");
        ensure!(
            array(row, "parent_edge_aliases")
                .iter()
                .any(|id| id == parent),
            "physical aliases omit their canonical parent"
        );
        for alias in array(row, "parent_edge_aliases") {
            let alias = alias.as_str().unwrap();
            ensure!(
                road_keys.contains(&(text(row, "graph_version"), alias)),
                "physical alias is not in the admitted graph"
            );
            let mut identity = controls(row);
            identity.push(alias.to_owned());
            ensure!(
                physical_aliases
                    .insert(identity, parent)
                    .is_none_or(|old| old == parent),
                "directed edge reused by two physical parents"
            );
        }
        ensure!(
            number(row, "segment_start_fraction") < number(row, "segment_end_fraction"),
            "empty or reversed segment fraction"
        );
        let mut key = controls(row);
        key.push(parent.to_owned());
        parents.entry(key).or_default().push(row);
    }
    for children in parents.values_mut() {
        let tolerance = children
            .iter()
            .map(|r| number(r, "length_tolerance_m"))
            .fold(0.0, f64::max);
        let parent = number(children[0], "parent_length_m");
        ensure!(
            children
                .iter()
                .all(|r| close(number(r, "parent_length_m"), parent, tolerance)),
            "parent length changes between segments"
        );
        ensure!(
            close(
                children.iter().map(|r| number(r, "length_m")).sum(),
                parent,
                tolerance
            ),
            "segmentation duplicates or loses parent length"
        );
        children.sort_by(|a, b| {
            number(a, "segment_start_fraction").total_cmp(&number(b, "segment_start_fraction"))
        });
        ensure!(
            close(number(children[0], "segment_start_fraction"), 0.0, 1e-8)
                && close(
                    number(children.last().unwrap(), "segment_end_fraction"),
                    1.0,
                    1e-8
                ),
            "parent fraction support is incomplete"
        );
        ensure!(
            children.windows(2).all(|pair| close(
                number(pair[0], "segment_end_fraction"),
                number(pair[1], "segment_start_fraction"),
                1e-8
            )),
            "parent fractions overlap or leave a gap"
        );
    }
    let mut allocations: BTreeMap<Vec<String>, Vec<&Value>> = BTreeMap::new();
    for row in rows(bundle, "corridor_area_allocation") {
        let risk = risks
            .get(text(row, "corridor_id"))
            .context("allocation references an absent corridor")?;
        ensure!(
            row["segment_id"] == risk["segment_id"] && row["run_id"] == risk["run_id"],
            "allocation identity differs from its corridor"
        );
        ensure!(
            close(
                number(row, "overlap_length_m"),
                number(risk, "length_m") * number(row, "overlap_weight"),
                number(risk, "length_tolerance_m")
            ),
            "allocation length differs from its weight"
        );
        allocations
            .entry(
                ["corridor_id", "area_type", "geography_version"]
                    .into_iter()
                    .map(|key| text(row, key).to_owned())
                    .collect(),
            )
            .or_default()
            .push(row);
    }
    for group in allocations.values() {
        let residual = number(group[0], "uncovered_weight");
        ensure!(
            group
                .iter()
                .all(|r| close(number(r, "uncovered_weight"), residual, 1e-8))
                && close(
                    group
                        .iter()
                        .map(|r| number(r, "overlap_weight"))
                        .sum::<f64>()
                        + residual,
                    1.0,
                    1e-8
                ),
            "corridor area allocation does not conserve weight plus residual"
        );
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    fn fixture() -> Value {
        serde_json::from_str(include_str!("../fixtures/corridor/minimal.json")).unwrap()
    }
    #[test]
    fn accepts_independent_authored_reference() {
        validate(&fixture()).unwrap();
    }
    #[test]
    fn rejects_invented_month_day() {
        let mut value = fixture();
        value["tables"]["crash_event"]["rows"][0]["observed_start"] = json!("2025-02-08T00:00:00Z");
        assert!(validate(&value).is_err());
    }
    #[test]
    fn rejects_mvno_brand_count_as_host_count() {
        let mut value = fixture();
        value["tables"]["corridor_risk"]["rows"][0]["available_host_lower"] = json!(2);
        assert!(validate(&value).is_err());
    }
    #[test]
    fn rejects_unknown_host_as_no_coverage() {
        let mut value = fixture();
        value["tables"]["corridor_risk"]["rows"][2]["reception_state"] =
            json!("predicted_no_host_coverage");
        assert!(validate(&value).is_err());
    }
    #[test]
    fn rejects_fatalities_as_fatal_crashes() {
        let mut value = fixture();
        value["tables"]["corridor_risk"]["rows"][1]["fatal_crash_count"] = json!(2);
        assert!(validate(&value).is_err());
    }
    #[test]
    fn rejects_dropped_parent_length() {
        let mut value = fixture();
        value["tables"]["corridor_risk"]["rows"][1]["parent_length_m"] = json!(4000);
        assert!(validate(&value).is_err());
    }
    #[test]
    fn rejects_incomplete_allocation_mass() {
        let mut value = fixture();
        value["tables"]["corridor_area_allocation"]["rows"][0]["overlap_weight"] = json!(0.9);
        assert!(validate(&value).is_err());
    }
    #[test]
    fn does_not_change_non_corridor_bundles() {
        validate(&json!({"tables":{}})).unwrap();
    }
}
