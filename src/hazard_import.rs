//! One bounded, reviewed GA historical-fire vector response.
//!
//! Source features are not necessarily incidents, burnt extent is not failure,
//! and source UTC dates do not establish active-fire or outage duration. Every
//! input feature survives in the admission audit, including invalid geometry
//! and reversed dates. Only valid, ordered-date features enter GeoParquet.
use crate::{
    contracts,
    runtime::{Context, run_tool, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, bail, ensure};
use chrono::{DateTime, SecondsFormat, Utc};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::Path,
};

const ADAPTER: &str = "ga_historical_fire_esrijson_v1";
const PUBLIC_SHA: &str = "bf88fa2381a38e554fec247bee5452299665cfd64cc52c3cc31fd86d27621bb2";
const QUALIFIED_RECEIPT: &str = include_str!("../fixtures/disaster-import/ga-fire-receipt.json");
const GDA94_OPERATION: &str = "+proj=pipeline +step +proj=axisswap +order=2,1 +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=push +v_3 +step +proj=cart +ellps=GRS80 +step +proj=helmert +x=0.06155 +y=-0.01087 +z=-0.04019 +rx=-0.0394924 +ry=-0.0327221 +rz=-0.0328979 +s=-0.009994 +convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3 +step +proj=unitconvert +xy_in=rad +xy_out=deg +step +proj=axisswap +order=2,1";
const LIMITATIONS: &str = "Historical publisher burnt-extent features, not current hazard, active-fire duration, a complete incident census, hazard intensity, outage, road closure or asset failure. Source incident IDs are absent; feature proxies do not establish independent incidents or cross-release identity. Prescribed burns, bushfires and unknown types remain separate. Source coordinate and operational time precision are unknown. Datum-operation accuracy is not boundary accuracy. Missing values remain unknown; reported zero area/perimeter are retained. No incident deduplication, source repair, date swapping, administrative assignment, infrastructure topology or failure inference is performed.";
const FIELDS: &[(&str, &str, Option<u64>)] = &[
    ("objectid", "esriFieldTypeOID", None),
    ("fire_id", "esriFieldTypeString", Some(200)),
    ("fire_name", "esriFieldTypeString", Some(255)),
    // Native Date storage width; it does not establish incident-time precision.
    ("ignition_date", "esriFieldTypeDate", Some(8)),
    ("capture_date", "esriFieldTypeString", Some(200)),
    ("extinguish_date", "esriFieldTypeDate", Some(8)),
    ("fire_type", "esriFieldTypeString", Some(50)),
    ("ignition_cause", "esriFieldTypeString", Some(200)),
    ("capt_method", "esriFieldTypeString", Some(200)),
    ("area_ha", "esriFieldTypeDouble", None),
    ("perim_km", "esriFieldTypeDouble", None),
    ("state", "esriFieldTypeString", Some(200)),
    ("agency", "esriFieldTypeString", Some(50)),
    ("globalid", "esriFieldTypeGlobalID", Some(38)),
    ("Shape__Area", "esriFieldTypeDouble", None),
    ("Shape__Length", "esriFieldTypeDouble", None),
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    expected_layer_id: u32,
    expected_state: String,
    expected_feature_count: usize,
    coordinate_operation: String,
    operation_accuracy_m: f64,
    operation_ballpark: bool,
    operation_evidence: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Response {
    object_id_field_name: String,
    unique_id_field: Value,
    global_id_field_name: String,
    geometry_properties: Value,
    geometry_type: String,
    spatial_reference: Value,
    fields: Vec<Value>,
    features: Vec<Value>,
    #[serde(default)]
    exceeded_transfer_limit: bool,
}

fn validate_receipt(receipt: &Value) -> Result<()> {
    if receipt["access_status"] == "synthetic" {
        ensure!(
            receipt["sha256"] != PUBLIC_SHA,
            "qualified public bytes cannot be relabelled synthetic"
        );
        let hash = receipt["sha256"]
            .as_str()
            .context("synthetic asset hash missing")?;
        ensure!(
            hash.len() == 64
                && receipt["source_id"] == "SYNTHETIC_GA_FIRE_HISTORY"
                && receipt["source_release_id"]
                    == format!("SYNTHETIC_GA_FIRE_HISTORY_{}", &hash[..16]),
            "synthetic GA source identity must remain explicitly synthetic"
        );
        ensure!(
            receipt["source_crs"] == "EPSG:4283"
                && receipt["period_type"] == "multi_year"
                && receipt["date_precision"] == "unknown",
            "synthetic GA source requires qualified GDA94 and unknown time precision"
        );
    } else {
        let expected = contracts::parse_json(QUALIFIED_RECEIPT)?;
        for (field, value) in expected
            .as_object()
            .context("qualified receipt object missing")?
        {
            ensure!(
                receipt[field] == *value,
                "qualified public receipt requires canonical {field}"
            );
        }
    }
    Ok(())
}

fn validate_dictionary(fields: &[Value]) -> Result<()> {
    ensure!(
        fields.len() == FIELDS.len(),
        "source dictionary field count changed"
    );
    let mut seen = BTreeSet::new();
    for field in fields {
        let name = field["name"]
            .as_str()
            .context("source dictionary field name missing")?;
        ensure!(seen.insert(name), "duplicate source dictionary field");
        let (_, kind, length) = FIELDS
            .iter()
            .find(|(n, _, _)| *n == name)
            .context("source dictionary contains an unqualified field")?;
        ensure!(
            field["type"] == *kind,
            "source dictionary type changed for {name}"
        );
        ensure!(
            field.get("length").and_then(Value::as_u64) == *length,
            "source dictionary width changed for {name}"
        );
        ensure!(
            field["domain"].is_null() && field["defaultValue"].is_null(),
            "source dictionary domain/default changed for {name}"
        );
    }
    Ok(())
}

fn optional_text<'a>(a: &'a Value, key: &str) -> Option<&'a str> {
    a[key].as_str().filter(|s| !s.trim().is_empty())
}

