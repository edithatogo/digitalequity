//! Shared row contracts plus the production bundle envelope. No network resolvers.
use anyhow::{Context, Result, ensure};
use serde::de::{self, MapAccess, SeqAccess, Visitor};
use serde::{Deserialize, Deserializer};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet, HashSet},
    fmt, fs,
    path::Path,
    sync::OnceLock,
};

pub const CONNECTIVITY_TABLES: [&str; 2] = ["connectivity_observation", "coverage_discrepancy"];
pub const CARE_TABLES: [&str; 2] = ["care_origin", "care_access"];
pub const CORRIDOR_TABLES: [&str; 3] = ["crash_event", "corridor_risk", "corridor_area_allocation"];
pub const INDOOR_TABLES: [&str; 3] = ["building", "terrain_tile", "indoor_viability"];
pub const OUTCOMES_TABLES: [&str; 3] = ["outcome_panel", "exposure_panel", "event_study_estimate"];
pub const DISASTER_TABLES: [&str; 4] = [
    "hazard_extent",
    "outage_event",
    "infrastructure_dependency",
    "isolation_scenario",
];

fn owned_tables() -> impl Iterator<Item = &'static str> {
    CONNECTIVITY_TABLES
        .into_iter()
        .chain(CARE_TABLES)
        .chain(CORRIDOR_TABLES)
        .chain(DISASTER_TABLES)
        .chain(INDOOR_TABLES)
        .chain(OUTCOMES_TABLES)
}

pub fn schema() -> &'static Value {
    static VALUE: OnceLock<Value> = OnceLock::new();
    VALUE.get_or_init(|| {
        let mut shared: Value =
            serde_json::from_str(include_str!("../contracts/0.1.0/schema.json")).unwrap();
        for bytes in [
            include_str!("../contracts/track-01/0.1.0/schema.json"),
            include_str!("../contracts/track-02/0.1.0/schema.json"),
            include_str!("../contracts/track-03/0.1.0/schema.json"),
            include_str!("../contracts/track-04/0.1.0/schema.json"),
            include_str!("../contracts/track-05/0.1.0/schema.json"),
            include_str!("../contracts/track-06/0.1.0/schema.json"),
        ] {
            let extension: Value = serde_json::from_str(bytes).unwrap();
            for (name, definition) in extension["$defs"].as_object().unwrap() {
                assert!(shared["$defs"].get(name).is_none(), "extension replaces a shared definition");
                shared["$defs"][name] = definition.clone();
            }
        }
        for name in owned_tables() {
            let template = if allowed_geometry_types(name).is_some() { "area" } else { "population" };
            let mut envelope = shared["properties"]["tables"]["properties"][template].clone();
            envelope["properties"]["rows"]["items"] = json!({"$ref":format!("#/$defs/{name}")});
            if let Some(kinds) = allowed_geometry_types(name) {
                let geometry_types = &mut envelope["properties"]["geo"]["properties"]["columns"]
                    ["properties"]["geometry"]["properties"]["geometry_types"];
                *geometry_types = if catalogue()["tables"][name]["geometry_type"].is_array() {
                    json!({"type":"array","items":{"type":"string","enum":kinds},"uniqueItems":true})
                } else {
                    json!({"type":"array","const":kinds})
                };
            }
            shared["properties"]["tables"]["properties"][name] = envelope;
            shared["$defs"]["run_output"]["properties"]["table"]["enum"]
                .as_array_mut().unwrap().push(json!(name));
            shared["$defs"]["run_manifest"]["properties"]["contract_versions"]
                ["propertyNames"]["enum"]
                .as_array_mut().unwrap().push(json!(name));
        }
        shared
    })
}
pub fn catalogue() -> &'static Value {
    static VALUE: OnceLock<Value> = OnceLock::new();
    VALUE.get_or_init(|| {
        let mut shared: Value =
            serde_json::from_str(include_str!("../contracts/0.1.0/catalogue.json")).unwrap();
        for bytes in [
            include_str!("../contracts/track-01/0.1.0/catalogue.json"),
            include_str!("../contracts/track-02/0.1.0/catalogue.json"),
            include_str!("../contracts/track-03/0.1.0/catalogue.json"),
            include_str!("../contracts/track-04/0.1.0/catalogue.json"),
            include_str!("../contracts/track-05/0.1.0/catalogue.json"),
            include_str!("../contracts/track-06/0.1.0/catalogue.json"),
        ] {
            let extension: Value = serde_json::from_str(bytes).unwrap();
            for (name, table) in extension["tables"].as_object().unwrap() {
                assert!(
                    shared["tables"].get(name).is_none(),
                    "extension replaces a shared table"
                );
                shared["tables"][name] = table.clone();
            }
        }
        shared
    })
}

pub fn allowed_geometry_types(name: &str) -> Option<Vec<String>> {
    let kinds = &catalogue()["tables"][name]["geometry_type"];
    if let Some(kind) = kinds.as_str() {
        Some(vec![kind.to_owned()])
    } else {
        kinds.as_array().map(|array| {
            array
                .iter()
                .map(|v| v.as_str().expect("geometry type string").to_owned())
                .collect()
        })
    }
}

// Only the standard 2D WKB type header is inspected here. Geometry parsing,
// topology, coordinate dimensions and finite extents remain native operations.
pub fn wkb_geometry_type(geometry: &str) -> Result<&'static str> {
    let header = hex::decode(geometry.get(..10).context("short WKB type header")?)?;
    let bytes: [u8; 4] = header[1..5].try_into().unwrap();
    let code = match header[0] {
        0 => u32::from_be_bytes(bytes),
        1 => u32::from_le_bytes(bytes),
        _ => anyhow::bail!("invalid WKB byte order"),
    };
    match code {
        1 => Ok("Point"),
        2 => Ok("LineString"),
        3 => Ok("Polygon"),
        4 => Ok("MultiPoint"),
        5 => Ok("MultiLineString"),
        6 => Ok("MultiPolygon"),
        7 => Ok("GeometryCollection"),
        _ => anyhow::bail!("nonstandard or non-2D WKB type header"),
    }
}

pub fn actual_geometry_types(name: &str, rows: &[Value]) -> Result<Vec<String>> {
    let allowed = allowed_geometry_types(name).context("nonspatial table has no geometry types")?;
    let mut actual = BTreeSet::new();
    for row in rows {
        if let Some(geometry) = row["geometry"].as_str() {
            let kind = wkb_geometry_type(geometry)?;
            ensure!(
                allowed.iter().any(|allowed| allowed == kind),
                "{name}: disallowed geometry type {kind}"
            );
            actual.insert(kind.to_owned());
        }
    }
    Ok(actual.into_iter().collect())
}

fn geometry_metadata(kinds: Vec<String>) -> Value {
    json!({"version":"1.1.0","primary_column":"geometry","columns":{"geometry":{
        "encoding":"WKB","geometry_types":kinds,
        "crs":serde_json::from_str::<Value>(include_str!("../contracts/0.1.0/crs/7844.projjson")).unwrap()
    }}})
}

// An empty mixed-type table has no known emitted types. Scalar foundation
// contracts retain their original fixed metadata, including nullable tables.
pub fn geo(name: &str) -> Option<Value> {
    allowed_geometry_types(name).map(|kinds| {
        geometry_metadata(if catalogue()["tables"][name]["geometry_type"].is_array() {
            vec![]
        } else {
            kinds
        })
    })
}

