//! Exact-release PHC19 GP totals at their published SA3 support.
//!
//! The helper decodes original records. Rust owns source admission, native keys,
//! numerical interpretation and canonical output. PPH consumers remain separate.
use crate::{
    contracts,
    runtime::{Asset, Context, run_tool, sha256_file},
};
use anyhow::{Context as _, Result, bail, ensure};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

pub(crate) const ADAPTER: &str = "aihw_phc19_sa3_gp_v1";
const COUNT: &str = "No. services";
const CRUDE: &str = "Services per 100 people";
const ERP: &str = "Estimated resident population";
const SOURCE_NAME: &str = "Medicare-subsidised GP, allied health and specialist health care across local areas: 2017-18 to 2024-25";
const RELEASE_SHA: &str = "43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea";
const TERMS_SHA: &str = "6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4";
const METADATA_SHA: &str = "eefa07990cb669d8360afe83c34acfd2e5df6bdeaa58aab982698282af058125";
const README_SHA: &str = "6fdc3d74e7d6a15c1e9ab8ae610521194b3291a1181b50a251b3432ad19b95df";
const MEMBERS: [(&str, &str, &str, u64); 2] = [
    (
        "aihw-phc-19-csv_file_2324.csv",
        "2023-24",
        "ffc45f732725e151850ac3694439804a5de694ab8188f8a18e6c037fb3f6e0fc",
        109_190_495,
    ),
    (
        "aihw-phc-19-csv_file_2425.csv",
        "2024-25",
        "27474d5e5247429b3c1f6854f0195ee08722f10e3ea923bcf710d04590225001",
        108_806_908,
    ),
];
const OUTCOME: &str = "medicare_gp_attendances";
const DEFINITION: &str = "aihw_phc19_gp_total_sa3_2023_2025_v1";
type Cells = BTreeMap<(String, String), BTreeMap<String, Value>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    adapter: String,
    area_codes: Vec<String>,
    measure_types: Vec<String>,
    max_selected_rows: usize,
}

fn text<'a>(row: &'a Value, field: &str) -> Result<&'a str> {
    row[field]
        .as_str()
        .with_context(|| format!("PHC19 source text missing: {field}"))
}