fn validate_attributes(a: &Value) -> Result<(i64, &str)> {
    let object = a
        .as_object()
        .context("source attributes must be an object")?;
    ensure!(
        object.len() == FIELDS.len()
            && FIELDS.iter().all(|(name, _, _)| object.contains_key(*name)),
        "source attribute field set changed"
    );
    for (name, kind, length) in FIELDS {
        let value = &a[name];
        if value.is_null() {
            ensure!(
                !matches!(*name, "objectid" | "globalid"),
                "source feature identity is missing"
            );
            continue;
        }
        match *kind {
            "esriFieldTypeOID" | "esriFieldTypeDate" => {
                ensure!(
                    value.as_i64().is_some(),
                    "source {name} must be an exact integer or null"
                );
            }
            "esriFieldTypeDouble" => {
                ensure!(
                    value.as_f64().is_some_and(|v| v.is_finite() && v >= 0.0),
                    "source {name} must be a finite nonnegative number or null"
                );
            }
            _ => {
                let text = value
                    .as_str()
                    .with_context(|| format!("source {name} must be text or null"))?;
                ensure!(
                    text.chars().count() as u64 <= length.unwrap(),
                    "source {name} exceeds field width"
                );
            }
        }
    }
    let oid = a["objectid"].as_i64().context("source objectid missing")?;
    ensure!(
        (0..=i32::MAX as i64).contains(&oid),
        "source objectid exceeds native OID range"
    );
    let globalid = optional_text(a, "globalid").context("source globalid missing")?;
    ensure!(
        optional_text(a, "fire_id").is_none(),
        "first bounded GA adapter has no qualified source incident identities"
    );
    Ok((oid, globalid))
}

/// Structural checks prevent the native reader from silently closing rings or
/// dropping a third ordinate. Native GDAL/GEOS still determines topology.
fn raw_geometry_status(feature: &Value) -> Result<&'static str> {
    let g = feature
        .get("geometry")
        .context("source feature geometry property missing")?;
    if g.is_null() {
        return Ok("missing_geometry");
    }
    let object = g
        .as_object()
        .context("source geometry must be an object or null")?;
    ensure!(
        object.len() == 1 && object.contains_key("rings"),
        "source polygon geometry shape changed"
    );
    let rings = g["rings"]
        .as_array()
        .context("source polygon rings must be an array")?;
    if rings.is_empty() {
        return Ok("empty_geometry");
    }
    for ring in rings {
        let points = ring
            .as_array()
            .context("source polygon ring must be an array")?;
        if points.len() < 4 || points.first() != points.last() {
            return Ok("invalid_geometry");
        }
        for point in points {
            let xy = point
                .as_array()
                .context("source polygon coordinate must be an array")?;
            if xy.len() != 2 {
                return Ok("unsupported_dimensions");
            }
            let x = xy[0].as_f64().context("source polygon X must be numeric")?;
            let y = xy[1].as_f64().context("source polygon Y must be numeric")?;
            // EPSG8048 area of use, independently of the narrower query envelope.
            // Whole source polygons may extend outside the acquisition envelope.
            if !x.is_finite()
                || !y.is_finite()
                || !(93.41..=173.34).contains(&x)
                || !(-60.55..=-8.47).contains(&y)
            {
                return Ok("invalid_coordinates");
            }
        }
    }
    Ok("native_candidate")
}

