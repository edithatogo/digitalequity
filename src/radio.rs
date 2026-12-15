//! Technical-only Spectra RRL extracts. These are licence records, not live cells.
use crate::runtime::{Context, run_tool, sql_literal};
use anyhow::{Context as _, Result, ensure};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::PathBuf,
};

const SITE: &[&str] = &[
    "SITE_ID",
    "LATITUDE",
    "LONGITUDE",
    "SITE_PRECISION",
    "STATE",
];
const DEVICE: &[&str] = &[
    "SDD_ID",
    "LICENCE_NO",
    "DEVICE_REGISTRATION_IDENTIFIER",
    "EFL_ID",
    "SITE_ID",
    "DEVICE_TYPE",
    "FREQUENCY",
    "BANDWIDTH",
    "EIRP",
    "EIRP_UNIT",
    "HEIGHT",
    "AZIMUTH",
    "TILT",
    "AUTHORISATION_DATE",
    "SV_ID",
    "SS_ID",
];
const LICENCE: &[&str] = &[
    "LICENCE_NO",
    "LICENCE_TYPE_NAME",
    "LICENCE_CATEGORY_NAME",
    "DATE_ISSUED",
    "DATE_OF_EFFECT",
    "DATE_OF_EXPIRY",
    "STATUS_TEXT",
    "SV_ID",
    "SS_ID",
];
// EPSG:8048 from the pinned native PROJ database. The source precision remains
// separate from the operation's published accuracy; this is not a distortion grid.
const GDA94_OPERATION: &str = "+proj=pipeline +step +proj=axisswap +order=2,1 +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=push +v_3 +step +proj=cart +ellps=GRS80 +step +proj=helmert +x=0.06155 +y=-0.01087 +z=-0.04019 +rx=-0.0394924 +ry=-0.0327221 +rz=-0.0328979 +s=-0.009994 +convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3 +step +proj=unitconvert +xy_in=rad +xy_out=deg +step +proj=axisswap +order=2,1";

