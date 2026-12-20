//! MBSP funded sites with separately evidenced event dates.
use crate::runtime::{Context, require_self_contained_json_vector, run_tool, sql_literal};
use crate::temporal;
use anyhow::{Context as _, Result, bail, ensure};
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::PathBuf,
};

fn optional<'a>(r: &'a Value, field: &str) -> Option<&'a str> {
    r[field].as_str().map(str::trim).filter(|v| !v.is_empty())
}
fn required<'a>(r: &'a Value, field: &str) -> Result<&'a str> {
    optional(r, field).with_context(|| format!("MBSP requires {field}"))
}
fn exact_date(value: &str) -> Result<temporal::Date> {
    let date = temporal::parse_date(value).context("invalid exact event date")?;
    ensure!(date.to_string() == value, "exact date must use YYYY-MM-DD");
    Ok(date)
}
fn month_interval(year: i32, month: u32) -> Result<(temporal::Date, temporal::Date)> {
    ensure!((1..=9998).contains(&year), "event year out of range");
    let start = temporal::date_from_ymd(year, month, 1).context("invalid event month")?;
    let end = if month == 12 {
        temporal::date_from_ymd(year + 1, 1, 1)
    } else {
        temporal::date_from_ymd(year, month + 1, 1)
    }
    .context("invalid next month")?;
    Ok((start, end))
}
fn completion_month(raw: Option<&str>) -> Option<Value> {
    let raw = raw?;
    let parsed = temporal::completion_month(raw).ok()?;
    let (start, end) = month_interval(parsed.year(), parsed.month() as u32).ok()?;
    Some(json!({"start":start.to_string(),"end":end.to_string(),"date_precision":"month"}))
}

