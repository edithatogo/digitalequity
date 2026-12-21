//! Bounded OSM XML inventory and native OSRM preparation/table orchestration.
//! Path search and turn restrictions remain in OSRM; geodesy remains in PROJ
//! and DuckDB Spatial. No public service or socket is needed by the Node addon.
use crate::{
    contracts,
    runtime::{Context, run_tool, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, bail, ensure};
use quick_xml::{
    Reader,
    events::{BytesStart, Event},
};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::BufReader,
    path::Path,
};

const MAX_XML_BYTES: u64 = 20_000_000;
const MAX_QUERY_POINTS: usize = 100;
const SYNTHETIC_PROFILE: &[u8] = include_bytes!("../fixtures/foundation/routing/synthetic-car.lua");

#[derive(Debug, Default)]
struct Way {
    id: String,
    nodes: Vec<String>,
    tags: BTreeMap<String, String>,
}
#[derive(Debug, Default)]
struct Network {
    nodes: BTreeMap<String, [f64; 2]>,
    ways: Vec<Way>,
    restrictions: usize,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Origin {
    origin_id: String,
    coordinates: [f64; 2],
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Facility {
    facility_id: String,
    facility_version: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Points {
    source_crs: String,
    #[serde(default)]
    synthetic: Option<bool>,
    origins: Vec<Origin>,
    facilities: Vec<Facility>,
}

fn checked_xy(point: [f64; 2]) -> Result<[f64; 2]> {
    ensure!(
        point.iter().all(|v| v.is_finite())
            && (-180.0..=180.0).contains(&point[0])
            && (-90.0..=90.0).contains(&point[1]),
        "invalid longitude/latitude XY coordinate"
    );
    Ok(point)
}

fn attributes(event: &BytesStart<'_>) -> Result<BTreeMap<String, String>> {
    event
        .attributes()
        .map(|a| {
            let a = a?;
            Ok((
                a.key.as_ref().to_owned(),
                a.normalized_value(quick_xml::XmlVersion::Implicit1_0)?
                    .into_owned(),
            ))
        })
        .collect()
}

fn identifier(value: &str) -> Result<String> {
    let number: u64 = value
        .parse()
        .context("OSM identifiers must be positive decimal integers")?;
    ensure!(
        number > 0 && number <= i64::MAX as u64,
        "OSM identifier is outside the supported positive range"
    );
    Ok(number.to_string())
}

fn read_network(path: &Path) -> Result<Network> {
    ensure!(
        fs::metadata(path)?.len() <= MAX_XML_BYTES,
        "bounded OSM XML adapter exceeds 20 MB limit"
    );
    let mut reader = Reader::from_reader(BufReader::new(fs::File::open(path)?));
    reader.config_mut().trim_text(true);
    let mut buffer = Vec::new();
    let mut network = Network::default();
    let mut way: Option<Way> = None;
    let mut relation = false;
    let mut way_ids = BTreeSet::new();
    let mut has_root = false;
    loop {
        match reader.read_event_into(&mut buffer)? {
            Event::Start(ref e) | Event::Empty(ref e) => {
                let tag = e.name();
                let attrs = attributes(e)?;
                let get = |key: &str| {
                    attrs
                        .get(key)
                        .map(String::as_str)
                        .with_context(|| format!("OSM element lacks {key}"))
                };
                match tag.as_ref() {
                    "osm" => {
                        ensure!(!has_root, "multiple OSM roots");
                        has_root = true;
                    }
                    "node" => {
                        let id = identifier(get("id")?)?;
                        let xy = checked_xy([get("lon")?.parse()?, get("lat")?.parse()?])?;
                        ensure!(
                            network.nodes.insert(id, xy).is_none(),
                            "duplicate OSM node ID"
                        );
                    }
                    "way" => {
                        ensure!(way.is_none(), "nested OSM ways are invalid");
                        let id = identifier(get("id")?)?;
                        ensure!(way_ids.insert(id.clone()), "duplicate OSM way ID");
                        way = Some(Way {
                            id,
                            ..Way::default()
                        });
                    }
                    "nd" => {
                        if let Some(w) = &mut way {
                            w.nodes.push(identifier(get("ref")?)?);
                        }
                    }
                    "relation" => {
                        relation = true;
                    }
                    "tag" => {
                        let key = get("k")?;
                        let value = get("v")?;
                        if let Some(w) = &mut way {
                            ensure!(
                                w.tags.insert(key.to_owned(), value.to_owned()).is_none(),
                                "duplicate OSM way tag"
                            );
                        } else if relation && key == "type" && value == "restriction" {
                            network.restrictions += 1;
                        }
                    }
                    _ => {}
                }
            }
            Event::End(ref e) if e.name().as_ref() == "way" => {
                let w = way.take().context("unmatched OSM way end")?;
                ensure!(
                    w.nodes.len() >= 2,
                    "OSM way requires at least two node references"
                );
                network.ways.push(w);
            }
            Event::End(ref e) if e.name().as_ref() == "relation" => {
                relation = false;
            }
            Event::DocType(_) => {
                bail!("OSM XML document types and external entities are unsupported")
            }
            Event::Eof => break,
            _ => {}
        }
        buffer.clear();
    }
    ensure!(
        has_root && way.is_none() && !network.nodes.is_empty() && !network.ways.is_empty(),
        "incomplete or empty OSM XML"
    );
    for w in &network.ways {
        ensure!(
            w.nodes.iter().all(|id| network.nodes.contains_key(id)),
            "OSM way {} references absent nodes",
            w.id
        );
    }
    Ok(network)
}

fn tag<'a>(way: &'a Way, key: &str) -> &'a str {
    way.tags.get(key).map(String::as_str).unwrap_or("")
}

fn admitted(way: &Way, synthetic: bool) -> bool {
    if synthetic {
        tag(way, "highway") == "residential"
            && !matches!(tag(way, "access"), "no" | "private")
            && tag(way, "motor_vehicle") != "no"
    } else {
        !tag(way, "highway").is_empty() || tag(way, "route") == "ferry"
    }
}

fn directions(way: &Way) -> (bool, bool) {
    match tag(way, "oneway") {
        "yes" | "1" | "true" => (true, false),
        "-1" => (false, true),
        "no" | "0" | "false" => (true, true),
        _ if tag(way, "junction") == "roundabout" => (true, false),
        _ => (true, true),
    }
}

fn closure_ids(parameters: &Value, network: &Network) -> Result<BTreeSet<String>> {
    let mut result = BTreeSet::new();
    if let Some(values) = parameters.get("closed_way_ids") {
        for v in values
            .as_array()
            .context("closed_way_ids must be an array of string IDs")?
        {
            let id = identifier(v.as_str().context("closed way IDs must be strings")?)?;
            ensure!(result.insert(id.clone()), "duplicate closure way ID");
            ensure!(
                network.ways.iter().any(|w| w.id == id),
                "closure refers to absent OSM way {id}"
            );
        }
    }
    Ok(result)
}

fn lua_literal(text: &str) -> Result<String> {
    ensure!(
        !text.chars().any(char::is_control),
        "profile path contains control characters"
    );
    Ok(format!(
        "'{}'",
        text.replace('\\', "\\\\").replace('\'', "\\'")
    ))
}

fn write_profile_wrapper(path: &Path, profile: &Path, closures: &BTreeSet<String>) -> Result<()> {
    let profile_path = lua_literal(&profile.to_string_lossy())?;
    let search_path = lua_literal(
        &profile
            .parent()
            .context("profile directory missing")?
            .join("?.lua")
            .to_string_lossy(),
    )?;
    let closed = closures
        .iter()
        .map(|id| format!("[{id}]=true"))
        .collect::<Vec<_>>()
        .join(",");
    fs::write(
        path,
        format!(
            "-- Generated scenario adapter; original source/profile remain immutable.\npackage.path = {search_path}\npackage.cpath = ''\nlocal base = dofile({profile_path})\nlocal original = base.process_way\nlocal closed = {{{closed}}}\nbase.process_way = function(profile, way, result)\n  if closed[way:id()] then return end\n  return original(profile, way, result)\nend\nreturn base\n"
        ),
    )?;
    Ok(())
}

fn bridge(ctx: &Context, graph: &Path, requests: Vec<Value>) -> Result<Vec<Value>> {
    let input = json!({"graph_path": graph, "algorithm": "MLD", "requests": requests});
    let args = vec![
        ctx.tool("osrm_bridge")?.to_string_lossy().into_owned(),
        ctx.tool("osrm_node")?.to_string_lossy().into_owned(),
    ];
    let output = run_tool(ctx.tool("node")?, &args, Some(&serde_json::to_vec(&input)?))?;
    let value =
        contracts::parse_json(output.trim()).context("native OSRM bridge emitted invalid JSON")?;
    ensure!(
        value["engine"] == "native_osrm" && value["algorithm"] == "MLD",
        "unexpected routing engine response"
    );
    Ok(value["results"]
        .as_array()
        .context("native OSRM results missing")?
        .clone())
}

fn transformed_point(ctx: &Context, geometry: &str, source: &str) -> Result<[f64; 2]> {
    let sql = format!(
        "SELECT ST_X(g) AS x,ST_Y(g) AS y FROM (SELECT ST_Transform({geometry},{},'EPSG:4326',always_xy:=true) AS g);",
        sql_literal(source)
    );
    let rows = ctx.query(&sql)?;
    let row = rows.first().context("point transform returned no row")?;
    checked_xy([
        row["x"].as_f64().context("transformed longitude missing")?,
        row["y"].as_f64().context("transformed latitude missing")?,
    ])
}

fn require_crs_receipts(ctx: &Context) -> Result<()> {
    let ops = ctx.job.parameters["crs_operations"]
        .as_array()
        .context("routing requires explicit CRS operation receipts")?;
    for (source, target) in [("EPSG:4326", "EPSG:7844"), ("EPSG:7844", "EPSG:4326")] {
        ensure!(
            ops.iter().any(|o| o["source_crs"] == source
                && o["target_crs"] == target
                && o["axis_order"] == "xy"),
            "routing lacks an XY operation receipt for {source} to {target}"
        );
    }
    Ok(())
}

fn road_rows(
    ctx: &Context,
    network: &Network,
    closures: &BTreeSet<String>,
    synthetic: bool,
    graph_version: &str,
    profile_hash: &str,
    source_id: &str,
) -> Result<Vec<Value>> {
    // Transform the bounded source inventory in one native operation. Starting
    // a new spatial engine for every segment made even a small hospital road
    // extract impractical; the geodesic and CRS expressions are unchanged.
    let mut segments = Vec::new();
    for way in &network.ways {
        if closures.contains(&way.id) || !admitted(way, synthetic) {
            continue;
        }
        for (index, endpoints) in way.nodes.windows(2).enumerate() {
            let a = network.nodes[&endpoints[0]];
            let b = network.nodes[&endpoints[1]];
            ensure!(a != b, "zero-length OSM source segment");
            segments.push(json!({"segment_id":format!("{}:{index}",way.id),
                "wkt":format!("LINESTRING({} {},{} {})",a[0],a[1],b[0],b[1])}));
        }
    }
    ensure!(
        !segments.is_empty(),
        "no admitted road source segments remain"
    );
    let segment_path = ctx.output.join("road-segments.native-input.json");
    fs::write(&segment_path, serde_json::to_vec(&segments)?)?;
    let native = ctx.query(&format!(
        "SET geometry_always_xy=true; WITH raw AS (SELECT segment_id,ST_GeomFromText(wkt) AS g FROM read_json({},columns={{segment_id:'VARCHAR',wkt:'VARCHAR'}})), projected AS (SELECT segment_id,g,ST_Transform(g,'EPSG:4326','EPSG:7844',always_xy:=true) AS c FROM raw) SELECT segment_id,lower(ST_AsHEXWKB(c)) AS geometry,lower(ST_AsHEXWKB(ST_Reverse(c))) AS reverse_geometry,ST_Length_Spheroid(g) AS length_m FROM projected;",
        sql_literal(&segment_path.to_string_lossy())
    ))?;
    fs::remove_file(segment_path)?;
    let geometries: BTreeMap<_, _> = native
        .into_iter()
        .map(|row| {
            Ok((
                row["segment_id"]
                    .as_str()
                    .context("native segment ID missing")?
                    .to_owned(),
                row,
            ))
        })
        .collect::<Result<_>>()?;
    ensure!(
        geometries.len() == segments.len(),
        "native road transform dropped or duplicated a segment"
    );
    let mut rows = Vec::new();
    for way in &network.ways {
        if closures.contains(&way.id) || !admitted(way, synthetic) {
            continue;
        }
        let duration = if synthetic {
            ensure!(
                way.nodes.len() == 2,
                "fixed-duration fixture inventory requires exactly two nodes per admitted way"
            );
            let cost: f64 = tag(way, "dhe:duration_s")
                .parse()
                .context("synthetic way duration missing")?;
            ensure!(
                cost.is_finite() && cost > 0.0,
                "synthetic way duration must be positive and finite"
            );
            Some(cost)
        } else {
            None
        };
        let (forward, backward) = directions(way);
        for (index, endpoints) in way.nodes.windows(2).enumerate() {
            let geometry = geometries
                .get(&format!("{}:{index}", way.id))
                .context("road transform returned no matching segment")?;
            let length = geometry["length_m"]
                .as_f64()
                .context("road length missing")?;
            ensure!(length.is_finite() && length > 0.0, "road length is invalid");
            for reversed in [false, true] {
                if (!reversed && !forward) || (reversed && !backward) {
                    continue;
                }
                let mut row = ctx.row("road_edge", Some(source_id))?;
                row.extend(json!({
                    "graph_version":graph_version,
                    "edge_id":format!("{}:{}:{}",way.id,index,if reversed {"reverse"} else {"forward"}),
                    "from_node":endpoints[if reversed {1} else {0}],
                    "to_node":endpoints[if reversed {0} else {1}],
                    "osm_way_id":way.id,"length_m":length,"duration_s":duration,
                    "duration_s_status":if duration.is_some(){"estimated"}else{"unknown"},
                    "access_class":if synthetic{"fixture_profile_admitted"}else{"source_tag_inventory_profile_membership_unknown"},
                    "surface":way.tags.get("surface"),"ferry":tag(way,"route")=="ferry",
                    "seasonal_status":if tag(way,"seasonal").is_empty(){"unknown"}else{tag(way,"seasonal")},
                    "speed_source":if synthetic{"declared_synthetic_way_duration"}else{"profile_cost_not_exported"},
                    "profile_hash":profile_hash,
                    "geometry":geometry[if reversed{"reverse_geometry"}else{"geometry"}]
                }).as_object().unwrap().clone());
                rows.push(Value::Object(row));
            }
        }
    }
    ensure!(!rows.is_empty(), "no admitted road source segments remain");
    Ok(rows)
}

fn nonnegative(value: &Value, label: &str) -> Result<f64> {
    let result = value
        .as_f64()
        .with_context(|| format!("native {label} is missing"))?;
    ensure!(
        result.is_finite() && result >= 0.0,
        "native {label} is invalid"
    );
    Ok(result)
}

fn expected_service_error(reply: &Value, codes: &[&str]) -> bool {
    let error = &reply["error"];
    codes.iter().any(|code| {
        error["code"] == *code || error["message"].as_str().is_some_and(|s| s.contains(code))
    })
}

fn query_points(ctx: &Context, synthetic: bool) -> Result<(Points, &'static str)> {
    if let Some(asset) = ctx.job.assets.iter().find(|asset| asset.role == "points") {
        ensure!(
            ctx.job.parameters.get("care_origin_ids").is_none(),
            "choose a points asset or canonical care origins, not both"
        );
        let points: Points = serde_json::from_value(contracts::read_json(&asset.path)?)?;
        ensure!(
            asset.receipt["source_crs"] == points.source_crs,
            "point coordinates and receipt CRS differ"
        );
        return Ok((points, "qualified_points_asset"));
    }
    let ids = ctx.job.parameters["care_origin_ids"]
        .as_array()
        .context("routing requires a points asset or explicit canonical care_origin_ids")?;
    ensure!(
        !ids.is_empty() && ids.len() < MAX_QUERY_POINTS,
        "bounded nonempty care_origin_ids required"
    );
    let mut seen = BTreeSet::new();
    let mut inputs = Vec::new();
    for id in ids {
        let id = id
            .as_str()
            .filter(|id| !id.trim().is_empty())
            .context("care origin ID must be text")?;
        ensure!(seen.insert(id), "duplicate care origin ID");
        let origin = contracts::rows(&ctx.bundle, "care_origin")
            .iter()
            .find(|origin| origin["origin_id"] == id)
            .context("canonical care origin dependency missing")?;
        inputs.push(json!({"origin_id":id,"geometry":origin["geometry"]}));
    }
    let path = ctx.output.join("routing-origin-inputs.json");
    fs::write(&path, serde_json::to_vec(&inputs)?)?;
    let rows = ctx.query(&format!(
        "SELECT origin_id,ST_X(g) AS x,ST_Y(g) AS y FROM (SELECT origin_id,ST_GeomFromHEXWKB(geometry) AS g FROM read_json({},columns={{origin_id:'VARCHAR',geometry:'VARCHAR'}})) ORDER BY origin_id;",
        sql_literal(&path.to_string_lossy())
    ))?;
    let origins = rows
        .into_iter()
        .map(|row| {
            Ok(Origin {
                origin_id: row["origin_id"]
                    .as_str()
                    .context("origin ID missing")?
                    .into(),
                coordinates: [
                    row["x"].as_f64().context("origin longitude missing")?,
                    row["y"].as_f64().context("origin latitude missing")?,
                ],
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let facilities: Vec<Facility> =
        serde_json::from_value(ctx.job.parameters["facility_versions"].clone())?;
    Ok((
        Points {
            source_crs: "EPSG:7844".into(),
            synthetic: Some(synthetic),
            origins,
            facilities,
        },
        "canonical_care_origin_dependency",
    ))
}

struct MatrixIdentity<'a> {
    source_id: &'a str,
    graph_version: &'a str,
    profile_hash: &'a str,
    scenario: &'a str,
    closure_hash: &'a Option<String>,
}
struct MatrixResult {
    routes: Vec<Value>,
    nearest: Vec<Value>,
    table: Option<Value>,
    reasons: Vec<Value>,
    status_counts: BTreeMap<String, usize>,
}
fn matrix_routes(
    ctx: &Context,
    graph: &Path,
    points: &Points,
    coordinates: &[[f64; 2]],
    max_snap: f64,
    identity: &MatrixIdentity<'_>,
) -> Result<MatrixResult> {
    let MatrixIdentity {
        source_id,
        graph_version,
        profile_hash,
        scenario,
        closure_hash,
    } = identity;
    let nearest = bridge(
        ctx,
        graph,
        coordinates
            .iter()
            .map(|xy| {
                json!({"service":"nearest","options":{
                    "coordinates":[xy],"number":1,"generate_hints":false
                }})
            })
            .collect(),
    )?;
    ensure!(
        nearest.len() == coordinates.len(),
        "native nearest response length differs"
    );
    let mut snap_distances = Vec::new();
    for reply in &nearest {
        if reply["ok"] == true {
            snap_distances.push(Some(nonnegative(
                &reply["result"]["waypoints"][0]["distance"],
                "nearest snap distance",
            )?));
        } else {
            ensure!(
                expected_service_error(reply, &["NoSegment", "Could not find a matching segment"]),
                "native nearest failed: {}",
                reply["error"]
            );
            snap_distances.push(None);
        }
    }
    let admitted = snap_distances
        .iter()
        .map(|d| d.is_some_and(|d| d <= max_snap))
        .collect::<Vec<_>>();
    let valid = admitted
        .iter()
        .enumerate()
        .filter_map(|(i, yes)| yes.then_some(i))
        .collect::<Vec<_>>();
    let source_global = (0..points.origins.len())
        .filter(|i| admitted[*i])
        .collect::<Vec<_>>();
    let destination_global = (points.origins.len()..coordinates.len())
        .filter(|i| admitted[*i])
        .collect::<Vec<_>>();
    let mut table: Option<Value> = None;
    if !source_global.is_empty() && !destination_global.is_empty() {
        let local = |indices: &[usize]| {
            indices
                .iter()
                .map(|i| valid.iter().position(|v| v == i).unwrap())
                .collect::<Vec<_>>()
        };
        // A single nearest hint may discard another legal intersection approach.
        // Let OSRM choose its own candidates within the explicit snap radius and
        // check its returned source/destination distances again below.
        let reply = bridge(ctx, graph, vec![json!({"service":"table","options":{
            "coordinates":valid.iter().map(|i|coordinates[*i]).collect::<Vec<_>>(),
            "sources":local(&source_global),"destinations":local(&destination_global),
            "annotations":["duration","distance"],"radiuses":vec![max_snap;valid.len()],"generate_hints":false
        }})])?.into_iter().next().context("native table response missing")?;
        if reply["ok"] == true {
            let result = reply["result"].clone();
            ensure!(
                result["sources"]
                    .as_array()
                    .is_some_and(|a| a.len() == source_global.len())
                    && result["destinations"]
                        .as_array()
                        .is_some_and(|a| a.len() == destination_global.len()),
                "native table waypoint dimensions differ"
            );
            ensure!(
                result["durations"]
                    .as_array()
                    .is_some_and(|a| a.len() == source_global.len())
                    && result["distances"]
                        .as_array()
                        .is_some_and(|a| a.len() == source_global.len()),
                "native table row dimensions differ"
            );
            for (i, global) in source_global.iter().enumerate() {
                snap_distances[*global] = Some(nonnegative(
                    &result["sources"][i]["distance"],
                    "table source snap distance",
                )?);
                ensure!(
                    result["durations"][i]
                        .as_array()
                        .is_some_and(|a| a.len() == destination_global.len())
                        && result["distances"][i]
                            .as_array()
                            .is_some_and(|a| a.len() == destination_global.len()),
                    "native table column dimensions differ"
                );
            }
            for (i, global) in destination_global.iter().enumerate() {
                snap_distances[*global] = Some(nonnegative(
                    &result["destinations"][i]["distance"],
                    "table destination snap distance",
                )?);
            }
            table = Some(result);
        } else {
            ensure!(
                expected_service_error(&reply, &["NoTable", "NoRoute"]),
                "native table failed: {}",
                reply["error"]
            );
        }
    }
    let mut routes = Vec::new();
    let mut reasons = Vec::new();
    let mut status_counts = BTreeMap::<String, usize>::new();
    for (oi, origin) in points.origins.iter().enumerate() {
        for (fi, facility) in points.facilities.iter().enumerate() {
            let global_fi = points.origins.len() + fi;
            let origin_ok = snap_distances[oi].is_some_and(|d| d <= max_snap);
            let destination_ok = snap_distances[global_fi].is_some_and(|d| d <= max_snap);
            let (status, duration, distance, reason) = if !origin_ok || !destination_ok {
                ("unknown", None, None, "snap_limit_exceeded_or_no_segment")
            } else if let Some(result) = &table {
                let i = source_global
                    .iter()
                    .position(|v| *v == oi)
                    .context("source matrix index missing")?;
                let j = destination_global
                    .iter()
                    .position(|v| *v == global_fi)
                    .context("destination matrix index missing")?;
                let duration = &result["durations"][i][j];
                let distance = &result["distances"][i][j];
                if duration.is_null() {
                    ensure!(
                        distance.is_null(),
                        "native unreachable duration has a numeric distance"
                    );
                    ("unreachable", None, None, "no_path_in_declared_graph")
                } else {
                    (
                        "reachable",
                        Some(nonnegative(duration, "route duration")?),
                        Some(nonnegative(distance, "route distance")?),
                        "native_table_route",
                    )
                }
            } else {
                ("unreachable", None, None, "native_no_table_path")
            };
            let measure_status = match status {
                "reachable" => "estimated",
                "unreachable" => "not_applicable",
                _ => "unknown",
            };
            let mut row = ctx.row("route_time", Some(source_id))?;
            row.extend(json!({
                "graph_version":graph_version,"origin_id":origin.origin_id,
                "facility_id":facility.facility_id,"facility_version":facility.facility_version,
                "scenario_id":scenario,"profile_hash":profile_hash,"closure_set_hash":closure_hash,
                "duration_s":duration,"duration_s_status":measure_status,
                "distance_m":distance,"distance_m_status":measure_status,
                "origin_snap_distance_m":snap_distances[oi],
                "origin_snap_distance_m_status":if snap_distances[oi].is_some(){"estimated"}else{"unknown"},
                "destination_snap_distance_m":snap_distances[global_fi],
                "destination_snap_distance_m_status":if snap_distances[global_fi].is_some(){"estimated"}else{"unknown"},
                "route_status":status,"geometry":null
            }).as_object().unwrap().clone());
            routes.push(Value::Object(row));
            reasons.push(
                json!({"origin_id":origin.origin_id,"facility_id":facility.facility_id,
                               "facility_version":facility.facility_version,"reason":reason}),
            );
            *status_counts.entry(status.to_owned()).or_default() += 1;
        }
    }
    Ok(MatrixResult {
        routes,
        nearest,
        table,
        reasons,
        status_counts,
    })
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    require_crs_receipts(ctx)?;
    ensure!(
        ctx.job.parameters.get("fallback_speed").is_none(),
        "fallback speeds are not supported"
    );
    let osm = ctx.asset("osm")?.clone();
    let profile = ctx.asset("profile")?.clone();
    ensure!(
        osm.receipt["source_crs"] == "EPSG:4326",
        "OSM input must explicitly declare EPSG:4326"
    );
    let model = ctx.job.parameters["profile_model"]
        .as_str()
        .context("profile_model must be declared")?
        .to_owned();
    ensure!(
        matches!(model.as_str(), "synthetic_duration_v1" | "external_car"),
        "unsupported profile_model"
    );
    let synthetic = model == "synthetic_duration_v1";
    if synthetic {
        ensure!(
            sha256_file(&profile.path)? == sha256_bytes(SYNTHETIC_PROFILE),
            "synthetic profile differs from the qualified fixed-cost profile"
        );
        ensure!(
            osm.receipt["access_status"] == "synthetic",
            "fixed-cost profile is limited to declared synthetic input"
        );
    }
    let source_id = osm.receipt["source_release_id"]
        .as_str()
        .context("OSM source ID missing")?
        .to_owned();
    let scenario = ctx.job.parameters["scenario_id"]
        .as_str()
        .context("scenario_id is required")?
        .to_owned();
    ensure!(!scenario.trim().is_empty(), "scenario_id must not be blank");
    let max_snap = ctx.job.parameters["max_snap_distance_m"]
        .as_f64()
        .context("max_snap_distance_m is required")?;
    ensure!(
        max_snap.is_finite() && max_snap > 0.0,
        "snap distance must be positive and finite"
    );
    let network = read_network(&osm.path)?;
    let closures = closure_ids(&ctx.job.parameters, &network)?;
    let closure_hash = if closures.is_empty() {
        None
    } else {
        Some(sha256_bytes(&serde_json::to_vec(&closures)?))
    };
    let (points, origin_source) = query_points(ctx, synthetic)?;
    ensure!(
        matches!(points.source_crs.as_str(), "EPSG:4326" | "EPSG:7844"),
        "point CRS must be explicitly supported"
    );
    ensure!(
        !points.origins.is_empty()
            && !points.facilities.is_empty()
            && points.origins.len() + points.facilities.len() <= MAX_QUERY_POINTS,
        "routing requires origins/facilities and at most 100 combined points"
    );
    if synthetic {
        ensure!(
            points.synthetic == Some(true),
            "synthetic point declaration missing"
        );
    }
    let mut origin_ids = BTreeSet::new();
    let mut facility_ids = BTreeSet::new();
    let mut coordinates = Vec::new();
    for origin in &points.origins {
        ensure!(
            !origin.origin_id.trim().is_empty() && origin_ids.insert(origin.origin_id.clone()),
            "duplicate or empty origin ID"
        );
        let xy = checked_xy(origin.coordinates)?;
        let sql = format!("ST_Point({},{})", xy[0], xy[1]);
        coordinates.push(transformed_point(ctx, &sql, &points.source_crs)?);
    }
    for facility in &points.facilities {
        ensure!(
            facility_ids.insert((
                facility.facility_id.clone(),
                facility.facility_version.clone()
            )),
            "duplicate facility identity"
        );
        let row = contracts::rows(&ctx.bundle, "facility")
            .iter()
            .find(|r| {
                r["facility_id"] == facility.facility_id
                    && r["facility_version"] == facility.facility_version
            })
            .context("routing requires a validated canonical facility dependency")?;
        let hex = row["geometry"]
            .as_str()
            .context("facility geometry missing")?;
        let sql = format!("ST_GeomFromHEXWKB({})", sql_literal(hex));
        coordinates.push(transformed_point(ctx, &sql, "EPSG:7844")?);
    }

    let profile_parent = profile.path.parent().context("profile directory missing")?;
    let profile_name = profile
        .path
        .file_name()
        .context("profile filename missing")?;
    let mut profile_inputs = BTreeMap::new();
    profile_inputs.insert(Path::new(profile_name).to_path_buf(), profile.path.clone());
    let mut helper_hashes = Vec::new();
    for helper in ctx
        .job
        .assets
        .iter()
        .filter(|a| a.role.starts_with("profile_helper"))
    {
        let relative = helper
            .path
            .strip_prefix(profile_parent)
            .context("profile helpers must be beneath the base profile directory")?;
        ensure!(
            !relative.as_os_str().is_empty()
                && relative
                    .components()
                    .all(|c| matches!(c, std::path::Component::Normal(_))),
            "profile helper path is not a safe relative path"
        );
        ensure!(
            profile_inputs
                .insert(relative.to_path_buf(), helper.path.clone())
                .is_none(),
            "duplicate staged profile path"
        );
        helper_hashes.push(json!({"relative_path":relative,"sha256":helper.receipt["sha256"]}));
    }
    helper_hashes.sort_by_key(|v| v["relative_path"].as_str().unwrap().to_owned());
    let profile_hash = sha256_bytes(&serde_json::to_vec(&json!({
        "base_profile_name":profile_name.to_string_lossy(),"base_profile_sha256":profile.receipt["sha256"],"helper_inputs":helper_hashes,
        "closed_way_ids":closures,"profile_model":model,"wrapper_definition":"exclude_way_ids_before_base_process_way_v1"
    }))?);
    let native_pins = [
        "osrm_extract",
        "osrm_partition",
        "osrm_customize",
        "osrm_node",
    ]
    .iter()
    .map(|name| {
        ctx.runtime
            .tools
            .get(*name)
            .map(|p| json!({"name":name,"sha256":p.sha256,"version":p.version}))
            .with_context(|| format!("native tool pin missing: {name}"))
    })
    .collect::<Result<Vec<_>>>()?;
    let graph_version = format!(
        "osrm_{}",
        sha256_bytes(&serde_json::to_vec(&json!({
            "source_sha256":osm.receipt["sha256"],"profile_hash":profile_hash,
            "algorithm":"MLD","small_component_size":1,"threads":1,"native_pins":native_pins
        }))?)
    );
    let graph_dir = ctx.output.join("native_graph");
    fs::create_dir(&graph_dir)?;
    let graph_dir = fs::canonicalize(graph_dir)?;
    let graph = graph_dir.join("network.osrm");
    let wrapper = graph_dir.join("scenario.lua");
    let profile_dir = graph_dir.join("profile");
    let mut profile_files = Vec::new();
    for (relative, source) in profile_inputs {
        let target = profile_dir.join(&relative);
        fs::create_dir_all(target.parent().unwrap())?;
        fs::copy(&source, &target)?;
        profile_files.push(json!({"path":format!("native_graph/profile/{}",relative.to_string_lossy()),"sha256":sha256_file(&target)?}));
    }
    write_profile_wrapper(&wrapper, &profile_dir.join(profile_name), &closures)?;
    let roads = road_rows(
        ctx,
        &network,
        &closures,
        synthetic,
        &graph_version,
        &profile_hash,
        &source_id,
    )?;
    let stages = [
        (
            "osrm_extract",
            vec![
                osm.path.to_string_lossy().into_owned(),
                "--profile".into(),
                wrapper.to_string_lossy().into_owned(),
                "--output".into(),
                graph.to_string_lossy().into_owned(),
                "--threads".into(),
                "1".into(),
                "--small-component-size".into(),
                "1".into(),
            ],
        ),
        (
            "osrm_partition",
            vec![
                graph.to_string_lossy().into_owned(),
                "--threads".into(),
                "1".into(),
            ],
        ),
        (
            "osrm_customize",
            vec![
                graph.to_string_lossy().into_owned(),
                "--threads".into(),
                "1".into(),
            ],
        ),
    ];
    for (tool, args) in stages {
        let log = run_tool(ctx.tool(tool)?, &args, None)?;
        fs::write(graph_dir.join(format!("{tool}.log")), log)?;
    }
    let MatrixResult {
        routes,
        nearest,
        table,
        reasons,
        status_counts,
    } = matrix_routes(
        ctx,
        &graph,
        &points,
        &coordinates,
        max_snap,
        &MatrixIdentity {
            source_id: &source_id,
            graph_version: &graph_version,
            profile_hash: &profile_hash,
            scenario: &scenario,
            closure_hash: &closure_hash,
        },
    )?;
    let road_count = roads.len();
    let route_count = routes.len();
    ctx.write_table("road_edge", roads)?;
    ctx.write_table("route_time", routes)?;
    let mut graph_files = Vec::new();
    for entry in fs::read_dir(&graph_dir)? {
        let p = entry?.path();
        if p.is_file()
            && p.file_name()
                .unwrap()
                .to_string_lossy()
                .starts_with("network.osrm")
        {
            graph_files.push(json!({"path":format!("native_graph/{}",p.file_name().unwrap().to_string_lossy()),"sha256":sha256_file(&p)?}));
        }
    }
    graph_files.sort_by_key(|v| v["path"].as_str().unwrap().to_owned());
    ensure!(
        !graph_files.is_empty(),
        "native OSRM graph files were not created"
    );
    let evidence = json!({"nearest":nearest,"table":table,"reasons":reasons});
    let evidence_path = ctx.output.join("routing-evidence.json");
    fs::write(&evidence_path, serde_json::to_vec_pretty(&evidence)?)?;
    Ok(json!({
        "engine":"native_osrm","algorithm":"MLD","transport":"native_node_addon_no_sockets",
        "profile_model":model,"graph_version":graph_version,"profile_hash":profile_hash,
        "origin_source":origin_source,
        "source_osm_sha256":osm.receipt["sha256"],"base_profile_sha256":profile.receipt["sha256"],
        "generated_profile_sha256":sha256_file(&wrapper)?,"closure_set_hash":closure_hash,
        "graph_files":graph_files,"profile_files":profile_files,"road_edge_rows":road_count,"route_time_rows":route_count,
        "route_status_counts":status_counts,"restriction_relations_retained":network.restrictions,
        "max_snap_distance_m":max_snap,"small_component_size":1,"fallback_speed_used":false,
        "source_coordinates":"EPSG:4326 longitude/latitude; canonical facilities transformed back from EPSG:7844",
        "export_coordinates":"EPSG:7844 XY via explicit PROJ CRS conversion; WGS84 ensemble is approximate and has no coordinate epoch",
        "length_method":"DuckDB ST_Length_Spheroid with geometry_always_xy=true on source EPSG:4326; ellipsoidal metres",
        "distance_method":"OSRM model distance along the profile-selected path; not necessarily shortest distance or shortest time, and not an observed trip",
        "adapter_limits":{"osm_xml_max_bytes":MAX_XML_BYTES,"combined_query_points":MAX_QUERY_POINTS},
        "evidence":{"path":"routing-evidence.json","sha256":sha256_file(&evidence_path)?},
        "limitations":[
            "Fixed-duration synthetic profile is an acceptance fixture, not a calibrated driving-time model.",
            "For external car profiles, road_edge is a source-tag segment inventory: profile membership and edge durations remain explicitly unqualified; native OSRM still determines route feasibility and costs.",
            "Turn restrictions remain in the unchanged hashed OSM input and native graph, rather than being flattened into independent-edge route sums.",
            "Reachability applies only to the declared graph/profile/scenario; conditional access, current road conditions, dispatch and clinical capacity are not established.",
            "Table output has no path geometry; route_time geometry is intentionally null."
        ]
    }))
}

// Additional shared graph-query boundary; appended to src/route.rs in Track03 P3.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ExistingGraphRequest {
    pub dependency_sha256: String,
    pub graph_version: String,
    pub profile_hash: String,
    pub scenario_id: String,
    pub max_snap_distance_m: f64,
    pub facility_versions: Vec<Value>,
}

fn existing_graph(
    ctx: &Context,
    request: &ExistingGraphRequest,
) -> Result<(std::path::PathBuf, Value, Value)> {
    let dependency = ctx
        .job
        .dependencies
        .iter()
        .find(|d| d.sha256 == request.dependency_sha256)
        .context("existing graph must be an exact declared dependency")?;
    let directory = dependency
        .path
        .parent()
        .context("graph dependency parent missing")?;
    crate::runtime::verify_manifest(&directory.join("manifest.json"))?;
    let manifest = contracts::read_json(&directory.join("manifest.json"))?;
    let diagnostics = &manifest["parameters"]["adapter_diagnostics"];
    ensure!(
        manifest["command"] == "dhe run route --offline"
            && diagnostics["engine"] == "native_osrm"
            && diagnostics["algorithm"] == "MLD"
            && diagnostics["fallback_speed_used"] == false,
        "dependency is not a qualified native OSRM MLD graph"
    );
    ensure!(
        diagnostics["graph_version"] == request.graph_version
            && diagnostics["profile_hash"] == request.profile_hash,
        "existing graph/profile identity mismatch"
    );
    for name in [
        "osrm_extract",
        "osrm_partition",
        "osrm_customize",
        "osrm_node",
    ] {
        let pin = ctx
            .runtime
            .tools
            .get(name)
            .context("native graph runtime pin missing")?;
        let recorded = manifest["environment"]["tools"]
            .as_array()
            .context("graph runtime tool evidence missing")?
            .iter()
            .find(|tool| tool["name"] == name)
            .context("graph runtime tool pin absent")?;
        ensure!(
            recorded["sha256"] == pin.sha256 && recorded["version"] == pin.version,
            "graph runtime pin differs: {name}"
        );
    }
    let receipts = contracts::read_json(&directory.join("input-receipts.json"))?;
    let osm = receipts
        .as_array()
        .context("graph input receipts missing")?
        .iter()
        .find(|r| r["role"] == "osm")
        .context("graph OSM source receipt absent")?
        .clone();
    ensure!(
        osm["sha256"] == diagnostics["source_osm_sha256"],
        "graph and OSM source identity differ"
    );
    Ok((directory.to_path_buf(), manifest, osm))
}

pub(crate) fn existing_way_classes(
    ctx: &Context,
    request: &ExistingGraphRequest,
) -> Result<BTreeMap<String, String>> {
    let (_, _, osm) = existing_graph(ctx, request)?;
    let network = read_network(Path::new(
        osm["asset"].as_str().context("OSM asset path missing")?,
    ))?;
    Ok(network
        .ways
        .into_iter()
        .filter_map(|way| {
            way.tags
                .get("highway")
                .map(|class| (way.id.clone(), class.clone()))
        })
        .collect())
}

/// Query the previously qualified graph in bounded batches. Paths and graph
/// bytes are taken only from an immutable producing receipt, never caller paths.
pub(crate) fn on_existing_graph(
    ctx: &Context,
    request: &ExistingGraphRequest,
    origins: &[Value],
) -> Result<(Vec<Value>, Value)> {
    ensure!(
        ctx.job.parameters["crs_operations"]
            .as_array()
            .is_some_and(|ops| ops.iter().any(|op| op["source_crs"] == "EPSG:7844"
                && op["target_crs"] == "EPSG:4326"
                && op["axis_order"] == "xy")),
        "existing-graph routing requires its actual GDA2020-to-WGS84 XY operation receipt"
    );
    ensure!(
        !origins.is_empty() && origins.len() <= 20_000,
        "existing-graph query requires 1..20000 declared origins"
    );
    ensure!(
        !request.scenario_id.trim().is_empty()
            && request.max_snap_distance_m.is_finite()
            && request.max_snap_distance_m > 0.0,
        "scenario and positive snap limit required"
    );
    let (directory, manifest, osm) = existing_graph(ctx, request)?;
    let graph = directory.join("native_graph/network.osrm");
    let facilities: Vec<Facility> = serde_json::from_value(json!(request.facility_versions))?;
    ensure!(
        !facilities.is_empty() && facilities.len() < MAX_QUERY_POINTS,
        "bounded nonempty facility set required"
    );
    let mut seen = BTreeSet::new();
    let mut spatial = Vec::new();
    for origin in origins {
        let id = origin["origin_id"]
            .as_str()
            .filter(|s| !s.trim().is_empty())
            .context("route origin ID missing")?;
        ensure!(seen.insert(id.to_owned()), "duplicate route origin ID");
        let geometry = origin["geometry"]
            .as_str()
            .context("route origin geometry missing")?;
        ensure!(
            contracts::wkb_geometry_type(geometry)? == "Point",
            "route origin is not a Point"
        );
        spatial.push(json!({"key":id,"geometry":geometry}));
    }
    let mut facility_seen = BTreeSet::new();
    for (i, facility) in facilities.iter().enumerate() {
        ensure!(
            facility_seen.insert((&facility.facility_id, &facility.facility_version)),
            "duplicate route facility identity"
        );
        let row = contracts::rows(&ctx.bundle, "facility")
            .iter()
            .find(|r| {
                r["facility_id"] == facility.facility_id
                    && r["facility_version"] == facility.facility_version
            })
            .context("exact route facility version missing")?;
        spatial.push(json!({"key":format!("__facility_{i}"),"geometry":row["geometry"]}));
    }
    let inputs = ctx.output.join("existing-graph-query-points.json");
    fs::write(&inputs, serde_json::to_vec(&spatial)?)?;
    let transformed = ctx.query(&format!(
        "SELECT key,ST_X(g) AS x,ST_Y(g) AS y FROM (SELECT key,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:4326',always_xy:=true) AS g FROM read_json({},columns={{key:'VARCHAR',geometry:'VARCHAR'}}));",
        sql_literal(&inputs.to_string_lossy())
    ))?;
    let positions = transformed
        .iter()
        .map(|row| {
            Ok((
                row["key"]
                    .as_str()
                    .context("transformed point key missing")?
                    .to_owned(),
                checked_xy([
                    row["x"].as_f64().context("point longitude missing")?,
                    row["y"].as_f64().context("point latitude missing")?,
                ])?,
            ))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let closure_hash: Option<String> = serde_json::from_value(
        manifest["parameters"]["adapter_diagnostics"]["closure_set_hash"].clone(),
    )?;
    let source_id = osm["source_release_id"]
        .as_str()
        .context("OSM source ID missing")?;
    let identity = MatrixIdentity {
        source_id,
        graph_version: &request.graph_version,
        profile_hash: &request.profile_hash,
        scenario: &request.scenario_id,
        closure_hash: &closure_hash,
    };
    let mut routes = Vec::new();
    let mut evidence = Vec::new();
    for (batch, chunk) in origins
        .chunks(MAX_QUERY_POINTS - facilities.len())
        .enumerate()
    {
        let mut coordinates = Vec::new();
        let mut query_origins = Vec::new();
        for origin in chunk {
            let id = origin["origin_id"].as_str().unwrap();
            let xy = *positions
                .get(id)
                .context("transformed route origin missing")?;
            coordinates.push(xy);
            query_origins.push(Origin {
                origin_id: id.into(),
                coordinates: xy,
            });
        }
        for i in 0..facilities.len() {
            coordinates.push(
                *positions
                    .get(&format!("__facility_{i}"))
                    .context("transformed facility point missing")?,
            );
        }
        let points = Points {
            source_crs: "EPSG:4326".into(),
            synthetic: None,
            origins: query_origins,
            facilities: facilities
                .iter()
                .map(|f| Facility {
                    facility_id: f.facility_id.clone(),
                    facility_version: f.facility_version.clone(),
                })
                .collect(),
        };
        let result = matrix_routes(
            ctx,
            &graph,
            &points,
            &coordinates,
            request.max_snap_distance_m,
            &identity,
        )?;
        evidence.push(json!({"batch":batch,"origin_ids":chunk.iter().map(|r| &r["origin_id"]).collect::<Vec<_>>(),
            "nearest":result.nearest,"table":result.table,"reasons":result.reasons,
            "route_status_counts":result.status_counts}));
        routes.extend(result.routes);
    }
    crate::runtime::verify_manifest(&directory.join("manifest.json"))?;
    Ok((
        routes,
        json!({"engine":"native_osrm","algorithm":"MLD",
        "graph_dependency_sha256":request.dependency_sha256,"graph_version":request.graph_version,
        "profile_hash":request.profile_hash,"fallback_speed_used":false,
        "graph_verified_before_and_after":true,"batch_limit_including_facilities":MAX_QUERY_POINTS,
        "origin_count":origins.len(),"batches":evidence}),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn synthetic_source_has_known_topology_and_native_restriction_input() {
        let path =
            Path::new(env!("CARGO_MANIFEST_DIR")).join("fixtures/foundation/routing/network.osm");
        let network = read_network(&path).unwrap();
        assert_eq!(network.nodes.len(), 11);
        assert_eq!(network.ways.len(), 11);
        assert_eq!(network.restrictions, 1);
        assert!(!admitted(
            network.ways.iter().find(|w| w.id == "999").unwrap(),
            true
        ));
        assert_eq!(
            directions(network.ways.iter().find(|w| w.id == "105").unwrap()),
            (true, false)
        );
    }

    #[test]
    fn closure_must_identify_an_existing_way_once() {
        let network = Network {
            ways: vec![Way {
                id: "102".into(),
                ..Way::default()
            }],
            ..Network::default()
        };
        assert!(closure_ids(&json!({"closed_way_ids":["404"]}), &network).is_err());
        assert!(closure_ids(&json!({"closed_way_ids":["102","102"]}), &network).is_err());
        assert_eq!(
            closure_ids(&json!({"closed_way_ids":["102"]}), &network)
                .unwrap()
                .len(),
            1
        );
    }

    #[test]
    fn axes_and_numeric_ids_cannot_be_ambiguous() {
        assert!(checked_xy([-17.0, 145.0]).is_err());
        assert!(checked_xy([f64::INFINITY, -17.0]).is_err());
        assert!(identifier("102; os.execute('x')").is_err());
        assert!(identifier("-1").is_err());
    }

    #[test]
    fn escaped_attribute_values_round_trip_without_unknown_entities() {
        let source = include_str!("../fixtures/foundation/routing/network.osm");
        let changed = source.replacen("Synthetic short west", "A &amp; B", 1);
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("escaped.osm");
        fs::write(&path, &changed).unwrap();
        let network = read_network(&path).unwrap();
        assert_eq!(network.ways[0].tags["name"], "A & B");

        // A malformed entity must not silently change the audited source name.
        fs::write(&path, changed.replace("A &amp; B", "A &unknown; B")).unwrap();
        assert!(read_network(&path).is_err());
    }

    #[test]
    fn many_xml_attributes_keep_duplicate_detection_enabled() {
        let source = include_str!("../fixtures/foundation/routing/network.osm");
        let attributes = (0..2048)
            .map(|i| format!(" a{i}=\"ordinary\""))
            .collect::<String>();
        let expanded = source.replacen(
            "<osm version=\"0.6\"",
            &format!("<osm{attributes} version=\"0.6\""),
            1,
        );
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("network.osm");
        fs::write(&path, &expanded).unwrap();
        assert_eq!(read_network(&path).unwrap().nodes.len(), 11);
        let duplicated =
            expanded.replacen(" version=\"0.6\"", " a0=\"duplicate\" version=\"0.6\"", 1);
        fs::write(&path, duplicated).unwrap();
        let error = match read_network(&path) {
            Ok(_) => panic!("duplicate XML attribute was accepted"),
            Err(error) => format!("{error:#}"),
        };
        assert!(error.contains("duplicated"), "{error}");
    }
}
