//! The bounded 2021 ABS workbook/DataPack mappings and transparent allocation.
use crate::{
    contracts,
    geography::{code_filter, codes, text_parameter},
    runtime::{Context, run_tool, sql_ident},
};
use anyhow::{Context as _, Result, bail, ensure};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Debug, PartialEq)]
struct Cell {
    value: Option<f64>,
    status: &'static str,
}
impl Cell {
    fn number(value: f64, status: &'static str) -> Self {
        Self {
            value: Some(value),
            status,
        }
    }
    fn missing(status: &'static str) -> Self {
        Self {
            value: None,
            status,
        }
    }
}
fn numeric(text: &str, integer: bool) -> Result<Cell> {
    match text.trim() {
        "" => Ok(Cell::missing("unknown")),
        ".." => Ok(Cell::missing("not_applicable")),
        "np" => Ok(Cell::missing("suppressed")),
        v => {
            if integer {
                let n: i64 = v
                    .parse()
                    .with_context(|| format!("count must be exact integer text: {v:?}"))?;
                ensure!(
                    (0..=9_007_199_254_740_991).contains(&n),
                    "bounded count exceeds exact DOUBLE integer range"
                );
                return Ok(Cell::number(n as f64, "observed"));
            }
            let n: f64 = v
                .parse()
                .with_context(|| format!("unrecognised ABS numeric cell {v:?}"))?;
            ensure!(
                n.is_finite() && n >= 0.0,
                "invalid nonnegative numeric cell"
            );
            Ok(Cell::number(n, "observed"))
        }
    }
}
fn sum(values: &[Cell]) -> Cell {
    if let Some(missing) = values.iter().find(|v| v.value.is_none()) {
        return Cell::missing(missing.status);
    }
    Cell::number(values.iter().map(|v| v.value.unwrap()).sum(), "estimated")
}
fn ratio(numerator: &Cell, denominator: &Cell) -> Result<Cell> {
    let Some(n) = numerator.value else {
        return Ok(Cell::missing(numerator.status));
    };
    let Some(d) = denominator.value else {
        return Ok(Cell::missing(denominator.status));
    };
    if d == 0.0 {
        return Ok(Cell::missing("not_applicable"));
    }
    ensure!(
        n <= d,
        "published/derived numerator exceeds its stated denominator; do not silently cap a perturbed count"
    );
    Ok(Cell::number(n / d, "estimated"))
}
type Record = BTreeMap<String, String>;
fn csv_records(text: &str) -> Result<Vec<Record>> {
    let mut reader = csv::ReaderBuilder::new().from_reader(text.as_bytes());
    let headers = reader.headers()?.clone();
    let mut unique = BTreeSet::new();
    ensure!(
        headers.iter().all(|s| unique.insert(s.to_string())),
        "duplicate CSV field name"
    );
    reader
        .records()
        .map(|r| {
            Ok(headers
                .iter()
                .zip(r?.iter())
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect())
        })
        .collect()
}
fn native_rows(ctx: &Context, path: &str, sql: &str, workbook: bool) -> Result<Vec<Record>> {
    let mut args = vec!["-f".into(), "CSV".into(), "/vsistdout/".into(), path.into()];
    args.extend([
        "-if".into(),
        if workbook {
            "XLSX".into()
        } else {
            "CSV".into()
        },
    ]);
    if workbook {
        args.extend([
            "-oo".into(),
            "HEADERS=DISABLE".into(),
            "-oo".into(),
            "FIELD_TYPES=STRING".into(),
        ]);
    }
    args.extend([
        "-dialect".into(),
        "SQLITE".into(),
        "-sql".into(),
        sql.into(),
    ]);
    csv_records(&run_tool(ctx.tool("ogr2ogr")?, &args, None)?)
}
fn selected_records(
    rows: Vec<Record>,
    selected: &BTreeSet<String>,
    code_column: &str,
) -> Result<BTreeMap<String, Record>> {
    let mut out = BTreeMap::new();
    for row in rows {
        let code = row
            .get(code_column)
            .context("source code column missing")?
            .clone();
        ensure!(
            selected.contains(&code),
            "unselected area appeared in native read"
        );
        ensure!(
            out.insert(code.clone(), row).is_none(),
            "duplicate source code {code}"
        );
    }
    ensure!(
        out.keys().cloned().collect::<BTreeSet<_>>() == *selected,
        "one or more requested areas are missing from the source selection"
    );
    Ok(out)
}
fn cell(row: &Record, column: &str) -> Result<Cell> {
    numeric(
        row.get(column)
            .with_context(|| format!("required ABS field {column} missing"))?,
        true,
    )
}
fn fill_area(
    value: &mut serde_json::Map<String, Value>,
    area_type: &str,
    code: &str,
    version: &str,
) {
    value.extend(
        json!({"area_type":area_type,"area_code":code,"geography_version":version})
            .as_object()
            .unwrap()
            .clone(),
    );
}
fn period(value: &mut serde_json::Map<String, Value>) {
    value.extend(
        json!({"reference_period":"2021-08-10","period_type":"day","date_precision":"day"})
            .as_object()
            .unwrap()
            .clone(),
    );
}
fn population(
    ctx: &Context,
    source: Option<&str>,
    area_type: &str,
    code: &str,
    version: &str,
    count: &Cell,
) -> Result<Value> {
    let mut row = ctx.row("population", source)?;
    fill_area(&mut row, area_type, code, version);
    period(&mut row);
    row.extend(json!({"population_concept":"usual_resident_persons","source_count":count.value.map(|v|v as i64),
        "source_count_status":count.status,"value_status":count.status,"population_estimate":null,
        "population_estimate_status":"not_applicable","allocation_method":null}).as_object().unwrap().clone());
    Ok(Value::Object(row))
}
#[allow(clippy::too_many_arguments)]
fn covariate(
    ctx: &Context,
    source: Option<&str>,
    area_type: &str,
    code: &str,
    version: &str,
    id: &str,
    value: &Cell,
    numerator: &Cell,
    denominator: &Cell,
    unit: &str,
    support: &str,
    definition: &str,
) -> Result<Value> {
    let mut row = ctx.row("covariate", source)?;
    fill_area(&mut row, area_type, code, version);
    period(&mut row);
    row.extend(json!({"variable_id":id,"stratum_id":"all","value":value.value,"value_status":value.status,
        "numerator":numerator.value,"numerator_status":numerator.status,"denominator":denominator.value,"denominator_status":denominator.status,
        "unit":unit,"native_support":support,"definition_version":definition}).as_object().unwrap().clone());
    Ok(Value::Object(row))
}

