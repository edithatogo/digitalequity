//! Bounded road-length, reported crash burden and modelled ground-access analysis.
//! Exact geometry remains in DuckDB Spatial; directed routing remains in OSRM.
use crate::{
    contracts, route,
    runtime::{Context, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, NaiveDate};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CoverageInput {
    source_release_id: String,
    coverage_feature_id: String,
    state: String,
}
#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RouteInput {
    mode: String,
    graph_version: String,
    profile_hash: String,
    scenario_id: String,
    max_snap_distance_m: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    dependency_sha256: Option<String>,
}
#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RoadSelection {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    edge_ids: Option<Vec<String>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    highway_classes: Option<Vec<String>>,
}
#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    scenario_id: String,
    metric_definition_version: String,
    crash_window_id: String,
    window_start: String,
    window_end: String,
    required_host_ids: Vec<String>,
    required_service_type: String,
    required_technologies: Vec<String>,
    coverage_release_set_id: String,
    coverage_reference_date: String,
    coverage_regime: String,
    coverage_inputs: Vec<CoverageInput>,
    ran_group_evidence: Vec<Value>,
    capability_scenario_date: String,
    required_capability_code: String,
    facility_versions: Vec<Value>,
    facility_receipt_id: String,
    road_selection: RoadSelection,
    sampling_spacing_m: f64,
    length_tolerance_m: f64,
    crash_match_tolerance_m: f64,
    crash_ambiguity_margin_m: f64,
    matching_crs: String,
    context_radius_m: f64,
    allowed_severity_classes: Vec<String>,
    allow_provisional: bool,
    temporal_alignment: String,
    route: RouteInput,
}

fn text<'a>(row: &'a Value, key: &str) -> Result<&'a str> {
    row[key]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("missing {key}"))
}
fn number(row: &Value, key: &str) -> Result<f64> {
    row[key]
        .as_f64()
        .filter(|x| x.is_finite())
        .with_context(|| format!("invalid {key}"))
}
fn save(ctx: &Context, name: &str, value: &Value) -> Result<String> {
    let path = ctx.output.join(name);
    fs::write(&path, serde_json::to_vec_pretty(value)?)?;
    Ok(sql_literal(&path.to_string_lossy()))
}
fn unique(values: &[String], label: &str) -> Result<()> {
    ensure!(
        !values.is_empty()
            && values.iter().all(|s| !s.trim().is_empty())
            && values.iter().collect::<BTreeSet<_>>().len() == values.len(),
        "{label} must be nonempty and unique"
    );
    Ok(())
}
fn graph_request(p: &Parameters) -> Result<route::ExistingGraphRequest> {
    Ok(route::ExistingGraphRequest {
        dependency_sha256: p
            .route
            .dependency_sha256
            .clone()
            .context("native graph dependency SHA required")?,
        graph_version: p.route.graph_version.clone(),
        profile_hash: p.route.profile_hash.clone(),
        scenario_id: p.route.scenario_id.clone(),
        max_snap_distance_m: p.route.max_snap_distance_m,
        facility_versions: p.facility_versions.clone(),
    })
}

fn validate_request(ctx: &Context, p: &Parameters) -> Result<Value> {
    ensure!(
        DateTime::parse_from_rfc3339(&p.window_start)?
            < DateTime::parse_from_rfc3339(&p.window_end)?,
        "crash window must be a nonempty half-open interval"
    );
    NaiveDate::parse_from_str(&p.coverage_reference_date, "%Y-%m-%d")?;
    NaiveDate::parse_from_str(&p.capability_scenario_date, "%Y-%m-%d")?;
    unique(&p.required_host_ids, "required host IDs")?;
    unique(&p.required_technologies, "required technologies")?;
    ensure!(
        p.required_technologies
            .iter()
            .all(|s| matches!(s.as_str(), "2G" | "3G" | "4G" | "5G"))
            && matches!(
                p.required_service_type.as_str(),
                "ordinary_mobile_prediction" | "mobile_data"
            ),
        "unsupported declared mobile service universe"
    );
    unique(&p.allowed_severity_classes, "severity classes")?;
    ensure!(
        p.allowed_severity_classes
            .iter()
            .all(|s| matches!(s.as_str(), "fatal" | "hospitalisation")),
        "this pilot supports reported fatal/hospitalisation burden only"
    );
    ensure!(
        !p.scenario_id.is_empty()
            && !p.metric_definition_version.is_empty()
            && !p.crash_window_id.is_empty()
            && !p.coverage_release_set_id.is_empty(),
        "scenario and metric identities required"
    );
    ensure!(
        matches!(
            p.coverage_regime.as_str(),
            "acma_2026" | "carrier_legacy" | "unknown"
        ),
        "unsupported coverage regime"
    );
    ensure!(
        p.matching_crs == "EPSG:7855",
        "bounded FNQ pilot requires local MGA2020 zone55"
    );
    for (name, value, max) in [
        ("sampling spacing", p.sampling_spacing_m, 10_000.0),
        ("length tolerance", p.length_tolerance_m, 1.0),
        ("crash match tolerance", p.crash_match_tolerance_m, 1000.0),
        ("snap limit", p.route.max_snap_distance_m, 1000.0),
        ("context radius", p.context_radius_m, 100_000.0),
    ] {
        ensure!(
            value.is_finite() && value > 0.0 && value <= max,
            "invalid {name}"
        );
    }
    ensure!(
        p.crash_ambiguity_margin_m.is_finite()
            && p.crash_ambiguity_margin_m >= 0.0
            && p.crash_ambiguity_margin_m <= p.crash_match_tolerance_m,
        "invalid ambiguity margin"
    );
    ensure!(
        matches!(
            p.temporal_alignment.as_str(),
            "synthetic_same_period" | "mixed_vintage_documented_scenario"
        ),
        "explicit temporal alignment required"
    );
    ensure!(
        matches!(p.route.mode.as_str(), "constant_synthetic" | "native_osrm"),
        "unsupported routing mode"
    );
    let all_synthetic = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .all(|r| r["access_status"] == "synthetic");
    if p.route.mode == "constant_synthetic" || p.temporal_alignment == "synthetic_same_period" {
        ensure!(
            all_synthetic,
            "constant timing and same-period fixture mode require wholly synthetic provenance"
        );
    }
    if !all_synthetic {
        ensure!(
            p.route.mode == "native_osrm",
            "real roads require native routing"
        );
    }
    let protocol = ctx.asset("protocol")?;
    let plan = contracts::read_json(&protocol.path)?;
    text(&plan, "protocol_id")?;
    DateTime::parse_from_rfc3339(text(&plan, "created_at")?)?;
    let scenarios = plan["scenarios"]
        .as_array()
        .context("protocol scenarios missing")?;
    let selected = scenarios
        .iter()
        .filter(|s| s["scenario_id"] == p.scenario_id)
        .collect::<Vec<_>>();
    ensure!(
        selected.len() == 1 && selected[0]["settings"] == ctx.job.parameters,
        "analysis settings differ from the exact frozen protocol scenario"
    );
    ensure!(
        ctx.job
            .dependencies
            .iter()
            .any(|d| d.sha256 == p.facility_receipt_id),
        "facility receipt must identify a declared dependency by SHA256"
    );
    let dependency = ctx
        .job
        .dependencies
        .iter()
        .find(|d| d.sha256 == p.facility_receipt_id)
        .unwrap();
    let facility_bundle = contracts::read_json(&dependency.path)?;
    ensure!(
        !p.facility_versions.is_empty(),
        "at least one eligible documented emergency facility required"
    );
    let mut seen = BTreeSet::new();
    let capability = ctx.asset("capability")?;
    if capability.receipt["access_status"] != "synthetic" {
        ensure!(
            capability.receipt["sha256"]
                == "5c70d094e07a9a78fd3e5005160bc6c8f2f7595679608be06c60bd946f78deb5"
                && capability.receipt["terms_sha256"]
                    == "48ea1f5d192ddbca34c58e6aa9f384ecaff1128b56d9199bc1adacae51cafb96"
                && capability.receipt["source_release_id"]
                    == "CURATED_CAIRNS_ED_CAPABILITY_5c70d094e07a9a78"
                && capability.receipt["source_id"] == "CURATED_CAIRNS_EMERGENCY_CAPABILITY"
                && capability.receipt["access_status"] == "public_metadata"
                && capability.receipt["licence_name"]
                    == "Prepared local factual capability mapping; underlying Queensland Health CC BY-ND4.0 and exceptions retained"
                && capability.receipt["licence_url"]
                    == "https://creativecommons.org/licenses/by-nd/4.0/"
                && capability.receipt["redistribution_status"] == "conditional"
                && capability.receipt["attribution"]
                    == "Source: The State of Queensland (Queensland Health), Cairns and Hinterland Hospital and Health Service, Cairns Hospital public page, document modified4November2026, captured15December2026. CC BY-ND4.0 and publisher exceptions retained. No endorsement implied.",
            "public capability is outside the qualified source/terms/rights boundary"
        );
    } else {
        ensure!(
            all_synthetic,
            "synthetic capability cannot qualify a non-synthetic analysis"
        );
        ensure!(
            capability.receipt["sha256"]
                != "5c70d094e07a9a78fd3e5005160bc6c8f2f7595679608be06c60bd946f78deb5",
            "known public capability cannot be relabelled synthetic"
        );
    }
    let input = contracts::read_json(&capability.path)?;
    let reviews = input.as_array().cloned().unwrap_or_else(|| vec![input]);
    let mut admitted = Vec::new();
    for identity in &p.facility_versions {
        let id = text(identity, "facility_id")?;
        let version = text(identity, "facility_version")?;
        ensure!(seen.insert((id, version)), "duplicate facility version");
        let facility = contracts::rows(&facility_bundle, "facility")
            .iter()
            .find(|r| r["facility_id"] == id && r["facility_version"] == version)
            .context("exact facility version missing from declared facility receipt")?;
        ensure!(
            !matches!(
                facility["operational_status"].as_str(),
                Some("closed" | "inactive" | "proposed")
            ),
            "closed or uncommissioned facility is ineligible"
        );
        let review = reviews
            .iter()
            .find(|r| {
                r["facility_id"] == id
                    && r["facility_version"] == version
                    && r["capability"] == p.required_capability_code
            })
            .context("exact capability receipt missing")?;
        ensure!(
            p.required_capability_code == "emergency_department"
                && review["capability_status"] == "documented",
            "required emergency capability is not documented"
        );
        let document_date =
            DateTime::parse_from_rfc3339(text(review, "source_document_modified_at")?)?
                .date_naive();
        let scenario_date = NaiveDate::parse_from_str(&p.capability_scenario_date, "%Y-%m-%d")?;
        ensure!(
            document_date <= scenario_date,
            "capability evidence postdates the declared scenario"
        );
        for (key, lower) in [
            ("operational_valid_from", true),
            ("operational_valid_to", false),
        ] {
            if let Some(value) = review[key].as_str() {
                let d = NaiveDate::parse_from_str(
                    value
                        .get(..10)
                        .context("capability validity date requires YYYY-MM-DD")?,
                    "%Y-%m-%d",
                )?;
                ensure!(
                    if lower {
                        scenario_date >= d
                    } else {
                        scenario_date < d
                    },
                    "facility capability outside known validity interval"
                );
            }
        }
        for (key, lower) in [("valid_from", true), ("valid_to", false)] {
            if let Some(value) = facility[key].as_str() {
                let d = NaiveDate::parse_from_str(value, "%Y-%m-%d")?;
                ensure!(
                    if lower {
                        scenario_date >= d
                    } else {
                        scenario_date < d
                    },
                    "facility outside source validity interval"
                );
            }
        }
        text(review, "capability_evidence_id")?;
        admitted.push(review.clone());
    }
    Ok(
        json!({"protocol_id":plan["protocol_id"],"protocol_sha256":protocol.receipt["sha256"],
        "capability_asset_sha256":capability.receipt["sha256"],"capability_reviews":admitted,
        "capability_meaning":"Confirmed documentary eligibility only; staffing, entrance, capacity and retrospective service availability remain unverified."}),
    )
}