fn fire_type(value: Option<&str>) -> Result<&'static str> {
    Ok(match value {
        Some("Bushfire") => "bushfire",
        Some("Prescribed Burn") => "prescribed_burn",
        None | Some("Unknown") => "unknown",
        Some(other) => bail!("unqualified publisher fire type: {other}"),
    })
}

fn interval(a: &Value) -> (Option<String>, Option<String>, &'static str) {
    let (Some(start), Some(end)) = (a["ignition_date"].as_i64(), a["extinguish_date"].as_i64())
    else {
        return (None, None, "unknown_interval");
    };
    let (Some(start_dt), Some(end_dt)) = (
        DateTime::<Utc>::from_timestamp_millis(start),
        DateTime::<Utc>::from_timestamp_millis(end),
    ) else {
        return (None, None, "invalid_interval");
    };
    let start_text = start_dt.to_rfc3339_opts(SecondsFormat::AutoSi, true);
    let end_text = end_dt.to_rfc3339_opts(SecondsFormat::AutoSi, true);
    // Equal date-valued timestamps cannot establish a positive duration or an
    // exact instant when source operational precision is unknown.
    let status = if end <= start {
        "invalid_interval"
    // Containment of [start,end) permits end == product_end: that instant is
    // not part of the observed interval. The start must still precede it.
    } else if !(1_593_561_600_000..1_751_328_000_000).contains(&start) || end > 1_751_328_000_000 {
        "outside_product_period"
    } else {
        "valid_interval"
    };
    (Some(start_text), Some(end_text), status)
}

fn native_metadata(ctx: &Context, path: &Path, crs: i64) -> Result<Value> {
    let text = run_tool(
        ctx.tool("ogrinfo")?,
        &[
            "-ro".into(),
            "-so".into(),
            "-al".into(),
            "-json".into(),
            path.to_string_lossy().into_owned(),
        ],
        None,
    )?;
    let value = contracts::parse_json(&text)?;
    let layers = value["layers"]
        .as_array()
        .context("native vector metadata missing")?;
    ensure!(
        layers.len() == 1
            && layers[0]["geometryFields"][0]["coordinateSystem"]["projjson"]["id"]["authority"]
                == "EPSG"
            && layers[0]["geometryFields"][0]["coordinateSystem"]["projjson"]["id"]["code"] == crs,
        "native geometry CRS differs from reviewed source/target"
    );
    Ok(value)
}

fn native_rows(ctx: &Context, path: &Path) -> Result<BTreeMap<i64, Value>> {
    let rows = ctx.query(&format!(
        "SELECT objectid,globalid,ST_GeometryType(geom)::VARCHAR AS geometry_type,ST_IsValid(geom) AS valid,ST_IsEmpty(geom) AS empty,ST_HasZ(geom) AS has_z,ST_HasM(geom) AS has_m,ST_NPoints(geom) AS points,ST_XMin(geom) AS xmin,ST_YMin(geom) AS ymin,ST_XMax(geom) AS xmax,ST_YMax(geom) AS ymax,lower(hex(ST_AsWKB(geom))) AS geometry FROM ST_Read({}) ORDER BY objectid;",
        sql_literal(&path.to_string_lossy())
    ))?;
    let mut result = BTreeMap::new();
    for row in rows {
        let id = row["objectid"]
            .as_i64()
            .context("native source objectid lost")?;
        ensure!(
            result.insert(id, row).is_none(),
            "native conversion duplicated source identity"
        );
    }
    Ok(result)
}

