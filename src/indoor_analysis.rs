//! Bounded indoor entry-loss scenarios, with native geometry and population support.
//! Entry loss is an explicit physical scenario; it never certifies a service probability.
use crate::{
    contracts,
    indoor_contracts::{HASH_ALGORITHM, definition_sha256},
    runtime::{Context, FileRef, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use statrs::distribution::{ContinuousCDF, Normal};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
};

pub const MODEL_PDF_SHA256: &str =
    "2843570ac56c17eeda3b1db664683a8d8520cb6dbe6f3d657a70e61f36f09281";
const LIMITATIONS: [&str; 8] = [
    "Building-entry loss is a stipulated physical scenario, not measured indoor performance or clinical readiness.",
    "Footprint population weights are allocation assumptions, not observed household occupancy or residential use.",
    "Unknown building materials are not inferred from height, dwelling form, age or source confidence.",
    "Terrain is native context only; no building-scale line of sight, facade angle or serving transmitter is inferred.",
    "Model nonexceedance quantiles are scenario bounds, not a confidence interval.",
    "Population, building, terrain and scenario dates retain their different vintages and unknown acquisition dates.",
    "Native-area covariates are ecological context; no health counts or rates are downscaled to building occupants.",
    "Affordability, prepaid limits, devices, digital ability, fixed broadband and clinical service access remain unmeasured.",
];

fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v[key]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("indoor missing {key}"))
}
fn array<'a>(v: &'a Value, key: &str) -> Result<&'a [Value]> {
    v[key]
        .as_array()
        .map(Vec::as_slice)
        .with_context(|| format!("indoor missing {key} array"))
}
fn number(v: &Value, key: &str) -> Result<f64> {
    v[key]
        .as_f64()
        .filter(|n| n.is_finite())
        .with_context(|| format!("indoor nonfinite or missing {key}"))
}
fn close(a: f64, b: f64) -> bool {
    a.is_finite() && b.is_finite() && (a - b).abs() <= 1e-6_f64.max(a.abs().max(b.abs()) * 1e-8)
}
fn geometry_hash(v: &Value) -> Result<String> {
    Ok(sha256_bytes(&hex::decode(
        v.as_str().context("indoor geometry must be WKB hex")?,
    )?))
}
fn save(directory: &Path, name: &str, value: &Value) -> Result<()> {
    fs::write(directory.join(name), serde_json::to_vec_pretty(value)?)?;
    Ok(())
}
fn read_indoor_json(path: &Path) -> Result<Value> {
    let text = fs::read_to_string(path)?;
    crate::indoor_contracts::check_integer_tokens(&text)?;
    contracts::parse_json(&text)
}
fn put(row: &mut Map<String, Value>, key: &str, value: Option<f64>, missing: &str) {
    row.insert(key.into(), json!(value));
    row.insert(
        format!("{key}_status"),
        json!(if value.is_some() {
            "estimated"
        } else {
            missing
        }),
    );
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
struct AreaKey {
    area_type: String,
    area_code: String,
    geography_version: String,
}
impl AreaKey {
    fn from_row(row: &Value) -> Result<Self> {
        Ok(Self {
            area_type: text(row, "area_type")?.into(),
            area_code: text(row, "area_code")?.into(),
            geography_version: text(row, "geography_version")?.into(),
        })
    }
    fn side(row: &Value, side: &str) -> Result<Self> {
        Ok(Self {
            area_type: text(row, &format!("{side}_area_type"))?.into(),
            area_code: text(row, &format!("{side}_area_code"))?.into(),
            geography_version: text(row, &format!("{side}_geography_version"))?.into(),
        })
    }
    fn key(&self) -> Result<String> {
        Ok(serde_json::to_string(&serde_json::to_value(self)?)?)
    }
    fn matches(&self, row: &Value) -> bool {
        row["area_type"] == self.area_type
            && row["area_code"] == self.area_code
            && row["geography_version"] == self.geography_version
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct P2Producer {
    bundle_sha256: String,
    manifest_sha256: String,
    selection_domain_sha256: String,
    admission_sha256: String,
}
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    protocol_id: String,
    protocol_sha256: String,
    target_areas: Vec<AreaKey>,
    population_concept: String,
    population_basis: String,
    reference_period: String,
    crosswalk_weight_basis: String,
    crosswalk_reference_period: String,
    cohort_receipt: FileRef,
    p2_producer: P2Producer,
    period_type: String,
    date_precision: String,
    indoor_contracts: Value,
    illustrative_endpoint_sensitivities: Vec<Value>,
    context_mode: String,
}

/// Published ITU-R P.2109-2 equations 1–10 and Table 1. Quantiles are not CIs.
pub fn entry_loss_db(
    material: &str,
    frequency_ghz: f64,
    angle_degrees: f64,
    probability: f64,
) -> Result<f64> {
    ensure!(
        frequency_ghz.is_finite() && (0.08..=100.0).contains(&frequency_ghz),
        "indoor frequency outside the qualified 0.08–100 GHz range"
    );
    ensure!(
        angle_degrees.is_finite() && angle_degrees.abs() <= 90.0,
        "indoor facade angle outside project physical guard"
    );
    ensure!(
        probability.is_finite() && (0.01..=0.99).contains(&probability),
        "indoor probability outside the qualified 0.01–0.99 range"
    );
    let c = match material {
        "traditional" => [12.64, 3.72, 0.96, 9.6, 2.0, 9.1, -3.0, 4.5, -2.0],
        "thermally_efficient" => [28.19, -3.0, 8.48, 13.5, 3.8, 27.8, -2.9, 9.4, -2.1],
        _ => anyhow::bail!("indoor material must be an explicit qualified envelope scenario"),
    };
    let f = frequency_ghz.log10();
    let z = Normal::new(0.0, 1.0)?.inverse_cdf(probability);
    let a = c[0] + c[1] * f + c[2] * f * f + 0.212 * angle_degrees.abs() + z * (c[3] + c[4] * f);
    let b = c[5] + c[6] * f + z * (c[7] + c[8] * f);
    let max = a.max(b).max(-3.0);
    let result = max
        + 10.0
            * ([a, b, -3.0]
                .iter()
                .map(|x| 10.0_f64.powf((x - max) / 10.0))
                .sum::<f64>())
            .log10();
    ensure!(result.is_finite(), "indoor model calculation is nonfinite");
    Ok(result)
}

/// Subtract a stipulated entry loss from explicitly quantitative power only.
pub fn indoor_power_dbm(outdoor: f64, loss: f64) -> Result<f64> {
    ensure!(
        outdoor.is_finite() && loss.is_finite() && loss >= 0.0,
        "invalid quantitative RF arithmetic"
    );
    let result = outdoor - loss;
    ensure!(result.is_finite(), "RF arithmetic overflow");
    Ok(result)
}

/// Reused by the verifier so the published RF equation has one production owner.
pub fn model_evaluation(definition: &Value) -> Result<Value> {
    ensure!(
        definition["metric_kind"] == "attenuation_scenario",
        "indoor scenarios cannot create a calibrated metric"
    );
    let p = &definition["model_parameters"];
    let kind = text(definition, "model_kind")?;
    let (low, high, quantiles, reference, material, frequency, angle) = match kind {
        "itu_p2109_entry_loss" => {
            ensure!(
                p["parameter_version"] == "indoor-entry-loss-scenarios-v1",
                "indoor model parameter version differs"
            );
            ensure!(
                p["reference"]
                    == json!({"recommendation":"ITU-R P.2109-2","edition":"2023-08","pdf_sha256":MODEL_PDF_SHA256,"coefficient_set":"itu-p2109-2-table1"}),
                "indoor model reference or coefficient set differs"
            );
            ensure!(
                p["material_basis"] == "explicit_uniform_envelope_scenario"
                    && p["angle_basis"] == "stipulated_not_derived_from_terrain_or_serving_cell",
                "indoor material or facade assumptions are unsupported"
            );
            let material = text(p, "material_class")?;
            let frequency = number(p, "frequency_ghz")?;
            let angle = number(p, "facade_elevation_angle_degrees")?;
            let q = &p["nonexceedance_probabilities"];
            let lower = number(q, "lower")?;
            let upper = number(q, "upper")?;
            ensure!(lower <= upper, "indoor quantiles are reversed");
            let low = entry_loss_db(material, frequency, angle, lower)?;
            let high = entry_loss_db(material, frequency, angle, upper)?;
            (
                Some(low),
                Some(high),
                json!([
                    {"nonexceedance_probability":lower,"entry_loss_db":low},
                    {"nonexceedance_probability":upper,"entry_loss_db":high}
                ]),
                json!(MODEL_PDF_SHA256),
                json!(material),
                json!(frequency),
                json!(angle),
            )
        }
        "stipulated_entry_loss" => {
            ensure!(
                p["parameter_version"] == "indoor-stipulated-loss-v1",
                "unqualified stipulated loss version"
            );
            let low = number(p, "loss_lower_db")?;
            let high = number(p, "loss_upper_db")?;
            ensure!(
                0.0 <= low && low <= high,
                "invalid stipulated entry-loss bounds"
            );
            (
                Some(low),
                Some(high),
                json!([]),
                Value::Null,
                Value::Null,
                Value::Null,
                Value::Null,
            )
        }
        "ordinal_susceptibility" | "not_estimable" => {
            ensure!(
                p.get("outdoor_power_dbm").is_none_or(Value::is_null),
                "ordinal outdoor evidence cannot supply numeric received power"
            );
            (
                None,
                None,
                json!([]),
                Value::Null,
                Value::Null,
                Value::Null,
                Value::Null,
            )
        }
        _ => anyhow::bail!("unsupported or unqualified indoor model"),
    };
    let mut result = json!({"scenario_id":definition["scenario_id"],"scenario_manifest_sha256":definition_sha256(definition)?,
        "model_kind":kind,"material_class":material,"frequency_ghz":frequency,"facade_elevation_angle_degrees":angle,
        "quantiles":quantiles,"attenuation_lower_db":low,"attenuation_upper_db":high,
        "model_reference_sha256":reference,"indoor_power_lower_dbm":null,"indoor_power_upper_dbm":null,
        "clinical_performance_asserted":false});
    if let Some(outdoor) = p.get("outdoor_power_dbm").filter(|v| !v.is_null()) {
        ensure!(
            kind == "stipulated_entry_loss"
                && definition["outdoor_evidence_kind"] == "quantitative_power"
                && p["outdoor_power_evidence"] == "authored_synthetic_arithmetic",
            "outdoor numeric power requires explicit synthetic quantitative evidence"
        );
        let outdoor = outdoor.as_f64().context("outdoor power is not numeric")?;
        result["indoor_power_lower_dbm"] = json!(indoor_power_dbm(
            outdoor,
            high.context("power needs loss")?
        )?);
        result["indoor_power_upper_dbm"] =
            json!(indoor_power_dbm(outdoor, low.context("power needs loss")?)?);
    }
    Ok(result)
}

/// Resolve only documented P2 bindings. The scientific policy remains immutable.
pub fn protocol_bound_definitions(protocol: &Value, parameters: &Value) -> Result<Value> {
    ensure!(
        protocol["schema_version"] == "track05-public-protocol-1"
            && protocol["protocol_id"] == parameters["protocol_id"],
        "indoor frozen protocol identity differs"
    );
    ensure!(
        protocol["hash_algorithm"] == HASH_ALGORITHM,
        "indoor protocol hash encoding differs"
    );
    let mut block = protocol["indoor_contracts_template"].clone();
    ensure!(block.is_object(), "indoor frozen scenario template missing");
    for scenario in block["scenarios"]
        .as_array_mut()
        .context("indoor frozen scenarios missing")?
    {
        let allocation = &mut scenario["definition"]["model_parameters"]["population_allocation"];
        if allocation["selection_receipt_sha256"] == "__P2_SELECTION_DOMAIN_SHA256__" {
            allocation["selection_receipt_sha256"] =
                parameters["p2_producer"]["selection_domain_sha256"].clone();
        }
        ensure!(
            allocation["selection_receipt_sha256"]
                == parameters["p2_producer"]["selection_domain_sha256"]
                && allocation["cohort_receipt_sha256"] == parameters["cohort_receipt"]["sha256"],
            "indoor allocation source-domain/cohort binding differs"
        );
        scenario["scenario_manifest_sha256"] = json!(definition_sha256(&scenario["definition"])?);
    }
    ensure!(
        block == parameters["indoor_contracts"],
        "indoor scenario definitions differ from frozen protocol after allowed bindings"
    );
    ensure!(
        array(&block, "validation_receipts")?.is_empty(),
        "indoor scenarios do not admit a calibration receipt"
    );
    ensure!(
        protocol["illustrative_endpoint_sensitivities"]
            == parameters["illustrative_endpoint_sensitivities"],
        "indoor endpoint alternatives changed after freeze"
    );
    Ok(block)
}

fn producer_artifact(
    directory: &Path,
    manifest: &Value,
    name: &str,
    expected: Option<&str>,
) -> Result<Value> {
    let records = array(&manifest["parameters"], "artifact_files")?;
    let record = records
        .iter()
        .find(|r| r["path"] == name)
        .with_context(|| format!("indoor producer lacks {name}"))?;
    let path = directory.join(name);
    let hash = sha256_file(&path)?;
    ensure!(
        record["sha256"] == hash && expected.is_none_or(|v| v == hash),
        "indoor producer artifact changed: {name}"
    );
    read_indoor_json(&path)
}

struct Producer {
    manifest: Value,
    domain: Value,
    admission: Value,
    terrain_cells: Value,
    directory: PathBuf,
}
fn p2_producer(ctx: &Context, p: &Parameters) -> Result<Producer> {
    let dependencies: Vec<_> = ctx
        .job
        .dependencies
        .iter()
        .filter(|d| d.sha256 == p.p2_producer.bundle_sha256)
        .collect();
    ensure!(
        dependencies.len() == 1,
        "exact direct indoor import dependency required"
    );
    let directory = dependencies[0]
        .path
        .parent()
        .context("indoor dependency has no directory")?
        .to_path_buf();
    let manifest_path = directory.join("manifest.json");
    ensure!(
        sha256_file(&manifest_path)? == p.p2_producer.manifest_sha256,
        "indoor import manifest changed"
    );
    let manifest = read_indoor_json(&manifest_path)?;
    ensure!(
        manifest["command"] == "dhe run indoor-import --offline"
            && manifest["network_mode"] == "offline",
        "indoor source dependency is not an actual offline import producer"
    );
    let domain = producer_artifact(
        &directory,
        &manifest,
        "selection-domain.json",
        Some(&p.p2_producer.selection_domain_sha256),
    )?;
    let admission = producer_artifact(
        &directory,
        &manifest,
        "admission.json",
        Some(&p.p2_producer.admission_sha256),
    )?;
    let terrain_cells = producer_artifact(&directory, &manifest, "terrain-cells.json", None)?;
    ensure!(
        domain["schema_version"] == "track05-selection-domain-1"
            && domain["canonical_crs"] == "EPSG:7844"
            && domain["native_crs"] == "EPSG:4326"
            && domain["method"] == "whole_geometry_envelope_intersects",
        "indoor source selection domain is not qualified"
    );
    ensure!(
        geometry_hash(&domain["geometry"])? == domain["geometry_sha256"],
        "indoor source domain geometry hash differs"
    );
    let sources = contracts::rows(&ctx.bundle, "source_release");
    ensure!(
        sources
            .iter()
            .any(|s| s["source_release_id"] == domain["source_release_id"]
                && s["sha256"] == domain["source_asset_sha256"]),
        "indoor selection domain source absent"
    );
    let buildings = contracts::rows(&ctx.bundle, "building");
    ensure!(
        buildings.iter().all(|b| b["run_id"] == manifest["run_id"]
            && b["source_release_id"] == domain["source_release_id"]),
        "indoor buildings differ from selected exact import"
    );
    let terrain = contracts::rows(&ctx.bundle, "terrain_tile");
    ensure!(
        terrain.len() == 1 && terrain[0]["run_id"] == manifest["run_id"],
        "indoor analysis requires the selected import's one bounded terrain tile"
    );
    Ok(Producer {
        manifest,
        domain,
        admission,
        terrain_cells,
        directory,
    })
}

/// Three-valued threshold bounds; unknown support is retained in the upper bound.
fn exposure_bounds(
    eligible: Option<f64>,
    supported: &[(f64, f64, f64)],
    threshold: Option<f64>,
) -> Result<(Option<f64>, Option<f64>)> {
    let (Some(eligible), Some(threshold)) = (eligible, threshold) else {
        return Ok((None, None));
    };
    ensure!(
        eligible.is_finite() && eligible >= 0.0 && threshold.is_finite(),
        "invalid indoor exposure support"
    );
    let mut evaluated = 0.0;
    let mut lower = 0.0;
    let mut upper = 0.0;
    for &(weight, lo, hi) in supported {
        ensure!(
            weight.is_finite() && weight >= 0.0 && lo.is_finite() && hi.is_finite() && lo <= hi,
            "invalid indoor exposure interval"
        );
        evaluated += weight;
        if lo >= threshold {
            lower += weight;
        }
        if hi >= threshold {
            upper += weight;
        }
    }
    ensure!(
        evaluated <= eligible || close(evaluated, eligible),
        "indoor exposure support exceeds population"
    );
    upper += (eligible - evaluated).max(0.0);
    Ok((Some(lower), Some(upper.min(eligible))))
}

fn verify_protocol(ctx: &Context, p: &Parameters, producer: &Producer) -> Result<(Value, Value)> {
    ensure!(
        ctx.job.assets.len() == 1,
        "indoor analysis admits only the explicit frozen protocol asset"
    );
    let asset = ctx.asset("protocol")?;
    ensure!(
        asset.receipt["sha256"] == p.protocol_sha256,
        "indoor protocol source hash differs"
    );
    let raw = fs::read_to_string(&asset.path)?;
    crate::indoor_contracts::check_integer_tokens(&raw)?;
    let protocol = contracts::parse_json(&raw)?;
    ensure!(
        protocol["protocol_id"] == p.protocol_id,
        "indoor protocol ID differs"
    );
    protocol_bound_definitions(&protocol, &ctx.job.parameters)?;
    ensure!(
        p.context_mode == "native_geography_context_only_no_downscaling",
        "unqualified indoor context mode"
    );
    ensure!(
        p.crosswalk_weight_basis == "area",
        "indoor allocation needs exact area-based crosswalks"
    );
    let support = &protocol["complete_population_support"];
    for (key, actual) in [
        ("target_population_concept", p.population_concept.as_str()),
        ("target_population_basis", p.population_basis.as_str()),
        ("population_reference_period", p.reference_period.as_str()),
        ("crosswalk_weight_basis", p.crosswalk_weight_basis.as_str()),
        (
            "crosswalk_reference_period",
            p.crosswalk_reference_period.as_str(),
        ),
    ] {
        ensure!(
            support[key] == actual,
            "indoor population protocol differs: {key}"
        );
    }
    ensure!(
        support["sha256"] == p.cohort_receipt.sha256,
        "indoor cohort receipt differs from frozen protocol"
    );
    let reference = ctx.resolve_parameter_file(&p.cohort_receipt)?;
    let cohort = read_indoor_json(&reference.path)?;
    ensure!(
        cohort["status"] == "passed",
        "indoor cohort admission is not passed"
    );
    fs::copy(
        &reference.path,
        ctx.output.join("indoor-cohort-receipt.json"),
    )?;
    ensure!(
        sha256_file(&ctx.output.join("indoor-cohort-receipt.json"))? == reference.sha256,
        "copied cohort receipt changed"
    );
    fs::copy(&asset.path, ctx.output.join("indoor-protocol.json"))?;
    ensure!(
        sha256_file(&ctx.output.join("indoor-protocol.json"))? == p.protocol_sha256,
        "copied protocol changed"
    );
    let population_dependency = text(&support["canonical_dependency"], "sha256")?;
    ensure!(
        ctx.job
            .dependencies
            .iter()
            .any(|d| d.sha256 == population_dependency),
        "indoor full-cohort population producer is not an exact direct dependency"
    );
    if let Some(selection) = support.get("native_selection_receipt") {
        let reference: FileRef = serde_json::from_value(selection.clone())?;
        let reference = ctx.resolve_parameter_file(&reference)?;
        let selection = read_indoor_json(&reference.path)?;
        ensure!(
            selection["all_native_mb_members"] == support["full_cohort_manifest"],
            "indoor cohort differs from original native geography selection"
        );
        fs::copy(
            &reference.path,
            ctx.output.join("indoor-native-selection.json"),
        )?;
    }
    let q = &protocol["qualified_source_expectations"];
    ensure!(
        q["building_original_sha256"] == producer.domain["source_asset_sha256"]
            && q["selection_rule"] == producer.domain["method"]
            && q["selection_bbox_xy"] == producer.domain["bbox_xy"]
            && q["selection_crs"] == producer.domain["native_crs"],
        "indoor P2 source or selection differs from frozen source expectations"
    );
    let terrain = &contracts::rows(&ctx.bundle, "terrain_tile")[0];
    ensure!(
        q["terrain_asset_sha256"] == terrain["asset_sha256"],
        "indoor terrain differs from frozen source expectations"
    );
    ensure!(
        q["expected_selected_source_records"] == producer.admission["counts"]["selected_records"],
        "indoor selected source count differs from frozen expectations"
    );
    let scopes = array(&p.indoor_contracts, "network_scopes")?;
    ensure!(
        scopes.len() == 1
            && scopes[0]["definition"]["scope_status"] == "not_assessed"
            && array(&scopes[0]["definition"], "members")?.is_empty(),
        "first indoor scenario model has no qualified named-network assessment"
    );
    for sensitivity in &p.illustrative_endpoint_sensitivities {
        ensure!(
            sensitivity["assessment_status"] == "not_estimable"
                && sensitivity["matched_sample_count"] == 0
                && sensitivity["clinical_universality_claim"] == false,
            "indoor endpoint sensitivity invents calibration"
        );
        ensure!(
            number(sensitivity, "minimum_upload_mbps")? > 0.0
                && number(sensitivity, "maximum_rtt_ms")? > 0.0,
            "invalid indoor endpoint sensitivity"
        );
    }
    let source_hashes: BTreeMap<_, _> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|s| {
            s["receipt_status"] == "verified_asset"
                && s["source_release_id"] != asset.receipt["source_release_id"]
        })
        .map(|s| {
            (
                s["source_release_id"].as_str().unwrap().to_owned(),
                s["sha256"].clone(),
            )
        })
        .collect();
    let mut ids = BTreeSet::new();
    for scenario in array(&p.indoor_contracts, "scenarios")? {
        let d = &scenario["definition"];
        ensure!(
            ids.insert(text(d, "scenario_id")?),
            "duplicate indoor scenario ID"
        );
        ensure!(
            scenario["scenario_manifest_sha256"] == definition_sha256(d)?,
            "indoor scenario hash differs"
        );
        let selected: BTreeMap<_, _> = array(d, "feature_source_hashes")?
            .iter()
            .map(|s| {
                Ok((
                    text(s, "source_release_id")?.to_owned(),
                    s["sha256"].clone(),
                ))
            })
            .collect::<Result<_>>()?;
        ensure!(
            selected == source_hashes,
            "indoor scenario source set differs from the complete admitted feature provenance"
        );
        let model = &d["model_parameters"];
        let allocation = &model["population_allocation"];
        ensure!(
            allocation["method"] == d["weight_method"]
                && [
                    "mb_uniform_area_to_footprint_union",
                    "mb_footprint_area_conditional"
                ]
                .contains(&text(d, "weight_method")?),
            "unqualified indoor allocation method"
        );
        ensure!(
            allocation["residential_assumption"]
                == "all_selected_footprints_assumed_residential_for_scenario"
                && allocation["height_weighting"] == "none"
                && allocation["overlap_policy"] == "native_union_preserve_all_source_ids"
                && allocation["incomplete_source_domain_policy"] == "retain_unallocated_population",
            "indoor allocation assumptions changed or unsupported"
        );
        ensure!(
            model["terrain_usage"] == "context_only"
                && model["building_height_usage"] == "source_context_only",
            "unqualified indoor terrain/height inference"
        );
        ensure!(
            model["numerical_tolerance"]
                == json!({"population_absolute_persons":1e-6,"population_relative":1e-8,"area_absolute_m2":1e-6,"area_relative":1e-8,"minimum_positive_area_drop_m2":0}),
            "indoor numerical tolerance differs from the qualified policy"
        );
        if d["model_kind"] == "stipulated_entry_loss" {
            ensure!(
                contracts::rows(&ctx.bundle, "source_release")
                    .iter()
                    .filter(|s| s["receipt_status"] == "verified_asset")
                    .all(|s| s["access_status"] == "synthetic"),
                "stipulated RF arithmetic is qualified only for wholly synthetic sources"
            );
        }
        if !model["exposure_predicate"].is_null() {
            ensure!(
                model["exposure_predicate"]["metric"] == "entry_loss_db"
                    && model["exposure_predicate"]["comparison"] == ">="
                    && d["exposure_definition"].is_string(),
                "indoor exposure predicate is not a declared entry-loss scenario"
            );
            number(&model["exposure_predicate"], "threshold")?;
        } else {
            ensure!(
                d["exposure_definition"].is_null(),
                "indoor exposure description lacks a predicate"
            );
        }
        model_evaluation(d)?;
    }
    ensure!(!ids.is_empty(), "indoor scenario list empty");
    Ok((protocol, cohort))
}

fn exact_population<'a>(
    bundle: &'a Value,
    key: &AreaKey,
    concept: &str,
    period: &str,
) -> Result<&'a Value> {
    let rows: Vec<_> = contracts::rows(bundle, "population")
        .iter()
        .filter(|r| {
            key.matches(r) && r["population_concept"] == concept && r["reference_period"] == period
        })
        .collect();
    ensure!(
        rows.len() == 1,
        "indoor population support is missing or ambiguous for {}",
        key.area_code
    );
    Ok(rows[0])
}