fn mesh_blocks(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("covariates")?.clone();
    ensure!(
        asset
            .path
            .extension()
            .is_some_and(|e| e.eq_ignore_ascii_case("xlsx")),
        "Mesh Block counts require a self-contained XLSX asset"
    );
    let p = ctx.job.parameters.clone();
    let selected = codes(&p, "area_codes")?;
    ensure!(
        text_parameter(&p, "area_type")? == "MB",
        "Mesh Block counts require MB geography"
    );
    let sheets = p["sheets"]
        .as_array()
        .context("explicit workbook sheets required")?;
    ensure!(
        !sheets.is_empty() && sheets.len() <= 20,
        "bounded workbook sheet selection required"
    );
    let mut records = Vec::new();
    for sheet in sheets {
        let sheet = sheet.as_str().context("sheet name must be TEXT")?;
        let sql = format!(
            "SELECT Field1 AS code,Field4 AS dwellings,Field5 AS persons FROM {} WHERE {}",
            sql_ident(sheet),
            code_filter("Field1", &selected)
        );
        records.extend(native_rows(ctx, &asset.path.to_string_lossy(), &sql, true)?);
    }
    let records = selected_records(records, &selected, "code")?;
    let mut populations = Vec::new();
    let mut covariates = Vec::new();
    let missing = Cell::missing("not_applicable");
    for (code, row) in records {
        populations.push(population(
            ctx,
            asset.receipt["source_release_id"].as_str(),
            "MB",
            &code,
            "ASGS2021",
            &cell(&row, "persons")?,
        )?);
        let dwellings = cell(&row, "dwellings")?;
        covariates.push(covariate(
            ctx,
            asset.receipt["source_release_id"].as_str(),
            "MB",
            &code,
            "ASGS2021",
            "dwellings",
            &dwellings,
            &missing,
            &missing,
            "dwellings",
            "MB:ASGS2021:all_dwellings",
            "ABS_Mesh_Block_Counts_2021",
        )?);
    }
    let n = populations.len();
    ctx.write_table("population", populations)?;
    ctx.write_table("covariate", covariates)?;
    Ok(
        json!({"adapter":"abs_mesh_block_counts_2021","areas":n,"population_concept":"usual residents",
        "zero_rule":"observed zero retained; zero denominator rates are not applicable","missing_markers":{"":"unknown","..":"not_applicable","np":"suppressed"}}),
    )
}