fn selected_coverage(ctx: &Context, p: &Parameters) -> Result<Vec<Value>> {
    let mut seen = BTreeSet::new();
    let mut result = Vec::new();
    for selection in &p.coverage_inputs {
        ensure!(
            seen.insert((&selection.source_release_id, &selection.coverage_feature_id)),
            "duplicate coverage selection"
        );
        let row = contracts::rows(&ctx.bundle, "coverage_prediction")
            .iter()
            .find(|r| {
                r["source_release_id"] == selection.source_release_id
                    && r["coverage_feature_id"] == selection.coverage_feature_id
            })
            .context("selected coverage source/feature missing")?;
        ensure!(
            row["map_reference_date"] == p.coverage_reference_date
                && row["coverage_regime"] == p.coverage_regime,
            "coverage date or regime mismatch"
        );
        ensure!(
            row["service_type"] == p.required_service_type
                && p.required_technologies
                    .iter()
                    .any(|t| row["technology"] == *t),
            "coverage service outside declared universe"
        );
        let host = text(row, "host_network_id")?;
        ensure!(
            p.required_host_ids.iter().any(|h| h == host),
            "coverage host is outside required services"
        );
        ensure!(
            matches!(selection.state.as_str(), "covered" | "no_coverage"),
            "coverage state invalid"
        );
        match row["standard_tier"].as_str() {
            Some("no_coverage") => ensure!(
                selection.state == "no_coverage",
                "negative tier cannot be positive evidence"
            ),
            Some("good" | "moderate" | "basic") => ensure!(
                selection.state == "covered",
                "positive tier cannot be negative evidence"
            ),
            None => ensure!(
                selection.state == "covered"
                    && p.coverage_regime == "carrier_legacy"
                    && row["original_label"]
                        == "TPG Claimed 5G Outdoor Mobile Coverage (ACCC) January 2025",
                "legacy label has no qualified state mapping in this bounded adapter"
            ),
            _ => anyhow::bail!("unsupported tier"),
        }
        let domain = contracts::rows(&ctx.bundle, "coverage_domain")
            .iter()
            .find(|d| {
                d["coverage_domain_id"] == row["coverage_domain_id"]
                    && d["source_release_id"] == row["source_release_id"]
            })
            .context("coverage domain receipt missing")?;
        ensure!(
            domain["footprint_id"] == row["footprint_id"]
                && domain["technology"] == row["technology"],
            "coverage feature/domain identity differs"
        );
        // Only the intersection of a feature with its own documented domain is
        // usable evidence. An exhaustive flag alone does not create a footprint.
        let Some(domain_geometry) = domain["geometry"].as_str() else {
            continue;
        };
        let clipped=ctx.query(&format!("SELECT lower(ST_AsHEXWKB(g)) geometry,ST_IsEmpty(g) empty FROM (SELECT ST_CollectionExtract(ST_Intersection(ST_GeomFromHEXWKB({}),ST_GeomFromHEXWKB({})),3) g);",
            sql_literal(text(row,"geometry")?),sql_literal(domain_geometry)))?;
        ensure!(clipped.len() == 1, "coverage domain intersection missing");
        if clipped[0]["empty"] == true {
            continue;
        }
        let mut copy = row.clone();
        copy["state"] = json!(selection.state);
        copy["geometry"] = clipped[0]["geometry"].clone();
        result.push(copy);
    }
    result.sort_by_key(|r| {
        (
            r["source_release_id"].to_string(),
            r["coverage_feature_id"].to_string(),
        )
    });
    Ok(result)
}

fn select_roads(ctx: &Context, p: &Parameters) -> Result<Vec<Value>> {
    ensure!(
        p.road_selection.edge_ids.is_some() != p.road_selection.highway_classes.is_some(),
        "choose explicit edges or qualified highway classes"
    );
    if let Some(ids) = &p.road_selection.edge_ids {
        unique(ids, "selected edge IDs")?;
    }
    let classes = if let Some(classes) = &p.road_selection.highway_classes {
        unique(classes, "highway classes")?;
        ensure!(
            p.route.mode == "native_osrm",
            "highway class selection requires the qualified OSM graph"
        );
        Some(route::existing_way_classes(ctx, &graph_request(p)?)?)
    } else {
        None
    };
    let mut groups = BTreeMap::<String, Vec<Value>>::new();
    for row in contracts::rows(&ctx.bundle, "road_edge")
        .iter()
        .filter(|r| {
            r["graph_version"] == p.route.graph_version && r["profile_hash"] == p.route.profile_hash
        })
    {
        let from = text(row, "from_node")?;
        let to = text(row, "to_node")?;
        let key = json!([row["osm_way_id"], from.min(to), from.max(to)]).to_string();
        groups.entry(key).or_default().push(row.clone());
    }
    let mut parents = Vec::new();
    let mut seen_ids = BTreeSet::new();
    for group in groups.values_mut() {
        group.sort_by_key(|r| r["edge_id"].to_string());
        let aliases = group
            .iter()
            .map(|r| text(r, "edge_id").map(str::to_owned))
            .collect::<Result<Vec<_>>>()?;
        let selected = if let Some(ids) = &p.road_selection.edge_ids {
            ids.iter().any(|id| aliases.contains(id))
        } else {
            let class = classes
                .as_ref()
                .unwrap()
                .get(text(&group[0], "osm_way_id")?);
            class.is_some_and(|c| {
                p.road_selection
                    .highway_classes
                    .as_ref()
                    .unwrap()
                    .contains(c)
            })
        };
        if !selected {
            continue;
        }
        seen_ids.extend(aliases.iter().cloned());
        let first = &group[0];
        parents.push(json!({"parent_edge_id":first["edge_id"],"parent_edge_aliases":aliases,
            "geometry":first["geometry"],"source_release_id":first["source_release_id"],
            "osm_way_id":first["osm_way_id"],"road_class":classes.as_ref().and_then(|c| c.get(first["osm_way_id"].as_str().unwrap_or(""))),
            "source_length_m":first["length_m"]}));
    }
    if let Some(ids) = &p.road_selection.edge_ids {
        ensure!(
            ids.iter().all(|id| seen_ids.contains(id)),
            "selected edge absent from exact graph/profile"
        );
    }
    ensure!(
        !parents.is_empty() && parents.len() <= 10_000,
        "bounded nonempty road selection required"
    );
    parents.sort_by_key(|r| r["parent_edge_id"].to_string());
    Ok(parents)
}