/// Establish exact native cells and immutable full-population membership before geometry.
fn population_cells(
    ctx: &Context,
    p: &Parameters,
    protocol: &Value,
    cohort: &Value,
) -> Result<(Vec<Value>, Vec<Value>, Value)> {
    let support = &protocol["complete_population_support"];
    let membership = support["full_cohort_manifest"]
        .as_object()
        .context("indoor frozen full cohort missing")?;
    let targets: BTreeSet<_> = p.target_areas.iter().cloned().collect();
    ensure!(
        targets.len() == p.target_areas.len() && !targets.is_empty(),
        "indoor target areas empty or duplicated"
    );
    ensure!(
        targets
            .iter()
            .all(|t| t.area_type == "SA1" && support["geography_version"] == t.geography_version),
        "indoor target geography differs from frozen native support"
    );
    ensure!(
        membership.keys().cloned().collect::<BTreeSet<_>>()
            == targets.iter().map(|t| t.area_code.clone()).collect(),
        "indoor targets differ from frozen complete cohort"
    );
    let native_concept = text(support, "native_population_concept")?;
    let native_basis = text(support, "native_population_basis")?;
    ensure!(
        ["source_count", "population_estimate"].contains(&native_basis)
            && ["source_count", "population_estimate"].contains(&p.population_basis.as_str()),
        "indoor population basis unsupported"
    );
    let mut native = BTreeMap::<AreaKey, Value>::new();
    let mut cells = Vec::new();
    let mut geometry = BTreeMap::<(String, String), Value>::new();
    let mut target_population = Vec::new();
    let all_crosswalks = contracts::rows(&ctx.bundle, "area_crosswalk");
    for target in &targets {
        let members = membership[&target.area_code]
            .as_array()
            .context("indoor target member list missing")?;
        let member_codes: BTreeSet<_> = members
            .iter()
            .map(|m| {
                m.as_str()
                    .context("indoor native MB identifier must remain text")
            })
            .collect::<Result<_>>()?;
        ensure!(
            member_codes.len() == members.len() && !members.is_empty(),
            "indoor native cohort duplicate or empty"
        );
        let target_area = contracts::rows(&ctx.bundle, "area")
            .iter()
            .find(|a| target.matches(a))
            .context("indoor target canonical geometry absent")?;
        ensure!(
            target_area["is_spatial"] == true,
            "indoor target is nonspatial"
        );
        geometry.insert(
            ("target".into(), target.key()?),
            json!({"role":"target","area_key":target.key()?,"geometry":target_area["geometry"]}),
        );
        let population = exact_population(
            &ctx.bundle,
            target,
            &p.population_concept,
            &p.reference_period,
        )?;
        target_population.push(population.clone());
        let selected: Vec<_> = all_crosswalks
            .iter()
            .filter(|w| {
                w["target_area_type"] == target.area_type
                    && w["target_area_code"] == target.area_code
                    && w["target_geography_version"] == target.geography_version
                    && w["weight_basis"] == p.crosswalk_weight_basis
                    && w["reference_period"] == p.crosswalk_reference_period
            })
            .collect();
        let selected_codes: BTreeSet<_> = selected
            .iter()
            .map(|w| w["source_area_code"].as_str().unwrap_or(""))
            .collect();
        ensure!(
            selected_codes == member_codes && selected.len() == members.len(),
            "indoor native membership omits or adds source cells, including zero populations"
        );
        let mut total = 0.0;
        let mut missing = 0_u64;
        for w in selected {
            let key = AreaKey::side(w, "source")?;
            ensure!(
                key.area_type == "MB" && key.geography_version == target.geography_version,
                "indoor native source key or vintage differs"
            );
            let source_area = contracts::rows(&ctx.bundle, "area")
                .iter()
                .find(|a| key.matches(a))
                .context("indoor native canonical geometry absent")?;
            ensure!(
                source_area["is_spatial"] == true,
                "indoor source is nonspatial"
            );
            geometry.insert(
                ("native".into(), key.key()?),
                json!({"role":"native","area_key":key.key()?,"geometry":source_area["geometry"]}),
            );
            let source_population =
                exact_population(&ctx.bundle, &key, native_concept, &p.reference_period)?;
            native.insert(key.clone(), source_population.clone());
            let weight = number(w, "weight")?;
            ensure!(
                weight > 0.0 && weight <= 1.0,
                "indoor crosswalk weight outside positive bounded support"
            );
            let known = source_population[native_basis].as_f64();
            let source_status = text(source_population, &format!("{native_basis}_status"))?;
            ensure!(
                known.is_some() == ["observed", "estimated"].contains(&source_status),
                "indoor native population value/status differs"
            );
            let cell_population = known.map(|v| v * weight);
            if let Some(v) = cell_population {
                ensure!(
                    v.is_finite() && v >= 0.0,
                    "indoor allocated population invalid"
                );
                total += v;
            } else {
                missing += 1;
            }
            let identity = json!({"native_area":key,"target_area":target,"population_concept":native_concept,"reference_period":p.reference_period,"population_basis":native_basis,"crosswalk_weight_basis":p.crosswalk_weight_basis,"crosswalk_reference_period":p.crosswalk_reference_period});
            let cell_id = format!("indoor-cell:{}", definition_sha256(&identity)?);
            cells.push(json!({"cell_id":cell_id,"native_area":key,"target_area":target,
                "population_concept":native_concept,"reference_period":p.reference_period,"population_basis":native_basis,
                "native_population_persons":known,"native_population_status":source_status,
                "crosswalk_weight":weight,"crosswalk_weight_basis":p.crosswalk_weight_basis,"crosswalk_reference_period":p.crosswalk_reference_period,
                "crosswalk_uncovered_weight":w["uncovered_weight"],"cell_population_persons":cell_population,
                "cell_population_status":if cell_population.is_some(){"estimated"}else{source_status},
                "source_geometry_hashes":{"native_area":geometry_hash(&source_area["geometry"])? ,"target_area":geometry_hash(&target_area["geometry"])?}}));
        }
        let declared = population[&p.population_basis].as_f64();
        if missing == 0 {
            ensure!(
                declared.is_some_and(|v| close(v, total)),
                "indoor target denominator differs from full native crosswalk support"
            );
        } else {
            ensure!(
                declared.is_none(),
                "indoor unknown native population became a known target denominator"
            );
        }
    }
    ensure!(
        native.len() as u64
            == support["native_mb_count"]
                .as_u64()
                .context("indoor native cohort count absent")?,
        "indoor native cohort count differs"
    );
    let recorded = array(cohort, "native_population_rows")?;
    ensure!(
        recorded.len() == native.len() && native.values().all(|r| recorded.contains(r)),
        "indoor native population rows differ from qualified cohort receipt"
    );
    let recorded_targets = array(cohort, "sa1_population_rows")?;
    ensure!(
        recorded_targets.len() == targets.len()
            && target_population
                .iter()
                .all(|r| recorded_targets.contains(r)),
        "indoor target population rows differ from qualified cohort receipt"
    );
    let mut known_mass = 0.0;
    let mut uncovered = 0.0;
    let mut missing_count = 0_u64;
    let mut zero_count = 0_u64;
    for (key, population) in &native {
        let selected: Vec<_> = cells
            .iter()
            .filter(|c| c["native_area"] == json!(key))
            .collect();
        let weights: f64 = selected
            .iter()
            .map(|c| c["crosswalk_weight"].as_f64().unwrap())
            .sum();
        ensure!(
            weights <= 1.0 || close(weights, 1.0),
            "indoor native population allocated more than once"
        );
        for cell in &selected {
            ensure!(
                close(
                    cell["crosswalk_uncovered_weight"]
                        .as_f64()
                        .context("indoor uncovered crosswalk support missing")?,
                    (1.0 - weights).max(0.0)
                ),
                "indoor selected cohort hides crosswalk destinations or uncovered mass"
            );
        }
        if let Some(n) = population[native_basis].as_f64() {
            known_mass += n;
            uncovered += n * (1.0 - weights).max(0.0);
            if n == 0.0 {
                zero_count += 1;
            }
        } else {
            missing_count += 1;
        }
    }
    ensure!(
        zero_count
            == support["observed_zero_mb_count"]
                .as_u64()
                .context("indoor zero-population cohort count missing")?,
        "indoor observed-zero cohort support changed"
    );
    if let Some(expected) = support["native_population_total_persons"].as_f64() {
        ensure!(
            missing_count == 0 && close(known_mass, expected),
            "indoor native total differs from frozen cohort"
        );
    } else {
        ensure!(
            missing_count > 0,
            "indoor known native cohort has an unexplained missing total"
        );
    }
    cells.sort_by_key(|c| c["cell_id"].as_str().unwrap().to_owned());
    let mass = json!({"source_population":if missing_count==0{Some(known_mass)}else{None},"allocated_target_population":if missing_count==0{Some(known_mass-uncovered)}else{None},"crosswalk_uncovered_population":if missing_count==0{Some(uncovered)}else{None},"known_partial_source_population":known_mass,"missing_native_population_count":missing_count,"complete_native_mb_count":native.len(),"observed_zero_mb_count":zero_count});
    Ok((cells, geometry.into_values().collect(), mass))
}