fn is_hash(value: &Value) -> bool {
    value.as_str().is_some_and(|s| {
        s.len() == 64
            && s.bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

fn parameters(value: &Value) -> Result<Parameters> {
    let p: Parameters =
        serde_json::from_value(value.clone()).context("invalid PHC19 import parameters")?;
    ensure!(p.adapter == ADAPTER, "unsupported PHC19 source adapter");
    ensure!(
        !p.area_codes.is_empty()
            && p.area_codes.len() <= 20
            && p.area_codes.iter().collect::<BTreeSet<_>>().len() == p.area_codes.len()
            && p.area_codes
                .iter()
                .all(|s| s.len() == 5 && s.bytes().all(|b| b.is_ascii_digit())),
        "PHC19 requires 1..20 distinct five-digit native SA3 codes"
    );
    ensure!(
        !p.measure_types.is_empty()
            && p.measure_types.iter().collect::<BTreeSet<_>>().len() == p.measure_types.len()
            && p.measure_types
                .iter()
                .all(|s| ["count", "crude_rate"].contains(&s.as_str())),
        "PHC19 admits only distinct count and crude_rate selections"
    );
    ensure!(
        (p.area_codes.len() * 6..=10_000).contains(&p.max_selected_rows),
        "PHC19 selected row bound cannot omit its two-year companion grid or exceed 10000"
    );
    Ok(p)
}

/// Published regional counts are rounded population-concordance estimates.
/// Strict source tokens exclude exponent, signs, whitespace and inferred zero.
fn numeric(row: &Value, integral: bool) -> Result<(Value, &'static str)> {
    let value = text(row, "MeasureValue")?;
    match (text(row, "Flag")?, text(row, "FlagExplanation")?) {
        ("n.p.", "Not provided") => {
            ensure!(value.is_empty(), "suppressed PHC19 value must be absent");
            return Ok((Value::Null, "suppressed"));
        }
        ("n.a.", "Not applicable - service not available") => {
            ensure!(
                value.is_empty(),
                "not-applicable PHC19 value must be absent"
            );
            return Ok((Value::Null, "not_applicable"));
        }
        ("", "") => {}
        _ => bail!("unsupported or inconsistent PHC19 flag for the qualified GP-total measures"),
    }
    let pieces: Vec<_> = value.split('.').collect();
    ensure!(
        pieces.len() == 1
            || (!integral
                && pieces.len() == 2
                && !pieces[1].is_empty()
                && pieces[1].bytes().all(|b| b.is_ascii_digit())),
        "PHC19 numeric syntax or integral count is invalid"
    );
    let groups: Vec<_> = pieces[0].split(',').collect();
    ensure!(
        groups
            .iter()
            .all(|g| !g.is_empty() && g.bytes().all(|b| b.is_ascii_digit()))
            && (groups.len() == 1
                || ((1..=3).contains(&groups[0].len())
                    && groups[0] != "0"
                    && groups[1..].iter().all(|g| g.len() == 3))),
        "PHC19 numeric grouping is invalid"
    );
    let cleaned = value.replace(',', "");
    let n = if integral {
        let integer: u64 = cleaned.parse().context("invalid PHC19 count")?;
        ensure!(
            integer <= 9_007_199_254_740_991,
            "PHC19 count exceeds exact numerical range"
        );
        integer as f64
    } else {
        cleaned.parse::<f64>().context("invalid PHC19 rate")?
    };
    ensure!(
        n.is_finite() && n >= 0.0,
        "negative/nonfinite PHC19 measure"
    );
    Ok((json!(n), "estimated"))
}

fn period(label: &str) -> Result<(i32, String, String)> {
    let year = match label {
        "2023-24" => 2023,
        "2024-25" => 2024,
        _ => bail!("PHC19 financial year is outside the qualified release"),
    };
    Ok((
        year,
        format!("{year}-07-01T00:00:00Z"),
        format!("{}-07-01T00:00:00Z", year + 1),
    ))
}

fn admit_cells(records: &[Value], areas: &BTreeMap<String, Value>) -> Result<Cells> {
    let mut cells: Cells = BTreeMap::new();
    let mut ordinals = BTreeSet::new();
    for record in records {
        let raw = &record["values"];
        let label = text(raw, "Year")?;
        period(label)?;
        let member = text(record, "member")?;
        ensure!(
            MEMBERS
                .iter()
                .any(|(name, year, _, _)| *name == member && *year == label),
            "PHC19 record is in the wrong annual source member"
        );
        let ordinal = record["record_ordinal"]
            .as_u64()
            .context("PHC19 record ordinal missing")?;
        ensure!(
            ordinal > 0
                && ordinals.insert((member.to_string(), ordinal))
                && record["physical_line_end"]
                    .as_u64()
                    .is_some_and(|line| line > ordinal)
                && is_hash(&record["original_record_sha256"]),
            "invalid/duplicate PHC19 source provenance"
        );
        ensure!(
            text(raw, "Code")? == "MBS"
                && text(raw, "DataSource")? == "Medicare Benefits Schedule"
                && text(raw, "Name")? == SOURCE_NAME
                && text(raw, "Worksheet")? == "Table 3"
                && text(raw, "GeographicUnit")? == "SA3"
                && text(raw, "ServiceLevel")? == "Level 1"
                && text(raw, "Service")? == "GP attendances (total)"
                && text(raw, "DemographicGroup")? == "All persons",
            "unqualified PHC19 source identity, table, service or subgroup"
        );
        let code = text(raw, "GeographicCode")?;
        let area = areas
            .get(code)
            .context("PHC19 row is outside the native area selection")?;
        ensure!(
            area["area_name"] == text(raw, "GeographicAreaName")?,
            "PHC19 publisher area name does not match the canonical SA3 key"
        );
        let measure = text(raw, "MeasureName")?;
        ensure!(
            [COUNT, CRUDE, ERP].contains(&measure),
            "unqualified PHC19 measure"
        );
        numeric(raw, measure != CRUDE)?;
        ensure!(
            cells
                .entry((code.into(), label.into()))
                .or_default()
                .insert(measure.into(), record.clone())
                .is_none(),
            "duplicate PHC19 area/period/measure cell"
        );
    }
    ensure!(
        cells.len() == areas.len() * 2 && !areas.is_empty(),
        "PHC19 two-year area grid is incomplete"
    );
    for code in areas.keys() {
        for (_, year, _, _) in MEMBERS {
            let cell = cells
                .get(&(code.clone(), year.into()))
                .context("missing PHC19 area/year")?;
            ensure!(
                cell.len() == 3
                    && [COUNT, CRUDE, ERP]
                        .iter()
                        .all(|name| cell.contains_key(*name)),
                "missing PHC19 count, rate or ERP companion"
            );
            let rate = numeric(&cell[CRUDE]["values"], false)?;
            let denominator = numeric(&cell[ERP]["values"], true)?;
            ensure!(
                rate.0.is_null() || denominator.0.as_f64().is_none_or(|n| n > 0.0),
                "published PHC19 rate has a zero ERP denominator"
            );
        }
    }
    Ok(cells)
}

fn extract_source(ctx: &Context, asset: &Asset, p: &Parameters) -> Result<Value> {
    ensure!(
        asset.receipt["native_geography"] == "SA3:ASGS2021"
            && asset.receipt["source_crs"].is_null(),
        "PHC19 outcomes require nonspatial native SA3:ASGS2021 support"
    );
    let synthetic = asset.receipt["access_status"] == "synthetic";
    if !synthetic {
        ensure!(
            asset.receipt["source_id"] == "AIHW_PHC19_GP_2023_2025"
                && asset.receipt["sha256"] == RELEASE_SHA
                && asset.receipt["terms_sha256"] == TERMS_SHA,
            "unqualified PHC19 release or terms bytes; review a new immutable source explicitly"
        );
        let terms = asset
            .terms_path
            .as_ref()
            .context("public PHC19 source requires its original terms snapshot")?;
        ensure!(
            sha256_file(&asset.path)? == RELEASE_SHA && sha256_file(terms)? == TERMS_SHA,
            "PHC19 original source or terms bytes differ from the qualified receipt"
        );
        ensure!(
            asset.receipt["licence_url"] == "https://creativecommons.org/licenses/by/4.0/"
                && asset.receipt["licence_name"]
                    == "Creative Commons Attribution 4.0 International"
                && asset.receipt["reuse_status"] == "permitted"
                && asset.receipt["redistribution_status"] == "permitted",
            "PHC19 receipt contradicts the separately qualified source-specific rights"
        );
        ensure!(
            asset.receipt["observed_start"] == "2023-07-01T00:00:00Z"
                && asset.receipt["observed_end"] == "2025-07-01T00:00:00Z"
                && asset.receipt["published_at"].is_null(),
            "PHC19 receipt dates contradict service financial years or invent a publication instant"
        );
    }
    let request = json!({"archive":asset.path,"area_codes":p.area_codes,"max_selected_rows":p.max_selected_rows});
    let extracted = contracts::parse_json(&run_tool(
        ctx.tool("python3")?,
        &[
            "-I".into(),
            "-B".into(),
            ctx.tool("medicare-source-extract")?
                .to_string_lossy()
                .into_owned(),
        ],
        Some(&serde_json::to_vec(&request)?),
    )?)?;
    ensure!(
        extracted["format"] == "aihw_phc19_cp1252_csv_v1"
            && extracted["encoding"] == "cp1252"
            && extracted["selection"]["area_codes"] == json!(p.area_codes)
            && extracted["selection"]["max_selected_rows"] == json!(p.max_selected_rows),
        "PHC19 extraction format or selection differs from the request"
    );
    let members = extracted["members"]
        .as_array()
        .context("PHC19 source members absent")?;
    ensure!(members.len() == 2, "PHC19 requires both annual members");
    let mut total = 0;
    for (member, (name, year, hash, bytes)) in members.iter().zip(MEMBERS) {
        let records = member["source_record_count"]
            .as_u64()
            .context("PHC19 source record count absent")?;
        ensure!(
            member["member"] == name
                && member["year"] == year
                && records > 0
                && is_hash(&member["member_sha256"])
                && is_hash(&member["header_sha256"]),
            "invalid PHC19 source member identity"
        );
        if !synthetic {
            ensure!(
                member["member_sha256"] == hash
                    && member["member_bytes"] == bytes
                    && records == 371_212,
                "PHC19 annual member bytes or complete record count changed"
            );
        }
        total += records;
    }
    ensure!(
        extracted["source_record_count"] == total
            && extracted["metadata_member"] == "aihw-phc-019-csv-file-metadata.xlsx"
            && extracted["readme_member"] == "aihw-phc-019-csv-file-readme.txt",
        "PHC19 source inventory is incomplete"
    );
    if !synthetic {
        ensure!(
            extracted["metadata_sha256"] == METADATA_SHA
                && extracted["readme_sha256"] == README_SHA,
            "PHC19 embedded metadata/readme changed"
        );
    }
    Ok(extracted)
}

fn put_numeric(row: &mut Map<String, Value>, name: &str, pair: (Value, &str)) {
    row.insert(name.into(), pair.0);
    row.insert(format!("{name}_status"), json!(pair.1));
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p = parameters(&ctx.job.parameters)?;
    let asset = ctx.asset("outcomes_original")?.clone();
    let synthetic = asset.receipt["access_status"] == "synthetic";
    let source = text(&asset.receipt, "source_release_id")?.to_string();
    let mut areas = BTreeMap::new();
    for code in &p.area_codes {
        let found: Vec<_> = contracts::rows(&ctx.bundle, "area")
            .iter()
            .filter(|row| {
                row["area_type"] == "SA3"
                    && row["area_code"] == *code
                    && row["geography_version"] == "ASGS2021"
            })
            .collect();
        ensure!(
            found.len() == 1,
            "PHC19 import requires one canonical SA3/ASGS2021 area for {code}"
        );
        areas.insert(code.clone(), found[0].clone());
    }
    let extracted = extract_source(ctx, &asset, &p)?;
    let records = extracted["rows"]
        .as_array()
        .context("PHC19 extracted records absent")?;
    ensure!(
        records.len() <= p.max_selected_rows && extracted["selected_record_count"] == records.len(),
        "PHC19 selected record bound/count mismatch"
    );
    let cells = admit_cells(records, &areas)?;
    let members = extracted["members"].as_array().unwrap();
    let mut output = Vec::new();
    let mut links = Vec::new();
    for ((code, label), cell) in &cells {
        let (year, start, end) = period(label)?;
        let count_record = &cell[COUNT];
        let erp_record = &cell[ERP];
        let numerator = numeric(&count_record["values"], true)?;
        let denominator = numeric(&erp_record["values"], true)?;
        for kind in &p.measure_types {
            let name = if kind == "count" { COUNT } else { CRUDE };
            let record = &cell[name];
            let measure = numeric(&record["values"], kind == "count")?;
            let member = members
                .iter()
                .find(|m| m["member"] == record["member"])
                .unwrap();
            let suppressed = [measure.1, numerator.1, denominator.1].contains(&"suppressed");
            let mut row = ctx.row("outcome_panel", Some(&source))?;
            for (field, value) in [
                ("area_type", json!("SA3")),
                ("area_code", json!(code)),
                ("geography_version", json!("ASGS2021")),
                ("outcome_id", json!(OUTCOME)),
                ("outcome_definition_version", json!(DEFINITION)),
                ("measure_type", json!(kind)),
                ("subgroup_id", json!("all_persons")),
                ("period_start", json!(start)),
                ("period_end", json!(end)),
                ("period_type", json!("financial_year")),
                ("date_precision", json!("year")),
                ("source_period_label", json!(label)),
                ("observation_window_type", json!("annual")),
                ("window_dependency", json!("nonoverlapping")),
                (
                    "value_unit",
                    json!(if kind == "count" {
                        "services"
                    } else {
                        "services_per_100_persons"
                    }),
                ),
                ("numerator_unit", json!("services")),
                ("denominator_unit", json!("persons")),
                ("reference_population_id", Value::Null),
                (
                    "item_definition_version",
                    json!("MBS_2025-07-01_AIHW_PHC19_GP_total"),
                ),
                ("native_support", json!(format!("SA3/{code}/ASGS2021"))),
                (
                    "source_revision",
                    json!("PHC19_report_updated_2026-03-26_2023_2025"),
                ),
                (
                    "suppression_reason",
                    if suppressed {
                        json!(
                            "Publisher n.p.: suppressed source components remain null; no reconstruction"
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
                    (json!(100.0), "observed")
                },
            );
            let provenance = json!({
                "member":record["member"],"member_sha256":member["member_sha256"],
                "record_ordinal":record["record_ordinal"],"physical_line_end":record["physical_line_end"],
                "original_record_sha256":record["original_record_sha256"],"original_period_label":label,
                "native_measure_name":name,"native_service":"GP attendances (total)","native_service_level":"Level 1",
                "native_demographic_group":"All persons","publisher_flag":record["values"]["Flag"],
                "publisher_flag_explanation":record["values"]["FlagExplanation"],
                "numerator_record_ordinal":count_record["record_ordinal"],"numerator_original_record_sha256":count_record["original_record_sha256"],
                "numerator_flag":count_record["values"]["Flag"],
                "denominator_record_ordinal":erp_record["record_ordinal"],"denominator_original_record_sha256":erp_record["original_record_sha256"],
                "denominator_flag":erp_record["values"]["Flag"],"denominator_reference_date":format!("{year}-06-30"),
                "denominator_revision":if year == 2023 { "revised" } else { "preliminary" },
                "period_basis":"financial year of service rendered",
                "report_updated_date":"2026-03-26","publisher_index_result_date":"2025-03-19",
                "patient_geography_basis":"Medicare enrolment postcode on the last claim processed in the reporting year, population-concorded by AIHW to SA3-2021",
                "geographic_counts_rounded":true,"rate_recomputed":false,"synthetic":synthetic});
            row.insert("source_record".into(), provenance.clone());
            links.push(json!({"area_code":code,"period_start":start,"period_end":end,"subgroup_id":"all_persons",
                "measure_type":kind,"outcome_id":OUTCOME,"outcome_definition_version":DEFINITION,"source_record":provenance}));
            output.push(Value::Object(row));
        }
    }
    let diagnostics = json!({"adapter":ADAPTER,"source_release_id":source,"outcome_id":OUTCOME,
        "outcome_definition_version":DEFINITION,"source_record_count":extracted["source_record_count"],
        "selected_source_record_count":records.len(),"outcome_rows":output.len(),"area_codes":p.area_codes,
        "subgroup":"all_persons","measure_types":p.measure_types,"source_members":extracted["members"],
        "metadata_sha256":extracted["metadata_sha256"],"readme_sha256":extracted["readme_sha256"],
        "synthetic":synthetic,"source_support":"SA3:ASGS2021","period_basis":"financial year of service rendered",
                "report_updated_date":"2026-03-26","publisher_index_result_date":"2025-03-19",
        "annual_windows_overlap":false,"statistical_independence_established":false,
        "rates_recomputed":false,"unpublished_variance_imputed":false,"telehealth_modality_cross_tab":false,
        "analytical_panel_qualified":false,"causal_estimate_available":false,
        "licence_attribution":"Based on Australian Institute of Health and Welfare material.",
        "limitations":[
            "Services are not unique patients; GP totals are not a telephone/video/in-person cross-tab.",
            "Medicare enrolment postcode may not be current residence and is not provider location.",
            "Population-concorded geographic counts and denominators are estimated; published rounding and suppression are retained.",
            "SA3 rates are crude; no age-standardised or unpublished uncertainty measures are inferred.",
            "Beginning-of-year ERP is revised for 2023 and preliminary for 2024.",
            "The source index date, older metadata strings and README names/header order are retained as documented publisher discrepancies.",
            "Import does not establish infrastructure timing, valid controls, statistical independence or a causal effect."]});
    fs::write(
        ctx.output.join("source-selection.json"),
        serde_json::to_vec_pretty(&extracted)?,
    )?;
    fs::write(
        ctx.output.join("source-record-links.json"),
        serde_json::to_vec_pretty(&links)?,
    )?;
    ctx.write_table("outcome_panel", output)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn measure(value: &str, flag: &str, explanation: &str) -> Value {
        json!({"MeasureValue":value,"Flag":flag,"FlagExplanation":explanation})
    }

    fn fixture() -> (Vec<Value>, BTreeMap<String, Value>) {
        let mut records = Vec::new();
        for (year, member) in [
            ("2023-24", "aihw-phc-19-csv_file_2324.csv"),
            ("2024-25", "aihw-phc-19-csv_file_2425.csv"),
        ] {
            for (index, (name, value)) in [(COUNT, "1,003"), (CRUDE, "100.29"), (ERP, "1000")]
                .into_iter()
                .enumerate()
            {
                records.push(json!({"member":member,"record_ordinal":index+1,
                    "physical_line_end":index+2,"original_record_sha256":"a".repeat(64),
                    "values":{"Code":"MBS","DataSource":"Medicare Benefits Schedule",
                    "Name":"Medicare-subsidised GP, allied health and specialist health care across local areas: 2017-18 to 2024-25",
                    "Worksheet":"Table 3","Year":year,"StateTerritory":"Qld",
                    "GeographicUnit":"SA3","GeographicCode":"90001","GeographicAreaName":"Synthetic North",
                    "GeographicGroup":"Outer Regional","ServiceLevel":"Level 1",
                    "Service":"GP attendances (total)","MeasureName":name,
                    "DemographicGroup":"All persons","MeasureValue":value,"Flag":"","FlagExplanation":""}}));
            }
        }
        (
            records,
            BTreeMap::from([("90001".into(), json!({"area_name":"Synthetic North"}))]),
        )
    }

    #[test]
    fn published_service_counts_and_erp_are_estimated_not_person_counts() {
        assert_eq!(
            numeric(&measure("1,003", "", ""), true).unwrap(),
            (json!(1003.0), "estimated")
        );
        assert_eq!(
            numeric(&measure("100.29", "", ""), false).unwrap(),
            (json!(100.29), "estimated")
        );
        assert_eq!(
            numeric(&measure("0", "", ""), true).unwrap(),
            (json!(0.0), "estimated")
        );
    }

    #[test]
    fn suppression_and_unavailable_services_never_become_zero() {
        assert_eq!(
            numeric(&measure("", "n.p.", "Not provided"), true).unwrap(),
            (Value::Null, "suppressed")
        );
        assert_eq!(
            numeric(
                &measure("", "n.a.", "Not applicable - service not available"),
                false
            )
            .unwrap(),
            (Value::Null, "not_applicable")
        );
        assert!(numeric(&measure("0", "n.p.", "Not provided"), true).is_err());
        assert!(numeric(&measure("", "", ""), true).is_err());
        assert!(numeric(&measure("", "n.p.", "Not published"), true).is_err());
    }

    #[test]
    fn ambiguous_or_unsafe_numeric_tokens_are_refused() {
        for value in [
            "1,00",
            "1,0000",
            ",123",
            "123,",
            "1,,000",
            "NaN",
            "inf",
            "1e3",
            "-1",
            "+1",
            " 1",
            "1 ",
            "1%",
            "9007199254740993",
        ] {
            assert!(numeric(&measure(value, "", ""), true).is_err(), "{value}");
        }
        assert!(numeric(&measure("3.5", "", ""), true).is_err());
        for flag in ["*", "#", "..", "unknown"] {
            assert!(numeric(&measure("100", flag, ""), false).is_err());
        }
    }

    #[test]
    fn periods_are_service_financial_years_with_exclusive_ends() {
        assert_eq!(
            period("2023-24").unwrap(),
            (
                2023,
                "2023-07-01T00:00:00Z".into(),
                "2024-07-01T00:00:00Z".into()
            )
        );
        assert_eq!(period("2024-25").unwrap().2, "2025-07-01T00:00:00Z");
        for label in ["2022-23", "2025-26", "2023-25", "2023–24", "2023/24"] {
            assert!(period(label).is_err());
        }
    }

    #[test]
    fn complete_native_grid_retains_published_rate_and_distinct_companions() {
        let (records, areas) = fixture();
        let cells = admit_cells(&records, &areas).unwrap();
        assert_eq!(cells.len(), 2);
        let cell = &cells[&("90001".into(), "2023-24".into())];
        assert_eq!(cell[CRUDE]["values"]["MeasureValue"], "100.29");
        assert_eq!(cell[COUNT]["values"]["MeasureValue"], "1,003");
        assert_eq!(cell[ERP]["values"]["MeasureValue"], "1000");
    }

    #[test]
    fn missing_duplicate_and_cross_year_cells_are_refused() {
        let (records, areas) = fixture();
        for index in 0..records.len() {
            let mut missing = records.clone();
            missing.remove(index);
            assert!(admit_cells(&missing, &areas).is_err());
        }
        let mut duplicated = records.clone();
        duplicated.push(records[0].clone());
        assert!(admit_cells(&duplicated, &areas).is_err());
        let mut wrong_member = records.clone();
        wrong_member[0]["member"] = json!("aihw-phc-19-csv_file_2425.csv");
        assert!(admit_cells(&wrong_member, &areas).is_err());
    }

    #[test]
    fn source_identity_and_native_support_are_not_inferred() {
        let (records, areas) = fixture();
        for (field, value) in [
            ("Code", "PPH"),
            ("DataSource", "Health.gov"),
            ("Name", "Other release"),
            ("Worksheet", "Table 2"),
            ("GeographicUnit", "PHN"),
            ("GeographicCode", "90002"),
            ("GeographicAreaName", "Other name"),
            ("ServiceLevel", "Level 3"),
            ("Service", "GP Telehealth (patient-end support)"),
            ("DemographicGroup", "Females"),
            ("MeasureName", "No. patients"),
        ] {
            let mut changed = records.clone();
            changed[0]["values"][field] = json!(value);
            assert!(admit_cells(&changed, &areas).is_err(), "{field}");
        }
    }
}
