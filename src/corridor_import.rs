//! Admission of one qualified Queensland CKAN crash-location response.
//!
//! The source supplies month, weekday and hour, but no incident day or timezone.
//! UTC boundaries encode calendar support, not occurrence instants. Unlocated
//! records remain in the complete, nonspatial admission audit; they do not become
//! (0,0), fabricated area codes or omitted evidence of the selected cohort.
use crate::temporal;
use crate::{
    contracts,
    runtime::{Context, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, bail, ensure};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

const ADAPTER: &str = "qld_tmr_ckan_crashes_v1";
const RESOURCE: &str = "e88943c0-5968-4972-a15f-38e120d72ec0";
const FATAL_CUTOFF: &str = "2026-06-30";
const HOSPITALISED_CUTOFF: &str = "2026-01-31";
const SOURCE_FIELDS: &[&str] = &[
    "Crash_Ref_Number",
    "Crash_Severity",
    "Crash_Year",
    "Crash_Month",
    "Crash_Day_Of_Week",
    "Crash_Hour",
    "Crash_Nature",
    "Crash_Type",
    "Crash_Longitude",
    "Crash_Latitude",
    "Crash_Street",
    "Crash_Street_Intersecting",
    "State_Road_Name",
    "Loc_Suburb",
    "Loc_Local_Government_Area",
    "Loc_Post_Code",
    "Loc_Police_Division",
    "Loc_Police_District",
    "Loc_Police_Region",
    "Loc_Queensland_Transport_Region",
    "Loc_Main_Roads_Region",
    "Loc_ABS_Statistical_Area_2",
    "Loc_ABS_Statistical_Area_3",
    "Loc_ABS_Statistical_Area_4",
    "Loc_ABS_Remoteness",
    "Loc_State_Electorate",
    "Loc_Federal_Electorate",
    "Crash_Controlling_Authority",
    "Crash_Roadway_Feature",
    "Crash_Traffic_Control",
    "Crash_Speed_Limit",
    "Crash_Road_Surface_Condition",
    "Crash_Atmospheric_Condition",
    "Crash_Lighting_Condition",
    "Crash_Road_Horiz_Align",
    "Crash_Road_Vert_Align",
    "Crash_DCA_Code",
    "Crash_DCA_Description",
    "Crash_DCA_Group_Description",
    "DCA_Key_Approach_Dir",
    "Count_Casualty_Fatality",
    "Count_Casualty_Hospitalised",
    "Count_Casualty_MedicallyTreated",
    "Count_Casualty_MinorInjury",
    "Count_Casualty_Total",
    "Count_Unit_Car",
    "Count_Unit_Motorcycle_Moped",
    "Count_Unit_Truck",
    "Count_Unit_Bus",
    "Count_Unit_Bicycle",
    "Count_Unit_Pedestrian",
    "Count_Unit_Other",
];
const LIMITATIONS: &str = "Reported crash burden, not all crashes or traffic exposure. IDs are deidentified and may change between releases; do not infer a year from an ID. Calendar month/year boundaries are UTC encodings only: no incident day, incident instant or source timezone is supplied. Weekday/hour are preserved separately. Fatalities include deaths within30days. Hospitalised casualties means publisher-defined persons sent to hospital, not verified admission or a harmonised serious-injury definition. Reporting cutoffs do not certify finality; revisions remain possible. Coordinate accuracy and source area-name vintage are unknown. Repeated coordinates do not imply duplicate crashes. No traffic rate, causality, emergency-call success, facility readiness or ambulance/clinical response time is established.";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    expected_year: i32,
    expected_lga: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CkanResponse {
    help: String,
    success: bool,
    result: CkanResult,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CkanResult {
    filters: BTreeMap<String, String>,
    include_total: bool,
    limit: usize,
    offset: usize,
    records_format: String,
    resource_id: String,
    sort: String,
    total_estimation_threshold: Option<u64>,
    records: Vec<Value>,
    fields: Vec<NativeField>,
    #[serde(rename = "_links")]
    links: CkanLinks,
    total: usize,
    total_was_estimated: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CkanLinks {
    start: String,
    next: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NativeField {
    id: String,
    #[serde(rename = "type")]
    kind: String,
    info: Option<NativeFieldInfo>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NativeFieldInfo {
    label: String,
    notes: String,
    type_override: String,
}

struct CalendarSupport {
    start: temporal::Date,
    end: temporal::Date,
    period_type: &'static str,
    precision: &'static str,
    basis: &'static str,
    label: String,
}

/// The first production adapter deliberately admits only this bounded, reviewed
/// original source/terms pair. A changed release requires source qualification;
/// caller-authored receipt labels cannot change its datum, period or rights.
fn validate_receipt(receipt: &Value) -> Result<()> {
    if receipt["access_status"] == "synthetic" {
        ensure!(
            receipt["source_id"] == "SYNTHETIC_QTM_CRASHES"
                && receipt["source_release_id"]
                    .as_str()
                    .is_some_and(|s| s.starts_with("SYNTHETIC_QTM_CRASHES_")),
            "synthetic QLD source identity must remain explicitly synthetic"
        );
        return Ok(());
    }
    let expected = json!({
        "sha256":"d4b608c1bd0069dd7c21c98682e9571c4778f3e8a62c709d9fbd37f1766f8303",
        "source_id":"QTM_CRASHES",
        "source_release_id":"QTM_CRASHES_CAIRNS2025_d4b608c1bd0069dd",
        "terms_sha256":"b5489d78dac0cca65024a25c6957fcc9c0301c10efbc06f1dd5e7d7a47236755",
        "licence_name":"Creative Commons Attribution4.0 International (resource-specific)",
        "licence_url":"https://creativecommons.org/licenses/by/4.0/",
        "redistribution_status":"permitted",
        "attribution":"Source: The State of Queensland (Department of Transport and Main Roads), Road crash locations, rqC46393- November 2026. Selected Cairns Region crashes for2025. CC BY4.0; selection and any transformations must be identified. No endorsement implied.",
        "source_crs":"EPSG:7844",
        "release_label":"rqC46393- November 2026; resource e88943c0-5968-4972-a15f-38e120d72ec0; complete returned Cairns Region/2025 filter",
        "publisher":"The State of Queensland (Department of Transport and Main Roads)",
        "landing_url":"https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads",
        "evidence_url":"https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads/resource/e88943c0-5968-4972-a15f-38e120d72ec0",
        "access_status":"public_api",
        "period_type":"calendar_year",
        "date_precision":"month",
        "published_at":null,
        "observed_start":null,
        "observed_end":null
    });
    for field in [
        "sha256",
        "source_id",
        "source_release_id",
        "terms_sha256",
        "licence_name",
        "licence_url",
        "redistribution_status",
        "attribution",
        "source_crs",
        "release_label",
        "publisher",
        "landing_url",
        "evidence_url",
        "access_status",
        "period_type",
        "date_precision",
        "published_at",
        "observed_start",
        "observed_end",
    ] {
        ensure!(
            receipt[field] == expected[field],
            "qualified public receipt requires canonical {field}"
        );
    }
    Ok(())
}

fn validate_dictionary(fields: &[NativeField], source_crs: Option<&str>) -> Result<()> {
    let expected: BTreeSet<&str> = SOURCE_FIELDS.iter().copied().chain(["_id"]).collect();
    let actual: BTreeSet<&str> = fields.iter().map(|field| field.id.as_str()).collect();
    ensure!(
        fields.len() == expected.len() && actual == expected,
        "source dictionary field set differs from the qualified source schema"
    );
    for field in fields {
        if field.id == "_id" {
            ensure!(
                field.kind == "int" && field.info.is_none(),
                "unqualified dictionary type for _id"
            );
            continue;
        }
        ensure!(
            field.kind == "text",
            "unqualified dictionary type for {}",
            field.id
        );
        let info = field
            .info
            .as_ref()
            .context("source field dictionary info missing")?;
        ensure!(
            !info.label.trim().is_empty() && info.type_override.is_empty(),
            "unqualified dictionary type/label for {}",
            field.id
        );
        if source_crs == Some("EPSG:7844")
            && matches!(field.id.as_str(), "Crash_Longitude" | "Crash_Latitude")
        {
            ensure!(
                info.notes.contains("GDA2020"),
                "declared EPSG:7844 requires GDA2020 source dictionary evidence"
            );
        }
    }
    Ok(())
}

fn validate_record(record: &Value) -> Result<i64> {
    let object = record
        .as_object()
        .context("source_schema_drift: record must be an object")?;
    ensure!(
        object.len() == SOURCE_FIELDS.len() + 1
            && object.contains_key("_id")
            && SOURCE_FIELDS.iter().all(|key| object.contains_key(*key)),
        "source_schema_drift: raw record field set differs from the qualified source schema"
    );
    for field in SOURCE_FIELDS {
        ensure!(
            record[field].is_null() || record[field].is_string(),
            "source_schema_drift: native field must be text or null: {field}"
        );
    }
    record["_id"]
        .as_i64()
        .filter(|id| *id >= 0)
        .context("source_schema_drift: _id must be a nonnegative signed integer")
}

fn raw_text<'a>(record: &'a Value, field: &str) -> Option<&'a str> {
    record[field].as_str().filter(|s| !s.trim().is_empty())
}

fn count(record: &Value, field: &str) -> Result<Option<i64>> {
    let Some(raw) = raw_text(record, field) else {
        return Ok(None);
    };
    let raw = raw.trim();
    ensure!(
        !raw.starts_with('-'),
        "unqualified negative count in {field}; no source-specific sentinel meaning is assumed"
    );
    ensure!(
        raw.bytes().all(|c| c.is_ascii_digit()),
        "count must be an exact nonnegative integer in {field}"
    );
    Ok(Some(raw.parse().with_context(|| {
        format!("count exceeds signed BIGINT in {field}")
    })?))
}

fn counts(record: &Value) -> Result<BTreeMap<&'static str, Option<i64>>> {
    let mut values = BTreeMap::new();
    for field in SOURCE_FIELDS
        .iter()
        .copied()
        .filter(|s| s.starts_with("Count_"))
    {
        values.insert(field, count(record, field)?);
    }
    let components = [
        values["Count_Casualty_Fatality"],
        values["Count_Casualty_Hospitalised"],
        values["Count_Casualty_MedicallyTreated"],
        values["Count_Casualty_MinorInjury"],
    ];
    let known_sum = components
        .iter()
        .flatten()
        .try_fold(0_i64, |sum, n| sum.checked_add(*n))
        .context("casualty component total exceeds signed BIGINT")?;
    if let Some(total) = values["Count_Casualty_Total"] {
        ensure!(
            known_sum <= total && (components.iter().any(Option::is_none) || known_sum == total),
            "casualty components disagree with total"
        );
    }
    Ok(values)
}

fn severity(label: Option<&str>) -> Result<&'static str> {
    Ok(match label.map(str::to_ascii_lowercase).as_deref() {
        None => "unknown",
        Some("fatal") => "fatal",
        Some("hospitalisation") => "hospitalisation",
        Some("medical treatment") => "medical_treatment",
        Some("minor injury") => "minor_injury",
        Some("property damage only") => "property_damage_only",
        Some(other) => bail!("unqualified severity label: {other}"),
    })
}

fn calendar_support(record: &Value, year: i32) -> Result<CalendarSupport> {
    let months = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ];
    let month = raw_text(record, "Crash_Month")
        .map(|name| {
            months
                .iter()
                .position(|candidate| *candidate == name)
                .map(|i| i as u32 + 1)
                .context("unqualified month label")
        })
        .transpose()?;
    let start = temporal::date_from_ymd(year, month.unwrap_or(1), 1)
        .context("invalid source calendar year/month")?;
    let end = match month {
        Some(month) if month < 12 => temporal::date_from_ymd(year, month + 1, 1),
        _ => temporal::date_from_ymd(year + 1, 1, 1),
    }
    .context("invalid source calendar end")?;
    Ok(CalendarSupport {
        start,
        end,
        period_type: if month.is_some() {
            "month"
        } else {
            "calendar_year"
        },
        precision: if month.is_some() { "month" } else { "year" },
        basis: if month.is_some() {
            "calendar_month_envelope_utc_encoding_not_incident_time"
        } else {
            "calendar_year_envelope_utc_encoding_not_incident_time"
        },
        label: month.map_or_else(|| year.to_string(), |m| format!("{year:04}-{m:02}")),
    })
}

