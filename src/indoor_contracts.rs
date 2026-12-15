//! Track05 contracts: explicit scenario support, never an RF or calibration engine.
use crate::contracts::{rows, schema};
use anyhow::{Context, Result, ensure};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::OnceLock,
};

type Index<'a> = BTreeMap<&'a str, &'a Value>;

fn text<'a>(value: &'a Value, key: &str) -> &'a str {
    value[key].as_str().unwrap_or("")
}
fn array<'a>(value: &'a Value, key: &str) -> &'a [Value] {
    value[key].as_array().map(Vec::as_slice).unwrap_or(&[])
}
fn close(a: f64, b: f64) -> bool {
    a.is_finite() && b.is_finite() && (a - b).abs() <= 1e-8_f64.max(a.abs().max(b.abs()) * 1e-12)
}
fn instant(value: &str) -> Result<chrono::DateTime<chrono::FixedOffset>> {
    Ok(chrono::DateTime::parse_from_rfc3339(value)?)
}

/// Versioned, cross-language hash encoding; not JSON serialization or RFC8785.
pub const HASH_ALGORITHM: &str = "dhe-typed-json-f64-v1";

/// Distinct type tags, UTF-8 byte lengths, ordered arrays, sorted object keys,
/// exact integer decimals and finite f64 bits avoid serializer exponent drift.
pub fn definition_bytes(definition: &Value) -> Result<Vec<u8>> {
    fn encode(value: &Value, out: &mut Vec<u8>) -> Result<()> {
        match value {
            Value::Null => out.push(b'n'),
            Value::Bool(value) => out.push(if *value { b't' } else { b'f' }),
            Value::String(value) => {
                out.extend_from_slice(format!("s{}:", value.len()).as_bytes());
                out.extend_from_slice(value.as_bytes());
            }
            Value::Number(number) => {
                if let Some(value) = number.as_i64() {
                    out.extend_from_slice(format!("i{value};").as_bytes());
                } else if let Some(value) = number.as_u64() {
                    out.extend_from_slice(format!("i{value};").as_bytes());
                } else {
                    let value = number.as_f64().context("unsupported indoor hash number")?;
                    ensure!(value.is_finite(), "nonfinite indoor hash number");
                    out.extend_from_slice(format!("d{:016x};", value.to_bits()).as_bytes());
                }
            }
            Value::Array(values) => {
                out.extend_from_slice(format!("a{}[", values.len()).as_bytes());
                for value in values {
                    encode(value, out)?;
                }
                out.push(b']');
            }
            Value::Object(values) => {
                out.extend_from_slice(format!("o{}{{", values.len()).as_bytes());
                let sorted: BTreeMap<_, _> = values.iter().collect();
                for (key, value) in sorted {
                    encode(&Value::String(key.clone()), out)?;
                    encode(value, out)?;
                }
                out.push(b'}');
            }
        }
        Ok(())
    }
    let mut bytes = format!("{HASH_ALGORITHM}\n").into_bytes();
    encode(definition, &mut bytes)?;
    Ok(bytes)
}

pub fn definition_sha256(definition: &Value) -> Result<String> {
    Ok(format!(
        "{:x}",
        Sha256::digest(definition_bytes(definition)?)
    ))
}

/// Scope the lexical check to Indoor protocol/table envelopes, leaving historic
/// JSON behavior unchanged for all other tracks.
pub fn contains_indoor_contracts(value: &Value) -> bool {
    if value["operation"]
        .as_str()
        .is_some_and(|operation| operation.starts_with("indoor-"))
        || value["parameters"].get("indoor_contracts").is_some()
        || ["building", "terrain_tile", "indoor_viability"]
            .iter()
            .any(|table| value["tables"].get(*table).is_some())
    {
        return true;
    }
    match value {
        Value::Object(values) => values.values().any(contains_indoor_contracts),
        Value::Array(values) => values.iter().any(contains_indoor_contracts),
        _ => false,
    }
}