fn gcp_records(
    ctx: &Context,
    path: &str,
    state: &str,
    table: &str,
    columns: &[&str],
    selected: &BTreeSet<String>,
) -> Result<BTreeMap<String, Record>> {
    let filename = format!("2021Census_{table}_{state}_SA2");
    let member =
        format!("/vsizip/{path}/2021 Census GCP Statistical Area 2 for {state}/{filename}.csv");
    let sql = format!(
        "SELECT {} FROM {} WHERE {}",
        std::iter::once("SA2_CODE_2021")
            .chain(columns.iter().copied())
            .map(sql_ident)
            .collect::<Vec<_>>()
            .join(","),
        sql_ident(&filename),
        code_filter("SA2_CODE_2021", selected)
    );
    selected_records(
        native_rows(ctx, &member, &sql, false)?,
        selected,
        "SA2_CODE_2021",
    )
}
fn gcp(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("covariates")?.clone();
    ensure!(
        asset
            .path
            .extension()
            .is_some_and(|e| e.eq_ignore_ascii_case("zip")),
        "GCP mapping requires a self-contained ZIP asset"
    );
    let p = ctx.job.parameters.clone();
    ensure!(
        text_parameter(&p, "area_type")? == "SA2",
        "first DataPack mapping is SA2 only"
    );
    let selected = codes(&p, "area_codes")?;
    let state = p["state"].as_str().unwrap_or("QLD");
    ensure!(
        ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "OT"].contains(&state),
        "unsupported DataPack state code"
    );
    let path = asset.path.to_string_lossy();
    let g01 = gcp_records(
        ctx,
        &path,
        state,
        "G01",
        &["Tot_P_P", "Age_65_74_yr_P", "Age_75_84_yr_P", "Age_85ov_P"],
        &selected,
    )?;
    let g18 = gcp_records(
        ctx,
        &path,
        state,
        "G18",
        &[
            "P_Tot_Need_for_assistance",
            "P_Tot_Need_for_assistance_ns",
            "P_Tot_Tot",
        ],
        &selected,
    )?;
    let g20a = gcp_records(
        ctx,
        &path,
        state,
        "G20A",
        &["P_1m_cond_Tot_Tot", "P_cond_NS_Tot"],
        &selected,
    )?;
    let g20b = gcp_records(ctx, &path, state, "G20B", &["P_Tot_Tot"], &selected)?;
    let g27 = gcp_records(
        ctx,
        &path,
        state,
        "G27B",
        &[
            "P_LonePsn_65_74",
            "P_LonePsn_75_84",
            "P_LonePsn_85ov",
            "P_Tot_Tot",
        ],
        &selected,
    )?;
    let mut populations = Vec::new();
    let mut covariates = Vec::new();
    let missing = Cell::missing("not_applicable");
    for code in &selected {
        let total = cell(&g01[code], "Tot_P_P")?;
        populations.push(population(
            ctx,
            asset.receipt["source_release_id"].as_str(),
            "SA2",
            code,
            "ASGS2021",
            &total,
        )?);
        let older = sum(&[
            cell(&g01[code], "Age_65_74_yr_P")?,
            cell(&g01[code], "Age_75_84_yr_P")?,
            cell(&g01[code], "Age_85ov_P")?,
        ]);
        let assistance = cell(&g18[code], "P_Tot_Need_for_assistance")?;
        let assistance_total = cell(&g18[code], "P_Tot_Tot")?;
        let chronic = cell(&g20a[code], "P_1m_cond_Tot_Tot")?;
        let chronic_total = cell(&g20b[code], "P_Tot_Tot")?;
        let alone = sum(&[
            cell(&g27[code], "P_LonePsn_65_74")?,
            cell(&g27[code], "P_LonePsn_75_84")?,
            cell(&g27[code], "P_LonePsn_85ov")?,
        ]);
        let private_total = cell(&g27[code], "P_Tot_Tot")?;
        for (id, n, d, support, definition) in [
            (
                "age_65_plus",
                older,
                total.clone(),
                "SA2:ASGS2021:persons",
                "ABS_Census2021_GCP_G01_R2",
            ),
            (
                "core_activity_assistance",
                assistance,
                assistance_total,
                "SA2:ASGS2021:persons_including_not_stated",
                "ABS_Census2021_GCP_G18_R2",
            ),
            (
                "one_or_more_long_term_conditions",
                chronic,
                chronic_total,
                "SA2:ASGS2021:persons_including_not_stated",
                "ABS_Census2021_GCP_G20_R2",
            ),
            (
                "age_65_plus_living_alone",
                alone,
                private_total,
                "SA2:ASGS2021:persons_in_occupied_private_dwellings",
                "ABS_Census2021_GCP_G27_R2",
            ),
        ] {
            covariates.push(covariate(
                ctx,
                asset.receipt["source_release_id"].as_str(),
                "SA2",
                code,
                "ASGS2021",
                &format!("{id}_count"),
                &n,
                &missing,
                &missing,
                "persons",
                support,
                definition,
            )?);
            covariates.push(covariate(
                ctx,
                asset.receipt["source_release_id"].as_str(),
                "SA2",
                code,
                "ASGS2021",
                &format!("{id}_share"),
                &ratio(&n, &d)?,
                &n,
                &d,
                "fraction",
                support,
                definition,
            )?);
        }
        for (id, n, definition) in [
            (
                "assistance_not_stated_count",
                cell(&g18[code], "P_Tot_Need_for_assistance_ns")?,
                "ABS_Census2021_GCP_G18_R2",
            ),
            (
                "long_term_condition_not_stated_count",
                cell(&g20a[code], "P_cond_NS_Tot")?,
                "ABS_Census2021_GCP_G20_R2",
            ),
        ] {
            covariates.push(covariate(
                ctx,
                asset.receipt["source_release_id"].as_str(),
                "SA2",
                code,
                "ASGS2021",
                id,
                &n,
                &missing,
                &missing,
                "persons",
                "SA2:ASGS2021:persons",
                definition,
            )?);
        }
    }
    let n = covariates.len();
    ctx.write_table("population", populations)?;
    ctx.write_table("covariate", covariates)?;
    Ok(
        json!({"adapter":"abs_2021_gcp_sa2","areas":selected.len(),"covariates":n,
        "chronic_condition_rule":"published one-or-more total; overlapping diagnoses are not summed",
        "household_denominator":"G27 persons in occupied private dwellings, not the G01 population",
        "not_stated_rule":"published not-stated category counts remain observed counts",
        "perturbation":"components may not sum to published totals; derived sums and fractions are estimated"}),
    )
}

