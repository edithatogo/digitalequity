//! Bounded ACCC polygons and an explicit local coverage-file boundary.
use crate::runtime::{Context, require_self_contained_json_vector, run_tool, sql_literal};
use anyhow::{Context as _, Result, bail, ensure};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::PathBuf,
};

const PREDICTION_FIELDS: &[&str] = &[
    "coverage_feature_id",
    "operator_id",
    "host_network_id",
    "network_sharing_group",
    "brand_id",
    "footprint_id",
    "technology",
    "service_type",
    "coverage_regime",
    "regime_evidence_url",
    "original_label",
    "standard_tier",
    "source_threshold",
    "map_reference_date",
    "publication_date",
    "model_version",
    "coverage_domain_id",
    "indoor_outdoor",
    "geometry",
];
const DOMAIN_FIELDS: &[&str] = &[
    "coverage_domain_id",
    "operator_id",
    "technology",
    "footprint_id",
    "is_exhaustive",
    "domain_basis",
    "observed_start",
    "observed_end",
    "geometry",
];

fn text<'a>(value: &'a Value, field: &str) -> Result<&'a str> {
    value[field]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("coverage requires nonempty {field}"))
}

fn validate_regime(row: &Value) -> Result<()> {
    match text(row, "coverage_regime")? {
        "acma_2026" => {
            ensure!(
                matches!(
                    row["standard_tier"].as_str(),
                    Some("good" | "moderate" | "basic" | "no_coverage")
                ),
                "standard coverage requires a documented standard tier"
            );
            ensure!(
                row["indoor_outdoor"] == "outdoor_ground_level",
                "standard coverage requires outdoor_ground_level conditions"
            );
        }
        "carrier_legacy" | "unknown" => ensure!(
            row["standard_tier"].is_null(),
            "legacy/unknown coverage cannot carry a standard tier"
        ),
        _ => bail!("unsupported coverage regime"),
    }
    text(row, "regime_evidence_url")?;
    Ok(())
}

fn tier_rank(tier: &str) -> Result<u8> {
    match tier {
        "good" => Ok(0),
        "moderate" => Ok(1),
        "basic" => Ok(2),
        "no_coverage" => Ok(3),
        _ => bail!("unknown standard tier {tier}"),
    }
}

fn vector(ctx: &mut Context) -> Result<PathBuf> {
    let asset = ctx.asset("coverage")?.clone();
    let p = ctx.job.parameters.clone();
    let source = text(&p, "source_crs")?;
    ensure!(
        asset.receipt["source_crs"] == source,
        "source CRS differs from receipt"
    );
    ensure!(
        matches!(source, "EPSG:7844" | "EPSG:4326"),
        "this bounded coverage adapter qualifies only GDA2020 and WGS84 ensemble inputs"
    );
    require_self_contained_json_vector(ctx, &asset.path)?;
    let path_literal = sql_literal(&asset.path.to_string_lossy());
    let metadata = ctx.query(&format!("SELECT * FROM ST_Read_Meta({path_literal});"))?;
    let layers = metadata.first().context("source vector metadata absent")?["layers"]
        .as_array()
        .context("source vector metadata missing")?;
    ensure!(
        layers.len() == 1,
        "coverage adapter requires one source layer"
    );
    let crs = &layers[0]["geometry_fields"][0]["crs"];
    ensure!(
        format!(
            "{}:{}",
            crs["auth_name"].as_str().unwrap_or(""),
            crs["auth_code"].as_str().unwrap_or("")
        ) == source,
        "native source CRS disagrees with source receipt"
    );
    let invalid = ctx.query(&format!("SELECT count(*) AS n FROM ST_Read({path_literal},allowed_drivers:= ['GeoJSON','ESRIJSON']) \
        WHERE geom IS NULL OR ST_HasZ(geom) OR ST_HasM(geom) OR ST_IsEmpty(geom) OR NOT ST_IsValid(geom) \
        OR ST_GeometryType(geom) NOT IN ('POLYGON','MULTIPOLYGON');"))?;
    ensure!(
        invalid[0]["n"] == 0,
        "source coverage is null, invalid, nonpolygon or not 2D"
    );
    let mut args = vec![
        "-if".into(),
        "GeoJSON".into(),
        "-if".into(),
        "ESRIJSON".into(),
        "-f".into(),
        "GPKG".into(),
        "-nln".into(),
        "coverage_input".into(),
        "-nlt".into(),
        "PROMOTE_TO_MULTI".into(),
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
            "ballpark operation is not admitted"
        );
        ensure!(
            p["operation_accuracy_m"]
                .as_f64()
                .is_some_and(|x| x.is_finite() && x >= 0.0),
            "noncanonical source requires qualified operation accuracy"
        );
        let operation = text(&p, "coordinate_operation")?;
        ensure!(
            operation == "+proj=noop" && p["operation_accuracy_m"].as_f64().unwrap() >= 3.0,
            "WGS84 ensemble requires qualified inverse EPSG:8450 noop with at least 3m operation uncertainty; other pipelines/grids are not qualified"
        );
        text(&p, "operation_evidence")?;
        args.extend(["-ct".into(), operation.into()]);
    }
    let output = ctx.output.join("coverage-input.gpkg");
    args.extend([
        output.to_string_lossy().into_owned(),
        asset.path.to_string_lossy().into_owned(),
    ]);
    run_tool(ctx.tool("ogr2ogr")?, &args, None)?;
    ctx.job.parameters["crs_operations"] = json!([{
        "source_crs":source,"target_crs":"EPSG:7844",
        "operation_id":if source=="EPSG:7844" {"identity; source CRS independently inspected"} else {"INVERSE(EPSG):8450; native GDAL explicit +proj=noop; WGS84 ensemble epoch unknown"},
        "accuracy_m":if source=="EPSG:7844" {json!(0.0)} else {p["operation_accuracy_m"].clone()},
        "accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
    }]);
    Ok(output)
}