pub fn geo_for_rows(name: &str, rows: &[Value]) -> Result<Option<Value>> {
    let Some(allowed) = allowed_geometry_types(name) else {
        return Ok(None);
    };
    let actual = actual_geometry_types(name, rows)?;
    Ok(Some(geometry_metadata(
        if catalogue()["tables"][name]["geometry_type"].is_array() {
            actual
        } else {
            allowed
        },
    )))
}

fn validate_geometry_metadata(name: &str, table: &Value) -> Result<()> {
    let Some(mut expected) = geo_for_rows(name, table["rows"].as_array().unwrap())? else {
        return Ok(());
    };
    if catalogue()["tables"][name]["geometry_type"].is_array() {
        let actual: BTreeSet<_> = expected["columns"]["geometry"]["geometry_types"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_str().unwrap())
            .collect();
        let declared: BTreeSet<_> = table["geo"]["columns"]["geometry"]["geometry_types"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_str().unwrap())
            .collect();
        ensure!(
            actual == declared,
            "{name}: geometry metadata does not match actual WKB types"
        );
        // GeoParquet type lists are sets; emission is sorted, but input order is
        // immaterial once uniqueness and exact membership have been checked.
        expected["columns"]["geometry"]["geometry_types"] =
            table["geo"]["columns"]["geometry"]["geometry_types"].clone();
    }
    ensure!(
        table["geo"] == expected,
        "{name}: complete GeoParquet CRS metadata mismatch"
    );
    Ok(())
}

