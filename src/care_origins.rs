//! Explicit representative points for native population supports.
use crate::{
    contracts,
    geography::{codes, text_parameter},
    runtime::{Context, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde_json::{Value, json};
use std::{collections::BTreeMap, fs};

fn population_value(row: &Value, basis: &str) -> Result<(Value, Value)> {
    ensure!(
        matches!(basis, "source_count" | "population_estimate"),
        "unsupported population basis"
    );
    let status_field = format!("{basis}_status");
    if row[basis].is_null() {
        ensure!(
            row[status_field.as_str()] != "observed" && row[status_field.as_str()] != "estimated",
            "known population cannot be null"
        );
        return Ok((Value::Null, row[status_field.as_str()].clone()));
    }
    let value = if basis == "source_count" {
        let count = row[basis]
            .as_u64()
            .context("source count must be a nonnegative exact integer")?;
        ensure!(
            count <= 9_007_199_254_740_991,
            "source count exceeds exact binary64 integer support"
        );
        count as f64
    } else {
        row[basis]
            .as_f64()
            .context("population must be numeric or explicitly unavailable")?
    };
    ensure!(
        value.is_finite() && value >= 0.0,
        "invalid population value"
    );
    Ok((json!(value), json!("estimated")))
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.assets.is_empty(),
        "origins derive only from qualified population and boundary dependencies"
    );
    let p = ctx.job.parameters.clone();
    let area_type = text_parameter(&p, "area_type")?;
    let geography_version = text_parameter(&p, "geography_version")?;
    let concept = text_parameter(&p, "population_concept")?;
    let period = text_parameter(&p, "reference_period")?;
    let method = text_parameter(&p, "origin_method")?;
    let basis = text_parameter(&p, "population_basis")?;
    ensure!(
        matches!(method, "point_on_surface" | "centroid"),
        "origin generator supports point_on_surface or centroid only"
    );
    let selected = codes(&p, "area_codes")?;
    let mut populations = BTreeMap::new();
    for row in contracts::rows(&ctx.bundle, "population") {
        if row["area_type"] == area_type
            && row["geography_version"] == geography_version
            && row["population_concept"] == concept
            && row["reference_period"] == period
            && row["area_code"]
                .as_str()
                .is_some_and(|code| selected.contains(code))
        {
            populations.insert(row["area_code"].as_str().unwrap().to_owned(), row.clone());
        }
    }
    ensure!(
        populations.len() == selected.len(),
        "requested native population supports are missing"
    );
    let mut shapes = Vec::new();
    for code in &selected {
        let area = contracts::rows(&ctx.bundle, "area")
            .iter()
            .find(|row| {
                row["area_type"] == area_type
                    && row["area_code"] == *code
                    && row["geography_version"] == geography_version
            })
            .context("origin area dependency missing")?;
        ensure!(
            area["is_spatial"] == true && area["geometry"].is_string(),
            "nonspatial population support cannot acquire an invented origin"
        );
        shapes.push(json!({"area_code":code,"geometry":area["geometry"]}));
    }
    let input = ctx.output.join("origin-shapes.json");
    fs::write(&input, serde_json::to_vec(&shapes)?)?;
    let function = if method == "point_on_surface" {
        "ST_PointOnSurface"
    } else {
        "ST_Centroid"
    };
    let points = ctx.query(&format!(
        "WITH native AS (SELECT area_code,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy:=true) AS g FROM read_json({},columns={{area_code:'VARCHAR',geometry:'VARCHAR'}})), model AS (SELECT area_code,g,{function}(g) AS p FROM native) SELECT area_code,lower(ST_AsHEXWKB(ST_Transform(p,'EPSG:9473','EPSG:7844',always_xy:=true))) AS geometry,ST_Covers(g,p) AS inside_native_polygon FROM model ORDER BY area_code;",
        sql_literal(&input.to_string_lossy())
    ))?;
    ensure!(
        points.len() == selected.len(),
        "native origin operation dropped a support"
    );
    let mut rows = Vec::new();
    let mut diagnostics = Vec::new();
    for point in points {
        let code = point["area_code"]
            .as_str()
            .context("native origin area code missing")?;
        let source = &populations[code];
        let (population, status) = population_value(source, basis)?;
        let identity = json!([
            ctx.run_id,
            area_type,
            code,
            geography_version,
            concept,
            period,
            method,
            basis
        ]);
        let origin_id = format!(
            "care_origin_{}",
            sha256_bytes(&serde_json::to_vec(&identity)?)
        );
        rows.push(json!({"schema_version":"0.1.0","source_release_id":source["source_release_id"],"run_id":ctx.run_id,
            "origin_id":origin_id,"area_type":area_type,"area_code":code,"geography_version":geography_version,
            "population_concept":concept,"reference_period":period,"population_basis":basis,"sampling_weight":1.0,
            "population":population,"population_status":status,"origin_method":method,
            "support_note":"One projected area representative point; not a household, observed population location or assumed road position. Population is uniform at this model support only.",
            "geometry":point["geometry"]}));
        diagnostics.push(json!({"origin_id":origin_id,"area_code":code,"inside_native_polygon":point["inside_native_polygon"],"native_population_status":source[format!("{basis}_status")],"sampling_weight":1.0}));
    }
    ctx.job.parameters["crs_operations"] = json!([
        {"source_crs":"EPSG:7844","target_crs":"EPSG:9473","operation_id":"EPSG:9822_GDA2020_Australian_Albers_same_datum","accuracy_m":null,"accuracy_m_status":"not_applicable","grid_files":[],"axis_order":"xy"},
        {"source_crs":"EPSG:9473","target_crs":"EPSG:7844","operation_id":"inverse_EPSG:9822_GDA2020_Australian_Albers_same_datum","accuracy_m":null,"accuracy_m_status":"not_applicable","grid_files":[],"axis_order":"xy"}
    ]);
    ctx.write_table("care_origin", rows)?;
    Ok(
        json!({"origin_method":method,"population_basis":basis,"origins":diagnostics,"population_location_observed":false,
        "routing_requirement":"Use these exact origin IDs from the verified dependency; enforce the declared maximum origin/destination road snap distance.",
        "limits":"No population-density surface or household locations were admitted. Point-on-surface ensures polygon membership, not residence or road access; centroid may lie outside an irregular polygon."}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn representative_population_keeps_zero_and_suppression_distinct() {
        let zero = json!({"source_count":0,"source_count_status":"observed"});
        assert_eq!(
            population_value(&zero, "source_count").unwrap(),
            (json!(0.0), json!("estimated"))
        );
        let suppressed = json!({"source_count":null,"source_count_status":"suppressed"});
        assert_eq!(
            population_value(&suppressed, "source_count").unwrap(),
            (Value::Null, json!("suppressed"))
        );
    }

    #[test]
    fn population_source_field_is_an_explicit_choice() {
        let row = json!({"source_count":100,"source_count_status":"observed","population_estimate":60.0,"population_estimate_status":"estimated"});
        assert_eq!(
            population_value(&row, "source_count").unwrap().0,
            json!(100.0)
        );
        assert_eq!(
            population_value(&row, "population_estimate").unwrap().0,
            json!(60.0)
        );
        assert!(population_value(&row, "headcount").is_err());
    }

    #[test]
    fn source_count_is_bounded_before_float_conversion() {
        let row =
            json!({"source_count":9_007_199_254_740_993_u64,"source_count_status":"observed"});
        assert!(population_value(&row, "source_count").is_err());
    }
}
