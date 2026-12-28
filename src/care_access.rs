//! Source-bounded modelled car access and explicit predicted-coverage concern.
use crate::temporal;
use crate::{
    contracts,
    runtime::{Context, sha256_bytes, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::PathBuf,
};

#[derive(Clone, Copy, Debug, PartialEq)]
enum RouteState {
    Finite(f64),
    Unreachable,
    Unknown,
}

#[derive(Clone, Copy, Debug)]
struct Contribution {
    population: Option<f64>,
    route: RouteState,
    coverage_concern: Option<bool>,
}

#[derive(Clone, Debug, Default)]
struct Counts {
    total: f64,
    finite_route: f64,
    joint_evaluable: f64,
    flagged: f64,
    travel_only: f64,
    coverage_only: f64,
    neither: f64,
    unknown: f64,
    unreachable: f64,
    unknown_route: f64,
    unknown_coverage: f64,
    travel_concern: f64,
    coverage_concern: f64,
}

impl Counts {
    fn conditional_fraction(&self) -> Option<f64> {
        if self.joint_evaluable > 0.0 {
            Some(self.flagged / self.joint_evaluable)
        } else {
            None
        }
    }

    fn total_fraction(&self) -> Option<f64> {
        if self.total > 0.0 {
            Some(self.flagged / self.total)
        } else {
            None
        }
    }
}

#[derive(Clone, Debug, Default)]
struct Summary {
    counts: Option<Counts>,
    unknown_population_origins: usize,
}

fn summarize(origins: &[Contribution], threshold_s: f64) -> Summary {
    let missing = origins.iter().filter(|o| o.population.is_none()).count();
    if missing > 0 {
        return Summary {
            counts: None,
            unknown_population_origins: missing,
        };
    }
    let mut counts = Counts::default();
    for origin in origins {
        let population = origin.population.unwrap();
        counts.total += population;
        match origin.coverage_concern {
            Some(true) => counts.coverage_concern += population,
            None => counts.unknown_coverage += population,
            Some(false) => {}
        }
        match origin.route {
            RouteState::Unknown => {
                counts.unknown_route += population;
                counts.unknown += population;
            }
            RouteState::Unreachable => counts.unreachable += population,
            RouteState::Finite(duration) => {
                counts.finite_route += population;
                let travel = duration > threshold_s;
                if travel {
                    counts.travel_concern += population;
                }
                if let Some(coverage) = origin.coverage_concern {
                    counts.joint_evaluable += population;
                    match (travel, coverage) {
                        (true, true) => counts.flagged += population,
                        (true, false) => counts.travel_only += population,
                        (false, true) => counts.coverage_only += population,
                        (false, false) => counts.neither += population,
                    }
                } else {
                    counts.unknown += population;
                }
            }
        }
    }
    Summary {
        counts: Some(counts),
        unknown_population_origins: 0,
    }
}

fn minimum_route(candidates: &[RouteState]) -> RouteState {
    if candidates.is_empty() || candidates.contains(&RouteState::Unknown) {
        return RouteState::Unknown;
    }
    candidates
        .iter()
        .filter_map(|state| match state {
            RouteState::Finite(duration) => Some(*duration),
            _ => None,
        })
        .reduce(f64::min)
        .map(RouteState::Finite)
        .unwrap_or(RouteState::Unreachable)
}

fn tier_concern(tiers: &[Option<&str>], include_moderate: bool) -> Option<bool> {
    let tiers = tiers.iter().copied().collect::<Option<BTreeSet<_>>>()?;
    if tiers.len() != 1 {
        return None;
    }
    match *tiers.first()? {
        "good" => Some(false),
        "moderate" => Some(include_moderate),
        "basic" | "no_coverage" => Some(true),
        _ => None,
    }
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
struct FacilityVersion {
    facility_id: String,
    facility_version: String,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CoverageSelection {
    source_release_id: String,
    operator_id: String,
    host_network_id: String,
    brand_id: Option<String>,
    network_sharing_group: Option<String>,
    footprint_id: String,
    technology: String,
    service_type: String,
    coverage_regime: String,
    model_version: Option<String>,
    map_reference_date: Option<String>,
    indoor_outdoor: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
struct CovariateSelector {
    variable_id: String,
    reference_period: String,
    definition_version: String,
    stratum_id: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
struct ClassificationSelector {
    classification_id: String,
    classification_version: String,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct ContextSelection {
    workforce_reference_period: Option<String>,
    service_use_reference_period: Option<String>,
    #[serde(default)]
    covariates: Vec<CovariateSelector>,
    #[serde(default)]
    classifications: Vec<ClassificationSelector>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Protocol {
    path: PathBuf,
    sha256: String,
}

fn reported_status() -> String {
    "reported_status".into()
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    scenario_id: String,
    graph_version: String,
    profile_hash: String,
    route_scenario_id: String,
    facility_versions: Vec<FacilityVersion>,
    service_type: String,
    facility_scope: String,
    as_of_date: String,
    origin_method: String,
    population_basis: String,
    population_concept: String,
    reference_period: String,
    threshold_s: u64,
    coverage_definition: String,
    max_snap_distance_m: f64,
    #[serde(default = "reported_status")]
    opening_hours_policy: String,
    freshness_max_days: Option<u64>,
    origin_run_id: Option<String>,
    coverage_selection: Option<CoverageSelection>,
    target_area_type: Option<String>,
    target_geography_version: Option<String>,
    crosswalk_weight_basis: Option<String>,
    crosswalk_reference_period: Option<String>,
    context: Option<ContextSelection>,
    protocol: Option<Protocol>,
}

fn nonempty(value: &str, field: &str) -> Result<()> {
    ensure!(!value.trim().is_empty(), "{field} must be nonempty");
    Ok(())
}

fn hash_text(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn date(value: &str) -> Result<temporal::Date> {
    let parsed = temporal::parse_date(value).context("invalid calendar date")?;
    ensure!(parsed.to_string() == value, "date must be YYYY-MM-DD");
    Ok(parsed)
}

fn parameters(value: &Value) -> Result<Parameters> {
    let mut p: Parameters =
        serde_json::from_value(value.clone()).context("invalid care-access parameters")?;
    for (field, v) in [
        ("scenario_id", &p.scenario_id),
        ("graph_version", &p.graph_version),
        ("route_scenario_id", &p.route_scenario_id),
        ("service_type", &p.service_type),
        ("population_concept", &p.population_concept),
        ("reference_period", &p.reference_period),
    ] {
        nonempty(v, field)?;
    }
    ensure!(
        hash_text(&p.profile_hash),
        "profile_hash must be a lowercase SHA256"
    );
    ensure!(
        [1800, 3600].contains(&p.threshold_s),
        "threshold_s must be 1800 or 3600 seconds"
    );
    ensure!(
        ["basic_or_none", "basic_moderate_or_none"].contains(&p.coverage_definition.as_str()),
        "unsupported coverage_definition"
    );
    ensure!(
        ["point_on_surface", "centroid", "qualified_population_point"]
            .contains(&p.origin_method.as_str()),
        "unsupported origin_method"
    );
    ensure!(
        ["source_count", "population_estimate"].contains(&p.population_basis.as_str()),
        "unsupported population_basis"
    );
    ensure!(
        ["bounded_hospital_selection", "synthetic_services"].contains(&p.facility_scope.as_str()),
        "unsupported facility_scope"
    );
    ensure!(
        p.facility_scope != "bounded_hospital_selection" || p.service_type == "hospital",
        "bounded hospital selection must retain service_type hospital"
    );
    ensure!(
        ["reported_status", "verified_24h"].contains(&p.opening_hours_policy.as_str()),
        "unsupported opening_hours_policy"
    );
    ensure!(
        p.max_snap_distance_m.is_finite() && p.max_snap_distance_m > 0.0,
        "max_snap_distance_m must be finite and positive"
    );
    date(&p.as_of_date)?;
    p.facility_versions.sort();
    let mut ids = BTreeSet::new();
    for f in &p.facility_versions {
        nonempty(&f.facility_id, "facility_id")?;
        nonempty(&f.facility_version, "facility_version")?;
        ensure!(
            ids.insert(&f.facility_id),
            "select exactly one version of each facility_id"
        );
    }
    if let Some(run) = &p.origin_run_id {
        nonempty(run, "origin_run_id")?;
    }
    let target_fields = [
        &p.target_area_type,
        &p.target_geography_version,
        &p.crosswalk_weight_basis,
        &p.crosswalk_reference_period,
    ];
    ensure!(
        target_fields.iter().all(|x| x.is_none()) || target_fields.iter().all(|x| x.is_some()),
        "target area, geography, crosswalk basis and period must be supplied together"
    );
    for field in target_fields.into_iter().flatten() {
        nonempty(field, "crosswalk selection")?;
    }
    if let Some(basis) = &p.crosswalk_weight_basis {
        ensure!(
            ["area", "population", "dwelling", "official_correspondence"].contains(&basis.as_str()),
            "unsupported crosswalk_weight_basis"
        );
    }
    if let Some(selection) = &p.coverage_selection {
        let selected = &value["coverage_selection"];
        for field in [
            "source_release_id",
            "operator_id",
            "host_network_id",
            "brand_id",
            "network_sharing_group",
            "footprint_id",
            "technology",
            "service_type",
            "coverage_regime",
            "model_version",
            "map_reference_date",
            "indoor_outdoor",
        ] {
            ensure!(
                selected.get(field).is_some(),
                "coverage_selection requires explicit {field}; null is an exact value, not a wildcard"
            );
            if let Some(v) = selected[field].as_str() {
                nonempty(v, field)?;
            }
        }
        ensure!(
            ["acma_2026", "carrier_legacy", "unknown"]
                .contains(&selection.coverage_regime.as_str()),
            "unsupported coverage regime"
        );
        if let Some(d) = &selection.map_reference_date {
            date(d)?;
        }
    }
    if let Some(context) = &mut p.context {
        for period in [
            &context.workforce_reference_period,
            &context.service_use_reference_period,
        ]
        .into_iter()
        .flatten()
        {
            nonempty(period, "context reference period")?;
        }
        context.covariates.sort();
        context.classifications.sort();
        ensure!(
            context.covariates.windows(2).all(|v| v[0] != v[1]),
            "duplicate covariate selector"
        );
        ensure!(
            context.classifications.windows(2).all(|v| v[0] != v[1]),
            "duplicate classification selector"
        );
        for c in &context.covariates {
            for v in [
                &c.variable_id,
                &c.reference_period,
                &c.definition_version,
                &c.stratum_id,
            ] {
                nonempty(v, "covariate selector")?;
            }
        }
        for c in &context.classifications {
            nonempty(&c.classification_id, "classification_id")?;
            nonempty(&c.classification_version, "classification_version")?;
        }
    }
    if let Some(protocol) = &p.protocol {
        ensure!(
            protocol.path.is_absolute(),
            "protocol.path must be an absolute local path"
        );
        ensure!(
            hash_text(&protocol.sha256),
            "protocol.sha256 must be a lowercase SHA256"
        );
    }
    Ok(p)
}

fn scientific_settings(p: &Parameters) -> Result<Value> {
    let mut value = serde_json::to_value(p)?;
    value.as_object_mut().unwrap().remove("protocol");
    value.as_object_mut().unwrap().remove("origin_run_id");
    Ok(value)
}

/// Explicit defaults and sorted selections define the predeclared scientific settings.
pub fn normalize_scientific_settings(value: &Value) -> Result<Value> {
    scientific_settings(&parameters(value)?)
}

fn bind_protocol(ctx: &Context, p: &Parameters, settings: &Value) -> Result<Value> {
    let Some(protocol) = &p.protocol else {
        return Ok(json!({"status":"not_supplied"}));
    };
    let bytes = fs::read(&protocol.path).context("read declared method protocol")?;
    ensure!(
        sha256_bytes(&bytes) == protocol.sha256,
        "method protocol checksum mismatch"
    );
    let document = contracts::parse_json(std::str::from_utf8(&bytes)?)?;
    let id = document["protocol_id"]
        .as_str()
        .context("protocol_id required")?;
    nonempty(id, "protocol_id")?;
    let created = document["created_at"]
        .as_str()
        .context("protocol created_at required")?;
    temporal::Instant::parse(created)
        .context("protocol created_at must be an RFC3339 timestamp")?;
    ensure!(!document["scope"].is_null(), "protocol scope required");
    let scenarios = document["scenarios"]
        .as_array()
        .context("protocol scenarios must be an array")?;
    let mut seen = BTreeSet::new();
    let mut selected = None;
    for scenario in scenarios {
        let name = scenario["scenario_id"]
            .as_str()
            .context("protocol scenario_id required")?;
        ensure!(seen.insert(name), "duplicate protocol scenario_id");
        if name == p.scenario_id {
            selected = Some(&scenario["settings"]);
        }
    }
    let declared = selected.context("selected scenario is absent from method protocol")?;
    let declared_settings = normalize_scientific_settings(declared)?;
    ensure!(
        declared_settings == *settings,
        "selected scenario settings differ from method protocol"
    );
    let dir = ctx.output.join("protocol");
    fs::create_dir_all(&dir)?;
    fs::write(dir.join("method.json"), bytes)?;
    Ok(
        json!({"status":"matched","protocol_id":id,"protocol_sha256":protocol.sha256,"scenario_id":p.scenario_id,
        "settings_sha256":sha256_bytes(&serde_json::to_vec(settings)?),"artifact_path":"protocol/method.json"}),
    )
}

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize)]
struct AreaKey {
    area_type: String,
    area_code: String,
    geography_version: String,
}

impl AreaKey {
    fn read(row: &Value) -> Result<Self> {
        Ok(Self {
            area_type: row["area_type"]
                .as_str()
                .context("missing area_type")?
                .into(),
            area_code: row["area_code"]
                .as_str()
                .context("missing area_code")?
                .into(),
            geography_version: row["geography_version"]
                .as_str()
                .context("missing geography_version")?
                .into(),
        })
    }
    fn matches(&self, row: &Value) -> bool {
        row["area_type"] == self.area_type
            && row["area_code"] == self.area_code
            && row["geography_version"] == self.geography_version
    }
}

#[derive(Clone)]
struct Origin {
    id: String,
    area: AreaKey,
    population: Option<f64>,
    population_status: String,
    geometry: String,
}

fn known_measure(row: &Value, field: &str, status: &str) -> Option<f64> {
    if !matches!(row[status].as_str(), Some("observed" | "estimated")) {
        return None;
    }
    row[field].as_f64().filter(|x| x.is_finite() && *x >= 0.0)
}

fn facility_exclusion(
    row: &Value,
    p: &Parameters,
    as_of: temporal::Date,
) -> Result<Option<&'static str>> {
    facility_exclusion_for_policy(
        row,
        &p.service_type,
        as_of,
        &p.opening_hours_policy,
        p.freshness_max_days,
    )
}

/// Shared facility policy; capability selection remains with the calling analysis.
pub(crate) fn facility_exclusion_for_policy(
    row: &Value,
    service_type: &str,
    as_of: temporal::Date,
    opening_hours_policy: &str,
    freshness_max_days: Option<u64>,
) -> Result<Option<&'static str>> {
    ensure!(
        ["reported_status", "verified_24h"].contains(&opening_hours_policy),
        "invalid facility opening-hours policy"
    );
    if row["service_type"] != service_type {
        return Ok(Some("service_type_mismatch"));
    }
    match row["operational_status"].as_str() {
        Some("closed") => return Ok(Some("closed")),
        Some("open" | "not_marked_closed") => {}
        _ => return Ok(Some("unknown_operational_status")),
    }
    if let Some(v) = row["valid_from"].as_str()
        && date(v)? > as_of
    {
        return Ok(Some("validity_not_started"));
    }
    if let Some(v) = row["valid_to"].as_str()
        && as_of >= date(v)?
    {
        return Ok(Some("validity_expired"));
    }
    let verified = row["verification_date"].as_str().map(date).transpose()?;
    if verified.is_some_and(|d| d > as_of) {
        return Ok(Some("verification_after_as_of"));
    }
    if let Some(limit) = freshness_max_days {
        let Some(d) = verified else {
            return Ok(Some("unknown_verification_date"));
        };
        if (as_of - d).whole_days() as u64 > limit {
            return Ok(Some("stale_verification"));
        }
    }
    if opening_hours_policy == "verified_24h" {
        if row["operational_status"] != "open" {
            return Ok(Some("unverified_operational_status"));
        }
        if row["hours_status"] != "observed" {
            return Ok(Some("unknown_opening_hours"));
        }
        if row["opening_hours"].as_str().map(str::trim) != Some("24/7") {
            return Ok(Some("not_24_hour"));
        }
    }
    Ok(None)
}

fn route_state(row: Option<&Value>, maximum_snap: f64) -> (RouteState, Option<&'static str>) {
    let Some(row) = row else {
        return (RouteState::Unknown, Some("missing_candidate_route"));
    };
    let origin_snap = known_measure(
        row,
        "origin_snap_distance_m",
        "origin_snap_distance_m_status",
    );
    let destination_snap = known_measure(
        row,
        "destination_snap_distance_m",
        "destination_snap_distance_m_status",
    );
    let (Some(origin_snap), Some(destination_snap)) = (origin_snap, destination_snap) else {
        return (RouteState::Unknown, Some("unknown_snap_distance"));
    };
    if origin_snap > maximum_snap || destination_snap > maximum_snap {
        return (RouteState::Unknown, Some("snap_limit_exceeded"));
    }
    match row["route_status"].as_str() {
        Some("reachable") => match known_measure(row, "duration_s", "duration_s_status") {
            Some(duration) => (RouteState::Finite(duration), None),
            None => (RouteState::Unknown, Some("unknown_duration")),
        },
        Some("unreachable") if row["duration_s"].is_null() => (RouteState::Unreachable, None),
        _ => (RouteState::Unknown, Some("unknown_route_status")),
    }
}

/// Preserve the same unknown-snap, finite-duration and unreachable distinctions
/// used by care access when a later track compares admitted route scenarios.
pub(crate) fn route_outcome(
    row: Option<&Value>,
    maximum_snap: f64,
) -> (String, Option<f64>, Option<&'static str>) {
    let (state, reason) = route_state(row, maximum_snap);
    let duration = match state {
        RouteState::Finite(value) => Some(value),
        _ => None,
    };
    (route_name(state).to_owned(), duration, reason)
}

fn route_name(state: RouteState) -> &'static str {
    match state {
        RouteState::Finite(_) => "finite",
        RouteState::Unreachable => "unreachable",
        RouteState::Unknown => "unknown",
    }
}

fn increment(counts: &mut BTreeMap<String, usize>, key: &str) {
    *counts.entry(key.into()).or_default() += 1;
}

#[derive(Clone)]
struct CoverageDecision {
    concern: Option<bool>,
    tier: Option<String>,
    reason: Option<String>,
}

fn coverage_at_origins(
    ctx: &Context,
    origins: &[Origin],
    p: &Parameters,
    as_of: temporal::Date,
) -> Result<(BTreeMap<String, CoverageDecision>, Value)> {
    let mut default_reason = "no_coverage_selection";
    let mut regime = "unknown";
    let mut maps = Vec::new();
    let mut scope = "unavailable".to_string();
    if let Some(selection) = &p.coverage_selection {
        ensure!(
            contracts::rows(&ctx.bundle, "source_release")
                .iter()
                .any(|r| r["source_release_id"] == selection.source_release_id),
            "selected coverage source was not admitted"
        );
        let selected = serde_json::to_value(selection)?;
        scope = format!(
            "exact-map:{}",
            sha256_bytes(&serde_json::to_vec(&selected)?)
        );
        let matching: Vec<_> = contracts::rows(&ctx.bundle, "coverage_prediction")
            .iter()
            .filter(|r| {
                selected
                    .as_object()
                    .unwrap()
                    .iter()
                    .all(|(k, v)| r.get(k) == Some(v))
            })
            .collect();
        default_reason = "no_compatible_map_features";
        if !matching.is_empty() {
            regime = &selection.coverage_regime;
            default_reason = match selection.coverage_regime.as_str() {
                "carrier_legacy" => "legacy_not_standard_tier",
                "acma_2026" => "outside_explicit_tier_support",
                _ => "unknown_coverage_regime",
            };
            if selection.coverage_regime == "acma_2026" {
                let map_date = selection
                    .map_reference_date
                    .as_deref()
                    .map(date)
                    .transpose()?;
                if map_date.is_none() {
                    default_reason = "unknown_map_reference_date";
                } else if map_date.is_some_and(|d| d > as_of) {
                    default_reason = "map_reference_after_as_of";
                } else if !["4G", "5G"].contains(&selection.technology.as_str())
                    || selection.indoor_outdoor != "outdoor_ground_level"
                {
                    default_reason = "unsupported_standard_setting";
                } else {
                    for row in matching {
                        let domain = contracts::rows(&ctx.bundle, "coverage_domain")
                            .iter()
                            .find(|d| d["coverage_domain_id"] == row["coverage_domain_id"])
                            .context("selected coverage has no admitted domain")?;
                        ensure!(
                            domain["source_release_id"] == selection.source_release_id
                                && domain["operator_id"] == selection.operator_id
                                && domain["technology"] == selection.technology
                                && domain["footprint_id"] == selection.footprint_id,
                            "coverage domain does not match the selected map identity"
                        );
                        maps.push(json!({"coverage_feature_id":row["coverage_feature_id"],"standard_tier":row["standard_tier"],"geometry":row["geometry"],"domain_geometry":domain["geometry"]}));
                    }
                }
            }
        }
    }
    let mut decisions: BTreeMap<_, _> = origins
        .iter()
        .map(|o| {
            (
                o.id.clone(),
                CoverageDecision {
                    concern: None,
                    tier: None,
                    reason: Some(default_reason.into()),
                },
            )
        })
        .collect();
    if !maps.is_empty() {
        maps.sort_by_cached_key(Value::to_string);
        let origin_path = ctx.output.join("care-coverage-origins.json");
        let map_path = ctx.output.join("care-coverage-features.json");
        fs::write(
            &origin_path,
            serde_json::to_vec(
                &origins
                    .iter()
                    .map(|o| json!({"origin_id":o.id,"geometry":o.geometry}))
                    .collect::<Vec<_>>(),
            )?,
        )?;
        fs::write(&map_path, serde_json::to_vec(&maps)?)?;
        let sql = format!(
            "WITH o AS (SELECT origin_id, ST_GeomFromHEXWKB(geometry) g FROM read_json({}, columns={{origin_id:'VARCHAR',geometry:'VARCHAR'}})), m AS (SELECT coverage_feature_id, standard_tier, ST_GeomFromHEXWKB(geometry) g, ST_GeomFromHEXWKB(domain_geometry) d FROM read_json({}, columns={{coverage_feature_id:'VARCHAR',standard_tier:'VARCHAR',geometry:'VARCHAR',domain_geometry:'VARCHAR'}})) SELECT o.origin_id,m.coverage_feature_id,m.standard_tier FROM o JOIN m ON ST_Covers(m.g,o.g) AND ST_Covers(m.d,o.g) ORDER BY o.origin_id,m.coverage_feature_id;",
            sql_literal(&origin_path.to_string_lossy()),
            sql_literal(&map_path.to_string_lossy())
        );
        let mut matches: BTreeMap<String, Vec<Option<String>>> = BTreeMap::new();
        for row in ctx.query(&sql)? {
            matches
                .entry(
                    row["origin_id"]
                        .as_str()
                        .context("native origin identity missing")?
                        .into(),
                )
                .or_default()
                .push(row["standard_tier"].as_str().map(String::from));
        }
        for (id, tiers) in matches {
            let borrowed: Vec<_> = tiers.iter().map(Option::as_deref).collect();
            let concern =
                tier_concern(&borrowed, p.coverage_definition == "basic_moderate_or_none");
            let unique: BTreeSet<_> = borrowed.iter().copied().collect();
            let reason = if concern.is_some() {
                None
            } else if unique.len() > 1 {
                Some("conflicting_explicit_tiers".into())
            } else {
                Some("unknown_standard_tier".into())
            };
            decisions.insert(
                id,
                CoverageDecision {
                    concern,
                    tier: concern.and_then(|_| tiers.first().cloned().flatten()),
                    reason,
                },
            );
        }
    }
    let mut counts = BTreeMap::new();
    for result in decisions.values() {
        increment(
            &mut counts,
            result.reason.as_deref().unwrap_or("explicit_standard_tier"),
        );
    }
    Ok((
        decisions,
        json!({"selection":p.coverage_selection,"coverage_scope":scope,"coverage_regime":regime,
        "qualified_features":maps.len(),"origin_counts":counts,"predicate":"Native ST_Covers on canonical EPSG:7844 XY points and polygons, including declared domain; conflicting boundaries remain unknown","outside_maps_is_no_coverage":false}),
    ))
}

#[derive(Clone)]
struct Allocation {
    targets: Vec<(AreaKey, f64)>,
    uncovered_weight: f64,
    status: &'static str,
}

fn allocation(ctx: &Context, area: &AreaKey, p: &Parameters) -> Result<Allocation> {
    let Some(target_type) = &p.target_area_type else {
        return Ok(Allocation {
            targets: vec![(area.clone(), 1.0)],
            uncovered_weight: 0.0,
            status: "native_area",
        });
    };
    let mut targets = Vec::new();
    let mut uncovered = None;
    for row in contracts::rows(&ctx.bundle, "area_crosswalk")
        .iter()
        .filter(|r| {
            r["source_area_type"] == area.area_type
                && r["source_area_code"] == area.area_code
                && r["source_geography_version"] == area.geography_version
                && r["target_area_type"] == *target_type
                && r["target_geography_version"] == *p.target_geography_version.as_ref().unwrap()
                && r["weight_basis"] == *p.crosswalk_weight_basis.as_ref().unwrap()
                && r["reference_period"] == *p.crosswalk_reference_period.as_ref().unwrap()
        })
    {
        ensure!(
            matches!(
                row["quality_status"].as_str(),
                Some("observed" | "estimated")
            ),
            "crosswalk quality is not established for population allocation"
        );
        let weight = row["weight"]
            .as_f64()
            .context("crosswalk weight required")?;
        let residual = row["uncovered_weight"]
            .as_f64()
            .context("crosswalk uncovered_weight required")?;
        ensure!(
            weight.is_finite()
                && residual.is_finite()
                && (0.0..=1.0).contains(&weight)
                && (0.0..=1.0).contains(&residual),
            "invalid crosswalk weights"
        );
        if let Some(previous) = uncovered {
            ensure!(
                f64::abs(previous - residual) <= 1e-9,
                "crosswalk residual differs among target rows"
            );
        }
        uncovered = Some(residual);
        targets.push((
            AreaKey {
                area_type: target_type.clone(),
                area_code: row["target_area_code"]
                    .as_str()
                    .context("target area code required")?
                    .into(),
                geography_version: p.target_geography_version.clone().unwrap(),
            },
            weight,
        ));
    }
    if targets.is_empty() {
        return Ok(Allocation {
            targets,
            uncovered_weight: 1.0,
            status: "missing_crosswalk",
        });
    }
    targets.sort_by(|a, b| a.0.cmp(&b.0));
    ensure!(
        targets.windows(2).all(|w| w[0].0 != w[1].0),
        "duplicate selected crosswalk target"
    );
    let residual = uncovered.unwrap();
    ensure!(
        (targets.iter().map(|t| t.1).sum::<f64>() + residual - 1.0).abs() <= 1e-8,
        "selected crosswalk weights and residual must conserve source mass"
    );
    Ok(Allocation {
        targets,
        uncovered_weight: residual,
        status: "declared_crosswalk",
    })
}

fn context_rows(ctx: &Context, table: &str, area: &AreaKey, fields: &Value) -> Vec<Value> {
    let mut found: Vec<_> = contracts::rows(&ctx.bundle, table)
        .iter()
        .filter(|r| {
            area.matches(r)
                && fields
                    .as_object()
                    .unwrap()
                    .iter()
                    .all(|(k, v)| r.get(k) == Some(v))
        })
        .cloned()
        .collect();
    found.sort_by_cached_key(Value::to_string);
    found
}

fn period_context(ctx: &Context, table: &str, area: &AreaKey, period: Option<&str>) -> Value {
    let Some(period) = period else {
        return json!({"status":"not_requested","requested_reference_period":null,"rows":[]});
    };
    let found = context_rows(ctx, table, area, &json!({"reference_period":period}));
    json!({"status":if found.is_empty(){"unavailable"}else{"available"},"requested_reference_period":period,"rows":found,"availability_basis":"Source rows at exact requested area and period; individual measure statuses are unchanged"})
}

fn native_context(
    ctx: &Context,
    area: &AreaKey,
    selection: Option<&ContextSelection>,
) -> Result<Value> {
    let fallback = ContextSelection::default();
    let selection = selection.unwrap_or(&fallback);
    let mut covariates = Vec::new();
    for selector in &selection.covariates {
        let fields = serde_json::to_value(selector)?;
        let found = context_rows(ctx, "covariate", area, &fields);
        covariates.push(json!({"selector":selector,"status":if found.is_empty(){"unavailable"}else{"available"},"rows":found}));
    }
    let mut classifications = Vec::new();
    for selector in &selection.classifications {
        let fields = serde_json::to_value(selector)?;
        let found = context_rows(ctx, "classification", area, &fields);
        classifications.push(json!({"selector":selector,"status":if found.is_empty(){"unavailable"}else{"available"},"rows":found}));
    }
    Ok(
        json!({"workforce":period_context(ctx,"workforce_area",area,selection.workforce_reference_period.as_deref()),
        "service_use":period_context(ctx,"service_use_area",area,selection.service_use_reference_period.as_deref()),
        "classifications":classifications,"covariates":covariates,"allocation":"No context measure is spatially allocated; exact native output-area identity only"}),
    )
}

fn population_values(c: &Counts) -> [(&'static str, f64); 13] {
    [
        ("total_population", c.total),
        ("finite_route_evaluable_population", c.finite_route),
        ("joint_evaluable_population", c.joint_evaluable),
        ("joint_flagged_population", c.flagged),
        ("travel_only_population", c.travel_only),
        ("coverage_only_population", c.coverage_only),
        ("neither_population", c.neither),
        ("unknown_population", c.unknown),
        ("unreachable_population", c.unreachable),
        ("unknown_route_population", c.unknown_route),
        ("unknown_coverage_population", c.unknown_coverage),
        ("travel_concern_population", c.travel_concern),
        ("coverage_concern_population", c.coverage_concern),
    ]
}

#[derive(Default)]
struct Group {
    contributions: Vec<Contribution>,
    partial_known_population: f64,
    missing_population_statuses: BTreeSet<String>,
    route_counts: BTreeMap<String, usize>,
    coverage_counts: BTreeMap<String, usize>,
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p = parameters(&ctx.job.parameters)?;
    let settings = scientific_settings(&p)?;
    let scenario_hash = sha256_bytes(&serde_json::to_vec(&settings)?);
    let protocol_binding = bind_protocol(ctx, &p, &settings)?;
    let as_of = date(&p.as_of_date)?;
    let mut selected: Vec<_> = contracts::rows(&ctx.bundle, "care_origin")
        .iter()
        .filter(|r| {
            r["origin_method"] == p.origin_method
                && r["population_basis"] == p.population_basis
                && r["population_concept"] == p.population_concept
                && r["reference_period"] == p.reference_period
                && p.origin_run_id.as_ref().is_none_or(|id| r["run_id"] == *id)
        })
        .cloned()
        .collect();
    ensure!(
        !selected.is_empty(),
        "no care_origin matches the population method/basis/period selection"
    );
    selected.sort_by_cached_key(|r| r["origin_id"].to_string());
    let origin_runs: BTreeSet<_> = selected
        .iter()
        .map(|r| r["run_id"].as_str().unwrap().to_string())
        .collect();
    ensure!(
        origin_runs.len() == 1,
        "multiple origin runs match; specify origin_run_id"
    );
    let origin_run = origin_runs.first().unwrap().clone();
    let origins: Vec<_> = selected
        .iter()
        .map(|r| {
            Ok(Origin {
                id: r["origin_id"]
                    .as_str()
                    .context("origin_id required")?
                    .into(),
                area: AreaKey::read(r)?,
                population: known_measure(r, "population", "population_status"),
                population_status: r["population_status"].as_str().unwrap().into(),
                geometry: r["geometry"]
                    .as_str()
                    .context("origin geometry required")?
                    .into(),
            })
        })
        .collect::<Result<_>>()?;
    let facilities = contracts::rows(&ctx.bundle, "facility");
    let mut eligible = Vec::new();
    let mut facility_excluded = BTreeMap::new();
    let mut eligible_versions = Vec::new();
    for selection in &p.facility_versions {
        let row = facilities
            .iter()
            .find(|r| {
                r["facility_id"] == selection.facility_id
                    && r["facility_version"] == selection.facility_version
            })
            .context("selected facility version was not admitted")?;
        if let Some(reason) = facility_exclusion(row, &p, as_of)? {
            increment(&mut facility_excluded, reason);
        } else {
            eligible.push(selection.clone());
            eligible_versions.push(json!({"facility_id":selection.facility_id,"facility_version":selection.facility_version,
                "operational_status":row["operational_status"],"hours_status":row["hours_status"],"verification_date":row["verification_date"]}));
        }
    }
    let mut route_index = BTreeMap::new();
    let mut closure_sets = BTreeSet::new();
    let mut incompatible_routes = 0;
    let origin_ids: BTreeSet<_> = origins.iter().map(|o| o.id.as_str()).collect();
    for row in contracts::rows(&ctx.bundle, "route_time") {
        if row["graph_version"] != p.graph_version
            || row["profile_hash"] != p.profile_hash
            || row["scenario_id"] != p.route_scenario_id
        {
            incompatible_routes += 1;
            continue;
        }
        let key = (
            row["origin_id"].as_str().unwrap().to_string(),
            row["facility_id"].as_str().unwrap().to_string(),
            row["facility_version"].as_str().unwrap().to_string(),
        );
        if origin_ids.contains(key.0.as_str())
            && eligible
                .iter()
                .any(|f| f.facility_id == key.1 && f.facility_version == key.2)
        {
            closure_sets.insert(row["closure_set_hash"].to_string());
            ensure!(
                route_index.insert(key, row.clone()).is_none(),
                "duplicate exact route identity"
            );
        }
    }
    ensure!(
        closure_sets.len() <= 1,
        "selected route scenario contains inconsistent closure sets"
    );
    let (coverage, coverage_summary) = coverage_at_origins(ctx, &origins, &p, as_of)?;
    let mut areas = BTreeMap::new();
    for row in contracts::rows(&ctx.bundle, "area") {
        areas.insert(AreaKey::read(row)?, row.clone());
    }
    let mut allocations = BTreeMap::new();
    for origin in &origins {
        if !allocations.contains_key(&origin.area) {
            allocations.insert(origin.area.clone(), allocation(ctx, &origin.area, &p)?);
        }
    }
    let mut groups: BTreeMap<AreaKey, Group> = BTreeMap::new();
    let mut route_counts = BTreeMap::new();
    let mut route_problems = BTreeMap::new();
    let mut audit = Vec::new();
    let mut known_population = 0.0;
    let mut allocated_population = 0.0;
    let mut uncovered_population = 0.0;
    let mut unknown_population_origins = 0;
    let mut unallocated_origins = 0;
    for origin in &origins {
        let mut candidate_states = Vec::new();
        let mut problems = BTreeMap::new();
        for facility in &eligible {
            let key = (
                origin.id.clone(),
                facility.facility_id.clone(),
                facility.facility_version.clone(),
            );
            let (state, problem) = route_state(route_index.get(&key), p.max_snap_distance_m);
            candidate_states.push(state);
            if let Some(reason) = problem {
                increment(&mut problems, reason);
                increment(&mut route_problems, reason);
            }
        }
        let route = minimum_route(&candidate_states);
        increment(&mut route_counts, route_name(route));
        if eligible.is_empty() {
            increment(&mut problems, "no_eligible_facilities");
        }
        let c = &coverage[&origin.id];
        let allocation = &allocations[&origin.area];
        if allocation.targets.iter().all(|(_, weight)| *weight == 0.0) {
            unallocated_origins += 1;
        }
        if let Some(population) = origin.population {
            known_population += population;
            uncovered_population += population * allocation.uncovered_weight;
        } else {
            unknown_population_origins += 1;
        }
        for (target, weight) in &allocation.targets {
            if *weight == 0.0 {
                continue;
            }
            ensure!(
                areas.contains_key(target),
                "crosswalk target area was not admitted"
            );
            let group = groups.entry(target.clone()).or_default();
            let population = origin.population.map(|v| v * weight);
            if let Some(population) = population {
                group.partial_known_population += population;
                allocated_population += population;
            } else {
                group
                    .missing_population_statuses
                    .insert(origin.population_status.clone());
            }
            group.contributions.push(Contribution {
                population,
                route,
                coverage_concern: c.concern,
            });
            increment(&mut group.route_counts, route_name(route));
            increment(
                &mut group.coverage_counts,
                c.reason.as_deref().unwrap_or("explicit_standard_tier"),
            );
        }
        audit.push(json!({"origin_id":origin.id,"native_area":origin.area,"population":origin.population,"population_status":origin.population_status,
            "route_status":route_name(route),"duration_s":match route{RouteState::Finite(v)=>Some(v),_=>None},"route_problem_counts":problems,
            "coverage_tier":c.tier,"coverage_concern":c.concern,"coverage_unknown_reason":c.reason}));
    }
    ensure!(
        known_population.is_finite()
            && allocated_population.is_finite()
            && uncovered_population.is_finite(),
        "population accumulation overflow"
    );
    ensure!(
        (allocated_population + uncovered_population - known_population).abs()
            <= 1e-8 * known_population.max(1.0),
        "population allocation failed mass conservation"
    );
    ensure!(
        !groups.is_empty(),
        "no origins have supported target-area allocation"
    );
    let mut output = Vec::new();
    let mut group_details = Vec::new();
    for (area, group) in &groups {
        let summary = summarize(&group.contributions, p.threshold_s as f64);
        let mut row = ctx.row("care_access", None)?;
        for (key,value) in json!({"area_type":area.area_type,"area_code":area.area_code,"geography_version":area.geography_version,
            "population_concept":p.population_concept,"population_basis":p.population_basis,"reference_period":p.reference_period,
            "access_id":sha256_bytes(&serde_json::to_vec(&json!([ctx.run_id,area,scenario_hash]))?),"scenario_id":p.scenario_id,"scenario_hash":scenario_hash,
            "service_type":p.service_type,"facility_scope":p.facility_scope,"as_of_date":p.as_of_date,"threshold_s":p.threshold_s,
            "coverage_definition":p.coverage_definition,"coverage_source_release_id":p.coverage_selection.as_ref().map(|s|&s.source_release_id),
            "coverage_scope":coverage_summary["coverage_scope"],"coverage_regime":coverage_summary["coverage_regime"],
            "route_profile_hash":p.profile_hash,"graph_version":p.graph_version,"route_scenario_id":p.route_scenario_id,"origin_method":p.origin_method,
            "unknown_population_origins":summary.unknown_population_origins,"geometry":areas[area]["geometry"]}).as_object().unwrap() { row.insert(key.clone(),value.clone()); }
        if let Some(counts) = &summary.counts {
            row.insert("population_status".into(), json!("estimated"));
            for (name, value) in population_values(counts) {
                ensure!(value.is_finite(), "population accumulation overflow");
                row.insert(name.into(), json!(value));
            }
            for (name, value) in [
                ("joint_fraction_evaluable", counts.conditional_fraction()),
                ("joint_fraction_total", counts.total_fraction()),
            ] {
                row.insert(name.into(), json!(value));
                row.insert(
                    format!("{name}_status"),
                    json!(if value.is_some() {
                        "estimated"
                    } else {
                        "not_applicable"
                    }),
                );
            }
        } else {
            let status = if group.missing_population_statuses.len() == 1 {
                group.missing_population_statuses.first().unwrap().as_str()
            } else {
                "unknown"
            };
            row.insert("population_status".into(), json!(status));
            for (name, _) in population_values(&Counts::default()) {
                row.insert(name.into(), Value::Null);
            }
            for name in ["joint_fraction_evaluable", "joint_fraction_total"] {
                row.insert(name.into(), Value::Null);
                row.insert(format!("{name}_status"), json!("unknown"));
            }
        }
        output.push(Value::Object(row));
        group_details.push(json!({"area_type":area.area_type,"area_code":area.area_code,"geography_version":area.geography_version,
            "origin_count":group.contributions.len(),"partial_known_population":group.partial_known_population,
            "partial_known_population_status":if summary.counts.is_some(){"complete_for_selected_origins"}else{"partial_known_mass_only"},
            "unknown_population_origins":summary.unknown_population_origins,"missing_population_statuses":group.missing_population_statuses,
            "route_counts":group.route_counts,"coverage_counts":group.coverage_counts,"context":native_context(ctx,area,p.context.as_ref())?}));
    }
    let mut controls = settings.clone();
    controls.as_object_mut().unwrap().remove("scenario_id");
    controls.as_object_mut().unwrap().remove("threshold_s");
    let mut dependencies: Vec<_> = ctx
        .job
        .dependencies
        .iter()
        .map(|d| d.sha256.clone())
        .collect();
    dependencies.sort();
    let mut sources:Vec<_>=contracts::rows(&ctx.bundle,"source_release").iter().map(|s|json!({"source_release_id":s["source_release_id"],"sha256":s["sha256"],"terms_sha256":s["terms_sha256"]})).collect();
    sources.sort_by_cached_key(Value::to_string);
    let comparison_identity = sha256_bytes(&serde_json::to_vec(
        &json!({"scientific_controls":controls,"dependencies":dependencies,"sources":sources,"origin_run_id":origin_run}),
    )?);
    fs::write(
        ctx.output.join("care-origin-diagnostics.json"),
        serde_json::to_vec_pretty(&audit)?,
    )?;
    ctx.write_table("care_access", output)?;
    Ok(
        json!({"method":"predicted_joint_care_access_concern","normalized_parameters":settings,"scenario_hash":scenario_hash,"comparison_identity":comparison_identity,
        "protocol_binding":protocol_binding,"facility_selection":{"requested_count":p.facility_versions.len(),"eligible_count":eligible.len(),"excluded_counts":facility_excluded,"eligible_versions":eligible_versions,"national_service_completeness":false,"validity_interval":"valid_from inclusive; valid_to exclusive; null boundaries do not certify current service"},
        "origins":{"count":origins.len(),"run_id":origin_run,"partial_known_population":known_population,"unknown_population_origins":unknown_population_origins,"population_mass_status":if unknown_population_origins>0{"partial_known_mass_only"}else{"complete_for_selected_origins"},"diagnostic_artifact":"care-origin-diagnostics.json"},
        "route_summary":{"origin_counts":route_counts,"candidate_route_problem_counts":route_problems,"incompatible_route_rows_ignored":incompatible_routes,"selected_exact_routes":route_index.len(),"no_eligible_facilities":eligible.is_empty(),"closure_sets":closure_sets},
        "coverage_summary":coverage_summary,"allocation":{"target_area_type":p.target_area_type,"target_geography_version":p.target_geography_version,"weight_basis":p.crosswalk_weight_basis,"reference_period":p.crosswalk_reference_period,
            "input_known_population":known_population,"allocated_known_population":allocated_population,"uncovered_known_population":uncovered_population,"unknown_population_origins":unknown_population_origins,"unallocated_origins":unallocated_origins,
            "sources":allocations.iter().map(|(a,v)|json!({"area":a,"status":v.status,"uncovered_weight":v.uncovered_weight,"targets":v.targets.iter().map(|(target,w)|json!({"area":target,"weight":w})).collect::<Vec<_>>()})).collect::<Vec<_>>()},
        "groups":group_details,"limitations":["Modelled car travel to the explicitly selected service versions; no appointment, capability or emergency-response guarantee.","Hospital-only or synthetic service selection is source-bounded, not complete primary-care or pharmacy access.","Unknown candidate routes prevent a known minimum; known unreachable origins remain separate from unknown support.","Only explicit compatible ACMA standard tiers support predicted concern; legacy maps, absent polygons and conflicting tiers remain unknown.","Reported not_marked_closed is a source snapshot, not an independently verified open service; unknown verification and hours remain unknown.","Representative population points and declared crosswalk weights are modelling assumptions; they do not locate households or allocate nonlinear contextual rates."]}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(actual: f64, expected: f64) {
        assert!((actual - expected).abs() < 1e-10, "{actual} != {expected}");
    }

    fn four_origins() -> Vec<Contribution> {
        vec![
            Contribution {
                population: Some(40.0),
                route: RouteState::Finite(900.0),
                coverage_concern: Some(false),
            },
            Contribution {
                population: Some(30.0),
                route: RouteState::Finite(2700.0),
                coverage_concern: Some(true),
            },
            Contribution {
                population: Some(20.0),
                route: RouteState::Finite(4500.0),
                coverage_concern: Some(true),
            },
            Contribution {
                population: Some(30.0),
                route: RouteState::Unknown,
                coverage_concern: None,
            },
        ]
    }

    #[test]
    fn independent_120_person_partition_and_threshold_sensitivity() {
        let c = summarize(&four_origins(), 1800.0).counts.unwrap();
        close(c.total, 120.0);
        close(c.finite_route, 90.0);
        close(c.joint_evaluable, 90.0);
        close(c.flagged, 50.0);
        close(c.neither, 40.0);
        close(c.unknown, 30.0);
        close(c.unreachable, 0.0);
        close(c.conditional_fraction().unwrap(), 50.0 / 90.0);
        close(c.total_fraction().unwrap(), 50.0 / 120.0);
        let c60 = summarize(&four_origins(), 3600.0).counts.unwrap();
        close(c60.flagged, 20.0);
        close(c60.unknown, 30.0);
        close(c60.coverage_only, 30.0);
    }

    #[test]
    fn strict_threshold_equalities_are_not_concern() {
        for (duration, threshold, expected) in [
            (1800.0, 1800.0, 0.0),
            (1801.0, 1800.0, 1.0),
            (3600.0, 3600.0, 0.0),
            (3601.0, 3600.0, 1.0),
        ] {
            let c = summarize(
                &[Contribution {
                    population: Some(1.0),
                    route: RouteState::Finite(duration),
                    coverage_concern: Some(true),
                }],
                threshold,
            )
            .counts
            .unwrap();
            close(c.flagged, expected);
        }
    }

    #[test]
    fn unreachable_is_separate_even_when_coverage_is_unknown() {
        let c = summarize(
            &[Contribution {
                population: Some(10.0),
                route: RouteState::Unreachable,
                coverage_concern: None,
            }],
            1800.0,
        )
        .counts
        .unwrap();
        close(c.unreachable, 10.0);
        close(c.unknown, 0.0);
        close(c.unknown_route, 0.0);
        close(c.unknown_coverage, 10.0);
        close(c.finite_route, 0.0);
        assert_eq!(c.conditional_fraction(), None);
        assert_eq!(c.total_fraction(), Some(0.0));
    }

    #[test]
    fn missing_population_suppresses_all_population_measures() {
        let mut input = four_origins();
        input[0].population = None;
        let s = summarize(&input, 1800.0);
        assert!(s.counts.is_none());
        assert_eq!(s.unknown_population_origins, 1);
    }

    #[test]
    fn a_missing_competitor_prevents_a_known_minimum() {
        assert_eq!(minimum_route(&[]), RouteState::Unknown);
        assert_eq!(
            minimum_route(&[RouteState::Finite(900.0), RouteState::Unknown]),
            RouteState::Unknown
        );
        assert_eq!(
            minimum_route(&[
                RouteState::Finite(1200.0),
                RouteState::Unreachable,
                RouteState::Finite(900.0),
            ]),
            RouteState::Finite(900.0)
        );
        assert_eq!(
            minimum_route(&[RouteState::Unreachable, RouteState::Unreachable]),
            RouteState::Unreachable
        );
    }

    #[test]
    fn explicit_tiers_are_not_promoted_from_absence_or_conflict() {
        assert_eq!(tier_concern(&[], false), None);
        assert_eq!(tier_concern(&[None], false), None);
        assert_eq!(tier_concern(&[Some("good"), Some("basic")], false), None);
        assert_eq!(
            tier_concern(&[Some("basic"), Some("basic")], false),
            Some(true)
        );
        assert_eq!(tier_concern(&[Some("no_coverage")], false), Some(true));
        assert_eq!(tier_concern(&[Some("moderate")], false), Some(false));
        assert_eq!(tier_concern(&[Some("moderate")], true), Some(true));
    }

    #[test]
    fn declared_crosswalk_weights_conserve_100_people() {
        let counts: Vec<_> = [0.6, 0.4]
            .iter()
            .map(|weight| {
                summarize(
                    &[Contribution {
                        population: Some(100.0 * weight),
                        route: RouteState::Finite(2700.0),
                        coverage_concern: Some(true),
                    }],
                    1800.0,
                )
                .counts
                .unwrap()
            })
            .collect();
        close(counts[0].total, 60.0);
        close(counts[1].total, 40.0);
        close(counts.iter().map(|c| c.total).sum(), 100.0);
        close(counts.iter().map(|c| c.flagged).sum(), 100.0);
    }
}
