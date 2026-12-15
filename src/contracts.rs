//! Shared row contracts plus the production bundle envelope. No network resolvers.
use anyhow::{Context, Result, ensure};
use serde::de::{self, MapAccess, SeqAccess, Visitor};
use serde::{Deserialize, Deserializer};
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt, fs,
    path::Path,
    sync::OnceLock,
};

pub fn schema() -> &'static Value {
    static VALUE: OnceLock<Value> = OnceLock::new();
    VALUE.get_or_init(|| {
        serde_json::from_str(include_str!("../contracts/0.1.0/schema.json")).unwrap()
    })
}
pub fn catalogue() -> &'static Value {
    static VALUE: OnceLock<Value> = OnceLock::new();
    VALUE.get_or_init(|| {
        serde_json::from_str(include_str!("../contracts/0.1.0/catalogue.json")).unwrap()
    })
}
pub fn geo(name: &str) -> Option<Value> {
    let kind = catalogue()["tables"][name]["geometry_type"].as_str()?;
    Some(
        json!({"version":"1.1.0","primary_column":"geometry","columns":{"geometry":{
            "encoding":"WKB","geometry_types":[kind],
            "crs":serde_json::from_str::<Value>(include_str!("../contracts/0.1.0/crs/7844.projjson")).unwrap()
        }}}),
    )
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
        let mut seen = BTreeSet::new();
        for row in table["rows"].as_array().unwrap() {
            ensure!(
                seen.insert(key(row, &spec["primary_key"])),
                "{name}: duplicate primary key"
            );
            for fk in spec["foreign_keys"].as_array().unwrap() {
                let values: Vec<_> = fk["fields"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|f| &row[f.as_str().unwrap()])
                    .collect();
                if fk["nullable"] == true && values.iter().all(|v| v.is_null()) {
                    continue;
                }
                let found = rows(bundle, fk["table"].as_str().unwrap()).iter().any(|r| {
                    values
                        .iter()
                        .zip(fk["references"].as_array().unwrap())
                        .all(|(v, f)| **v == r[f.as_str().unwrap()])
                });
                ensure!(found, "{name}: missing foreign key {}", fk["fields"]);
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
                if let Some(id) = row["source_release_id"].as_str() {
                    ensure!(
                        eligible(id),
                        "{name}: source is not an eligible verified asset"
                    );
                }
                if let Some(run) = row["run_id"].as_str().and_then(|id| runs.get(id)) {
                    let inputs = run["inputs"].as_array().unwrap();
                    ensure!(!inputs.is_empty(), "run has no inputs");
                    if !row["source_release_id"].is_null() {
                        ensure!(
                            inputs
                                .iter()
                                .any(|i| i["source_release_id"] == row["source_release_id"]),
                            "{name}: row source absent from run provenance"
                        );
                    }
                }
            }
            for (start, end) in [
                ("valid_from", "valid_to"),
                ("observed_start", "observed_end"),
            ] {
                if let (Some(a), Some(b)) = (row[start].as_str(), row[end].as_str()) {
                    let increasing = if start == "observed_start" {
                        chrono::DateTime::parse_from_rfc3339(b)?
                            > chrono::DateTime::parse_from_rfc3339(a)?
                    } else {
                        b > a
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
    Ok(())
}
pub fn merge(bundle: &mut Value, name: &str, new_rows: Vec<Value>) -> Result<()> {
    let spec = &catalogue()["tables"][name];
    ensure!(spec.is_object(), "unknown canonical table {name}");
    if bundle["tables"].get(name).is_none() {
        bundle["tables"][name] = json!({"rows":[]});
        if let Some(g) = geo(name) {
            bundle["tables"][name]["geo"] = g;
        }
    }
    let old = bundle["tables"][name]["rows"].as_array_mut().unwrap();
    for row in new_rows {
        validate_row(name, &row)?;
        let k = key(&row, &spec["primary_key"]);
        if let Some(prior) = old.iter().find(|r| key(r, &spec["primary_key"]) == k) {
            ensure!(
                *prior == row,
                "conflicting dependency or output row in {name}: {k}"
            );
        } else {
            old.push(row);
        }
    }
    old.sort_by_key(|r| key(r, &spec["primary_key"]));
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
    Ok(v)
}
pub fn read_json(path: &Path) -> Result<Value> {
    parse_json(&fs::read_to_string(path).with_context(|| format!("read {}", path.display()))?)
}

#[cfg(test)]
mod tests {
    use super::*;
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