fn canonical_row(
    ctx: &Context,
    table: &str,
    source: &str,
    input: &Value,
    fields: &[&str],
) -> Result<Value> {
    let mut row = ctx.row(table, Some(source))?;
    for field in fields {
        if let Some(value) = input.get(*field) {
            let value = if *field == "source_threshold" && value.is_string() {
                serde_json::from_str(value.as_str().unwrap())
                    .context("invalid structured coverage threshold")?
            } else {
                value.clone()
            };
            row.insert((*field).into(), value);
        }
    }
    if table == "coverage_prediction" {
        row.entry("source_threshold".to_string())
            .or_insert(Value::Null);
    }
    Ok(Value::Object(row))
}

fn partition(ctx: &Context, predictions: Vec<Value>, source: &str) -> Result<(Vec<Value>, Value)> {
    let mut retained = Vec::new();
    let mut geometries = Vec::new();
    let mut representatives: BTreeMap<(String, u8), Value> = BTreeMap::new();
    for row in predictions {
        validate_regime(&row)?;
        if row["coverage_regime"] != "acma_2026" {
            retained.push(row);
            continue;
        }
        let rank = tier_rank(text(&row, "standard_tier")?)?;
        let group = serde_json::to_string(&json!([
            row["operator_id"],
            row["technology"],
            row["footprint_id"],
            row["host_network_id"],
            row["network_sharing_group"],
            row["brand_id"],
            row["coverage_domain_id"],
            row["map_reference_date"],
            row["publication_date"],
            row["model_version"],
            row["service_type"],
            row["regime_evidence_url"]
        ]))?;
        let key = (group.clone(), rank);
        if let Some(first) = representatives.get(&key) {
            ensure!(
                first["original_label"] == row["original_label"]
                    && first["source_threshold"] == row["source_threshold"],
                "conflicting labels/thresholds within one tier require source review"
            );
        } else {
            representatives.insert(key, row.clone());
        }
        geometries.push(json!({"group_id":group, "priority":rank, "geometry":row["geometry"]}));
    }
    if geometries.is_empty() {
        return Ok((retained, json!([])));
    }
    let path = ctx.output.join("coverage-partition-input.json");
    fs::write(&path, serde_json::to_vec(&geometries)?)?;
    // A one-micrometre projected precision grid removes floating-point
    // round-trip edge discrepancies before native overlay. The grid is
    // declared in diagnostics; source invalidity is never repaired, and a
    // feature collapsed by this numeric normalization is a hard failure.
    let normalized = format!(
        "SELECT group_id, priority, ST_ReducePrecision(ST_Transform(\
        ST_GeomFromWKB(from_hex(geometry)),'EPSG:7844','EPSG:9473',always_xy:=true),0.000001) AS g \
        FROM read_json({},format='array')",
        sql_literal(&path.to_string_lossy())
    );
    let invalid = ctx.query(&format!(
        "SELECT count(*) AS n FROM ({normalized}) \
        WHERE ST_IsEmpty(g) OR NOT ST_IsValid(g);"
    ))?;
    ensure!(
        invalid[0]["n"] == 0,
        "coverage precision normalization collapsed or invalidated a feature"
    );
    // Native set operations; no Rust polygon implementation. Higher-quality
    // polygons take priority only within the same source/footprint/model scope.
    let rows = ctx.query(&format!(
        "WITH raw AS ({normalized}), \
         dissolved AS (SELECT group_id, priority, ST_Union_Agg(g) AS g FROM raw GROUP BY ALL), \
         exclusive AS (SELECT a.group_id, a.priority, CASE WHEN b.g IS NULL THEN a.g \
         ELSE ST_Difference(a.g,b.g) END AS g FROM dissolved a LEFT JOIN LATERAL \
         (SELECT ST_Union_Agg(g) AS g FROM dissolved b WHERE b.group_id=a.group_id \
         AND b.priority<a.priority) b ON true) \
         SELECT group_id, priority, lower(hex(ST_AsWKB(ST_Multi(ST_Transform(g, \
         'EPSG:9473','EPSG:7844',always_xy:=true))))) AS geometry, ST_Area(g) AS area_m2 \
         FROM exclusive WHERE NOT ST_IsEmpty(g) ORDER BY group_id,priority;"
    ))?;
    let mut areas = Vec::new();
    for output in rows {
        let group = text(&output, "group_id")?.to_owned();
        let rank = output["priority"]
            .as_u64()
            .context("native tier priority missing")? as u8;
        let mut row = representatives
            .remove(&(group.clone(), rank))
            .context("unexpected partition group")?;
        row["geometry"] = output["geometry"].clone();
        row["coverage_feature_id"] = json!(format!("{source}:partition:{group}:{rank}"));
        areas.push(
            json!({"operator_id":row["operator_id"], "footprint_id":row["footprint_id"],
            "standard_tier":row["standard_tier"], "area_m2":output["area_m2"]}),
        );
        retained.push(row);
    }
    fs::remove_file(path)?;
    Ok((retained, Value::Array(areas)))
}