fn native_geometry(
    ctx: &Context,
    producer: &Producer,
    cells: &mut [Value],
    geometries: &[Value],
) -> Result<()> {
    ensure!(
        cells.len() <= 10_000 && contracts::rows(&ctx.bundle, "building").len() <= 100_000,
        "indoor native scenario support exceeds bounded qualification"
    );
    let geometry_path = ctx.output.join("indoor-native-geometries.json");
    save(
        &ctx.output,
        "indoor-native-geometries.json",
        &json!(geometries),
    )?;
    let cell_input:Vec<_>=cells.iter().map(|c|Ok(json!({"cell_id":c["cell_id"],"native_key":serde_json::to_string(&c["native_area"])?,"target_key":serde_json::to_string(&c["target_area"])?}))).collect::<Result<_>>()?;
    let cell_path = ctx.output.join("indoor-native-cell-keys.json");
    save(
        &ctx.output,
        "indoor-native-cell-keys.json",
        &json!(cell_input),
    )?;
    let buildings:Vec<_>=contracts::rows(&ctx.bundle,"building").iter().map(|b|json!({"building_key":json!({"source_release_id":b["source_release_id"],"source_building_id":b["source_building_id"]}).to_string(),"geometry":b["geometry"]})).collect();
    let building_path = ctx.output.join("indoor-native-buildings.json");
    save(
        &ctx.output,
        "indoor-native-buildings.json",
        &json!(buildings),
    )?;
    ctx.execute(&format!("CREATE TABLE p3_geometries AS SELECT role,area_key,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy := true) AS g FROM read_json({},columns={{role:'VARCHAR',area_key:'VARCHAR',geometry:'VARCHAR'}});
        CREATE TABLE p3_cell_keys AS SELECT * FROM read_json({},columns={{cell_id:'VARCHAR',native_key:'VARCHAR',target_key:'VARCHAR'}});
        CREATE TABLE p3_cells AS SELECT c.cell_id,n.area_key AS native_key,t.area_key AS target_key,ST_Area(n.g) AS native_area_m2,ST_Intersection(n.g,t.g) AS g FROM p3_cell_keys c JOIN p3_geometries n ON n.role='native' AND n.area_key=c.native_key JOIN p3_geometries t ON t.role='target' AND t.area_key=c.target_key;
        CREATE TABLE p3_buildings AS SELECT building_key,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy := true) AS g FROM read_json({},columns={{building_key:'VARCHAR',geometry:'VARCHAR'}});
        CREATE TABLE p3_domain AS SELECT ST_Transform(ST_GeomFromHEXWKB({}),'EPSG:7844','EPSG:9473',always_xy := true) AS g;
        CREATE TABLE p3_clips AS SELECT c.cell_id,b.building_key,ST_Intersection(c.g,b.g) AS g FROM p3_cells c JOIN p3_buildings b ON ST_Intersects_Extent(c.g,b.g);
        DELETE FROM p3_clips WHERE ST_Area(g)<=0;
        CREATE TABLE p3_unions AS SELECT cell_id,ST_Union_Agg(g) AS g,sum(ST_Area(g)) AS raw_area FROM p3_clips GROUP BY cell_id;
        CREATE TABLE p3_units AS SELECT cell_id,part.geom AS g FROM p3_unions,UNNEST(ST_Dump(g)) t(part) WHERE ST_Area(part.geom)>0;",
        sql_literal(&geometry_path.to_string_lossy()),sql_literal(&cell_path.to_string_lossy()),sql_literal(&building_path.to_string_lossy()),sql_literal(producer.domain["geometry"].as_str().context("domain WKB missing")?)))?;
    for path in [geometry_path, cell_path, building_path] {
        fs::remove_file(path)?;
    }
    let invalid=ctx.query("SELECT count(*) AS n FROM (SELECT g FROM p3_geometries UNION ALL SELECT g FROM p3_cells UNION ALL SELECT g FROM p3_domain) WHERE NOT ST_IsValid(g) OR ST_IsEmpty(g) OR NOT isfinite(ST_Area(g)) OR ST_Area(g)<=0;")?;
    ensure!(
        invalid[0]["n"] == 0,
        "indoor native cells contain invalid or nonpositive support"
    );
    let overlaps=ctx.query("SELECT role,sum(ST_Area(g))-ST_Area(ST_Union_Agg(g)) AS overlap,sum(ST_Area(g)) AS total FROM p3_geometries GROUP BY role;")?;
    for row in overlaps {
        ensure!(
            number(&row, "overlap")? <= 1e-6_f64.max(number(&row, "total")? * 1e-8),
            "indoor native or target polygons overlap; gaps cannot cancel overlap"
        );
    }
    let target_support=ctx.query("SELECT t.area_key,ST_Area(t.g) AS target_area,ST_Area(ST_Difference(t.g,ST_Union_Agg(c.g))) AS uncovered FROM p3_geometries t JOIN p3_cells c ON c.target_key=t.area_key WHERE t.role='target' GROUP BY t.area_key,t.g;")?;
    for row in target_support {
        ensure!(
            number(&row, "uncovered")? <= 1e-6_f64.max(number(&row, "target_area")? * 1e-8),
            "indoor native cohort omits positive target geometry"
        );
    }
    let native=ctx.query("SELECT c.cell_id,hex(ST_AsWKB(c.g)) AS cell_geometry,ST_Area(c.g) AS cell_area_m2,c.native_area_m2,coalesce(u.raw_area,0.0) AS raw_footprint_intersection_area_sum_m2,coalesce(ST_Area(u.g),0.0) AS footprint_union_area_m2,ST_Area(ST_Intersection(c.g,d.g)) AS source_domain_intersection_area_m2,ST_Area(ST_Difference(c.g,d.g)) AS source_domain_uncovered_area_m2 FROM p3_cells c CROSS JOIN p3_domain d LEFT JOIN p3_unions u USING(cell_id) ORDER BY c.cell_id;")?;
    ensure!(
        native.len() == cells.len(),
        "indoor native cell query changed membership"
    );
    let components=ctx.query("SELECT cell_id,hex(ST_AsWKB(g)) AS geometry,ST_Area(g) AS area_m2 FROM p3_units ORDER BY cell_id,geometry;")?;
    let component_members=ctx.query("SELECT u.cell_id,hex(ST_AsWKB(u.g)) AS geometry,c.building_key FROM p3_units u JOIN p3_clips c ON u.cell_id=c.cell_id AND ST_Intersects_Extent(u.g,c.g) WHERE ST_Area(ST_Intersection(u.g,c.g))>0 ORDER BY u.cell_id,geometry,building_key;")?;
    let building_hashes:BTreeMap<_,_>=contracts::rows(&ctx.bundle,"building").iter().map(|b|Ok((json!({"source_release_id":b["source_release_id"],"source_building_id":b["source_building_id"]}).to_string(),geometry_hash(&b["geometry"])?))).collect::<Result<_>>()?;
    for cell in cells {
        let result = native
            .iter()
            .find(|r| r["cell_id"] == cell["cell_id"])
            .context("indoor native cell vanished")?;
        let cell_area = number(result, "cell_area_m2")?;
        let union_area = number(result, "footprint_union_area_m2")?;
        ensure!(
            (number(cell, "crosswalk_weight")? * number(result, "native_area_m2")? - cell_area)
                .abs()
                <= 1e-6_f64.max(number(result, "native_area_m2")? * 1e-8),
            "indoor crosswalk weight differs from exact native geometry"
        );
        ensure!(
            union_area >= 0.0 && (union_area <= cell_area || close(union_area, cell_area)),
            "indoor union exceeds native cell"
        );
        let mut unit_values = Vec::new();
        let mut all_keys = BTreeSet::new();
        for unit in components
            .iter()
            .filter(|u| u["cell_id"] == cell["cell_id"])
        {
            let keys: Vec<_> = component_members
                .iter()
                .filter(|m| m["cell_id"] == cell["cell_id"] && m["geometry"] == unit["geometry"])
                .map(|m| text(m, "building_key").map(str::to_owned))
                .collect::<Result<_>>()?;
            ensure!(
                !keys.is_empty(),
                "indoor native union unit has no source membership"
            );
            all_keys.extend(keys.iter().cloned());
            let sources: Vec<_> = keys
                .iter()
                .map(|k| contracts::parse_json(k))
                .collect::<Result<_>>()?;
            let hash = geometry_hash(&unit["geometry"])?;
            unit_values.push(json!({"unit_id":format!("{}:{}",text(cell,"cell_id")?,hash),"area_m2":unit["area_m2"],"geometry":unit["geometry"],"geometry_crs":"EPSG:9473","geometry_sha256":hash,"source_building_keys":sources}));
        }
        let unit_area: f64 = unit_values
            .iter()
            .map(|u| u["area_m2"].as_f64().unwrap())
            .sum();
        ensure!(
            close(unit_area, union_area),
            "indoor union-component area does not conserve support"
        );
        let members: Vec<_> = all_keys
            .iter()
            .map(|key| {
                let mut value = contracts::parse_json(key)?;
                value["geometry_sha256"] = json!(
                    building_hashes
                        .get(key)
                        .context("indoor original building hash absent")?
                );
                Ok(value)
            })
            .collect::<Result<_>>()?;
        for field in [
            "cell_geometry",
            "cell_area_m2",
            "native_area_m2",
            "raw_footprint_intersection_area_sum_m2",
            "footprint_union_area_m2",
            "source_domain_intersection_area_m2",
            "source_domain_uncovered_area_m2",
        ] {
            cell[field] = result[field].clone();
        }
        cell["cell_geometry_crs"] = json!("EPSG:9473");
        cell["cell_geometry_sha256"] = json!(geometry_hash(&cell["cell_geometry"])?);
        cell["source_domain_complete"] = json!(
            producer.domain["source_complete_for_declared_selection"] == true
                && number(result, "source_domain_uncovered_area_m2")?
                    <= 1e-6_f64.max(cell_area * 1e-8)
        );
        cell["no_footprints"] = json!(union_area == 0.0);
        cell["source_geometry_hashes"]["selection_domain"] =
            producer.domain["geometry_sha256"].clone();
        cell["source_geometry_hashes"]["building_keys_and_geometry_hashes"] = json!(members);
        cell["union_component_units"] = json!(unit_values);
    }
    Ok(())
}