pub fn contract_versions(bundle: &Value) -> Value {
    let mut versions = json!({"shared":"0.1.0"});
    for name in owned_tables() {
        if bundle["tables"].get(name).is_some() {
            versions[name] = json!("0.1.0");
        }
    }
    versions
}
pub fn empty_bundle() -> Value {
    json!({"schema_version":"0.1.0","bundle_kind":"canonical","tables":{}})
}
pub fn production_schema() -> Value {
    let mut s = schema().clone();
    s["properties"]
        .as_object_mut()
        .unwrap()
        .remove("fixture_kind");
    s["properties"]["bundle_kind"] = json!({"const":"canonical","type":"string"});
    s["required"] = json!(["schema_version", "bundle_kind", "tables"]);
    s["$id"] = json!("https://digital-health-equity.invalid/contracts/0.1.0/bundle.schema.json");
    s
}
pub fn validate_row(name: &str, row: &Value) -> Result<()> {
    static VALIDATORS: OnceLock<BTreeMap<String, jsonschema::Validator>> = OnceLock::new();
    let validators=VALIDATORS.get_or_init(|| catalogue()["tables"].as_object().unwrap().keys().map(|name| {
        let s=json!({"$schema":"https://json-schema.org/draft/2020-12/schema", "$defs":schema()["$defs"], "allOf":[schema()["$defs"][name]]});
        (name.clone(),jsonschema::options().should_validate_formats(true).build(&s).expect("embedded row schema"))
    }).collect());
    let validator = validators.get(name).context("unknown row contract")?;
    let errors: Vec<_> = validator
        .iter_errors(row)
        .map(|e| e.to_string())
        .take(20)
        .collect();
    ensure!(
        errors.is_empty(),
        "{name} row contract: {}",
        errors.join("; ")
    );
    Ok(())
}
fn validate_schema(s: &Value, v: &Value) -> Result<()> {
    let validator = jsonschema::options()
        .should_validate_formats(true)
        .build(s)?;
    let errors: Vec<String> = validator
        .iter_errors(v)
        .map(|e| e.to_string())
        .take(20)
        .collect();
    ensure!(
        errors.is_empty(),
        "contract validation: {}",
        errors.join("; ")
    );
    Ok(())
}
pub fn rows<'a>(bundle: &'a Value, name: &str) -> &'a [Value] {
    bundle["tables"][name]["rows"]
        .as_array()
        .map(Vec::as_slice)
        .unwrap_or(&[])
}
pub fn key(row: &Value, fields: &Value) -> String {
    serde_json::to_string(
        &fields
            .as_array()
            .unwrap()
            .iter()
            .map(|f| &row[f.as_str().unwrap()])
            .collect::<Vec<_>>(),
    )
    .unwrap()
}
fn field<'a>(row: &'a Value, path: &str) -> &'a Value {
    path.split('.').fold(row, |v, p| &v[p])
}
pub fn validate(bundle: &Value) -> Result<()> {
    if bundle.get("bundle_kind").is_some() {
        validate_schema(&production_schema(), bundle)?;
    } else {
        validate_schema(schema(), bundle)?;
    }
    let tables = bundle["tables"]
        .as_object()
        .context("tables must be an object")?;
    let sources: BTreeMap<_, _> = rows(bundle, "source_release")
        .iter()
        .map(|r| (r["source_release_id"].as_str().unwrap(), r))
        .collect();
    let runs: BTreeMap<_, _> = rows(bundle, "run_manifest")
        .iter()
        .map(|r| (r["run_id"].as_str().unwrap(), r))
        .collect();
    let eligible = |id: &str| {
        sources.get(id).is_some_and(|r| {
            r["receipt_status"] == "verified_asset" && r["analysis_eligibility"] == "eligible"
        })
    };
    for (name, table) in tables {
        let spec = &catalogue()["tables"][name];
        validate_geometry_metadata(name, table)?;
        let mut seen = BTreeSet::new();
        let unique_keys = spec["unique_keys"]
            .as_array()
            .map(Vec::as_slice)
            .unwrap_or(&[]);
        let mut unique_seen = vec![BTreeSet::new(); unique_keys.len()];
        // Index full typed reference tuples once per relationship. Public road
        // bundles contain tens of thousands of rows; a per-corridor scan would
        // repeat the same comparison millions of times. Value's Eq/Hash keeps
        // the original typed equality, including null and numeric semantics.
        let foreign_keys: Vec<_> = spec["foreign_keys"]
            .as_array()
            .unwrap()
            .iter()
            .map(|fk| {
                let referenced: HashSet<Vec<&Value>> = rows(bundle, fk["table"].as_str().unwrap())
                    .iter()
                    .map(|row| {
                        fk["references"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .map(|field| &row[field.as_str().unwrap()])
                            .collect()
                    })
                    .collect();
                (fk, referenced)
            })
            .collect();
        for row in table["rows"].as_array().unwrap() {
            ensure!(
                seen.insert(key(row, &spec["primary_key"])),
                "{name}: duplicate primary key"
            );
            for (fields, seen) in unique_keys.iter().zip(unique_seen.iter_mut()) {
                ensure!(
                    seen.insert(key(row, fields)),
                    "{name}: duplicate natural key {fields}"
                );
            }
            for (fk, referenced) in &foreign_keys {
                let values: Vec<_> = fk["fields"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|f| &row[f.as_str().unwrap()])
                    .collect();
                if fk["nullable"] == true && values.iter().all(|v| v.is_null()) {
                    continue;
                }
                ensure!(
                    referenced.contains(&values),
                    "{name}: missing foreign key {}",
                    fk["fields"]
                );
            }
            for measure in spec["measures"].as_array().unwrap() {
                let val = field(row, measure["value"].as_str().unwrap());
                let status = field(row, measure["status"].as_str().unwrap());
                ensure!(
                    (status == "observed" || status == "estimated") == !val.is_null(),
                    "{name}: measure and status disagree"
                );
            }
            if name != "source_release" && name != "run_manifest" {
                for source_field in ["source_release_id", "coverage_source_release_id"] {
                    if let Some(id) = row[source_field].as_str() {
                        ensure!(
                            eligible(id),
                            "{name}: {source_field} is not an eligible verified asset"
                        );
                    }
                }
                if let Some(run) = row["run_id"].as_str().and_then(|id| runs.get(id)) {
                    let inputs = run["inputs"].as_array().unwrap();
                    ensure!(!inputs.is_empty(), "run has no inputs");
                    for source_field in ["source_release_id", "coverage_source_release_id"] {
                        if !row[source_field].is_null() {
                            ensure!(
                                inputs
                                    .iter()
                                    .any(|i| i["source_release_id"] == row[source_field]),
                                "{name}: {source_field} absent from run provenance"
                            );
                        }
                    }
                    if owned_tables().any(|owned| owned == name) {
                        ensure!(
                            run["contract_versions"][name] == "0.1.0",
                            "{name}: run does not declare the owned contract version"
                        );
                    }
                }
            }
            for (start, end) in [
                ("valid_from", "valid_to"),
                ("observed_start", "observed_end"),
            ] {
                if let (Some(a), Some(b)) = (row[start].as_str(), row[end].as_str()) {
                    // Shared validity fields are dates; dependency validity is
                    // timestamped. Text ordering loses subsecond/offset meaning.
                    let increasing =
                        if schema()["$defs"][name]["properties"][start]["format"] == "date" {
                            chrono::NaiveDate::parse_from_str(b, "%Y-%m-%d")?
                                > chrono::NaiveDate::parse_from_str(a, "%Y-%m-%d")?
                        } else {
                            let first = chrono::DateTime::parse_from_rfc3339(a)?;
                            let last = chrono::DateTime::parse_from_rfc3339(b)?;
                            if start == "observed_start"
                                && name == "crash_event"
                                && row["time_basis"] == "source_timestamp"
                                && row["period_type"] == "instant"
                                && row["date_precision"] == "second"
                            {
                                last == first
                            } else {
                                last > first
                            }
                        };
                    ensure!(increasing, "{name}: invalid half-open date interval");
                }
            }
        }
    }
    for source in sources.values() {
        for field in ["landing_url", "asset_uri", "licence_url", "evidence_url"] {
            if let Some(s) = source[field].as_str()
                && let Some((_, rest)) = s.split_once("://")
            {
                ensure!(
                    !rest.split('/').next().unwrap_or("").contains('@'),
                    "source URI embeds credentials"
                );
            }
        }
    }
    for run in runs.values() {
        for output in run["outputs"].as_array().unwrap() {
            let table = output["table"].as_str().unwrap();
            if owned_tables().any(|owned| owned == table) {
                ensure!(
                    run["contract_versions"][table] == "0.1.0",
                    "{table}: output contract version is not declared"
                );
            }
        }
        let ids: BTreeSet<_> = run["inputs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|i| i["source_release_id"].as_str().unwrap())
            .collect();
        let entries = run["source_licence_report"].as_array().unwrap();
        let reported: BTreeSet<_> = entries
            .iter()
            .map(|i| i["source_release_id"].as_str().unwrap())
            .collect();
        ensure!(
            reported == ids && reported.len() == entries.len(),
            "licence report must cover every input source exactly once"
        );
        for e in entries {
            let source = sources
                .get(e["source_release_id"].as_str().unwrap())
                .context("licence report source absent")?;
            for field in [
                "analysis_eligibility",
                "reuse_status",
                "redistribution_status",
                "attribution",
            ] {
                ensure!(
                    e[field] == source[field],
                    "licence report contradicts source"
                );
            }
        }
        for i in run["inputs"].as_array().unwrap() {
            let id = i["source_release_id"].as_str().unwrap();
            ensure!(eligible(id), "run input source is ineligible");
            ensure!(
                sources[id]["sha256"] == i["sha256"],
                "run input hash differs from source receipt"
            );
        }
    }
    let group = json!([
        "source_area_type",
        "source_area_code",
        "source_geography_version",
        "target_area_type",
        "target_geography_version",
        "weight_basis",
        "reference_period"
    ]);
    let mut groups: BTreeMap<String, (f64, f64)> = BTreeMap::new();
    for row in rows(bundle, "area_crosswalk") {
        let residual = row["uncovered_weight"].as_f64().unwrap();
        let entry = groups.entry(key(row, &group)).or_insert((0.0, residual));
        ensure!(
            (entry.1 - residual).abs() < 1e-8,
            "crosswalk residual inconsistent"
        );
        entry.0 += row["weight"].as_f64().unwrap();
    }
    for (weight, residual) in groups.values() {
        ensure!(
            (weight + residual - 1.0).abs() < 1e-8,
            "crosswalk mass not conserved"
        );
    }
    let mut domain_keys = BTreeSet::new();
    let mut domains = BTreeMap::new();
    for row in rows(bundle, "coverage_domain") {
        ensure!(
            domain_keys.insert(key(
                row,
                &json!([
                    "source_release_id",
                    "operator_id",
                    "technology",
                    "footprint_id"
                ])
            )),
            "duplicate coverage domain natural key"
        );
        domains.insert(row["coverage_domain_id"].as_str().unwrap(), row);
    }
    for row in rows(bundle, "coverage_prediction") {
        let domain = domains
            .get(row["coverage_domain_id"].as_str().unwrap())
            .context("coverage domain absent")?;
        for f in [
            "source_release_id",
            "operator_id",
            "technology",
            "footprint_id",
        ] {
            ensure!(row[f] == domain[f], "coverage domain scope mismatch");
        }
    }
    for row in rows(bundle, "intervention") {
        for i in row["date_intervals"].as_array().unwrap() {
            ensure!(
                i["end"].as_str() > i["start"].as_str(),
                "intervention interval invalid"
            );
        }
    }
    validate_connectivity(bundle, &runs)?;
    validate_care(bundle)?;
    crate::corridor_contracts::validate(bundle)?;
    crate::disaster_contracts::validate(bundle)?;
    crate::indoor_contracts::validate(bundle)?;
    crate::outcomes_contracts::validate(bundle)?;
    Ok(())
}

fn close_number(a: f64, b: f64) -> bool {
    (a - b).abs() <= 1e-9 * a.abs().max(b.abs()).max(1.0)
}

fn validate_care(bundle: &Value) -> Result<()> {
    let population_key = json!([
        "area_type",
        "area_code",
        "geography_version",
        "population_concept",
        "reference_period"
    ]);
    let mut weight_groups: BTreeMap<String, f64> = BTreeMap::new();
    for origin in rows(bundle, "care_origin") {
        let population = rows(bundle, "population")
            .iter()
            .find(|row| key(row, &population_key) == key(origin, &population_key))
            .context("care origin has no native population support")?;
        let basis = origin["population_basis"]
            .as_str()
            .context("population basis required")?;
        if basis == "source_count" && !population[basis].is_null() {
            let count = population[basis]
                .as_u64()
                .context("care source count must be an exact integer")?;
            ensure!(
                count <= 9_007_199_254_740_991,
                "care source count exceeds exact binary64 support"
            );
        }
        let weight = origin["sampling_weight"]
            .as_f64()
            .context("origin weight missing")?;
        match (population[basis].as_f64(), origin["population"].as_f64()) {
            (Some(source), Some(value)) => ensure!(
                close_number(source * weight, value),
                "care origin population differs from its weighted native support"
            ),
            (None, None) => {}
            _ => anyhow::bail!("care origin cannot invent or discard known population"),
        }
        let group = json!([
            origin["run_id"],
            key(origin, &population_key),
            origin["origin_method"],
            basis
        ])
        .to_string();
        *weight_groups.entry(group).or_default() += weight;
    }
    for weight in weight_groups.values() {
        ensure!(
            close_number(*weight, 1.0),
            "care origin sampling weights do not conserve population"
        );
    }
    for row in rows(bundle, "care_access") {
        let Some(total) = row["total_population"].as_f64() else {
            ensure!(
                row["unknown_population_origins"].as_u64().unwrap_or(0) > 0,
                "unknown aggregate population requires missing-support evidence"
            );
            continue;
        };
        ensure!(
            row["unknown_population_origins"] == 0,
            "known total hides unknown population support"
        );
        let value = |field: &str| {
            row[field]
                .as_f64()
                .with_context(|| format!("care access {field} missing"))
        };
        let joint = value("joint_flagged_population")?;
        let travel_only = value("travel_only_population")?;
        let coverage_only = value("coverage_only_population")?;
        let neither = value("neither_population")?;
        let unknown = value("unknown_population")?;
        let unreachable = value("unreachable_population")?;
        let evaluable = value("joint_evaluable_population")?;
        let finite = value("finite_route_evaluable_population")?;
        ensure!(
            close_number(joint + travel_only + coverage_only + neither, evaluable),
            "care access joint categories differ from the evaluable denominator"
        );
        ensure!(
            close_number(evaluable + unknown + unreachable, total),
            "care access population partition does not conserve mass"
        );
        ensure!(
            evaluable <= finite + 1e-8 && finite + unreachable <= total + 1e-8,
            "care access finite route denominator includes unknown or unreachable support"
        );
        let unknown_route = value("unknown_route_population")?;
        let unknown_coverage = value("unknown_coverage_population")?;
        ensure!(
            close_number(finite + unknown_route + unreachable, total),
            "care access route partition does not conserve mass"
        );
        // Unknown coverage can overlap either unknown routing or known
        // unreachable support. Only finite routes with unknown coverage join
        // the unknown-access category; do not turn unreachable into unknown.
        ensure!(
            unknown <= unknown_route + unknown_coverage + 1e-8
                && unknown_coverage <= unknown + unreachable + 1e-8,
            "care access unknown union contradicts its route/coverage marginals"
        );
        let travel_concern = value("travel_concern_population")?;
        let coverage_concern = value("coverage_concern_population")?;
        ensure!(
            travel_concern + 1e-8 >= joint + travel_only
                && travel_concern <= joint + travel_only + (finite - evaluable) + 1e-8,
            "care access travel-concern marginal contradicts known joint categories"
        );
        ensure!(
            coverage_concern + 1e-8 >= joint + coverage_only
                && coverage_concern <= total - unknown_coverage - travel_only - neither + 1e-8,
            "care access coverage-concern marginal contradicts known joint categories"
        );
        for field in [
            "unknown_route_population",
            "unknown_coverage_population",
            "travel_concern_population",
            "coverage_concern_population",
        ] {
            ensure!(
                value(field)? <= total + 1e-8,
                "care access marginal exceeds total population"
            );
        }
        ensure!(
            value("unknown_route_population")? <= unknown + 1e-8,
            "known unreachable support cannot become unknown routing"
        );
        for (denom, field) in [
            (evaluable, "joint_fraction_evaluable"),
            (total, "joint_fraction_total"),
        ] {
            if denom > 0.0 {
                ensure!(
                    close_number(value(field)?, joint / denom),
                    "care access fraction differs from its declared denominator"
                );
            } else {
                ensure!(
                    row[field].is_null(),
                    "zero denominator requires a null care access fraction"
                );
            }
        }
    }
    Ok(())
}

fn validate_connectivity(bundle: &Value, runs: &BTreeMap<&str, &Value>) -> Result<()> {
    for row in rows(bundle, "connectivity_observation") {
        for smaller in ["n_devices", "n_independent_units"] {
            if let (Some(n), Some(tests)) = (row[smaller].as_u64(), row["n_tests"].as_u64()) {
                ensure!(
                    n <= tests,
                    "connectivity observation: {smaller} exceeds test count"
                );
            }
        }
    }
    for row in rows(bundle, "coverage_discrepancy") {
        if !row["coverage_source_release_id"].is_null() {
            ensure!(
                rows(bundle, "coverage_prediction")
                    .iter()
                    .any(|prediction| {
                        prediction["source_release_id"] == row["coverage_source_release_id"]
                            && prediction["coverage_regime"] == row["coverage_regime"]
                            && prediction["model_version"] == row["map_model_id"]
                            && prediction["map_reference_date"] == row["map_reference_date"]
                    }),
                "discrepancy coverage tuple is absent from admitted prediction metadata"
            );
        }
        let scenario_hash = hex::encode(Sha256::digest(serde_json::to_vec(
            &row["threshold_scenario"],
        )?));
        ensure!(
            row["scenario_hash"] == scenario_hash,
            "discrepancy scenario hash mismatch"
        );
        let numerator = row["numerator"].as_f64();
        let evaluated = row["evaluated_denominator"].as_f64();
        let unknown = row["unknown_denominator"].as_f64();
        let total = row["total_denominator"].as_f64();
        let value = row["value"].as_f64();
        if let (Some(evaluated), Some(unknown), Some(total)) = (evaluated, unknown, total) {
            ensure!(
                close_number(evaluated + unknown, total),
                "discrepancy denominator mass is not conserved"
            );
        }
        if let (Some(numerator), Some(evaluated)) = (numerator, evaluated) {
            ensure!(
                numerator <= evaluated || close_number(numerator, evaluated),
                "discrepancy numerator exceeds evaluated denominator"
            );
        }
        let metric = row["metric_id"].as_str().unwrap();
        if let Some(value) = value {
            let numerator = numerator.context("numeric discrepancy needs a numeric numerator")?;
            match metric {
                "observed_test_failure_fraction" | "population_weighted_screening_exposure" => {
                    let evaluated =
                        evaluated.context("numeric fraction needs evaluated support")?;
                    ensure!(
                        evaluated > 0.0 && close_number(value, numerator / evaluated),
                        "discrepancy fraction differs from numerator/evaluated denominator"
                    );
                }
                "mean_tile_threshold_flag" | "audit_nonalignment_length" => {
                    ensure!(
                        close_number(value, numerator),
                        "discrepancy flag/length differs from numerator"
                    );
                }
                _ => unreachable!("schema enumerates metric IDs"),
            }
        }
        if metric == "observed_test_failure_fraction" {
            if let (Some(total), Some(tests)) = (total, row["n_tests"].as_f64()) {
                ensure!(
                    total <= tests || close_number(total, tests),
                    "discrepancy eligible tests exceed all test count"
                );
            }
            if value.is_some() {
                let run = runs[row["run_id"].as_str().unwrap()];
                let minimum = run["parameters"]["minimum_independent_units"]
                    .as_u64()
                    .unwrap_or(20);
                ensure!(
                    minimum >= 2
                        && row["n_independent_units"]
                            .as_u64()
                            .is_some_and(|n| n >= minimum),
                    "individual fraction lacks the declared minimum independent support"
                );
            }
        }
        let excluded = row["exclusion_counts"]
            .as_object()
            .unwrap()
            .values()
            .try_fold(0_u64, |sum, count| {
                sum.checked_add(count.as_u64().unwrap())
                    .context("exclusion count overflow")
            })?;
        if let Some(observations) = row["n_observations"].as_u64() {
            ensure!(
                excluded <= observations,
                "exclusion counts exceed admitted native observations"
            );
        }
        if let (Some(independent), Some(tests)) =
            (row["n_independent_units"].as_u64(), row["n_tests"].as_u64())
        {
            ensure!(independent <= tests, "independent count exceeds test count");
        }
        if let (Some(lower), Some(upper)) = (
            row["uncertainty_lower"].as_f64(),
            row["uncertainty_upper"].as_f64(),
        ) {
            ensure!(
                lower <= upper,
                "discrepancy uncertainty interval is reversed"
            );
        }
        if row["uncertainty_status"] == "available" {
            ensure!(
                metric == "observed_test_failure_fraction" && value.is_some(),
                "only estimable individual-test fractions have a sampling interval"
            );
            let run = runs[row["run_id"].as_str().unwrap()];
            let minimum = run["parameters"]["minimum_independent_units"]
                .as_u64()
                .unwrap_or(20);
            ensure!(
                minimum >= 2
                    && row["n_independent_units"]
                        .as_u64()
                        .is_some_and(|n| n >= minimum),
                "uncertainty lacks the declared minimum independent support"
            );
            let config = &run["parameters"]["uncertainty"];
            ensure!(
                config["method"] == "cluster_bootstrap"
                    && config["replicates"].as_u64().is_some_and(|n| n >= 2)
                    && config["seed"].as_u64().is_some()
                    && config["confidence_level"] == row["confidence_level"],
                "uncertainty configuration is missing from run provenance"
            );
        }
        // This is a conservative provenance bound, not a reconstruction of a
        // spatial estimator. Actual selection/evaluable-cluster support is
        // qualified by the native comparison engine. It still prevents two
        // repeated tests being counted as two independent known clusters when
        // the corresponding source lineage supplies only one qualified cluster.
        // A grouping label cannot upgrade explicitly unknown independence.
        if metric == "observed_test_failure_fraction" {
            let candidates: Vec<_> = rows(bundle, "connectivity_observation")
                .iter()
                .filter(|observation| {
                    observation["evidence_kind"] == "individual_test"
                        && observation["source_release_id"] == row["source_release_id"]
                        && observation["method_id"] == row["method_id"]
                        && observation["method_version"] == row["method_version"]
                })
                .collect();
            if !candidates.is_empty() {
                let clusters: BTreeSet<_> = candidates
                    .iter()
                    .filter(|r| {
                        r["n_independent_units"] == 1
                            && r["n_independent_units_status"] == "observed"
                            && r["cluster_id"].is_string()
                    })
                    .map(|r| r["cluster_id"].as_str().unwrap())
                    .collect();
                if let Some(independent) = row["n_independent_units"].as_u64() {
                    ensure!(
                        independent <= clusters.len() as u64,
                        "independent count exceeds qualified source clusters"
                    );
                }
            }
        }
    }
    Ok(())
}
pub fn merge(bundle: &mut Value, name: &str, new_rows: Vec<Value>) -> Result<()> {
    let spec = &catalogue()["tables"][name];
    ensure!(spec.is_object(), "unknown canonical table {name}");
    if bundle["tables"].get(name).is_none() {
        bundle["tables"][name] = json!({"rows":[]});
    }
    let old = bundle["tables"][name]["rows"].as_array_mut().unwrap();
    // A road inventory can contain tens of thousands of rows. Index existing
    // primary keys once; repeatedly scanning the growing vector is quadratic.
    // Preserve exact-row idempotency and reject conflicting values as before.
    let mut positions = BTreeMap::new();
    for (index, row) in old.iter().enumerate() {
        positions
            .entry(key(row, &spec["primary_key"]))
            .or_insert(index);
    }
    for row in new_rows {
        validate_row(name, &row)?;
        let k = key(&row, &spec["primary_key"]);
        if let Some(index) = positions.get(&k) {
            ensure!(
                old[*index] == row,
                "conflicting dependency or output row in {name}: {k}"
            );
        } else {
            positions.insert(k, old.len());
            old.push(row);
        }
    }
    old.sort_by_key(|r| key(r, &spec["primary_key"]));
    let geometry = geo_for_rows(name, old)?;
    if let Some(geometry) = geometry {
        bundle["tables"][name]["geo"] = geometry;
    }
    Ok(())
}

// serde visitor rejects duplicate keys before maps discard them. Numeric parsing
// remains serde_json's checked finite-number implementation.
struct Strict(Value);
impl<'de> Deserialize<'de> for Strict {
    fn deserialize<D: Deserializer<'de>>(d: D) -> std::result::Result<Self, D::Error> {
        struct V;
        impl<'de> Visitor<'de> for V {
            type Value = Strict;
            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("JSON without duplicate keys")
            }
            fn visit_bool<E: de::Error>(self, v: bool) -> std::result::Result<Strict, E> {
                Ok(Strict(json!(v)))
            }
            fn visit_i64<E: de::Error>(self, v: i64) -> std::result::Result<Strict, E> {
                Ok(Strict(json!(v)))
            }
            fn visit_u64<E: de::Error>(self, v: u64) -> std::result::Result<Strict, E> {
                Ok(Strict(json!(v)))
            }
            fn visit_f64<E: de::Error>(self, v: f64) -> std::result::Result<Strict, E> {
                if !v.is_finite() {
                    return Err(E::custom("nonfinite number"));
                }
                Ok(Strict(json!(v)))
            }
            fn visit_str<E: de::Error>(self, v: &str) -> std::result::Result<Strict, E> {
                Ok(Strict(json!(v)))
            }
            fn visit_string<E: de::Error>(self, v: String) -> std::result::Result<Strict, E> {
                Ok(Strict(json!(v)))
            }
            fn visit_none<E: de::Error>(self) -> std::result::Result<Strict, E> {
                Ok(Strict(Value::Null))
            }
            fn visit_unit<E: de::Error>(self) -> std::result::Result<Strict, E> {
                Ok(Strict(Value::Null))
            }
            fn visit_seq<A: SeqAccess<'de>>(
                self,
                mut seq: A,
            ) -> std::result::Result<Strict, A::Error> {
                let mut a = Vec::new();
                while let Some(v) = seq.next_element::<Strict>()? {
                    a.push(v.0);
                }
                Ok(Strict(Value::Array(a)))
            }
            fn visit_map<A: MapAccess<'de>>(
                self,
                mut map: A,
            ) -> std::result::Result<Strict, A::Error> {
                let mut m = Map::new();
                while let Some((k, v)) = map.next_entry::<String, Strict>()? {
                    if m.insert(k.clone(), v.0).is_some() {
                        return Err(de::Error::custom(format!("duplicate JSON member {k}")));
                    }
                }
                Ok(Strict(Value::Object(m)))
            }
        }
        d.deserialize_any(V)
    }
}
pub fn parse_json(text: &str) -> Result<Value> {
    let mut d = serde_json::Deserializer::from_str(text);
    let v = Strict::deserialize(&mut d)?.0;
    d.end()?;
    if crate::indoor_contracts::contains_indoor_contracts(&v)
        || crate::outcomes_contracts::contains_outcomes_contracts(&v)
    {
        crate::indoor_contracts::check_integer_tokens(text)?;
    }
    Ok(v)
}
pub fn read_json(path: &Path) -> Result<Value> {
    parse_json(&fs::read_to_string(path).with_context(|| format!("read {}", path.display()))?)
}