fn native_valid(row: &Value) -> bool {
    row["valid"] == true
        && row["empty"] == false
        && row["has_z"] == false
        && row["has_m"] == false
        && row["geometry_type"] == "MULTIPOLYGON"
        && ["xmin", "ymin", "xmax", "ymax"]
            .iter()
            .all(|k| row[k].as_f64().is_some_and(f64::is_finite))
        && row["xmin"].as_f64().is_some_and(|x| x >= 93.41)
        && row["xmax"].as_f64().is_some_and(|x| x <= 173.34)
        && row["ymin"].as_f64().is_some_and(|x| x >= -60.55)
        && row["ymax"].as_f64().is_some_and(|x| x <= -8.47)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        p.expected_layer_id == 3 && p.expected_state == "QLD (Queensland)",
        "only qualified GA layer3/Queensland selection is admitted"
    );
    ensure!(
        (1..=1000).contains(&p.expected_feature_count),
        "expected complete feature count must be1..1000"
    );
    ensure!(
        !p.operation_ballpark
            && p.operation_accuracy_m.is_finite()
            && p.operation_accuracy_m >= 0.01
            && p.coordinate_operation
                .split_whitespace()
                .eq(GDA94_OPERATION.split_whitespace())
            && p.operation_evidence == "urn:dhe:qualified-proj:EPSG8048",
        "qualified grid-free EPSG8048 operation and accuracy required; substitutions and ballpark rejected"
    );
    ensure!(
        ctx.job.assets.len() == 1 && ctx.job.dependencies.is_empty(),
        "bounded hazard import requires one fires asset and no unrelated dependencies"
    );
    let asset = ctx.asset("fires")?.clone();
    validate_receipt(&asset.receipt)?;
    if asset.receipt["access_status"] != "synthetic" {
        ensure!(
            p.expected_feature_count == 19,
            "qualified original cohort has exactly19features"
        );
    }
    let source_id = asset.receipt["source_release_id"]
        .as_str()
        .context("source release ID missing")?
        .to_owned();
    let raw = contracts::parse_json(&fs::read_to_string(&asset.path)?)?;
    let response: Response =
        serde_json::from_value(raw.clone()).context("source_schema_drift: GA EsriJSON response")?;
    ensure!(
        response.object_id_field_name == "objectid"
            && response.global_id_field_name == "globalid"
            && response.unique_id_field == json!({"name":"objectid","isSystemMaintained":true})
            && response.geometry_properties
                == json!({"shapeAreaFieldName":"Shape__Area","shapeLengthFieldName":"Shape__Length","units":"esriDecimalDegrees"})
            && response.geometry_type == "esriGeometryPolygon",
        "source response identity/geometry metadata changed"
    );
    ensure!(
        response.spatial_reference == json!({"wkid":4283,"latestWkid":4283})
            && asset.receipt["source_crs"] == "EPSG:4283",
        "source response must declare qualified EPSG4283 GDA94"
    );
    ensure!(
        !response.exceeded_transfer_limit && response.features.len() == p.expected_feature_count,
        "complete bounded source feature count required; truncation is not admission"
    );
    validate_dictionary(&response.fields)?;
    let mut oid_set = BTreeSet::new();
    let mut globalid_set = BTreeSet::new();
    let mut candidates = Vec::new();
    let mut geometry_status = BTreeMap::new();
    for feature in &response.features {
        let object = feature
            .as_object()
            .context("source feature must be an object")?;
        ensure!(
            object.len() == 2
                && object.contains_key("attributes")
                && object.contains_key("geometry"),
            "source feature field set changed"
        );
        let (oid, globalid) = validate_attributes(&feature["attributes"])?;
        ensure!(oid_set.insert(oid), "duplicate source objectid");
        ensure!(
            globalid_set.insert(globalid.to_owned()),
            "duplicate source globalid"
        );
        ensure!(
            feature["attributes"]["state"] == p.expected_state,
            "source feature differs from selected custodian state"
        );
        fire_type(optional_text(&feature["attributes"], "fire_type"))?;
        let status = raw_geometry_status(feature)?;
        geometry_status.insert(oid, status);
        if status == "native_candidate" {
            candidates.push(feature.clone());
        }
    }
    let dictionary_hash = sha256_bytes(&serde_json::to_vec(&raw["fields"])?);
    let source_vector = ctx.output.join("hazard-native-4283.gpkg");
    let target_vector = ctx.output.join("hazard-native-7844.gpkg");
    let mut before = BTreeMap::new();
    let mut after = BTreeMap::new();
    let mut native_source_metadata = Value::Null;
    let mut native_target_metadata = Value::Null;
    if !candidates.is_empty() {
        let native_input = ctx.output.join("native-hazard-candidates.json");
        let mut native_json = raw.clone();
        native_json["features"] = json!(candidates);
        fs::write(&native_input, serde_json::to_vec(&native_json)?)?;
        native_metadata(ctx, &native_input, 4283)?;
        run_tool(
            ctx.tool("ogr2ogr")?,
            &[
                "-f".into(),
                "GPKG".into(),
                "-nln".into(),
                "fires".into(),
                "-nlt".into(),
                "PROMOTE_TO_MULTI".into(),
                "-lco".into(),
                "FID=qual_fid".into(),
                source_vector.to_string_lossy().into_owned(),
                native_input.to_string_lossy().into_owned(),
            ],
            None,
        )?;
        native_source_metadata = native_metadata(ctx, &source_vector, 4283)?;
        before = native_rows(ctx, &source_vector)?;
        run_tool(
            ctx.tool("ogr2ogr")?,
            &[
                "-f".into(),
                "GPKG".into(),
                "-nln".into(),
                "fires".into(),
                "-nlt".into(),
                "PROMOTE_TO_MULTI".into(),
                "-lco".into(),
                "FID=qual_fid".into(),
                "-s_srs".into(),
                "EPSG:4283".into(),
                "-t_srs".into(),
                "EPSG:7844".into(),
                "-ct".into(),
                GDA94_OPERATION.into(),
                target_vector.to_string_lossy().into_owned(),
                source_vector.to_string_lossy().into_owned(),
            ],
            None,
        )?;
        native_target_metadata = native_metadata(ctx, &target_vector, 7844)?;
        after = native_rows(ctx, &target_vector)?;
        ensure!(
            before.len() == candidates.len() && before.keys().eq(after.keys()),
            "native conversion changed source feature grain"
        );
        for f in &candidates {
            let (id, globalid) = validate_attributes(&f["attributes"])?;
            let b = before
                .get(&id)
                .context("native reader omitted a source feature")?;
            let a = after
                .get(&id)
                .context("native transformation omitted a source feature")?;
            ensure!(
                b["globalid"] == globalid
                    && a["globalid"] == globalid
                    && b["points"] == a["points"],
                "native conversion changed identity or vertex count"
            );
            if native_valid(b) {
                ensure!(
                    native_valid(a),
                    "datum transformation invalidated a valid source footprint"
                );
            } else {
                geometry_status.insert(id, "invalid_geometry");
            }
        }
    }
    let crs_operation = json!({"source_crs":"EPSG:4283","target_crs":"EPSG:7844",
        "operation_id":"EPSG:8048; native GDAL explicit grid-free GDA94 to GDA2020 Helmert",
        "accuracy_m":p.operation_accuracy_m,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"});
    ctx.job.parameters["crs_operations"] = if candidates.is_empty() {
        json!([])
    } else {
        json!([crs_operation.clone()])
    };
    let mut rows = Vec::new();
    let mut audit = Vec::new();
    let mut source_types = BTreeMap::<String, usize>::new();
    let mut admitted_types = BTreeMap::<String, usize>::new();
    let mut exclusions = BTreeMap::from([
        ("invalid_geometry", 0_usize),
        ("missing_geometry", 0),
        ("empty_geometry", 0),
        ("invalid_coordinates", 0),
        ("unsupported_dimensions", 0),
        ("invalid_interval", 0),
        ("unknown_interval", 0),
        ("outside_product_period", 0),
    ]);
    for feature in &response.features {
        let a = &feature["attributes"];
        let (oid, globalid) = validate_attributes(a)?;
        let kind = fire_type(optional_text(a, "fire_type"))?;
        *source_types.entry(kind.into()).or_default() += 1;
        let (start, end, time_status) = interval(a);
        let spatial_status = geometry_status[&oid];
        let reason = if spatial_status != "native_candidate" {
            Some(spatial_status)
        } else if time_status != "valid_interval" {
            Some(time_status)
        } else {
            None
        };
        let feature_id = format!("{}:{oid}:{globalid}", p.expected_layer_id);
        let hazard_id = format!("GA_FIRE_FEATURE:{}:{globalid}", p.expected_layer_id);
        let mut canonical = Value::Null;
        if let Some(reason) = reason {
            *exclusions
                .get_mut(reason)
                .context("unknown hazard exclusion state")? += 1;
        } else {
            let native = after
                .get(&oid)
                .context("admitted native geometry missing")?;
            let mut row = ctx.row("hazard_extent", Some(&source_id))?;
            for (key, value) in [
                ("hazard_id", json!(hazard_id)),
                ("feature_id", json!(feature_id)),
                ("source_event_id", Value::Null),
                ("identity_kind", json!("source_feature_proxy")),
                ("hazard_type", json!("fire")),
                ("evidence_kind", json!("observed_extent")),
                (
                    "footprint_meaning",
                    json!(
                        "Publisher historical burnt-extent feature; not a time-varying active-fire boundary or infrastructure failure"
                    ),
                ),
                ("fire_type", json!(kind)),
                ("fire_type_raw", json!(optional_text(a, "fire_type"))),
                ("observed_start", json!(start)),
                ("observed_end", json!(end)),
                ("time_status", json!("observed")),
                ("date_precision", json!("unknown")),
                ("time_basis", json!("source_epoch_ms_utc_declared")),
                ("temporal_status", json!("valid_interval")),
                ("source_timezone", json!("UTC")),
                (
                    "source_time_fields",
                    json!({"start_raw":a["ignition_date"],"end_raw":a["extinguish_date"],
                    "capture_raw":a["capture_date"],"encoding":"epoch_milliseconds","declared_timezone":"UTC"}),
                ),
                ("source_properties", a.clone()),
                ("capture_method", json!(optional_text(a, "capt_method"))),
                ("ignition_cause", json!(optional_text(a, "ignition_cause"))),
                ("scenario_horizon_year_status", json!("not_applicable")),
                (
                    "annual_exceedance_probability_status",
                    json!("not_applicable"),
                ),
                ("observation_state", json!("positive_extent")),
                ("quality_status", json!("source_reported")),
                (
                    "quality_note",
                    json!(
                        "Source footprint passed native validity and ordered-date gates. Capture method and positional/operational time precision remain unknown; source dates are not proof of continuous hazard or outage."
                    ),
                ),
                ("source_crs", json!("EPSG:4283")),
                ("geometry_status", json!("valid")),
                ("geometry", native["geometry"].clone()),
                ("limitations", json!(LIMITATIONS)),
            ] {
                row.insert(key.into(), value);
            }
            canonical = Value::Object(row);
            rows.push(canonical.clone());
            *admitted_types.entry(kind.into()).or_default() += 1;
        }
        audit.push(json!({"source_objectid":oid.to_string(),"source_globalid":globalid,
            "hazard_id":hazard_id,"feature_id":feature_id,"identity_kind":"source_feature_proxy",
            "raw_feature":feature,"source_geometry_sha256":sha256_bytes(&serde_json::to_vec(&feature["geometry"])?),
            "geometry_status":if spatial_status=="native_candidate"{"valid"}else{spatial_status},
            "temporal_status":time_status,"normalized_source_start":start,"normalized_source_end":end,
            "source_fire_type":a["fire_type"],"admitted":reason.is_none(),"exclusion_reason":reason,
            "native_before":before.get(&oid),"native_after":after.get(&oid),"canonical_evidence":canonical}));
    }
    let admitted = rows.len();
    ensure!(
        admitted + exclusions.values().sum::<usize>() == response.features.len(),
        "hazard admission count does not conserve source records"
    );
    ctx.write_table("hazard_extent", rows)?;
    let admission = json!({"schema_version":"0.1.0","adapter":ADAPTER,"source_release_id":source_id,
        "source_sha256":asset.receipt["sha256"],"source_layer_id":p.expected_layer_id,
        "source_crs":"EPSG:4283","canonical_crs":"EPSG:7844","field_dictionary":response.fields,
        "dictionary_sha256":dictionary_hash,"expected_complete_count":p.expected_feature_count,
        "source_feature_count":response.features.len(),"admitted_feature_count":admitted,
        "exclusion_policy":"First applicable geometry exclusion, then temporal exclusion; all independent statuses and original values retained. No source repair or date swapping.",
        "source_type_counts":source_types,"admitted_type_counts":admitted_types,"exclusion_counts":exclusions,
        "deduplication":{"automatic":"none","source_incident_ids_present":0,
            "reason":"No incident IDs or documented duplicate groups; repeated source keys rejected, distinct source features retained even when colocated."},
        "records":audit,"limitations":LIMITATIONS});
    fs::write(
        ctx.output.join("admission.json"),
        serde_json::to_vec_pretty(&admission)?,
    )?;
    let native = json!({"schema_version":"0.1.0","crs_operation":crs_operation,"coordinate_operation":GDA94_OPERATION,
        "execution_status":if candidates.is_empty(){"not_executed_no_spatial_candidates"}else{"native_transform_executed"},
        "operation_ballpark":false,"operation_evidence":p.operation_evidence,"grid_files_required":[],"grid_files_used":[],
        "network_access":"denied_by_inherited_offline_guard","geometry_repair":"none","date_repair":"none",
        "source_coordinate_accuracy_m":null,"source_coordinate_accuracy_m_status":"unknown",
        "gdal_system_proj_version":ctx.runtime.proj_version,"duckdb_embedded_proj_version":ctx.runtime.duckdb_proj_version,
        "source_candidate_count":candidates.len(),"source_metadata":native_source_metadata,"target_metadata":native_target_metadata,
        "native_source_validation":before.values().collect::<Vec<_>>(),"native_target_validation":after.values().collect::<Vec<_>>()});
    fs::write(
        ctx.output.join("native-operation.json"),
        serde_json::to_vec_pretty(&native)?,
    )?;
    Ok(
        json!({"adapter":ADAPTER,"source_release_id":source_id,"source_feature_count":response.features.len(),
        "admitted_feature_count":admitted,"excluded_feature_count":response.features.len()-admitted,
        "exclusion_counts":exclusions,"source_type_counts":source_types,"admitted_type_counts":admitted_types,
        "canonical_table":"hazard_extent","analysis_mode":"historical_exposure_input_only",
        "incident_identity":"source_feature_proxy","geometry_repair":"none","limitations":LIMITATIONS}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Map;

    #[test]
    fn reversed_dates_are_never_swapped() {
        let (start, end, status) = interval(
            &json!({"ignition_date":1603324800000_i64,"extinguish_date":1601683200000_i64}),
        );
        assert_eq!(status, "invalid_interval");
        assert_eq!(start.as_deref(), Some("2020-10-22T00:00:00Z"));
        assert_eq!(end.as_deref(), Some("2020-10-03T00:00:00Z"));
    }

    #[test]
    fn unknown_fire_type_never_inferred_from_name() {
        assert_eq!(fire_type(Some("Unknown")).unwrap(), "unknown");
        assert_eq!(fire_type(None).unwrap(), "unknown");
        assert!(fire_type(Some("planned-looking-name/P/2023")).is_err());
    }

    #[test]
    fn equal_source_dates_do_not_invent_an_instant_or_duration() {
        let (start, end, status) = interval(
            &json!({"ignition_date":1609459200000_i64,"extinguish_date":1609459200000_i64}),
        );
        assert_eq!(status, "invalid_interval");
        assert_eq!(start, end);
        assert_eq!(start.as_deref(), Some("2021-01-01T00:00:00Z"));
    }

    #[test]
    fn half_open_interval_can_end_at_product_cutoff() {
        let (_, end, status) = interval(
            &json!({"ignition_date":1751241600000_i64,"extinguish_date":1751328000000_i64}),
        );
        assert_eq!(status, "valid_interval");
        assert_eq!(end.as_deref(), Some("2025-07-01T00:00:00Z"));
    }

    #[test]
    fn product_cutoff_does_not_admit_time_outside_its_half_open_support() {
        for (start, end) in [
            (1593561599999_i64, 1593561600001_i64),
            (1751241600000_i64, 1751328000001_i64),
            (1751328000000_i64, 1751414400000_i64),
        ] {
            assert_eq!(
                interval(&json!({"ignition_date":start,"extinguish_date":end})).2,
                "outside_product_period"
            );
        }
    }

    #[test]
    fn source_epoch_fraction_is_not_truncated() {
        let mut a = Map::from_iter(
            FIELDS
                .iter()
                .map(|(name, _, _)| (name.to_string(), Value::Null)),
        );
        a.insert("objectid".into(), json!(7));
        a.insert(
            "globalid".into(),
            json!("00000007-0000-0000-0000-000000000000"),
        );
        a.insert("ignition_date".into(), json!(1609459200000.5_f64));
        assert!(validate_attributes(&Value::Object(a)).is_err());
    }
}
