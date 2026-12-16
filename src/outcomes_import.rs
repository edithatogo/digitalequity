//! Bounded AIHW HPF76 observations at their published SA3 support.
//!
//! The pinned Python helper only decodes and selects original ZIP records. This
//! module admits source metadata, units, dates, suppression and native keys.
use crate::{
    contracts,
    runtime::{Asset, Context, run_tool, sha256_file},
};
use anyhow::{Context as _, Result, bail, ensure};
use chrono::NaiveDate;
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

const ADAPTER: &str = "aihw_hpf76_sa3_v1";
const CATEGORY_ADAPTER: &str = "aihw_hpf76_sa3_category_v1";
const RELEASE_SHA: &str = "7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332";
// Each snapshot is independently reviewed and remains an exact byte pin. The
// recovery snapshot does not replace or imply equality with the original HTML.
const TERMS_SHAS: [&str; 2] = [
    "a1d06b5fbe2733c787c93a0ac8710eb26c33188db5bafb54723e38ac8c3c20d9",
    "24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5",
];
const MEMBER_SHA: &str = "0c0287511efc18fa580ea6d1e14a394413efec5d7d2b7f705c62883fe2b93638";
const METADATA_SHA: &str = "a8ab2231393a9a455e77c65e30e75da7045afd0164682d138946063733f2d64f";
const SOURCE_NAME: &str =
    "Potentially preventable hospitalisations by small geographic areas 2017-18 to 2023-24";
const DEFINITION: &str = "aihw_nhapi18_2024_nhmd_hpf76_v1";
const COUNT: &str = "Number of hospitalisations";
const ERP: &str = "Estimated resident population";
const CRUDE: &str = "Hospitalisations per 100,000 people (crude)";
const STANDARDISED: &str = "Hospitalisations per 100,000 people (age-standardised)";

/// Frozen publisher categories shared by import and public producer admission.
/// These are separately published, overlapping aggregates, not additive parts.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct CategoryDefinition {
    pub(crate) slug: &'static str,
    pub(crate) group: &'static str,
    pub(crate) condition: &'static str,
    pub(crate) outcome_id: &'static str,
    pub(crate) definition_id: &'static str,
}

const CATEGORIES: [CategoryDefinition; 5] = [
    CategoryDefinition {
        slug: "total_pph",
        group: "Total PPH",
        condition: "Total PPH",
        outcome_id: "potentially_preventable_hospitalisations",
        definition_id: DEFINITION,
    },
    CategoryDefinition {
        slug: "acute",
        group: "Acute",
        condition: "Total acute",
        outcome_id: "potentially_preventable_hospitalisations_acute",
        definition_id: "aihw_nhapi18_2024_nhmd_hpf76_acute_v1",
    },
    CategoryDefinition {
        slug: "chronic",
        group: "Chronic",
        condition: "Total chronic",
        outcome_id: "potentially_preventable_hospitalisations_chronic",
        definition_id: "aihw_nhapi18_2024_nhmd_hpf76_chronic_v1",
    },
    CategoryDefinition {
        slug: "vaccine_preventable",
        group: "Vaccine-preventable",
        condition: "Total vaccine-preventable",
        outcome_id: "potentially_preventable_hospitalisations_vaccine_preventable",
        definition_id: "aihw_nhapi18_2024_nhmd_hpf76_vaccine_preventable_v1",
    },
    CategoryDefinition {
        slug: "acute_and_vaccine_preventable",
        group: "Acute and vaccine-preventable",
        condition: "Total acute and vaccine-preventable",
        outcome_id: "potentially_preventable_hospitalisations_acute_and_vaccine_preventable",
        definition_id: "aihw_nhapi18_2024_nhmd_hpf76_acute_and_vaccine_preventable_v1",
    },
];