/// Import one bounded local file. Acquisition and rights admission happen before
/// this function; it never downloads a map or assumes publication completeness.
pub fn run(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("coverage")?.clone();
    let source = text(&asset.receipt, "source_release_id")?.to_owned();
    let params = ctx.job.parameters.clone();
    let format = text(&params, "format")?;
    ensure!(
        matches!(format, "accc_arcgis" | "canonical_geojson"),
        "unsupported coverage source family"
    );
    let gpkg = vector(ctx)?;
    let limit = params["max_features"].as_u64().unwrap_or(10_000);
    ensure!(
        (1..=100_000).contains(&limit),
        "coverage max_features must be 1..100000"
    );
    let relation = format!("ST_Read({})", sql_literal(&gpkg.to_string_lossy()));
    let bad = ctx.query(&format!("SELECT count(*) AS n FROM {relation} WHERE geom IS NULL OR \
        ST_IsEmpty(geom) OR NOT ST_IsValid(geom) OR ST_GeometryType(geom) NOT IN ('POLYGON','MULTIPOLYGON');"))?;
    ensure!(
        bad[0]["n"] == 0,
        "invalid, empty, null or nonpolygon coverage geometry"
    );
    let raw = ctx.query(&format!(
        "SELECT * EXCLUDE(geom), lower(hex(ST_AsWKB(ST_Multi(geom)))) \
        AS geometry FROM {relation} LIMIT {};",
        limit + 1
    ))?;
    ensure!(
        raw.len() <= limit as usize,
        "coverage file exceeds its declared bound"
    );
    ensure!(!raw.is_empty(), "coverage source has no features");
    let mut domains = Vec::new();
    let mut predictions = Vec::new();
    if format == "accc_arcgis" {
        let metadata = &params["coverage"];
        ensure!(
            metadata["coverage_regime"] == "carrier_legacy",
            "ACCC historical snapshots are carrier_legacy"
        );
        validate_regime(metadata)?;
        let domain_id = format!("{source}:domain");
        for record in &raw {
            let id = record["OBJECTID"]
                .as_str()
                .map(str::to_owned)
                .or_else(|| record["OBJECTID"].as_i64().map(|v| v.to_string()))
                .context("ACCC feature requires OBJECTID")?;
            let mut row = canonical_row(
                ctx,
                "coverage_prediction",
                &source,
                metadata,
                PREDICTION_FIELDS,
            )?;
            row["coverage_feature_id"] = json!(format!("{source}:feature:{id}"));
            row["coverage_domain_id"] = json!(domain_id);
            row["geometry"] = record["geometry"].clone();
            predictions.push(row);
        }
        let union = ctx.query(&format!(
            "SELECT lower(hex(ST_AsWKB(ST_Multi(ST_Union_Agg(geom))))) AS geometry FROM {relation};"
        ))?;
        let mut domain = ctx.row("coverage_domain", Some(&source))?;
        for field in ["operator_id", "technology", "footprint_id"] {
            domain.insert(field.into(), metadata[field].clone());
        }
        domain.insert("coverage_domain_id".into(), json!(domain_id));
        domain.insert("is_exhaustive".into(), json!(false));
        domain.insert(
            "domain_basis".into(),
            json!("bounded positive-polygon extract; absence is unknown"),
        );
        domain.insert("geometry".into(), union[0]["geometry"].clone());
        domains.push(Value::Object(domain));
    } else {
        let allowed: BTreeSet<&str> = PREDICTION_FIELDS
            .iter()
            .chain(DOMAIN_FIELDS)
            .copied()
            .chain(["record_type", "fid"])
            .collect();
        for record in &raw {
            for (field, value) in record
                .as_object()
                .context("native coverage row is not an object")?
            {
                ensure!(
                    value.is_null() || allowed.contains(field.as_str()),
                    "unreviewed coverage input field {field}"
                );
            }
            match text(record, "record_type")? {
                "coverage_domain" => domains.push(canonical_row(
                    ctx,
                    "coverage_domain",
                    &source,
                    record,
                    DOMAIN_FIELDS,
                )?),
                "coverage_prediction" => predictions.push(canonical_row(
                    ctx,
                    "coverage_prediction",
                    &source,
                    record,
                    PREDICTION_FIELDS,
                )?),
                _ => bail!("canonical coverage record_type is not a declared contract"),
            }
        }
        for domain in &mut domains {
            domain["coverage_domain_id"] = json!(format!(
                "{source}:domain:{}",
                text(domain, "coverage_domain_id")?
            ));
        }
        for row in &mut predictions {
            row["coverage_feature_id"] = json!(format!(
                "{source}:feature:{}",
                text(row, "coverage_feature_id")?
            ));
            row["coverage_domain_id"] = json!(format!(
                "{source}:domain:{}",
                text(row, "coverage_domain_id")?
            ));
        }
    }
    ensure!(!domains.is_empty(), "coverage requires an explicit domain");
    let mut ids = BTreeSet::new();
    let mut domain_lookup = BTreeMap::new();
    for domain in &domains {
        let key = text(domain, "coverage_domain_id")?;
        ensure!(
            domain_lookup
                .insert(key.to_owned(), domain.clone())
                .is_none(),
            "duplicate coverage domain ID"
        );
    }
    for row in &predictions {
        let key = text(row, "coverage_feature_id")?;
        ensure!(
            ids.insert(key.to_owned()),
            "duplicate source coverage feature ID"
        );
        validate_regime(row)?;
        let domain = domain_lookup
            .get(text(row, "coverage_domain_id")?)
            .context("coverage domain reference missing")?;
        for field in ["operator_id", "technology", "footprint_id"] {
            ensure!(
                row[field] == domain[field],
                "coverage domain scope differs in {field}"
            );
        }
    }
    let input_predictions = predictions.len();
    let (mut predictions, areas) = partition(ctx, predictions, &source)?;
    if areas.as_array().is_some_and(|a| !a.is_empty()) {
        ctx.job.parameters["crs_operations"]
            .as_array_mut()
            .context("CRS operations absent")?
            .push(json!({
                "source_crs":"EPSG:7844","target_crs":"EPSG:9473",
                "operation_id":"GDA2020 / Australian Albers; native DuckDB Spatial ST_Transform",
                "accuracy_m":0.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
            }));
        ctx.job.parameters["crs_operations"].as_array_mut().unwrap().push(json!({
            "source_crs":"EPSG:9473","target_crs":"EPSG:7844",
            "operation_id":"Inverse GDA2020 / Australian Albers; native DuckDB Spatial ST_Transform",
            "accuracy_m":0.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"
        }));
    }
    predictions.sort_by_key(|r| r["coverage_feature_id"].as_str().unwrap_or("").to_owned());
    domains.sort_by_key(|r| r["coverage_domain_id"].as_str().unwrap_or("").to_owned());
    let hosts: BTreeSet<String> = predictions
        .iter()
        .map(|r| text(r, "host_network_id").map(str::to_owned))
        .collect::<Result<_>>()?;
    let mut brand_hosts: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for row in &predictions {
        if let Some(brand) = row["brand_id"].as_str() {
            brand_hosts
                .entry(text(row, "host_network_id")?.into())
                .or_default()
                .insert(brand.into());
        }
    }
    let diagnostics = json!({"source_family":format,"source_prediction_count":input_predictions,
        "prediction_count":predictions.len(),"domain_count":domains.len(),"distinct_host_count":hosts.len(),
        "brands_by_host":brand_hosts,"physical_independence_established":false,
        "unknown_completeness_domains":domains.iter().filter(|r|r["is_exhaustive"].is_null()).count(),
        "nonexhaustive_domains":domains.iter().filter(|r|r["is_exhaustive"]==false).count(),
        "tier_partition":"EPSG:9473 union duplicates then best-tier-first difference within footprint/release",
        "partition_precision_grid_m":if areas.as_array().is_some_and(|a|!a.is_empty()){json!(0.000001)}else{Value::Null},
        "exclusive_tier_areas":areas,"provider_standard_tier_acquisition":"conditional; only admitted local files",
        "absence_without_exhaustive_domain":"unknown","triple_zero_reachability":"not_established"});
    ctx.write_table("coverage_domain", domains)?;
    ctx.write_table("coverage_prediction", predictions)?;
    fs::remove_file(gpkg)?;
    Ok(diagnostics)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn row(regime: &str, tier: Value) -> Value {
        json!({"coverage_regime":regime,
        "standard_tier":tier,"indoor_outdoor":"outdoor_ground_level",
        "regime_evidence_url":"urn:synthetic:regime","map_reference_date":"2026-01-31",
        "publication_date":"2026-09-22"})
    }
    #[test]
    fn later_publication_does_not_reclassify_legacy() {
        assert!(validate_regime(&row("carrier_legacy", Value::Null)).is_ok());
        assert!(validate_regime(&row("carrier_legacy", json!("good"))).is_err());
    }
    #[test]
    fn unknown_is_not_a_standard_tier() {
        assert!(validate_regime(&row("unknown", Value::Null)).is_ok());
        assert!(validate_regime(&row("acma_2026", json!("unknown"))).is_err());
        assert!(validate_regime(&row("acma_2026", json!("good"))).is_ok());
    }
    #[test]
    fn standard_requires_outdoor_ground_level() {
        let mut r = row("acma_2026", json!("basic"));
        r["indoor_outdoor"] = json!("indoor");
        assert!(validate_regime(&r).is_err());
    }
}