fn allocation_fraction(
    method: &str,
    cell_area: f64,
    union_area: f64,
    complete: bool,
) -> Result<f64> {
    ensure!(
        cell_area.is_finite()
            && cell_area > 0.0
            && union_area.is_finite()
            && union_area >= 0.0
            && (union_area <= cell_area || close(union_area, cell_area)),
        "invalid indoor allocation geometry support"
    );
    Ok(match method {
        "mb_uniform_area_to_footprint_union" => (union_area / cell_area).min(1.0),
        "mb_footprint_area_conditional" => {
            if complete && union_area > 0.0 {
                1.0
            } else {
                0.0
            }
        }
        _ => anyhow::bail!("unsupported indoor allocation method"),
    })
}

fn allocate_cells(cells: &mut [Value], block: &Value, models: &[Value]) -> Result<()> {
    for cell in cells {
        let mut scenarios = Vec::new();
        for scenario in array(block, "scenarios")? {
            let d = &scenario["definition"];
            let model = models
                .iter()
                .find(|m| m["scenario_id"] == d["scenario_id"])
                .context("indoor model evaluation absent")?;
            let population = cell["cell_population_persons"].as_f64();
            let status = text(cell, "cell_population_status")?;
            let union = number(cell, "footprint_union_area_m2")?;
            let method = text(d, "weight_method")?;
            let fraction = if model["attenuation_lower_db"].is_number() {
                allocation_fraction(
                    method,
                    number(cell, "cell_area_m2")?,
                    union,
                    cell["source_domain_complete"] == true,
                )?
            } else {
                0.0
            };
            let evaluated = population.map(|p| p * fraction);
            let unevaluated = population.zip(evaluated).map(|(p, e)| (p - e).max(0.0));
            let mut units = Vec::new();
            for unit in array(cell, "union_component_units")? {
                let weight = evaluated.map(|e| e * unit["area_m2"].as_f64().unwrap() / union);
                units.push(json!({"unit_id":unit["unit_id"],"weight_persons":weight,"weight_persons_status":if weight.is_some(){"estimated"}else{status}}));
            }
            if let Some(e) = evaluated {
                let sum: f64 = units
                    .iter()
                    .map(|u| u["weight_persons"].as_f64().unwrap())
                    .sum();
                ensure!(
                    close(sum, e),
                    "indoor component weights do not conserve evaluated mass"
                );
            }
            let mut reasons = vec!["conditional_all_selected_footprints_residential_assumption"];
            if cell["source_domain_complete"] != true {
                reasons.push("partial_or_unqualified_building_selection_domain");
            }
            if cell["no_footprints"] == true {
                reasons.push("no_admitted_footprints_is_not_zero_population");
            }
            if population.is_none() {
                reasons.push("native_population_unknown_or_suppressed");
            }
            if population == Some(0.0) {
                reasons.push("observed_zero_population_preserved");
            }
            if model["attenuation_lower_db"].is_null() {
                reasons.push("quantitative_attenuation_not_estimable");
            }
            scenarios.push(json!({"scenario_id":d["scenario_id"],"scenario_manifest_sha256":scenario["scenario_manifest_sha256"],"weight_method":method,
                "eligible_population_persons":population,"eligible_population_persons_status":if population.is_some(){"estimated"}else{status},
                "evaluated_population_persons":evaluated,"evaluated_population_persons_status":if evaluated.is_some(){"estimated"}else{status},
                "unevaluated_population_persons":unevaluated,"unevaluated_population_persons_status":if unevaluated.is_some(){"estimated"}else{status},
                "partial_known_population":population.unwrap_or(0.0),"missing_population_cell_count":if population.is_some(){0}else{1},"unit_weights":units,"reasons":reasons}));
        }
        cell["scenario_allocations"] = json!(scenarios);
    }
    Ok(())
}

