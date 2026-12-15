//! Bounded offline hospital metadata admission with separately qualified sites.
//!
//! MyHospitals coordinates have no qualified datum in this adapter. Canonical
//! points come only from a reviewed identity mapping to a declared GDA2020
//! QSpatial hospital footprint. They represent grounds, not entrances/readiness.
use crate::{
    contracts,
    runtime::{Context, require_self_contained_json_vector, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, bail, ensure};
use chrono::{DateTime, NaiveDateTime};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

const ADAPTER: &str = "myhospitals_qspatial_v1";
const LOCATION_METHOD: &str = "projected_point_on_surface_EPSG9473_to_7844";
const LOCATION_FIELDS: &[&str] = &[
    "objectid",
    "feature_type",
    "function",
    "name",
    "attribute_source",
    "attribute_date",
    "additional_names",
    "add_names_source",
    "feature_source",
    "feature_date",
    "operational_status",
    "pfi",
    "ufi",
    "dimension_m2",
    "upper_scale",
    "text_note",
    "add_information",
    "globalid",
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    selected_codes: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct IdentityMapping {
    schema_version: String,
    kind: String,
    hospital_source_sha256: String,
    location_source_sha256: String,
    method: String,
    location_method: String,
    entries: Vec<IdentityEntry>,
    evidence: Vec<IdentityEvidence>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct IdentityEntry {
    reporting_unit_code: String,
    reporting_unit_name: String,
    pfi: String,
    ufi: String,
    location_name: String,
    match_basis: String,
    evidence_ids: Vec<String>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct IdentityEvidence {
    evidence_id: String,
    url: String,
    document_sha256: String,
    document_utf8: String,
    statement: String,
}

/// These are the three explicitly qualified public source/terms snapshots.
/// Caller-authored display metadata cannot broaden their documented rights.
/// A changed terms snapshot needs a separate qualification, not a relabelled receipt.
fn qualified_terms_metadata(role: &str) -> Result<Value> {
    Ok(match role {
        "hospitals" => {
            json!({"terms_sha256":"05cb5b4a759ad5b6b72ec24a4fb0dce615de0d6beb03834be915c5f9c80dd68d","licence_name":"Resource notice: Creative Commons BY 3.0; current AIHW site default CC BY 4.0 with resource-specific precedence","licence_url":"https://www.aihw.gov.au/copyright","redistribution_status":"conditional","attribution":"Source: Australian Institute of Health and Welfare. MyHospitals Data API, data_version 2026120902, acquired 2026-12-15. For modified outputs: Based on Australian Institute of Health and Welfare material. No endorsement implied. Resource-specific CC BY 3.0 notice and publisher attribution/exclusions retained."})
        }
        "locations" => {
            json!({"terms_sha256":"8a1b7dc6eb125a0ebf4cdde6df686e71f5b80eb946ec4180db1480d4062ef01e","licence_name":"Creative Commons Attribution4.0 International (resource-specific)","licence_url":"https://creativecommons.org/licenses/by/4.0/","redistribution_status":"permitted","attribution":"© The State of Queensland (Department of Natural Resources and Mines, Manufacturing, and Regional and Rural Development). Infrastructure areas — Queensland. CC BY4.0. Modified: selected five hospital footprints; modelled site points may be derived."})
        }
        "mapping" => {
            json!({"terms_sha256":"bb299395f4dada470b37264374b0b5089591f249bbc4ae3c40c2023e8748203a","licence_name":"Local reviewed identity mapping; underlying AIHW/Queensland rights retained; embedded official alias evidence local-only","licence_url":null,"redistribution_status":"conditional","attribution":"© The State of Queensland (Department of Natural Resources and Mines, Manufacturing, and Regional and Rural Development). Infrastructure areas — Queensland. CC BY4.0. Modified: selected five hospital footprints; modelled site points may be derived. Source: Australian Institute of Health and Welfare, MyHospitals data_version2026120902. Mossman identity alias: Queensland Health, Our Performance."})
        }
        _ => bail!("unqualified care source terms role"),
    })
}

fn validate_public_terms(role: &str, receipt: &Value) -> Result<()> {
    let expected = qualified_terms_metadata(role)?;
    for field in [
        "terms_sha256",
        "licence_name",
        "licence_url",
        "redistribution_status",
        "attribution",
    ] {
        ensure!(
            receipt[field] == expected[field],
            "qualified {role} terms require canonical {field}"
        );
    }
    Ok(())
}

fn fields(value: &Value, required: &[&str], optional: &[&str], label: &str) -> Result<()> {
    let object = value
        .as_object()
        .with_context(|| format!("source_schema_drift: {label} must be an object"))?;
    ensure!(
        required.iter().all(|k| object.contains_key(*k))
            && object
                .keys()
                .all(|k| required.contains(&k.as_str()) || optional.contains(&k.as_str())),
        "source_schema_drift: {label} field set differs from the qualified source schema"
    );
    Ok(())
}
fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("source_schema_drift: {key} must be nonempty text"))
}
fn string_fields(value: &Value, required: &[&str], label: &str) -> Result<()> {
    fields(value, required, &[], label)?;
    for key in required {
        text(value, key)?;
    }
    Ok(())
}
fn array<'a>(value: &'a Value, key: &str) -> Result<&'a Vec<Value>> {
    value[key]
        .as_array()
        .with_context(|| format!("source_schema_drift: {key} must be an array"))
}
fn unit_type(value: &Value) -> Result<()> {
    string_fields(
        value,
        &["reporting_unit_type_code", "reporting_unit_type_name"],
        "reporting_unit_type",
    )
}
fn hospital(value: &Value) -> Result<()> {
    fields(
        value,
        &[
            "alternative_names",
            "closed",
            "private",
            "mapped_reporting_units",
            "meta_tags",
            "reporting_unit_code",
            "reporting_unit_name",
            "reporting_unit_type",
        ],
        &["latitude", "longitude"],
        "hospital",
    )?;
    text(value, "reporting_unit_code")?;
    text(value, "reporting_unit_name")?;
    unit_type(&value["reporting_unit_type"])?;
    ensure!(
        value["reporting_unit_type"]["reporting_unit_type_code"] == "H"
            && value["reporting_unit_type"]["reporting_unit_type_name"] == "Hospital",
        "source contains a nonhospital reporting unit"
    );
    ensure!(
        value["closed"].is_boolean() && value["private"].is_boolean(),
        "source_schema_drift: closed/private must be booleans"
    );
    ensure!(
        array(value, "alternative_names")?
            .iter()
            .all(Value::is_string),
        "source_schema_drift: alternative_names must contain strings"
    );
    for (key, limit) in [("latitude", 90.0), ("longitude", 180.0)] {
        if let Some(number) = value.get(key).filter(|v| !v.is_null()) {
            ensure!(
                number
                    .as_f64()
                    .is_some_and(|x| x.is_finite() && x.abs() <= limit),
                "source_schema_drift: invalid raw coordinate"
            );
        }
    }
    for mapped in array(value, "mapped_reporting_units")? {
        fields(
            mapped,
            &["mapped_reporting_unit", "map_type"],
            &[],
            "mapped_reporting_unit",
        )?;
        let unit = &mapped["mapped_reporting_unit"];
        fields(
            unit,
            &[
                "reporting_unit_code",
                "reporting_unit_name",
                "reporting_unit_type",
            ],
            &[],
            "reporting_unit_summary",
        )?;
        text(unit, "reporting_unit_code")?;
        text(unit, "reporting_unit_name")?;
        unit_type(&unit["reporting_unit_type"])?;
        string_fields(
            &mapped["map_type"],
            &["mapped_reporting_unit_code", "mapped_reporting_unit_name"],
            "map_type",
        )?;
    }
    for tag in array(value, "meta_tags")? {
        fields(
            tag,
            &["meta_tag_code", "meta_tag_name", "meta_tag_type"],
            &[],
            "meta_tag",
        )?;
        text(tag, "meta_tag_code")?;
        text(tag, "meta_tag_name")?;
        string_fields(
            &tag["meta_tag_type"],
            &["meta_tag_type_code", "meta_tag_type_name"],
            "meta_tag_type",
        )?;
    }
    Ok(())
}
fn hospitals(source: &Value) -> Result<BTreeMap<String, Value>> {
    fields(
        source,
        &["result", "version_information"],
        &[],
        "MyHospitals envelope",
    )?;
    let version = &source["version_information"];
    fields(
        version,
        &[
            "api_version",
            "data_version",
            "date_uploaded",
            "requested_time_stamp",
        ],
        &[],
        "version_information",
    )?;
    ensure!(
        text(version, "api_version")?.starts_with("1."),
        "source_schema_drift: unsupported API major version"
    );
    ensure!(
        version["data_version"].as_u64().is_some_and(|v| v > 0),
        "source_schema_drift: data_version must be a positive integer"
    );
    NaiveDateTime::parse_from_str(text(version, "date_uploaded")?, "%Y-%m-%dT%H:%M:%S%.f")
        .context(
            "source_schema_drift: date_uploaded must remain a naive dataset-upload timestamp",
        )?;
    DateTime::parse_from_rfc3339(text(version, "requested_time_stamp")?)
        .context("source_schema_drift: requested_time_stamp must have its source timezone")?;
    let native = if let Some(rows) = source["result"].as_array() {
        rows.clone()
    } else {
        vec![source["result"].clone()]
    };
    ensure!(
        !native.is_empty() && native.len() <= 20_000,
        "bounded hospital source requires 1..20000 rows"
    );
    let mut rows = BTreeMap::new();
    for row in native {
        hospital(&row)?;
        let code = text(&row, "reporting_unit_code")?.to_string();
        ensure!(
            rows.insert(code.clone(), row).is_none(),
            "duplicate hospital reporting_unit_code {code}"
        );
    }
    Ok(rows)
}

