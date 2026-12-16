//! Comparable native outcome/exposure support with an explicit event ledger.
//!
//! Public absence from a bounded funded-site extract never supplies a control.
//! The first adapter qualifies complete event inventories only for explicitly
//! synthetic numerical experiments. Public treatment remains unevaluated until
//! a source-specific inventory and operational evidence adapter is admitted.
use crate::{
    contracts,
    runtime::{Context, Job, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, Duration, NaiveDate, Utc};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Selector {
    source_release_id: String,
    outcome_id: String,
    outcome_definition_version: String,
    measure_type: String,
    subgroup_id: String,
}
impl Selector {
    fn matches(&self, row: &Value) -> bool {
        row["source_release_id"] == self.source_release_id
            && row["outcome_id"] == self.outcome_id
            && row["outcome_definition_version"] == self.outcome_definition_version
            && row["measure_type"] == self.measure_type
            && row["subgroup_id"] == self.subgroup_id
    }
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    outcome_selector: Selector,
    exposure_definition_version: String,
    network_scope_id: String,
    outcomes_contracts: Value,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InventoryUnit {
    area_code: String,
    intervention_ids: Vec<String>,
    inventory_status: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inventory {
    schema_version: String,
    area_type: String,
    geography_version: String,
    study_start: String,
    study_end: String,
    coverage_regime: String,
    network_scope_id: String,
    units: Vec<InventoryUnit>,
}

fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v[key]
        .as_str()
        .filter(|s| !s.is_empty())
        .with_context(|| format!("panel field missing: {key}"))
}
fn instant(s: &str) -> Result<DateTime<Utc>> {
    Ok(DateTime::parse_from_rfc3339(s)
        .context("invalid panel instant")?
        .with_timezone(&Utc))
}
fn date_instant(s: &str) -> Result<DateTime<Utc>> {
    let d = NaiveDate::parse_from_str(s, "%Y-%m-%d").context("invalid operational event date")?;
    ensure!(d.to_string() == s, "event date is not canonical YYYY-MM-DD");
    Ok(d.and_hms_opt(0, 0, 0).unwrap().and_utc())
}
fn timestamp(t: DateTime<Utc>) -> String {
    t.to_rfc3339_opts(chrono::SecondsFormat::Secs, true)
}

/// Each rate and both companions must belong to the same published category.
/// An available Total PPH ERP cannot fill a suppressed component denominator.
fn bound_pph_records(
    row: &Value,
    originals: &BTreeMap<u64, &Value>,
    category: &crate::outcomes_import::CategoryDefinition,
    explicit_category: bool,
) -> bool {
    let record = &row["source_record"];
    if row["outcome_id"] != category.outcome_id
        || row["outcome_definition_version"] != category.definition_id
        || (explicit_category
            && (record["pph_category"] != category.slug
                || record["native_pph_group"] != category.group
                || record["native_pph_condition"] != category.condition))
    {
        return false;
    }
    let measure = match row["measure_type"].as_str() {
        Some("count") => "Number of hospitalisations",
        Some("crude_rate") => "Hospitalisations per 100,000 people (crude)",
        Some("direct_standardised_rate") => {
            "Hospitalisations per 100,000 people (age-standardised)"
        }
        _ => return false,
    };
    if record["native_measure_name"] != measure {
        return false;
    }
    let group = match record["native_demographic_group"].as_str() {
        Some("All persons") => "all_persons",
        Some("Females") => "females",
        Some("Males") => "males",
        Some("0–64") => "age_0_64",
        Some("65+") => "age_65_plus",
        _ => return false,
    };
    if row["subgroup_id"] != group {
        return false;
    }
    [
        (
            "",
            "publisher_flag",
            measure,
            "value",
            row["measure_type"] != "count",
        ),
        (
            "numerator_",
            "numerator_flag",
            "Number of hospitalisations",
            "numerator",
            false,
        ),
        (
            "denominator_",
            "denominator_flag",
            "Estimated resident population",
            "denominator",
            true,
        ),
    ]
    .iter()
    .all(|(prefix, flag, native_measure, field, estimated)| {
        record[format!("{prefix}record_ordinal")]
            .as_u64()
            .and_then(|ordinal| originals.get(&ordinal))
            .is_some_and(|original| {
                let native = &original["values"];
                let Ok((expected, status)) = crate::outcomes_import::numeric(native, *estimated)
                else {
                    return false;
                };
                // Compare meaning as well as byte pointers: a consistently
                // rehashed bundle cannot replace suppression with a value.
                let value_matches = match (&expected, row.get(*field)) {
                    (Value::Null, Some(Value::Null)) => true,
                    (Value::Number(expected), Some(Value::Number(actual))) => {
                        expected.as_f64() == actual.as_f64()
                    }
                    _ => false,
                };
                original["original_record_sha256"]
                    == record[format!("{prefix}original_record_sha256")]
                    && value_matches
                    && row[format!("{field}_status")] == status
                    && native["GeographicUnit"] == "SA3"
                    && native["GeographicCode"] == row["area_code"]
                    && native["Year"] == row["source_period_label"]
                    && native["DemographicGroup"] == record["native_demographic_group"]
                    && native["PPHGroup"] == category.group
                    && native["PPHCondition"] == category.condition
                    && native["MeasureName"] == *native_measure
                    && native["Flag"] == record[*flag]
                    && (!prefix.is_empty()
                        || native["FlagExplanation"] == record["publisher_flag_explanation"])
            })
    })
}

/// A source ZIP and its terms do not prove that caller-authored public values
/// came from that source. Empirical rows must remain the exact selected output
/// of the source-specific importer; source-only fixtures must be synthetic.
fn outcome_provenance(
    ctx: &Context,
    selector: &Selector,
    source: &Value,
    outcomes: &[Value],
) -> Result<Value> {
    if source["access_status"] == "synthetic" {
        return Ok(json!({"admission":"explicitly_synthetic_source_rows","empirical":false}));
    }
    let selected: BTreeSet<_> = outcomes
        .iter()
        .map(serde_json::to_vec)
        .collect::<Result<_, _>>()?;
    let mut producers = Vec::new();
    // Context already verifies direct dependencies, manifests, artifacts,
    // original source bytes and terms. This check binds their producer meaning.
    for dependency in &ctx.job.dependencies {
        let parent = dependency
            .path
            .parent()
            .context("panel dependency has no directory")?;
        if !parent.join("manifest.json").is_file() {
            continue;
        }
        let manifest = contracts::read_json(&parent.join("manifest.json"))?;
        if manifest["command"] != "dhe run outcomes-import --offline" {
            continue;
        }
        let bundle = contracts::read_json(&dependency.path)?;
        let rows: Vec<_> = contracts::rows(&bundle, "outcome_panel")
            .iter()
            .filter(|row| selector.matches(row))
            .collect();
        if rows.is_empty() {
            continue;
        }
        let job: Job =
            serde_json::from_value(contracts::read_json(&parent.join("job.original.json"))?)?;
        let category = crate::outcomes_import::category_for_parameters(&job.parameters)?;
        let explicit_category = job.parameters["adapter"] == "aihw_hpf76_sa3_category_v1";
        let originals: Vec<_> = job
            .assets
            .iter()
            .filter(|asset| {
                asset.role == "outcomes_original"
                    && asset.receipt["source_release_id"] == selector.source_release_id
            })
            .collect();
        ensure!(
            job.operation == "outcomes-import"
                && originals.len() == 1
                && originals[0].receipt == *source
                && selector.outcome_id == category.outcome_id
                && selector.outcome_definition_version == category.definition_id,
            "public outcome producer does not bind the selected original source and adapter"
        );
        let diagnostics = &manifest["parameters"]["adapter_diagnostics"];
        ensure!(
            diagnostics["adapter"] == job.parameters["adapter"]
                && diagnostics["source_release_id"] == selector.source_release_id
                && diagnostics["synthetic"] == false
                && ["area_codes", "subgroups", "measure_types"]
                    .iter()
                    .all(|key| diagnostics[*key] == job.parameters[*key])
                && (!explicit_category
                    || (diagnostics["pph_category"] == job.parameters["pph_category"]
                        && diagnostics["native_pph_group"] == category.group
                        && diagnostics["native_pph_condition"] == category.condition
                        && diagnostics["outcome_id"] == category.outcome_id
                        && diagnostics["outcome_definition_version"] == category.definition_id))
                && manifest["outputs"].as_array().is_some_and(|outputs| outputs
                    .iter()
                    .any(|output| output["table"] == "outcome_panel"))
                && rows.iter().all(|row| row["run_id"] == manifest["run_id"]),
            "public outcome rows are not the selected import producer's own output"
        );
        let imported: BTreeSet<_> = rows
            .iter()
            .map(serde_json::to_vec)
            .collect::<Result<_, _>>()?;
        ensure!(
            rows.len() == outcomes.len() && imported == selected,
            "public outcome selection differs from the exact qualified import output"
        );
        let artifacts = manifest["parameters"]["artifact_files"]
            .as_array()
            .context("public outcome producer artifact inventory missing")?;
        let selection_receipt = artifacts
            .iter()
            .find(|file| file["path"] == "source-selection.json")
            .context("public outcome producer lacks its hashed source selection")?;
        let selection = contracts::read_json(&parent.join("source-selection.json"))?;
        let original_selection =
            crate::outcomes_import::extract_source(ctx, originals[0], &job.parameters)?;
        ensure!(
            selection == original_selection,
            "public outcome producer source selection differs from the qualified original source bytes"
        );
        let selection_rows = selection["rows"]
            .as_array()
            .context("public outcome source selection records missing")?;
        let source_rows: BTreeMap<_, _> = selection_rows
            .iter()
            .filter_map(|row| {
                row["record_ordinal"]
                    .as_u64()
                    .filter(|ordinal| *ordinal > 0)
                    .map(|ordinal| (ordinal, row))
            })
            .collect();
        ensure!(
            source_rows.len() == selection_rows.len()
                && selection["member_sha256"] == diagnostics["source_member_sha256"]
                && rows.iter().all(|row| {
                    let record = &row["source_record"];
                    record["synthetic"] == false
                        && record["member_sha256"] == selection["member_sha256"]
                        && job.parameters["area_codes"]
                            .as_array()
                            .is_some_and(|codes| codes.contains(&row["area_code"]))
                        && job.parameters["measure_types"]
                            .as_array()
                            .is_some_and(|measures| measures.contains(&row["measure_type"]))
                        && job.parameters["subgroups"]
                            .as_array()
                            .is_some_and(|groups| {
                                groups.contains(&record["native_demographic_group"])
                            })
                        && bound_pph_records(row, &source_rows, &category, explicit_category)
                }),
            "public outcome producer source selection does not bind the selected native records"
        );
        producers.push(json!({"admission":"qualified_outcomes_import","empirical":true,
            "bundle_sha256":dependency.sha256,"run_id":manifest["run_id"],
            "source_selection_sha256":selection_receipt["sha256"],"selected_outcome_rows":rows.len()}));
    }
    ensure!(
        producers.len() == 1,
        "public outcomes require exactly one verified direct outcomes-import producer; authored public canonical rows are not admitted"
    );
    Ok(producers.remove(0))
}

#[derive(Clone)]
struct Timing {
    lower: DateTime<Utc>,
    upper: DateTime<Utc>,
    precision: String,
    event: String,
}

fn timing(row: &Value) -> Result<Option<Timing>> {
    // Explicit service start is primary, with commissioning as an operational
    // fallback; generic completion/award/construction never qualify.
    for event in ["service_start", "commissioned"] {
        let field = format!("{event}_date");
        if let Some(date) = row[&field].as_str() {
            let lower = date_instant(date)?;
            return Ok(Some(Timing {
                lower,
                upper: lower + Duration::days(1),
                precision: "day".into(),
                event: event.into(),
            }));
        }
        let intervals: Vec<_> = row["date_intervals"]
            .as_array()
            .context("intervention interval list missing")?
            .iter()
            .filter(|x| x["event"] == event)
            .collect();
        ensure!(intervals.len() <= 1, "duplicate operational event interval");
        if let Some(interval) = intervals.first() {
            let lower = date_instant(text(interval, "start")?)?;
            let upper = date_instant(text(interval, "end")?)?;
            ensure!(upper > lower, "empty operational date interval");
            return Ok(Some(Timing {
                lower,
                upper,
                precision: text(interval, "date_precision")?.into(),
                event: event.into(),
            }));
        }
    }
    Ok(None)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid outcomes-panel parameters")?;
    ensure!(
        ctx.job
            .assets
            .iter()
            .all(|asset| asset.role == "treatment_inventory"
                && asset.receipt["access_status"] == "synthetic"),
        "outcomes panel accepts only synthetic treatment_inventory assets; empirical outcomes require their qualified import producer"
    );
    ensure!(
        p.outcomes_contracts["version"] == "0.1.0",
        "outcomes panel definition version missing"
    );
    let definitions = p.outcomes_contracts["exposure_definitions"]
        .as_array()
        .context("exposure definitions missing")?;
    let matching: Vec<_> = definitions
        .iter()
        .filter(|d| d["exposure_definition_version"] == p.exposure_definition_version)
        .collect();
    ensure!(
        matching.len() == 1,
        "panel exposure definition must resolve exactly once"
    );
    let definition = matching[0];
    let study_start = instant(text(definition, "study_start")?)?;
    let study_end = instant(text(definition, "study_end")?)?;
    ensure!(study_end > study_start, "study window is empty");
    let scopes = p.outcomes_contracts["network_scopes"]
        .as_array()
        .context("network scopes missing")?;
    let matching: Vec<_> = scopes
        .iter()
        .filter(|s| s["network_scope_id"] == p.network_scope_id)
        .collect();
    ensure!(
        matching.len() == 1,
        "network scope must resolve exactly once"
    );
    let scope = &matching[0]["definition"];
    let selector = &p.outcome_selector;
    let inherited_count = contracts::rows(&ctx.bundle, "outcome_panel").len();
    let mut outcomes: Vec<_> = contracts::rows(&ctx.bundle, "outcome_panel")
        .iter()
        .filter(|r| selector.matches(r))
        .cloned()
        .collect();
    ensure!(
        !outcomes.is_empty() && outcomes.len() <= 100_000,
        "bounded outcome selector is empty or too large"
    );
    outcomes.sort_by(|a, b| {
        (a["area_code"].as_str(), a["period_start"].as_str())
            .cmp(&(b["area_code"].as_str(), b["period_start"].as_str()))
    });
    let area_type = text(&outcomes[0], "area_type")?.to_string();
    let geography = text(&outcomes[0], "geography_version")?.to_string();
    ensure!(
        outcomes
            .iter()
            .all(|r| r["area_type"] == area_type && r["geography_version"] == geography),
        "one panel cannot silently mix native geography types or boundary editions"
    );
    let source_receipts: BTreeMap<String, Value> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .map(|r| (r["source_release_id"].as_str().unwrap().into(), r.clone()))
        .collect();
    let source = source_receipts
        .get(&selector.source_release_id)
        .context("outcome source is not admitted")?;
    let synthetic_outcome = source["access_status"] == "synthetic";
    let outcome_provenance = outcome_provenance(ctx, selector, source, &outcomes)?;
    let hashes: Vec<_> = source_receipts
        .values()
        .filter(|r| r["receipt_status"] == "verified_asset")
        .map(|r| json!({"source_release_id":r["source_release_id"],"sha256":r["sha256"]}))
        .collect();
    let mut by_area: BTreeMap<String, Vec<Value>> = BTreeMap::new();
    let mut keys = BTreeSet::new();
    let mut overlapping = false;
    let mut nonannual = false;
    for row in &outcomes {
        let code = text(row, "area_code")?.to_string();
        let start = instant(text(row, "period_start")?)?;
        let end = instant(text(row, "period_end")?)?;
        ensure!(
            start >= study_start && end <= study_end && end > start,
            "outcome lies outside the frozen study window"
        );
        ensure!(
            keys.insert((code.clone(), start, end)),
            "duplicate native outcome area/window"
        );
        if let Some(previous) = by_area.get(&code).and_then(|x| x.last()) {
            overlapping |= start < instant(text(previous, "period_end")?)?;
        }
        overlapping |= row["window_dependency"] == "overlapping";
        nonannual |= row["observation_window_type"] != "annual";
        by_area.entry(code).or_default().push(row.clone());
    }
    let mut areas = BTreeMap::new();
    for code in by_area.keys() {
        let found: Vec<_> = contracts::rows(&ctx.bundle, "area")
            .iter()
            .filter(|r| {
                r["area_type"] == area_type
                    && r["area_code"] == *code
                    && r["geography_version"] == geography
            })
            .collect();
        ensure!(
            found.len() == 1,
            "panel native area key must resolve exactly once"
        );
        ensure!(
            found[0]["is_spatial"] == true && found[0]["geometry"].as_str().is_some(),
            "selected panel areas require native polygons; absent geometry cannot establish untreated controls"
        );
        areas.insert(code.clone(), found[0].clone());
    }
    let interventions = contracts::rows(&ctx.bundle, "intervention").to_vec();
    ensure!(
        interventions.len() <= 10_000,
        "intervention inventory exceeds bounded panel adapter"
    );
    let mut spatial: BTreeMap<String, Vec<Value>> =
        by_area.keys().map(|k| (k.clone(), Vec::new())).collect();
    let mut assignment_ledger = Vec::new();
    let mut ambiguous_areas = BTreeSet::new();
    // An unlocated event may lie in any selected unit. Its omission from a
    // spatial join is uncertainty, never evidence of an untreated unit.
    let has_unlocated_events = interventions.iter().any(|r| r["geometry"].is_null());
    let area_values = areas
        .iter()
        .filter_map(|(code, area)| {
            area["geometry"].as_str().map(|g| {
                format!(
                    "({},ST_GeomFromWKB(from_hex({})))",
                    sql_literal(code),
                    sql_literal(g)
                )
            })
        })
        .collect::<Vec<_>>();
    let point_values = interventions
        .iter()
        .filter_map(|row| {
            row["geometry"].as_str().map(|g| {
                format!(
                    "({},ST_GeomFromWKB(from_hex({})))",
                    sql_literal(row["intervention_id"].as_str().unwrap()),
                    sql_literal(g)
                )
            })
        })
        .collect::<Vec<_>>();
    let mut spatial_matches: BTreeMap<String, Vec<String>> = BTreeMap::new();
    if !area_values.is_empty() && !point_values.is_empty() {
        for found in ctx.query(&format!("SELECT a.area_code,p.intervention_id FROM (VALUES {}) a(area_code,geom) \
            JOIN (VALUES {}) p(intervention_id,geom) ON ST_Covers(a.geom,p.geom) ORDER BY p.intervention_id,a.area_code;",
            area_values.join(","),point_values.join(",")))? {
            spatial_matches.entry(text(&found,"intervention_id")?.into()).or_default()
                .push(text(&found,"area_code")?.into());
        }
    }
    for event in &interventions {
        let Some(_) = event["geometry"].as_str() else {
            assignment_ledger.push(json!({"intervention_id":event["intervention_id"],"assignment_status":"unknown_geometry","areas":[]}));
            continue;
        };
        let matches = spatial_matches
            .get(text(event, "intervention_id")?)
            .cloned()
            .unwrap_or_default();
        let status = if matches.len() == 1 {
            "unique_native_area"
        } else if matches.is_empty() {
            "outside_selected_support"
        } else {
            "ambiguous_boundary"
        };
        if matches.len() == 1 {
            spatial.get_mut(&matches[0]).unwrap().push(event.clone());
        } else if matches.len() > 1 {
            ambiguous_areas.extend(matches.iter().cloned());
        }
        assignment_ledger.push(json!({"intervention_id":event["intervention_id"],"assignment_status":status,"areas":matches}));
    }
    let mut complete_units = BTreeSet::new();
    let mut coverage_regime = "unknown".to_string();
    if let Some(asset) = ctx
        .job
        .assets
        .iter()
        .find(|a| a.role == "treatment_inventory")
    {
        ensure!(
            asset.receipt["access_status"] == "synthetic" && synthetic_outcome,
            "complete inventory adapter is qualified only for explicit synthetic experiments; public inventory admission remains unqualified"
        );
        ensure!(
            source_receipts
                .values()
                .all(|s| s["access_status"] == "synthetic"),
            "synthetic inventory cannot grant treatment/control status to mixed empirical inputs"
        );
        let inventory: Inventory = serde_json::from_value(contracts::read_json(&asset.path)?)?;
        ensure!(
            inventory.schema_version == "synthetic_event_inventory_v1"
                && inventory.area_type == area_type
                && inventory.geography_version == geography
                && inventory.network_scope_id == p.network_scope_id
                && instant(&inventory.study_start)? == study_start
                && instant(&inventory.study_end)? == study_end,
            "inventory source support/scope/study window differs from the frozen panel definition"
        );
        ensure!(
            ["carrier_legacy", "acma_2026", "unknown"]
                .contains(&inventory.coverage_regime.as_str()),
            "unknown coverage regime"
        );
        let scoped_regimes: BTreeSet<_> = contracts::rows(&ctx.bundle, "coverage_prediction")
            .iter()
            .filter(|prediction| {
                scope["members"].as_array().is_some_and(|members| {
                    members.iter().any(|member| {
                        member.as_object().is_some_and(|fields| {
                            fields.iter().all(|(key, value)| &prediction[key] == value)
                        })
                    })
                })
            })
            .map(|prediction| prediction["coverage_regime"].as_str().unwrap().to_string())
            .collect();
        if scope["scope_status"] == "identified_members" {
            ensure!(
                scoped_regimes.len() == 1 && scoped_regimes.contains(&inventory.coverage_regime),
                "inventory coverage regime differs from exact scoped predictions; incompatible regimes require a qualified bridge"
            );
        } else {
            ensure!(
                inventory.coverage_regime == "unknown",
                "unassessed scope cannot declare a coverage regime"
            );
        }
        coverage_regime = inventory.coverage_regime;
        let mut listed = BTreeSet::new();
        for unit in inventory.units {
            ensure!(
                by_area.contains_key(&unit.area_code) && listed.insert(unit.area_code.clone()),
                "inventory has duplicate or unselected area"
            );
            ensure!(
                unit.inventory_status == "complete",
                "only complete synthetic inventory status is qualified"
            );
            let expected: BTreeSet<_> = unit.intervention_ids.iter().cloned().collect();
            ensure!(
                expected.len() == unit.intervention_ids.len(),
                "duplicate inventory intervention identity"
            );
            let actual: BTreeSet<_> = spatial[&unit.area_code]
                .iter()
                .map(|r| r["intervention_id"].as_str().unwrap().to_string())
                .collect();
            ensure!(
                actual == expected,
                "inventory event identities differ from native point-in-area assignment"
            );
            if !has_unlocated_events && !ambiguous_areas.contains(&unit.area_code) {
                complete_units.insert(unit.area_code);
            }
        }
        ensure!(
            listed == by_area.keys().cloned().collect(),
            "complete synthetic inventory omits selected native units"
        );
    }
    let mut exposures = Vec::new();
    let mut unit_ledger = Vec::new();
    let mut counts: BTreeMap<String, usize> = BTreeMap::new();
    for (code, rows) in &by_area {
        let linked = &spatial[code];
        let mut timing_values = Vec::new();
        let mut reasons = Vec::new();
        if !complete_units.contains(code) {
            reasons
                .push("complete scope-specific intervention inventory is not admitted".to_string());
        }
        if ambiguous_areas.contains(code) {
            reasons.push("a source point intersects multiple selected native areas".to_string());
        }
        if has_unlocated_events {
            reasons.push(
                "unlocated source interventions prevent complete spatial inventory".to_string(),
            );
        }
        if definition["treatment_kind"] != "commissioning" {
            reasons.push("measured coverage gain or unresolved exposure is not a verified commissioning event".to_string());
        }
        if scope["scope_status"] != "identified_members" {
            reasons.push("network scope is not assessed".to_string());
        }
        for intervention in linked {
            let source_id = text(intervention, "source_release_id")?;
            let event_source = source_receipts
                .get(source_id)
                .context("intervention source absent")?;
            // Public named events are kept in the ledger, but the current public
            // source lacks complete inventory and cannot assign a causal cohort.
            let native_timing = timing(intervention)?;
            if native_timing.is_none() {
                reasons.push(format!(
                    "{} has no independently named commissioned/service-start event",
                    text(intervention, "intervention_id")?
                ));
            }
            if event_source["access_status"] != "synthetic" {
                reasons.push(
                    "public event/inventory closure is not qualified by this bounded adapter"
                        .to_string(),
                );
            }
            let members = scope["members"]
                .as_array()
                .context("network scope members missing")?;
            let member = members.iter().any(|m| {
                !intervention["operator_id"].is_null()
                    && m["operator_id"] == intervention["operator_id"]
            });
            if !member {
                reasons.push(
                    "intervention source/operator does not resolve to an eligible scope member"
                        .to_string(),
                );
            }
            if let Some(t) = native_timing {
                timing_values.push(t);
            }
        }
        timing_values.sort_by_key(|t| t.lower);
        let earliest_value = timing_values.first().cloned().map(|mut first| {
            let upper = timing_values.iter().map(|t| t.upper).min().unwrap();
            let precisions: BTreeSet<_> = timing_values
                .iter()
                .filter(|t| t.lower == first.lower || t.upper == upper)
                .map(|t| t.precision.clone())
                .collect();
            first.precision = if precisions.len() == 1 {
                precisions.first().unwrap().clone()
            } else {
                "unknown".into()
            };
            first.upper = upper;
            first
        });
        let earliest = earliest_value.as_ref();
        let mut cohort = None;
        let mut cohort_start = None;
        if let Some(event) = earliest {
            let supported: Vec<_> = rows
                .iter()
                .filter(|r| {
                    instant(r["period_start"].as_str().unwrap()).is_ok_and(|s| s <= event.lower)
                        && instant(r["period_end"].as_str().unwrap())
                            .is_ok_and(|e| event.upper <= e)
                })
                .collect();
            if supported.len() == 1 && event.precision != "unknown" {
                cohort_start = Some(instant(text(supported[0], "period_start")?)?);
                cohort = Some(format!("cohort:{}", text(supported[0], "period_start")?));
            } else {
                reasons.push("operational date interval is not contained in exactly one observed native period".to_string());
            }
        }
        reasons.sort();
        reasons.dedup();
        let qualified = reasons.is_empty();
        if qualified {
            ensure!(
                ["sites", "site_count"].contains(&text(definition, "intensity_unit")?),
                "commissioning intensity is a count of sites, not connected population"
            );
        }
        let reason = if qualified {
            "Complete explicitly synthetic inventory and named operational events; eligible in the declared cohort/control design.".to_string()
        } else {
            reasons.join("; ")
        };
        for outcome in rows {
            let start = instant(text(outcome, "period_start")?)?;
            let end = instant(text(outcome, "period_end")?)?;
            let status = if !qualified {
                "unknown"
            } else if earliest.is_none() {
                "study_never_treated"
            } else if start >= cohort_start.unwrap() {
                "treated"
            } else {
                "not_yet_treated"
            };
            *counts.entry(status.into()).or_default() += 1;
            let mut row = ctx.row("exposure_panel", None)?;
            for (field, value) in [
                ("area_type", json!(area_type)),
                ("area_code", json!(code)),
                ("geography_version", json!(geography)),
                ("period_start", outcome["period_start"].clone()),
                ("period_end", outcome["period_end"].clone()),
                ("period_type", outcome["period_type"].clone()),
                ("date_precision", outcome["date_precision"].clone()),
                (
                    "source_period_label",
                    outcome["source_period_label"].clone(),
                ),
                (
                    "exposure_definition_version",
                    json!(p.exposure_definition_version),
                ),
                ("network_scope_id", json!(p.network_scope_id)),
                (
                    "intervention_ids",
                    json!(
                        linked
                            .iter()
                            .map(|r| &r["intervention_id"])
                            .collect::<Vec<_>>()
                    ),
                ),
                ("treatment_status", json!(status)),
                (
                    "treatment_date_lower",
                    earliest.map_or(Value::Null, |t| json!(timestamp(t.lower))),
                ),
                (
                    "treatment_date_upper",
                    earliest.map_or(Value::Null, |t| json!(timestamp(t.upper))),
                ),
                (
                    "treatment_date_precision",
                    json!(earliest.map_or("unknown", |t| t.precision.as_str())),
                ),
                (
                    "treatment_cohort_id",
                    if qualified {
                        json!(cohort)
                    } else {
                        Value::Null
                    },
                ),
                (
                    "cohort_status",
                    json!(if !qualified {
                        "unknown"
                    } else if earliest.is_none() {
                        "not_applicable"
                    } else {
                        "observed"
                    }),
                ),
                ("intensity_unit", definition["intensity_unit"].clone()),
                (
                    "uncertainty_type",
                    json!(if qualified {
                        "synthetic_ground_truth"
                    } else {
                        "not_evaluated"
                    }),
                ),
                ("coverage_regime", json!(coverage_regime)),
                ("regime_bridge_id", Value::Null),
                (
                    "allocation_method",
                    json!("native_point_in_native_area_no_health_disaggregation"),
                ),
                (
                    "comparison_eligible",
                    if qualified { json!(true) } else { Value::Null },
                ),
                ("eligibility_reason", json!(reason)),
                ("feature_source_hashes", json!(hashes)),
            ] {
                row.insert(field.into(), value);
            }
            if qualified {
                let lower = timing_values.iter().filter(|t| t.upper <= end).count() as f64;
                let upper = timing_values.iter().filter(|t| t.lower < end).count() as f64;
                if let Some(minimum) = definition["intensity_minimum"].as_f64() {
                    ensure!(
                        lower >= minimum,
                        "site intensity below frozen admissible range"
                    );
                }
                if let Some(maximum) = definition["intensity_maximum"].as_f64() {
                    ensure!(
                        upper <= maximum,
                        "site intensity above frozen admissible range"
                    );
                }
                if lower == upper {
                    row.insert("intensity".into(), json!(lower));
                    row.insert("intensity_status".into(), json!("observed"));
                } else {
                    // Binary first-commissioning status may be established
                    // while a later site's date crosses this period boundary.
                    // Keep the bounded site count without inventing a midpoint.
                    row.insert("intensity_lower".into(), json!(lower));
                    row.insert("intensity_upper".into(), json!(upper));
                    row.insert("intensity_lower_status".into(), json!("estimated"));
                    row.insert("intensity_upper_status".into(), json!("estimated"));
                    row.insert(
                        "uncertainty_type".into(),
                        json!("operational_date_interval"),
                    );
                }
            }
            if outcome["denominator_unit"] == "persons" && outcome["denominator"].as_f64().is_some()
            {
                row.insert(
                    "eligible_population_persons".into(),
                    outcome["denominator"].clone(),
                );
                row.insert(
                    "eligible_population_persons_status".into(),
                    outcome["denominator_status"].clone(),
                );
                row.insert(
                    "unevaluated_population_persons".into(),
                    if qualified {
                        json!(0.0)
                    } else {
                        outcome["denominator"].clone()
                    },
                );
                row.insert(
                    "unevaluated_population_persons_status".into(),
                    if qualified {
                        json!("observed")
                    } else {
                        outcome["denominator_status"].clone()
                    },
                );
            }
            exposures.push(Value::Object(row));
        }
        unit_ledger.push(json!({"area_type":area_type,"area_code":code,"geography_version":geography,
            "inventory_complete":complete_units.contains(code),"operational_events":timing_values.iter().map(|t|json!({"event":t.event,
                "lower":timestamp(t.lower),"upper":timestamp(t.upper),"precision":t.precision})).collect::<Vec<_>>(),
            "cohort":cohort,"comparison_eligible":qualified,"reasons":reasons}));
    }
    let comparability = json!({"version":"0.1.0","selected_outcome_source_release_id":selector.source_release_id,
        "selected_outcome_rows":outcomes.len(),"inherited_outcome_rows":inherited_count,"exposure_rows":exposures.len(),
        "native_area_type":area_type,"geography_version":geography,"native_area_count":by_area.len(),
        "study_start":timestamp(study_start),"study_end":timestamp(study_end),"exposure_status_counts":counts,
        "overlapping_outcome_windows":overlapping,"nonannual_outcome_windows":nonannual,
        "coverage_regime":coverage_regime,"regime_bridge_id":null,"coverage_missing_is_zero":false,
        "boundary_crosswalk_applied":false,"health_rates_disaggregated":false,"connected_population_inferred":false,
        "assessment_status":"descriptive_only","synthetic":synthetic_outcome,"outcome_provenance":outcome_provenance,
        "selection_projection":{"original_dependency_bundles_preserved":true,"omitted_inherited_outcome_rows":inherited_count-outcomes.len()},
        "assignment_ledger":assignment_ledger,"unit_ledger":unit_ledger,
        "limitations":["Geographic commissioning is a policy exposure, not proof that all residents gained service.",
            "A bounded source inventory cannot establish absence of treatment or valid controls.",
            "Only explicitly synthetic complete inventories receive known treatment/control labels in this adapter.",
            "Outcome series, baseline covariates, COVID, service changes, migration and spillovers require separate scientific assessment."]});
    fs::write(
        ctx.output.join("comparability.json"),
        serde_json::to_vec_pretty(&comparability)?,
    )?;
    fs::write(ctx.output.join("selected-outcome-keys.json"),serde_json::to_vec_pretty(&outcomes.iter().map(|r|json!({
        "source_release_id":r["source_release_id"],"area_type":r["area_type"],"area_code":r["area_code"],
        "geography_version":r["geography_version"],"period_start":r["period_start"],"period_end":r["period_end"],
        "outcome_id":r["outcome_id"],"outcome_definition_version":r["outcome_definition_version"],
        "measure_type":r["measure_type"],"subgroup_id":r["subgroup_id"]})).collect::<Vec<_>>())?)?;
    // Projection is explicit in comparability.json. The original immutable
    // producer bundle remains a verified dependency with all of its source rows.
    ctx.bundle["tables"]["outcome_panel"]["rows"] = json!([]);
    ctx.write_table("outcome_panel", outcomes)?;
    ctx.write_table("exposure_panel", exposures)?;
    Ok(comparability)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn category_records(slug: &str) -> (Value, Vec<Value>) {
        let category = crate::outcomes_import::category_for_parameters(&json!({
            "adapter":"aihw_hpf76_sa3_category_v1", "pph_category":slug
        }))
        .unwrap();
        let measures = [
            "Hospitalisations per 100,000 people (crude)",
            "Number of hospitalisations",
            "Estimated resident population",
        ];
        let originals: Vec<_> = measures
            .iter()
            .enumerate()
            .map(|(i, measure)| {
                json!({"record_ordinal":i+1,"original_record_sha256":format!("record-{}",i+1),
                    "values":{"GeographicUnit":"SA3","GeographicCode":"80103","Year":"2017–18",
                        "DemographicGroup":"All persons","PPHGroup":category.group,
                        "PPHCondition":category.condition,"MeasureName":measure,
                        "MeasureValue":"","Flag":"n.p.","FlagExplanation":"Not published"}})
            })
            .collect();
        let row = json!({"outcome_id":category.outcome_id,
            "outcome_definition_version":category.definition_id,"area_code":"80103",
            "source_period_label":"2017–18","subgroup_id":"all_persons","measure_type":"crude_rate",
            "value":null,"value_status":"suppressed","numerator":null,"numerator_status":"suppressed",
            "denominator":null,"denominator_status":"suppressed",
            "source_record":{"record_ordinal":1,"original_record_sha256":"record-1",
                "native_measure_name":measures[0],"native_demographic_group":"All persons",
                "pph_category":category.slug,"native_pph_group":category.group,"native_pph_condition":category.condition,
                "publisher_flag":"n.p.","publisher_flag_explanation":"Not published",
                "numerator_record_ordinal":2,"numerator_original_record_sha256":"record-2","numerator_flag":"n.p.",
                "denominator_record_ordinal":3,"denominator_original_record_sha256":"record-3","denominator_flag":"n.p."}});
        (row, originals)
    }

    fn category_binding(row: &Value, originals: &[Value], slug: &str, explicit: bool) -> bool {
        let category = crate::outcomes_import::category_for_parameters(&json!({
            "adapter":"aihw_hpf76_sa3_category_v1", "pph_category":slug
        }))
        .unwrap();
        let records = originals
            .iter()
            .map(|record| (record["record_ordinal"].as_u64().unwrap(), record))
            .collect();
        bound_pph_records(row, &records, &category, explicit)
    }

    #[test]
    fn suppressed_category_cannot_borrow_total_pph_population_or_numerator() {
        let (row, originals) = category_records("chronic");
        assert!(category_binding(&row, &originals, "chronic", true));
        for companion in [1, 2] {
            let mut changed = originals.clone();
            changed[companion]["values"]["PPHGroup"] = json!("Total PPH");
            changed[companion]["values"]["PPHCondition"] = json!("Total PPH");
            // Even a consistently rehashed companion still has the wrong meaning.
            changed[companion]["original_record_sha256"] = json!("replacement");
            let mut rebound = row.clone();
            let field = if companion == 1 {
                "numerator_original_record_sha256"
            } else {
                "denominator_original_record_sha256"
            };
            rebound["source_record"][field] = json!("replacement");
            assert!(!category_binding(&rebound, &changed, "chronic", true));
        }
    }

    #[test]
    fn category_binding_rejects_changed_native_grain_measure_and_flags() {
        let (row, originals) = category_records("vaccine_preventable");
        for (field, value) in [
            ("PPHCondition", "Total acute"),
            ("GeographicCode", "30601"),
            ("Year", "2018–19"),
            ("DemographicGroup", "Females"),
            ("MeasureName", "Number of hospitalisations"),
            ("Flag", ""),
        ] {
            let mut changed = originals.clone();
            changed[2]["values"][field] = json!(value);
            assert!(!category_binding(
                &row,
                &changed,
                "vaccine_preventable",
                true
            ));
        }
        let mut changed = row.clone();
        changed["source_record"]["denominator_record_ordinal"] = json!(999);
        assert!(!category_binding(
            &changed,
            &originals,
            "vaccine_preventable",
            true
        ));
        changed = row.clone();
        changed["outcome_id"] = json!("potentially_preventable_hospitalisations");
        assert!(!category_binding(
            &changed,
            &originals,
            "vaccine_preventable",
            true
        ));
    }

    #[test]
    fn genuine_suppressed_record_pointers_cannot_admit_invented_values() {
        let (row, originals) = category_records("chronic");
        for field in ["value", "numerator", "denominator"] {
            let mut changed = row.clone();
            changed[field] = json!(1604);
            changed[format!("{field}_status")] = json!("estimated");
            assert!(!category_binding(&changed, &originals, "chronic", true));
            changed[field] = Value::Null;
            assert!(!category_binding(&changed, &originals, "chronic", true));
        }
    }

    #[test]
    fn observed_native_values_bind_independent_numeric_statuses() {
        let (mut row, mut originals) = category_records("acute");
        for (index, (field, value, status, flag)) in [
            ("value", 20, "estimated", "publisher_flag"),
            ("numerator", 5, "observed", "numerator_flag"),
            ("denominator", 1000, "estimated", "denominator_flag"),
        ]
        .iter()
        .enumerate()
        {
            originals[index]["values"]["MeasureValue"] = json!(value.to_string());
            originals[index]["values"]["Flag"] = json!("");
            originals[index]["values"]["FlagExplanation"] = json!("");
            row[*field] = json!(value);
            row[format!("{field}_status")] = json!(status);
            row["source_record"][*flag] = json!("");
        }
        row["source_record"]["publisher_flag_explanation"] = json!("");
        assert!(category_binding(&row, &originals, "acute", true));
        for field in ["value", "numerator", "denominator"] {
            let mut changed = row.clone();
            changed[field] = json!(12345);
            assert!(!category_binding(&changed, &originals, "acute", true));
            changed = row.clone();
            changed[format!("{field}_status")] = json!("unknown");
            assert!(!category_binding(&changed, &originals, "acute", true));
        }
    }

    #[test]
    fn legacy_total_binding_preserves_original_record_shape() {
        let (mut row, originals) = category_records("total_pph");
        for field in ["pph_category", "native_pph_group", "native_pph_condition"] {
            row["source_record"].as_object_mut().unwrap().remove(field);
        }
        assert!(category_binding(&row, &originals, "total_pph", false));
        assert!(!category_binding(&row, &originals, "total_pph", true));
        assert!(!category_binding(&row, &originals, "acute", false));
    }

    #[test]
    fn generic_completion_does_not_create_an_operational_event() {
        let row = json!({"status":"Complete","award_date":"2019-01-01","construction_date":null,
            "commissioned_date":null,"service_start_date":null,"date_intervals":[]});
        assert!(timing(&row).unwrap().is_none());
    }
    #[test]
    fn month_keeps_its_half_open_interval() {
        let row = json!({"commissioned_date":null,"service_start_date":null,"date_intervals":[
            {"event":"service_start","start":"2020-06-01","end":"2020-07-01","date_precision":"month"}]});
        let event = timing(&row).unwrap().unwrap();
        assert_eq!(timestamp(event.lower), "2020-06-01T00:00:00Z");
        assert_eq!(timestamp(event.upper), "2020-07-01T00:00:00Z");
        assert_eq!(event.precision, "month");
    }
}