/// JSON is already syntax-checked. Examine only unquoted numeric tokens before
/// accepting an Indoor envelope, because serde may otherwise round a bare
/// integer beyond u64/i64 into f64. Decimal/exponent tokens are explicit f64.
pub fn check_integer_tokens(input: &str) -> Result<()> {
    let bytes = input.as_bytes();
    let mut index = 0;
    let mut quoted = false;
    while index < bytes.len() {
        let byte = bytes[index];
        if quoted {
            if byte == b'\\' {
                index += 2;
                continue;
            }
            if byte == b'"' {
                quoted = false;
            }
            index += 1;
        } else if byte == b'"' {
            quoted = true;
            index += 1;
        } else if byte == b'-' || byte.is_ascii_digit() {
            let start = index;
            index += 1;
            while index < bytes.len()
                && (bytes[index].is_ascii_digit() || b".eE+-".contains(&bytes[index]))
            {
                index += 1;
            }
            let token = &input[start..index];
            if !token.bytes().any(|b| b".eE".contains(&b)) {
                ensure!(
                    token != "-0",
                    "indoor bare integer -0 is ambiguous; use 0 or -0.0"
                );
                let valid = if token.starts_with('-') {
                    token.parse::<i64>().is_ok()
                } else {
                    token.parse::<u64>().is_ok()
                };
                ensure!(
                    valid,
                    "indoor bare integer is outside i64/u64; do not round silently"
                );
            }
        } else {
            index += 1;
        }
    }
    Ok(())
}

/// Scope membership is a set; member order is normalized before hashing.
pub fn network_scope_id(definition: &Value) -> Result<String> {
    let mut normalized = definition.clone();
    let members = normalized["members"]
        .as_array_mut()
        .context("scope members absent")?;
    members.sort_by_key(|value| definition_bytes(value).unwrap());
    Ok(format!("indoor-scope:{}", definition_sha256(&normalized)?))
}

fn validate_manifest_shape(value: &Value) -> Result<()> {
    static VALIDATOR: OnceLock<jsonschema::Validator> = OnceLock::new();
    let validator = VALIDATOR.get_or_init(|| {
        let s = json!({"$schema":"https://json-schema.org/draft/2020-12/schema", "$defs":schema()["$defs"], "$ref":"#/$defs/indoor_contract_manifest"});
        jsonschema::options().should_validate_formats(true).build(&s).expect("embedded indoor manifest schema")
    });
    let errors: Vec<_> = validator
        .iter_errors(value)
        .take(20)
        .map(|e| e.to_string())
        .collect();
    ensure!(
        errors.is_empty(),
        "indoor manifest contract: {}",
        errors.join("; ")
    );
    Ok(())
}

fn source<'a>(sources: &Index<'a>, id: &str) -> Result<&'a Value> {
    let source = sources.get(id).context("indoor source receipt absent")?;
    ensure!(
        source["receipt_status"] == "verified_asset"
            && source["analysis_eligibility"] == "eligible",
        "indoor source is not an eligible verified asset"
    );
    Ok(source)
}
fn source_hashes(values: &[Value], run: &Value, sources: &Index<'_>) -> Result<()> {
    let mut seen = BTreeSet::new();
    for value in values {
        let id = text(value, "source_release_id");
        ensure!(seen.insert(id), "duplicate indoor source support");
        ensure!(
            source(sources, id)?["sha256"] == value["sha256"],
            "indoor source hash mismatch"
        );
        ensure!(
            array(run, "inputs")
                .iter()
                .any(|r| r["source_release_id"] == id),
            "indoor source absent from run inputs"
        );
    }
    Ok(())
}
fn capture_interval(row: &Value) -> Result<()> {
    let a = row["acquired_from"].as_str();
    let b = row["acquired_to"].as_str();
    ensure!(
        a.is_some() == b.is_some(),
        "partial indoor acquisition interval"
    );
    ensure!(
        a.is_none() == (row["date_precision"] == "unknown"),
        "indoor capture precision disagrees with date support"
    );
    if let (Some(a), Some(b)) = (a, b) {
        ensure!(
            instant(a)? < instant(b)?,
            "empty or reversed indoor acquisition interval"
        );
    }
    Ok(())
}
fn paired_bounds(
    row: &Value,
    low: &str,
    high: &str,
    maximum: Option<f64>,
) -> Result<Option<(f64, f64)>> {
    let a = row[low].as_f64();
    let b = row[high].as_f64();
    ensure!(a.is_some() == b.is_some(), "partial indoor bounds");
    if let (Some(a), Some(b)) = (a, b) {
        ensure!(a <= b, "unordered indoor bounds");
        ensure!(
            maximum.is_none_or(|limit| b <= limit + 1e-8_f64.max(limit.abs() * 1e-12)),
            "indoor bounds exceed support"
        );
        Ok(Some((a, b)))
    } else {
        Ok(None)
    }
}