/// Inspect attributes as source data, then let native GDAL/GEOS validate and
/// transform all declared polygon geometries. No geometry algorithms in Rust.
fn locations(ctx: &Context) -> Result<BTreeMap<(String, String), Value>> {
    let asset = ctx.asset("locations")?;
    ensure!(
        asset.receipt["source_crs"] == "EPSG:7844",
        "location receipt CRS must be EPSG:7844"
    );
    let source = contracts::read_json(&asset.path)?;
    fields(
        &source,
        &["geometryType", "spatialReference", "fields", "features"],
        &[
            "objectIdFieldName",
            "globalIdFieldName",
            "exceededTransferLimit",
            "hasZ",
            "hasM",
        ],
        "QSpatial envelope",
    )?;
    ensure!(
        source["geometryType"] == "esriGeometryPolygon",
        "location source must declare polygon footprints"
    );
    ensure!(
        source
            .get("exceededTransferLimit")
            .is_none_or(|v| v == false),
        "truncated location source"
    );
    ensure!(
        source.get("hasZ").is_none_or(|v| v == false)
            && source.get("hasM").is_none_or(|v| v == false),
        "location geometry requires 2D rings"
    );
    fields(
        &source["spatialReference"],
        &["wkid"],
        &["latestWkid"],
        "location spatialReference",
    )?;
    ensure!(
        source["spatialReference"]["wkid"] == 7844
            && source["spatialReference"]
                .get("latestWkid")
                .is_none_or(|v| v == 7844),
        "location source CRS must be EPSG:7844"
    );
    let mut declared = BTreeSet::new();
    for field in array(&source, "fields")? {
        let name = text(field, "name")?;
        ensure!(
            declared.insert(name.to_owned()),
            "duplicate native location field"
        );
        let expected = match name {
            "objectid" => "esriFieldTypeOID",
            "attribute_date" | "feature_date" => "esriFieldTypeDate",
            "dimension_m2" => "esriFieldTypeDouble",
            "upper_scale" => "esriFieldTypeInteger",
            "globalid" => "esriFieldTypeGlobalID",
            _ => "esriFieldTypeString",
        };
        ensure!(
            field["type"] == expected,
            "source_schema_drift: native location field type changed"
        );
    }
    ensure!(
        declared == LOCATION_FIELDS.iter().map(|s| s.to_string()).collect(),
        "source_schema_drift: native location fields changed"
    );
    let features = array(&source, "features")?;
    ensure!(
        !features.is_empty() && features.len() <= 1000,
        "bounded locations require 1..1000 footprints"
    );
    let mut rows = BTreeMap::new();
    for feature in features {
        fields(
            feature,
            &["attributes", "geometry"],
            &[],
            "location feature",
        )?;
        let attributes = &feature["attributes"];
        fields(attributes, LOCATION_FIELDS, &[], "location attributes")?;
        for key in [
            "name",
            "pfi",
            "ufi",
            "feature_type",
            "function",
            "attribute_source",
            "feature_source",
            "operational_status",
            "globalid",
        ] {
            text(attributes, key)?;
        }
        ensure!(
            attributes["feature_type"] == "Health and Medical Facility"
                && attributes["function"] == "Public Hospital",
            "location is not a public hospital footprint"
        );
        ensure!(
            matches!(
                attributes["operational_status"].as_str(),
                Some(
                    "Operational"
                        | "Non Operational"
                        | "Abandoned"
                        | "Proposed"
                        | "Under Construction"
                )
            ),
            "source_schema_drift: unknown infrastructure status"
        );
        for field in ["attribute_date", "feature_date"] {
            if !attributes[field].is_null() {
                let millis = attributes[field].as_i64().context(
                    "source_schema_drift: source dates must be integer milliseconds or null",
                )?;
                ensure!(
                    DateTime::from_timestamp_millis(millis).is_some(),
                    "source_schema_drift: source date outside representable range"
                );
            }
        }
        ensure!(
            attributes["objectid"].as_u64().is_some(),
            "source_schema_drift: objectid must be a nonnegative integer"
        );
        ensure!(
            attributes["upper_scale"].is_null() || attributes["upper_scale"].as_u64().is_some(),
            "source_schema_drift: upper_scale must be an integer or null"
        );
        ensure!(
            attributes["dimension_m2"].is_null()
                || attributes["dimension_m2"]
                    .as_f64()
                    .is_some_and(|v| v.is_finite() && v >= 0.0),
            "source_schema_drift: invalid source dimension"
        );
        for field in [
            "additional_names",
            "add_names_source",
            "text_note",
            "add_information",
        ] {
            ensure!(
                attributes[field].is_null() || attributes[field].is_string(),
                "source_schema_drift: optional location attribute must be text or null"
            );
        }
        let geometry = &feature["geometry"];
        ensure!(
            geometry
                .as_object()
                .is_some_and(|o| o.len() == 1 && o.contains_key("rings")),
            "location geometry requires 2D rings"
        );
        let rings = geometry["rings"]
            .as_array()
            .context("location geometry requires 2D rings")?;
        ensure!(!rings.is_empty(), "location geometry requires 2D rings");
        for ring in rings {
            let coordinates = ring
                .as_array()
                .context("location geometry requires 2D rings")?;
            ensure!(
                coordinates.len() >= 4,
                "location geometry requires 2D rings"
            );
            for point in coordinates {
                let xy = point
                    .as_array()
                    .context("location geometry requires 2D rings")?;
                ensure!(
                    xy.len() == 2 && xy.iter().all(|v| v.as_f64().is_some_and(f64::is_finite)),
                    "location geometry requires 2D rings"
                );
            }
        }
        let key = (
            text(attributes, "pfi")?.to_string(),
            text(attributes, "ufi")?.to_string(),
        );
        ensure!(
            rows.insert(key, json!({"attributes":attributes})).is_none(),
            "duplicate location PFI/UFI"
        );
    }
    require_self_contained_json_vector(ctx, &asset.path)?;
    let path = sql_literal(&asset.path.to_string_lossy());
    let metadata = ctx.query(&format!("SELECT * FROM ST_Read_Meta({path});"))?;
    let layers = metadata
        .first()
        .context("native location metadata absent")?["layers"]
        .as_array()
        .context("native location layers absent")?;
    ensure!(
        layers.len() == 1,
        "bounded location source requires one native layer"
    );
    let crs = &layers[0]["geometry_fields"][0]["crs"];
    ensure!(
        crs["auth_name"] == "EPSG" && crs["auth_code"].as_str() == Some("7844"),
        "native location CRS differs from declared EPSG:7844"
    );
    let relation = format!("ST_Read({path},allowed_drivers:= ['ESRIJSON'])");
    let invalid = ctx.query(&format!("SELECT count(*) AS n FROM {relation} WHERE geom IS NULL OR ST_IsEmpty(geom) OR NOT ST_IsValid(geom) OR ST_HasZ(geom) OR ST_HasM(geom) OR ST_GeometryType(geom) NOT IN ('POLYGON','MULTIPOLYGON') OR NOT isfinite(ST_XMin(geom)) OR NOT isfinite(ST_YMin(geom)) OR NOT isfinite(ST_XMax(geom)) OR NOT isfinite(ST_YMax(geom)) OR ST_XMin(geom)<-180 OR ST_XMax(geom)>180 OR ST_YMin(geom)<-90 OR ST_YMax(geom)>90;"))?;
    ensure!(invalid[0]["n"] == 0, "invalid native hospital footprint");
    let points = ctx.query(&format!("WITH s AS (SELECT pfi,ufi,geom,ST_Transform(geom,'EPSG:7844','EPSG:9473',always_xy:=true) projected FROM {relation}), p AS (SELECT *,ST_PointOnSurface(projected) modelled FROM s), g AS (SELECT *,ST_Transform(modelled,'EPSG:9473','EPSG:7844',always_xy:=true) point FROM p) SELECT pfi,ufi,lower(hex(ST_AsWKB(geom))) source_polygon_wkb,lower(hex(ST_AsWKB(point))) geometry,ST_X(modelled) projected_point_x,ST_Y(modelled) projected_point_y,ST_Area(projected) footprint_area_m2,ST_Within(point,geom) is_inside FROM g ORDER BY pfi,ufi;"))?;
    ensure!(
        points.len() == rows.len(),
        "native location rows differ from source features"
    );
    for point in points {
        ensure!(
            point["is_inside"] == true
                && point["footprint_area_m2"]
                    .as_f64()
                    .is_some_and(|v| v.is_finite() && v > 0.0),
            "native modelled point is not inside a positive-area footprint"
        );
        ensure!(
            point["projected_point_x"]
                .as_f64()
                .is_some_and(f64::is_finite)
                && point["projected_point_y"]
                    .as_f64()
                    .is_some_and(f64::is_finite),
            "invalid native modelled point"
        );
        let key = (
            text(&point, "pfi")?.to_string(),
            text(&point, "ufi")?.to_string(),
        );
        let row = rows
            .get_mut(&key)
            .context("native location identifier differs from source")?;
        row["derived"] = point;
    }
    Ok(rows)
}

