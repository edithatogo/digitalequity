//! Bounded ABS boundary normalization and exact, versioned area crosswalks.
//! Geometry operations are delegated to the pinned GDAL/GEOS/PROJ engines.
use crate::{
    contracts,
    runtime::{Context, run_tool, sql_ident, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::Path,
};

pub(crate) fn text_parameter<'a>(parameters: &'a Value, name: &str) -> Result<&'a str> {
    parameters[name]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("nonempty text parameter {name} is required"))
}

pub(crate) fn codes(parameters: &Value, name: &str) -> Result<BTreeSet<String>> {
    let values = parameters[name]
        .as_array()
        .with_context(|| format!("bounded {name} array is required"))?;
    ensure!(
        !values.is_empty() && values.len() <= 10_000,
        "{name} must contain 1..10000 codes"
    );
    let mut out = BTreeSet::new();
    for value in values {
        let code = value
            .as_str()
            .filter(|v| !v.trim().is_empty())
            .context("area codes must be nonempty TEXT")?;
        ensure!(
            out.insert(code.to_string()),
            "duplicate requested area code {code}"
        );
    }
    Ok(out)
}

pub(crate) fn code_filter(column: &str, selected: &BTreeSet<String>) -> String {
    format!(
        "{} IN ({})",
        sql_ident(column),
        selected
            .iter()
            .map(|s| sql_literal(s))
            .collect::<Vec<_>>()
            .join(",")
    )
}

fn dataset_path(path: &Path) -> String {
    if path
        .extension()
        .is_some_and(|e| e.eq_ignore_ascii_case("zip"))
    {
        format!("/vsizip/{}", path.to_string_lossy())
    } else {
        path.to_string_lossy().into_owned()
    }
}

fn inspect_crs(
    metadata: &Value,
    layer_name: &str,
    claimed: &str,
    code_column: &str,
) -> Result<i64> {
    let layer = metadata["layers"]
        .as_array()
        .context("GDAL metadata has no layers")?
        .iter()
        .find(|l| l["name"] == layer_name)
        .context("requested layer not found")?;
    let fields = layer["fields"].as_array().context("layer fields missing")?;
    let code = fields
        .iter()
        .find(|f| f["name"] == code_column)
        .context("code column not present")?;
    ensure!(
        code["type"] == "String",
        "area identifiers must be source TEXT; numeric inference is not allowed"
    );
    let geometry_fields = layer["geometryFields"]
        .as_array()
        .context("geometry field missing")?;
    ensure!(
        geometry_fields.len() == 1,
        "one declared geometry field is required"
    );
    let crs = &geometry_fields[0]["coordinateSystem"]["projjson"]["id"];
    ensure!(crs["authority"] == "EPSG", "unidentified source CRS");
    let epsg = crs["code"]
        .as_i64()
        .context("source CRS has no EPSG code")?;
    ensure!(
        claimed == format!("EPSG:{epsg}"),
        "source CRS differs from its immutable receipt"
    );
    ensure!(
        [7844, 9473].contains(&epsg),
        "this adapter qualifies GDA2020 7844/9473 only; another datum needs a reviewed operation and grid receipt"
    );
    Ok(epsg)
}

