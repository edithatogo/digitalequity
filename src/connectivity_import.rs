//! The first empirical adapter: one admitted local Ookla mobile-quarter file.
//!
//! Native DuckDB inspects and selects the source. GDAL performs the explicitly
//! qualified WGS84-ensemble conversion. Original tile support remains intact;
//! no individual outcomes, network identities or independent samples are made up.
use crate::contracts;
use crate::runtime::{Context, run_tool, sha256_bytes, sql_literal};
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, NaiveDate};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{collections::BTreeMap, fs};

const ADAPTER: &str = "ookla_mobile_quarter_v1";
const DOCUMENTATION_SHA256: &str =
    "551ee9d499b3c7e40a6779d60ffb68bcf27942056b819f18a8ee0e55e442465f";
const TERMS_SNAPSHOT_SHA256: &str =
    "24780cc5d78fba58f860c24fa22d2650956e7c3049d6b1c6dda0482b8f704414";
const DOCUMENTATION_COMMIT: &str = "71a1575a5bd5d9d805307ba01d43fe032098c102";
const LICENCE_URL: &str = "https://creativecommons.org/licenses/by-nc-sa/4.0/";
const LICENCE_NAME: &str =
    "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International";
const SOURCE_SCHEMA: &[(&str, &str)] = &[
    ("quadkey", "VARCHAR"),
    ("tile", "VARCHAR"),
    ("tile_x", "DOUBLE"),
    ("tile_y", "DOUBLE"),
    ("avg_d_kbps", "BIGINT"),
    ("avg_u_kbps", "BIGINT"),
    ("avg_lat_ms", "BIGINT"),
    ("avg_lat_down_ms", "INTEGER"),
    ("avg_lat_up_ms", "INTEGER"),
    ("tests", "BIGINT"),
    ("devices", "BIGINT"),
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SelectionArea {
    area_type: String,
    area_code: String,
    geography_version: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    adapter: String,
    year: i32,
    quarter: u32,
    selection_area: SelectionArea,
    max_rows: usize,
}

fn quarter_bounds(year: i32, quarter: u32) -> Result<(String, String)> {
    ensure!((2019..=2100).contains(&year), "unsupported source year");
    ensure!((1..=4).contains(&quarter), "quarter must be in 1..4");
    let first = NaiveDate::from_ymd_opt(year, 1 + (quarter - 1) * 3, 1)
        .context("invalid source quarter")?;
    let next = if quarter == 4 {
        NaiveDate::from_ymd_opt(year + 1, 1, 1)
    } else {
        NaiveDate::from_ymd_opt(year, 1 + quarter * 3, 1)
    }
    .context("invalid source quarter end")?;
    Ok((format!("{first}T00:00:00Z"), format!("{next}T00:00:00Z")))
}

fn same_instant(value: &Value, expected: &str) -> bool {
    value
        .as_str()
        .and_then(|s| DateTime::parse_from_rfc3339(s).ok())
        == DateTime::parse_from_rfc3339(expected).ok()
}

fn validate_publisher_terms(receipt: &Value) -> Result<()> {
    ensure!(
        receipt["terms_sha256"] == TERMS_SNAPSHOT_SHA256,
        "unqualified publisher documentation; require the pinned Ookla declaration and complete licence terms snapshot"
    );
    // This adapter already knows the exact archived terms. A caller's metadata
    // must not contradict those terms and later grant a broader report licence.
    // Generic receipt admission and unrelated publishers keep their own policy.
    ensure!(
        receipt["licence_url"] == LICENCE_URL && receipt["licence_name"] == LICENCE_NAME,
        "pinned Ookla terms require canonical CC BY-NC-SA 4.0 licence metadata"
    );
    ensure!(
        receipt["redistribution_status"] == "conditional",
        "pinned Ookla terms require conditional redistribution"
    );
    Ok(())
}

fn set_measure(
    row: &mut Map<String, Value>,
    input: &Value,
    source: &str,
    field: &str,
    status: &str,
    divisor: f64,
) -> Result<()> {
    let raw = input.get(source).context("source metric column absent")?;
    if raw.is_null() {
        row.insert(field.into(), Value::Null);
        row.insert(status.into(), json!("unknown"));
    } else {
        let value = raw.as_f64().context("source metric is not numeric")?;
        ensure!(
            value.is_finite() && value >= 0.0,
            "negative/nonfinite source metric {source}"
        );
        row.insert(field.into(), json!(value / divisor));
        row.insert(status.into(), json!("observed"));
    }
    Ok(())
}

fn set_count(
    row: &mut Map<String, Value>,
    input: &Value,
    source: &str,
    field: &str,
    status: &str,
) -> Result<()> {
    let raw = input.get(source).context("source count column absent")?;
    if raw.is_null() {
        row.insert(field.into(), Value::Null);
        row.insert(status.into(), json!("unknown"));
    } else {
        let value = raw.as_i64().context("source count is not an integer")?;
        ensure!(value >= 0, "negative source count {source}");
        row.insert(field.into(), json!(value));
        row.insert(status.into(), json!("observed"));
    }
    Ok(())
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid connectivity-import parameters")?;
    ensure!(p.adapter == ADAPTER, "unsupported connectivity adapter");
    ensure!(
        (1..=10_000).contains(&p.max_rows),
        "max_rows must be in 1..10000"
    );
    let (start, end) = quarter_bounds(p.year, p.quarter)?;
    let asset = ctx.asset("observations")?.clone();
    ensure!(
        asset.receipt["source_crs"] == "EPSG:4326",
        "Ookla source CRS must be EPSG:4326"
    );
    ensure!(
        same_instant(&asset.receipt["observed_start"], &start)
            && same_instant(&asset.receipt["observed_end"], &end)
            && asset.receipt["period_type"] == "quarter"
            && asset.receipt["reference_period"] == format!("{}Q{}", p.year, p.quarter),
        "source quarter differs from admitted receipt"
    );
    let synthetic = asset.receipt["access_status"] == "synthetic";
    if !synthetic {
        ensure!(
            asset.receipt["source_id"] == "OOKLA_MOBILE_TILES",
            "unsupported empirical source identity"
        );
        validate_publisher_terms(&asset.receipt)?;
        let prefix = format!(
            "https://ookla-open-data.s3.amazonaws.com/parquet/performance/type=mobile/year={}/quarter={}/{:04}-{:02}-01_performance_mobile_tiles.parquet",
            p.year,
            p.quarter,
            p.year,
            1 + (p.quarter - 1) * 3
        );
        let uri = asset.receipt["asset_uri"]
            .as_str()
            .context("source asset URI absent")?;
        ensure!(
            uri == prefix || uri.starts_with(&(prefix + "?versionId=")),
            "source URI does not identify the admitted mobile quarter"
        );
    }
    let source_id = asset.receipt["source_release_id"]
        .as_str()
        .context("source release absent")?;
    let selected: Vec<_> = contracts::rows(&ctx.bundle, "area")
        .iter()
        .filter(|r| {
            r["area_type"] == p.selection_area.area_type
                && r["area_code"] == p.selection_area.area_code
                && r["geography_version"] == p.selection_area.geography_version
        })
        .collect();
    ensure!(
        selected.len() == 1,
        "selection area requires exactly one admitted canonical area triple"
    );
    let area = selected[0].clone();
    ensure!(area["is_spatial"] == true, "selection area is nonspatial");
    let geometry = area["geometry"]
        .as_str()
        .context("selection area geometry is missing")?;
    let selection_sql = format!("ST_GeomFromWKB(from_hex({}))", sql_literal(geometry));
    let extent = ctx.query(&format!(
        "SELECT ST_XMin(g) xmin,ST_YMin(g) ymin,ST_XMax(g) xmax,ST_YMax(g) ymax FROM (SELECT {selection_sql} g);"
    ))?;
    let extent = extent.first().context("selection extent missing")?;
    let coordinates = ["xmin", "ymin", "xmax", "ymax"]
        .map(|f| {
            extent[f]
                .as_f64()
                .filter(|x| x.is_finite())
                .context("invalid selection extent")
        })
        .into_iter()
        .collect::<Result<Vec<_>>>()?;
    let [xmin, ymin, xmax, ymax] = coordinates.as_slice() else {
        unreachable!()
    };
    ensure!(
        *xmin >= 92.0 && *xmax <= 174.0 && *ymin >= -61.0 && *ymax <= -8.0,
        "selection lies outside the qualified Australian CRS extent"
    );

    let file = sql_literal(&asset.path.to_string_lossy());
    let native_schema = ctx.query(&format!(
        "DESCRIBE SELECT * FROM read_parquet({file},hive_partitioning=false);"
    ))?;
    let actual: BTreeMap<_, _> = native_schema
        .iter()
        .map(|r| {
            Ok((
                r["column_name"]
                    .as_str()
                    .context("native schema column absent")?
                    .to_string(),
                r["column_type"]
                    .as_str()
                    .context("native schema type absent")?
                    .to_string(),
            ))
        })
        .collect::<Result<_>>()?;
    let expected: BTreeMap<_, _> = SOURCE_SCHEMA
        .iter()
        .map(|(n, t)| (n.to_string(), t.to_string()))
        .collect();
    ensure!(
        actual == expected,
        "source_schema_drift: expected pinned Ookla fields/types, observed {}",
        serde_json::to_string(&actual)?
    );
    let schema_fingerprint = sha256_bytes(&serde_json::to_vec(&actual)?);
    let native_metadata = ctx.query(&format!(
        "SELECT decode(key) key,decode(value) value FROM parquet_kv_metadata({file});"
    ))?;
    ensure!(
        native_metadata.is_empty(),
        "source_schema_drift: unexpected source metadata requires review"
    );
    let source_profile = ctx.query(&format!(
        "SELECT count(*)::BIGINT n_rows,count(*) FILTER(WHERE tile_x IS NULL OR tile_y IS NULL)::BIGINT n_missing_centroid FROM read_parquet({file},hive_partitioning=false);"
    ))?;
    // Selection uses the actual source polygon, never a caller/publisher
    // centroid as a substitute. This prevents a corrupt or missing centroid
    // from silently hiding a tile that intersects the admitted area.
    ctx.execute(&format!(
        "CREATE TABLE ci_candidates AS SELECT * FROM read_parquet({file},hive_partitioning=false) WHERE \
        tile IS NULL OR ST_Intersects(ST_GeomFromText(tile),ST_MakeEnvelope({xmin},{ymin},{xmax},{ymax}));"
    ))?;
    let count = ctx.query("SELECT count(*)::BIGINT n FROM ci_candidates;")?;
    ensure!(
        count[0]["n"].as_u64().unwrap_or(u64::MAX) <= 200_000,
        "candidate extent exceeds bounded source import limit"
    );
    let invalid = ctx.query(
        "SELECT count(*)::BIGINT n FROM (SELECT *,ST_GeomFromText(tile) g FROM ci_candidates) WHERE \
        quadkey IS NULL OR NOT regexp_full_match(quadkey,'[0-3]{16}') OR tile IS NULL OR g IS NULL OR \
        ST_IsEmpty(g) OR NOT ST_IsValid(g) OR ST_HasZ(g) OR ST_HasM(g) OR ST_GeometryType(g)::VARCHAR!='POLYGON' OR \
        NOT isfinite(ST_XMin(g)) OR NOT isfinite(ST_XMax(g)) OR NOT isfinite(ST_YMin(g)) OR NOT isfinite(ST_YMax(g)) OR \
        ST_XMin(g)<-180 OR ST_XMax(g)>180 OR ST_YMin(g)<-90 OR ST_YMax(g)>90 OR \
        (tile_x IS NOT NULL AND (NOT isfinite(tile_x) OR abs(tile_x-ST_X(ST_Centroid(g)))>0.001)) OR \
        (tile_y IS NOT NULL AND (NOT isfinite(tile_y) OR abs(tile_y-ST_Y(ST_Centroid(g)))>0.001));"
    )?;
    ensure!(
        invalid[0]["n"] == 0,
        "invalid source tile identity, geometry, dimensions or centroid"
    );
    ctx.execute(&format!("CREATE TABLE ci_selected AS SELECT * FROM ci_candidates WHERE ST_Intersects(ST_GeomFromText(tile),{selection_sql});"))?;
    let selected_count = ctx.query("SELECT count(*)::BIGINT n FROM ci_selected;")?[0]["n"]
        .as_u64()
        .context("selected source count absent")?;
    ensure!(
        selected_count <= p.max_rows as u64,
        "selected rows exceed max_rows; refusing truncation"
    );
    ctx.execute("CREATE TABLE ci_unique AS SELECT DISTINCT * FROM ci_selected;")?;
    let conflicts = ctx.query("SELECT quadkey,count(*)::BIGINT n FROM ci_unique GROUP BY quadkey HAVING count(*)>1 ORDER BY quadkey;")?;
    ensure!(
        conflicts.is_empty(),
        "conflicting_duplicate_source_record: one quadkey has different source records"
    );
    let duplicate_rows = ctx.query("SELECT quadkey source_record_id,(count(*)-1)::BIGINT rejected_count FROM ci_selected GROUP BY quadkey HAVING count(*)>1 ORDER BY quadkey;")?;
    let source_rows = ctx.query("SELECT * FROM ci_unique ORDER BY quadkey;")?;
    for input in &source_rows {
        for field in [
            "avg_d_kbps",
            "avg_u_kbps",
            "avg_lat_ms",
            "avg_lat_down_ms",
            "avg_lat_up_ms",
            "tests",
            "devices",
        ] {
            ensure!(
                input[field].is_null() || input[field].as_i64().is_some_and(|v| v >= 0),
                "negative/noninteger source metric {field}"
            );
        }
        if let (Some(tests), Some(devices)) = (input["tests"].as_i64(), input["devices"].as_i64()) {
            ensure!(devices <= tests, "source devices exceed source tests");
        }
    }

    let bbox = format!("{xmin},{ymin},{xmax},{ymax}");
    let qualification = run_tool(
        ctx.tool("projinfo")?,
        &[
            "-s".into(),
            "EPSG:4326".into(),
            "-t".into(),
            "EPSG:7844".into(),
            "--bbox".into(),
            bbox,
            "--spatial-test".into(),
            "intersects".into(),
            "--hide-ballpark".into(),
            "--summary".into(),
        ],
        None,
    )?;
    ensure!(
        qualification
            .lines()
            .any(|l| l.starts_with("INVERSE(EPSG):8450,") && l.contains(", 3.0 m,")),
        "required nonballpark WGS84 ensemble operation is unavailable"
    );
    let definition = run_tool(
        ctx.tool("projinfo")?,
        &[
            "-k".into(),
            "operation".into(),
            "EPSG:8450".into(),
            "-o".into(),
            "PROJ".into(),
        ],
        None,
    )?;
    ensure!(
        definition.lines().any(|l| l.trim() == "+proj=noop"),
        "qualified operation differs from explicit noop"
    );
    fs::write(ctx.output.join("crs-qualification.txt"), &qualification)?;
    fs::write(ctx.output.join("crs-operation-definition.txt"), &definition)?;
    let mut geometries = BTreeMap::new();
    if !source_rows.is_empty() {
        let csv = ctx.output.join("native-tile-support.csv");
        ctx.execute(&format!("COPY (SELECT quadkey,tile WKT FROM ci_unique ORDER BY quadkey) TO {} (FORMAT CSV,HEADER true);",sql_literal(&csv.to_string_lossy())))?;
        let gpkg = ctx.output.join("canonical-tile-support.gpkg");
        run_tool(
            ctx.tool("ogr2ogr")?,
            &[
                "-f".into(),
                "GPKG".into(),
                "-nln".into(),
                "tiles".into(),
                "-nlt".into(),
                "PROMOTE_TO_MULTI".into(),
                "-oo".into(),
                "GEOM_POSSIBLE_NAMES=WKT".into(),
                "-oo".into(),
                "KEEP_GEOM_COLUMNS=NO".into(),
                "-s_srs".into(),
                "EPSG:4326".into(),
                "-t_srs".into(),
                "EPSG:7844".into(),
                "-ct".into(),
                "+proj=noop".into(),
                gpkg.to_string_lossy().into(),
                csv.to_string_lossy().into(),
            ],
            None,
        )?;
        let transformed = ctx.query(&format!(
            "SELECT quadkey,lower(hex(ST_AsWKB(geom))) geometry FROM ST_Read({}) ORDER BY quadkey;",
            sql_literal(&gpkg.to_string_lossy())
        ))?;
        for row in transformed {
            let key = row["quadkey"]
                .as_str()
                .context("transformed quadkey missing")?
                .to_string();
            ensure!(
                geometries.insert(key, row["geometry"].clone()).is_none(),
                "duplicate transformed quadkey"
            );
        }
        ensure!(
            geometries.len() == source_rows.len(),
            "GDAL changed the selected source row count"
        );
    }
    let mut normalized = Vec::new();
    for input in &source_rows {
        let quadkey = input["quadkey"].as_str().context("source quadkey absent")?;
        let support_id = format!("ookla-webmercator-z16:{quadkey}");
        let identity = json!([source_id, quadkey, support_id]);
        let mut row = ctx.row("connectivity_observation", Some(source_id))?;
        for fields in [
            json!({
                "source_record_id":quadkey,"metric_support_id":support_id,
                "observation_id":format!("observation_{}",sha256_bytes(&serde_json::to_vec(&identity)?)),
                "method_id":"ookla_mobile_quarter_tile_mean","method_version":ADAPTER,
                "evidence_kind":"tile_aggregate","geometry":geometries.get(quadkey).context("canonical source support missing")?,
                "native_crs":"EPSG:4326","native_resolution_description":"Publisher zoom16 quadkey tile; dimensions vary by latitude; entire original tile retained",
                "native_resolution_m":null,"native_resolution_status":"unknown",
                "location_method":"source_tile_polygon","location_uncertainty_m":null,"location_uncertainty_status":"unknown",
                "observed_start":start,"observed_end":end,"captured_at":null,"date_precision":"quarter",
                "source_timezone":null,"time_normalization":"calendar_interval_utc"
            }),
            json!({
                "operator_id":null,"host_network_id":null,"network_sharing_group":null,"brand_id":null,"footprint_id":null,
                "technology":null,"technology_mode":null,"access_mode":"mobile",
                "access_mode_evidence":if synthetic {"Project-authored mobile source fixture"} else {"Pinned Ookla README: mobile layer contains cellular Android/iOS Speedtest measurements with GPS-quality location"},
                "rtt_ms":null,"rtt_status":"unknown","source_rtt_metric":null,"source_rtt_unit":null,
                "source_upload_metric":"avg_u_kbps","source_upload_unit":"kbps",
                "source_download_metric":"avg_d_kbps","source_download_unit":"kbps",
                "source_latency_metric":"avg_lat_ms","source_latency_unit":"ms",
                "source_loaded_download_latency_metric":"avg_lat_down_ms","source_loaded_download_latency_unit":"ms",
                "source_loaded_upload_latency_metric":"avg_lat_up_ms","source_loaded_upload_latency_unit":"ms"
            }),
            json!({
                "latency_context":"source_default","statistic_kind":"mean","quantile":null,"quantile_status":"not_applicable",
                "joint_support":"marginal_aggregate","n_independent_units":null,"n_independent_units_status":"unknown",
                "cluster_id":null,"denominator_basis":"Publisher tile test count; per-metric valid-test denominators unavailable; marginal metric means; devices unique within each tile only",
                "sample_filter_version":format!("ookla-open-data README {DOCUMENTATION_COMMIT}; source app versions and per-test filters unavailable"),
                "setting":"unknown","setting_correction":null,"value_status":"observed"
            }),
        ] {
            for (field, value) in fields.as_object().unwrap() {
                row.insert(field.clone(), value.clone());
            }
        }
        for (source, field, status, divisor) in [
            ("avg_u_kbps", "upload_mbps", "upload_status", 1000.0),
            ("avg_d_kbps", "download_mbps", "download_status", 1000.0),
            (
                "avg_lat_ms",
                "source_latency_ms",
                "source_latency_status",
                1.0,
            ),
            (
                "avg_lat_down_ms",
                "loaded_download_latency_ms",
                "loaded_download_latency_status",
                1.0,
            ),
            (
                "avg_lat_up_ms",
                "loaded_upload_latency_ms",
                "loaded_upload_latency_status",
                1.0,
            ),
        ] {
            set_measure(&mut row, input, source, field, status, divisor)?;
        }
        set_count(&mut row, input, "tests", "n_tests", "n_tests_status")?;
        set_count(&mut row, input, "devices", "n_devices", "n_devices_status")?;
        normalized.push(Value::Object(row));
    }
    ctx.job.parameters["crs_operations"] = json!([{
        "source_crs":"EPSG:4326","target_crs":"EPSG:7844",
        "operation_id":"INVERSE(EPSG):8450; native GDAL explicit +proj=noop; WGS84 ensemble epoch unknown",
        "accuracy_m":3.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
    }]);
    let duplicate_count = selected_count - normalized.len() as u64;
    let receipt = json!({
        "adapter":ADAPTER,"source_release_id":source_id,"source_sha256":asset.receipt["sha256"],
        "source_schema":actual,"source_schema_sha256":schema_fingerprint,"source_metadata":native_metadata,
        "source_crs_basis":if synthetic {"Synthetic source declaration"} else {"Pinned publisher README; native Parquet has no CRS metadata"},
        "documentation_sha256":if synthetic {asset.receipt["terms_sha256"].clone()} else {json!(DOCUMENTATION_SHA256)},
        "terms_sha256":asset.receipt["terms_sha256"],"global_profile":source_profile,
        "selection_area":ctx.job.parameters["selection_area"],"selection_geometry_sha256":sha256_bytes(geometry.as_bytes()),
        "selection_method":"Native whole tiles intersecting selection polygon; no clipping, disaggregation or centroid replacement",
        "candidate_count":count[0]["n"],"selected_record_count":selected_count,"normalized_record_count":normalized.len(),
        "duplicate_rejected_count":duplicate_count,"duplicate_policy":"Drop exact duplicate rows; fail if a quadkey has conflicting records",
        "duplicate_rejections":duplicate_rows,"source_metric_units":{"avg_u_kbps":"kbps","avg_d_kbps":"kbps","avg_lat_ms":"ms","avg_lat_down_ms":"ms","avg_lat_up_ms":"ms"},
        "unit_conversion":{"kbps_to_mbps_divisor":1000},"normalized_interval":{"start":start,"end_exclusive":end,"source_timezone":null},
        "latency_semantics":"avg_lat_ms is source_latency_ms, not certified RTT; loaded fields stay distinct",
        "individual_joint_outcomes_available":false,"independent_sample_count_available":false,"per_metric_denominators_available":false,
        "carrier_match_available":false,"absence_interpretation":"No selected observed tile is unknown empirical support, not no coverage",
        "coordinate_operation":{"pipeline":"+proj=noop","ballpark":false,"accuracy_m":3.0,"source_location_accuracy_m":null}
    });
    fs::write(
        ctx.output.join("connectivity-import-receipt.json"),
        serde_json::to_vec_pretty(&receipt)?,
    )?;
    ctx.write_table("connectivity_observation", normalized)?;
    Ok(receipt)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn publisher_receipt() -> Value {
        json!({
            "terms_sha256":TERMS_SNAPSHOT_SHA256,
            "licence_url":LICENCE_URL,
            "licence_name":LICENCE_NAME,
            "redistribution_status":"conditional"
        })
    }

    #[test]
    fn pinned_publisher_rights_are_accepted_without_widening_them() {
        validate_publisher_terms(&publisher_receipt()).unwrap();
    }

    #[test]
    fn known_terms_cannot_be_relabelled_or_grant_unconditional_redistribution() {
        for (field, value) in [
            (
                "licence_url",
                "https://creativecommons.org/publicdomain/zero/1.0/",
            ),
            ("licence_name", "CC0-1.0"),
            ("redistribution_status", "permitted"),
        ] {
            let mut receipt = publisher_receipt();
            receipt[field] = json!(value);
            assert!(validate_publisher_terms(&receipt).is_err(), "{field}");
        }
    }
}