/// Only an explicit named-event record can populate one of the event fields.
fn apply_evidence(row: &mut Map<String, Value>, evidence: &Value) -> Result<()> {
    let event = required(evidence, "event")?;
    ensure!(
        ["award", "construction", "commissioned", "service_start"].contains(&event),
        "unknown intervention event"
    );
    required(evidence, "evidence_url")?;
    let precision = required(evidence, "date_precision")?;
    let field = format!("{event}_date");
    let date = optional(evidence, "date");
    let explicit_start = optional(evidence, "interval_start");
    let explicit_end = optional(evidence, "interval_end");
    ensure!(
        !(date.is_some() && (explicit_start.is_some() || explicit_end.is_some())),
        "event cannot have both exact/partial date and explicit interval"
    );
    let interval = if let Some(start) = explicit_start {
        let end = explicit_end.context("event interval end missing")?;
        ensure!(
            exact_date(end)? > exact_date(start)?,
            "event interval end must follow start"
        );
        ensure!(
            ["day", "month", "year", "unknown"].contains(&precision),
            "unsupported interval precision"
        );
        Some(json!({"event":event,"start":start,"end":end,"date_precision":precision}))
    } else {
        ensure!(explicit_end.is_none(), "event interval start missing");
        let date = date.context("event date or interval is required")?;
        match precision {
            "day" => {
                exact_date(date)?;
                row.insert(field.clone(), json!(date));
                None
            }
            "month" => {
                ensure!(
                    date.is_ascii() && date.len() == 7 && date.as_bytes()[4] == b'-',
                    "month evidence must use YYYY-MM"
                );
                let (start, end) = month_interval(date[..4].parse()?, date[5..].parse()?)?;
                Some(
                    json!({"event":event,"start":start.to_string(),"end":end.to_string(),"date_precision":"month"}),
                )
            }
            "year" => {
                ensure!(date.len() == 4, "year evidence must use YYYY");
                let year: i32 = date.parse()?;
                ensure!((1..=9998).contains(&year), "event year out of range");
                Some(json!({"event":event,"start":format!("{year:04}-01-01"),
                    "end":format!("{:04}-01-01",year+1),"date_precision":"year"}))
            }
            _ => bail!("event precision requires explicit date or interval semantics"),
        }
    };
    if let Some(interval) = interval {
        row.insert(field, Value::Null);
        row.get_mut("date_intervals")
            .and_then(Value::as_array_mut)
            .context("event intervals missing")?
            .push(interval);
    }
    let rank = |p: &str| match p {
        "day" => 0,
        "month" => 1,
        "year" => 2,
        _ => 3,
    };
    // Recompute from the individual events. An explicitly unknown interval
    // must not be mistaken for the initial absence of event evidence and then
    // overwritten by a later exact date for a different event.
    let interval_precisions = row["date_intervals"]
        .as_array()
        .unwrap()
        .iter()
        .map(|i| i["date_precision"].as_str().unwrap_or("unknown"));
    let exact_precisions = [
        "award_date",
        "construction_date",
        "commissioned_date",
        "service_start_date",
    ]
    .into_iter()
    .filter(|field| !row[*field].is_null())
    .map(|_| "day");
    let overall = interval_precisions
        .chain(exact_precisions)
        .max_by_key(|p| rank(p))
        .unwrap_or("unknown")
        .to_owned();
    row.insert("date_precision".into(), json!(overall));
    Ok(())
}
fn vector(ctx: &mut Context) -> Result<PathBuf> {
    let asset = ctx.asset("interventions")?.clone();
    let p = ctx.job.parameters.clone();
    let source = required(&p, "source_crs")?;
    ensure!(
        asset.receipt["source_crs"] == source,
        "MBSP source CRS differs from receipt"
    );
    ensure!(
        matches!(source, "EPSG:7844" | "EPSG:4326"),
        "this bounded MBSP adapter qualifies only GDA2020 and WGS84 ensemble inputs"
    );
    require_self_contained_json_vector(ctx, &asset.path)?;
    let path_literal = sql_literal(&asset.path.to_string_lossy());
    let metadata = ctx.query(&format!("SELECT * FROM ST_Read_Meta({path_literal});"))?;
    let layers = metadata.first().context("MBSP source metadata absent")?["layers"]
        .as_array()
        .context("MBSP source metadata missing")?;
    ensure!(layers.len() == 1, "MBSP adapter requires one source layer");
    let crs = &layers[0]["geometry_fields"][0]["crs"];
    ensure!(
        format!(
            "{}:{}",
            crs["auth_name"].as_str().unwrap_or(""),
            crs["auth_code"].as_str().unwrap_or("")
        ) == source,
        "MBSP native source CRS disagrees with source receipt"
    );
    let bad = ctx.query(&format!(
        "SELECT count(*) AS n FROM ST_Read({path_literal},allowed_drivers:= ['GeoJSON','ESRIJSON']) \
        WHERE geom IS NOT NULL AND (ST_HasZ(geom) OR ST_HasM(geom) OR ST_IsEmpty(geom) OR \
        NOT ST_IsValid(geom) OR ST_GeometryType(geom)<>'POINT');"
    ))?;
    ensure!(
        bad[0]["n"] == 0,
        "MBSP geometry must be a valid 2D point or explicit null"
    );
    let mut args = vec![
        "-if".into(),
        "GeoJSON".into(),
        "-if".into(),
        "ESRIJSON".into(),
        "-f".into(),
        "GPKG".into(),
        "-nln".into(),
        "mbsp_input".into(),
        "-nlt".into(),
        "POINT".into(),
        "-dim".into(),
        "XY".into(),
        "-s_srs".into(),
        source.into(),
        "-t_srs".into(),
        "EPSG:7844".into(),
    ];
    if source != "EPSG:7844" {
        ensure!(
            p["operation_ballpark"] == false,
            "MBSP ballpark operation is not admitted"
        );
        ensure!(
            p["operation_accuracy_m"]
                .as_f64()
                .is_some_and(|x| x.is_finite() && x >= 0.0),
            "MBSP qualified operation accuracy missing"
        );
        let operation = required(&p, "coordinate_operation")?;
        ensure!(
            operation == "+proj=noop" && p["operation_accuracy_m"].as_f64().unwrap() >= 3.0,
            "WGS84 ensemble requires qualified inverse EPSG:8450 noop with at least 3m operation uncertainty; other pipelines/grids are not qualified"
        );
        required(&p, "operation_evidence")?;
        args.extend(["-ct".into(), operation.into()]);
    }
    let path = ctx.output.join("interventions-input.gpkg");
    args.extend([
        path.to_string_lossy().into_owned(),
        asset.path.to_string_lossy().into_owned(),
    ]);
    run_tool(ctx.tool("ogr2ogr")?, &args, None)?;
    ctx.job.parameters["crs_operations"] = json!([{
        "source_crs":source,"target_crs":"EPSG:7844",
        "operation_id":if source=="EPSG:7844"{"identity; source CRS independently inspected"}else{"INVERSE(EPSG):8450; native GDAL explicit +proj=noop; WGS84 ensemble epoch unknown"},
        "accuracy_m":if source=="EPSG:7844"{json!(0.0)}else{p["operation_accuracy_m"].clone()},
        "accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
    }]);
    Ok(path)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.parameters["program"] == "mbsp",
        "only the MBSP adapter is qualified"
    );
    let max = ctx.job.parameters["max_features"]
        .as_u64()
        .unwrap_or(10_000);
    ensure!(
        (1..=100_000).contains(&max),
        "MBSP max_features must be 1..100000"
    );
    let source_asset = ctx.asset("interventions")?.clone();
    let source = required(&source_asset.receipt, "source_release_id")?.to_owned();
    let source_url = required(&source_asset.receipt, "evidence_url")?.to_owned();
    let gpkg = vector(ctx)?;
    let rows = ctx.query(&format!(
        "SELECT MBSP_ID, Round, Grantee, Site_Status, Completion_Date, \
        CASE WHEN geom IS NULL THEN NULL ELSE lower(hex(ST_AsWKB(geom))) END AS geometry \
        FROM ST_Read({}) ORDER BY MBSP_ID LIMIT {};",
        sql_literal(&gpkg.to_string_lossy()),
        max + 1
    ))?;
    ensure!(
        !rows.is_empty() && rows.len() <= max as usize,
        "MBSP empty source or declared bound exceeded"
    );
    let mut records = BTreeMap::new();
    let mut quality = Vec::new();
    for raw in rows {
        let id = required(&raw, "MBSP_ID")?.to_owned();
        ensure!(
            !records.contains_key(&id),
            "duplicate MBSP funded-site identity"
        );
        let mut row = ctx.row("intervention", Some(&source))?;
        row.insert(
            "intervention_id".into(),
            json!(format!("{source}:mbsp:{id}")),
        );
        row.insert("program_id".into(), json!("mbsp"));
        row.insert("funded_site_id".into(), json!(id));
        row.insert("round_id".into(), json!(optional(&raw, "Round")));
        row.insert("status".into(), json!(required(&raw, "Site_Status")?));
        row.insert("status_evidence_url".into(), json!(source_url));
        row.insert("geometry".into(), raw["geometry"].clone());
        row.insert("date_precision".into(), json!("unknown"));
        row.insert("date_intervals".into(), json!([]));
        if let Some(grantee) = optional(&raw, "Grantee")
            && let Some(operator) = ctx.job.parameters["operator_map"].get(grantee)
        {
            ensure!(
                operator.as_str().is_some_and(|s| !s.trim().is_empty()),
                "operator mapping must be explicit text"
            );
            row.insert("operator_id".into(), operator.clone());
        }
        quality.push(json!({"funded_site_id":id,"source_site_status":raw["Site_Status"],
            "source_completion_date":raw["Completion_Date"],"source_completion_month_bounds":completion_month(optional(&raw,"Completion_Date")),
            "completion_is_activation_evidence":false,"position_accuracy_status":"unknown"}));
        records.insert(id, row);
    }
    let mut evidence_receipts = Vec::new();
    if let Some(asset) = ctx.job.assets.iter().find(|a| a.role == "event_evidence") {
        let relation = format!(
            "read_csv({},header=true,all_varchar=true,strict_mode=true)",
            sql_literal(&asset.path.to_string_lossy())
        );
        let evidence = ctx.query(&format!(
            "SELECT * FROM {relation} ORDER BY funded_site_id,event LIMIT {};",
            max * 4 + 1
        ))?;
        ensure!(
            evidence.len() <= max as usize * 4,
            "event evidence exceeds declared bound"
        );
        let allowed = [
            "funded_site_id",
            "event",
            "date",
            "date_precision",
            "interval_start",
            "interval_end",
            "evidence_url",
        ];
        let mut events = BTreeSet::new();
        for event in evidence {
            for key in event.as_object().context("invalid event row")?.keys() {
                ensure!(
                    allowed.contains(&key.as_str()),
                    "unreviewed event evidence field {key}"
                );
            }
            let id = required(&event, "funded_site_id")?.to_owned();
            let name = required(&event, "event")?.to_owned();
            ensure!(
                events.insert((id.clone(), name.clone())),
                "duplicate/conflicting intervention event evidence"
            );
            let row = records
                .get_mut(&id)
                .context("event evidence references an absent funded site")?;
            apply_evidence(row, &event)?;
            evidence_receipts.push(json!({"funded_site_id":id,"event":name,"source_release_id":asset.receipt["source_release_id"],
                "evidence_url":event["evidence_url"],"source_date":event["date"],"date_precision":event["date_precision"]}));
        }
    }
    let rows = records.into_values().map(Value::Object).collect::<Vec<_>>();
    let exact = rows
        .iter()
        .filter(|r| !r["service_start_date"].is_null())
        .count();
    let intervals = rows
        .iter()
        .filter(|r| {
            r["date_intervals"]
                .as_array()
                .unwrap()
                .iter()
                .any(|i| i["event"] == "service_start")
        })
        .count();
    let diagnostics = json!({"program":"mbsp","intervention_count":rows.len(),"exact_service_start_count":exact,
        "interval_service_start_count":intervals,"unknown_service_start_count":rows.len()-exact-intervals,
        "funding_implies_activation":false,"completion_dates_promoted_to_activation":0,
        "date_quality":quality,"event_evidence":evidence_receipts,
        "coordinate_quality":"publisher funded locations; map suitability does not establish metre accuracy"});
    ctx.write_table("intervention", rows)?;
    fs::remove_file(gpkg)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn row() -> Map<String, Value> {
        serde_json::from_value(json!({"award_date":null,"construction_date":null,
        "commissioned_date":null,"service_start_date":null,"date_precision":"unknown","date_intervals":[]})).unwrap()
    }
    fn evidence(event: &str, date: &str, precision: &str) -> Value {
        json!({"event":event,"date":date,
        "date_precision":precision,"interval_start":null,"interval_end":null,"evidence_url":"urn:fixture:evidence"})
    }
    #[test]
    fn award_does_not_supply_activation() {
        let mut r = row();
        apply_evidence(&mut r, &evidence("award", "2020-01-01", "day")).unwrap();
        assert!(r["service_start_date"].is_null());
    }
    #[test]
    fn activation_keeps_its_own_year() {
        let mut r = row();
        apply_evidence(&mut r, &evidence("award", "2020-01-01", "day")).unwrap();
        apply_evidence(&mut r, &evidence("service_start", "2022-06-15", "day")).unwrap();
        assert_eq!(r["service_start_date"], "2022-06-15");
    }
    #[test]
    fn month_remains_an_interval() {
        let mut r = row();
        apply_evidence(&mut r, &evidence("service_start", "2022-11", "month")).unwrap();
        assert!(r["service_start_date"].is_null());
        assert_eq!(r["date_intervals"][0]["start"], "2022-11-01");
        assert_eq!(r["date_intervals"][0]["end"], "2022-12-01");
    }
    #[test]
    fn complete_month_is_not_an_activation_mapping() {
        assert_eq!(
            completion_month(Some("Nov, 2016")).unwrap()["start"],
            "2016-11-01"
        );
        let r = row();
        assert!(r["service_start_date"].is_null());
    }
    #[test]
    fn exact_and_interval_conflict_is_rejected() {
        let mut e = evidence("service_start", "2022-11-01", "day");
        e["interval_start"] = json!("2022-11-01");
        e["interval_end"] = json!("2022-12-01");
        assert!(apply_evidence(&mut row(), &e).is_err());
    }
    #[test]
    fn unknown_interval_precision_survives_other_exact_event() {
        let mut r = row();
        let unknown = json!({"event":"award","date":null,"date_precision":"unknown",
            "interval_start":"2020-01-01","interval_end":"2021-01-01","evidence_url":"urn:fixture:unknown"});
        apply_evidence(&mut r, &unknown).unwrap();
        apply_evidence(&mut r, &evidence("service_start", "2022-06-15", "day")).unwrap();
        assert_eq!(r["date_precision"], "unknown");
        assert_eq!(r["service_start_date"], "2022-06-15");
    }
}