#[cfg(test)]
mod tests {
    fn care_fixture() -> Value {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../fixtures/care/minimal.json")).unwrap();
        let shared: Value =
            serde_json::from_str(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        let mut population = shared["tables"]["population"]["rows"][0].clone();
        population["source_count"] = json!(40);
        fixture["tables"]["population"] = json!({"rows":[population]});
        fixture
    }

    #[test]
    fn care_known_answer_denominators_are_consistent() {
        super::validate_care(&care_fixture()).unwrap();
    }

    #[test]
    fn care_origin_weights_must_conserve_native_population() {
        let mut bundle = care_fixture();
        bundle["tables"]["care_origin"]["rows"][0]["sampling_weight"] = json!(0.5);
        bundle["tables"]["care_origin"]["rows"][0]["population"] = json!(20);
        assert!(super::validate_care(&bundle).is_err());
    }

    #[test]
    fn care_origin_cannot_invent_population() {
        let mut bundle = care_fixture();
        bundle["tables"]["population"]["rows"][0]["source_count"] = Value::Null;
        assert!(super::validate_care(&bundle).is_err());
    }

    #[test]
    fn care_origin_cannot_round_an_oversized_native_integer() {
        let mut bundle = care_fixture();
        bundle["tables"]["population"]["rows"][0]["source_count"] =
            json!(9_007_199_254_740_993_u64);
        bundle["tables"]["care_origin"]["rows"][0]["population"] = json!(9_007_199_254_740_992_f64);
        assert!(super::validate_care(&bundle).is_err());
    }

    #[test]
    fn care_population_partition_and_fractions_are_checked() {
        for (field, value) in [
            ("total_population", json!(121)),
            ("joint_fraction_evaluable", json!(0.5)),
            ("unknown_route_population", json!(40)),
        ] {
            let mut bundle = care_fixture();
            bundle["tables"]["care_access"]["rows"][0][field] = value;
            assert!(super::validate_care(&bundle).is_err(), "{field}");
        }
    }

    #[test]
    fn care_route_and_coverage_diagnostics_cannot_lose_unknown_mass() {
        for changes in [
            json!({"unknown_route_population":0,"unknown_coverage_population":0}),
            json!({"finite_route_evaluable_population":100,"unknown_route_population":20,"unknown_coverage_population":0}),
            json!({"unknown_coverage_population":50}),
        ] {
            let mut bundle = care_fixture();
            for (field, value) in changes.as_object().unwrap() {
                bundle["tables"]["care_access"]["rows"][0][field] = value.clone();
            }
            assert!(super::validate_care(&bundle).is_err(), "accepted {changes}");
        }
    }

    #[test]
    fn care_concern_marginals_must_agree_with_joint_categories() {
        for (field, value) in [
            ("travel_concern_population", 0),
            ("coverage_concern_population", 0),
            ("coverage_concern_population", 100),
        ] {
            let mut bundle = care_fixture();
            bundle["tables"]["care_access"]["rows"][0][field] = json!(value);
            assert!(
                super::validate_care(&bundle).is_err(),
                "accepted {field}={value}"
            );
        }
    }

    #[test]
    fn care_concern_marginals_can_include_their_known_part_of_unknown_support() {
        for changes in [
            json!({"unknown_coverage_population":0,"coverage_concern_population":80}),
            json!({"finite_route_evaluable_population":110,"unknown_route_population":10,"travel_concern_population":70}),
        ] {
            let mut bundle = care_fixture();
            for (field, value) in changes.as_object().unwrap() {
                bundle["tables"]["care_access"]["rows"][0][field] = value.clone();
            }
            super::validate_care(&bundle).unwrap();
        }
    }

    #[test]
    fn care_unreachable_can_overlap_unknown_coverage_without_becoming_unknown_route() {
        let mut bundle = care_fixture();
        let row = &mut bundle["tables"]["care_access"]["rows"][0];
        for field in [
            "finite_route_evaluable_population",
            "joint_evaluable_population",
            "joint_flagged_population",
            "travel_only_population",
            "coverage_only_population",
            "neither_population",
            "unknown_population",
            "unknown_route_population",
            "travel_concern_population",
            "coverage_concern_population",
        ] {
            row[field] = json!(0);
        }
        for field in [
            "total_population",
            "unreachable_population",
            "unknown_coverage_population",
        ] {
            row[field] = json!(10);
        }
        row["joint_fraction_evaluable"] = Value::Null;
        row["joint_fraction_evaluable_status"] = json!("not_applicable");
        row["joint_fraction_total"] = json!(0);
        super::validate_row("care_access", row).unwrap();
        super::validate_care(&bundle).unwrap();
    }

    #[test]
    fn care_unreachable_population_is_not_finite_route_support() {
        let mut bundle = care_fixture();
        let row = &mut bundle["tables"]["care_access"]["rows"][0];
        row["unknown_population"] = json!(20);
        row["unknown_route_population"] = json!(20);
        row["unreachable_population"] = json!(10);
        row["finite_route_evaluable_population"] = json!(120);
        assert!(super::validate_care(&bundle).is_err());
    }

    #[test]
    fn care_rows_are_adopted_without_mutating_shared_versions() {
        let shared: Value =
            serde_json::from_str(include_str!("../contracts/0.1.0/schema.json")).unwrap();
        for name in [
            "facility",
            "route_time",
            "workforce_area",
            "service_use_area",
        ] {
            assert_eq!(super::schema()["$defs"][name], shared["$defs"][name]);
        }
    }

    use super::*;
    fn connectivity_fixture() -> Value {
        let mut b = parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        let extension = parse_json(include_str!("../fixtures/connectivity/minimal.json")).unwrap();
        for (name, table) in extension["tables"].as_object().unwrap() {
            b["tables"][name] = table.clone();
        }
        b["tables"]["run_manifest"]["rows"][0]["contract_versions"]["connectivity_observation"] =
            json!("0.1.0");
        b["tables"]["run_manifest"]["rows"][0]["contract_versions"]["coverage_discrepancy"] =
            json!("0.1.0");
        b["tables"]["run_manifest"]["rows"][0]["parameters"]["minimum_independent_units"] =
            json!(2);
        b
    }
    #[test]
    fn connectivity_rows_compose_with_foundation() {
        validate(&connectivity_fixture()).unwrap();
    }
    #[test]
    fn batched_dependency_merge_is_order_independent_and_idempotent() {
        let fixture = connectivity_fixture();
        let input = rows(&fixture, "connectivity_observation").to_vec();
        let mut forward = empty_bundle();
        merge(&mut forward, "connectivity_observation", input.clone()).unwrap();
        let accepted = forward.clone();
        merge(&mut forward, "connectivity_observation", input.clone()).unwrap();
        assert_eq!(forward, accepted);
        let mut reverse = empty_bundle();
        for row in input.into_iter().rev() {
            merge(
                &mut reverse,
                "connectivity_observation",
                vec![row.clone(), row],
            )
            .unwrap();
        }
        assert_eq!(reverse, accepted);
        let mut conflict = rows(&accepted, "connectivity_observation")[0].clone();
        conflict["method_version"] = json!("conflicting-method-version");
        assert!(
            merge(&mut reverse, "connectivity_observation", vec![conflict])
                .unwrap_err()
                .to_string()
                .contains("conflicting dependency")
        );
        assert_eq!(reverse, accepted);
    }
    #[test]
    fn connectivity_metadata_must_match_actual_types() {
        let mut b = connectivity_fixture();
        b["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["geometry_types"] =
            json!(["Point", "MultiPolygon"]);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("actual WKB types")
        );
    }
    #[test]
    fn complete_crs_definition_is_checked() {
        let mut b = connectivity_fixture();
        b["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["crs"]["name"] =
            json!("GDA94");
        assert!(validate(&b).is_err());
    }
    #[test]
    fn mixed_metadata_is_recomputed_on_every_merge() {
        let fixture = connectivity_fixture();
        let point = rows(&fixture, "connectivity_observation")[0].clone();
        let polygon = rows(&fixture, "connectivity_observation")
            .iter()
            .find(|r| r["evidence_kind"] == "tile_aggregate")
            .unwrap()
            .clone();
        let mut bundle = empty_bundle();
        merge(&mut bundle, "connectivity_observation", vec![polygon]).unwrap();
        assert_eq!(
            bundle["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["geometry_types"],
            json!(["MultiPolygon"])
        );
        merge(&mut bundle, "connectivity_observation", vec![point]).unwrap();
        assert_eq!(
            bundle["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["geometry_types"],
            json!(["MultiPolygon", "Point"])
        );
    }
    #[test]
    fn all_null_mixed_geometry_has_no_actual_types() {
        let fixture = connectivity_fixture();
        let region = rows(&fixture, "connectivity_observation")
            .iter()
            .find(|r| r["evidence_kind"] == "region_aggregate")
            .unwrap()
            .clone();
        let mut bundle = empty_bundle();
        merge(&mut bundle, "connectivity_observation", vec![region]).unwrap();
        assert_eq!(
            bundle["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["geometry_types"],
            json!([])
        );
    }
    #[test]
    fn short_invalid_and_non_xy_wkb_headers_are_errors() {
        for invalid in [
            "",
            "0101",
            "0201000000",
            "01e9030000",
            "0101000080",
            "ééééé",
        ] {
            assert!(wkb_geometry_type(invalid).is_err(), "{invalid}");
        }
        assert_eq!(wkb_geometry_type("0000000001").unwrap(), "Point");
        assert_eq!(wkb_geometry_type("0102000000").unwrap(), "LineString");
    }
    #[test]
    fn different_ids_do_not_evade_natural_uniqueness() {
        let mut b = connectivity_fixture();
        let mut duplicate = b["tables"]["coverage_discrepancy"]["rows"][0].clone();
        duplicate["discrepancy_id"] = json!("different-id-same-grain");
        b["tables"]["coverage_discrepancy"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(duplicate);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("duplicate natural key")
        );
    }
    #[test]
    fn metadata_only_coverage_source_is_not_admitted() {
        let mut b = connectivity_fixture();
        b["tables"]["coverage_discrepancy"]["rows"][0]["coverage_source_release_id"] =
            json!("fixture_metadata_only");
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("coverage_source_release_id is not an eligible")
        );
    }
    #[test]
    fn coverage_source_must_appear_in_its_run_inputs() {
        let mut b = connectivity_fixture();
        let mut source = b["tables"]["source_release"]["rows"][0].clone();
        source["source_release_id"] = json!("other-eligible-coverage-source");
        b["tables"]["source_release"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(source);
        b["tables"]["coverage_discrepancy"]["rows"][0]["coverage_source_release_id"] =
            json!("other-eligible-coverage-source");
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("coverage_source_release_id absent from run provenance")
        );
    }
    #[test]
    fn requested_map_labels_cannot_relabel_an_admitted_release() {
        for (field, value) in [
            ("coverage_regime", json!("acma_2026")),
            ("map_model_id", json!("unverified-model")),
            ("map_reference_date", json!("2026-09-01")),
        ] {
            let mut b = connectivity_fixture();
            b["tables"]["coverage_discrepancy"]["rows"][0][field] = value;
            assert!(
                validate(&b)
                    .unwrap_err()
                    .to_string()
                    .contains("coverage tuple"),
                "{field}"
            );
        }
    }
    #[test]
    fn row_run_must_declare_its_owned_contract() {
        let mut b = connectivity_fixture();
        b["tables"]["run_manifest"]["rows"][0]["contract_versions"]
            .as_object_mut()
            .unwrap()
            .remove("connectivity_observation");
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("owned contract version")
        );
    }
    #[test]
    fn discrepancy_ratios_and_denominator_mass_are_checked() {
        let mut b = connectivity_fixture();
        b["tables"]["coverage_discrepancy"]["rows"][0]["numerator"] = json!(1);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("fraction differs")
        );
        let mut b = connectivity_fixture();
        b["tables"]["coverage_discrepancy"]["rows"][0]["total_denominator"] = json!(5);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("mass is not conserved")
        );
    }
    #[test]
    fn threshold_scenario_hash_is_checked() {
        let mut b = connectivity_fixture();
        b["tables"]["coverage_discrepancy"]["rows"][0]["scenario_hash"] = json!("0".repeat(64));
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("scenario hash")
        );
    }
    #[test]
    fn source_counts_cannot_claim_more_devices_than_tests() {
        let mut b = connectivity_fixture();
        b["tables"]["connectivity_observation"]["rows"][0]["n_devices"] = json!(2);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("n_devices exceeds test count")
        );
    }
    #[test]
    fn insufficient_independent_support_cannot_publish_a_fraction() {
        let mut b = connectivity_fixture();
        b["tables"]["run_manifest"]["rows"][0]["parameters"]["minimum_independent_units"] =
            json!(4);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("minimum independent support")
        );
    }
    #[test]
    fn repeated_cluster_cannot_become_two_independent_units() {
        let mut b = connectivity_fixture();
        b["tables"]["connectivity_observation"]["rows"]
            .as_array_mut()
            .unwrap()
            .truncate(2);
        b["tables"]["connectivity_observation"]["geo"]["columns"]["geometry"]["geometry_types"] =
            json!(["Point"]);
        b["tables"]["coverage_discrepancy"]["rows"]
            .as_array_mut()
            .unwrap()
            .truncate(1);
        let row = &mut b["tables"]["coverage_discrepancy"]["rows"][0];
        row["value"] = json!(0.5);
        row["numerator"] = json!(1);
        row["evaluated_denominator"] = json!(2);
        row["unknown_denominator"] = json!(0);
        row["total_denominator"] = json!(2);
        row["n_tests"] = json!(2);
        row["n_observations"] = json!(2);
        row["n_independent_units"] = json!(2);
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("qualified source clusters")
        );
        let row = &mut b["tables"]["coverage_discrepancy"]["rows"][0];
        row["value"] = Value::Null;
        row["value_status"] = json!("unknown");
        row["n_independent_units"] = json!(1);
        validate(&b).unwrap();
    }
    #[test]
    fn cluster_labels_do_not_upgrade_unknown_source_independence() {
        let mut b = connectivity_fixture();
        for observation in b["tables"]["connectivity_observation"]["rows"]
            .as_array_mut()
            .unwrap()
        {
            if observation["evidence_kind"] == "individual_test" {
                observation["n_independent_units"] = Value::Null;
                observation["n_independent_units_status"] = json!("unknown");
            }
        }
        assert!(
            validate(&b)
                .unwrap_err()
                .to_string()
                .contains("qualified source clusters")
        );
        let row = &mut b["tables"]["coverage_discrepancy"]["rows"][0];
        row["value"] = Value::Null;
        row["value_status"] = json!("unknown");
        row["n_independent_units"] = Value::Null;
        row["n_independent_units_status"] = json!("unknown");
        validate(&b).unwrap();
    }
    #[test]
    fn utc_spellings_and_fractional_seconds_compare_as_instants() {
        let mut b = parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        b["tables"]["source_release"]["rows"][0]["observed_start"] =
            json!("2026-01-01T01:00:00+00:00");
        b["tables"]["source_release"]["rows"][0]["observed_end"] = json!("2026-01-01T01:00:00Z");
        assert!(validate(&b).is_err());
        b["tables"]["source_release"]["rows"][0]["observed_start"] = json!("2026-01-01T01:00:00Z");
        b["tables"]["source_release"]["rows"][0]["observed_end"] =
            json!("2026-01-01T01:00:00.1+00:00");
        validate(&b).unwrap();
    }
    #[test]
    fn existing_contract_bundle_passes() {
        validate(&parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap()).unwrap();
    }

    #[test]
    fn corridor_fixture_composes_with_shared_provenance_and_nonspatial_allocation() {
        let bundle = parse_json(include_str!("../fixtures/corridor/minimal.json")).unwrap();
        validate(&bundle).unwrap();
        assert!(geo("corridor_area_allocation").is_none());
    }
    #[test]
    fn disaster_fixture_composes_with_shared_care_origins_and_provenance() {
        let bundle = parse_json(include_str!("../fixtures/disaster/minimal.json")).unwrap();
        validate(&bundle).unwrap();
    }
    #[test]
    fn composite_foreign_key_cannot_mix_values_from_different_parent_rows() {
        let mut bundle = parse_json(include_str!("../fixtures/corridor/minimal.json")).unwrap();
        let mut second_graph = bundle["tables"]["road_edge"]["rows"][0].clone();
        second_graph["graph_version"] = json!("SYN-CORRIDOR-G2");
        second_graph["edge_id"] = json!("EDGE-OTHER-GRAPH");
        bundle["tables"]["road_edge"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(second_graph);
        validate(&bundle).unwrap();
        // Both component values occur in the road inventory, but never together.
        bundle["tables"]["corridor_risk"]["rows"][0]["parent_edge_id"] = json!("EDGE-OTHER-GRAPH");
        let error = validate(&bundle).unwrap_err().to_string();
        assert!(
            error.contains("corridor_risk: missing foreign key"),
            "{error}"
        );
        bundle["tables"]["corridor_risk"]["rows"][0]["parent_edge_id"] = json!("EDGE-A");
        bundle["tables"]["corridor_risk"]["rows"][0]["parent_edge_aliases"]
            .as_array_mut()
            .unwrap()
            .push(json!("EDGE-OTHER-GRAPH"));
        let error = validate(&bundle).unwrap_err().to_string();
        assert!(
            error.contains("physical alias is not in the admitted graph"),
            "{error}"
        );
    }

    #[test]
    fn validity_timestamps_compare_instants_with_subseconds_and_offsets() {
        for start in ["2026-07-01T00:00:00Z", "2026-07-01T10:00:00+10:00"] {
            let mut bundle = parse_json(include_str!("../fixtures/disaster/minimal.json")).unwrap();
            let row = &mut bundle["tables"]["infrastructure_dependency"]["rows"][0];
            row["valid_from"] = json!(start);
            row["valid_to"] = json!("2026-07-01T00:00:00.500Z");
            validate(&bundle).unwrap();
        }
    }

    #[test]
    fn validity_timestamps_reject_equivalent_and_reversed_instants() {
        for (start, end) in [
            ("2026-07-01T00:00:00Z", "2026-07-01T10:00:00+10:00"),
            ("2026-07-01T00:00:00.500Z", "2026-07-01T00:00:00Z"),
            ("2026-07-01T00:00:01Z", "2026-07-01T10:00:00+10:00"),
        ] {
            let mut bundle = parse_json(include_str!("../fixtures/disaster/minimal.json")).unwrap();
            let row = &mut bundle["tables"]["infrastructure_dependency"]["rows"][0];
            row["valid_from"] = json!(start);
            row["valid_to"] = json!(end);
            let error = validate(&bundle).unwrap_err().to_string();
            assert!(error.contains("invalid half-open date interval"), "{error}");
        }
    }

    #[test]
    fn shared_validity_dates_remain_date_only_and_half_open() {
        for table in ["area", "radio_site", "radio_transmitter", "facility"] {
            for (end, valid) in [
                ("2026-07-02", true),
                ("2026-07-01", false),
                ("2026-06-30", false),
            ] {
                let mut bundle =
                    parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
                let row = &mut bundle["tables"][table]["rows"][0];
                row["valid_from"] = json!("2026-07-01");
                row["valid_to"] = json!(end);
                assert_eq!(validate(&bundle).is_ok(), valid, "{table}: {end}");
            }
        }
    }

    #[test]
    fn instant_crash_support_is_distinct_from_half_open_calendar_support() {
        let mut bundle = parse_json(include_str!("../fixtures/corridor/minimal.json")).unwrap();
        let event = &mut bundle["tables"]["crash_event"]["rows"][0];
        for (key, value) in [
            ("time_basis", "source_timestamp"),
            ("period_type", "instant"),
            ("date_precision", "second"),
            ("time_status", "observed"),
            ("observed_start", "2025-02-15T03:00:00Z"),
            ("observed_end", "2025-02-15T03:00:00Z"),
            ("source_timezone", "UTC"),
        ] {
            event[key] = json!(value);
        }
        event["source_time_fields"]["timestamp"] = json!("2025-02-15T03:00:00Z");
        validate(&bundle).unwrap();
        let mut cutoff = bundle.clone();
        let event = &mut cutoff["tables"]["crash_event"]["rows"][0];
        event["observed_start"] = json!("2025-02-01T00:00:00Z");
        event["observed_end"] = json!("2025-02-01T00:00:00Z");
        event["source_time_fields"]["timestamp"] = json!("2025-02-01T00:00:00Z");
        event["fatalities_reporting_cutoff"] = json!("2025-01-31");
        assert!(validate(&cutoff).is_err());
        let event = &mut cutoff["tables"]["crash_event"]["rows"][0];
        event["observed_start"] = json!("2025-01-31T23:59:59Z");
        event["observed_end"] = json!("2025-01-31T23:59:59Z");
        event["source_time_fields"]["timestamp"] = json!("2025-01-31T23:59:59Z");
        validate(&cutoff).unwrap();
        bundle["tables"]["crash_event"]["rows"][0]["observed_end"] = json!("2025-02-15T03:00:01Z");
        assert!(validate(&bundle).is_err());
        let mut calendar = parse_json(include_str!("../fixtures/corridor/minimal.json")).unwrap();
        calendar["tables"]["crash_event"]["rows"][0]["observed_end"] =
            calendar["tables"]["crash_event"]["rows"][0]["observed_start"].clone();
        assert!(validate(&calendar).is_err());
    }
    #[test]
    fn production_envelope_is_distinct() {
        let mut b = parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        b.as_object_mut().unwrap().remove("fixture_kind");
        b["bundle_kind"] = json!("canonical");
        validate(&b).unwrap();
    }
    #[test]
    fn duplicate_and_nonfinite_fail() {
        for s in ["{\"x\":1,\"x\":2}", "NaN", "1e400"] {
            assert!(parse_json(s).is_err());
        }
    }
    #[test]
    fn malformed_bundle_is_error() {
        assert!(validate(&json!([])).is_err());
    }
    #[test]
    fn changed_provenance_fails() {
        let mut b = parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        b["tables"]["run_manifest"]["rows"][0]["inputs"][0]["sha256"] = json!("0".repeat(64));
        assert!(validate(&b).is_err());
    }
    #[test]
    fn manifest_cannot_upgrade_rights() {
        let mut b = parse_json(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        b["tables"]["run_manifest"]["rows"][0]["source_licence_report"][0]["redistribution_status"] =
            json!("permitted");
        assert!(validate(&b).is_err());
    }
}