fn reviewed_mapping(
    ctx: &Context,
    hospitals: &BTreeMap<String, Value>,
    locations: &BTreeMap<(String, String), Value>,
    synthetic: bool,
) -> Result<BTreeMap<String, Value>> {
    let asset = ctx.asset("mapping")?;
    ensure!(
        asset.receipt["source_crs"].is_null(),
        "identity mapping is nonspatial"
    );
    let raw = contracts::read_json(&asset.path)?;
    let mapping: IdentityMapping = serde_json::from_value(raw.clone())
        .context("source_schema_drift: reviewed identity mapping")?;
    ensure!(
        mapping.schema_version == "0.1.0"
            && mapping.kind == "myhospitals_qspatial_identity_mapping"
            && mapping.method == "reviewed_exact_identity"
            && mapping.location_method == LOCATION_METHOD,
        "unqualified identity mapping method/version"
    );
    ensure!(
        mapping.hospital_source_sha256
            == ctx.asset("hospitals")?.receipt["sha256"].as_str().unwrap()
            && mapping.location_source_sha256
                == ctx.asset("locations")?.receipt["sha256"].as_str().unwrap(),
        "mapping input hashes differ from admitted source bytes"
    );
    ensure!(
        mapping.entries.len() <= 1000 && mapping.evidence.len() <= 100,
        "identity mapping exceeds bounded adapter limits"
    );
    let mut evidence = BTreeMap::new();
    for item in &mapping.evidence {
        ensure!(
            !item.evidence_id.trim().is_empty()
                && evidence.insert(item.evidence_id.clone(), item).is_none(),
            "duplicate/empty identity evidence ID"
        );
        ensure!(
            !item.statement.trim().is_empty()
                && item.document_utf8.len() <= 2 * 1024 * 1024
                && sha256_bytes(item.document_utf8.as_bytes()) == item.document_sha256
                && item.document_utf8.contains(&item.statement),
            "identity evidence bytes/statement not verified"
        );
        ensure!(
            item.url
                .starts_with("https://www.performance.health.qld.gov.au/")
                || item
                    .url
                    .starts_with("https://www.cairns-hinterland.health.qld.gov.au/")
                || (synthetic && item.url.starts_with("urn:synthetic:")),
            "identity alias evidence must identify an admitted official Queensland Health page"
        );
    }
    let mut out = BTreeMap::new();
    for (index, entry) in mapping.entries.iter().enumerate() {
        ensure!(
            !out.contains_key(&entry.reporting_unit_code),
            "duplicate mapping hospital code"
        );
        let hospital = hospitals
            .get(&entry.reporting_unit_code)
            .context("mapping hospital code missing from admitted source")?;
        ensure!(
            hospital["reporting_unit_name"] == entry.reporting_unit_name,
            "mapping hospital identity mismatch"
        );
        let location = locations
            .get(&(entry.pfi.clone(), entry.ufi.clone()))
            .context("mapping location identity missing")?;
        ensure!(
            location["attributes"]["name"] == entry.location_name,
            "mapping location name mismatch"
        );
        match entry.match_basis.as_str() {
            "exact_name" => ensure!(
                entry.reporting_unit_name == entry.location_name && entry.evidence_ids.is_empty(),
                "exact name mapping requires equal source names"
            ),
            "official_alias" => {
                ensure!(
                    !entry.evidence_ids.is_empty(),
                    "official alias requires evidence"
                );
                let statement = format!("{} ({})", entry.location_name, entry.reporting_unit_name);
                let mut unique = BTreeSet::new();
                for id in &entry.evidence_ids {
                    ensure!(unique.insert(id), "duplicate identity evidence reference");
                    let item = evidence
                        .get(id)
                        .context("official alias evidence ID missing")?;
                    ensure!(
                        item.statement == statement,
                        "official alias statement does not establish the two exact source names"
                    );
                }
            }
            _ => bail!("unqualified identity match basis"),
        }
        out.insert(
            entry.reporting_unit_code.clone(),
            raw["entries"][index].clone(),
        );
    }
    Ok(out)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let parameters: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("care-import parameters require selected_codes only")?;
    ensure!(
        !parameters.selected_codes.is_empty() && parameters.selected_codes.len() <= 50,
        "care-import requires 1..50 selected_codes"
    );
    let mut selected = BTreeSet::new();
    for code in &parameters.selected_codes {
        ensure!(!code.trim().is_empty(), "selected code must be nonempty");
        ensure!(selected.insert(code.clone()), "duplicate selected code");
    }
    ensure!(
        ctx.job.dependencies.is_empty(),
        "facility import is independent and does not accept analytical dependencies"
    );
    ensure!(
        ctx.job
            .assets
            .iter()
            .all(|a| matches!(a.role.as_str(), "hospitals" | "locations" | "mapping")),
        "unsupported care-import asset role"
    );
    let hospital_asset = ctx.asset("hospitals")?.clone();
    ensure!(
        hospital_asset.receipt["source_crs"].is_null(),
        "MyHospitals native coordinate datum is not qualified; receipt must retain null source_crs"
    );
    let have_locations = ctx.job.assets.iter().any(|a| a.role == "locations");
    let have_mapping = ctx.job.assets.iter().any(|a| a.role == "mapping");
    ensure!(
        have_locations == have_mapping,
        "locations and mapping assets must be supplied together"
    );
    let synthetic = ctx
        .job
        .assets
        .iter()
        .all(|a| a.receipt["access_status"] == "synthetic");
    ensure!(
        synthetic
            || ctx
                .job
                .assets
                .iter()
                .all(|a| a.receipt["access_status"] != "synthetic"),
        "synthetic and public care inputs cannot be mixed"
    );
    if !synthetic {
        ensure!(
            hospital_asset.receipt["source_id"] == "AIHW_MYHOSPITALS",
            "unqualified hospital source family"
        );
        if have_locations {
            ensure!(
                ctx.asset("locations")?.receipt["source_id"] == "QLD_QSPATIAL_INFRASTRUCTURE_AREAS"
                    && ctx.asset("mapping")?.receipt["source_id"]
                        == "CURATED_AIHW_QSPATIAL_IDENTITY",
                "unqualified location/mapping source family"
            );
        }
    }
    if !synthetic {
        for asset in &ctx.job.assets {
            validate_public_terms(&asset.role, &asset.receipt)?;
        }
    }
    let raw = contracts::read_json(&hospital_asset.path)?;
    let hospitals = hospitals(&raw)?;
    for code in &selected {
        ensure!(
            hospitals.contains_key(code),
            "selected hospital code not present: {code}"
        );
    }
    let locations = if have_locations {
        locations(ctx)?
    } else {
        BTreeMap::new()
    };
    let mapping = if have_mapping {
        reviewed_mapping(ctx, &hospitals, &locations, synthetic)?
    } else {
        BTreeMap::new()
    };
    let hospital_source = hospital_asset.receipt["source_release_id"]
        .as_str()
        .unwrap();
    let location_source = if have_locations {
        ctx.asset("locations")?.receipt["source_release_id"].clone()
    } else {
        Value::Null
    };
    let mapping_source = if have_mapping {
        ctx.asset("mapping")?.receipt["source_release_id"].clone()
    } else {
        Value::Null
    };
    let mut facilities = Vec::new();
    let mut records = Vec::new();
    for (code, hospital) in &hospitals {
        let is_selected = selected.contains(code);
        let entry = mapping.get(code).filter(|_| is_selected);
        let mut record = json!({"reporting_unit_code":code,"selected":is_selected,"admitted":false,
            "reason":if is_selected {"no_reviewed_location_mapping"} else {"not_selected"},
            "raw_hospital":hospital,"source_coordinate_admission":"not_admitted_undeclared_source_crs",
            "hospital_source_release_id":hospital_source,"location_source_release_id":location_source,
            "mapping_source_release_id":mapping_source,"facility_id":Value::Null,"facility_version":Value::Null,
            "identity_mapping":Value::Null,"location":Value::Null});
        if let Some(entry) = entry {
            let key = (
                text(entry, "pfi")?.to_string(),
                text(entry, "ufi")?.to_string(),
            );
            let location = locations.get(&key).context("reviewed location missing")?;
            let geometry = &location["derived"]["geometry"];
            let version_basis = json!({"adapter":ADAPTER,"hospital_source_release_id":hospital_source,"hospital_source_sha256":hospital_asset.receipt["sha256"],
                "location_source_release_id":location_source,"mapping_source_release_id":mapping_source,
                "source_version_information":raw["version_information"],"hospital":hospital,"mapping_entry":entry,
                "location":location,"location_method":LOCATION_METHOD});
            let version = format!(
                "care_v1_{}",
                sha256_bytes(&serde_json::to_vec(&version_basis)?)
            );
            let id = format!("AIHW_MYHOSPITALS:{code}");
            let mut facility = ctx.row("facility", Some(hospital_source))?;
            facility.extend(json!({"facility_id":id,"facility_version":version,"source_facility_id":code,
                "source_service_id":code,"source_location_id":format!("QSPATIAL:{}",key.0),"service_type":"hospital",
                "capability_status":"unknown","hours_status":"unknown",
                "operational_status":if hospital["closed"] == true {"closed"} else {"not_marked_closed"},"geometry":geometry}).as_object().unwrap().clone());
            facilities.push(Value::Object(facility));
            record["admitted"] = json!(true);
            record["reason"] = json!(if hospital["closed"] == true {
                "admitted_historical_closed"
            } else {
                "admitted_modelled_site_location"
            });
            record["facility_id"] = json!(id);
            record["facility_version"] = json!(version);
            record["identity_mapping"] = entry.clone();
            record["location"] = location.clone();
        }
        records.push(record);
    }
    let admitted = facilities.len();
    let diagnostics = json!({"adapter":ADAPTER,"source_record_count":hospitals.len(),"selected_record_count":selected.len(),
        "admitted_facility_count":admitted,"unlocated_selected_count":selected.len()-admitted,
        "selected_closed_count":hospitals.iter().filter(|(c,h)|selected.contains(*c)&&h["closed"]==true).count(),
        "selected_private_count":hospitals.iter().filter(|(c,h)|selected.contains(*c)&&h["private"]==true).count(),
        "unselected_record_count":hospitals.len()-selected.len(),"source_closed_count":hospitals.values().filter(|h|h["closed"]==true).count(),
        "source_null_coordinate_pair_count":hospitals.values().filter(|h|h["latitude"].is_null()&&h["longitude"].is_null()).count(),
        "facility_scope":"selected_hospital_reporting_units_only","location_method":if have_locations {json!(LOCATION_METHOD)} else {Value::Null},
        "raw_coordinate_admission":"not_admitted_undeclared_source_crs","clinical_readiness":"not_established",
        "admission_artifact":"admission.json","absence_interpretation":"Missing location support is unknown and excluded from canonical points; no zero-access, absent-service or readiness inference.",
        "closed_false_interpretation":"Publisher has not marked this hospital reporting unit closed in this snapshot; current availability is not independently verified."});
    let admission = json!({"schema_version":"0.1.0","kind":"facility_admission","adapter":ADAPTER,
        "dataset_kind":if synthetic {"synthetic"} else {"public_source"},"diagnostics":diagnostics,
        "hospital_version_information":raw["version_information"],"records":records,
        "source_identifier_basis":{"facility_id":"Stable namespaced AIHW hospital reporting-unit code; exact site/release changes are in facility_version.",
            "source_facility_id":"Actual MyHospitals reporting_unit_code.","source_service_id":"Alias of the same actual hospital reporting_unit_code; no separate clinical service ID was supplied.",
            "source_location_id":"Actual separately admitted QSpatial PFI; UFI and geometry revision retained in location/version.","clinical_service_claim":"Hospital reporting unit only; no GP, pharmacy, ED,24h, telehealth or clinical capability inferred."},
        "date_basis":{"date_uploaded":"Original naive dataset-upload timestamp only; never a facility verification/validity date.",
            "requested_time_stamp":"Source API timestamp; may reflect cache. Acquisition time remains in source receipt.",
            "attribute_date":"Original QSpatial source attribute/imagery date in milliseconds.","feature_date":"Original QSpatial geometry source date in milliseconds.",
            "facility_verification_date":Value::Null,"facility_validity_dates":"Unknown; remain null."},
        "location_basis":{"method":if have_locations {json!(LOCATION_METHOD)} else {Value::Null},"source_crs":"EPSG:7844","analysis_crs":"EPSG:9473","canonical_crs":"EPSG:7844",
            "interpretation":"Projected native point-on-surface inside generalised hospital grounds; not an entrance, populated building or clinical-readiness claim.",
            "accuracy_m":Value::Null,"accuracy_status":"unknown","upper_scale_interpretation":"Cartographic scale, not positional accuracy.",
            "operational_status_interpretation":"QSpatial infrastructure status is preserved independently; canonical hospital status follows only the MyHospitals closed flag."}});
    fs::write(
        ctx.output.join("admission.json"),
        serde_json::to_vec_pretty(&admission)?,
    )?;
    ctx.job.parameters["adapter"] = json!(ADAPTER);
    ctx.job.parameters["facility_scope"] = diagnostics["facility_scope"].clone();
    ctx.job.parameters["location_method"] = diagnostics["location_method"].clone();
    ctx.job.parameters["crs_operations"] = if have_locations {
        json!([
            {"source_crs":"EPSG:7844","target_crs":"EPSG:9473","operation_id":"Native DuckDB Spatial GDA2020 Albers; always_xy=true; no ballpark datum transformation","accuracy_m":0.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"},
            {"source_crs":"EPSG:9473","target_crs":"EPSG:7844","operation_id":"Native inverse GDA2020 Albers after point-on-surface; always_xy=true; source positional accuracy remains unknown","accuracy_m":0.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"}
        ])
    } else {
        json!([])
    };
    ctx.write_table("facility", facilities)?;
    Ok(diagnostics)
}