fn optional<'a>(r: &'a Value, field: &str) -> Option<&'a str> {
    r[field].as_str().map(str::trim).filter(|v| !v.is_empty())
}
fn required<'a>(r: &'a Value, field: &str) -> Result<&'a str> {
    optional(r, field).with_context(|| format!("RRL requires {field}"))
}
fn number(r: &Value, field: &str) -> Result<Option<f64>> {
    let Some(value) = optional(r, field) else {
        return Ok(None);
    };
    let value: f64 = value
        .parse()
        .with_context(|| format!("invalid RRL numeric {field}"))?;
    ensure!(value.is_finite(), "nonfinite RRL {field}");
    Ok(Some(value))
}
fn power(value: Option<f64>, unit: Option<&str>) -> Result<Option<f64>> {
    let Some(value) = value else { return Ok(None) };
    ensure!(value.is_finite(), "nonfinite EIRP");
    match unit.map(str::to_ascii_lowercase).as_deref() {
        Some("w") => {
            ensure!(value > 0.0, "EIRP watts must be positive");
            Ok(Some(10.0 * value.log10() + 30.0))
        }
        Some("dbw") => Ok(Some(value + 30.0)),
        Some("dbm") => Ok(Some(value)),
        _ => Ok(None), // An unknown unit is not a zero-power transmitter.
    }
}
fn precision(value: Option<&str>) -> Option<f64> {
    match value
        .unwrap_or("")
        .to_ascii_lowercase()
        .replace(' ', "")
        .as_str()
    {
        "10m" | "within10metres" | "within10meters" => Some(10.0),
        "100m" | "within100metres" | "within100meters" => Some(100.0),
        _ => None,
    }
}
fn transmitter_id(source: &str, row: &Value) -> Result<String> {
    if row["LICENCE_TYPE_NAME"] == "Spectrum" {
        if let Some(id) = optional(row, "DEVICE_REGISTRATION_IDENTIFIER") {
            return Ok(format!("{source}:spectrum:{id}:T"));
        }
    } else if let Some(id) = optional(row, "EFL_ID") {
        return Ok(format!("{source}:apparatus:{id}"));
    }
    Ok(format!("{source}:extract:{}", required(row, "SDD_ID")?))
}
fn allowlist(columns: &BTreeSet<String>, allowed: &[&str]) -> Result<()> {
    for field in columns {
        ensure!(
            allowed.contains(&field.as_str()),
            "unreviewed/prohibited RRL column {field}; technical-only projection required"
        );
    }
    for field in allowed {
        ensure!(
            columns.contains(*field),
            "missing technical RRL field {field}; use explicit empty cells for unknown values"
        );
    }
    Ok(())
}
fn relation(ctx: &Context, role: &str, allowed: &[&str], key: &str, max: u64) -> Result<String> {
    let path = &ctx.asset(role)?.path;
    let relation = format!(
        "read_csv({},header=true,all_varchar=true,strict_mode=true)",
        sql_literal(&path.to_string_lossy())
    );
    let schema = ctx.query(&format!("DESCRIBE SELECT * FROM {relation};"))?;
    let columns = schema
        .iter()
        .map(|r| required(r, "column_name").map(str::to_owned))
        .collect::<Result<_>>()?;
    allowlist(&columns, allowed)?;
    let count = ctx.query(&format!(
        "SELECT count(*) AS n, count(DISTINCT \"{key}\") AS distinct_n, \
        count(*) FILTER(WHERE \"{key}\" IS NULL OR trim(\"{key}\")='') AS missing FROM {relation};"
    ))?;
    let n = count[0]["n"].as_u64().context("RRL count missing")?;
    ensure!(n <= max, "RRL {role} exceeds declared row bound");
    ensure!(
        count[0]["n"] == count[0]["distinct_n"] && count[0]["missing"] == 0,
        "duplicate/missing RRL {role} key"
    );
    Ok(relation)
}
fn sites_vector(ctx: &mut Context) -> Result<PathBuf> {
    let asset = ctx.asset("sites")?.clone();
    let p = ctx.job.parameters.clone();
    let source = required(&p, "source_crs")?;
    ensure!(
        asset.receipt["source_crs"] == source,
        "RRL site source CRS differs from receipt"
    );
    ensure!(
        source == "EPSG:4283"
            || (asset.receipt["access_status"] == "synthetic" && source == "EPSG:7844"),
        "RRL SITE is documented GDA94; other datums require a separately reviewed format"
    );
    let mut args = vec![
        "-f".into(),
        "GPKG".into(),
        "-nln".into(),
        "radio_sites".into(),
        "-nlt".into(),
        "POINT".into(),
        "-dim".into(),
        "XY".into(),
        "-oo".into(),
        "X_POSSIBLE_NAMES=LONGITUDE".into(),
        "-oo".into(),
        "Y_POSSIBLE_NAMES=LATITUDE".into(),
        "-s_srs".into(),
        source.into(),
        "-t_srs".into(),
        "EPSG:7844".into(),
    ];
    if source != "EPSG:7844" {
        ensure!(
            p["operation_ballpark"] == false,
            "RRL ballpark operation is not admitted"
        );
        ensure!(
            p["operation_accuracy_m"]
                .as_f64()
                .is_some_and(|x| x.is_finite() && x >= 0.0),
            "RRL datum operation accuracy missing"
        );
        let operation = required(&p, "coordinate_operation")?;
        ensure!(
            operation.split_whitespace().collect::<Vec<_>>()
                == GDA94_OPERATION.split_whitespace().collect::<Vec<_>>()
                && p["operation_accuracy_m"].as_f64().unwrap() >= 0.01,
            "RRL requires the qualified grid-free EPSG:8048 pipeline with at least 0.01m operation uncertainty; other pipelines/grids are not qualified"
        );
        required(&p, "operation_evidence")?;
        args.extend(["-ct".into(), operation.into()]);
    }
    let path = ctx.output.join("radio-sites-input.gpkg");
    args.extend([
        path.to_string_lossy().into_owned(),
        asset.path.to_string_lossy().into_owned(),
    ]);
    run_tool(ctx.tool("ogr2ogr")?, &args, None)?;
    ctx.job.parameters["crs_operations"] = json!([{
        "source_crs":source,"target_crs":"EPSG:7844",
        "operation_id":if source=="EPSG:7844"{"identity; synthetic XY columns"}else{"EPSG:8048; native GDAL explicit grid-free GDA94 to GDA2020 Helmert"},
        "accuracy_m":if source=="EPSG:7844"{json!(0.0)}else{p["operation_accuracy_m"].clone()},
        "accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
    }]);
    Ok(path)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.parameters["technical_only"] == true,
        "RRL requires technical_only=true"
    );
    let max = ctx.job.parameters["max_rows"].as_u64().unwrap_or(10_000);
    ensure!(
        (1..=100_000).contains(&max),
        "RRL max_rows must be 1..100000"
    );
    let sites_relation = relation(ctx, "sites", SITE, "SITE_ID", max)?;
    let devices = relation(ctx, "devices", DEVICE, "SDD_ID", max)?;
    let licences = relation(ctx, "licences", LICENCE, "LICENCE_NO", max)?;
    // SITE CSV has no embedded CRS. The fixed official Spectra dictionary,
    // not a caller-provided label, establishes GDA94. Its exact allowlist has
    // only XY columns, so a hidden Z/M/geometry column is rejected above.
    let bad_coordinates = ctx.query(&format!(
        "SELECT count(*) AS n FROM {sites_relation} WHERE \
        LATITUDE IS NULL OR LONGITUDE IS NULL OR try_cast(LATITUDE AS DOUBLE) IS NULL OR \
        try_cast(LONGITUDE AS DOUBLE) IS NULL OR NOT isfinite(try_cast(LATITUDE AS DOUBLE)) OR \
        NOT isfinite(try_cast(LONGITUDE AS DOUBLE)) OR \
        try_cast(LATITUDE AS DOUBLE) NOT BETWEEN -60.56 AND -8.47 OR \
        try_cast(LONGITUDE AS DOUBLE) NOT BETWEEN 93.41 AND 173.35;"
    ))?;
    ensure!(
        bad_coordinates[0]["n"] == 0,
        "RRL site coordinates must be finite XY within the Australian datum area of use"
    );
    let site_source = required(&ctx.asset("sites")?.receipt, "source_release_id")?.to_owned();
    let device_source = required(&ctx.asset("devices")?.receipt, "source_release_id")?.to_owned();
    let bandwidth_unit = optional(&ctx.job.parameters, "bandwidth_unit").map(str::to_owned);
    if bandwidth_unit.is_some() {
        ensure!(
            bandwidth_unit.as_deref() == Some("Hz"),
            "only evidenced RRL bandwidth Hz is supported"
        );
        required(&ctx.job.parameters, "bandwidth_unit_evidence")?;
    }
    let types=ctx.query(&format!("SELECT count(*) FILTER(WHERE DEVICE_TYPE='R') AS receivers, \
        count(*) FILTER(WHERE DEVICE_TYPE NOT IN ('T','R') OR DEVICE_TYPE IS NULL) AS unknown_type FROM {devices};"))?;
    ensure!(types[0]["unknown_type"] == 0, "unknown RRL device type");
    let gpkg = sites_vector(ctx)?;
    let rows = ctx.query(&format!(
        "SELECT d.*, l.LICENCE_TYPE_NAME, l.LICENCE_CATEGORY_NAME, \
        l.DATE_OF_EFFECT, l.DATE_OF_EXPIRY, l.STATUS_TEXT, s.SITE_PRECISION, \
        CASE WHEN s.geom IS NULL THEN NULL ELSE lower(hex(ST_AsWKB(s.geom))) END AS geometry \
        FROM {devices} d LEFT JOIN {licences} l ON d.LICENCE_NO=l.LICENCE_NO \
        LEFT JOIN ST_Read({}) s ON d.SITE_ID=s.SITE_ID \
        WHERE d.DEVICE_TYPE='T' ORDER BY d.SDD_ID;",
        sql_literal(&gpkg.to_string_lossy())
    ))?;
    let mut sites = BTreeMap::new();
    let mut transmitters = Vec::new();
    let mut seen = BTreeSet::new();
    let mut excluded_unsited = 0;
    let mut unknown_power_unit = 0;
    let mut unqualified_bandwidth = 0;
    let mut source_details = Vec::new();
    for row in &rows {
        required(row, "LICENCE_TYPE_NAME")
            .context("unmatched RRL licence; snapshots must agree")?;
        if row["geometry"].is_null() {
            excluded_unsited += 1;
            continue;
        }
        let source_site = required(row, "SITE_ID")?;
        let site_id = format!("{site_source}:site:{source_site}");
        if !sites.contains_key(&site_id) {
            let mut site = ctx.row("radio_site", Some(&site_source))?;
            site.insert("site_id".into(), json!(site_id));
            site.insert("source_site_id".into(), json!(source_site));
            site.insert(
                "site_status".into(),
                json!("licensed_location_operation_unverified"),
            );
            site.insert("geometry".into(), row["geometry"].clone());
            if let Some(accuracy) = precision(optional(row, "SITE_PRECISION")) {
                site.insert("position_accuracy_m".into(), json!(accuracy));
                site.insert("position_accuracy_m_status".into(), json!("estimated"));
            }
            sites.insert(site_id.clone(), Value::Object(site));
        }
        let id = transmitter_id(&device_source, row)?;
        ensure!(
            seen.insert(id.clone()),
            "duplicate RRL transmitter identity"
        );
        let frequency = number(row, "FREQUENCY")?;
        ensure!(
            frequency.is_none_or(|x| x > 0.0),
            "RRL frequency must be positive"
        );
        let raw_bandwidth = number(row, "BANDWIDTH")?;
        let bandwidth = if bandwidth_unit.is_some() {
            raw_bandwidth
        } else {
            if raw_bandwidth.is_some() {
                unqualified_bandwidth += 1;
            }
            None
        };
        ensure!(
            bandwidth.is_none_or(|x| x > 0.0),
            "RRL bandwidth must be positive"
        );
        let raw_power = number(row, "EIRP")?;
        let eirp = power(raw_power, optional(row, "EIRP_UNIT"))?;
        if raw_power.is_some() && eirp.is_none() {
            unknown_power_unit += 1;
        }
        let mut azimuth = number(row, "AZIMUTH")?;
        ensure!(
            azimuth.is_none_or(|x| (0.0..=360.0).contains(&x)),
            "RRL azimuth outside 0..360"
        );
        if azimuth == Some(360.0) {
            azimuth = Some(0.0);
        }
        let tilt = number(row, "TILT")?;
        ensure!(
            tilt.is_none_or(|x| (-90.0..=90.0).contains(&x)),
            "RRL tilt outside -90..90"
        );
        let mut tx = ctx.row("radio_transmitter", Some(&device_source))?;
        tx.insert("transmitter_id".into(), json!(id));
        tx.insert("site_id".into(), json!(site_id));
        tx.insert("licence_id".into(), json!(required(row, "LICENCE_NO")?));
        for (name, value) in [
            ("frequency_hz", frequency),
            ("bandwidth_hz", bandwidth),
            ("eirp_dbm", eirp),
            ("antenna_height_m", number(row, "HEIGHT")?),
            ("azimuth_deg", azimuth),
            (
                "downtilt_deg",
                tilt.map(|t| if t == 0.0 { 0.0 } else { -t }),
            ),
        ] {
            tx.insert(name.into(), json!(value));
            tx.get_mut("parameter_status")
                .context("parameter statuses missing")?[name] = json!(if value.is_some() {
                "observed"
            } else {
                "unknown"
            });
        }
        tx.insert(
            "valid_from".into(),
            json!(optional(row, "AUTHORISATION_DATE")),
        );
        // The source's expiry date does not specify the half-open instant here.
        // Preserve it in diagnostics instead of inventing an expiry convention.
        source_details.push(json!({"transmitter_id":id,"licence_type":row["LICENCE_TYPE_NAME"],
            "licence_category":row["LICENCE_CATEGORY_NAME"],"licence_status":row["STATUS_TEXT"],
            "source_date_of_effect":row["DATE_OF_EFFECT"],"source_date_of_expiry":row["DATE_OF_EXPIRY"],
            "source_site_precision":row["SITE_PRECISION"],"mobile_service_status":"not_inferred"}));
        transmitters.push(Value::Object(tx));
    }
    ensure!(
        !transmitters.is_empty(),
        "no sited RRL transmitters in bounded selection"
    );
    transmitters.sort_by_key(|r| r["transmitter_id"].as_str().unwrap().to_owned());
    let diagnostics = json!({"site_count":sites.len(),"transmitter_count":transmitters.len(),
        "excluded_receivers":types[0]["receivers"],"excluded_unsited_or_unmatched_sites":excluded_unsited,
        "unknown_eirp_unit_count":unknown_power_unit,"unqualified_bandwidth_count":unqualified_bandwidth,
        "independent_live_cells_established":false,"client_fields_ingested":false,
        "attribution":"Based on Australian Communications and Media Authority information",
        "source_details":source_details,"expiry_semantics":"raw expiry retained; canonical valid_to unknown",
        "power_semantics":"licensed maximum EIRP; not measured radiated power",
        "tilt_conversion":"ACMA source tilt negative for downtilt; canonical sign reversed"});
    ctx.write_table("radio_site", sites.into_values().collect())?;
    ctx.write_table("radio_transmitter", transmitters)?;
    fs::remove_file(gpkg)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn watts_are_converted_and_missing_is_not_zero() {
        assert!((power(Some(10.0), Some("W")).unwrap().unwrap() - 40.0).abs() < 1e-12);
        assert_eq!(power(None, Some("W")).unwrap(), None);
        assert_eq!(power(Some(10.0), Some("unknown")).unwrap(), None);
        assert!(power(Some(0.0), Some("W")).is_err());
    }
    #[test]
    fn technical_projection_rejects_client_column() {
        let mut fields = SITE.iter().map(|v| v.to_string()).collect::<BTreeSet<_>>();
        assert!(allowlist(&fields, SITE).is_ok());
        fields.insert("CLIENT_NAME".into());
        assert!(allowlist(&fields, SITE).is_err());
    }
    #[test]
    fn accuracy_retains_unknown() {
        assert_eq!(precision(Some("Unknown")), None);
        assert_eq!(precision(Some("Within 10 metres")), Some(10.0));
        assert_eq!(precision(Some("100m")), Some(100.0));
    }
    #[test]
    fn source_identifiers_are_release_qualified() {
        let row = json!({"LICENCE_TYPE_NAME":"Spectrum","DEVICE_REGISTRATION_IDENTIFIER":"00123"});
        assert_eq!(transmitter_id("r1", &row).unwrap(), "r1:spectrum:00123:T");
        assert_ne!(
            transmitter_id("r1", &row).unwrap(),
            transmitter_id("r2", &row).unwrap()
        );
    }
}