fn results(
    ctx: &Context,
    p: &Parameters,
    cells: &[Value],
    models: &[Value],
) -> Result<(Vec<Value>, Vec<Value>)> {
    let mut rows = Vec::new();
    let mut summaries = Vec::new();
    for scenario in array(&p.indoor_contracts, "scenarios")? {
        let d = &scenario["definition"];
        let model = models
            .iter()
            .find(|m| m["scenario_id"] == d["scenario_id"])
            .context("indoor model result absent")?;
        for target in &p.target_areas {
            let population = exact_population(
                &ctx.bundle,
                target,
                &p.population_concept,
                &p.reference_period,
            )?;
            let eligible = population[&p.population_basis].as_f64();
            let unavailable = text(population, &format!("{}_status", p.population_basis))?;
            let selected: Vec<_> = cells
                .iter()
                .filter(|c| c["target_area"] == json!(target))
                .collect();
            let mut sum = 0.0;
            let mut evaluated = 0.0;
            let mut missing = 0;
            for cell in &selected {
                let allocation = array(cell, "scenario_allocations")?
                    .iter()
                    .find(|a| a["scenario_id"] == d["scenario_id"])
                    .context("indoor cell scenario absent")?;
                if let Some(n) = allocation["eligible_population_persons"].as_f64() {
                    sum += n;
                    evaluated += number(allocation, "evaluated_population_persons")?;
                } else {
                    missing += 1;
                }
            }
            let evaluated = if missing == 0 { Some(evaluated) } else { None };
            let unevaluated = eligible.zip(evaluated).map(|(p, e)| (p - e).max(0.0));
            if let Some(total) = eligible {
                ensure!(
                    missing == 0 && close(sum, total) && evaluated.unwrap() <= total + 1e-6,
                    "indoor target mass does not conserve native support"
                );
            } else {
                ensure!(
                    missing > 0,
                    "indoor target denominator missing with fully known native support"
                );
            }
            let summary = json!({"target_area":target,"scenario_id":d["scenario_id"],"scenario_manifest_sha256":scenario["scenario_manifest_sha256"],
                "eligible_population_persons":eligible,"evaluated_population_persons":evaluated,"unevaluated_population_persons":unevaluated,
                "partial_known_population":sum,"missing_population_cell_count":missing,
                "zero_population_cell_count":selected.iter().filter(|c|c["native_population_persons"].as_f64()==Some(0.0)).count(),
                "source_domain_incomplete_cell_count":selected.iter().filter(|c|c["source_domain_complete"]!=true).count(),
                "no_footprint_cell_count":selected.iter().filter(|c|c["no_footprints"]==true).count(),
                "population_concept":p.population_concept,"reference_period":p.reference_period,"population_basis":p.population_basis,
                "eligible_population_persons_status":if eligible.is_some(){"estimated"}else{unavailable},
                "evaluated_population_persons_status":if evaluated.is_some(){"estimated"}else{unavailable},
                "unevaluated_population_persons_status":if unevaluated.is_some(){"estimated"}else{unavailable}});
            let mut row = ctx.row("indoor_viability", None)?;
            row.extend(serde_json::to_value(target)?.as_object().unwrap().clone());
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
                "feature_source_hashes",
            ] {
                row.insert(field.into(), d[field].clone());
            }
            let estimable = model["attenuation_lower_db"].is_number();
            row.extend(json!({"period_type":p.period_type,"date_precision":p.date_precision,
                "population_concept":p.population_concept,"reference_period":p.reference_period,"population_basis":p.population_basis,
                "assessment_status":if estimable{"scenario_only"}else{"not_estimable"},"evidence_class":if estimable{"scenario"}else{"insufficient_evidence"},
                "scenario_manifest_sha256":scenario["scenario_manifest_sha256"],"validation_receipt_uri":null,"validation_receipt_sha256":null,
                "susceptibility_class":null,"susceptibility_status":"not_applicable",
                "uncertainty_type":if estimable{"scenario_bounds"}else{"none"},"limitations":LIMITATIONS}).as_object().unwrap().clone());
            put(
                &mut row,
                "eligible_population_persons",
                eligible,
                unavailable,
            );
            put(
                &mut row,
                "evaluated_population_persons",
                evaluated,
                unavailable,
            );
            put(
                &mut row,
                "unevaluated_population_persons",
                unevaluated,
                unavailable,
            );
            put(
                &mut row,
                "attenuation_lower_db",
                model["attenuation_lower_db"].as_f64(),
                "unknown",
            );
            put(
                &mut row,
                "attenuation_upper_db",
                model["attenuation_upper_db"].as_f64(),
                "unknown",
            );
            for key in [
                "calibrated_score",
                "score_lower",
                "score_upper",
                "interval_level",
            ] {
                put(&mut row, key, None, "not_applicable");
            }
            let threshold = d["model_parameters"]["exposure_predicate"]["threshold"].as_f64();
            let support = match (
                evaluated,
                model["attenuation_lower_db"].as_f64(),
                model["attenuation_upper_db"].as_f64(),
            ) {
                (Some(e), Some(l), Some(h)) => vec![(e, l, h)],
                _ => vec![],
            };
            let (lo, hi) = exposure_bounds(eligible, &support, threshold)?;
            put(
                &mut row,
                "exposed_population_lower_persons",
                lo,
                if threshold.is_some() {
                    unavailable
                } else {
                    "not_applicable"
                },
            );
            put(
                &mut row,
                "exposed_population_upper_persons",
                hi,
                if threshold.is_some() {
                    unavailable
                } else {
                    "not_applicable"
                },
            );
            rows.push(Value::Object(row));
            summaries.push(summary);
        }
    }
    rows.sort_by_key(|r| {
        format!(
            "{}|{}|{}|{}",
            r["scenario_id"], r["area_type"], r["area_code"], r["geography_version"]
        )
    });
    summaries.sort_by_key(|r| format!("{}|{}", r["scenario_id"], r["target_area"]));
    Ok((rows, summaries))
}