struct RunSupport<'a> {
    run: &'a Value,
    scopes: Index<'a>,
    scenarios: Index<'a>,
    receipts: BTreeMap<(&'a str, &'a str), &'a Value>,
}

fn manifest_support<'a>(
    run: &'a Value,
    block: &'a Value,
    bundle: &'a Value,
    sources: &Index<'a>,
) -> Result<RunSupport<'a>> {
    validate_manifest_shape(block)?;
    let mut scopes = BTreeMap::new();
    for item in array(block, "network_scopes") {
        let id = text(item, "network_scope_id");
        let definition = &item["definition"];
        let members = array(definition, "members");
        ensure!(
            scopes.insert(id, item).is_none(),
            "duplicate indoor network scope"
        );
        ensure!(
            id == network_scope_id(definition)?,
            "network scope hash differs from immutable membership"
        );
        let mut seen = BTreeSet::new();
        if definition["scope_status"] == "not_assessed" {
            ensure!(
                members.is_empty()
                    && definition["aggregation_rule"] == "not_assessed"
                    && definition["retail_wholesale_eligibility"] == "unknown",
                "empty scope must remain unassessed"
            );
        } else {
            ensure!(
                !members.is_empty() && definition["aggregation_rule"] != "not_assessed",
                "identified scope needs members and an aggregation rule"
            );
            if definition["aggregation_rule"] == "single_member" {
                ensure!(members.len() == 1, "single scope has multiple members");
            }
        }
        for member in members {
            ensure!(
                seen.insert(serde_json::to_string(member)?),
                "duplicate indoor scope member"
            );
            source(sources, text(member, "source_release_id"))?;
            ensure!(
                array(run, "inputs")
                    .iter()
                    .any(|r| r["source_release_id"] == member["source_release_id"]),
                "scope member source absent from run inputs"
            );
            ensure!(
                rows(bundle, "coverage_prediction").iter().any(|r| member
                    .as_object()
                    .unwrap()
                    .iter()
                    .all(|(k, v)| &r[k] == v)),
                "scope member does not resolve to exact admitted prediction"
            );
        }
    }
    let mut scenarios = BTreeMap::new();
    let mut scenario_ids = BTreeSet::new();
    for item in array(block, "scenarios") {
        let definition = &item["definition"];
        let hash = text(item, "scenario_manifest_sha256");
        ensure!(
            scenarios.insert(hash, item).is_none()
                && scenario_ids.insert(text(definition, "scenario_id")),
            "duplicate indoor scenario"
        );
        ensure!(
            hash == definition_sha256(definition)?,
            "indoor scenario definition checksum mismatch"
        );
        let scope = scopes
            .get(text(definition, "network_scope_id"))
            .context("scenario network scope absent")?;
        ensure!(
            instant(text(definition, "period_start"))? < instant(text(definition, "period_end"))?,
            "empty or reversed indoor scenario interval"
        );
        let support = array(definition, "feature_source_hashes");
        source_hashes(support, run, sources)?;
        for member in array(&scope["definition"], "members") {
            ensure!(
                support
                    .iter()
                    .any(|s| s["source_release_id"] == member["source_release_id"]),
                "scenario omits a selected network source"
            );
        }
    }
    let mut receipts = BTreeMap::new();
    let mut receipt_uris = BTreeSet::new();
    let mut receipt_hashes = BTreeSet::new();
    for item in array(block, "validation_receipts") {
        let uri = text(item, "validation_receipt_uri");
        let hash = text(item, "validation_receipt_sha256");
        ensure!(
            receipt_uris.insert(uri) && receipt_hashes.insert(hash),
            "duplicate indoor validation receipt"
        );
        ensure!(
            hash == definition_sha256(&item["definition"])?,
            "synthetic reference checksum mismatch"
        );
        let mut sample_ids = BTreeSet::new();
        for sample in array(&item["definition"], "samples") {
            ensure!(
                sample_ids.insert(text(sample, "sample_id")),
                "duplicate synthetic reference sample"
            );
        }
        receipts.insert((uri, hash), item);
    }
    Ok(RunSupport {
        run,
        scopes,
        scenarios,
        receipts,
    })
}

