//! Bounded AIHW HPF76 observations at their published SA3 support.
//!
//! The pinned Python helper only decodes and selects original ZIP records. This
//! module admits source metadata, units, dates, suppression and native keys.
use crate::{
    contracts,
    runtime::{Context, run_tool},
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

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    adapter: String,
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

fn numeric(row: &Value, estimated: bool) -> Result<(Value, &'static str)> {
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

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid outcomes-import parameters")?;
    ensure!(p.adapter == ADAPTER, "unsupported outcome source adapter");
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
    let request = json!({"archive":asset.path,"area_codes":p.area_codes,
        "subgroups":p.subgroups,"max_selected_rows":p.max_selected_rows});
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
    let records = extracted["rows"]
        .as_array()
        .context("source extraction rows missing")?;
    ensure!(
        !records.is_empty()
            && records.len() <= p.max_selected_rows
            && extracted["selected_record_count"].as_u64() == Some(records.len() as u64),
        "invalid bounded extraction row count"
    );
    type CellKey = (String, String, String);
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
        if text(raw, "PPHGroup")? != "Total PPH" {
            continue;
        }
        ensure!(
            text(raw, "PPHCondition")? == "Total PPH",
            "total PPH condition definition changed"
        );
        let cell = cells
            .entry((code.into(), label.into(), group.into()))
            .or_default();
        ensure!(
            cell.insert(text(raw, "MeasureName")?.into(), record.clone())
                .is_none(),
            "duplicate native outcome definition/area/period/subgroup/measure"
        );
    }
    ensure!(
        !cells.is_empty(),
        "selected source contains no Total PPH observations"
    );
    let mut output = Vec::new();
    let mut source_links = Vec::new();
    for ((code, label, group), cell) in &cells {
        let (year, start, end) = period(label)?;
        let count_record = cell
            .get(COUNT)
            .context("source numerator companion row is absent")?;
        let erp_record = cell
            .get(ERP)
            .context("source population companion row is absent")?;
        let numerator = numeric(&count_record["values"], false)?;
        if let Some(n) = numerator.0.as_f64() {
            ensure!(
                n.fract() == 0.0,
                "published observed hospitalisation count must be integral"
            );
        }
        let denominator = numeric(&erp_record["values"], true)?;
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
                (
                    "outcome_id",
                    json!("potentially_preventable_hospitalisations"),
                ),
                ("outcome_definition_version", json!(DEFINITION)),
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
            let source_record = json!({"member":extracted["member"],"member_sha256":extracted["member_sha256"],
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
            row.insert("source_record".into(), source_record.clone());
            source_links.push(
                json!({"area_code":code,"period_start":start,"period_end":end,
                "subgroup_id":subgroup(group)?,"measure_type":kind,"source_record":source_record}),
            );
            output.push(Value::Object(row));
        }
    }
    if !synthetic {
        ensure!(
            cells.len() == p.area_codes.len() * p.subgroups.len() * 7,
            "published pilot must contain all seven native financial years for each selected area/subgroup"
        );
    }
    let diagnostics = json!({"adapter":ADAPTER,"source_release_id":source,"source_record_count":extracted["source_record_count"],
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
    }
}