fn spatial_segments(
    ctx: &Context,
    p: &Parameters,
    parents: &[Value],
    coverage: &[Value],
) -> Result<Vec<Value>> {
    let input = save(ctx, "corridor-parent-inputs.json", &json!(parents))?;
    ctx.execute(&format!("CREATE TABLE corridor_parents AS SELECT parent_edge_id,ST_GeomFromHEXWKB(geometry) g FROM read_json({input},columns={{parent_edge_id:'VARCHAR',geometry:'VARCHAR',parent_edge_aliases:'VARCHAR[]',source_release_id:'VARCHAR',osm_way_id:'VARCHAR',road_class:'VARCHAR',source_length_m:'DOUBLE'}}); CREATE TABLE corridor_pieces AS SELECT * FROM corridor_parents;"))?;
    let mut geometries = BTreeSet::new();
    for row in coverage {
        if !geometries.insert(text(row, "geometry")?) {
            continue;
        }
        let polygon = format!("ST_GeomFromHEXWKB({})", sql_literal(text(row, "geometry")?));
        ctx.execute(&format!("CREATE OR REPLACE TABLE corridor_pieces AS WITH cuts AS (SELECT parent_edge_id,ST_Intersection(g,{polygon}) g FROM corridor_pieces UNION ALL SELECT parent_edge_id,ST_Difference(g,{polygon}) g FROM corridor_pieces), parts AS (SELECT parent_edge_id,unnest(ST_Dump(ST_CollectionExtract(g,2))) part FROM cuts) SELECT parent_edge_id,part.geom g FROM parts WHERE NOT ST_IsEmpty(part.geom) AND ST_Length(part.geom)>0;"))?;
    }
    let spacing = p.sampling_spacing_m;
    ctx.execute(&format!("SET geometry_always_xy=true; CREATE TABLE corridor_samples AS WITH measures AS (SELECT parent_edge_id,g,greatest(1,ceil(ST_Length_Spheroid(ST_Transform(g,'EPSG:7844','EPSG:4326',always_xy:=true))/{spacing})::BIGINT) n FROM corridor_pieces), samples AS (SELECT parent_edge_id,ST_LineSubstring(g,i::DOUBLE/n,(i+1)::DOUBLE/n) g FROM measures,range(n) sample(i)) SELECT parent_edge_id,g FROM samples;"))?;
    let rows = ctx.query("SET geometry_always_xy=true; SELECT s.parent_edge_id,lower(ST_AsHEXWKB(s.g)) geometry,lower(ST_AsHEXWKB(ST_LineInterpolatePoint(s.g,0.5))) midpoint_geometry,ST_Length_Spheroid(ST_Transform(s.g,'EPSG:7844','EPSG:4326',always_xy:=true)) length_m,ST_Length_Spheroid(ST_Transform(p.g,'EPSG:7844','EPSG:4326',always_xy:=true)) parent_length_m,least(ST_LineLocatePoint(p.g,ST_StartPoint(s.g)),ST_LineLocatePoint(p.g,ST_EndPoint(s.g))) segment_start_fraction,greatest(ST_LineLocatePoint(p.g,ST_StartPoint(s.g)),ST_LineLocatePoint(p.g,ST_EndPoint(s.g))) segment_end_fraction FROM corridor_samples s JOIN corridor_parents p USING(parent_edge_id) ORDER BY parent_edge_id,segment_start_fraction,segment_end_fraction,geometry;")?;
    ensure!(
        !rows.is_empty() && rows.len() <= 20_000,
        "bounded nonempty corridor segmentation required"
    );
    let mut totals = BTreeMap::<String, (f64, f64)>::new();
    let mut output = Vec::new();
    for mut row in rows {
        let id = text(&row, "parent_edge_id")?.to_owned();
        let length = number(&row, "length_m")?;
        let parent_length = number(&row, "parent_length_m")?;
        ensure!(
            length > 0.0 && length <= spacing + p.length_tolerance_m,
            "sample length exceeds fixed spacing"
        );
        let entry = totals.entry(id).or_insert((0.0, parent_length));
        entry.0 += length;
        let segment_id = format!(
            "segment_{}",
            sha256_bytes(&serde_json::to_vec(&json!([
                row["parent_edge_id"],
                row["geometry"]
            ]))?)
        );
        row["segment_id"] = json!(segment_id);
        row["origin_id"] = json!(format!("corridor:{}:{segment_id}", ctx.run_id));
        output.push(row);
    }
    ensure!(
        totals.len() == parents.len(),
        "segmentation dropped a parent road"
    );
    ensure!(
        totals
            .values()
            .all(|(sum, total)| (sum - total).abs() <= p.length_tolerance_m),
        "segmentation failed length conservation"
    );
    let input = save(ctx, "corridor-segment-inputs.json", &json!(output))?;
    ctx.execute(&format!("CREATE TABLE corridor_segments AS SELECT segment_id,parent_edge_id,ST_GeomFromHEXWKB(geometry) g FROM read_json({input},columns={{segment_id:'VARCHAR',parent_edge_id:'VARCHAR',geometry:'VARCHAR',midpoint_geometry:'VARCHAR',length_m:'DOUBLE',parent_length_m:'DOUBLE',segment_start_fraction:'DOUBLE',segment_end_fraction:'DOUBLE',origin_id:'VARCHAR'}});"))?;
    Ok(output)
}