fn decile(text: &str) -> Result<Option<u8>> {
    if text.trim().is_empty() || text.trim() == ".." {
        return Ok(None);
    }
    let n: u8 = text.parse().context("decile is not an integer")?;
    ensure!((1..=10).contains(&n), "decile must be 1..10");
    Ok(Some(n))
}
fn seifa(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("covariates")?.clone();
    ensure!(
        asset
            .path
            .extension()
            .is_some_and(|e| e.eq_ignore_ascii_case("xlsx")),
        "SEIFA mapping requires a self-contained XLSX asset"
    );
    let p = ctx.job.parameters.clone();
    ensure!(
        text_parameter(&p, "area_type")? == "SA2",
        "first SEIFA workbook mapping is SA2 only"
    );
    let selected = codes(&p, "area_codes")?;
    let sql = format!(
        "SELECT Field1 AS code,Field4 AS score,Field7 AS national_decile,Field12 AS state_decile FROM \"Table 2\" WHERE {}",
        code_filter("Field1", &selected)
    );
    let mut records = BTreeMap::new();
    for r in native_rows(ctx, &asset.path.to_string_lossy(), &sql, true)? {
        let code = r.get("code").context("SEIFA code missing")?.clone();
        ensure!(records.insert(code, r).is_none(), "duplicate SEIFA code");
    }
    // SEIFA explicitly lists areas without an index in Table 6. They are known
    // support with an unavailable score, not invented zero/lowest-decile rows.
    let excluded_sql = format!(
        "SELECT Field1 AS code FROM \"Table 6\" WHERE {}",
        code_filter("Field1", &selected)
    );
    let excluded = native_rows(ctx, &asset.path.to_string_lossy(), &excluded_sql, true)?;
    let excluded: BTreeSet<_> = excluded
        .iter()
        .filter_map(|r| r.get("code").cloned())
        .collect();
    let found: BTreeSet<_> = records
        .keys()
        .cloned()
        .chain(excluded.iter().cloned())
        .collect();
    ensure!(
        found == selected,
        "requested SEIFA area is in neither index nor exclusion table"
    );
    let mut values = Vec::new();
    let mut classes = Vec::new();
    let missing = Cell::missing("not_applicable");
    for code in &selected {
        let record = records.get(code);
        let score = if let Some(record) = record {
            numeric(record.get("score").context("SEIFA score absent")?, false)?
        } else {
            Cell::missing("unknown")
        };
        values.push(covariate(
            ctx,
            asset.receipt["source_release_id"].as_str(),
            "SA2",
            code,
            "ASGS2021",
            "irsd_score",
            &score,
            &missing,
            &missing,
            "index_score",
            "SA2:ASGS2021",
            "ABS_SEIFA_IRSD_2021",
        )?);
        for (column, id) in [
            ("national_decile", "IRSD_NATIONAL_DECILE"),
            ("state_decile", "IRSD_STATE_DECILE"),
        ] {
            let number = record
                .map(|r| decile(r.get(column).context("SEIFA decile column absent")?))
                .transpose()?
                .flatten();
            let mut row = ctx.row(
                "classification",
                asset.receipt["source_release_id"].as_str(),
            )?;
            fill_area(&mut row, "SA2", code, "ASGS2021");
            row.extend(json!({"classification_id":id,"classification_version":"SEIFA2021","class_code":number.map(|n|n.to_string()).unwrap_or("__unknown__".into()),
                "class_label":number.map(|n|format!("{id} {n}")),"assignment_method":"official_native_area_index",
                "assigned_weight":number.map(|_|1.0),"assigned_weight_status":if number.is_some(){"observed"}else{"unknown"},
                "value_status":if number.is_some(){"observed"}else{"unknown"}}).as_object().unwrap().clone());
            classes.push(Value::Object(row));
        }
    }
    ctx.write_table("covariate", values)?;
    ctx.write_table("classification", classes)?;
    Ok(
        json!({"adapter":"abs_seifa2021_sa2_irsd","areas":selected.len(),"excluded_areas":excluded,
        "decile_rule":"published national and state deciles remain distinct; no aggregation or re-ranking"}),
    )
}