fn completeness(support: &CalendarSupport, cutoff: &str) -> Result<&'static str> {
    let cutoff = temporal::parse_date(cutoff)?;
    let exclusive_end = temporal::next_date(cutoff).context("invalid reporting cutoff")?;
    Ok(if support.end <= exclusive_end {
        "within_reporting_window"
    } else if support.start >= exclusive_end {
        "beyond_reporting_cutoff"
    } else {
        "unknown"
    })
}

fn location(record: &Value, crs: Option<&str>) -> (&'static str, Option<(f64, f64)>) {
    let (Some(lon), Some(lat)) = (
        raw_text(record, "Crash_Longitude"),
        raw_text(record, "Crash_Latitude"),
    ) else {
        return ("missing_coordinates", None);
    };
    if crs != Some("EPSG:7844") {
        return ("unsupported_crs", None);
    }
    let (Ok(lon), Ok(lat)) = (lon.trim().parse::<f64>(), lat.trim().parse::<f64>()) else {
        return ("invalid_coordinates", None);
    };
    if !lon.is_finite()
        || !lat.is_finite()
        || lon.abs() > 180.0
        || lat.abs() > 90.0
        || (lon == 0.0 && lat == 0.0)
    {
        return ("invalid_coordinates", None);
    }
    ("located", Some((lon, lat)))
}