fn coverage_states(
    ctx: &Context,
    p: &Parameters,
    segments: &[Value],
    coverage: &[Value],
) -> Result<BTreeMap<String, Value>> {
    let mut hit_map = BTreeMap::<String, Vec<Value>>::new();
    if !coverage.is_empty() {
        let polygons = coverage
            .iter()
            .map(|r| {
                json!({"source_release_id":r["source_release_id"],
            "coverage_feature_id":r["coverage_feature_id"],"geometry":r["geometry"]})
            })
            .collect::<Vec<_>>();
        let path = save(ctx, "corridor-coverage-inputs.json", &json!(polygons))?;
        let hits=ctx.query(&format!("SET geometry_always_xy=true; WITH polygons AS (SELECT source_release_id,coverage_feature_id,ST_GeomFromHEXWKB(geometry) g FROM read_json({path},columns={{source_release_id:'VARCHAR',coverage_feature_id:'VARCHAR',geometry:'VARCHAR'}})) SELECT s.segment_id,p.source_release_id,p.coverage_feature_id,ST_Length_Spheroid(ST_Transform(ST_CollectionExtract(ST_Intersection(s.g,p.g),2),'EPSG:7844','EPSG:4326',always_xy:=true)) overlap_length_m FROM corridor_segments s JOIN polygons p ON ST_Intersects(s.g,p.g);") )?;
        for hit in hits {
            hit_map
                .entry(text(&hit, "segment_id")?.into())
                .or_default()
                .push(hit);
        }
    }
    let mut states = BTreeMap::new();
    for segment in segments {
        let id = text(segment, "segment_id")?;
        let length = number(segment, "length_m")?;
        let hits = hit_map.get(id).cloned().unwrap_or_default();
        let mut host_evidence = Vec::new();
        let mut lower = 0usize;
        let mut upper = 0usize;
        for host in &p.required_host_ids {
            let mut features = Vec::new();
            for hit in &hits {
                let overlap = number(hit, "overlap_length_m")?;
                // Absolute tolerance alone could turn an endpoint touch into
                // complete support on a tiny child. Require positive relative
                // full-line support as well as the declared absolute bound.
                if overlap <= 0.0
                    || (overlap - length).abs() > p.length_tolerance_m.min(length * 1e-6)
                {
                    continue;
                }
                let row = coverage
                    .iter()
                    .find(|r| {
                        r["source_release_id"] == hit["source_release_id"]
                            && r["coverage_feature_id"] == hit["coverage_feature_id"]
                    })
                    .unwrap();
                if row["host_network_id"] == *host {
                    features.push(row);
                }
            }
            let mut technology_states = Vec::new();
            for tech in &p.required_technologies {
                let selected = features
                    .iter()
                    .filter(|r| r["technology"] == *tech)
                    .collect::<Vec<_>>();
                let yes = selected.iter().any(|r| r["state"] == "covered");
                let no = selected.iter().any(|r| r["state"] == "no_coverage");
                technology_states.push(if yes && !no {
                    "covered"
                } else if no && !yes {
                    "no_coverage"
                } else {
                    "unknown"
                });
            }
            let state = if technology_states.contains(&"covered") {
                "covered"
            } else if technology_states.iter().all(|s| *s == "no_coverage") {
                "no_coverage"
            } else {
                "unknown"
            };
            lower += usize::from(state == "covered");
            upper += usize::from(state != "no_coverage");
            let strings = |field: &str| {
                features
                    .iter()
                    .filter_map(|r| r[field].as_str().map(str::to_owned))
                    .collect::<BTreeSet<_>>()
                    .into_iter()
                    .collect::<Vec<_>>()
            };
            host_evidence.push(json!({"host_network_id":host,"brand_ids":strings("brand_id"),"state":state,
                "source_release_ids":strings("source_release_id"),"coverage_feature_ids":strings("coverage_feature_id"),
                "coverage_domain_ids":strings("coverage_domain_id"),
                "no_coverage_basis":if state=="no_coverage" {Some("explicit_no_coverage_feature")} else {None},
                "reason":if state=="unknown" {Some("Missing, partial or contradictory evidence for the declared service/technology universe; absence is unknown.")} else {None}}));
        }
        let state = if lower > 0 {
            "predicted_any_host_coverage"
        } else if upper == 0 {
            "predicted_no_host_coverage"
        } else {
            "unknown"
        };
        states.insert(
            id.into(),
            json!({"host_evidence":host_evidence,"available_host_lower":lower,
            "available_host_upper":upper,"reception_state":state}),
        );
    }
    Ok(states)
}

struct CrashMatches {
    by_segment: BTreeMap<String, Vec<Value>>,
    evidence: Vec<Value>,
    origins: Vec<Value>,
}

fn match_crashes(ctx: &Context, p: &Parameters) -> Result<CrashMatches> {
    let start = DateTime::parse_from_rfc3339(&p.window_start)?;
    let end = DateTime::parse_from_rfc3339(&p.window_end)?;
    let mut eligible = Vec::new();
    let mut evidence = Vec::new();
    for crash in contracts::rows(&ctx.bundle, "crash_event") {
        let reason = if !p
            .allowed_severity_classes
            .iter()
            .any(|s| crash["severity_class"] == *s)
        {
            Some("severity_outside_protocol")
        } else if crash["location_status"] != "located" || crash["geometry"].is_null() {
            Some("location_not_admitted")
        } else if crash["observed_start"].is_null() || crash["observed_end"].is_null() {
            Some("unknown_event_interval")
        } else {
            let a = DateTime::parse_from_rfc3339(text(crash, "observed_start")?)?;
            let b = DateTime::parse_from_rfc3339(text(crash, "observed_end")?)?;
            if a < start || a >= end || b > end {
                Some("source_interval_not_fully_within_window")
            } else if (crash["severity_class"] == "fatal"
                && crash["fatalities_completeness"] == "beyond_reporting_cutoff")
                || (crash["severity_class"] == "hospitalisation"
                    && crash["hospitalised_completeness"] == "beyond_reporting_cutoff")
            {
                Some("beyond_source_reporting_cutoff")
            } else if !p.allow_provisional
                && matches!(
                    crash["revision_status"].as_str(),
                    Some("preliminary" | "may_be_revised" | "unknown")
                )
            {
                Some("provisional_revision_not_admitted")
            } else {
                None
            }
        };
        let key = json!([crash["source_release_id"], crash["source_crash_id"]]).to_string();
        if let Some(reason) = reason {
            evidence.push(json!({"crash_key":key,"status":"excluded","reason":reason}));
        } else {
            eligible.push(json!({"crash_key":key,"geometry":crash["geometry"]}));
        }
    }
    let mut matches = BTreeMap::<String, Vec<Value>>::new();
    let mut origins = Vec::new();
    if eligible.is_empty() {
        return Ok(CrashMatches {
            by_segment: matches,
            evidence,
            origins,
        });
    }
    let path = save(ctx, "eligible-crash-inputs.json", &json!(eligible))?;
    let candidates=ctx.query(&format!("WITH crashes AS (SELECT crash_key,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:7855',always_xy:=true) g FROM read_json({path},columns={{crash_key:'VARCHAR',geometry:'VARCHAR'}})), distances AS (SELECT c.crash_key,p.parent_edge_id,ST_Distance(c.g,ST_Transform(p.g,'EPSG:7844','EPSG:7855',always_xy:=true)) distance_m FROM crashes c CROSS JOIN corridor_parents p) SELECT * FROM distances WHERE distance_m<={} ORDER BY crash_key,distance_m,parent_edge_id;",p.crash_match_tolerance_m))?;
    let mut by_crash = BTreeMap::<String, Vec<Value>>::new();
    for row in candidates {
        by_crash
            .entry(text(&row, "crash_key")?.into())
            .or_default()
            .push(row);
    }
    let mut admitted = Vec::new();
    for crash in &eligible {
        let key = text(crash, "crash_key")?;
        let candidates = by_crash.get(key).cloned().unwrap_or_default();
        if candidates.is_empty() {
            evidence.push(
                json!({"crash_key":key,"status":"unmatched","reason":"outside_match_tolerance"}),
            );
            continue;
        }
        if candidates.len() > 1
            && number(&candidates[1], "distance_m")? - number(&candidates[0], "distance_m")?
                <= p.crash_ambiguity_margin_m
        {
            evidence.push(json!({"crash_key":key,"status":"ambiguous","reason":"multiple_distinct_physical_parents_within_ambiguity_margin","candidates":candidates}));
            continue;
        }
        admitted.push(
            json!({"crash_key":key,"parent_edge_id":candidates[0]["parent_edge_id"],
            "geometry":crash["geometry"],"distance_m":candidates[0]["distance_m"]}),
        );
    }
    if !admitted.is_empty() {
        let path = save(ctx, "matched-crash-parent-inputs.json", &json!(admitted))?;
        let children=ctx.query(&format!("WITH crashes AS (SELECT crash_key,parent_edge_id,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:7855',always_xy:=true) g FROM read_json({path},columns={{crash_key:'VARCHAR',parent_edge_id:'VARCHAR',geometry:'VARCHAR',distance_m:'DOUBLE'}})), distances AS (SELECT c.crash_key,s.segment_id,ST_Distance(c.g,ST_Transform(s.g,'EPSG:7844','EPSG:7855',always_xy:=true)) distance_m FROM crashes c JOIN corridor_segments s USING(parent_edge_id)) SELECT * FROM distances QUALIFY row_number() OVER(PARTITION BY crash_key ORDER BY distance_m,segment_id)=1 ORDER BY crash_key;"))?;
        for child in children {
            let key = text(&child, "crash_key")?;
            let parts: Vec<String> = serde_json::from_str(key)?;
            let crash = contracts::rows(&ctx.bundle, "crash_event")
                .iter()
                .find(|r| r["source_release_id"] == parts[0] && r["source_crash_id"] == parts[1])
                .unwrap();
            let parent = admitted.iter().find(|r| r["crash_key"] == key).unwrap();
            let origin_id = format!("crash:{}:{}", ctx.run_id, sha256_bytes(key.as_bytes()));
            matches
                .entry(text(&child, "segment_id")?.into())
                .or_default()
                .push(crash.clone());
            evidence.push(json!({"crash_key":key,"status":"matched","parent_edge_id":parent["parent_edge_id"],
                "segment_id":child["segment_id"],"distance_m":parent["distance_m"],"origin_id":origin_id,
                "child_boundary_rule":"Nearest child of the unique physical parent; exact ties use stable segment ID once."}));
            origins.push(json!({"origin_id":origin_id,"geometry":crash["geometry"],"parent_edge_id":parent["parent_edge_id"],"crash_key":key}));
        }
    }
    evidence.sort_by_key(|r| r["crash_key"].to_string());
    Ok(CrashMatches {
        by_segment: matches,
        evidence,
        origins,
    })
}