/// Resolve only trusted adapter/category identities. Legacy jobs must omit the
/// selector entirely; even an explicit null or Total PPH is a version change.
pub(crate) fn category_for_parameters(parameters: &Value) -> Result<CategoryDefinition> {
    let object = parameters
        .as_object()
        .context("outcomes-import parameters must be an object")?;
    match object.get("adapter").and_then(Value::as_str) {
        Some(ADAPTER) => {
            ensure!(
                !object.contains_key("pph_category"),
                "legacy AIHW adapter does not accept pph_category; use the category adapter explicitly"
            );
            Ok(CATEGORIES[0])
        }
        Some(CATEGORY_ADAPTER) => {
            let slug = object
                .get("pph_category")
                .and_then(Value::as_str)
                .context("category AIHW adapter requires an explicit pph_category string")?;
            CATEGORIES
                .iter()
                .copied()
                .find(|category| category.slug == slug)
                .context("unqualified AIHW PPH category selector")
        }
        _ => bail!("unsupported outcome source adapter"),
    }
}

impl CategoryDefinition {
    fn selects(self, raw: &Value) -> Result<bool> {
        if text(raw, "PPHGroup")? != self.group {
            return Ok(false);
        }
        ensure!(
            text(raw, "PPHCondition")? == self.condition,
            "selected PPH category condition definition changed"
        );
        Ok(true)
    }

    fn add_native_selection(self, value: &mut Value) {
        value["pph_category"] = json!(self.slug);
        value["native_pph_group"] = json!(self.group);
        value["native_pph_condition"] = json!(self.condition);
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    adapter: String,
    // Raw presence and the frozen enum are validated by category_for_parameters.
    #[serde(default, rename = "pph_category")]
    _pph_category: Option<String>,
    area_codes: Vec<String>,
    subgroups: Vec<String>,
    measure_types: Vec<String>,
    max_selected_rows: usize,
}

fn text<'a>(row: &'a Value, field: &str) -> Result<&'a str> {
    row[field]
        .as_str()
        .with_context(|| format!("AIHW source text missing: {field}"))
}

fn period(label: &str) -> Result<(i32, String, String)> {
    let pieces: Vec<_> = label.split('–').collect();
    ensure!(
        pieces.len() == 2 && pieces[0].len() == 4 && pieces[1].len() == 2,
        "AIHW reporting period must retain the published financial-year label"
    );
    let year: i32 = pieces[0]
        .parse()
        .context("invalid AIHW financial-year start")?;
    let end: i32 = pieces[1]
        .parse()
        .context("invalid AIHW financial-year end")?;
    ensure!(
        (2017..=2023).contains(&year) && end == (year + 1) % 100,
        "AIHW financial-year label is outside the qualified release"
    );
    let start = NaiveDate::from_ymd_opt(year, 7, 1).unwrap();
    let end = NaiveDate::from_ymd_opt(year + 1, 7, 1).unwrap();
    Ok((
        year,
        format!("{start}T00:00:00Z"),
        format!("{end}T00:00:00Z"),
    ))
}

fn subgroup(raw: &str) -> Result<&'static str> {
    match raw {
        "All persons" => Ok("all_persons"),
        "Females" => Ok("females"),
        "Males" => Ok("males"),
        "0–64" => Ok("age_0_64"),
        "65+" => Ok("age_65_plus"),
        _ => bail!("unqualified source subgroup"),
    }
}

pub(crate) fn numeric(row: &Value, estimated: bool) -> Result<(Value, &'static str)> {
    let value = text(row, "MeasureValue")?;
    match (text(row, "Flag")?, text(row, "FlagExplanation")?) {
        ("n.p.", "Not published") => {
            ensure!(value.is_empty(), "suppressed AIHW value must be absent");
            Ok((Value::Null, "suppressed"))
        }
        ("..", "Not applicable") => {
            ensure!(value.is_empty(), "not-applicable AIHW value must be absent");
            Ok((Value::Null, "not_applicable"))
        }
        ("", "") => {
            ensure!(
                !value.is_empty() && value.trim() == value,
                "blank AIHW numeric value requires an explicit publisher flag"
            );
            let n: f64 = value.parse().context("invalid AIHW numeric value")?;
            ensure!(n.is_finite() && n >= 0.0, "negative/nonfinite AIHW measure");
            Ok((json!(n), if estimated { "estimated" } else { "observed" }))
        }
        _ => bail!("unrecognised or inconsistent AIHW suppression flag"),
    }
}