fn measure(row: &mut Map<String, Value>, name: &str, value: Option<i64>) {
    row.insert(name.into(), json!(value));
    row.insert(
        format!("{name}_status"),
        json!(if value.is_some() {
            "observed"
        } else {
            "unknown"
        }),
    );
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let parameters: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        (1900..=9998).contains(&parameters.expected_year)
            && !parameters.expected_lga.trim().is_empty(),
        "expected_year/LGA must specify a valid bounded cohort"
    );
    ensure!(
        ctx.job.assets.len() == 1,
        "corridor-import requires exactly one crashes asset"
    );
    let asset = ctx.asset("crashes")?.clone();
    validate_receipt(&asset.receipt)?;
    let raw = contracts::parse_json(&fs::read_to_string(&asset.path)?)?;
    let response: CkanResponse =
        serde_json::from_value(raw.clone()).context("source_schema_drift: CKAN response")?;
    ensure!(response.success, "CKAN response was not successful");
    ensure!(
        !response.help.is_empty(),
        "source_schema_drift: CKAN help missing"
    );
    let result = &response.result;
    ensure!(result.resource_id == RESOURCE, "unqualified CKAN resource");
    ensure!(
        result.records_format == "objects"
            && result.sort == "_id asc"
            && !result.links.start.is_empty()
            && !result.links.next.is_empty(),
        "source_schema_drift: qualified CKAN objects and sort required"
    );
    let filters = BTreeMap::from([
        (
            "Crash_Year".to_owned(),
            parameters.expected_year.to_string(),
        ),
        (
            "Loc_Local_Government_Area".to_owned(),
            parameters.expected_lga.clone(),
        ),
    ]);
    ensure!(
        result.filters == filters,
        "response filters differ from requested cohort"
    );
    ensure!(
        result.include_total
            && !result.total_was_estimated
            && result.offset == 0
            && result.total_estimation_threshold.is_none()
            && result.total == result.records.len()
            && result.limit >= result.records.len(),
        "complete unestimated source response required; partial or uncertain pages cannot establish this cohort"
    );
    let source_crs = asset.receipt["source_crs"].as_str();
    validate_dictionary(&result.fields, source_crs)?;
    let source_id = asset.receipt["source_release_id"]
        .as_str()
        .context("source release identity missing")?;
    let dictionary_hash = sha256_bytes(&serde_json::to_vec(&raw["result"]["fields"])?);
    let definition_version = format!("qld_tmr_crash_dictionary_sha256:{dictionary_hash}");
    let mut ids = BTreeSet::new();
    let mut previous_api_id = None;
    let mut rows = Vec::new();
    let mut audit = Vec::new();
    let mut native_points = Vec::new();
    let mut exclusions = BTreeMap::from([
        ("missing_coordinates", 0_usize),
        ("unsupported_crs", 0),
        ("invalid_coordinates", 0),
        ("nonspatial_source", 0),
    ]);
    for record in &result.records {
        let api_id = validate_record(record)?;
        ensure!(
            previous_api_id.is_none_or(|previous| api_id > previous),
            "source _id order is not strictly ascending"
        );
        previous_api_id = Some(api_id);
        let id = raw_text(record, "Crash_Ref_Number").context("source crash ID missing")?;
        ensure!(ids.insert(id.to_owned()), "duplicate source crash ID: {id}");
        ensure!(
            raw_text(record, "Crash_Year") == Some(parameters.expected_year.to_string().as_str())
                && raw_text(record, "Loc_Local_Government_Area")
                    == Some(parameters.expected_lga.as_str()),
            "record differs from selected year/LGA; no silent row filtering is performed"
        );
        if let Some(hour) = raw_text(record, "Crash_Hour") {
            ensure!(
                hour.bytes().all(|b| b.is_ascii_digit())
                    && hour.parse::<u8>().is_ok_and(|value| value <= 23),
                "unqualified raw source hour"
            );
        }
        let counts = counts(record)?;
        let support = calendar_support(record, parameters.expected_year)?;
        let (location_status, point) = location(record, source_crs);
        let mut row = ctx.row("crash_event", Some(source_id))?;
        for (key, value) in [
            ("source_crash_id", json!(id)),
            ("jurisdiction", json!("QLD")),
            ("source_record_grain", json!("crash")),
            (
                "source_severity_label",
                json!(raw_text(record, "Crash_Severity")),
            ),
            (
                "severity_class",
                json!(severity(raw_text(record, "Crash_Severity"))?),
            ),
            ("severity_definition_version", json!(definition_version)),
            ("reference_period", json!(support.label)),
            ("period_type", json!(support.period_type)),
            ("date_precision", json!(support.precision)),
            (
                "observed_start",
                json!(format!(
                    "{:04}-{:02}-{:02}T00:00:00Z",
                    support.start.year(),
                    support.start.month() as u32,
                    support.start.day()
                )),
            ),
            (
                "observed_end",
                json!(format!(
                    "{:04}-{:02}-{:02}T00:00:00Z",
                    support.end.year(),
                    support.end.month() as u32,
                    support.end.day()
                )),
            ),
            ("time_status", json!("estimated")),
            ("time_basis", json!(support.basis)),
            ("source_timezone", Value::Null),
            (
                "source_time_fields",
                json!({"year":record["Crash_Year"],"month":record["Crash_Month"],"day":null,"weekday":record["Crash_Day_Of_Week"],"hour":record["Crash_Hour"],"timestamp":null}),
            ),
            ("fatalities_reporting_cutoff", json!(FATAL_CUTOFF)),
            ("hospitalised_reporting_cutoff", json!(HOSPITALISED_CUTOFF)),
            (
                "fatalities_completeness",
                json!(completeness(&support, FATAL_CUTOFF)?),
            ),
            (
                "hospitalised_completeness",
                json!(completeness(&support, HOSPITALISED_CUTOFF)?),
            ),
            ("revision_status", json!("may_be_revised")),
            ("source_crs", json!(source_crs)),
            ("location_status", json!(location_status)),
            (
                "source_coordinates",
                json!({"longitude":record["Crash_Longitude"],"latitude":record["Crash_Latitude"]}),
            ),
            ("limitations", json!(LIMITATIONS)),
        ] {
            row.insert(key.into(), value);
        }
        measure(&mut row, "fatalities", counts["Count_Casualty_Fatality"]);
        measure(
            &mut row,
            "hospitalised_casualties",
            counts["Count_Casualty_Hospitalised"],
        );
        measure(&mut row, "total_casualties", counts["Count_Casualty_Total"]);
        let mut notes = Map::from_iter([
            (
                "coordinate_accuracy_m".into(),
                json!(
                    "The source gives no qualified positional accuracy; decimal precision is not accuracy."
                ),
            ),
            (
                "area".into(),
                json!(
                    "Source area fields are names without codes or boundary vintage; no canonical area assignment was inferred."
                ),
            ),
            (
                "source_timezone".into(),
                json!("Unstated. UTC encodes the calendar support, not an incident timestamp."),
            ),
            (
                "source_revision".into(),
                json!(
                    "No row-level finality flag; reporting-window membership does not establish final data."
                ),
            ),
        ]);
        for (canonical, native) in [
            ("fatalities", "Count_Casualty_Fatality"),
            ("hospitalised_casualties", "Count_Casualty_Hospitalised"),
            ("total_casualties", "Count_Casualty_Total"),
        ] {
            if counts[native].is_none() {
                notes.insert(canonical.into(), json!("Source null or blank retained as unknown; no zero or component-derived total was substituted."));
            }
        }
        if point.is_none() {
            notes.insert("location".into(), json!(format!("Excluded from spatial admission: {location_status}. Original coordinate strings retained.")));
            *exclusions
                .get_mut(location_status)
                .context("unknown location exclusion")? += 1;
        }
        row.insert("missingness_notes".into(), Value::Object(notes));
        let row = Value::Object(row);
        if let Some((longitude, latitude)) = point {
            native_points
                .push(json!({"source_crash_id":id,"longitude":longitude,"latitude":latitude}));
            rows.push(row.clone());
        }
        audit.push(json!({
            "source_crash_id":id,"api_row_id":api_id,"admitted":point.is_some(),
            "location_status":location_status,"reason":if point.is_some(){"qualified_gda2020_point"}else{location_status},
            "raw_record":record,"canonical_evidence":row
        }));
    }
    if !native_points.is_empty() {
        let path = ctx.output.join("native-crash-point-input.json");
        fs::write(&path, serde_json::to_vec(&native_points)?)?;
        let geometries = ctx.query(&format!(
            "SELECT source_crash_id,lower(hex(ST_AsWKB(ST_Point(longitude,latitude)))) AS geometry FROM read_json({},columns={{source_crash_id:'VARCHAR',longitude:'DOUBLE',latitude:'DOUBLE'}});",
            sql_literal(&path.to_string_lossy())
        ))?;
        let by_id: BTreeMap<String, Value> = geometries
            .iter()
            .map(|r| {
                Ok((
                    r["source_crash_id"]
                        .as_str()
                        .context("native point ID missing")?
                        .to_owned(),
                    r["geometry"].clone(),
                ))
            })
            .collect::<Result<_>>()?;
        ensure!(
            by_id.len() == rows.len(),
            "native point construction changed the crash grain"
        );
        for row in &mut rows {
            row["geometry"] = by_id[row["source_crash_id"]
                .as_str()
                .context("crash identity missing")?]
            .clone();
        }
        for record in &mut audit {
            if let Some(geometry) = by_id.get(
                record["source_crash_id"]
                    .as_str()
                    .context("audit crash identity missing")?,
            ) {
                record["canonical_evidence"]["geometry"] = geometry.clone();
            }
        }
    }
    let canonical_count = rows.len();
    ctx.write_table("crash_event", rows)?;
    let admission = json!({
        "schema_version":"0.1.0","adapter":ADAPTER,"source_release_id":source_id,
        "source_sha256":asset.receipt["sha256"],"source_resource_id":RESOURCE,
        "native_text_field_count":SOURCE_FIELDS.len(),"field_dictionary":raw["result"]["fields"],
        "dictionary_sha256":dictionary_hash,"source_filters":result.filters,
        "response_total":result.total,"total_was_estimated":result.total_was_estimated,
        "complete_selected_response":true,"source_crs":source_crs,
        "fatalities_reporting_cutoff_inclusive":FATAL_CUTOFF,
        "hospitalised_reporting_cutoff_inclusive":HOSPITALISED_CUTOFF,
        "source_resource_observation_end_inclusive":if asset.receipt["access_status"]=="synthetic" {Value::Null}else{json!("2025-12-31")},
        "broader_reporting_cutoff_is_not_last_observed_record":true,
        "revision_status":"may_be_revised","missingness_sentinel_policy":"No QLD -9 meaning is qualified. Negative count markers are rejected; no source-specific zero or suppressed recoding is assumed.",
        "limitations":LIMITATIONS,"records":audit
    });
    fs::write(
        ctx.output.join("admission.json"),
        serde_json::to_vec_pretty(&admission)?,
    )?;
    Ok(json!({
        "adapter":ADAPTER,"source_release_id":source_id,"source_record_count":result.records.len(),
        "canonical_record_count":canonical_count,"nonspatial_record_count":result.records.len()-canonical_count,
        "exclusion_counts":exclusions,"complete_selected_response":true,
        "source_filters":result.filters,"source_crs":source_crs,"native_text_field_count":SOURCE_FIELDS.len(),
        "source_record_grain":"crash","time_basis":"calendar support only; raw weekday/hour retained",
        "revision_status":"may_be_revised","raw_audit":"admission.json","network_acquisition":false,
        "spatial_operations":"native DuckDB ST_Point/WKB with declared GDA2020; no source-coordinate CRS guess",
        "limitations":LIMITATIONS
    }))
}