fn query_routes(
    ctx: &Context,
    p: &Parameters,
    segments: &[Value],
    crashes: &[Value],
) -> Result<(Vec<Value>, Value)> {
    let mut origins = segments
        .iter()
        .map(|s| {
            json!({"origin_id":s["origin_id"],"geometry":s["midpoint_geometry"],
        "parent_edge_id":s["parent_edge_id"]})
        })
        .collect::<Vec<_>>();
    origins.extend_from_slice(crashes);
    if p.route.mode == "native_osrm" {
        return route::on_existing_graph(ctx, &graph_request(p)?, &origins);
    }
    let mut rows = Vec::new();
    for origin in &origins {
        for facility in &p.facility_versions {
            let candidates = contracts::rows(&ctx.bundle, "route_time")
                .iter()
                .filter(|r| {
                    r["origin_id"] == origin["parent_edge_id"]
                        && r["facility_id"] == facility["facility_id"]
                        && r["facility_version"] == facility["facility_version"]
                        && r["graph_version"] == p.route.graph_version
                        && r["profile_hash"] == p.route.profile_hash
                        && r["scenario_id"] == p.route.scenario_id
                })
                .collect::<Vec<_>>();
            ensure!(
                candidates.len() == 1,
                "one exact constant synthetic parent route required"
            );
            let mut row = candidates[0].clone();
            row["origin_id"] = origin["origin_id"].clone();
            row["run_id"] = json!(ctx.run_id);
            rows.push(row);
        }
    }
    Ok((
        rows,
        json!({"engine":"constant_synthetic","meaning":"Project-authored constant parent duration fixture only; no observed or native real-world timing claim.","origin_count":origins.len()}),
    ))
}

fn nearest_route<'a>(
    routes: &'a [Value],
    origin: &str,
    max_snap: f64,
) -> Result<Option<&'a Value>> {
    let selected = routes
        .iter()
        .filter(|r| r["origin_id"] == origin)
        .collect::<Vec<_>>();
    ensure!(
        !selected.is_empty(),
        "route origin missing from complete facility matrix"
    );
    if selected.iter().any(|r| {
        r["route_status"] == "unknown"
            || r["origin_snap_distance_m"]
                .as_f64()
                .is_none_or(|d| d > max_snap)
            || r["destination_snap_distance_m"]
                .as_f64()
                .is_none_or(|d| d > max_snap)
    }) {
        return Ok(None);
    }
    let eligible = selected
        .iter()
        .filter(|r| {
            r["route_status"] == "reachable"
                && r["origin_snap_distance_m"]
                    .as_f64()
                    .is_some_and(|d| d <= max_snap)
                && r["destination_snap_distance_m"]
                    .as_f64()
                    .is_some_and(|d| d <= max_snap)
        })
        .copied()
        .collect::<Vec<_>>();
    if let Some(nearest) = eligible.iter().min_by(|a, b| {
        a["duration_s"]
            .as_f64()
            .unwrap()
            .total_cmp(&b["duration_s"].as_f64().unwrap())
            .then_with(|| {
                a["facility_id"]
                    .to_string()
                    .cmp(&b["facility_id"].to_string())
            })
    }) {
        return Ok(Some(*nearest));
    }
    if selected.iter().all(|r| {
        r["route_status"] == "unreachable"
            && r["origin_snap_distance_m"]
                .as_f64()
                .is_some_and(|d| d <= max_snap)
            && r["destination_snap_distance_m"]
                .as_f64()
                .is_some_and(|d| d <= max_snap)
    }) {
        return Ok(Some(selected[0]));
    }
    Ok(None)
}

fn exposure(ctx: &Context, p: &Parameters) -> Result<BTreeMap<String, Value>> {
    let Some(asset) = ctx.job.assets.iter().find(|a| a.role == "traffic") else {
        return Ok(BTreeMap::new());
    };
    let rows = contracts::read_json(&asset.path)?;
    let mut result = BTreeMap::new();
    for row in rows.as_array().context("traffic asset must be an array")? {
        ensure!(
            row["period_start"] == p.window_start && row["period_end"] == p.window_end,
            "traffic denominator period differs from crash window"
        );
        let status = text(row, "traffic_vehicle_km_status")?;
        ensure!(
            matches!(
                status,
                "observed" | "estimated" | "unknown" | "not_applicable"
            ),
            "unsupported traffic status"
        );
        if matches!(status, "observed" | "estimated") {
            ensure!(
                number(row, "traffic_vehicle_km")? >= 0.0,
                "negative vehicle-km"
            );
        } else {
            ensure!(
                row["traffic_vehicle_km"].is_null(),
                "unknown exposure must be null"
            );
        }
        let mut value = row.clone();
        value["source_release_id"] = asset.receipt["source_release_id"].clone();
        ensure!(
            result
                .insert(text(row, "parent_edge_id")?.to_owned(), value)
                .is_none(),
            "duplicate parent traffic denominator"
        );
    }
    Ok(result)
}

struct RiskSupport<'a> {
    states: &'a BTreeMap<String, Value>,
    matches: &'a BTreeMap<String, Vec<Value>>,
    routes: &'a [Value],
    request: &'a Value,
}