fn same_source_hashes(a: &[Value], b: &[Value]) -> Result<bool> {
    let normalize = |values: &[Value]| -> Result<BTreeSet<String>> {
        values
            .iter()
            .map(|v| Ok(serde_json::to_string(v)?))
            .collect()
    };
    Ok(normalize(a)? == normalize(b)?)
}

fn check_result(
    row: &Value,
    bundle: &Value,
    support: &RunSupport<'_>,
    sources: &Index<'_>,
) -> Result<()> {
    let scenario = support
        .scenarios
        .get(text(row, "scenario_manifest_sha256"))
        .context("indoor scenario hash absent from producer")?;
    let definition = &scenario["definition"];
    for field in [
        "scenario_id",
        "network_scope_id",
        "model_version",
        "metric_definition_version",
        "period_start",
        "period_end",
        "metric_kind",
        "weight_method",
        "attenuation_statistic",
    ] {
        ensure!(
            row[field] == definition[field],
            "indoor result differs from exact scenario: {field}"
        );
    }
    ensure!(
        same_source_hashes(
            array(row, "feature_source_hashes"),
            array(definition, "feature_source_hashes")
        )?,
        "indoor row source hashes differ from scenario"
    );
    source_hashes(array(row, "feature_source_hashes"), support.run, sources)?;
    let population = rows(bundle, "population")
        .iter()
        .find(|p| {
            [
                "area_type",
                "area_code",
                "geography_version",
                "population_concept",
                "reference_period",
            ]
            .iter()
            .all(|k| p[*k] == row[*k])
        })
        .context("indoor exact native population support absent")?;
    let mut population_sources = BTreeSet::new();
    if let Some(id) = population["source_release_id"].as_str() {
        population_sources.insert(id);
    }
    if let Some(id) = population["run_id"].as_str() {
        let parent = rows(bundle, "run_manifest")
            .iter()
            .find(|r| r["run_id"] == id)
            .context("population producing run absent")?;
        for input in array(parent, "inputs") {
            population_sources.insert(text(input, "source_release_id"));
        }
    }
    ensure!(
        !population_sources.is_empty(),
        "population lineage is absent"
    );
    for id in population_sources {
        source(sources, id)?;
        ensure!(
            array(support.run, "inputs")
                .iter()
                .any(|r| r["source_release_id"] == id)
                && array(row, "feature_source_hashes")
                    .iter()
                    .any(|r| r["source_release_id"] == id),
            "population lineage is absent from indoor source support"
        );
    }
    let basis = text(row, "population_basis");
    let fields = [
        "eligible_population_persons",
        "evaluated_population_persons",
        "unevaluated_population_persons",
    ];
    let total = population[basis].as_f64();
    if let Some(total) = total {
        let eligible = row[fields[0]]
            .as_f64()
            .context("eligible indoor population is missing")?;
        let evaluated = row[fields[1]]
            .as_f64()
            .context("evaluated indoor population is missing")?;
        let unevaluated = row[fields[2]]
            .as_f64()
            .context("unevaluated indoor population is missing")?;
        ensure!(
            close(total, eligible) && close(total, evaluated + unevaluated),
            "indoor population conservation or native support mismatch"
        );
        if row["assessment_status"] == "not_estimable" {
            ensure!(
                evaluated == 0.0,
                "not-estimable result invents evaluated support"
            );
        }
    } else {
        for field in fields {
            ensure!(
                row[field].is_null(),
                "unknown source population became known"
            );
            ensure!(
                row[format!("{field}_status")] == population[format!("{basis}_status")],
                "indoor population missingness reason changed"
            );
        }
    }
    let attenuation = paired_bounds(row, "attenuation_lower_db", "attenuation_upper_db", None)?;
    let exposure = paired_bounds(
        row,
        "exposed_population_lower_persons",
        "exposed_population_upper_persons",
        total,
    )?;
    let score_bounds = paired_bounds(row, "score_lower", "score_upper", Some(100.0))?;
    if row["assessment_status"] == "scenario_only" {
        for field in [
            "attenuation_lower_db",
            "attenuation_upper_db",
            "exposed_population_lower_persons",
            "exposed_population_upper_persons",
            "susceptibility_class",
        ] {
            if !row[field].is_null() {
                let status = if field == "susceptibility_class" {
                    "susceptibility_status".to_owned()
                } else {
                    format!("{field}_status")
                };
                ensure!(
                    row[status] == "estimated",
                    "scenario-derived indoor measures must be estimated"
                );
            }
        }
    }
    if attenuation.is_some() {
        ensure!(
            ["stipulated_entry_loss", "itu_p2109_entry_loss"]
                .contains(&text(definition, "model_kind"))
                && row["attenuation_statistic"].is_string(),
            "ordinal evidence does not authorize numeric attenuation"
        );
    }
    if exposure.is_some() {
        ensure!(
            total.is_some() && definition["exposure_definition"].is_string(),
            "exposure bounds lack a population denominator or definition"
        );
    }
    // No genuine validation producer has been qualified. A declaration or URI
    // alone must never turn an attenuation scenario into a service probability.
    ensure!(
        score_bounds.is_none() && row["uncertainty_type"] != "statistical_interval",
        "empirical interval producer is not qualified"
    );
    if row["assessment_status"] == "calibrated" {
        ensure!(
            sources
                .values()
                .filter(|s| s["receipt_status"] == "verified_asset"
                    && s["analysis_eligibility"] == "eligible")
                .all(|s| s["access_status"] == "synthetic"),
            "real indoor calibration producer is not qualified"
        );
        for input in array(support.run, "inputs") {
            ensure!(
                source(sources, text(input, "source_release_id"))?["access_status"] == "synthetic",
                "real indoor calibration producer is not qualified"
            );
        }
        ensure!(
            definition["model_kind"] == "synthetic_calibrated_reference",
            "calibrated result lacks synthetic reference model"
        );
        let scope = support
            .scopes
            .get(text(row, "network_scope_id"))
            .context("indoor scope absent")?;
        ensure!(
            !array(&scope["definition"], "members").is_empty(),
            "unassessed scope cannot certify calibration"
        );
        let receipt = support
            .receipts
            .get(&(
                text(row, "validation_receipt_uri"),
                text(row, "validation_receipt_sha256"),
            ))
            .context("synthetic reference receipt absent")?;
        let reference = &receipt["definition"];
        for field in [
            "scenario_manifest_sha256",
            "network_scope_id",
            "model_version",
            "metric_definition_version",
            "area_type",
            "area_code",
            "geography_version",
            "period_start",
            "period_end",
            "weight_method",
            "population_concept",
            "reference_period",
            "population_basis",
        ] {
            ensure!(
                reference[field] == row[field],
                "synthetic reference differs from result support: {field}"
            );
        }
        let mut eligible = 0.0;
        let mut evaluated = 0.0;
        let mut weighted_probability = 0.0;
        for sample in array(reference, "samples") {
            let weight = sample["weight_persons"]
                .as_f64()
                .context("synthetic reference weight absent")?;
            eligible += weight;
            if let Some(probability) = sample["adequacy_probability"].as_f64() {
                evaluated += weight;
                weighted_probability += weight * probability;
            }
        }
        ensure!(
            evaluated > 0.0 && evaluated.is_finite() && weighted_probability.is_finite(),
            "synthetic reference evaluated support is absent or overflows"
        );
        for (field, expected) in fields
            .into_iter()
            .zip([eligible, evaluated, eligible - evaluated])
        {
            ensure!(
                row[field]
                    .as_f64()
                    .is_some_and(|value| close(value, expected)),
                "synthetic reference denominator mismatch"
            );
        }
        let expected_score = (weighted_probability / evaluated) * 100.0;
        ensure!(
            row["calibrated_score"]
                .as_f64()
                .is_some_and(|value| close(value, expected_score)),
            "synthetic score differs from weighted reference"
        );
    }
    Ok(())
}