fn allocate(ctx: &mut Context) -> Result<Value> {
    let p = ctx.job.parameters.clone();
    let source_type = text_parameter(&p, "source_area_type")?;
    let target_type = text_parameter(&p, "target_area_type")?;
    let target_version = text_parameter(&p, "target_geography_version")?;
    let selected = codes(&p, "source_codes")?;
    let mut counts = BTreeMap::new();
    for row in contracts::rows(&ctx.bundle, "population") {
        if row["area_type"] == source_type
            && row["geography_version"] == "ASGS2021"
            && row["population_concept"] == "usual_resident_persons"
            && row["reference_period"] == "2021-08-10"
        {
            let code = row["area_code"].as_str().unwrap();
            if !selected.contains(code) {
                continue;
            }
            ensure!(
                row["source_count_status"] == "observed",
                "allocation requires observed source counts; suppressed counts stay unavailable"
            );
            counts.insert(
                code.to_string(),
                row["source_count"]
                    .as_i64()
                    .context("source count missing")?,
            );
        }
    }
    ensure!(
        counts.keys().cloned().collect::<BTreeSet<_>>() == selected,
        "allocation source population support is incomplete"
    );
    let mut by_target: BTreeMap<String, f64> = BTreeMap::new();
    let mut weights: BTreeMap<String, f64> = BTreeMap::new();
    let reference = text_parameter(&p, "crosswalk_reference_period")?;
    for row in contracts::rows(&ctx.bundle, "area_crosswalk") {
        let source = row["source_area_code"].as_str().unwrap();
        if !selected.contains(source)
            || row["source_area_type"] != source_type
            || row["source_geography_version"] != "ASGS2021"
            || row["target_area_type"] != target_type
            || row["target_geography_version"] != target_version
            || row["weight_basis"] != "area"
            || row["reference_period"] != reference
        {
            continue;
        }
        let w = row["weight"].as_f64().unwrap();
        *weights.entry(source.to_string()).or_default() += w;
        *by_target
            .entry(row["target_area_code"].as_str().unwrap().to_string())
            .or_default() += counts[source] as f64 * w;
    }
    let mut residual = 0.0;
    let mut total = 0i64;
    for (code, count) in &counts {
        let weight = weights.get(code).copied().unwrap_or(0.0);
        ensure!(weight <= 1.0 + 1e-8, "overallocated source population");
        residual += *count as f64 * (1.0 - weight).max(0.0);
        total = total
            .checked_add(*count)
            .context("population sum overflow")?;
    }
    let allocated: f64 = by_target.values().sum();
    ensure!(
        (allocated + residual - total as f64).abs() <= 1e-6_f64.max(total as f64 * 1e-8),
        "population allocation does not conserve mass"
    );
    let mut rows = Vec::new();
    for (code, estimate) in by_target {
        let mut row = ctx.row("population", None)?;
        fill_area(&mut row, target_type, &code, target_version);
        period(&mut row);
        row.extend(json!({"population_concept":"usual_resident_persons_area_allocated","source_count":null,"source_count_status":"not_applicable",
            "population_estimate":estimate,"population_estimate_status":"estimated","value_status":"estimated",
            "allocation_method":"area_weighted_source_population_uniform_within_source; uncovered mass retained"}).as_object().unwrap().clone());
        rows.push(Value::Object(row));
    }
    ctx.write_table("population", rows)?;
    Ok(
        json!({"source_population":total,"allocated_population":allocated,"uncovered_population":residual,
        "zero_population_sources":counts.values().filter(|&&n|n==0).count(),"rounding":"none; fractional residents remain estimates",
        "assumption":"uniform population within source polygons; this allocation does not add demographic resolution"}),
    )
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        text_parameter(&ctx.job.parameters, "geography_version")? == "ASGS2021",
        "first covariate adapter only qualifies ASGS2021; no inferred 2026 population or SEIFA release"
    );
    if text_parameter(&ctx.job.parameters, "dataset")? != "allocate_population" {
        let native = format!(
            "{}:ASGS2021",
            text_parameter(&ctx.job.parameters, "area_type")?
        );
        ensure!(
            ctx.asset("covariates")?.receipt["native_geography"] == native,
            "covariate support differs from its immutable source receipt"
        );
        ensure!(
            [json!("2021"), json!("2021-08-10")]
                .contains(&ctx.asset("covariates")?.receipt["reference_period"]),
            "covariate source receipt does not identify the qualified 2021 reference"
        );
    }
    if let Some(reference) = ctx.job.parameters.get("reference") {
        ensure!(
            reference.as_str() == Some("2021"),
            "only the verified 2021 TEXT reference is supported"
        );
    }
    match text_parameter(&ctx.job.parameters, "dataset")? {
        "mesh_block_counts" => mesh_blocks(ctx),
        "gcp" => gcp(ctx),
        "seifa" => seifa(ctx),
        "allocate_population" => allocate(ctx),
        other => bail!("unsupported bounded ABS dataset {other}"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn zero_suppressed_unknown_and_inapplicable_are_distinct() {
        assert_eq!(numeric("0", true).unwrap(), Cell::number(0.0, "observed"));
        assert_eq!(numeric("np", true).unwrap(), Cell::missing("suppressed"));
        assert_eq!(numeric("", true).unwrap(), Cell::missing("unknown"));
        assert_eq!(
            numeric("..", true).unwrap(),
            Cell::missing("not_applicable")
        );
        assert!(numeric("NaN", false).is_err());
        assert!(numeric("0.5", true).is_err());
        assert!(numeric("9223372036854775807", true).is_err());
        assert!(numeric("9007199254740992", true).is_err());
    }
    #[test]
    fn fraction_and_zero_denominator_have_known_answers() {
        assert_eq!(
            ratio(
                &Cell::number(80.0, "observed"),
                &Cell::number(100.0, "observed")
            )
            .unwrap(),
            Cell::number(0.8, "estimated")
        );
        assert_eq!(
            ratio(
                &Cell::number(0.0, "observed"),
                &Cell::number(0.0, "observed")
            )
            .unwrap(),
            Cell::missing("not_applicable")
        );
        assert_eq!(
            ratio(
                &Cell::missing("suppressed"),
                &Cell::number(100.0, "observed")
            )
            .unwrap(),
            Cell::missing("suppressed")
        );
    }
    #[test]
    fn missing_components_are_not_zero_filled() {
        assert_eq!(
            sum(&[Cell::number(1.0, "observed"), Cell::missing("suppressed")]),
            Cell::missing("suppressed")
        );
        assert_eq!(
            sum(&[
                Cell::number(65.0, "observed"),
                Cell::number(38.0, "observed"),
                Cell::number(9.0, "observed")
            ])
            .value,
            Some(112.0)
        );
    }
    #[test]
    fn national_and_state_decile_are_independent_values() {
        assert_eq!(decile("5").unwrap(), Some(5));
        assert_eq!(decile("6").unwrap(), Some(6));
        assert!(decile("11").is_err());
        assert_eq!(decile("").unwrap(), None);
    }
    #[test]
    fn csv_does_not_coerce_codes() {
        assert_eq!(
            csv_records("code,value\n00123,0\n").unwrap()[0]["code"],
            "00123"
        );
        assert!(csv_records("code,code\n00123,1\n").is_err());
    }
}