fn risk_rows(
    ctx: &Context,
    p: &Parameters,
    segments: &[Value],
    parents: &[Value],
    support: RiskSupport<'_>,
) -> Result<Vec<Value>> {
    let RiskSupport {
        states,
        matches,
        routes,
        request,
    } = support;
    let exposures = exposure(ctx, p)?;
    let parent_ids = parents
        .iter()
        .map(|r| text(r, "parent_edge_id"))
        .collect::<Result<BTreeSet<_>>>()?;
    ensure!(
        exposures.keys().all(|k| parent_ids.contains(k.as_str())),
        "traffic record refers to an unselected physical parent"
    );
    let mut crash_sources = contracts::rows(&ctx.bundle, "crash_event")
        .iter()
        .filter_map(|r| r["source_release_id"].as_str())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    crash_sources.sort();
    ensure!(
        !crash_sources.is_empty(),
        "at least one admitted crash source required, including explicit zero-event evidence"
    );
    let mut rows = Vec::new();
    for segment in segments {
        let segment_id = text(segment, "segment_id")?;
        let parent = parents
            .iter()
            .find(|r| r["parent_edge_id"] == segment["parent_edge_id"])
            .unwrap();
        let state = &states[segment_id];
        let reception = text(state, "reception_state")?;
        let events = matches.get(segment_id).cloned().unwrap_or_default();
        let length = number(segment, "length_m")?;
        let parent_length = number(segment, "parent_length_m")?;
        let route = nearest_route(
            routes,
            text(segment, "origin_id")?,
            p.route.max_snap_distance_m,
        )?;
        let route_status = route
            .and_then(|r| r["route_status"].as_str())
            .unwrap_or("unknown");
        let duration = route.and_then(|r| r["duration_s"].as_f64());
        let route_measure = if route_status == "reachable" {
            "estimated"
        } else if route_status == "unreachable" {
            "not_applicable"
        } else {
            "unknown"
        };
        let capability = route.and_then(|r| {
            request["capability_reviews"]
                .as_array()
                .unwrap()
                .iter()
                .find(|c| {
                    c["facility_id"] == r["facility_id"]
                        && c["facility_version"] == r["facility_version"]
                })
        });
        let exposure = exposures.get(text(parent, "parent_edge_id")?);
        let vehicle_km = exposure
            .and_then(|e| e["traffic_vehicle_km"].as_f64())
            .map(|v| v * length / parent_length);
        let rate = vehicle_km
            .filter(|v| *v > 0.0)
            .map(|v| events.len() as f64 / v * 1_000_000.0);
        let casualty_sum = |field: &str| {
            events
                .iter()
                .map(|r| r[field].as_u64())
                .collect::<Option<Vec<_>>>()
                .and_then(|v| v.into_iter().try_fold(0_u64, |sum, n| sum.checked_add(n)))
        };
        let total_casualties = casualty_sum("total_casualties");
        let casualty_rate = vehicle_km
            .filter(|v| *v > 0.0)
            .zip(total_casualties)
            .map(|(v, c)| c as f64 / v * 1_000_000.0);
        let relevant_ran = p
            .ran_group_evidence
            .iter()
            .filter(|g| {
                g["host_network_ids"].as_array().is_some_and(|hosts| {
                    hosts.iter().any(|host| {
                        state["host_evidence"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .any(|h| h["host_network_id"] == *host && h["state"] == "covered")
                    })
                })
            })
            .cloned()
            .collect::<Vec<_>>();
        let covered_hosts = state["host_evidence"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|h| h["state"] == "covered")
            .collect::<Vec<_>>();
        let fully_grouped = !covered_hosts.is_empty()
            && covered_hosts.iter().all(|h| {
                relevant_ran.iter().any(|g| {
                    g["host_network_ids"]
                        .as_array()
                        .is_some_and(|ids| ids.contains(&h["host_network_id"]))
                })
            });
        let group_count = fully_grouped.then(|| {
            relevant_ran
                .iter()
                .filter_map(|g| g["group_id"].as_str())
                .collect::<BTreeSet<_>>()
                .len()
        });
        let documented_shared = relevant_ran.iter().any(|group| {
            covered_hosts
                .iter()
                .filter(|host| {
                    group["host_network_ids"]
                        .as_array()
                        .is_some_and(|ids| ids.contains(&host["host_network_id"]))
                })
                .count()
                > 1
        });
        let mut row = ctx.row("corridor_risk", None)?;
        row.extend(json!({"corridor_id":format!("corridor_{}",sha256_bytes(&serde_json::to_vec(&json!([ctx.run_id,p.scenario_id,segment_id]))?)),
            "scenario_id":p.scenario_id,"metric_definition_version":p.metric_definition_version,"evidence_class":"modelled_scenario",
            "segment_id":segment_id,"parent_edge_id":parent["parent_edge_id"],"parent_edge_aliases":parent["parent_edge_aliases"],
            "parent_length_m":parent_length,"segment_start_fraction":segment["segment_start_fraction"],"segment_end_fraction":segment["segment_end_fraction"],
            "length_m":length,"length_method":"geodesic","length_tolerance_m":p.length_tolerance_m,
            "crash_window_id":p.crash_window_id,"window_start":p.window_start,"window_end":p.window_end,"crash_source_release_ids":crash_sources}).as_object().unwrap().clone());
        row.extend(json!({"coverage_release_set_id":p.coverage_release_set_id,"coverage_regime":p.coverage_regime,
            "required_host_ids":p.required_host_ids,"host_evidence":state["host_evidence"],
            "available_host_lower":state["available_host_lower"],"available_host_lower_status":"estimated",
            "available_host_upper":state["available_host_upper"],"available_host_upper_status":"estimated",
            "documented_ran_group_count":group_count,"documented_ran_group_count_status":if group_count.is_some(){"estimated"}else{"unknown"},
            "network_sharing_group":if documented_shared && relevant_ran.len()==1 {relevant_ran[0]["group_id"].clone()}else{Value::Null},
            "ran_group_evidence":relevant_ran,"independence_status":if documented_shared {"documented_shared_ran"}else{"unknown"},
            "reception_state":reception,"covered_length_m":if reception=="predicted_any_host_coverage"{length}else{0.0},
            "covered_length_m_status":"estimated","uncovered_length_m":if reception=="predicted_no_host_coverage"{length}else{0.0},
            "uncovered_length_m_status":"estimated","unknown_length_m":if reception=="unknown"{length}else{0.0},"unknown_length_m_status":"estimated"}).as_object().unwrap().clone());
        row.extend(json!({"matched_crash_refs":events.iter().map(|r|json!({"source_release_id":r["source_release_id"],"source_crash_id":r["source_crash_id"]})).collect::<Vec<_>>(),
            "crash_count":events.len(),"crash_count_status":"estimated","fatal_crash_count":events.iter().filter(|r|r["severity_class"]=="fatal" || r["fatalities"].as_u64().is_some_and(|v|v>0)).count(),"fatal_crash_count_status":"estimated",
            "fatalities":casualty_sum("fatalities"),"fatalities_status":if casualty_sum("fatalities").is_some(){"estimated"}else{"unknown"},
            "hospitalised_casualties":casualty_sum("hospitalised_casualties"),"hospitalised_casualties_status":if casualty_sum("hospitalised_casualties").is_some(){"estimated"}else{"unknown"},
            "total_casualties":total_casualties,"total_casualties_status":if total_casualties.is_some(){"estimated"}else{"unknown"},
            "crash_completeness":if events.iter().any(|r| r["revision_status"]!="final" || r["fatalities_completeness"]!="within_reporting_window" || r["hospitalised_completeness"]!="within_reporting_window"){"partial"}else{"within_reporting_window"},
            "crash_match_method":"nearest_unambiguous","crash_match_tolerance_m":p.crash_match_tolerance_m,"crash_match_tolerance_m_status":"estimated"}).as_object().unwrap().clone());
        row.extend(json!({"graph_version":p.route.graph_version,"profile_hash":p.route.profile_hash,"route_scenario_id":p.route.scenario_id,
            "facility_receipt_id":p.facility_receipt_id,"facility_id":route.map(|r|r["facility_id"].clone()),"facility_version":route.map(|r|r["facility_version"].clone()),
            "required_capability_code":p.required_capability_code,"capability_receipt_id":capability.map(|c|c["capability_evidence_id"].clone()),
            "capability_status":if capability.is_some(){"confirmed"}else{"unknown"},"route_origin_id":segment["origin_id"],
            "route_support_method":if p.route.mode=="constant_synthetic"{"constant_synthetic"}else{"fixed_spacing_midpoint"},
            "sampling_spacing_m":if p.route.mode=="constant_synthetic"{None}else{Some(p.sampling_spacing_m)},
            "sampling_spacing_m_status":if p.route.mode=="constant_synthetic"{"not_applicable"}else{"estimated"},"duration_s":duration,"duration_s_status":route_measure,
            "route_status":route_status,"over_30min":duration.map(|d|d>1800.0),"over_30min_status":route_measure,
            "over_60min":duration.map(|d|d>3600.0),"over_60min_status":route_measure,
            "origin_snap_distance_m":route.map(|r|r["origin_snap_distance_m"].clone()),
            "origin_snap_distance_m_status":route.map(|r|r["origin_snap_distance_m_status"].clone()).unwrap_or(json!("unknown")),
            "destination_snap_distance_m":route.map(|r|r["destination_snap_distance_m"].clone()),
            "destination_snap_distance_m_status":route.map(|r|r["destination_snap_distance_m_status"].clone()).unwrap_or(json!("unknown")),
            "max_snap_distance_m":p.route.max_snap_distance_m,"traffic_vehicle_km":vehicle_km,"traffic_vehicle_km_status":if vehicle_km.is_some(){"estimated"}else{"unknown"}}).as_object().unwrap().clone());
        row.extend(json!({"traffic_source_release_id":exposure.map(|r|r["source_release_id"].clone()),"traffic_period_start":exposure.map(|r|r["period_start"].clone()),"traffic_period_end":exposure.map(|r|r["period_end"].clone()),
            "crash_rate_per_million_vehicle_km":rate,"crash_rate_per_million_vehicle_km_status":if rate.is_some(){"estimated"}else if vehicle_km==Some(0.0){"not_applicable"}else{"unknown"},
            "casualty_rate_per_million_vehicle_km":casualty_rate,"casualty_rate_per_million_vehicle_km_status":if casualty_rate.is_some(){"estimated"}else if vehicle_km==Some(0.0){"not_applicable"}else{"unknown"},
            "uncertainty_note":"Source coordinates, coverage boundary, source reporting lag, chosen graph/profile and fixed midpoint spacing limit interpretation; omitted or contradictory services remain unknown.",
            "limitations":format!("Modelled multi-network reception for {} over {:?} only; no emergency-call, dispatch, response-time, clinical readiness or causal outcome claim. {}. Ground access is to a versioned documented facility point, not a verified emergency entrance.",p.required_service_type,p.required_technologies,p.temporal_alignment),
            "geometry":segment["geometry"]}).as_object().unwrap().clone());
        rows.push(Value::Object(row));
    }
    Ok(rows)
}

fn contextual_allocations(
    ctx: &Context,
    p: &Parameters,
    risks: &[Value],
) -> Result<(Vec<Value>, Value)> {
    let areas = contracts::rows(&ctx.bundle, "area");
    let mut allocations = Vec::new();
    let mut area_context = Vec::new();
    let mut ambiguous = Vec::new();
    if !areas.is_empty() {
        let input=areas.iter().map(|r|json!({"area_type":r["area_type"],"area_code":r["area_code"],"geography_version":r["geography_version"],"geometry":r["geometry"]})).collect::<Vec<_>>();
        let path = save(ctx, "corridor-area-inputs.json", &json!(input))?;
        let intersections=ctx.query(&format!("SET geometry_always_xy=true; WITH areas AS (SELECT area_type,area_code,geography_version,ST_GeomFromHEXWKB(geometry) g FROM read_json({path},columns={{area_type:'VARCHAR',area_code:'VARCHAR',geography_version:'VARCHAR',geometry:'VARCHAR'}})), line_intersections AS (SELECT s.segment_id,a.area_type,a.area_code,a.geography_version,ST_CollectionExtract(ST_Intersection(s.g,a.g),2) g FROM corridor_segments s JOIN areas a ON ST_Intersects(s.g,a.g)), unions AS (SELECT segment_id,area_type,geography_version,ST_Length_Spheroid(ST_Transform(ST_Union_Agg(g),'EPSG:7844','EPSG:4326',always_xy:=true)) union_length_m FROM line_intersections GROUP BY segment_id,area_type,geography_version) SELECT o.segment_id,o.area_type,o.area_code,o.geography_version,ST_Length_Spheroid(ST_Transform(o.g,'EPSG:7844','EPSG:4326',always_xy:=true)) overlap_length_m,u.union_length_m FROM line_intersections o JOIN unions u USING(segment_id,area_type,geography_version) ORDER BY segment_id,area_type,geography_version,area_code;"))?;
        let mut groups = BTreeMap::<String, Vec<Value>>::new();
        for i in intersections {
            if number(&i, "overlap_length_m")? > 0.0 {
                groups
                    .entry(
                        json!([i["segment_id"], i["area_type"], i["geography_version"]])
                            .to_string(),
                    )
                    .or_default()
                    .push(i);
            }
        }
        for (key, group) in groups {
            let risk = risks
                .iter()
                .find(|r| r["segment_id"] == group[0]["segment_id"])
                .unwrap();
            let length = number(risk, "length_m")?;
            let total = group
                .iter()
                .map(|r| number(r, "overlap_length_m"))
                .collect::<Result<Vec<_>>>()?
                .iter()
                .sum::<f64>();
            let union_length = number(&group[0], "union_length_m")?;
            if total > length + p.length_tolerance_m
                || total > union_length + p.length_tolerance_m.min(length * 1e-6)
            {
                ambiguous.push(json!({"allocation_group":key,"reason":"overlapping_area_support_or_boundary_coincidence","overlap_length_m":total,"union_length_m":union_length,"length_m":length}));
                continue;
            }
            for intersection in group {
                let mut row = ctx.row("corridor_area_allocation", None)?;
                row.extend(json!({"corridor_id":risk["corridor_id"],"segment_id":risk["segment_id"],"area_type":intersection["area_type"],"area_code":intersection["area_code"],"geography_version":intersection["geography_version"],
                    "overlap_length_m":intersection["overlap_length_m"],"overlap_weight":(number(&intersection,"overlap_length_m")?/length).min(1.0),"uncovered_weight":(1.0-total/length).max(0.0),
                    "weight_basis":"length","allocation_method":"native_line_polygon_intersection","quality_status":"estimated"}).as_object().unwrap().clone());
                let matches_area = |r: &&Value| {
                    r["area_type"] == intersection["area_type"]
                        && r["area_code"] == intersection["area_code"]
                        && r["geography_version"] == intersection["geography_version"]
                };
                area_context.push(json!({"segment_id":risk["segment_id"],"area_type":intersection["area_type"],"area_code":intersection["area_code"],"geography_version":intersection["geography_version"],
                    "classifications":contracts::rows(&ctx.bundle,"classification").iter().filter(matches_area).collect::<Vec<_>>(),
                    "population_context":contracts::rows(&ctx.bundle,"population").iter().filter(matches_area).collect::<Vec<_>>(),
                    "population_interpretation":"Area-level context only; neither allocated crash outcome nor traffic exposure."}));
                allocations.push(Value::Object(row));
            }
        }
    }
    let mut point_inputs = Vec::new();
    for table in ["intervention", "radio_site"] {
        for (index, row) in contracts::rows(&ctx.bundle, table).iter().enumerate() {
            if row["geometry"].is_string() {
                point_inputs
                    .push(json!({"table_name":table,"row_index":index,"geometry":row["geometry"]}));
            }
        }
    }
    let mut infrastructure = Vec::new();
    if !point_inputs.is_empty() {
        let path = save(
            ctx,
            "corridor-infrastructure-inputs.json",
            &json!(point_inputs),
        )?;
        let nearby=ctx.query(&format!("WITH points AS (SELECT table_name,row_index,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:7855',always_xy:=true) g FROM read_json({path},columns={{table_name:'VARCHAR',row_index:'BIGINT',geometry:'VARCHAR'}})), distances AS (SELECT p.table_name,p.row_index,s.segment_id,ST_Distance(p.g,ST_Transform(s.g,'EPSG:7844','EPSG:7855',always_xy:=true)) distance_m FROM points p CROSS JOIN corridor_segments s) SELECT * FROM distances WHERE distance_m<={} ORDER BY table_name,row_index,segment_id;",p.context_radius_m))?;
        for item in nearby {
            let table = text(&item, "table_name")?;
            let row =
                &contracts::rows(&ctx.bundle, table)[item["row_index"].as_u64().unwrap() as usize];
            let mut context = row.clone();
            context.as_object_mut().unwrap().remove("geometry");
            infrastructure.push(json!({"segment_id":item["segment_id"],"distance_m":item["distance_m"],"table":table,"source_record":context,
                "meaning":"Nearby programme/licensed-site context only; status is preserved. No serving-cell relationship, commissioning, active transmission or physical independence inferred."}));
        }
    }
    Ok((
        allocations,
        json!({"area_context":area_context,"ambiguous_allocations":ambiguous,"infrastructure_context":infrastructure,
        "context_radius_m":p.context_radius_m,"population_is_traffic_denominator":false}),
    ))
}

/// Aggregate only comparable rows of one admitted scenario. Unknown exposure
/// cannot disappear through an implicit partial-denominator sum.
pub(crate) fn summarize(rows: &[Value]) -> Value {
    let sum = |field: &str| rows.iter().filter_map(|r| r[field].as_f64()).sum::<f64>();
    let complete = |field: &str| {
        rows.iter()
            .map(|r| r[field].as_f64())
            .collect::<Option<Vec<_>>>()
            .map(|v| v.iter().sum::<f64>())
    };
    let exact_count = |field: &str| {
        rows.iter()
            .try_fold(0_u64, |sum, r| sum.checked_add(r[field].as_u64()?))
    };
    let measure = |field: &str| json!({"value":exact_count(field),"unknown_segments":rows.iter().filter(|r|r[field].is_null()).count()});
    let no_over = |field: &str| {
        rows.iter()
            .filter(|r| r["reception_state"] == "predicted_no_host_coverage" && r[field] == true)
            .filter_map(|r| r["length_m"].as_f64())
            .sum::<f64>()
    };
    let route_length = |state: &str| {
        rows.iter()
            .filter(|r| r["route_status"] == state)
            .filter_map(|r| r["length_m"].as_f64())
            .sum::<f64>()
    };
    let denominator = complete("traffic_vehicle_km").filter(|x| *x > 0.0);
    json!({"segment_count":rows.len(),"length_m":sum("length_m"),"covered_length_m":sum("covered_length_m"),
        "uncovered_length_m":sum("uncovered_length_m"),"unknown_length_m":sum("unknown_length_m"),
        "no_coverage_lower_length_m":sum("uncovered_length_m"),"no_coverage_upper_length_m":sum("uncovered_length_m")+sum("unknown_length_m"),
        "no_coverage_over_30min_length_m":no_over("over_30min"),"no_coverage_over_60min_length_m":no_over("over_60min"),
        "unreachable_length_m":route_length("unreachable"),"unknown_route_length_m":route_length("unknown"),
        "crash_count":exact_count("crash_count"),"fatal_crash_count":exact_count("fatal_crash_count"),
        "fatalities":measure("fatalities"),"hospitalised_casualties":measure("hospitalised_casualties"),"total_casualties":measure("total_casualties"),
        "traffic_vehicle_km":complete("traffic_vehicle_km"),"traffic_unknown_segments":rows.iter().filter(|r|r["traffic_vehicle_km"].is_null()).count(),
        "crash_rate_per_million_vehicle_km":denominator.zip(exact_count("crash_count")).map(|(d,c)|c as f64/d*1_000_000.0),
        "casualty_rate_per_million_vehicle_km":denominator.zip(exact_count("total_casualties")).map(|(d,c)|c as f64/d*1_000_000.0)})
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    let request = validate_request(ctx, &p)?;
    // Record the operations actually requested below. The automatic WGS84
    // ensemble conversion has no independently established epoch/accuracy;
    // source positional accuracy must not inherit projection precision.
    ctx.job.parameters["crs_operations"] = json!([
        {"source_crs":"EPSG:7844","target_crs":"EPSG:4326",
         "operation_id":format!("DuckDB Spatial ST_Transform; embedded PROJ {} automatic CRS operation; WGS84 ensemble/epoch unresolved",ctx.runtime.duckdb_proj_version),
         "accuracy_m":null,"accuracy_m_status":"unknown","grid_files":[],"axis_order":"xy"},
        {"source_crs":"EPSG:7844","target_crs":"EPSG:7855",
         "operation_id":format!("DuckDB Spatial ST_Transform; embedded PROJ {} GDA2020 MGA zone55 same-datum conversion",ctx.runtime.duckdb_proj_version),
         "accuracy_m":null,"accuracy_m_status":"not_applicable","grid_files":[],"axis_order":"xy"}
    ]);
    let coverage = selected_coverage(ctx, &p)?;
    let parents = select_roads(ctx, &p)?;
    let segments = spatial_segments(ctx, &p, &parents, &coverage)?;
    let states = coverage_states(ctx, &p, &segments, &coverage)?;
    let CrashMatches {
        by_segment: matches,
        evidence: matching_evidence,
        origins: crash_origins,
    } = match_crashes(ctx, &p)?;
    let (routes, routing_evidence) = query_routes(ctx, &p, &segments, &crash_origins)?;
    let risks = risk_rows(
        ctx,
        &p,
        &segments,
        &parents,
        RiskSupport {
            states: &states,
            matches: &matches,
            routes: &routes,
            request: &request,
        },
    )?;
    let (allocations, contexts) = contextual_allocations(ctx, &p, &risks)?;
    let mut crash_access = Vec::new();
    for crash in &crash_origins {
        let nearest = nearest_route(
            &routes,
            text(crash, "origin_id")?,
            p.route.max_snap_distance_m,
        )?;
        crash_access.push(json!({"crash_key":crash["crash_key"],"origin_id":crash["origin_id"],
            "support":"actual eligible matched crash point; separate from road midpoint",
            "route_status":nearest.map(|r|r["route_status"].clone()).unwrap_or(json!("unknown")),
            "duration_s":nearest.map(|r|r["duration_s"].clone()),
            "facility_id":nearest.map(|r|r["facility_id"].clone()),"facility_version":nearest.map(|r|r["facility_version"].clone())}));
    }
    let mut summary = summarize(&risks);
    let statuses =
        matching_evidence
            .iter()
            .fold(BTreeMap::<String, usize>::new(), |mut counts, row| {
                *counts
                    .entry(row["status"].as_str().unwrap().to_owned())
                    .or_default() += 1;
                counts
            });
    summary["unmatched_crash_count"] = json!(
        statuses.get("unmatched").copied().unwrap_or(0)
            + statuses.get("ambiguous").copied().unwrap_or(0)
    );
    summary["outside_match_tolerance_crash_count"] =
        json!(statuses.get("unmatched").copied().unwrap_or(0));
    summary["ambiguous_crash_count"] = json!(statuses.get("ambiguous").copied().unwrap_or(0));
    summary["excluded_crash_count"] = json!(statuses.get("excluded").copied().unwrap_or(0));
    summary["input_crash_records"] = json!(contracts::rows(&ctx.bundle, "crash_event").len());
    let mut scientific = risks
        .iter()
        .map(|r| {
            let mut value = r.clone();
            for field in [
                "run_id",
                "corridor_id",
                "source_release_id",
                "route_origin_id",
                "facility_receipt_id",
                "capability_receipt_id",
                "crash_source_release_ids",
                "matched_crash_refs",
                "host_evidence",
                "coverage_release_set_id",
                "ran_group_evidence",
            ] {
                value.as_object_mut().unwrap().remove(field);
            }
            value
        })
        .collect::<Vec<_>>();
    scientific.sort_by_key(Value::to_string);
    let scientific_sha256 = sha256_bytes(&serde_json::to_vec(&scientific)?);
    save(
        ctx,
        "corridor-match-evidence.json",
        &json!(matching_evidence),
    )?;
    save(ctx, "corridor-crash-access.json", &json!(crash_access))?;
    save(ctx, "corridor-route-evidence.json", &routing_evidence)?;
    save(ctx, "corridor-context.json", &contexts)?;
    save(ctx, "corridor-request-evidence.json", &request)?;
    save(
        ctx,
        "corridor-scientific-projection.json",
        &json!(scientific),
    )?;
    ctx.write_table("route_time", routes)?;
    ctx.write_table("corridor_risk", risks)?;
    ctx.write_table("corridor_area_allocation", allocations)?;
    Ok(
        json!({"engine":"native_duckdb_spatial_with_shared_routing","scenario_id":p.scenario_id,
        "metric_definition_version":p.metric_definition_version,"protocol_id":request["protocol_id"],"protocol_sha256":request["protocol_sha256"],
        "summary":summary,"physical_parent_count":parents.len(),"road_class_selection":p.road_selection,
        "matching":{"method":"nearest_unique_physical_parent_then_nearest_child_once","crs":p.matching_crs,
            "tolerance_m":p.crash_match_tolerance_m,"ambiguity_margin_m":p.crash_ambiguity_margin_m,"statuses":statuses},
        "length_method":"DuckDB Spatial geodesic after explicit EPSG:7844 to EPSG:4326 PROJ transformation; opposite directed inventory edges count once for physical length.",
        "sampling":{"method":if p.route.mode=="constant_synthetic"{"constant_synthetic"}else{"fixed_spacing_midpoint"},"spacing_m":p.sampling_spacing_m,"continuous_road_travel_time_verified":false},
        "coverage":{"required_host_ids":p.required_host_ids,"required_service_type":p.required_service_type,"required_technologies":p.required_technologies,"reference_date":p.coverage_reference_date,"regime":p.coverage_regime,
            "missing_service_or_polygon_is_no_coverage":false,"host_service_count_proves_independent_infrastructure":false},
        "temporal_alignment":p.temporal_alignment,"capability_scenario_date":p.capability_scenario_date,
        "route_mode":p.route.mode,"graph_version":p.route.graph_version,"profile_hash":p.route.profile_hash,
        "scientific_projection_sha256":scientific_sha256,
        "scientific_review_state":"descriptive_fixture_and_bounded_source_qualified_pending_external_scientific_review",
        "limitations":["Reported crashes and casualties measure burden; they are not collision risk without compatible vehicle-km exposure.",
            "Hospitalisation follows the source definition and is not automatically a nationally harmonised serious injury category.",
            "Coverage describes only the declared carrier service/technology universe at its source vintage. It does not establish successful Triple Zero calls.",
            "Ground access is modelled on the declared graph and documented facility point. Ambulance dispatch, staffing, entrance, current road conditions, aircraft availability and clinical outcomes are unverified.",
            "Unknown areas, carriers, crash matches and route outcomes stay separate; this bounded cohort is not a national completeness claim."]}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn report_count_remains_exact_above_float_integer_precision() {
        let rows = vec![json!({"crash_count":1,"fatal_crash_count":1,
            "total_casualties":9_007_199_254_740_993_u64,"fatalities":2,
            "hospitalised_casualties":null,"length_m":1.0})];
        let result = summarize(&rows);
        assert_eq!(
            result["total_casualties"]["value"].as_u64(),
            Some(9_007_199_254_740_993)
        );
        assert!(result["hospitalised_casualties"]["value"].is_null());
        assert_eq!(result["hospitalised_casualties"]["unknown_segments"], 1);
    }

    #[test]
    fn unknown_counts_or_exposure_do_not_produce_zero_burden_or_rate() {
        let rows = vec![json!({"crash_count":null,"fatal_crash_count":null,
            "traffic_vehicle_km":null,"total_casualties":null,"length_m":10.0})];
        let result = summarize(&rows);
        assert!(result["crash_count"].is_null());
        assert!(result["crash_rate_per_million_vehicle_km"].is_null());
        assert_eq!(result["traffic_unknown_segments"], 1);
    }
}