/// Called after shared schema, key, status and source/run provenance validation.
pub fn validate(bundle: &Value) -> Result<()> {
    let sources: Index<'_> = rows(bundle, "source_release")
        .iter()
        .map(|r| (text(r, "source_release_id"), r))
        .collect();
    let mut exact_footprints: BTreeMap<(&str, &str), Vec<&Value>> = BTreeMap::new();
    let mut raw_ids = BTreeSet::new();
    let mut raw_indices = BTreeSet::new();
    for row in rows(bundle, "building") {
        capture_interval(row)?;
        let receipt = source(&sources, text(row, "source_release_id"))?;
        let raw = &row["raw_id_mapping"];
        if let Some(id) = raw["source_record_id"].as_str() {
            ensure!(
                raw_ids.insert((text(row, "source_release_id"), id)),
                "duplicate original building record identity"
            );
        }
        if let Some(index) = raw["source_record_index"].as_u64() {
            ensure!(
                raw_indices.insert((text(row, "source_release_id"), index)),
                "duplicate original building record identity"
            );
        }
        if raw["raw_properties"]
            .get("confidence")
            .is_some_and(Value::is_null)
        {
            ensure!(
                row["source_confidence"].is_null(),
                "source missing confidence cannot become observed"
            );
        }

        ensure!(
            raw["source_asset_sha256"] == receipt["sha256"],
            "raw building asset hash differs from source"
        );
        if let Some(height) = raw["raw_properties"].get("height")
            && (height.is_null() || height.as_f64().is_some_and(|v| v < 0.0))
        {
            ensure!(
                row["height_m"].is_null(),
                "source missing height cannot become a canonical measurement"
            );
        }
        ensure!(
            raw["source_record_id"].is_string() || raw["source_record_index"].is_u64(),
            "building raw identity absent"
        );
        if ["modelled", "scenario"].contains(&text(row, "material_evidence")) {
            ensure!(
                row["material_status"] == "estimated",
                "assumed material cannot become observed construction"
            );
        } else if row["material_evidence"] == "observed" {
            ensure!(
                row["material_status"] == "observed",
                "observed material evidence has incompatible status"
            );
        }
        exact_footprints
            .entry((text(row, "source_release_id"), text(row, "geometry")))
            .or_default()
            .push(row);
    }
    for rows in exact_footprints.values().filter(|rows| rows.len() > 1) {
        ensure!(
            rows[0]["duplicate_group_id"].is_string()
                && rows
                    .iter()
                    .all(|row| row["duplicate_group_id"] == rows[0]["duplicate_group_id"]),
            "unmarked exact duplicate footprint"
        );
    }
    let mut assets = BTreeSet::new();
    for row in rows(bundle, "terrain_tile") {
        ensure!(
            assets.insert((
                text(row, "source_release_id"),
                text(row, "asset_sha256"),
                text(row, "asset_uri")
            )),
            "duplicate immutable terrain asset"
        );
        capture_interval(row)?;
        let receipt = source(&sources, text(row, "source_release_id"))?;
        ensure!(
            row["asset_uri"] == receipt["asset_uri"] && row["asset_sha256"] == receipt["sha256"],
            "terrain asset differs from immutable source receipt"
        );
        ensure!(
            row["horizontal_crs"] == receipt["source_crs"],
            "terrain native CRS differs from source receipt"
        );
    }
    let mut supports = BTreeMap::new();
    for run in rows(bundle, "run_manifest") {
        if let Some(block) = run["parameters"].get("indoor_contracts") {
            supports.insert(
                text(run, "run_id"),
                manifest_support(run, block, bundle, &sources)?,
            );
        }
    }
    for row in rows(bundle, "indoor_viability") {
        let support = supports
            .get(text(row, "run_id"))
            .context("indoor result lacks typed producer manifest")?;
        check_result(row, bundle, support, &sources)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture() -> Value {
        crate::contracts::parse_json(include_str!("../fixtures/indoor/minimal.json")).unwrap()
    }
    fn valid(bundle: &Value) -> Result<()> {
        crate::contracts::validate(bundle)
    }

    #[test]
    fn typed_hash_vectors_are_cross_language_and_type_preserving() {
        let vectors =
            crate::contracts::parse_json(include_str!("../fixtures/indoor/hash-vectors.json"))
                .unwrap();
        assert_eq!(vectors["algorithm"], HASH_ALGORITHM);
        for vector in array(&vectors, "vectors") {
            assert_eq!(
                hex::encode(definition_bytes(&vector["value"]).unwrap()),
                text(vector, "canonical_hex"),
                "{}",
                text(vector, "name")
            );
            assert_eq!(
                definition_sha256(&vector["value"]).unwrap(),
                text(vector, "sha256"),
                "{}",
                text(vector, "name")
            );
        }
        assert_ne!(
            definition_sha256(&json!(true)).unwrap(),
            definition_sha256(&json!(1)).unwrap()
        );
        assert_ne!(
            definition_sha256(&json!(1)).unwrap(),
            definition_sha256(&json!(1.0)).unwrap()
        );
        assert_ne!(
            definition_sha256(&json!(0.0)).unwrap(),
            definition_sha256(&json!(-0.0)).unwrap()
        );
    }
    #[test]
    fn indoor_raw_json_rejects_oversized_integers_but_preserves_strings_and_floats() {
        for token in ["18446744073709551616", "-9223372036854775809", "-0"] {
            let raw = format!(r#"{{"parameters":{{"indoor_contracts":{{}}}},"value":{token}}}"#);
            assert!(
                crate::contracts::parse_json(&raw)
                    .unwrap_err()
                    .to_string()
                    .contains("bare integer")
            );
        }
        for token in [
            "18446744073709551615",
            "-9223372036854775808",
            "1e20",
            "0",
            "-0.0",
            r#""18446744073709551616""#,
        ] {
            let raw = format!(r#"{{"parameters":{{"indoor_contracts":{{}}}},"value":{token}}}"#);
            crate::contracts::parse_json(&raw).unwrap();
        }
        crate::contracts::parse_json(r#"{"parameters":{"indoor_contracts":{}},"identifier":"embedded\"18446744073709551616\\suffix"}"#).unwrap();
        // Scope is deliberate: historical non-Indoor JSON behavior is unchanged.
        crate::contracts::parse_json(r#"{"value":18446744073709551616}"#).unwrap();
    }
    #[test]
    fn standalone_indoor_jobs_enforce_the_identity_numeric_domain() {
        for token in ["-0", "18446744073709551616", "-9223372036854775809"] {
            let raw =
                format!(r#"{{"operation":"indoor-scenarios","parameters":{{"value":{token}}}}}"#);
            assert!(crate::contracts::parse_json(&raw).is_err());
        }
        for token in ["0", "-0.0", "1e20"] {
            let raw =
                format!(r#"{{"operation":"indoor-scenarios","parameters":{{"value":{token}}}}}"#);
            crate::contracts::parse_json(&raw).unwrap();
        }
        crate::contracts::parse_json(r#"{"operation":"coverage","parameters":{"value":-0}}"#)
            .unwrap();
    }
    #[test]
    fn raw_record_and_terrain_asset_aliases_fail() {
        for (table, id) in [
            ("building", "source_building_id"),
            ("terrain_tile", "asset_id"),
        ] {
            let mut bundle = fixture();
            let mut alias = bundle["tables"][table]["rows"][0].clone();
            alias[id] = json!("alias");
            bundle["tables"][table]["rows"]
                .as_array_mut()
                .unwrap()
                .push(alias);
            assert!(
                valid(&bundle)
                    .unwrap_err()
                    .to_string()
                    .contains("duplicate")
            );
        }
    }
    #[test]
    fn consumed_population_lineage_and_reference_cohort_are_bound() {
        let mut bundle = fixture();
        let mut source = bundle["tables"]["source_release"]["rows"][0].clone();
        source["source_release_id"] = json!("unrecorded-population");
        bundle["tables"]["source_release"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(source);
        bundle["tables"]["population"]["rows"][0]["source_release_id"] =
            json!("unrecorded-population");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("population lineage")
        );
        let mut bundle = fixture();
        let mut population = bundle["tables"]["population"]["rows"][0].clone();
        population["reference_period"] = json!("2020-Q1");
        bundle["tables"]["population"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(population);
        bundle["tables"]["indoor_viability"]["rows"][0]["reference_period"] = json!("2020-Q1");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("reference differs")
        );
    }
    #[test]
    fn missing_confidence_and_scenario_loss_do_not_become_observations() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["building"]["rows"][0];
        row["source_confidence"] = json!(0.75);
        row["source_confidence_status"] = json!("observed");
        row["confidence_scale"] = json!("invented probability");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("missing confidence")
        );
        let mut bundle = fixture();
        bundle["tables"]["indoor_viability"]["rows"][2]["attenuation_lower_db_status"] =
            json!("observed");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("must be estimated")
        );
    }
    #[test]
    fn authored_fixture_and_reference_scores_are_valid() {
        let bundle = fixture();
        valid(&bundle).unwrap();
        let r = rows(&bundle, "indoor_viability");
        assert_eq!(r[0]["calibrated_score"], 56);
        assert_eq!(r[1]["calibrated_score"], 80);
        assert_eq!(r[1]["evaluated_population_persons"], 60);
        assert_eq!(r[1]["unevaluated_population_persons"], 40);
    }
    #[test]
    fn synthetic_arithmetic_never_becomes_real_calibration() {
        let mut bundle = fixture();
        bundle["tables"]["source_release"]["rows"][0]["access_status"] = json!("public_download");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("calibration producer")
        );
        let mut bundle = fixture();
        bundle["tables"]["indoor_viability"]["rows"][0]["calibrated_score"] = json!(80);
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("weighted reference")
        );
    }
    #[test]
    fn population_support_cannot_be_lost_or_relabelled() {
        let mut bundle = fixture();
        bundle["tables"]["indoor_viability"]["rows"][1]["unevaluated_population_persons"] =
            json!(0);
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("conservation")
        );
        let mut bundle = fixture();
        bundle["tables"]["population"]["rows"][1]["source_count_status"] = json!("suppressed");
        bundle["tables"]["population"]["rows"][1]["value_status"] = json!("suppressed");
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("missingness reason")
        );
    }
    #[test]
    fn observed_zero_native_population_remains_a_valid_unscored_result() {
        let mut bundle = fixture();
        bundle["tables"]["population"]["rows"][0]["source_count"] = json!(0);
        let mut row = bundle["tables"]["indoor_viability"]["rows"][4].clone();
        for field in [
            "eligible_population_persons",
            "evaluated_population_persons",
            "unevaluated_population_persons",
        ] {
            row[field] = json!(0);
            row[format!("{field}_status")] = json!("observed");
        }
        bundle["tables"]["indoor_viability"]["rows"] = json!([row]);
        valid(&bundle).unwrap();
    }
    #[test]
    fn negative_height_stays_only_in_raw_provenance() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["building"]["rows"][1];
        assert_eq!(row["raw_id_mapping"]["raw_properties"]["height"], -1);
        row["height_m"] = json!(-1);
        row["height_m_status"] = json!("observed");
        row["height_reference"] = json!("above_ground");
        assert!(valid(&bundle).is_err());
    }
    #[test]
    fn exact_duplicate_footprints_need_an_explicit_group() {
        let mut bundle = fixture();
        bundle["tables"]["building"]["rows"][1]["duplicate_group_id"] = Value::Null;
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("duplicate footprint")
        );
    }
    #[test]
    fn scenario_only_cannot_emit_a_calibrated_score() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["indoor_viability"]["rows"][2];
        row["calibrated_score"] = json!(56);
        row["calibrated_score_status"] = json!("estimated");
        assert!(valid(&bundle).is_err());
    }
    #[test]
    fn empty_network_scope_preserves_generic_scenario_without_identity() {
        let bundle = fixture();
        valid(&bundle).unwrap();
        let block = &bundle["tables"]["run_manifest"]["rows"][0]["parameters"]["indoor_contracts"];
        assert!(array(&block["network_scopes"][2]["definition"], "members").is_empty());
        assert!(rows(&bundle, "indoor_viability")[2]["calibrated_score"].is_null());
    }
    #[test]
    fn changed_scope_and_scenario_inputs_fail_immutable_hashes() {
        for field in ["scope", "scenario"] {
            let mut bundle = fixture();
            let block =
                &mut bundle["tables"]["run_manifest"]["rows"][0]["parameters"]["indoor_contracts"];
            if field == "scope" {
                block["network_scopes"][0]["definition"]["members"][0]["footprint_id"] =
                    json!("changed");
            } else {
                block["scenarios"][2]["definition"]["model_parameters"]["entry_loss_lower_db"] =
                    json!(21);
            }
            assert!(valid(&bundle).is_err());
        }
    }
    #[test]
    fn terrain_unknown_metadata_is_preserved_but_hashes_are_checked() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["terrain_tile"]["rows"][1];
        assert!(row["height_unit"].is_null());
        assert!(row["nodata_encoding"].is_null());
        row["asset_sha256"] = json!("0".repeat(64));
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("terrain asset")
        );
    }
    #[test]
    fn capture_and_output_intervals_are_typed_and_nonempty() {
        let mut bundle = fixture();
        let row = &mut bundle["tables"]["building"]["rows"][0];
        row["date_precision"] = json!("day");
        row["acquired_from"] = json!("2026-01-01T00:00:00Z");
        row["acquired_to"] = row["acquired_from"].clone();
        assert!(
            valid(&bundle)
                .unwrap_err()
                .to_string()
                .contains("acquisition interval")
        );
    }
}