fn put_numeric(row: &mut Map<String, Value>, field: &str, pair: (Value, &str)) {
    row.insert(field.into(), pair.0);
    row.insert(format!("{field}_status"), json!(pair.1));
}

struct Companions<'a> {
    count_record: &'a Value,
    erp_record: &'a Value,
    numerator: (Value, &'static str),
    denominator: (Value, &'static str),
}

fn companions(
    cell: &BTreeMap<String, Value>,
    category: CategoryDefinition,
) -> Result<Companions<'_>> {
    let count_record = cell
        .get(COUNT)
        .context("source numerator companion row is absent")?;
    let erp_record = cell
        .get(ERP)
        .context("source population companion row is absent")?;
    for (record, measure) in [(count_record, COUNT), (erp_record, ERP)] {
        ensure!(
            category.selects(&record["values"])?
                && text(&record["values"], "MeasureName")? == measure,
            "source companion does not belong to the selected PPH category and measure"
        );
    }
    for field in ["GeographicCode", "Year", "DemographicGroup"] {
        ensure!(
            text(&count_record["values"], field)? == text(&erp_record["values"], field)?,
            "source numerator and population companions have different native support"
        );
    }
    let numerator = numeric(&count_record["values"], false)?;
    if let Some(n) = numerator.0.as_f64() {
        ensure!(
            n.fract() == 0.0,
            "published observed hospitalisation count must be integral"
        );
    }
    Ok(Companions {
        count_record,
        erp_record,
        numerator,
        denominator: numeric(&erp_record["values"], true)?,
    })
}