fn operation(source: i64, target: i64) -> Value {
    json!({"source_crs":format!("EPSG:{source}"),"target_crs":format!("EPSG:{target}"),
        "operation_id":if source == target {"identity_xy"} else {"EPSG:9822_GDA2020_Australian_Albers_same_datum"},
        "accuracy_m":null,"accuracy_m_status":"not_applicable","grid_files":[],"axis_order":"xy"})
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("boundaries")?.clone();
    let p = ctx.job.parameters.clone();
    let layer = text_parameter(&p, "layer")?;
    let area_type = text_parameter(&p, "area_type")?;
    let geography_version = text_parameter(&p, "geography_version")?;
    ensure!(
        asset.receipt["native_geography"] == format!("{area_type}:{geography_version}"),
        "boundary geography/version must equal the immutable source receipt"
    );
    let code_column = text_parameter(&p, "code_column")?;
    let name_column = p["name_column"].as_str();
    let selected = codes(&p, "codes")?;
    let nonspatial: BTreeSet<_> = p["nonspatial_codes"]
        .as_array()
        .map(|a| {
            a.iter()
                .filter_map(Value::as_str)
                .map(str::to_string)
                .collect()
        })
        .unwrap_or_default();
    ensure!(
        nonspatial.is_subset(&selected),
        "nonspatial codes must be explicitly selected"
    );
    let source = dataset_path(&asset.path);
    let metadata = contracts::parse_json(&run_tool(
        ctx.tool("ogrinfo")?,
        &[
            "-ro".into(),
            "-so".into(),
            "-json".into(),
            "-if".into(),
            "ESRI Shapefile".into(),
            "-if".into(),
            "GPKG".into(),
            "-if".into(),
            "GeoJSON".into(),
            source.clone(),
            layer.into(),
        ],
        None,
    )?)?;
    ensure!(
        ["ESRI Shapefile", "GPKG", "GeoJSON"]
            .contains(&metadata["driverShortName"].as_str().unwrap_or("")),
        "boundary adapter accepts only self-contained Shapefile ZIP, GeoPackage or synthetic GeoJSON sources"
    );
    ensure!(
        asset
            .path
            .extension()
            .and_then(|s| s.to_str())
            .is_some_and(
                |s| ["zip", "gpkg", "geojson", "json"].contains(&s.to_ascii_lowercase().as_str())
            ),
        "boundary source must be a hashed self-contained package; loose shapefile sidecars are not qualified"
    );
    let epsg = inspect_crs(
        &metadata,
        layer,
        asset.receipt["source_crs"]
            .as_str()
            .context("source CRS is required")?,
        code_column,
    )?;
    if let Some(column) = name_column {
        ensure!(
            metadata["layers"]
                .as_array()
                .unwrap()
                .iter()
                .find(|l| l["name"] == layer)
                .unwrap()["fields"]
                .as_array()
                .unwrap()
                .iter()
                .any(|f| f["name"] == column),
            "name column not present"
        );
    }
    fs::write(
        ctx.output.join("source-geometry-metadata.json"),
        serde_json::to_vec_pretty(&metadata)?,
    )?;
    let normalized = ctx.output.join("boundaries.gpkg");
    // Keep dimensions and CRS intact until they have been tested. PROMOTE_TO_MULTI
    // changes only the container type; it neither repairs topology nor reprojects.
    run_tool(
        ctx.tool("ogr2ogr")?,
        &[
            "-f".into(),
            "GPKG".into(),
            normalized.to_string_lossy().into_owned(),
            "-if".into(),
            "ESRI Shapefile".into(),
            "-if".into(),
            "GPKG".into(),
            "-if".into(),
            "GeoJSON".into(),
            source,
            layer.into(),
            "-nln".into(),
            "boundaries".into(),
            "-nlt".into(),
            "PROMOTE_TO_MULTI".into(),
            "-where".into(),
            code_filter(code_column, &selected),
        ],
        None,
    )?;
    let label = name_column.map(sql_ident).unwrap_or_else(|| {
        format!(
            "{} || CAST({} AS VARCHAR)",
            sql_literal(&format!("{area_type} ")),
            sql_ident(code_column)
        )
    });
    let raw = format!("ST_Read({})", sql_literal(&normalized.to_string_lossy()));
    let transformed = if epsg == 7844 {
        "geom".into()
    } else {
        "ST_Transform(geom, 'EPSG:9473', 'EPSG:7844', always_xy := true)".to_string()
    };
    let rows = ctx.query(&format!("SELECT CAST({code} AS VARCHAR) AS code, {label} AS name,
        geom IS NULL AS absent,
        CASE WHEN geom IS NULL THEN NULL ELSE ST_IsValid(geom) AND NOT ST_IsEmpty(geom)
          AND NOT ST_HasZ(geom) AND NOT ST_HasM(geom) AND ST_GeometryType(geom)::VARCHAR='MULTIPOLYGON' END AS valid,
        CASE WHEN geom IS NULL THEN NULL ELSE lower(ST_AsHEXWKB({transformed})) END AS geometry
        FROM {raw} ORDER BY {code};",code=sql_ident(code_column)))?;
    let mut seen = BTreeSet::new();
    let mut output = Vec::new();
    let mut quarantined = Vec::new();
    for row in rows {
        let code = row["code"].as_str().context("boundary code is null")?;
        ensure!(
            seen.insert(code.to_string()),
            "duplicate boundary code {code}"
        );
        ensure!(
            selected.contains(code),
            "native boundary filter returned an unselected code"
        );
        let absent = row["absent"] == true;
        if (absent && !nonspatial.contains(code))
            || (!absent && nonspatial.contains(code))
            || (!absent && row["valid"] != true)
        {
            quarantined.push(json!({"area_code":code,"reason":"geometry null/validity/dimensionality disagrees with the declared support"}));
            continue;
        }
        let mut value = ctx.row("area", asset.receipt["source_release_id"].as_str())?;
        value.extend(json!({"area_type":area_type,"area_code":code,"geography_version":geography_version,
            "area_name":row["name"].as_str().filter(|s| !s.is_empty()).context("boundary name missing")?,
            "valid_from":text_parameter(&p,"valid_from")?,"valid_to":p.get("valid_to").cloned().unwrap_or(Value::Null),
            "publisher":asset.receipt["publisher"],"boundary_version":asset.receipt["release_label"],
            "is_spatial":!absent,"geometry":row["geometry"]}).as_object().unwrap().clone());
        output.push(Value::Object(value));
    }
    ensure!(
        seen == selected,
        "one or more requested boundary codes were absent from the source"
    );
    ensure!(
        quarantined.is_empty(),
        "boundary quarantine (no partial import): {}",
        json!(quarantined)
    );
    let n = output.len();
    ctx.write_table("area", output)?;
    ctx.job.parameters["crs_operations"] = json!([operation(epsg, 7844)]);
    Ok(
        json!({"adapter":"abs_boundary_file_v1","rows":n,"source_crs":format!("EPSG:{epsg}"),
        "canonical_crs":"EPSG:7844","nonspatial_codes":nonspatial,"geometry_repair":"none",
        "source_geometry_sha256":asset.receipt["sha256"],"native_metadata":"source-geometry-metadata.json"}),
    )
}

fn finish_weights(
    intersections: &[Value],
    source_codes: &BTreeSet<String>,
) -> Result<(BTreeMap<String, f64>, Vec<Value>)> {
    let mut sums: BTreeMap<String, f64> = source_codes.iter().map(|c| (c.clone(), 0.0)).collect();
    for row in intersections {
        let source = row["source_code"].as_str().context("source code missing")?;
        let weight = row["weight"]
            .as_f64()
            .context("intersection weight missing")?;
        ensure!(
            weight.is_finite() && weight > 0.0 && weight <= 1.0 + 1e-10,
            "invalid intersection weight"
        );
        *sums
            .get_mut(source)
            .context("intersection source not selected")? += weight;
    }
    let mut residuals = BTreeMap::new();
    let mut unsupported = Vec::new();
    for (source, sum) in sums {
        ensure!(
            sum <= 1.0 + 1e-8,
            "target geometries overlap within source {source}: weight sum {sum}"
        );
        let residual = (1.0 - sum).max(0.0);
        residuals.insert(source.clone(), residual);
        if sum == 0.0 {
            unsupported.push(
                json!({"source_area_code":source,"uncovered_weight":1.0,"status":"unmapped"}),
            );
        }
    }
    Ok((residuals, unsupported))
}

pub fn crosswalk(ctx: &mut Context) -> Result<Value> {
    let p = ctx.job.parameters.clone();
    let source_type = text_parameter(&p, "source_area_type")?;
    let source_version = text_parameter(&p, "source_geography_version")?;
    let target_type = text_parameter(&p, "target_area_type")?;
    let target_version = text_parameter(&p, "target_geography_version")?;
    let requested_sources = codes(&p, "source_codes")?;
    let requested_targets = codes(&p, "target_codes")?;
    let mut selected = Vec::new();
    let mut source_spatial = BTreeSet::new();
    let mut found_sources = BTreeSet::new();
    let mut found_targets = BTreeSet::new();
    let mut nonspatial = Vec::new();
    for row in contracts::rows(&ctx.bundle, "area") {
        let code = row["area_code"].as_str().context("area code missing")?;
        let source = row["area_type"] == source_type
            && row["geography_version"] == source_version
            && requested_sources.contains(code);
        let target = row["area_type"] == target_type
            && row["geography_version"] == target_version
            && requested_targets.contains(code);
        for (include, role) in [(source, "source"), (target, "target")] {
            if !include {
                continue;
            }
            if source && role == "source" {
                found_sources.insert(code.to_string());
            }
            if target && role == "target" {
                found_targets.insert(code.to_string());
            }
            if row["is_spatial"] != true {
                nonspatial.push(json!({"role":role,"area_type":row["area_type"],"area_code":code,"geography_version":row["geography_version"],"status":"nonspatial"}));
                continue;
            }
            if role == "source" {
                source_spatial.insert(code.to_string());
            }
            selected.push(json!({"role":role,"code":code,"geometry":row["geometry"]}));
        }
    }
    ensure!(
        found_sources == requested_sources && found_targets == requested_targets,
        "crosswalk requires every requested full geography key; missing or mixed vintage"
    );
    ensure!(!selected.is_empty(), "no spatial support selected");
    let input = ctx.output.join("crosswalk-input.json");
    fs::write(&input, serde_json::to_vec(&selected)?)?;
    ctx.execute(&format!(
        "CREATE TABLE crosswalk_geometries AS SELECT role,code,
        ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy := true) AS geom
        FROM read_json({},columns={{role:'VARCHAR',code:'VARCHAR',geometry:'VARCHAR'}});",
        sql_literal(&input.to_string_lossy())
    ))?;
    let bad = ctx.query("SELECT count(*) AS n FROM crosswalk_geometries WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom) OR ST_Area(geom)<=0;")?;
    ensure!(
        bad[0]["n"] == 0,
        "crosswalk has invalid, empty or zero-area support"
    );
    // A weight sum of one alone is insufficient: an overlap can be cancelled by
    // an uncovered gap. Compare the summed intersection area with its union.
    let overlaps = ctx.query(
        "WITH intersections AS (
        SELECT s.code,ST_Area(s.geom) AS source_area,ST_Intersection(s.geom,t.geom) AS geom
        FROM crosswalk_geometries s JOIN crosswalk_geometries t
        ON s.role='source' AND t.role='target' AND ST_Intersects_Extent(s.geom,t.geom))
        SELECT code,sum(ST_Area(geom))-ST_Area(ST_Union_Agg(geom)) AS overlap_area,
        greatest(0.000001,max(source_area)*0.0000000001) AS tolerance_area
        FROM intersections GROUP BY code;",
    )?;
    for overlap in &overlaps {
        ensure!(
            overlap["overlap_area"]
                .as_f64()
                .context("overlap diagnostic missing")?
                <= overlap["tolerance_area"]
                    .as_f64()
                    .context("overlap tolerance missing")?,
            "target intersections overlap within source {} even if uncovered gaps offset their weight sum",
            overlap["code"]
        );
    }
    let select = |accelerated: bool| {
        format!("SELECT source_code,target_code,intersection_area/source_area AS weight FROM (
        SELECT s.code AS source_code,t.code AS target_code,ST_Area(s.geom) AS source_area,
        ST_Area(ST_Intersection(s.geom,t.geom)) AS intersection_area
        FROM crosswalk_geometries s JOIN crosswalk_geometries t ON s.role='source' AND t.role='target' {}
        ) WHERE intersection_area>0 ORDER BY source_code,target_code;",
        if accelerated {"AND ST_Intersects_Extent(s.geom,t.geom)"} else {""})
    };
    let intersections = ctx.query(&select(true))?;
    let candidate_checked = p["verify_candidates"] == true;
    if candidate_checked {
        ensure!(
            requested_sources
                .len()
                .saturating_mul(requested_targets.len())
                <= 100_000,
            "all-pairs qualification is bounded to 100000 pairs"
        );
        let exact = ctx.query(&select(false))?;
        ensure!(
            intersections == exact,
            "accelerated candidate join omitted or changed an exact intersection"
        );
    }
    let (residuals, unsupported) = finish_weights(&intersections, &source_spatial)?;
    let mut output = Vec::new();
    for row in &intersections {
        let code = row["source_code"].as_str().unwrap();
        let mut value = ctx.row("area_crosswalk", None)?;
        value.extend(json!({"source_area_type":source_type,"source_area_code":code,"source_geography_version":source_version,
            "target_area_type":target_type,"target_area_code":row["target_code"],"target_geography_version":target_version,
            "weight":row["weight"].as_f64().unwrap().min(1.0),"weight_basis":"area",
            "reference_period":text_parameter(&p,"reference_period")?,
            "period_type":text_parameter(&p,"period_type")?,"date_precision":text_parameter(&p,"date_precision")?,
            "method":"GEOS_exact_intersection_EPSG9473","uncovered_weight":residuals[code],"quality_status":"estimated"})
            .as_object().unwrap().clone());
        output.push(Value::Object(value));
    }
    let n = output.len();
    ctx.write_table("area_crosswalk", output)?;
    ctx.job.parameters["crs_operations"] = json!([operation(7844, 9473)]);
    Ok(
        json!({"rows":n,"basis":"area","area_crs":"EPSG:9473","area_unit":"m2",
        "unmapped_source_support":unsupported,"nonspatial_support":nonspatial,
        "uncovered_by_source":residuals,"residual_rule":"count once per full source key and target type/version/basis/period",
        "candidate_join":"conservative bounding boxes then exact GEOS intersection","all_pairs_checked":candidate_checked,
        "overlap_check":"summed intersection area minus union area per source",
        "overlap_tolerance_m2":"max(0.000001, source_area_m2 * 0.0000000001)",
        "sliver_rule":"retain every strictly positive exact intersection; no renormalisation"}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn identifiers_remain_text_and_unique() {
        assert_eq!(
            codes(&json!({"codes":["00123"]}), "codes")
                .unwrap()
                .first()
                .unwrap(),
            "00123"
        );
        assert!(codes(&json!({"codes":[123]}), "codes").is_err());
        assert!(codes(&json!({"codes":["00123","00123"]}), "codes").is_err());
    }
    #[test]
    fn residual_is_not_renormalised_and_unmapped_is_explicit() {
        let selected = BTreeSet::from(["00123".into(), "island".into()]);
        let (r, u) =
            finish_weights(&[json!({"source_code":"00123","weight":0.9})], &selected).unwrap();
        assert!((r["00123"] - 0.1).abs() < 1e-12);
        assert_eq!(r["island"], 1.0);
        assert_eq!(u.len(), 1);
    }
    #[test]
    fn overlapping_target_mass_fails() {
        assert!(
            finish_weights(
                &[
                    json!({"source_code":"a","weight":0.6}),
                    json!({"source_code":"a","weight":0.6})
                ],
                &BTreeSet::from(["a".into()])
            )
            .is_err()
        );
    }
    #[test]
    fn missing_or_changed_source_crs_fails() {
        let v = json!({"layers":[{"name":"x","fields":[{"name":"code","type":"String"}],"geometryFields":[{"coordinateSystem":{"projjson":{"id":{"authority":"EPSG","code":7844}}}}]}]});
        assert_eq!(inspect_crs(&v, "x", "EPSG:7844", "code").unwrap(), 7844);
        assert!(inspect_crs(&v, "x", "EPSG:9473", "code").is_err());
        assert!(inspect_crs(&json!({"layers":[{"name":"x","fields":[{"name":"code","type":"String"}],"geometryFields":[{}]}]}),"x","EPSG:7844","code").is_err());
    }
}