fn native_context(
    ctx: &Context,
    p: &Parameters,
    protocol: &Value,
    producer: &Producer,
) -> Result<Value> {
    let sources: BTreeMap<_, _> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .map(|s| (s["source_release_id"].as_str().unwrap(), s))
        .collect();
    let mut health = BTreeMap::new();
    if let Some(dependencies) = protocol["native_context_dependencies"].as_array() {
        for dependency in dependencies {
            ensure!(
                ctx.job
                    .dependencies
                    .iter()
                    .any(|d| d.sha256 == dependency["sha256"]),
                "indoor native context is not an exact direct dependency"
            );
            let selection = &dependency["selection"];
            for row in contracts::rows(&ctx.bundle, "covariate")
                .iter()
                .filter(|r| {
                    r["area_type"] == selection["area_type"]
                        && r["geography_version"] == selection["geography_version"]
                        && selection["area_codes"]
                            .as_array()
                            .is_some_and(|a| a.contains(&r["area_code"]))
                })
            {
                let mut value = row.clone();
                value.as_object_mut().unwrap().remove("run_id");
                value["native_area"] = json!(AreaKey::from_row(row)?);
                value["source_sha256"] = sources
                    .get(text(row, "source_release_id")?)
                    .context("indoor covariate source absent")?["sha256"]
                    .clone();
                health.insert(serde_json::to_string(&value)?, value);
            }
        }
    }
    let mut mmm = Vec::new();
    for row in contracts::rows(&ctx.bundle, "classification")
        .iter()
        .filter(|r| r["classification_id"] == "MMM" && p.target_areas.iter().any(|t| t.matches(r)))
    {
        let mut value = row.clone();
        value.as_object_mut().unwrap().remove("run_id");
        value["native_area"] = json!(AreaKey::from_row(row)?);
        value["source_sha256"] = sources
            .get(text(row, "source_release_id")?)
            .context("indoor classification source absent")?["sha256"]
            .clone();
        mmm.push(value);
    }
    mmm.sort_by_key(Value::to_string);
    let terrain=contracts::rows(&ctx.bundle,"terrain_tile").iter().map(|row|{
        let mut value=row.clone();
        value.as_object_mut().unwrap().remove("run_id");
        value.as_object_mut().unwrap().remove("geometry");
        value["usage"]=json!("context_only");
        value["native_capture_status"]=json!(if row["acquired_from"].is_null(){"unknown"}else{"source_documented"});
        value["native_vertical_crs_status"]=row["vertical_crs_status"].clone();
        value["native_mask_qualification"]=json!({"import_run_id":producer.manifest["run_id"],"manifest_sha256":p.p2_producer.manifest_sha256,
            "artifact":"terrain-cells.json","artifact_sha256":sha256_file(&producer.directory.join("terrain-cells.json"))?});
        value["height_unit_evidence_basis"]=json!(if row["height_unit"].is_null(){"native_tag_absent; product_lineage_is_separate_context"}else{"native_tag_or_explicit_source_metadata_as_recorded"});
        value["native_grid_metadata"]=json!({"summary":producer.terrain_cells["summary"],"geotransform":producer.terrain_cells["geotransform"],"native_mask":producer.terrain_cells["native_mask"],"native_nodata":producer.terrain_cells["native_nodata"],"usage":"context_only"});
        Ok(value)
    }).collect::<Result<Vec<_>>>()?;
    Ok(
        json!({"health_and_seifa":health.into_values().collect::<Vec<_>>(),"mmm":mmm,"terrain":terrain,
        "health_rates_downscaled":false,"empirical_rural_holdout_validated":false,
        "limitations":protocol.get("native_context_limits").cloned().unwrap_or(json!(["Native source support only; no downscaling or individual inference."]))}),
    )
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.operation == "indoor-scenarios",
        "indoor analysis operation mismatch"
    );
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    let producer = p2_producer(ctx, &p)?;
    let (protocol, cohort) = verify_protocol(ctx, &p, &producer)?;
    let models: Vec<_> = array(&p.indoor_contracts, "scenarios")?
        .iter()
        .map(|s| model_evaluation(&s["definition"]))
        .collect::<Result<_>>()?;
    let (mut cells, geometries, mass) = population_cells(ctx, &p, &protocol, &cohort)?;
    native_geometry(ctx, &producer, &mut cells, &geometries)?;
    allocate_cells(&mut cells, &p.indoor_contracts, &models)?;
    let (rows, summaries) = results(ctx, &p, &cells, &models)?;
    let context = native_context(ctx, &p, &protocol, &producer)?;
    let mut dependencies: Vec<_> = ctx
        .job
        .dependencies
        .iter()
        .map(|d| d.sha256.clone())
        .collect();
    dependencies.sort();
    let mut source_hashes: Vec<_> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|s| s["receipt_status"] == "verified_asset")
        .map(|s| json!({"source_release_id":s["source_release_id"],"sha256":s["sha256"]}))
        .collect();
    source_hashes.sort_by_key(|s| s["source_release_id"].as_str().unwrap().to_owned());
    let canonical_rows: Vec<_> = rows
        .iter()
        .map(|r| {
            let mut v = r.clone();
            v.as_object_mut().unwrap().remove("run_id");
            v
        })
        .collect();
    let projection = json!({"schema_version":"track05-scientific-projection-1","protocol_sha256":p.protocol_sha256,
        "resolved_scenario_definitions":p.indoor_contracts,"canonical_result_rows":canonical_rows,
        "allocation_summaries":summaries,"native_context":context,"source_hashes":source_hashes});
    let audit = json!({"schema_version":"track05-allocation-audit-1","run_id":ctx.run_id,"protocol_sha256":p.protocol_sha256,
        "dependency_bundle_sha256s":dependencies,"p2_selection_domain_sha256":p.p2_producer.selection_domain_sha256,
        "native_area_crs":"EPSG:9473","cells":cells,"target_summaries":summaries,"global_native_mass":mass,
        "native_verification":{"tools":ctx.runtime.environment(),"area_operations":["EPSG7844_to_EPSG9473_always_xy","native_exact_intersection_and_union","every_positive_sliver_retained"],"independent_P4_recompute_required":true},
        "limitations":LIMITATIONS});
    let analysis = json!({"schema_version":"track05-analysis-1","run_id":ctx.run_id,
        "protocol":{"path":"indoor-protocol.json","sha256":p.protocol_sha256},
        "cohort_receipt":{"path":"indoor-cohort-receipt.json","sha256":p.cohort_receipt.sha256},
        "dependency_bundle_sha256s":dependencies,
        "p2_producer":{"run_id":producer.manifest["run_id"],"bundle_sha256":p.p2_producer.bundle_sha256,"manifest_sha256":p.p2_producer.manifest_sha256,"selection_domain_sha256":p.p2_producer.selection_domain_sha256,"admission_sha256":p.p2_producer.admission_sha256},
        "hash_algorithm":HASH_ALGORITHM,"indoor_contracts":p.indoor_contracts,"model_evaluations":models,
        "native_context":context,"illustrative_endpoint_sensitivities":p.illustrative_endpoint_sensitivities,
        "scientific_projection":projection,"scientific_projection_sha256":definition_sha256(&projection)?,"limitations":LIMITATIONS});
    save(&ctx.output, "indoor-allocation-audit.json", &audit)?;
    save(&ctx.output, "indoor-analysis.json", &analysis)?;
    save(
        &ctx.output,
        "indoor-p2-selection-domain.json",
        &producer.domain,
    )?;
    save(&ctx.output, "indoor-p2-admission.json", &producer.admission)?;
    let row_count = rows.len();
    ctx.write_table("indoor_viability", rows)?;
    ctx.job.parameters["crs_operations"] = json!([{"source_crs":"EPSG:7844","target_crs":"EPSG:9473",
        "operation_id":"EPSG:9822_GDA2020_Australian_Albers_same_datum","accuracy_m":null,
        "accuracy_m_status":"not_applicable","grid_files":[],"axis_order":"xy"}]);
    Ok(
        json!({"adapter":"bounded_indoor_entry_loss_and_population_scenarios_v1","rows":row_count,
        "scenario_count":models.len(),"native_cell_count":cells.len(),"native_population":mass,
        "scientific_projection_sha256":analysis["scientific_projection_sha256"],"empirical_calibration":"unavailable",
        "calibrated_scores":"all_null","native_context_only":true,"limits":LIMITATIONS}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn independent_published_model_vectors() {
        let reference: Value =
            serde_json::from_str(include_str!("../fixtures/indoor/entry-loss-oracles.json"))
                .unwrap();
        let cases = reference["model_cases"].as_array().unwrap();
        assert_eq!(cases.len(), 22);
        for case in cases {
            let actual = entry_loss_db(
                case["material_class"].as_str().unwrap(),
                case["frequency_ghz"].as_f64().unwrap(),
                case["facade_elevation_angle_degrees"].as_f64().unwrap(),
                case["nonexceedance_probability"].as_f64().unwrap(),
            )
            .unwrap();
            assert!(
                (actual - case["entry_loss_db"].as_f64().unwrap()).abs() < 1e-9,
                "{case}: {actual}"
            );
        }
    }
    #[test]
    fn rf_loss_cannot_increase_received_power() {
        assert_eq!(indoor_power_dbm(-90.0, 20.0).unwrap(), -110.0);
        assert_eq!(indoor_power_dbm(-90.0, 30.0).unwrap(), -120.0);
        assert!(indoor_power_dbm(f64::INFINITY, 20.0).is_err());
        assert!(indoor_power_dbm(-90.0, -1.0).is_err());
    }
    #[test]
    fn unknown_people_remain_in_possible_exposure() {
        assert_eq!(
            exposure_bounds(
                Some(100.0),
                &[(60.0, 25.0, 35.0), (20.0, 10.0, 15.0)],
                Some(20.0)
            )
            .unwrap(),
            (Some(60.0), Some(80.0))
        );
        assert_eq!(
            exposure_bounds(None, &[], Some(20.0)).unwrap(),
            (None, None)
        );
        assert_eq!(
            exposure_bounds(Some(0.0), &[], Some(20.0)).unwrap(),
            (Some(0.0), Some(0.0))
        );
    }
    #[test]
    fn model_rejects_unqualified_domain_and_unknown_class() {
        for p in [0.0, 1.0, 0.001, 0.999, f64::NAN] {
            assert!(entry_loss_db("traditional", 1.0, 0.0, p).is_err());
        }
        for f in [0.0, -1.0, 0.079, 100.1, f64::INFINITY] {
            assert!(entry_loss_db("traditional", f, 0.0, 0.5).is_err());
        }
        assert!(entry_loss_db("unknown", 1.0, 0.0, 0.5).is_err());
        assert!(entry_loss_db("traditional", 1.0, 90.1, 0.5).is_err());
    }
}