/// Decode the bounded native selection from its admitted original bytes.
/// Consumers repeat this check instead of trusting a rehashed decoded artifact.
pub(crate) fn extract_source(ctx: &Context, asset: &Asset, parameters: &Value) -> Result<Value> {
    ensure!(
        asset.receipt["native_geography"] == "SA3:ASGS2021"
            && asset.receipt["source_crs"].is_null(),
        "AIHW outcomes must retain nonspatial native SA3:ASGS2021 support"
    );
    let synthetic = asset.receipt["access_status"] == "synthetic";
    if !synthetic {
        ensure!(
            asset.receipt["source_id"] == "AIHW_PPH_2017_2024"
                && asset.receipt["sha256"] == RELEASE_SHA
                && asset.receipt["terms_sha256"]
                    .as_str()
                    .is_some_and(|hash| TERMS_SHAS.contains(&hash)),
            "unqualified AIHW release or terms bytes; review a new immutable source release explicitly"
        );
        let terms_path = asset
            .terms_path
            .as_ref()
            .context("public AIHW source requires its original terms snapshot")?;
        ensure!(
            sha256_file(&asset.path)? == text(&asset.receipt, "sha256")?
                && sha256_file(terms_path)? == text(&asset.receipt, "terms_sha256")?,
            "AIHW original source or terms bytes differ from the qualified source receipt"
        );
        ensure!(
            asset.receipt["licence_url"] == "https://creativecommons.org/licenses/by/4.0/"
                && asset.receipt["licence_name"]
                    == "Creative Commons Attribution 4.0 International"
                && asset.receipt["redistribution_status"] == "permitted",
            "AIHW source receipt contradicts the qualified CC BY 4.0 terms"
        );
        ensure!(
            asset.receipt["observed_start"] == "2017-07-01T00:00:00Z"
                && asset.receipt["observed_end"] == "2024-07-01T00:00:00Z",
            "AIHW observation bounds differ from financial years 2017–18 through 2023–24"
        );
    }
    let request = json!({"archive":asset.path,"area_codes":parameters["area_codes"],
        "subgroups":parameters["subgroups"],"max_selected_rows":parameters["max_selected_rows"]});
    let extracted = contracts::parse_json(&run_tool(
        ctx.tool("python3")?,
        &[
            "-I".into(),
            "-B".into(),
            ctx.tool("outcomes-source-extract")?
                .to_string_lossy()
                .into_owned(),
        ],
        Some(&serde_json::to_vec(&request)?),
    )?)?;
    ensure!(
        extracted["format"] == "aihw_hpf76_cp1252_csv_v1" && extracted["encoding"] == "cp1252",
        "unsupported source extraction format"
    );
    if !synthetic {
        ensure!(
            extracted["member_sha256"] == MEMBER_SHA
                && extracted["metadata_sha256"] == METADATA_SHA
                && extracted["source_record_count"] == 868_000,
            "AIHW member, embedded metadata or complete source record count changed"
        );
    }
    Ok(extracted)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    if ctx.job.parameters["adapter"] == crate::medicare_import::ADAPTER {
        return crate::medicare_import::run(ctx);
    }
    let category = category_for_parameters(&ctx.job.parameters)?;
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid outcomes-import parameters")?;
    let category_adapter = p.adapter == CATEGORY_ADAPTER;
    ensure!(
        !p.area_codes.is_empty()
            && p.area_codes.len() <= 20
            && p.area_codes.iter().collect::<BTreeSet<_>>().len() == p.area_codes.len(),
        "require 1..20 distinct native SA3 codes"
    );
    ensure!(
        !p.subgroups.is_empty()
            && p.subgroups.iter().collect::<BTreeSet<_>>().len() == p.subgroups.len(),
        "subgroup selection must be nonempty and unique"
    );
    for group in &p.subgroups {
        subgroup(group)?;
    }
    ensure!(
        (1..=10_000).contains(&p.max_selected_rows),
        "selected source row bound must be 1..10000"
    );
    ensure!(
        !p.measure_types.is_empty()
            && p.measure_types.iter().collect::<BTreeSet<_>>().len() == p.measure_types.len()
            && p.measure_types
                .iter()
                .all(|x| ["count", "crude_rate", "direct_standardised_rate"].contains(&x.as_str())),
        "only distinct count, crude_rate and direct_standardised_rate selections are qualified"
    );
    let asset = ctx.asset("outcomes_original")?.clone();
    let synthetic = asset.receipt["access_status"] == "synthetic";
    let source = text(&asset.receipt, "source_release_id")?.to_string();
    let mut areas = BTreeMap::new();
    for code in &p.area_codes {
        let found: Vec<_> = contracts::rows(&ctx.bundle, "area")
            .iter()
            .filter(|r| {
                r["area_type"] == "SA3"
                    && r["area_code"] == *code
                    && r["geography_version"] == "ASGS2021"
            })
            .collect();
        ensure!(
            found.len() == 1,
            "outcome import requires one canonical SA3/ASGS2021 area for {code}"
        );
        areas.insert(code.clone(), found[0].clone());
    }
    let extracted = extract_source(ctx, &asset, &ctx.job.parameters)?;
    let records = extracted["rows"]
        .as_array()
        .context("source extraction rows missing")?;
    ensure!(
        !records.is_empty()
            && records.len() <= p.max_selected_rows
            && extracted["selected_record_count"].as_u64() == Some(records.len() as u64),
        "invalid bounded extraction row count"
    );
    type CellKey = (String, String, String, String, String);
    let mut cells: BTreeMap<CellKey, BTreeMap<String, Value>> = BTreeMap::new();
    let mut ordinals = BTreeSet::new();
    let mut native_flags: BTreeMap<String, usize> = BTreeMap::new();
    for record in records {
        let raw = &record["values"];
        ensure!(
            record["record_ordinal"].as_u64().is_some_and(|x| x > 0)
                && ordinals.insert(record["record_ordinal"].as_u64().unwrap()),
            "duplicate/invalid source record ordinal"
        );
        ensure!(
            text(raw, "Code")? == "PPH"
                && text(raw, "DataSource")? == "National Hospital Morbidity Database (NHMD)"
                && text(raw, "Name")? == SOURCE_NAME
                && text(raw, "Worksheet")? == "Table4"
                && text(raw, "GeographicUnit")? == "SA3",
            "unqualified source release or geographic table"
        );
        let code = text(raw, "GeographicCode")?;
        let area = areas
            .get(code)
            .context("extracted row lies outside the frozen native selection")?;
        ensure!(
            area["area_name"] == text(raw, "GeographicAreaName")?,
            "publisher area name does not match the canonical SA3 key"
        );
        let group = text(raw, "DemographicGroup")?;
        ensure!(
            p.subgroups.iter().any(|s| s == group),
            "source subgroup lies outside frozen selection"
        );
        let label = text(raw, "Year")?;
        period(label)?;
        numeric(raw, false)?;
        *native_flags.entry(text(raw, "Flag")?.into()).or_default() += 1;
        if !category.selects(raw)? {
            continue;
        }
        let cell = cells
            .entry((
                code.into(),
                label.into(),
                group.into(),
                category.group.into(),
                category.condition.into(),
            ))
            .or_default();
        ensure!(
            cell.insert(text(raw, "MeasureName")?.into(), record.clone())
                .is_none(),
            "duplicate native outcome definition/area/period/subgroup/measure"
        );
    }
    ensure!(
        !cells.is_empty(),
        "selected source contains no observations for the selected PPH category"
    );
    let mut output = Vec::new();
    let mut source_links = Vec::new();
    for ((code, label, group, _, _), cell) in &cells {
        let (year, start, end) = period(label)?;
        let Companions {
            count_record,
            erp_record,
            numerator,
            denominator,
        } = companions(cell, category)?;
        for kind in &p.measure_types {
            let native_measure = match kind.as_str() {
                "count" => COUNT,
                "crude_rate" => CRUDE,
                _ => STANDARDISED,
            };
            let record = cell
                .get(native_measure)
                .context("requested source measure row is absent")?;
            let measure = numeric(&record["values"], kind != "count")?;
            let suppressed = [measure.1, numerator.1, denominator.1].contains(&"suppressed");
            let mut row = ctx.row("outcome_panel", Some(&source))?;
            for (field, value) in [
                ("area_type", json!("SA3")),
                ("area_code", json!(code)),
                ("geography_version", json!("ASGS2021")),
                ("outcome_id", json!(category.outcome_id)),
                ("outcome_definition_version", json!(category.definition_id)),
                ("measure_type", json!(kind)),
                ("period_start", json!(start)),
                ("period_end", json!(end)),
                ("subgroup_id", json!(subgroup(group)?)),
                ("period_type", json!("financial_year")),
                ("date_precision", json!("year")),
                ("source_period_label", json!(label)),
                ("observation_window_type", json!("annual")),
                ("window_dependency", json!("nonoverlapping")),
                (
                    "value_unit",
                    json!(if kind == "count" {
                        "hospitalisations"
                    } else {
                        "hospitalisations_per_100000_persons"
                    }),
                ),
                ("numerator_unit", json!("hospitalisations")),
                ("denominator_unit", json!("persons")),
                (
                    "reference_population_id",
                    if kind == "direct_standardised_rate" {
                        json!("ABS_Australia_2001_standard_population_direct_method")
                    } else {
                        Value::Null
                    },
                ),
                (
                    "item_definition_version",
                    json!("NHA_PI18_Selected_PPH_2024"),
                ),
                ("native_support", json!(format!("SA3/{code}/ASGS2021"))),
                (
                    "source_revision",
                    json!("HPF76_published_2026-02-25_data_as_at_2025-07-18"),
                ),
                (
                    "suppression_reason",
                    if suppressed {
                        json!(
                            "Publisher n.p.: primary or consequential suppression; values are not reconstructed"
                        )
                    } else {
                        Value::Null
                    },
                ),
                ("uncertainty_type", json!("not_published")),
            ] {
                row.insert(field.into(), value);
            }
            put_numeric(&mut row, "value", measure);
            put_numeric(&mut row, "numerator", numerator.clone());
            put_numeric(&mut row, "denominator", denominator.clone());
            put_numeric(
                &mut row,
                "rate_multiplier",
                if kind == "count" {
                    (Value::Null, "not_applicable")
                } else {
                    (json!(100_000.0), "observed")
                },
            );
            let mut source_record = json!({"member":extracted["member"],"member_sha256":extracted["member_sha256"],
                "record_ordinal":record["record_ordinal"],"original_record_sha256":record["original_record_sha256"],
                "original_period_label":label,"original_period_precision":"financial_year",
                "native_measure_name":native_measure,"native_demographic_group":group,
                "publisher_flag":record["values"]["Flag"],"publisher_flag_explanation":record["values"]["FlagExplanation"],
                "numerator_record_ordinal":count_record["record_ordinal"],"numerator_original_record_sha256":count_record["original_record_sha256"],
                "numerator_flag":count_record["values"]["Flag"],
                "denominator_record_ordinal":erp_record["record_ordinal"],"denominator_original_record_sha256":erp_record["original_record_sha256"],
                "denominator_flag":erp_record["values"]["Flag"],
                "denominator_reference_date":format!("{year}-06-30"),
                "original_residence_geography":if year <= 2021 { "SA2:ASGS2016" } else { "SA2:ASGS2021" },
                "publisher_geography_processing":if year <= 2021 { "AIHW population concordance to ASGS2021 before regional aggregation" } else { "ASGS2021 usual residence" },
                "rate_recomputed":false,"synthetic":synthetic});
            if category_adapter {
                category.add_native_selection(&mut source_record);
            }
            row.insert("source_record".into(), source_record.clone());
            let mut link = json!({"area_code":code,"period_start":start,"period_end":end,
                "subgroup_id":subgroup(group)?,"measure_type":kind,"source_record":source_record});
            if category_adapter {
                category.add_native_selection(&mut link);
                link["outcome_id"] = json!(category.outcome_id);
                link["outcome_definition_version"] = json!(category.definition_id);
            }
            source_links.push(link);
            output.push(Value::Object(row));
        }
    }
    if !synthetic {
        ensure!(
            cells.len() == p.area_codes.len() * p.subgroups.len() * 7,
            "published pilot must contain all seven native financial years for each selected area/subgroup"
        );
    }
    let mut diagnostics = json!({"adapter":p.adapter,"source_release_id":source,"source_record_count":extracted["source_record_count"],
        "selected_source_record_count":records.len(),"outcome_rows":output.len(),"native_flags":native_flags,
        "area_codes":p.area_codes,"subgroups":p.subgroups,"measure_types":p.measure_types,
        "source_member_sha256":extracted["member_sha256"],"metadata_sha256":extracted["metadata_sha256"],
        "synthetic":synthetic,"source_support":"SA3:ASGS2021","independent_annual_windows":true,
        "standardised_rates_recomputed":false,"unpublished_variance_imputed":false,
        "licence_attribution":"Based on Australian Institute of Health and Welfare material.",
        "limitations":["Hospital separations, not unique people; usual residence, not treatment location.",
            "2017–18 through 2021–22 harmonised by the publisher from SA2 2016 to ASGS2021.",
            "Published rounded values and suppression preserved; no reconstruction of suppressed cells.",
            "Standardised values retain their own reference population and cannot be recomputed from the attached crude count and ERP.",
            "COVID and service changes remain confounders; import does not establish a causal effect."]});
    if category_adapter {
        category.add_native_selection(&mut diagnostics);
        diagnostics["outcome_id"] = json!(category.outcome_id);
        diagnostics["outcome_definition_version"] = json!(category.definition_id);
        diagnostics["limitations"]
            .as_array_mut()
            .unwrap()
            .push(json!(
                "Published PPH categories overlap and are rounded; do not add category totals or reconstruct unpublished values."
            ));
    }
    fs::write(
        ctx.output.join("source-selection.json"),
        serde_json::to_vec_pretty(&extracted)?,
    )?;
    fs::write(
        ctx.output.join("source-record-links.json"),
        serde_json::to_vec_pretty(&source_links)?,
    )?;
    ctx.write_table("outcome_panel", output)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn selected(slug: &str) -> CategoryDefinition {
        category_for_parameters(&json!({"adapter": CATEGORY_ADAPTER, "pph_category": slug}))
            .unwrap()
    }

    fn native_record(
        category: CategoryDefinition,
        measure: &str,
        value: &str,
        flag: &str,
    ) -> Value {
        let explanation = match flag {
            "n.p." => "Not published",
            ".." => "Not applicable",
            "–" => "Nil or rounded to zero",
            _ => "",
        };
        json!({"values":{
            "GeographicCode":"80103","Year":"2017–18","DemographicGroup":"All persons",
            "PPHGroup":category.group,"PPHCondition":category.condition,"MeasureName":measure,
            "MeasureValue":value,"Flag":flag,"FlagExplanation":explanation
        }})
    }

    #[test]
    fn legacy_category_is_implicit_and_new_adapter_requires_a_frozen_selector() {
        let legacy = category_for_parameters(&json!({"adapter": ADAPTER})).unwrap();
        assert_eq!(legacy, selected("total_pph"));
        assert_eq!(
            legacy.outcome_id,
            "potentially_preventable_hospitalisations"
        );
        assert_eq!(legacy.definition_id, "aihw_nhapi18_2024_nhmd_hpf76_v1");
        for selector in [json!("total_pph"), json!("chronic"), Value::Null] {
            assert!(
                category_for_parameters(&json!({"adapter":ADAPTER,"pph_category":selector}))
                    .is_err()
            );
        }
        for invalid in [
            json!({"adapter":CATEGORY_ADAPTER}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":null}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":1}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":["acute","chronic"]}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":"total_separations"}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":"Chronic"}),
            json!({"adapter":CATEGORY_ADAPTER,"pph_category":"chronic "}),
            json!({"adapter":"unqualified","pph_category":"chronic"}),
            json!({"pph_category":"chronic"}),
            Value::Null,
        ] {
            assert!(category_for_parameters(&invalid).is_err(), "{invalid}");
        }
    }

    #[test]
    fn publisher_aggregate_pairs_have_distinct_frozen_outcome_definitions() {
        let expected = [
            ("total_pph", "Total PPH", "Total PPH"),
            ("acute", "Acute", "Total acute"),
            ("chronic", "Chronic", "Total chronic"),
            (
                "vaccine_preventable",
                "Vaccine-preventable",
                "Total vaccine-preventable",
            ),
            (
                "acute_and_vaccine_preventable",
                "Acute and vaccine-preventable",
                "Total acute and vaccine-preventable",
            ),
        ];
        let mut outcome_ids = BTreeSet::new();
        let mut definitions = BTreeSet::new();
        for (slug, group, condition) in expected {
            let category = selected(slug);
            assert_eq!(
                (category.slug, category.group, category.condition),
                (slug, group, condition)
            );
            assert!(outcome_ids.insert(category.outcome_id));
            assert!(definitions.insert(category.definition_id));
            if slug != "total_pph" {
                assert_eq!(
                    category.outcome_id,
                    format!("potentially_preventable_hospitalisations_{slug}")
                );
                assert_eq!(
                    category.definition_id,
                    format!("aihw_nhapi18_2024_nhmd_hpf76_{slug}_v1")
                );
            }
        }
    }

    #[test]
    fn native_selection_excludes_other_aggregates_and_rejects_condition_drift() {
        let chronic = selected("chronic");
        let valid = native_record(chronic, COUNT, "569", "");
        assert!(chronic.selects(&valid["values"]).unwrap());
        let acute = native_record(selected("acute"), COUNT, "685", "");
        assert!(!chronic.selects(&acute["values"]).unwrap());
        let mut changed = valid.clone();
        changed["values"]["PPHCondition"] = json!("Total acute");
        assert!(chronic.selects(&changed["values"]).is_err());
        changed["values"]["PPHGroup"] = json!("Total separations");
        changed["values"]["PPHCondition"] = json!("Total separations");
        assert!(!chronic.selects(&changed["values"]).unwrap());
    }

    #[test]
    fn suppressed_category_cannot_borrow_another_aggregates_published_erp() {
        // Original Canberra East / All persons / 2017–18: component-category
        // count and ERP are suppressed despite Total PPH count 50 and ERP 1604.
        let acute = selected("acute");
        let mut cell = BTreeMap::from([
            (COUNT.into(), native_record(acute, COUNT, "", "n.p.")),
            (ERP.into(), native_record(acute, ERP, "", "n.p.")),
        ]);
        let admitted = companions(&cell, acute).unwrap();
        assert_eq!(admitted.numerator, (Value::Null, "suppressed"));
        assert_eq!(admitted.denominator, (Value::Null, "suppressed"));
        cell.insert(
            ERP.into(),
            native_record(selected("total_pph"), ERP, "1604", ""),
        );
        assert!(companions(&cell, acute).is_err());
        cell.insert(ERP.into(), native_record(acute, ERP, "", "n.p."));
        cell.insert(
            COUNT.into(),
            native_record(selected("total_pph"), COUNT, "50", ""),
        );
        assert!(companions(&cell, acute).is_err());
    }

    #[test]
    fn companions_require_complete_same_support_measure_pairs_and_integer_counts() {
        let chronic = selected("chronic");
        let cell = BTreeMap::from([
            (COUNT.into(), native_record(chronic, COUNT, "569", "")),
            (ERP.into(), native_record(chronic, ERP, "61524", "")),
        ]);
        for missing in [COUNT, ERP] {
            let mut incomplete = cell.clone();
            incomplete.remove(missing);
            assert!(companions(&incomplete, chronic).is_err());
        }
        for (field, replacement) in [
            ("GeographicCode", "30601"),
            ("Year", "2018–19"),
            ("DemographicGroup", "Males"),
            ("MeasureName", COUNT),
            ("PPHCondition", "Total acute"),
        ] {
            let mut changed = cell.clone();
            changed.get_mut(ERP).unwrap()["values"][field] = json!(replacement);
            assert!(companions(&changed, chronic).is_err(), "{field}");
        }
        let mut fractional = cell;
        fractional.get_mut(COUNT).unwrap()["values"]["MeasureValue"] = json!("569.5");
        assert!(companions(&fractional, chronic).is_err());
    }

    #[test]
    fn rate_suppression_does_not_erase_published_count_and_erp_companions() {
        let total = selected("total_pph");
        let cell = BTreeMap::from([
            (COUNT.into(), native_record(total, COUNT, "50", "")),
            (ERP.into(), native_record(total, ERP, "1604", "")),
            (CRUDE.into(), native_record(total, CRUDE, "", "n.p.")),
        ]);
        let admitted = companions(&cell, total).unwrap();
        assert_eq!(admitted.numerator, (json!(50.0), "observed"));
        assert_eq!(admitted.denominator, (json!(1604.0), "estimated"));
        assert_eq!(
            numeric(&cell[CRUDE]["values"], true).unwrap(),
            (Value::Null, "suppressed")
        );
        let age_specific = native_record(total, STANDARDISED, "", "..");
        assert_eq!(
            numeric(&age_specific["values"], true).unwrap(),
            (Value::Null, "not_applicable")
        );
    }

    #[test]
    fn financial_year_bounds_preserve_half_open_annual_support() {
        let (_, a, b) = period("2023–24").unwrap();
        assert_eq!(a, "2023-07-01T00:00:00Z");
        assert_eq!(b, "2024-07-01T00:00:00Z");
        assert!(period("2023-24").is_err());
        assert!(period("2023–25").is_err());
    }
    #[test]
    fn suppression_is_not_zero_and_blanks_need_flags() {
        assert_eq!(
            numeric(
                &json!({"MeasureValue":"","Flag":"n.p.","FlagExplanation":"Not published"}),
                false
            )
            .unwrap(),
            (Value::Null, "suppressed")
        );
        assert_eq!(
            numeric(
                &json!({"MeasureValue":"0","Flag":"","FlagExplanation":""}),
                false
            )
            .unwrap(),
            (json!(0.0), "observed")
        );
        assert!(
            numeric(
                &json!({"MeasureValue":"0","Flag":"n.p.","FlagExplanation":"Not published"}),
                false
            )
            .is_err()
        );
        assert!(
            numeric(
                &json!({"MeasureValue":"","Flag":"","FlagExplanation":""}),
                false
            )
            .is_err()
        );
        // A publisher's nil-or-rounded ancillary marker does not establish an
        // observed exact zero for the measures admitted by either adapter.
        for value in ["", "0"] {
            assert!(
                numeric(
                    &json!({"MeasureValue":value,"Flag":"–","FlagExplanation":"Nil or rounded to zero"}),
                    false
                )
                .is_err()
            );
        }
    }
}
