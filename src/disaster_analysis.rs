//! Native hazard exposure and explicitly conditional infrastructure loss.
//! No source footprint is an observed outage or a clinical-readiness claim.
use crate::{
    care_access, contracts,
    runtime::{Context, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use chrono::{DateTime, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
};

const ENGINE: &str = "native_duckdb_spatial_with_shared_care";
const REVIEW: &str = "conditional_and_exposure_scenarios_not_empirically_validated";
// Computational equality after the pinned CRS transform, not source accuracy.
const ROUTE_INPUT_TOLERANCE_DEGREES: f64 = 1e-9;
const LIMITS: &str = "Selected native origin support only. Hazard intersection is exposure, not failure. Losses are conditional newly lost baseline mobile/ground access, not all-modality healthcare isolation. No independent carrier failure probabilities, nearest-neighbour engineering links, emergency-call success, response time, staffing, entrance, clinical readiness or real battery runtime is established. Native vulnerability groups can overlap and are not summed as unique people.";

type Truth = Option<bool>;
fn all(values: &[Truth], complete: bool) -> Truth {
    if values.contains(&Some(false)) {
        Some(false)
    } else if complete && !values.is_empty() && values.iter().all(|v| *v == Some(true)) {
        Some(true)
    } else {
        None
    }
}
fn any(values: &[Truth], complete: bool) -> Truth {
    if values.contains(&Some(true)) {
        Some(true)
    } else if complete && !values.is_empty() && values.iter().all(|v| *v == Some(false)) {
        Some(false)
    } else {
        None
    }
}
fn loss(before: Truth, after: Truth) -> Truth {
    all(&[before, after.map(|v| !v)], true)
}
fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v[key]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("required {key}"))
}
fn stamp(v: &str) -> Result<DateTime<Utc>> {
    Ok(DateTime::parse_from_rfc3339(v)?.with_timezone(&Utc))
}
fn known(v: &Value, key: &str, status: &str) -> Option<f64> {
    matches!(v[status].as_str(), Some("observed" | "estimated"))
        .then(|| v[key].as_f64().filter(|n| n.is_finite() && *n >= 0.0))
        .flatten()
}
fn put(row: &mut Map<String, Value>, name: &str, value: Option<f64>, unavailable: &str) {
    row.insert(name.into(), json!(value));
    row.insert(
        format!("{name}_status"),
        json!(if value.is_some() {
            "estimated"
        } else {
            unavailable
        }),
    );
}
fn save(ctx: &Context, name: &str, value: &Value) -> Result<String> {
    let path = ctx.output.join(name);
    fs::write(&path, serde_json::to_vec_pretty(value)?)?;
    Ok(sql_literal(&path.to_string_lossy()))
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
struct AssetRef {
    asset_type: String,
    asset_id: String,
    asset_version: Option<String>,
}
impl AssetRef {
    fn key(&self) -> String {
        serde_json::to_string(self).unwrap()
    }
    fn from_edge(row: &Value, side: &str) -> Option<Self> {
        Some(Self {
            asset_type: row[format!("{side}_asset_type")].as_str()?.into(),
            asset_id: row[format!("{side}_asset_id")].as_str()?.into(),
            asset_version: row[format!("{side}_asset_version")]
                .as_str()
                .map(str::to_owned),
        })
    }
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct HazardRef {
    source_release_id: String,
    hazard_id: String,
    feature_id: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct FacilityRef {
    facility_id: String,
    facility_version: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RouteSelection {
    graph_version: String,
    profile_hash: String,
    scenario_id: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CovariateSelection {
    variable_id: String,
    reference_period: String,
    definition_version: String,
    stratum_id: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    scenario_id: String,
    evidence_mode: String,
    scenario_start: String,
    scenario_end: String,
    temporal_alignment: String,
    hazard_refs: Vec<HazardRef>,
    hazard_time_rule: String,
    origin_ids: Vec<String>,
    origin_run_id: Option<String>,
    population_concept: String,
    reference_period: String,
    population_basis: String,
    origin_method: String,
    service_id: String,
    access_threshold_s: f64,
    required_host_ids: Vec<String>,
    coverage_release_set_id: String,
    coverage_regime: String,
    dependency_version: String,
    dependency_scenario_id: Option<String>,
    assumption_set_id: Option<String>,
    failure_model_id: Option<String>,
    exposure_population_basis: String,
    exposure_assets: Vec<AssetRef>,
    facility_receipt_id: String,
    facility_versions: Vec<FacilityRef>,
    facility_service_type: String,
    required_capability_code: String,
    capability_scenario_date: String,
    opening_hours_policy: String,
    freshness_max_days: Option<u64>,
    baseline_route: RouteSelection,
    disrupted_route: RouteSelection,
    route_change_basis: String,
    max_snap_distance_m: f64,
    vulnerability_covariates: Vec<CovariateSelection>,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct AssetState {
    asset: AssetRef,
    baseline_available: Truth,
    disrupted_available: Truth,
    evidence_state: String,
    assumption_note: String,
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Backup {
    grid_asset: AssetRef,
    backup_asset: AssetRef,
    grid_outage_duration_s: f64,
    backup_duration_lower_s: f64,
    backup_duration_upper_s: f64,
    grid_duration_raw: String,
    backup_duration_raw: String,
    assumption_note: String,
}
impl Backup {
    fn durations(&self) -> (f64, f64) {
        (
            (self.grid_outage_duration_s - self.backup_duration_upper_s).max(0.0),
            (self.grid_outage_duration_s - self.backup_duration_lower_s).max(0.0),
        )
    }
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Assumptions {
    assumption_set_id: String,
    failure_model_id: Option<String>,
    purpose: String,
    #[serde(default)]
    host_service_bindings: Vec<HostServiceBinding>,
    asset_states: Vec<AssetState>,
    failed_common_groups: Vec<String>,
    backup_model: Option<Backup>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct HostServiceBinding {
    host_network_id: String,
    service_asset: Option<AssetRef>,
    evidence_state: String,
    assumption_note: String,
}

// The Context already verified the complete dependency. Deserialize only its
// facility table for the exact declared-receipt binding; skip large road and
// hazard tables without allocating another complete canonical bundle.
#[derive(Deserialize)]
struct FacilityProjection {
    tables: FacilityProjectionTables,
}
#[derive(Deserialize)]
struct FacilityProjectionTables {
    facility: FacilityProjectionRows,
    #[serde(default)]
    care_origin: Option<FacilityProjectionRows>,
}
#[derive(Deserialize)]
struct FacilityProjectionRows {
    rows: Vec<Value>,
}

fn validate_request(ctx: &Context, p: &Parameters) -> Result<Value> {
    ensure!(!p.scenario_id.trim().is_empty(), "scenario_id required");
    ensure!(
        [
            "hazard_exposure_screening",
            "conditional_infrastructure_scenario"
        ]
        .contains(&p.evidence_mode.as_str()),
        "observed outage analysis is not qualified by this bounded adapter"
    );
    ensure!(
        stamp(&p.scenario_start)? < stamp(&p.scenario_end)?,
        "scenario interval must be nonempty"
    );
    ensure!(
        [
            "same_period_evidence",
            "mixed_vintage_declared_scenario",
            "synthetic_same_period"
        ]
        .contains(&p.temporal_alignment.as_str()),
        "invalid temporal alignment"
    );
    ensure!(
        ["selected_historical_footprints", "overlap_window"].contains(&p.hazard_time_rule.as_str()),
        "invalid hazard_time_rule"
    );
    ensure!(
        !p.hazard_refs.is_empty() && p.hazard_refs.len() <= 10_000,
        "bounded selected hazards required"
    );
    ensure!(
        !p.origin_ids.is_empty() && p.origin_ids.len() <= 20_000,
        "bounded selected origins required"
    );
    ensure!(
        p.origin_ids.iter().collect::<BTreeSet<_>>().len() == p.origin_ids.len(),
        "duplicate selected origin"
    );
    ensure!(
        p.evidence_mode == "hazard_exposure_screening" || !p.required_host_ids.is_empty(),
        "conditional scenarios require at least one named host"
    );
    ensure!(
        p.required_host_ids.iter().all(|id| !id.trim().is_empty())
            && p.required_host_ids.iter().collect::<BTreeSet<_>>().len()
                == p.required_host_ids.len(),
        "required host identities must be distinct and nonblank"
    );
    ensure!(
        p.access_threshold_s.is_finite()
            && p.access_threshold_s >= 0.0
            && p.max_snap_distance_m.is_finite()
            && p.max_snap_distance_m > 0.0,
        "invalid access threshold or snap distance"
    );
    ensure!(
        ["source_count", "population_estimate"].contains(&p.population_basis.as_str()),
        "invalid population basis"
    );
    ensure!(
        ["carrier_legacy", "acma_2026", "unknown"].contains(&p.coverage_regime.as_str()),
        "invalid coverage regime"
    );
    ensure!(
        [
            "origin_hazard_intersection",
            "declared_serving_asset_context"
        ]
        .contains(&p.exposure_population_basis.as_str()),
        "invalid exposure population basis"
    );
    ensure!(
        [
            "closures_only_same_static_graph",
            "declared_route_model_change",
            "not_assessed"
        ]
        .contains(&p.route_change_basis.as_str()),
        "invalid route change basis"
    );
    ensure!(
        ["reported_status", "verified_24h"].contains(&p.opening_hours_policy.as_str()),
        "invalid opening-hours policy"
    );
    NaiveDate::parse_from_str(&p.capability_scenario_date, "%Y-%m-%d")?;
    let all_synthetic = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .all(|r| r["access_status"] == "synthetic");
    if p.temporal_alignment == "synthetic_same_period" {
        ensure!(
            all_synthetic,
            "synthetic temporal alignment requires a wholly synthetic source closure"
        );
    }
    if p.evidence_mode == "hazard_exposure_screening" {
        ensure!(
            p.failure_model_id.is_none(),
            "exposure alone cannot assign a failure model"
        );
        ensure!(
            p.route_change_basis == "not_assessed",
            "exposure-only route losses must remain unassessed"
        );
    } else {
        ensure!(
            p.assumption_set_id
                .as_ref()
                .is_some_and(|s| !s.trim().is_empty())
                && p.failure_model_id
                    .as_ref()
                    .is_some_and(|s| !s.trim().is_empty()),
            "conditional scenario requires explicit assumption and failure model IDs"
        );
    }
    ensure!(
        ctx.job
            .assets
            .iter()
            .all(|a| ["protocol", "assumptions"].contains(&a.role.as_str())),
        "unsupported disaster analysis asset role"
    );
    let protocol_asset = ctx.asset("protocol")?;
    let protocol = contracts::read_json(&protocol_asset.path)?;
    let protocol_hash = sha256_file(&protocol_asset.path)?;
    ensure!(
        protocol_asset.receipt["sha256"] == protocol_hash,
        "protocol receipt hash differs"
    );
    let protocol_id = text(&protocol, "protocol_id")?;
    stamp(text(&protocol, "created_at")?)?;
    text(&protocol, "scope")?;
    let mut seen = BTreeSet::new();
    let mut matched = false;
    for scenario in protocol["scenarios"]
        .as_array()
        .context("protocol scenarios required")?
    {
        let id = text(scenario, "scenario_id")?;
        ensure!(seen.insert(id), "duplicate protocol scenario");
        if id == p.scenario_id {
            ensure!(
                scenario["settings"] == ctx.job.parameters,
                "scenario parameters differ from exact frozen protocol"
            );
            matched = true;
        }
    }
    ensure!(matched, "scenario absent from frozen protocol");
    let facility_dependency = ctx
        .job
        .dependencies
        .iter()
        .find(|d| d.sha256 == p.facility_receipt_id)
        .context("facility receipt must be an exact declared dependency SHA")?;
    let facility_bundle: FacilityProjection = serde_json::from_reader(std::io::BufReader::new(
        fs::File::open(&facility_dependency.path)?,
    ))?;
    let mut facility_ids = BTreeSet::new();
    for f in &p.facility_versions {
        ensure!(
            facility_ids.insert((&f.facility_id, &f.facility_version)),
            "duplicate selected facility"
        );
        ensure!(
            facility_bundle
                .tables
                .facility
                .rows
                .as_slice()
                .iter()
                .any(|r| r["facility_id"] == f.facility_id
                    && r["facility_version"] == f.facility_version),
            "selected facility/version absent from exact receipt"
        );
        if p.evidence_mode == "conditional_infrastructure_scenario" && !all_synthetic {
            let facility = facility_bundle
                .tables
                .facility
                .rows
                .as_slice()
                .iter()
                .find(|r| {
                    r["facility_id"] == f.facility_id && r["facility_version"] == f.facility_version
                })
                .unwrap();
            let source = contracts::rows(&ctx.bundle, "source_release")
                .iter()
                .find(|r| r["source_release_id"] == facility["source_release_id"])
                .context("facility source receipt absent")?;
            ensure!(
                source["access_status"] != "synthetic",
                "synthetic capability cannot qualify non-synthetic conditional access"
            );
        }
    }
    ensure!(
        !p.facility_versions.is_empty(),
        "selected facility versions required"
    );
    Ok(
        json!({"protocol_id":protocol_id,"protocol_sha256":protocol_hash,"all_source_receipts_synthetic":all_synthetic}),
    )
}

fn selected_origins(ctx: &Context, p: &Parameters) -> Result<Vec<Value>> {
    let mut result = Vec::new();
    for id in &p.origin_ids {
        let candidates: Vec<_> = contracts::rows(&ctx.bundle, "care_origin")
            .iter()
            .filter(|r| {
                r["origin_id"] == *id
                    && p.origin_run_id
                        .as_ref()
                        .is_none_or(|run| r["run_id"] == *run)
            })
            .collect();
        ensure!(
            candidates.len() == 1,
            "origin identity must resolve exactly once"
        );
        let r = candidates[0];
        ensure!(
            r["population_concept"] == p.population_concept
                && r["reference_period"] == p.reference_period
                && r["population_basis"] == p.population_basis
                && r["origin_method"] == p.origin_method,
            "origin population definition or method differs"
        );
        ensure!(
            r["geometry"].is_string(),
            "selected origin has no qualified geometry"
        );
        result.push(r.clone());
    }
    result.sort_by_key(|r| r["origin_id"].to_string());
    Ok(result)
}
fn selected_dependencies(ctx: &Context, p: &Parameters) -> Result<Vec<Value>> {
    let mut edges: Vec<_> = contracts::rows(&ctx.bundle, "infrastructure_dependency")
        .iter()
        .filter(|r| r["dependency_version"] == p.dependency_version)
        .cloned()
        .collect();
    ensure!(
        edges.len() <= 10_000,
        "bounded dependency graph exceeds10,000 edges"
    );
    for r in &edges {
        ensure!(
            r["downstream_asset_type"] != "care_origin" || r["relation_type"] == "serving",
            "mobile-origin dependency groups must be serving relations; ground access uses qualified directed routes"
        );
        if r["evidence_state"] == "assumed" || r["evidence_state"] == "unknown" {
            ensure!(
                p.dependency_scenario_id
                    .as_ref()
                    .is_some_and(|s| r["scenario_id"] == *s),
                "dependency scenario differs from declared assumption cohort"
            );
            ensure!(
                p.assumption_set_id
                    .as_ref()
                    .is_some_and(|s| r["assumption_set_id"] == *s),
                "dependency assumption set differs"
            );
        }
        if r["evidence_state"] == "known" {
            text(r, "evidence_id")?;
            text(r, "primary_evidence_url")?;
            ensure!(
                r["source_release_id"].is_string(),
                "known dependency requires source receipt"
            );
        }
        if let Some(from) = r["valid_from"].as_str() {
            ensure!(
                stamp(from)? <= stamp(&p.scenario_start)?,
                "dependency validity begins after scenario"
            );
        }
        if let Some(to) = r["valid_to"].as_str() {
            ensure!(
                stamp(to)? >= stamp(&p.scenario_end)?,
                "dependency validity does not contain scenario"
            );
        }
    }
    edges.sort_by_key(|r| r["dependency_edge_id"].to_string());
    Ok(edges)
}

fn validate_host_bindings(p: &Parameters, edges: &[Value], a: &Assumptions) -> Result<()> {
    if p.evidence_mode == "hazard_exposure_screening" {
        return Ok(());
    }
    let mut upstream: BTreeMap<String, Vec<AssetRef>> = BTreeMap::new();
    for edge in edges {
        let downstream =
            AssetRef::from_edge(edge, "downstream").context("typed downstream asset required")?;
        if let Some(asset) = AssetRef::from_edge(edge, "upstream") {
            upstream.entry(downstream.key()).or_default().push(asset);
        }
    }
    let mut pending = p
        .origin_ids
        .iter()
        .map(|id| AssetRef {
            asset_type: "care_origin".into(),
            asset_id: id.clone(),
            asset_version: None,
        })
        .collect::<Vec<_>>();
    let mut visited = BTreeSet::new();
    let mut reachable_services = BTreeSet::new();
    while let Some(asset) = pending.pop() {
        let key = asset.key();
        if !visited.insert(key.clone()) {
            continue;
        }
        if asset.asset_type == "service" {
            reachable_services.insert(key.clone());
        }
        if let Some(parents) = upstream.get(&key) {
            pending.extend(parents.iter().cloned());
        }
    }
    let mut hosts = BTreeSet::new();
    let mut bound_services = BTreeSet::new();
    let mut unknown = false;
    for binding in &a.host_service_bindings {
        ensure!(
            !binding.host_network_id.trim().is_empty()
                && hosts.insert(binding.host_network_id.as_str()),
            "host service bindings must have distinct nonblank host identities"
        );
        ensure!(
            !binding.assumption_note.trim().is_empty(),
            "host service binding requires an explicit assumption or unknown reason"
        );
        if let Some(service) = &binding.service_asset {
            ensure!(
                binding.evidence_state == "assumed"
                    && service.asset_type == "service"
                    && service
                        .asset_version
                        .as_ref()
                        .is_some_and(|version| !version.trim().is_empty()),
                "host binding requires an explicitly assumed versioned service node"
            );
            ensure!(
                reachable_services.contains(&service.key()),
                "host binding service node is outside the selected origin dependency graph"
            );
            bound_services.insert(service.key());
        } else {
            ensure!(
                binding.evidence_state == "unknown",
                "null host service binding must be explicitly unknown"
            );
            unknown = true;
        }
    }
    ensure!(
        hosts
            == p.required_host_ids
                .iter()
                .map(String::as_str)
                .collect::<BTreeSet<_>>(),
        "required hosts differ from explicit host service bindings; missing bindings cannot certify mobile loss"
    );
    ensure!(
        bound_services == reachable_services,
        "host service bindings do not cover every reachable service node"
    );
    ensure!(
        !unknown || a.backup_model.is_none(),
        "uniform backup duration cannot cover an unknown host service binding"
    );
    Ok(())
}

fn assumptions(ctx: &Context, p: &Parameters, edges: &[Value]) -> Result<Option<Assumptions>> {
    let asset = ctx.job.assets.iter().find(|a| a.role == "assumptions");
    let Some(asset) = asset else {
        ensure!(
            p.evidence_mode == "hazard_exposure_screening",
            "conditional scenario requires an admitted assumptions asset"
        );
        return Ok(None);
    };
    let a: Assumptions = serde_json::from_value(contracts::read_json(&asset.path)?)?;
    ensure!(
        p.assumption_set_id.as_ref() == Some(&a.assumption_set_id)
            && a.failure_model_id == p.failure_model_id,
        "assumption/failure IDs differ from scenario"
    );
    ensure!(!a.purpose.trim().is_empty(), "assumption purpose required");
    let mut states = BTreeSet::new();
    for s in &a.asset_states {
        ensure!(states.insert(s.asset.key()), "duplicate asset state");
        ensure!(
            s.evidence_state == "assumed" && !s.assumption_note.trim().is_empty(),
            "leaf availability is an explicit assumption, not observed outage evidence"
        );
        ensure!(
            s.asset.asset_type != "care_origin" || s.disrupted_available.is_none(),
            "direct disrupted origin state is forbidden; typed serving dependencies must determine mobile loss"
        );
    }
    ensure!(
        a.failed_common_groups.iter().collect::<BTreeSet<_>>().len()
            == a.failed_common_groups.len(),
        "duplicate common failure group"
    );
    for group in &a.failed_common_groups {
        ensure!(
            edges.iter().any(|r| r["common_failure_group"] == *group),
            "failed common group absent from admitted topology"
        );
    }
    if p.evidence_mode == "hazard_exposure_screening" {
        ensure!(
            a.failed_common_groups.is_empty()
                && a.backup_model.is_none()
                && a.asset_states
                    .iter()
                    .all(|s| s.disrupted_available.is_none()),
            "exposure-only cannot apply failure or backup assumptions"
        );
    }
    validate_host_bindings(p, edges, &a)?;
    if let Some(b) = &a.backup_model {
        ensure!(
            a.failed_common_groups.is_empty(),
            "one shared backup duration model cannot quantify mixed failure mechanisms"
        );
        ensure!(
            b.grid_asset.asset_type == "grid_supply"
                && b.backup_asset.asset_type == "backup_supply",
            "backup model requires typed grid and backup assets"
        );
        ensure!(
            [
                b.grid_outage_duration_s,
                b.backup_duration_lower_s,
                b.backup_duration_upper_s
            ]
            .iter()
            .all(|v| v.is_finite() && *v >= 0.0)
                && b.backup_duration_lower_s <= b.backup_duration_upper_s,
            "invalid seconds or backup bounds"
        );
        ensure!(
            b.grid_outage_duration_s
                <= (stamp(&p.scenario_end)? - stamp(&p.scenario_start)?).num_milliseconds() as f64
                    / 1000.0,
            "grid duration exceeds scenario window"
        );
        ensure!(
            !b.assumption_note.trim().is_empty()
                && !b.grid_duration_raw.is_empty()
                && !b.backup_duration_raw.is_empty(),
            "backup model must retain raw duration and restoration/load assumptions"
        );
        for s in &a.asset_states {
            if s.asset.asset_type != "care_origin" {
                ensure!(
                    s.baseline_available == s.disrupted_available,
                    "uniform backup person-hours cannot combine separate leaf-state failures"
                );
            }
        }
        for target in [&b.grid_asset, &b.backup_asset] {
            ensure!(
                edges
                    .iter()
                    .any(|r| AssetRef::from_edge(r, "upstream").as_ref() == Some(target)),
                "backup target absent from dependency graph"
            );
            ensure!(
                !edges
                    .iter()
                    .any(|r| { AssetRef::from_edge(r, "downstream").as_ref() == Some(target) }),
                "uniform backup topology requires grid and backup targets to be leaves"
            );
        }
        // The one shared duration formula represents only a paired redundant
        // power supply. A grid target used as a separate required branch can
        // fail for the whole grid interval, not just the post-backup interval.
        let targets = BTreeSet::from([b.grid_asset.key(), b.backup_asset.key()]);
        let mut groups: BTreeMap<(String, String), Vec<&Value>> = BTreeMap::new();
        for edge in edges {
            let downstream = AssetRef::from_edge(edge, "downstream")
                .context("typed downstream asset required")?;
            groups
                .entry((downstream.key(), text(edge, "dependency_group_id")?.into()))
                .or_default()
                .push(edge);
        }
        for rows in groups.values() {
            let members = rows
                .iter()
                .filter_map(|r| AssetRef::from_edge(r, "upstream").map(|a| a.key()))
                .collect::<BTreeSet<_>>();
            if members.is_disjoint(&targets) {
                continue;
            }
            ensure!(
                rows.len() == 2
                    && members == targets
                    && rows.iter().all(|r| {
                        r["group_required"] == true
                            && r["group_rule"] == "any_of"
                            && r["topology_complete"] == true
                            && r["evidence_state"] != "unknown"
                    }),
                "uniform backup topology requires complete required any_of power groups pairing exactly the declared grid and backup leaves"
            );
        }
    }
    Ok(Some(a))
}

struct Graph<'a> {
    groups: BTreeMap<String, BTreeMap<String, Vec<&'a Value>>>,
    states: BTreeMap<String, &'a AssetState>,
    failed: BTreeSet<String>,
    backup: Option<&'a Backup>,
}
impl<'a> Graph<'a> {
    fn new(edges: &'a [Value], a: Option<&'a Assumptions>) -> Result<Self> {
        let mut groups: BTreeMap<String, BTreeMap<String, Vec<&Value>>> = BTreeMap::new();
        for edge in edges {
            let down = AssetRef::from_edge(edge, "downstream")
                .context("typed downstream asset required")?;
            groups
                .entry(down.key())
                .or_default()
                .entry(text(edge, "dependency_group_id")?.into())
                .or_default()
                .push(edge);
        }
        for asset_groups in groups.values() {
            for rows in asset_groups.values() {
                for field in ["group_rule", "group_required", "topology_complete"] {
                    ensure!(
                        rows.iter().all(|r| r[field] == rows[0][field]),
                        "dependency-group rule/completeness differs"
                    );
                }
            }
        }
        let mut graph = Self {
            groups,
            states: BTreeMap::new(),
            failed: BTreeSet::new(),
            backup: a.and_then(|v| v.backup_model.as_ref()),
        };
        if let Some(a) = a {
            for state in &a.asset_states {
                graph.states.insert(state.asset.key(), state);
            }
            for group in &a.failed_common_groups {
                for e in edges.iter().filter(|e| e["common_failure_group"] == *group) {
                    if let Some(up) = AssetRef::from_edge(e, "upstream") {
                        ensure!(
                            up.asset_type != "care_origin",
                            "failure groups cannot directly invent origin losses"
                        );
                        graph.failed.insert(up.key());
                    }
                }
            }
        }
        for key in graph.groups.keys() {
            graph.acyclic(key, &mut BTreeSet::new(), &mut BTreeSet::new(), 0)?;
        }
        Ok(graph)
    }
    fn acyclic(
        &self,
        key: &str,
        active: &mut BTreeSet<String>,
        done: &mut BTreeSet<String>,
        depth: usize,
    ) -> Result<()> {
        ensure!(depth <= 256, "dependency graph exceeds bounded depth");
        if done.contains(key) {
            return Ok(());
        }
        ensure!(
            active.insert(key.into()),
            "dependency graph contains a cycle"
        );
        if let Some(groups) = self.groups.get(key) {
            for rows in groups.values() {
                for row in rows {
                    if let Some(up) = AssetRef::from_edge(row, "upstream") {
                        self.acyclic(&up.key(), active, done, depth + 1)?;
                    }
                }
            }
        }
        active.remove(key);
        done.insert(key.into());
        Ok(())
    }
    fn evaluate(
        &self,
        asset: &AssetRef,
        disrupted: bool,
        history: &mut Vec<Value>,
        cache: &mut BTreeMap<(String, bool), Truth>,
    ) -> Result<Truth> {
        let key = asset.key();
        if let Some(value) = cache.get(&(key.clone(), disrupted)) {
            return Ok(*value);
        }
        let mut direct_declared = self.states.contains_key(&key);
        let mut direct = self.states.get(&key).and_then(|s| {
            if disrupted {
                s.disrupted_available
            } else {
                s.baseline_available
            }
        });
        // An origin may have explicit baseline support without a known serving
        // link. Its disrupted state must still follow that link, never a direct
        // person-level failure assumption that bypasses missing topology.
        if disrupted && asset.asset_type == "care_origin" {
            direct = None;
            direct_declared = false;
        }
        if disrupted && self.failed.contains(&key) {
            direct = Some(false);
            direct_declared = true;
        }
        if disrupted && let Some(b) = self.backup {
            if *asset == b.grid_asset {
                direct = Some(b.grid_outage_duration_s == 0.0);
                direct_declared = true;
            }
            if *asset == b.backup_asset {
                direct_declared = true;
                let (l, u) = b.durations();
                direct = if u == 0.0 {
                    Some(true)
                } else if l > 0.0 {
                    Some(false)
                } else {
                    None
                };
            }
        }
        let mut required = Vec::new();
        let mut group_history = Vec::new();
        if let Some(groups) = self.groups.get(&key) {
            for (id, rows) in groups {
                let members = rows
                    .iter()
                    .map(|row| {
                        if row["evidence_state"] == "unknown" {
                            return Ok(None);
                        }
                        if let Some(up) = AssetRef::from_edge(row, "upstream") {
                            self.evaluate(&up, disrupted, history, cache)
                        } else {
                            Ok(None)
                        }
                    })
                    .collect::<Result<Vec<_>>>()?;
                let complete = rows[0]["topology_complete"] == true;
                let value = if rows[0]["group_rule"] == "all_of" {
                    all(&members, complete)
                } else {
                    any(&members, complete)
                };
                group_history.push(json!({"group_id":id,"rule":rows[0]["group_rule"],"required":rows[0]["group_required"],"topology_complete":rows[0]["topology_complete"],"members":members,"value":value}));
                if rows[0]["group_required"] == true {
                    required.push(value);
                }
            }
        }
        let dependency = all(&required, true);
        let value = if required.is_empty() {
            direct
        } else if !disrupted && asset.asset_type == "care_origin" && direct.is_some() {
            ensure!(
                dependency.is_none() || dependency == direct,
                "declared baseline origin availability contradicts complete dependency evidence"
            );
            direct
        } else if direct_declared {
            all(&[direct, dependency], true)
        } else {
            dependency
        };
        history.push(json!({"asset":asset,"phase":if disrupted{"disrupted"}else{"baseline"},"direct_assumption":direct,"groups":group_history,"availability":value}));
        cache.insert((key, disrupted), value);
        Ok(value)
    }
    fn exposure(
        &self,
        asset: &AssetRef,
        states: &BTreeMap<String, Truth>,
        active: &mut BTreeSet<String>,
        cache: &mut BTreeMap<String, Truth>,
    ) -> Result<Truth> {
        let key = asset.key();
        if let Some(value) = cache.get(&key) {
            return Ok(*value);
        }
        ensure!(active.insert(key.clone()), "dependency exposure cycle");
        let mut values = Vec::new();
        let mut complete = true;
        if asset.asset_type != "care_origin"
            && let Some(value) = states.get(&key)
        {
            values.push(*value);
        }
        if let Some(groups) = self.groups.get(&key) {
            for rows in groups.values() {
                if rows[0]["topology_complete"] != true {
                    complete = false;
                }
                for edge in rows {
                    if edge["evidence_state"] == "unknown" {
                        values.push(None);
                    } else if let Some(up) = AssetRef::from_edge(edge, "upstream") {
                        values.push(self.exposure(&up, states, active, cache)?);
                    } else {
                        values.push(None);
                    }
                }
            }
        }
        active.remove(&key);
        let value = any(&values, complete);
        cache.insert(key, value);
        Ok(value)
    }
}

fn canonical_object(ctx: &Context, asset: &AssetRef) -> Result<Option<Value>> {
    let (table, id_field, version_field) = match asset.asset_type.as_str() {
        "care_origin" => ("care_origin", "origin_id", None),
        "radio_site" => ("radio_site", "site_id", None),
        "facility" => ("facility", "facility_id", Some("facility_version")),
        "road_edge" => ("road_edge", "edge_id", Some("graph_version")),
        _ => return Ok(None),
    };
    if version_field.is_some() {
        ensure!(
            asset.asset_version.is_some(),
            "versioned exposure asset requires an exact version"
        );
    }
    let found: Vec<_> = contracts::rows(&ctx.bundle, table)
        .iter()
        .filter(|r| {
            r[id_field] == asset.asset_id
                && version_field.is_none_or(|field| {
                    asset.asset_version.as_ref().is_some_and(|v| r[field] == *v)
                })
        })
        .collect();
    ensure!(found.len() == 1, "exposure asset must resolve exactly once");
    Ok(Some(found[0].clone()))
}

fn exposure(
    ctx: &Context,
    p: &Parameters,
    origins: &[Value],
) -> Result<(BTreeMap<String, Truth>, Value)> {
    let mut hazards = Vec::new();
    let mut selected = BTreeSet::new();
    for h in &p.hazard_refs {
        let key = json!([h.source_release_id, h.hazard_id, h.feature_id]).to_string();
        ensure!(selected.insert(key.clone()), "duplicate hazard reference");
        let r = contracts::rows(&ctx.bundle, "hazard_extent")
            .iter()
            .find(|r| {
                r["source_release_id"] == h.source_release_id
                    && r["hazard_id"] == h.hazard_id
                    && r["feature_id"] == h.feature_id
            })
            .context("selected hazard feature is absent")?;
        ensure!(
            r["geometry"].is_string() && r["geometry_status"] == "valid",
            "bounded analysis requires admitted vector hazard geometry; raster expansion is not implemented"
        );
        let temporal = if p.hazard_time_rule == "selected_historical_footprints" {
            Some(true)
        } else if r["temporal_status"] == "valid_interval" {
            let a = stamp(text(r, "observed_start")?)?;
            let b = stamp(text(r, "observed_end")?)?;
            Some(if a == b {
                a >= stamp(&p.scenario_start)? && a < stamp(&p.scenario_end)?
            } else {
                a < stamp(&p.scenario_end)? && b > stamp(&p.scenario_start)?
            })
        } else {
            None
        };
        let state = if temporal == Some(false) {
            Some(false)
        } else if temporal.is_none()
            || ["invalid", "unknown", "no_data"]
                .contains(&r["quality_status"].as_str().unwrap_or("unknown"))
        {
            None
        } else {
            match r["observation_state"].as_str() {
                Some("positive_extent" | "wet") => Some(true),
                Some("dry") => Some(false),
                _ => None,
            }
        };
        hazards.push(json!({"hazard_key":key,"geometry":r["geometry"],"exposure_state":state,"time_selected":temporal,"source_release_id":r["source_release_id"],"hazard_id":r["hazard_id"],"feature_id":r["feature_id"],"hazard_type":r["hazard_type"],"evidence_kind":r["evidence_kind"],"observation_state":r["observation_state"],"quality_status":r["quality_status"],"fire_type":r["fire_type"],"identity_kind":r["identity_kind"],"source_event_id":r["source_event_id"],"observed_start":r["observed_start"],"observed_end":r["observed_end"],"date_precision":r["date_precision"],"footprint_meaning":r["footprint_meaning"]}));
    }
    hazards.sort_by_key(|r| r["hazard_key"].to_string());
    let mut objects = BTreeMap::new();
    for origin in origins {
        let asset = AssetRef {
            asset_type: "care_origin".into(),
            asset_id: text(origin, "origin_id")?.into(),
            asset_version: None,
        };
        objects.insert(
            asset.key(),
            json!({"object_key":asset.key(),"asset":asset,"geometry":origin["geometry"]}),
        );
    }
    for asset in &p.exposure_assets {
        ensure!(
            !objects.contains_key(&asset.key()),
            "duplicate selected exposure object"
        );
        let row=canonical_object(ctx,asset)?.context("exposure geometry must come from a canonical origin/site/road/facility, not a guessed engineering location")?;
        objects.insert(
            asset.key(),
            json!({"object_key":asset.key(),"asset":asset,"geometry":row["geometry"]}),
        );
    }
    ensure!(
        objects.len().saturating_mul(hazards.len()) <= 2_000_000,
        "bounded exposure cross-product exceeds2million"
    );
    let object_rows = objects
        .values()
        .filter(|r| r["geometry"].is_string())
        .map(|r| json!({"object_key":r["object_key"],"geometry":r["geometry"]}))
        .collect::<Vec<_>>();
    let hazard_rows = hazards
        .iter()
        .map(|r| json!({"hazard_key":r["hazard_key"],"geometry":r["geometry"]}))
        .collect::<Vec<_>>();
    let op = save(
        ctx,
        "disaster-native-object-inputs.json",
        &json!(object_rows),
    )?;
    let hp = save(
        ctx,
        "disaster-native-hazard-inputs.json",
        &json!(hazard_rows),
    )?;
    let intersections = if object_rows.is_empty() {
        Vec::new()
    } else {
        ctx.query(&format!("WITH objects AS (SELECT object_key,ST_GeomFromHEXWKB(geometry) g FROM read_json({op},columns={{object_key:'VARCHAR',geometry:'VARCHAR'}})), hazards AS (SELECT hazard_key,ST_GeomFromHEXWKB(geometry) g FROM read_json({hp},columns={{hazard_key:'VARCHAR',geometry:'VARCHAR'}})) SELECT o.object_key,h.hazard_key,ST_Intersects(o.g,h.g) AS intersects FROM objects o JOIN hazards h ON ST_Intersects(o.g,h.g) ORDER BY o.object_key,h.hazard_key;"))?
    };
    let mut states = BTreeMap::new();
    let mut evidence = Vec::new();
    for (key, object) in &objects {
        let matches: Vec<_> = intersections
            .iter()
            .filter(|r| r["object_key"] == *key)
            .collect();
        let values = matches
            .iter()
            .map(|hit| {
                hazards
                    .iter()
                    .find(|h| h["hazard_key"] == hit["hazard_key"])
                    .unwrap()["exposure_state"]
                    .as_bool()
            })
            .collect::<Vec<_>>();
        let state = if object["geometry"].is_null() {
            None
        } else if values.is_empty() {
            Some(false)
        } else {
            any(&values, true)
        };
        states.insert(key.clone(), state);
        evidence.push(json!({"object_key":key,"asset":object["asset"],"exposure_state":state,"intersecting_feature_count":matches.len(),"geometry_available":object["geometry"].is_string()}));
    }
    for h in &mut hazards {
        h.as_object_mut().unwrap().remove("geometry");
    }
    Ok((
        states,
        json!({"method":"DuckDB Spatial ST_Intersects on canonical EPSG:7844 XY geometry; no coordinate transformation or distance approximation","hazard_time_rule":p.hazard_time_rule,"selected_hazards":hazards,"intersections":intersections,"objects":evidence,"no_intersection_meaning":"No intersection with selected admitted footprints only; not absence of all hazard or proof of safety.","hazard_failure_inferred":false}),
    ))
}

#[derive(Clone)]
struct RouteResult {
    eligible: Truth,
    duration: Option<f64>,
    status: String,
    candidates: Vec<Value>,
}
fn route_for_origin(
    ctx: &Context,
    p: &Parameters,
    origin: &Value,
    disrupted: bool,
    graph: &Graph<'_>,
    history: &mut Vec<Value>,
    cache: &mut BTreeMap<(String, bool), Truth>,
) -> Result<RouteResult> {
    let route = if disrupted {
        &p.disrupted_route
    } else {
        &p.baseline_route
    };
    let mut candidates = Vec::new();
    let mut eligibility = Vec::new();
    let mut durations = Vec::new();
    let mut has_unknown = false;
    let mut reachable = false;
    let as_of = NaiveDate::parse_from_str(&p.capability_scenario_date, "%Y-%m-%d")?;
    for f in &p.facility_versions {
        let facility = contracts::rows(&ctx.bundle, "facility")
            .iter()
            .find(|r| {
                r["facility_id"] == f.facility_id && r["facility_version"] == f.facility_version
            })
            .context("facility/version missing")?;
        let exclusion = care_access::facility_exclusion_for_policy(
            facility,
            &p.facility_service_type,
            as_of,
            &p.opening_hours_policy,
            p.freshness_max_days,
        )?;
        let mut accepted = match exclusion {
            Some(
                "closed"
                | "service_type_mismatch"
                | "validity_not_started"
                | "validity_expired"
                | "not_24_hour",
            ) => Some(false),
            Some(_) => None,
            None => Some(true),
        };
        let capability = if matches!(
            facility["capability_status"].as_str(),
            Some("observed" | "estimated")
        ) {
            Some(facility["capability_code"] == p.required_capability_code)
        } else {
            None
        };
        accepted = all(&[accepted, capability], true);
        let asset = AssetRef {
            asset_type: "facility".into(),
            asset_id: f.facility_id.clone(),
            asset_version: Some(f.facility_version.clone()),
        };
        if graph.groups.contains_key(&asset.key())
            || graph.states.contains_key(&asset.key())
            || graph.failed.contains(&asset.key())
        {
            accepted = all(
                &[accepted, graph.evaluate(&asset, disrupted, history, cache)?],
                true,
            );
        }
        let rows = contracts::rows(&ctx.bundle, "route_time")
            .iter()
            .filter(|r| {
                r["origin_id"] == origin["origin_id"]
                    && r["facility_id"] == f.facility_id
                    && r["facility_version"] == f.facility_version
                    && r["graph_version"] == route.graph_version
                    && r["profile_hash"] == route.profile_hash
                    && r["scenario_id"] == route.scenario_id
            })
            .collect::<Vec<_>>();
        ensure!(rows.len() <= 1, "duplicate exact candidate route");
        let (status, duration, reason) =
            care_access::route_outcome(rows.first().copied(), p.max_snap_distance_m);
        let route_eligible = match status.as_str() {
            "finite" => duration.map(|v| v <= p.access_threshold_s),
            "unreachable" => Some(false),
            _ => None,
        };
        let value = all(&[accepted, route_eligible], true);
        eligibility.push(value);
        if accepted == Some(true) && status == "finite" {
            reachable = true;
            durations.push(duration.context("finite route duration missing")?);
        } else if accepted.is_none() || (accepted == Some(true) && status == "unknown") {
            has_unknown = true;
        }
        candidates.push(json!({"facility_id":f.facility_id,"facility_version":f.facility_version,"facility_eligible":accepted,"facility_exclusion":exclusion,"capability_confirmed":capability,"route_status":status,"duration_s":duration,"route_reason":reason,"within_threshold_eligible":value,"route_run_id":rows.first().map(|r|r["run_id"].clone())}));
    }
    Ok(RouteResult {
        eligible: any(&eligibility, true),
        duration: if has_unknown {
            None
        } else {
            durations.into_iter().reduce(f64::min)
        },
        status: if has_unknown {
            "unknown"
        } else if reachable {
            "reachable"
        } else {
            "unreachable"
        }
        .into(),
        candidates,
    })
}

fn producing_artifact(directory: &Path, run: &Value, name: &str) -> Result<Value> {
    let record = run["parameters"]["artifact_files"]
        .as_array()
        .context("native producing artifact inventory missing")?
        .iter()
        .find(|record| record["path"] == name)
        .with_context(|| format!("native producing artifact absent: {name}"))?;
    let path = directory.join(name);
    ensure!(
        sha256_file(&path)? == record["sha256"],
        "native producing artifact hash differs: {name}"
    );
    contracts::read_json(&path)
}

fn native_route_input_binding(
    ctx: &Context,
    p: &Parameters,
    run: &Value,
    route_rows: &[&Value],
) -> Result<Value> {
    let mut direct: Option<(PathBuf, &Path)> = None;
    for dependency in &ctx.job.dependencies {
        let directory = dependency
            .path
            .parent()
            .context("route dependency directory absent")?;
        let manifest_path = directory.join("manifest.json");
        if !manifest_path.is_file() {
            continue;
        }
        let candidate = contracts::read_json(&manifest_path)?;
        if candidate["run_id"] == run["run_id"] {
            ensure!(candidate == *run, "native route producer manifest differs");
            ensure!(direct.is_none(), "duplicate direct native route producer");
            direct = Some((directory.to_path_buf(), dependency.path.as_path()));
        }
    }
    let (directory, bundle_path) = direct
        .context("native route input binding requires its direct verified producing dependency")?;
    let job: crate::runtime::Job =
        serde_json::from_value(producing_artifact(&directory, run, "job.original.json")?)?;
    ensure!(
        job.operation == "route",
        "native route original job differs"
    );
    let producer_support: FacilityProjection =
        serde_json::from_reader(std::io::BufReader::new(fs::File::open(bundle_path)?))?;
    let relevant = route_rows
        .iter()
        .copied()
        .filter(|row| {
            row["run_id"] == run["run_id"]
                && p.origin_ids.iter().any(|id| row["origin_id"] == *id)
                && p.facility_versions.iter().any(|f| {
                    row["facility_id"] == f.facility_id
                        && row["facility_version"] == f.facility_version
                })
        })
        .collect::<Vec<_>>();
    let origin_ids = relevant
        .iter()
        .map(|row| text(row, "origin_id"))
        .collect::<Result<BTreeSet<_>>>()?;
    let facility_ids = relevant
        .iter()
        .map(|row| Ok((text(row, "facility_id")?, text(row, "facility_version")?)))
        .collect::<Result<BTreeSet<_>>>()?;
    let points_assets = job
        .assets
        .iter()
        .filter(|a| a.role == "points")
        .collect::<Vec<_>>();
    let origin_source = text(&run["parameters"]["adapter_diagnostics"], "origin_source")?;
    let (declared_facilities, coordinate_basis) = if origin_source == "qualified_points_asset" {
        ensure!(
            points_assets.len() == 1,
            "native route points asset is absent or ambiguous"
        );
        let asset = points_assets[0];
        let hash = sha256_file(&asset.path)?;
        ensure!(
            hash == asset.receipt["sha256"],
            "native route points bytes differ"
        );
        ensure!(
            run["inputs"]
                .as_array()
                .context("native route inputs missing")?
                .iter()
                .any(|input| {
                    input["source_release_id"] == asset.receipt["source_release_id"]
                        && input["sha256"] == hash
                        && input["path"].as_str() == asset.path.to_str()
                }),
            "native route points asset is outside the exact producing input closure"
        );
        let points = contracts::read_json(&asset.path)?;
        let crs = text(&points, "source_crs")?;
        ensure!(
            ["EPSG:4326", "EPSG:7844"].contains(&crs) && asset.receipt["source_crs"] == crs,
            "native route points CRS differs from its admitted receipt"
        );
        let source_origins = points["origins"]
            .as_array()
            .context("native point origins absent")?;
        let mut comparisons = Vec::new();
        for id in &origin_ids {
            let candidates = source_origins
                .iter()
                .filter(|row| row["origin_id"].as_str() == Some(*id))
                .collect::<Vec<_>>();
            ensure!(
                candidates.len() == 1,
                "native route origin input absent or ambiguous"
            );
            let coordinates = candidates[0]["coordinates"]
                .as_array()
                .context("native route coordinates absent")?;
            ensure!(
                coordinates.len() == 2,
                "native route coordinates are not XY"
            );
            let x = coordinates[0]
                .as_f64()
                .filter(|v| v.is_finite())
                .context("native route x is not finite")?;
            let y = coordinates[1]
                .as_f64()
                .filter(|v| v.is_finite())
                .context("native route y is not finite")?;
            let canonical = contracts::rows(&ctx.bundle, "care_origin")
                .iter()
                .find(|row| row["origin_id"].as_str() == Some(*id))
                .context("selected canonical route origin absent")?;
            comparisons.push(
                json!({"origin_id":id,"x":x,"y":y,"canonical_geometry":canonical["geometry"]}),
            );
        }
        if !comparisons.is_empty() {
            let name = format!(
                "disaster-native-route-origin-binding-{}.json",
                sha256_bytes(text(run, "run_id")?.as_bytes())
            );
            let path = save(ctx, &name, &json!(comparisons))?;
            let checked = ctx.query(&format!(
                "WITH inputs AS (SELECT origin_id,x,y,ST_GeomFromHEXWKB(canonical_geometry) g FROM read_json({path},columns={{origin_id:'VARCHAR',x:'DOUBLE',y:'DOUBLE',canonical_geometry:'VARCHAR'}})), expected AS (SELECT origin_id,x,y,ST_Transform(g,'EPSG:7844',{},always_xy:=true) g FROM inputs) SELECT origin_id,abs(x-ST_X(g)) AS dx,abs(y-ST_Y(g)) AS dy FROM expected ORDER BY origin_id;",
                sql_literal(crs)
            ))?;
            ensure!(
                checked.len() == origin_ids.len(),
                "native route origin binding lost rows"
            );
            for row in checked {
                ensure!(
                    ["dx", "dy"].iter().all(|field| row[*field]
                        .as_f64()
                        .is_some_and(|v| v.is_finite() && v <= ROUTE_INPUT_TOLERANCE_DEGREES)),
                    "native route origin coordinates differ from selected canonical care_origin after declared CRS transform: {}",
                    row["origin_id"]
                );
            }
        }
        (
            points["facilities"].clone(),
            format!(
                "canonical EPSG:7844 transformed natively to declared {crs}; numerical XY tolerance {ROUTE_INPUT_TOLERANCE_DEGREES} degrees, not positional accuracy"
            ),
        )
    } else {
        ensure!(
            origin_source == "canonical_care_origin_dependency" && points_assets.is_empty(),
            "unqualified native route origin source"
        );
        let inputs = producing_artifact(&directory, run, "routing-origin-inputs.json")?;
        let inputs = inputs
            .as_array()
            .context("native canonical origin inputs missing")?;
        let producer_origins = producer_support
            .tables
            .care_origin
            .as_ref()
            .context("native producer lacks canonical care-origin support")?;
        for id in &origin_ids {
            let canonical = contracts::rows(&ctx.bundle, "care_origin")
                .iter()
                .find(|row| row["origin_id"].as_str() == Some(*id))
                .context("selected canonical origin absent")?;
            ensure!(
                producer_origins
                    .rows
                    .iter()
                    .any(|row| row["origin_id"].as_str() == Some(*id)
                        && row["geometry"] == canonical["geometry"])
                    && inputs
                        .iter()
                        .any(|row| row["origin_id"].as_str() == Some(*id)
                            && row["geometry"] == canonical["geometry"])
                    && job.parameters["care_origin_ids"]
                        .as_array()
                        .is_some_and(|ids| ids.iter().any(|value| value.as_str() == Some(*id))),
                "native producer canonical origin geometry or original selection differs"
            );
        }
        (job.parameters["facility_versions"].clone(), "exact canonical EPSG:7844 origin geometry in producer bundle, hashed native query artifact and original selection".into())
    };
    let declared_facilities = declared_facilities
        .as_array()
        .context("native facility input selection absent")?;
    for (id, version) in &facility_ids {
        let canonical = contracts::rows(&ctx.bundle, "facility")
            .iter()
            .find(|row| row["facility_id"] == *id && row["facility_version"] == *version)
            .context("selected canonical destination absent")?;
        ensure!(
            declared_facilities
                .iter()
                .any(|row| row["facility_id"] == *id && row["facility_version"] == *version)
                && producer_support
                    .tables
                    .facility
                    .rows
                    .iter()
                    .any(|row| row["facility_id"] == *id
                        && row["facility_version"] == *version
                        && row["geometry"] == canonical["geometry"]),
            "native route destination facility version or canonical geometry differs"
        );
    }
    Ok(
        json!({"origin_source":origin_source,"origin_count":origin_ids.len(),"facility_version_count":facility_ids.len(),"origin_coordinate_binding":coordinate_basis,"destination_binding":"exact admitted facility ID/version/geometry in producing canonical bundle and original native query selection"}),
    )
}

fn route_provenance(ctx: &Context, p: &Parameters, all_synthetic: bool) -> Result<Value> {
    if p.evidence_mode == "hazard_exposure_screening" {
        return Ok(
            json!({"status":"not_assessed","reason":"Exposure-only does not certify service loss or capability."}),
        );
    }
    let mut receipts = Vec::new();
    for selection in [&p.baseline_route, &p.disrupted_route] {
        let rows = contracts::rows(&ctx.bundle, "route_time")
            .iter()
            .filter(|r| {
                r["graph_version"] == selection.graph_version
                    && r["profile_hash"] == selection.profile_hash
                    && r["scenario_id"] == selection.scenario_id
            })
            .collect::<Vec<_>>();
        let ids = rows
            .iter()
            .filter_map(|r| r["run_id"].as_str())
            .collect::<BTreeSet<_>>();
        let mut native = Vec::new();
        for id in ids {
            let run = contracts::rows(&ctx.bundle, "run_manifest")
                .iter()
                .find(|r| r["run_id"] == id)
                .context("route producing run missing")?;
            let d = &run["parameters"]["adapter_diagnostics"];
            if run["command"] == "dhe run route --offline"
                && d["engine"] == "native_osrm"
                && d["fallback_speed_used"] == false
            {
                ensure!(
                    d["graph_version"] == selection.graph_version
                        && d["profile_hash"] == selection.profile_hash
                        && run["parameters"]["scenario_id"] == selection.scenario_id,
                    "selected route identity differs from its native producing run"
                );
                let input_binding = native_route_input_binding(ctx, p, run, &rows)?;
                let mut profile_files = BTreeMap::new();
                for file in d["profile_files"]
                    .as_array()
                    .context("native route profile file receipt missing")?
                {
                    let path = text(file, "path")?
                        .strip_prefix("native_graph/profile/")
                        .context("native profile receipt has no relative profile identity")?;
                    ensure!(
                        !path.is_empty()
                            && std::path::Path::new(path)
                                .components()
                                .all(|c| matches!(c, std::path::Component::Normal(_))),
                        "native profile receipt path is not a safe relative identity"
                    );
                    ensure!(
                        profile_files
                            .insert(path.to_owned(), text(file, "sha256")?.to_owned())
                            .is_none(),
                        "duplicate native profile file identity"
                    );
                }
                ensure!(
                    !profile_files.is_empty(),
                    "native profile file receipt empty"
                );
                let tools = run["environment"]["tools"]
                    .as_array()
                    .context("native route tool pin receipt missing")?;
                let mut native_pins = BTreeMap::new();
                for name in [
                    "node",
                    "osrm_bridge",
                    "osrm_extract",
                    "osrm_partition",
                    "osrm_customize",
                    "osrm_node",
                ] {
                    let matches = tools
                        .iter()
                        .filter(|t| t["name"] == name)
                        .collect::<Vec<_>>();
                    ensure!(
                        matches.len() == 1,
                        "native route tool pin absent or ambiguous: {name}"
                    );
                    let pin = matches[0];
                    native_pins.insert(
                        name,
                        json!({"sha256":text(pin,"sha256")?,"version":text(pin,"version")?}),
                    );
                }
                native.push(json!({"run_id":id,"source_osm_sha256":d["source_osm_sha256"],"base_profile_sha256":d["base_profile_sha256"],"profile_model":d["profile_model"],"algorithm":d["algorithm"],"profile_files":profile_files,"native_pins":native_pins,"closed_way_ids":run["parameters"]["closed_way_ids"],"selection":selection,"input_binding":input_binding}));
            } else {
                ensure!(
                    all_synthetic,
                    "non-synthetic conditional routes require qualified native OSRM producing runs"
                );
            }
        }
        ensure!(
            all_synthetic || (!rows.is_empty() && native.len() == 1),
            "non-synthetic route selection must resolve one native producer"
        );
        receipts.push(json!({"selection":selection,"native":native,"authored_synthetic_routes_permitted":all_synthetic}));
    }
    if p.route_change_basis == "closures_only_same_static_graph" {
        let a = receipts[0]["native"].as_array().unwrap();
        let b = receipts[1]["native"].as_array().unwrap();
        if a.len() == 1 && b.len() == 1 {
            for field in [
                "source_osm_sha256",
                "base_profile_sha256",
                "profile_model",
                "algorithm",
                "profile_files",
                "native_pins",
            ] {
                ensure!(
                    a[0][field] == b[0][field],
                    "closure comparison changes native source/profile/helper/tool identity: {field}"
                );
            }
            let old = a[0]["closed_way_ids"]
                .as_array()
                .context("baseline closure receipt missing")?;
            let new = b[0]["closed_way_ids"]
                .as_array()
                .context("disrupted closure receipt missing")?;
            ensure!(
                old.iter().all(|id| new.contains(id)),
                "closure-only scenario removes a baseline closure"
            );
        } else {
            ensure!(
                all_synthetic,
                "static graph comparison requires native closure receipts"
            );
        }
    }
    Ok(
        json!({"status":"qualified_selected_routes","selections":receipts,"static_shortest_path_check":"Finite comparable routes cannot improve after closures; baseline-unreachable cannot become reachable."}),
    )
}

fn area_key(row: &Value) -> Value {
    json!([row["area_type"], row["area_code"], row["geography_version"]])
}
fn vulnerability(
    ctx: &Context,
    p: &Parameters,
    area: &Value,
    total: Option<f64>,
) -> Result<(Option<(f64, f64)>, Value)> {
    if p.vulnerability_covariates.is_empty() {
        return Ok((None, json!({"status":"not_requested","rows":[]})));
    }
    let Some(total) = total else {
        return Ok((
            None,
            json!({"status":"unavailable","reason":"selected population incomplete","rows":[]}),
        ));
    };
    let mut rows = Vec::new();
    let mut marginals = Vec::new();
    let mut reasons = Vec::new();
    let mut seen = BTreeSet::new();
    for selector in &p.vulnerability_covariates {
        ensure!(
            seen.insert(serde_json::to_string(selector)?),
            "duplicate vulnerability selector"
        );
        let selected: Vec<_> = contracts::rows(&ctx.bundle, "covariate")
            .iter()
            .filter(|r| {
                area_key(r) == area_key(area)
                    && r["variable_id"] == selector.variable_id
                    && r["reference_period"] == selector.reference_period
                    && r["definition_version"] == selector.definition_version
                    && r["stratum_id"] == selector.stratum_id
            })
            .collect();
        if selected.len() != 1 {
            reasons.push("missing or ambiguous exact native covariate");
            continue;
        }
        let r = selected[0];
        rows.push(r.clone());
        let value = known(r, "value", "value_status");
        let numerator = known(r, "numerator", "numerator_status");
        let denominator = known(r, "denominator", "denominator_status");
        if r["unit"] != "persons"
            || selector.reference_period != p.reference_period
            || denominator.is_none_or(|v| (v - total).abs() > 1e-8)
            || value.is_none()
            || numerator.is_none()
            || value
                .zip(numerator)
                .is_none_or(|(v, n)| (v - n).abs() > 1e-8)
        {
            reasons
                .push("native person count, matching value/numerator/denominator/period required");
            continue;
        }
        let n = numerator.unwrap();
        ensure!(
            n <= total,
            "vulnerability marginal exceeds selected population"
        );
        marginals.push(n);
    }
    let bounds = if reasons.is_empty() && !marginals.is_empty() {
        Some((
            marginals.iter().copied().reduce(f64::max).unwrap(),
            marginals.iter().sum::<f64>().min(total),
        ))
    } else {
        None
    };
    Ok((
        bounds,
        json!({"status":if bounds.is_some(){"native_marginal_union_bounds"}else{"unavailable"},"selectors":p.vulnerability_covariates,"rows":rows,"reasons":reasons,"definition":"max(marginals) .. min(selected population,sum(marginals)); overlap unknown, not unique-person addition; no loss reweighting"}),
    ))
}
fn population_bound(origins: &[Value], state: &str, upper: bool) -> Option<f64> {
    origins.iter().try_fold(0.0, |sum, r| {
        let pop = r["population"].as_f64()?;
        let t = r[state].as_bool();
        Some(
            sum + if t == Some(true) || (upper && t.is_none()) {
                pop
            } else {
                0.0
            },
        )
    })
}
fn complete_sum(origins: &[Value], field: &str) -> Option<f64> {
    origins
        .iter()
        .try_fold(0.0, |sum, r| Some(sum + r[field].as_f64()?))
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid disaster analysis parameters")?;
    let request = validate_request(ctx, &p)?;
    let origins = selected_origins(ctx, &p)?;
    let edges = selected_dependencies(ctx, &p)?;
    let declared = assumptions(ctx, &p, &edges)?;
    let graph = Graph::new(&edges, declared.as_ref())?;
    let routes = route_provenance(ctx, &p, request["all_source_receipts_synthetic"] == true)?;
    let (exposures, exposure_evidence) = exposure(ctx, &p, &origins)?;
    if p.temporal_alignment == "same_period_evidence" {
        for origin in &origins {
            let source = contracts::rows(&ctx.bundle, "source_release")
                .iter()
                .find(|r| r["source_release_id"] == origin["source_release_id"])
                .context("origin source period missing")?;
            ensure!(
                stamp(text(source, "observed_start")?)? <= stamp(&p.scenario_start)?
                    && stamp(text(source, "observed_end")?)? >= stamp(&p.scenario_end)?,
                "same-period label requires source population support containing scenario; use mixed-vintage declared scenario"
            );
        }
        ensure!(
            p.hazard_time_rule == "overlap_window",
            "same-period hazard evidence requires explicit temporal overlap selection"
        );
        ensure!(
            exposure_evidence["selected_hazards"]
                .as_array()
                .unwrap()
                .iter()
                .all(|h| h["time_selected"] == true),
            "same-period hazard timing is unknown or outside the window"
        );
    }
    let assessed = p.evidence_mode == "conditional_infrastructure_scenario";
    let route_change_assessed = assessed && p.route_change_basis != "not_assessed";
    let duration = declared
        .as_ref()
        .and_then(|a| a.backup_model.as_ref())
        .map(Backup::durations);
    let unknown_host_ids = declared
        .as_ref()
        .into_iter()
        .flat_map(|a| &a.host_service_bindings)
        .filter(|binding| binding.service_asset.is_none())
        .map(|binding| binding.host_network_id.clone())
        .collect::<Vec<_>>();
    let mut history = Vec::new();
    let mut cache = BTreeMap::new();
    let mut exposure_cache = BTreeMap::new();
    let mut per_origin = Vec::new();
    for origin in &origins {
        let asset = AssetRef {
            asset_type: "care_origin".into(),
            asset_id: text(origin, "origin_id")?.into(),
            asset_version: None,
        };
        let exposure_state = if p.exposure_population_basis == "origin_hazard_intersection" {
            exposures.get(&asset.key()).copied().flatten()
        } else {
            graph.exposure(
                &asset,
                &exposures,
                &mut BTreeSet::new(),
                &mut exposure_cache,
            )?
        };
        let (mut baseline_mobile, mut disrupted_mobile, mut baseline_ground, mut disrupted_ground) =
            (None, None, None, None);
        let (mut before_route, mut after_route) = (None, None);
        if assessed {
            if unknown_host_ids.is_empty() {
                baseline_mobile = graph.evaluate(&asset, false, &mut history, &mut cache)?;
                disrupted_mobile = graph.evaluate(&asset, true, &mut history, &mut cache)?;
            }
            let before =
                route_for_origin(ctx, &p, origin, false, &graph, &mut history, &mut cache)?;
            let after = route_for_origin(ctx, &p, origin, true, &graph, &mut history, &mut cache)?;
            if p.route_change_basis == "closures_only_same_static_graph" {
                if let (Some(a), Some(b)) = (before.duration, after.duration) {
                    ensure!(
                        b + 1e-6 >= a,
                        "removing road/facility availability improved a finite static shortest route"
                    );
                }
                ensure!(
                    !(before.status == "unreachable" && after.status == "reachable"),
                    "closure-only disruption made an unreachable route reachable"
                );
            }
            baseline_ground = before.eligible;
            disrupted_ground = after.eligible;
            before_route = Some(before);
            after_route = Some(after);
        }
        let mobile_loss = if assessed {
            loss(baseline_mobile, disrupted_mobile)
        } else {
            None
        };
        let ground_loss = if assessed {
            loss(baseline_ground, disrupted_ground)
        } else {
            None
        };
        let joint = if assessed {
            all(&[mobile_loss, ground_loss], true)
        } else {
            None
        };
        let population = known(origin, "population", "population_status");
        let person_hours = duration.zip(population).map(|((lower, upper), pop)| {
            (
                if mobile_loss == Some(true) {
                    pop * lower / 3600.0
                } else {
                    0.0
                },
                if mobile_loss != Some(false) {
                    pop * upper / 3600.0
                } else {
                    0.0
                },
            )
        });
        let route_change = if route_change_assessed {
            before_route
                .as_ref()
                .and_then(|r| r.duration)
                .zip(after_route.as_ref().and_then(|r| r.duration))
                .map(|(a, b)| b - a)
        } else {
            None
        };
        per_origin.push(json!({"scenario_id":p.scenario_id,"area_type":origin["area_type"],"area_code":origin["area_code"],"geography_version":origin["geography_version"],"service_id":p.service_id,"access_threshold_s":p.access_threshold_s,"vulnerability_stratum":"all","origin_id":origin["origin_id"],"population":population,"population_status":origin["population_status"],"exposure_state":exposure_state,
            "baseline_mobile_available":baseline_mobile,"disrupted_mobile_available":disrupted_mobile,"baseline_ground_eligible":baseline_ground,"disrupted_ground_eligible":disrupted_ground,
            "mobile_unknown_reason":if assessed && !unknown_host_ids.is_empty(){Some("explicit_unknown_host_service_binding")}else{None},
            "mobile_loss_state":mobile_loss,"ground_route_loss_state":ground_loss,"joint_loss_state":joint,"unknown_state":!assessed||mobile_loss.is_none()||ground_loss.is_none(),
            "baseline_mobile_deficit":baseline_mobile.map(|v|!v),"disrupted_mobile_deficit":disrupted_mobile.map(|v|!v),"baseline_ground_deficit":baseline_ground.map(|v|!v),"disrupted_ground_deficit":disrupted_ground.map(|v|!v),
            "baseline_route_status":before_route.as_ref().map(|r|r.status.clone()),"disrupted_route_status":after_route.as_ref().map(|r|r.status.clone()),"baseline_duration_s":before_route.as_ref().and_then(|r|r.duration),"disrupted_duration_s":after_route.as_ref().and_then(|r|r.duration),"route_change_s":route_change,
            "baseline_route_candidates":before_route.map(|r|r.candidates),"disrupted_route_candidates":after_route.map(|r|r.candidates),
            "mobile_outage_duration_lower_s":duration.map(|d|d.0),"mobile_outage_duration_upper_s":duration.map(|d|d.1),"conditional_person_hours_lower":person_hours.map(|d|d.0),"conditional_person_hours_upper":person_hours.map(|d|d.1)}));
    }
    per_origin.sort_by_key(|r| r["origin_id"].to_string());
    let keys = per_origin
        .iter()
        .map(|r| area_key(r).to_string())
        .collect::<BTreeSet<_>>();
    let mut rows = Vec::new();
    let mut contexts = Vec::new();
    for key in keys {
        let key_value: Value = serde_json::from_str(&key)?;
        let mut selected: Vec<_> = per_origin
            .iter()
            .filter(|r| area_key(r) == key_value)
            .cloned()
            .collect();
        let area = contracts::rows(&ctx.bundle, "area")
            .iter()
            .find(|a| area_key(a) == key_value)
            .context("native origin area absent")?;
        ensure!(
            area["is_spatial"] == true && area["geometry"].is_string(),
            "isolation requires exact native spatial area support"
        );
        let total = complete_sum(&selected, "population");
        let partial = selected
            .iter()
            .filter_map(|r| r["population"].as_f64())
            .sum::<f64>();
        let missing = selected
            .iter()
            .filter(|r| r["population"].is_null())
            .count();
        ensure!(
            partial.is_finite() && total.is_none_or(f64::is_finite),
            "selected population sum overflow"
        );
        let identity = json!([
            ctx.run_id,
            p.scenario_id,
            key,
            p.service_id,
            p.access_threshold_s,
            "all"
        ]);
        let id = format!(
            "isolation_{}",
            sha256_bytes(&serde_json::to_vec(&identity)?)
        );
        for origin in &mut per_origin {
            if area_key(origin) == key_value {
                origin["isolation_id"] = json!(id);
            }
        }
        for origin in &mut selected {
            origin["isolation_id"] = json!(id);
        }
        let (vulnerability_bounds, context) = vulnerability(ctx, &p, area, total)?;
        contexts.push(json!({"area_type":area["area_type"],"area_code":area["area_code"],"geography_version":area["geography_version"],"vulnerability":context}));
        let mut row = ctx.row("isolation_scenario", None)?;
        row.extend(json!({"isolation_id":id,"scenario_id":p.scenario_id,"area_type":area["area_type"],"area_code":area["area_code"],"geography_version":area["geography_version"],"geometry":area["geometry"],"service_id":p.service_id,"access_threshold_s":p.access_threshold_s,"vulnerability_stratum":"all","vulnerability_overlap_basis":if vulnerability_bounds.is_some(){"supported_union_bounds"}else{"all_population"},"evidence_mode":p.evidence_mode,"scenario_start":p.scenario_start,"scenario_end":p.scenario_end,"temporal_alignment":p.temporal_alignment,"population_concept":p.population_concept,"reference_period":p.reference_period,"population_basis":p.population_basis,"origin_ids":selected.iter().map(|r|r["origin_id"].clone()).collect::<Vec<_>>(),"origin_method":p.origin_method,"unknown_population_origins":missing,"exposure_population_basis":p.exposure_population_basis,"dependency_version":p.dependency_version,"assumption_set_id":p.assumption_set_id,"failure_model_id":p.failure_model_id,"facility_receipt_id":p.facility_receipt_id,"facility_versions":p.facility_versions,"coverage_release_set_id":p.coverage_release_set_id,"coverage_regime":p.coverage_regime,"required_host_ids":p.required_host_ids,"graph_version":p.baseline_route.graph_version,"profile_hash":p.baseline_route.profile_hash,"baseline_route_scenario_id":p.baseline_route.scenario_id,"disrupted_route_scenario_id":p.disrupted_route.scenario_id,"route_change_basis":p.route_change_basis,"uncertainty_kind":"logical_bounds_no_failure_probabilities","all_modality_healthcare_isolation_verified":false,"limitations":LIMITS}).as_object().unwrap().clone());
        put(&mut row, "baseline_population", total, "unknown");
        put(&mut row, "scenario_population", total, "unknown");
        put(
            &mut row,
            "partial_known_population",
            Some(partial),
            "unknown",
        );
        for (prefix, state) in [
            ("exposed_population", "exposure_state"),
            ("mobile_loss", "mobile_loss_state"),
            ("ground_route_loss", "ground_route_loss_state"),
            ("joint_isolation", "joint_loss_state"),
        ] {
            let active = prefix == "exposed_population" || assessed;
            let unavailable = if active { "unknown" } else { "not_applicable" };
            put(
                &mut row,
                &format!("{prefix}_lower"),
                if active {
                    population_bound(&selected, state, false)
                } else {
                    None
                },
                unavailable,
            );
            put(
                &mut row,
                &format!("{prefix}_upper"),
                if active {
                    population_bound(&selected, state, true)
                } else {
                    None
                },
                unavailable,
            );
        }
        put(
            &mut row,
            "unknown_population",
            total.map(|_| {
                selected
                    .iter()
                    .filter(|r| r["unknown_state"] == true)
                    .filter_map(|r| r["population"].as_f64())
                    .sum()
            }),
            "unknown",
        );
        let comparable = if route_change_assessed {
            total.map(|_| {
                selected
                    .iter()
                    .filter(|r| r["route_change_s"].is_number())
                    .filter_map(|r| r["population"].as_f64())
                    .sum::<f64>()
            })
        } else {
            None
        };
        put(
            &mut row,
            "comparable_route_population",
            comparable,
            if route_change_assessed && missing > 0 {
                "unknown"
            } else {
                "not_applicable"
            },
        );
        let mean = comparable.filter(|v| *v > 0.0).map(|mass| {
            selected
                .iter()
                .filter_map(|r| r["route_change_s"].as_f64().zip(r["population"].as_f64()))
                .map(|(d, pop)| d * pop)
                .sum::<f64>()
                / mass
        });
        put(
            &mut row,
            "mean_route_change_s",
            mean,
            if route_change_assessed && missing > 0 {
                "unknown"
            } else {
                "not_applicable"
            },
        );
        put(
            &mut row,
            "mobile_outage_duration_lower_s",
            duration.map(|v| v.0),
            "not_applicable",
        );
        put(
            &mut row,
            "mobile_outage_duration_upper_s",
            duration.map(|v| v.1),
            "not_applicable",
        );
        for name in [
            "conditional_person_hours_lower",
            "conditional_person_hours_upper",
        ] {
            put(
                &mut row,
                name,
                if duration.is_some() {
                    complete_sum(&selected, name)
                } else {
                    None
                },
                if duration.is_some() && missing > 0 {
                    "unknown"
                } else {
                    "not_applicable"
                },
            );
        }
        put(
            &mut row,
            "vulnerability_union_lower",
            vulnerability_bounds.map(|v| v.0),
            if missing > 0 || !p.vulnerability_covariates.is_empty() {
                "unknown"
            } else {
                "not_applicable"
            },
        );
        put(
            &mut row,
            "vulnerability_union_upper",
            vulnerability_bounds.map(|v| v.1),
            if missing > 0 || !p.vulnerability_covariates.is_empty() {
                "unknown"
            } else {
                "not_applicable"
            },
        );
        rows.push(Value::Object(row));
    }
    rows.sort_by_key(|r| area_key(r).to_string());
    history.sort_by_key(Value::to_string);
    history.dedup();
    let mut projected_rows = rows.clone();
    for row in &mut projected_rows {
        for key in [
            "schema_version",
            "source_release_id",
            "run_id",
            "isolation_id",
            "facility_receipt_id",
            "geometry",
        ] {
            row.as_object_mut().unwrap().remove(key);
        }
    }
    let mut projected_origins = per_origin.clone();
    for origin in &mut projected_origins {
        for key in [
            "isolation_id",
            "baseline_route_candidates",
            "disrupted_route_candidates",
        ] {
            origin.as_object_mut().unwrap().remove(key);
        }
    }
    let projection = json!({"method":"disaster-logical-bounds-v1","rows":projected_rows,"origins":projected_origins});
    let projection_bytes = serde_json::to_vec_pretty(&projection)?;
    let projection_sha = sha256_bytes(&projection_bytes);
    fs::write(
        ctx.output.join("disaster-scientific-projection.json"),
        projection_bytes,
    )?;
    save(
        ctx,
        "disaster-origin-evidence.json",
        &json!({"loss_definition":"baseline availability AND NOT disrupted availability; not total current deficit","origins":per_origin}),
    )?;
    save(ctx, "disaster-exposure-evidence.json", &exposure_evidence)?;
    save(
        ctx,
        "disaster-assumption-evidence.json",
        &json!({"selected_dependency_version":p.dependency_version,"dependency_scenario_id":p.dependency_scenario_id,"edges":edges,"declared_assumptions":declared,"unknown_host_ids":unknown_host_ids,"host_binding_rule":"Explicit host-to-versioned-service cohort binding; graph all_of/any_of rules unchanged. Any explicitly unknown host binding leaves selected mobile baseline and disrupted availability unknown and cannot use the uniform backup-duration model.","evaluation_history":history,"route_provenance":routes,"native_context":contexts,"shared_duration_basis":"One explicitly shared grid-outage/backup window; repeated per area, never summed; fixed load/no recharge/common start and restored grid assumptions. Person-hours use newly lost mobile bounds only.","failure_probabilities_assigned":false}),
    )?;
    // Preserve every inherited edge identity. Selected scenario evidence remains
    // the exact subset above; the physical table includes the admitted closure.
    ctx.write_table("infrastructure_dependency", edges.clone())?;
    ctx.write_table("isolation_scenario", rows.clone())?;
    Ok(
        json!({"engine":ENGINE,"scientific_review_state":REVIEW,"scenario_id":p.scenario_id,"evidence_mode":p.evidence_mode,"protocol_id":request["protocol_id"],"protocol_sha256":request["protocol_sha256"],"scientific_projection_sha256":projection_sha,"origin_count":origins.len(),"isolation_row_count":rows.len(),"native_area_support":"exact selected care_origin native area; no crosswalk or population reweighting","population_complete_for_selected_origins":origins.iter().all(|r|r["population"].is_number()),"origin_artifact":"disaster-origin-evidence.json","exposure_artifact":"disaster-exposure-evidence.json","assumption_artifact":"disaster-assumption-evidence.json","projection_artifact":"disaster-scientific-projection.json","route_provenance":routes,"vulnerability_unit":"persons; matching known value/numerator and exact selected denominator/reference only","empirical_validation":"not_available","limits":LIMITS}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn three_valued_required_and_alternative_groups() {
        assert_eq!(all(&[Some(false), None], false), Some(false));
        assert_eq!(any(&[Some(true), None], false), Some(true));
        assert_eq!(any(&[Some(false)], false), None);
        assert_eq!(all(&[Some(true)], false), None);
        assert_eq!(all(&[], true), None);
        let ran = Some(false);
        let power = any(&[Some(false), Some(true)], true);
        let backhaul = any(&[Some(true), None], false);
        assert_eq!(all(&[ran, power, backhaul], true), Some(false));
    }
    #[test]
    fn new_loss_requires_baseline_service() {
        assert_eq!(loss(Some(false), Some(false)), Some(false));
        assert_eq!(loss(None, Some(false)), None);
        assert_eq!(loss(Some(true), Some(false)), Some(true));
        assert_eq!(loss(None, Some(true)), Some(false));
    }
    #[test]
    fn unknown_joint_is_not_a_sum_or_independence_probability() {
        assert_eq!(all(&[None, Some(false)], true), Some(false));
        assert_eq!(all(&[None, Some(true)], true), None);
    }
    #[test]
    fn backup_uses_seconds_and_ordered_bounds() {
        let mut b = Backup {
            grid_asset: AssetRef {
                asset_type: "grid_supply".into(),
                asset_id: "grid".into(),
                asset_version: None,
            },
            backup_asset: AssetRef {
                asset_type: "backup_supply".into(),
                asset_id: "battery".into(),
                asset_version: None,
            },
            grid_outage_duration_s: 36000.0,
            backup_duration_lower_s: 14400.0,
            backup_duration_upper_s: 14400.0,
            grid_duration_raw: "10hours".into(),
            backup_duration_raw: "4hours".into(),
            assumption_note: "synthetic".into(),
        };
        assert_eq!(b.durations(), (21600.0, 21600.0));
        b.grid_outage_duration_s = 28800.0;
        b.backup_duration_lower_s = 43200.0;
        b.backup_duration_upper_s = 43200.0;
        assert_eq!(b.durations(), (0.0, 0.0));
        b.grid_outage_duration_s = 57600.0;
        assert_eq!(b.durations(), (14400.0, 14400.0));
        assert_eq!(75.0 * b.durations().0 / 3600.0, 300.0);
    }
}
