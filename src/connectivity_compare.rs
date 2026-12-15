//! Bounded native-support comparisons, with distinct statistical denominators.
//!
//! GEOS/PROJ through pinned DuckDB Spatial own geometry operations. Individual
//! sampling uncertainty uses declared clusters, ChaCha12 and statrs type-8
//! quantiles; a tile mean never becomes a set of individual test outcomes.
use crate::contracts;
use crate::runtime::{Context, sha256_bytes, sql_literal};
use anyhow::{Context as _, Result, bail, ensure};
use chrono::{DateTime, NaiveDate};
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha12Rng;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use statrs::statistics::{Data, OrderStatistics};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
};

const METHOD: &str = "native_support_comparison_v1";
const REASONS: [&str; 9] = [
    "duplicate",
    "unsupported_support",
    "time_mismatch",
    "network_mismatch",
    "technology_mismatch",
    "setting_mismatch",
    "regime_mismatch",
    "incompatible_latency",
    "not_predicted_covered",
];
const METRICS: [&str; 4] = [
    "observed_test_failure_fraction",
    "mean_tile_threshold_flag",
    "population_weighted_screening_exposure",
    "audit_nonalignment_length",
];

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Network {
    scope: String,
    operator_id: Option<String>,
    host_network_id: Option<String>,
    brand_id: Option<String>,
    footprint_id: Option<String>,
    network_sharing_group: Option<String>,
    technology: Option<String>,
    technology_mode: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Coverage {
    source_release_id: String,
    coverage_regime: String,
    model_id: String,
    map_reference_date: String,
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Scenario {
    threshold_scenario: Value,
    max_time_gap_days: u64,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Uncertainty {
    method: String,
    replicates: Option<usize>,
    confidence_level: Option<f64>,
    seed: Option<u64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Population {
    area_type: String,
    geography_version: String,
    population_concept: String,
    reference_period: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Covariate {
    variable_id: String,
    reference_period: String,
    definition_version: String,
    stratum_id: String,
}

fn minimum_default() -> usize {
    20
}
fn irsd_default() -> String {
    "IRSD_NATIONAL_DECILE".into()
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    analysis_protocol_sha256: Option<String>,
    observation_source_release_id: String,
    evidence_kind: String,
    area_type: String,
    geography_version: String,
    area_codes: Vec<String>,
    observed_start: String,
    observed_end: String,
    setting: String,
    network: Network,
    coverage: Option<Coverage>,
    metrics: Vec<String>,
    scenarios: Vec<Scenario>,
    #[serde(default = "minimum_default")]
    minimum_independent_units: usize,
    uncertainty: Uncertainty,
    population: Option<Population>,
    mmm_version: Option<String>,
    irsd_version: Option<String>,
    #[serde(default = "irsd_default")]
    irsd_classification_id: String,
    #[serde(default)]
    context_covariates: Vec<Covariate>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AuditCategory {
    source_release_id: String,
    source_record_id: String,
    metric_support_id: String,
    category: String,
}

#[derive(Clone)]
struct Observation {
    row: Value,
    index: usize,
}

#[derive(Clone)]
struct Eligible {
    index: usize,
    failed: Option<bool>,
}

fn declared_independent_cluster(row: &Value) -> Option<&str> {
    // Grouping labels can exist while independence is explicitly unresolved.
    // Only the qualified individual-record declaration (one observed unit)
    // permits counting distinct independent clusters. Estimated/unknown unit
    // counts retain their uncertainty instead of being overridden by a label.
    if row["n_independent_units"] == 1 && row["n_independent_units_status"] == "observed" {
        row["cluster_id"].as_str()
    } else {
        None
    }
}

fn key(row: &Value) -> String {
    serde_json::to_string(&json!([
        row["source_release_id"],
        row["source_record_id"],
        row["metric_support_id"]
    ]))
    .expect("JSON identity")
}

fn area_key(row: &Value) -> String {
    format!(
        "{}:{}@{}",
        row["area_type"].as_str().unwrap(),
        row["area_code"].as_str().unwrap(),
        row["geography_version"].as_str().unwrap()
    )
}

fn measure(row: &mut Map<String, Value>, field: &str, status: &str, value: Option<f64>) {
    row.insert(field.into(), json!(value));
    row.insert(
        status.into(),
        json!(if value.is_some() {
            "estimated"
        } else {
            "unknown"
        }),
    );
}

fn count(row: &mut Map<String, Value>, field: &str, value: Option<usize>) {
    row.insert(field.into(), json!(value));
    row.insert(
        format!("{field}_status"),
        json!(if value.is_some() {
            "observed"
        } else {
            "unknown"
        }),
    );
}

fn utc(value: &str) -> Result<DateTime<chrono::FixedOffset>> {
    let parsed = DateTime::parse_from_rfc3339(value).context("invalid UTC instant")?;
    ensure!(
        parsed.offset().local_minus_utc() == 0 && value.ends_with('Z'),
        "comparison times must use UTC Z"
    );
    Ok(parsed)
}

fn validate_parameters(p: &Parameters) -> Result<()> {
    if let Some(hash) = &p.analysis_protocol_sha256 {
        ensure!(
            hash.len() == 64
                && hash
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
            "analysis_protocol_sha256 must be lowercase SHA256 metadata"
        );
    }
    ensure!(
        ["individual_test", "tile_aggregate", "road_segment"].contains(&p.evidence_kind.as_str()),
        "unsupported native support: regional/location-only data cannot create fine observation evidence"
    );
    ensure!(
        !p.area_codes.is_empty() && p.area_codes.len() <= 1000,
        "area selection requires 1..1000 codes"
    );
    ensure!(
        p.area_codes.iter().collect::<BTreeSet<_>>().len() == p.area_codes.len(),
        "duplicate selected area code"
    );
    ensure!(
        utc(&p.observed_start)? < utc(&p.observed_end)?,
        "empty comparison time interval"
    );
    ensure!(
        ["outdoor", "in_vehicle", "indoor", "unknown"].contains(&p.setting.as_str()),
        "invalid setting"
    );
    ensure!(
        ["network_agnostic", "operator", "host_network", "footprint"]
            .contains(&p.network.scope.as_str()),
        "invalid network scope"
    );
    let carrier = p.network.scope != "network_agnostic";
    if carrier {
        ensure!(
            p.coverage.is_some(),
            "carrier comparison requires an explicitly pinned coverage map"
        );
        ensure!(
            p.network.operator_id.is_some()
                && p.network.host_network_id.is_some()
                && p.network.footprint_id.is_some()
                && p.network
                    .technology
                    .as_ref()
                    .is_some_and(|t| t != "unknown"),
            "carrier comparison requires known operator, host, footprint and technology"
        );
        ensure!(
            p.setting != "unknown",
            "carrier comparison requires a known measurement setting"
        );
        ensure!(
            p.network.technology_mode.is_none(),
            "unsupported technology mode: shared coverage has no independently qualified SA/NSA field"
        );
    } else {
        ensure!(
            p.coverage.is_none(),
            "network-agnostic screening cannot be assigned a carrier coverage map"
        );
        ensure!(
            [
                &p.network.operator_id,
                &p.network.host_network_id,
                &p.network.brand_id,
                &p.network.footprint_id,
                &p.network.network_sharing_group
            ]
            .iter()
            .all(|v| v.is_none()),
            "network-agnostic scope must not claim carrier identities"
        );
    }
    if let Some(c) = &p.coverage {
        ensure!(
            ["carrier_legacy", "acma_2026"].contains(&c.coverage_regime.as_str()),
            "coverage regime must be documented, not unknown"
        );
        NaiveDate::parse_from_str(&c.map_reference_date, "%Y-%m-%d")
            .context("invalid map reference date")?;
        ensure!(!c.model_id.trim().is_empty(), "map model is required");
    }
    ensure!(
        !p.metrics.is_empty()
            && p.metrics.len() <= 4
            && p.metrics.iter().collect::<BTreeSet<_>>().len() == p.metrics.len(),
        "metrics must be nonempty and unique"
    );
    for m in &p.metrics {
        ensure!(METRICS.contains(&m.as_str()), "unknown metric {m}");
        ensure!(
            match m.as_str() {
                "observed_test_failure_fraction" => p.evidence_kind == "individual_test",
                "mean_tile_threshold_flag" | "population_weighted_screening_exposure" =>
                    p.evidence_kind == "tile_aggregate",
                "audit_nonalignment_length" => p.evidence_kind == "road_segment",
                _ => false,
            },
            "metric {m} is incompatible with native evidence kind"
        );
    }
    ensure!(
        !p.metrics.iter().any(|m| m == METRICS[0]) || p.coverage.is_some(),
        "observed_test_failure_fraction requires matched predicted-covered support; map-free individual fractions need a distinct unimplemented estimand"
    );
    ensure!(
        p.minimum_independent_units >= 2 && p.minimum_independent_units <= 10000,
        "minimum_independent_units must be 2..10000; default is 20"
    );
    match p.uncertainty.method.as_str() {
        "none" => ensure!(
            p.uncertainty.replicates.is_none()
                && p.uncertainty.confidence_level.is_none()
                && p.uncertainty.seed.is_none(),
            "unused uncertainty parameters must be absent/null"
        ),
        "cluster_bootstrap" => {
            ensure!(
                p.uncertainty
                    .replicates
                    .is_some_and(|b| (1000..=100000).contains(&b)),
                "bootstrap replicates must be 1000..100000"
            );
            ensure!(
                p.uncertainty
                    .confidence_level
                    .is_some_and(|x| x.is_finite() && x > 0.0 && x < 1.0)
                    && p.uncertainty.seed.is_some(),
                "bootstrap confidence and explicit seed are required"
            );
        }
        _ => bail!("unsupported uncertainty method"),
    }
    ensure!(
        !p.scenarios.is_empty() && p.scenarios.len() <= 32,
        "declare 1..32 scenarios before computation"
    );
    let mut hashes = BTreeSet::new();
    let schema = json!({"$ref":"#/$defs/connectivity_threshold_scenario","$defs":contracts::schema()["$defs"]});
    let validator = jsonschema::validator_for(&schema)?;
    for s in &p.scenarios {
        ensure!(
            validator.is_valid(&s.threshold_scenario),
            "invalid threshold scenario contract"
        );
        ensure!(
            hashes.insert(sha256_bytes(&serde_json::to_vec(&s.threshold_scenario)?)),
            "duplicate threshold scenario: time sensitivities require distinct predeclared scenario IDs"
        );
        ensure!(
            s.max_time_gap_days <= 3660,
            "time-gap policy exceeds bounded supported interval"
        );
        ensure!(
            (s.threshold_scenario["interpretation"] == "not_applicable")
                == (p.evidence_kind == "road_segment"),
            "audit categories and performance threshold scenarios are distinct"
        );
    }
    if p.metrics.iter().any(|m| m == METRICS[2]) {
        let pop = p
            .population
            .as_ref()
            .context("population weighting requires a declared population vintage and concept")?;
        ensure!(
            pop.area_type == "MB",
            "population screening currently requires complete Mesh Block source support"
        );
    }
    ensure!(
        ["IRSD_NATIONAL_DECILE", "IRSD_STATE_DECILE"].contains(&p.irsd_classification_id.as_str()),
        "IRSD national/state deciles must remain distinct"
    );
    Ok(())
}

fn geometry_table(ctx: &Context, name: &str, rows: Vec<Value>) -> Result<()> {
    // All names are fixed module constants, all external paths are SQL literals.
    let path = ctx.output.join(format!("{name}-geometry.json"));
    fs::write(&path, serde_json::to_vec(&rows)?)?;
    if rows.is_empty() {
        return ctx.execute(&format!(
            "CREATE TABLE {name}(idx BIGINT,geometry VARCHAR,g GEOMETRY,p GEOMETRY);"
        ));
    }
    ctx.execute(&format!("CREATE TABLE {name} AS SELECT *,ST_Transform(g,'EPSG:7844','EPSG:9473',always_xy:=true) p FROM (SELECT *,CASE WHEN geometry IS NULL THEN NULL ELSE ST_GeomFromWKB(from_hex(geometry)) END g FROM read_json({},format='array',columns={{idx:'BIGINT',geometry:'VARCHAR'}}));", sql_literal(&path.to_string_lossy())))
}

fn indexes(ids: &[usize]) -> String {
    if ids.is_empty() {
        "NULL".into()
    } else {
        ids.iter()
            .map(usize::to_string)
            .collect::<Vec<_>>()
            .join(",")
    }
}

fn union_expression(table: &str, ids: &[usize]) -> String {
    format!(
        "(SELECT coalesce(ST_Union_Agg(p),ST_GeomFromText('GEOMETRYCOLLECTION EMPTY')) FROM {table} WHERE idx IN ({}))",
        indexes(ids)
    )
}

fn same_area(row: &Value, area: &Value) -> bool {
    ["area_type", "area_code", "geography_version"]
        .iter()
        .all(|f| row[f] == area[f])
}

/// Context is joined only at the publisher's actual canonical area triple.
fn stratum(ctx: &Context, p: &Parameters, area: &Value) -> Result<(String, Value)> {
    let mut labels = Vec::new();
    let mut details = Vec::new();
    for (id, version) in [
        ("MMM", p.mmm_version.as_ref()),
        (p.irsd_classification_id.as_str(), p.irsd_version.as_ref()),
    ] {
        if let Some(version) = version {
            let rows = contracts::rows(&ctx.bundle, "classification")
                .iter()
                .filter(|r| {
                    same_area(r, area)
                        && r["classification_id"] == id
                        && r["classification_version"] == *version
                })
                .collect::<Vec<_>>();
            let class = if rows.len() == 1
                && rows[0]["assigned_weight"]
                    .as_f64()
                    .is_some_and(|w| (w - 1.0).abs() <= 1e-12)
            {
                rows[0]["class_code"].as_str().unwrap_or("unknown")
            } else if rows.len() > 1 {
                "mixed"
            } else {
                "unknown"
            };
            labels.push(format!("{id}:{version}={class}"));
            details.push(json!({"classification_id":id,"classification_version":version,"status":class,"rows":rows,"basis":"Exact area triple only; mixed assignments retained without invented individual classes"}));
        }
    }
    for spec in &p.context_covariates {
        let rows = contracts::rows(&ctx.bundle, "covariate")
            .iter()
            .filter(|r| {
                same_area(r, area)
                    && r["variable_id"] == spec.variable_id
                    && r["reference_period"] == spec.reference_period
                    && r["definition_version"] == spec.definition_version
                    && r["stratum_id"] == spec.stratum_id
            })
            .collect::<Vec<_>>();
        ensure!(rows.len() <= 1, "ambiguous native context covariate");
        details.push(json!({"variable_id":spec.variable_id,"definition_version":spec.definition_version,"reference_period":spec.reference_period,"stratum_id":spec.stratum_id,"status":if rows.is_empty(){"unavailable_at_exact_area"}else{"native_context"},"rows":rows}));
    }
    Ok((
        if labels.is_empty() {
            "all".into()
        } else {
            labels.join("|")
        },
        json!(details),
    ))
}

fn compare_network(row: &Value, network: &Network) -> bool {
    let fields = [
        ("operator_id", &network.operator_id),
        ("host_network_id", &network.host_network_id),
        ("brand_id", &network.brand_id),
        ("footprint_id", &network.footprint_id),
        ("network_sharing_group", &network.network_sharing_group),
    ];
    fields.iter().all(|(field, expected)| {
        expected
            .as_ref()
            .is_none_or(|s| row[*field].as_str() == Some(s.as_str()))
    })
}

fn compatible_setting(value: &Value, setting: &str) -> bool {
    value
        .as_str()
        .is_some_and(|s| s == setting || (s == "outdoor_ground_level" && setting == "outdoor"))
}

fn coverage_selection(
    p: &Parameters,
    coverage: &[Value],
) -> Result<(Vec<usize>, Option<&'static str>)> {
    let Some(c) = &p.coverage else {
        return Ok((Vec::new(), None));
    };
    ensure!(
        !coverage.is_empty(),
        "pinned coverage source has no admitted predictions"
    );
    let mut selected: Vec<usize> = (0..coverage.len()).collect();
    selected.retain(|i| {
        coverage[*i]["coverage_regime"] == c.coverage_regime
            && coverage[*i]["model_version"] == c.model_id
    });
    if selected.is_empty() {
        return Ok((selected, Some("regime_mismatch")));
    }
    selected.retain(|i| coverage[*i]["map_reference_date"] == c.map_reference_date);
    if selected.is_empty() {
        return Ok((selected, Some("time_mismatch")));
    }
    selected.retain(|i| compare_network(&coverage[*i], &p.network));
    if selected.is_empty() {
        return Ok((selected, Some("network_mismatch")));
    }
    selected.retain(|i| {
        p.network
            .technology
            .as_ref()
            .is_none_or(|t| coverage[*i]["technology"] == *t)
    });
    if selected.is_empty() {
        return Ok((selected, Some("technology_mismatch")));
    }
    selected.retain(|i| compatible_setting(&coverage[*i]["indoor_outdoor"], &p.setting));
    if selected.is_empty() {
        return Ok((selected, Some("setting_mismatch")));
    }
    selected.retain(|i| {
        coverage[*i]["standard_tier"] != "no_coverage" && coverage[*i]["service_type"] == "mobile"
    });
    let reason = if selected.is_empty() {
        Some("not_predicted_covered")
    } else {
        None
    };
    Ok((selected, reason))
}

fn verified_coverage_identity(p: &Parameters, coverage: &[Value]) -> Result<Value> {
    let Some(requested) = &p.coverage else {
        return Ok(Value::Null);
    };
    let mut tuples = BTreeMap::new();
    for row in coverage {
        let identity = json!({"coverage_regime":row["coverage_regime"],"map_model_id":row["model_version"],"map_reference_date":row["map_reference_date"]});
        if row["coverage_regime"] == requested.coverage_regime
            && row["model_version"] == requested.model_id
            && row["map_reference_date"] == requested.map_reference_date
        {
            return Ok(identity);
        }
        tuples.insert(serde_json::to_string(&identity)?, identity);
    }
    // An all-excluded mismatch may describe the single map actually admitted,
    // never relabel it using the requested (unavailable) metadata. Several
    // possible actual maps are ambiguous and therefore fail closed.
    ensure!(
        tuples.len() == 1,
        "requested coverage regime/model/date is absent and actual map identity is ambiguous or unavailable"
    );
    Ok(tuples.into_values().next().unwrap())
}

fn support_reason(row: &Value, p: &Parameters, s: &Scenario) -> Result<Option<&'static str>> {
    if row["evidence_kind"] != p.evidence_kind
        || row["geometry"].is_null()
        || row["access_mode"] != "mobile"
    {
        return Ok(Some("unsupported_support"));
    }
    match p.evidence_kind.as_str() {
        "individual_test"
            if row["statistic_kind"] != "individual"
                || row["joint_support"] != "same_test"
                || row["n_tests"] != 1 =>
        {
            return Ok(Some("unsupported_support"));
        }
        "tile_aggregate" if row["statistic_kind"] != "mean" => {
            return Ok(Some("unsupported_support"));
        }
        _ => {}
    }
    let (Some(start), Some(end)) = (row["observed_start"].as_str(), row["observed_end"].as_str())
    else {
        return Ok(Some("time_mismatch"));
    };
    let (start, end) = (utc(start)?, utc(end)?);
    if start < utc(&p.observed_start)? || end > utc(&p.observed_end)? || end <= start {
        return Ok(Some("time_mismatch"));
    }
    if p.evidence_kind == "tile_aggregate"
        && (start != utc(&p.observed_start)? || end != utc(&p.observed_end)?)
    {
        return Ok(Some("time_mismatch"));
    }
    if let Some(c) = &p.coverage {
        let date = NaiveDate::parse_from_str(&c.map_reference_date, "%Y-%m-%d")?
            .and_hms_opt(0, 0, 0)
            .unwrap()
            .and_utc();
        let gap = (start.timestamp() - date.timestamp())
            .abs()
            .max((end.timestamp() - date.timestamp()).abs());
        if gap > (s.max_time_gap_days as i64) * 86400 {
            return Ok(Some("time_mismatch"));
        }
    }
    if !compare_network(row, &p.network) {
        return Ok(Some("network_mismatch"));
    }
    if p.network
        .technology
        .as_ref()
        .is_some_and(|t| row["technology"] != *t)
        || p.network
            .technology_mode
            .as_ref()
            .is_some_and(|t| row["technology_mode"] != *t)
    {
        return Ok(Some("technology_mismatch"));
    }
    if row["setting"] != p.setting {
        return Ok(Some("setting_mismatch"));
    }
    if let Some(field) = s.threshold_scenario["latency_measure"].as_str() {
        // Missing selected latency stays unknown, including Ookla's absent RTT.
        // An explicitly loaded field declares its own context; it cannot be
        // substituted into an unloaded/source-default scenario.
        if !row[field].is_null() {
            let observed_context = if field.starts_with("loaded_") {
                "loaded"
            } else {
                row["latency_context"].as_str().unwrap_or("unknown")
            };
            if s.threshold_scenario["latency_context"] != observed_context
                || observed_context == "unknown"
            {
                return Ok(Some("incompatible_latency"));
            }
        }
    }
    Ok(None)
}

fn failure(row: &Value, scenario: &Value) -> Option<bool> {
    let upload = row["upload_mbps"].as_f64()?;
    let field = scenario["latency_measure"].as_str()?;
    let latency = row[field].as_f64()?;
    Some(
        upload < scenario["upload"]["threshold"].as_f64()?
            || latency > scenario["latency"]["threshold"].as_f64()?,
    )
}

fn bootstrap(clusters: &BTreeMap<String, (usize, usize)>, u: &Uncertainty) -> Result<(f64, f64)> {
    let pairs = clusters
        .values()
        .filter(|(_, n)| *n > 0)
        .copied()
        .collect::<Vec<_>>();
    ensure!(
        pairs.len() >= 2,
        "bootstrap needs at least two evaluated clusters"
    );
    ensure!(
        pairs
            .len()
            .checked_mul(u.replicates.context("missing replicates")?)
            .is_some_and(|n| n <= 20_000_000),
        "bootstrap exceeds bounded 20000000 cluster draws per result"
    );
    let mut rng = ChaCha12Rng::seed_from_u64(u.seed.context("missing seed")?);
    let mut values = Vec::with_capacity(u.replicates.context("missing replicates")?);
    for _ in 0..u.replicates.unwrap() {
        let (mut failures, mut evaluated) = (0_usize, 0_usize);
        for _ in 0..pairs.len() {
            let (f, n) = pairs[rng.random_range(0..pairs.len())];
            failures += f;
            evaluated += n;
        }
        values.push(failures as f64 / evaluated as f64);
    }
    // statrs 0.18.0 uses Hyndman-Fan type 8. This established order-statistic
    // implementation, not a locally invented interpolation, sets the endpoints.
    let mut values = Data::new(values);
    let alpha = (1.0 - u.confidence_level.unwrap()) / 2.0;
    Ok((values.quantile(alpha), values.quantile(1.0 - alpha)))
}

#[allow(clippy::too_many_arguments)]
fn base_row(
    ctx: &Context,
    p: &Parameters,
    s: &Scenario,
    area: &Value,
    observations: &[Observation],
    selected: &[usize],
    exclusions: &BTreeMap<String, usize>,
    stratum_id: &str,
    verified_coverage: &Value,
) -> Result<Map<String, Value>> {
    let mut row = ctx.row(
        "coverage_discrepancy",
        Some(&p.observation_source_release_id),
    )?;
    let first = &observations[0].row;
    for f in ["area_type", "area_code", "geography_version", "geometry"] {
        row.insert(f.into(), area[f].clone());
    }
    for f in ["method_id", "method_version"] {
        row.insert(f.into(), first[f].clone());
    }
    row.extend(json!({
        "observed_start":p.observed_start,"observed_end":p.observed_end,
        "threshold_scenario":s.threshold_scenario,"scenario_hash":sha256_bytes(&serde_json::to_vec(&s.threshold_scenario)?),
        "network_scope":p.network.scope,"network_scope_id":if p.network.scope=="network_agnostic"{"network_agnostic".to_string()}else{sha256_bytes(&serde_json::to_vec(&p.network)?)},
        "operator_id":p.network.operator_id,"host_network_id":p.network.host_network_id,"brand_id":p.network.brand_id,
        "footprint_id":p.network.footprint_id,"network_sharing_group":p.network.network_sharing_group,
        "technology":p.network.technology,"technology_mode":p.network.technology_mode,"setting":p.setting,
        "coverage_source_release_id":p.coverage.as_ref().map(|c|&c.source_release_id),
        "coverage_regime":if p.coverage.is_some(){verified_coverage["coverage_regime"].clone()}else{json!("unknown")},
        "map_model_id":verified_coverage["map_model_id"],"map_reference_date":verified_coverage["map_reference_date"],
        "stratum_id":stratum_id,"mmm_version":p.mmm_version,"irsd_version":p.irsd_version,
        "metric_support_id":format!("{}:{}",area_key(area),p.evidence_kind),
        "support_definition":"Eligible original supports inside the selected area; no representative individual probability follows from a tile mean or an area label.",
        "denominator_definition":"Eligible jointly evaluable support, unknown eligible support and excluded native rows are reported separately.",
        "exclusion_counts":exclusions,"max_time_gap_days":s.max_time_gap_days,
        "native_resolution_description":"Source-native support retained. Area grouping is reporting context, not increased measurement precision.",
        "observation_coverage_basis":"unknown","observation_coverage_definition":"Point sample counts do not identify the fraction of people or land observed.",
        "uncertainty_method":"none","uncertainty_status":"unavailable"
    }).as_object().unwrap().clone());
    count(&mut row, "n_observations", Some(selected.len()));
    let resolutions = selected
        .iter()
        .map(|i| observations[*i].row["native_resolution_m"].as_f64())
        .collect::<Option<Vec<_>>>();
    measure(
        &mut row,
        "native_resolution_m",
        "native_resolution_status",
        resolutions.and_then(|v| v.into_iter().reduce(f64::max)),
    );
    Ok(row)
}

fn complete_row(mut row: Map<String, Value>) -> Result<Value> {
    // Identity includes declared support/context/scenario, never the output path
    // or row iteration order. Run/source provenance remains independently bound.
    let mut identity = row.clone();
    for field in ["run_id", "discrepancy_id"] {
        identity.remove(field);
    }
    let id = sha256_bytes(&serde_json::to_vec(&identity)?);
    row.insert("discrepancy_id".into(), json!(id));
    Ok(Value::Object(row))
}

fn observation_footprint(
    ctx: &Context,
    p: &Parameters,
    area_index: usize,
    eligible: &[Eligible],
) -> Result<Value> {
    if p.evidence_kind != "tile_aggregate" {
        return Ok(
            json!({"fraction":null,"basis":"unknown","reason":"Point tests do not identify an area/population footprint; surveyed road length has no complete network denominator"}),
        );
    }
    let union = union_expression(
        "cmp_obs",
        &eligible.iter().map(|e| e.index).collect::<Vec<_>>(),
    );
    let result = ctx.query(&format!("SELECT ST_Area(p) selected_area_m2,ST_Area(ST_Intersection(p,{union})) observed_support_area_m2 FROM cmp_areas WHERE idx={area_index};"))?;
    let area = result[0]["selected_area_m2"]
        .as_f64()
        .context("selected area unavailable")?;
    let observed = result[0]["observed_support_area_m2"]
        .as_f64()
        .context("observed area unavailable")?;
    Ok(
        json!({"fraction":if area>0.0{Some((observed/area).clamp(0.0,1.0))}else{None},"basis":"land_area","selected_area_m2":area,"observed_support_area_m2":observed,
        "definition":"Fraction of the published reporting-area polygon area intersecting the union of admitted whole tile supports, including unknown selected performance. No separate land-only mask was acquired; this does not measure population, test prevalence or geographic precision."}),
    )
}

fn counts_for_support(
    row: &mut Map<String, Value>,
    observations: &[Observation],
    eligible: &[Eligible],
) -> Result<()> {
    let tests = eligible
        .iter()
        .map(|e| observations[e.index].row["n_tests"].as_u64())
        .collect::<Option<Vec<_>>>();
    let tests = tests
        .map(|v| {
            v.into_iter().try_fold(0_usize, |sum, n| {
                sum.checked_add(n as usize).context("test count overflow")
            })
        })
        .transpose()?;
    count(row, "n_tests", tests);
    // Device counts may overlap within/across tiles or periods. Only one native
    // record's publisher count can be carried without a disjointness contract.
    count(
        row,
        "n_devices",
        if eligible.len() == 1 {
            observations[eligible[0].index].row["n_devices"]
                .as_u64()
                .map(|n| n as usize)
        } else {
            None
        },
    );
    let clusters = eligible
        .iter()
        .map(|e| declared_independent_cluster(&observations[e.index].row))
        .collect::<Option<BTreeSet<_>>>();
    count(row, "n_independent_units", clusters.map(|c| c.len()));
    Ok(())
}

fn individual(
    mut row: Map<String, Value>,
    p: &Parameters,
    observations: &[Observation],
    eligible: &[Eligible],
) -> Result<(Value, Value)> {
    let failures = eligible.iter().filter(|e| e.failed == Some(true)).count();
    let evaluated = eligible.iter().filter(|e| e.failed.is_some()).count();
    let unknown = eligible.len() - evaluated;
    row.extend(json!({"metric_id":METRICS[0],"statistic_kind":"individual_fraction","unit":"fraction","denominator_unit":"tests"}).as_object().unwrap().clone());
    counts_for_support(&mut row, observations, eligible)?;
    for (field, n) in [
        ("numerator", failures),
        ("evaluated_denominator", evaluated),
        ("unknown_denominator", unknown),
        ("total_denominator", eligible.len()),
    ] {
        // Integer JSON values matter: the individual denominator contract does
        // not permit fractional test counts, even though storage is DOUBLE.
        row.insert(field.into(), json!(n));
        row.insert(format!("{field}_status"), json!("estimated"));
    }
    let mut clusters: BTreeMap<String, (usize, usize)> = BTreeMap::new();
    let known_clusters = eligible
        .iter()
        .all(|e| declared_independent_cluster(&observations[e.index].row).is_some());
    if known_clusters {
        for e in eligible {
            let pair = clusters
                .entry(
                    declared_independent_cluster(&observations[e.index].row)
                        .unwrap()
                        .into(),
                )
                .or_default();
            if let Some(failed) = e.failed {
                pair.0 += usize::from(failed);
                pair.1 += 1;
            }
        }
    }
    let evaluated_clusters = clusters.values().filter(|(_, n)| *n > 0).count();
    let enough = known_clusters && evaluated_clusters >= p.minimum_independent_units;
    measure(
        &mut row,
        "value",
        "value_status",
        if enough && evaluated > 0 {
            Some(failures as f64 / evaluated as f64)
        } else {
            None
        },
    );
    if known_clusters && !enough {
        row.insert(
            "uncertainty_status".into(),
            json!("insufficient_independent_support"),
        );
    }
    if enough && p.uncertainty.method == "cluster_bootstrap" {
        let (low, high) = bootstrap(&clusters, &p.uncertainty)?;
        row.insert("uncertainty_method".into(), json!("cluster_bootstrap"));
        row.insert("uncertainty_status".into(), json!("available"));
        measure(
            &mut row,
            "uncertainty_lower",
            "uncertainty_lower_status",
            Some(low),
        );
        measure(
            &mut row,
            "uncertainty_upper",
            "uncertainty_upper_status",
            Some(high),
        );
        measure(
            &mut row,
            "confidence_level",
            "confidence_level_status",
            p.uncertainty.confidence_level,
        );
    }
    let details = json!({"evaluated_clusters":evaluated_clusters,"all_declared_clusters":if known_clusters{Some(clusters.len())}else{None},
        "minimum_evaluated_independent_clusters":p.minimum_independent_units,"unknown_share_all_tests":if eligible.is_empty(){None}else{Some(unknown as f64/eligible.len() as f64)},
        "conditional_estimand":"Failures divided by jointly evaluable eligible individual tests; zero-evaluable clusters remain in unknown and total counts",
        "uncertainty":p.uncertainty,"independent_cluster_declaration_known":known_clusters,"independence_rule":"Each contributing individual record must declare one observed independent unit and a known cluster ID; a grouping label alone is insufficient"});
    Ok((complete_row(row)?, details))
}

fn tile(mut row: Map<String, Value>, observations: &[Observation], e: &Eligible) -> Result<Value> {
    let observation = &observations[e.index].row;
    row.extend(json!({"metric_id":METRICS[1],"statistic_kind":"tile_mean_flag","unit":"flag","denominator_unit":"supports",
        "metric_support_id":observation["metric_support_id"],"geometry":observation["geometry"],
        "observed_start":observation["observed_start"],"observed_end":observation["observed_end"],
        "support_definition":"Entire original native tile and period. The area key/classifications are selection context only; neither geometry nor mean is disaggregated.",
        "denominator_definition":"One published mean support, not its underlying tests. Marginal upload/latency means cannot identify individual joint outcomes.",
        "native_resolution_m":observation["native_resolution_m"],"native_resolution_status":observation["native_resolution_status"],
        "native_resolution_description":observation["native_resolution_description"],
        "observation_coverage_basis":"land_area","observation_coverage_definition":"The original observed aggregate covers its own native tile; this is not population coverage or completeness of testing.",
        "exclusion_counts":REASONS.iter().map(|r|(r.to_string(),0usize)).collect::<BTreeMap<_,_>>()
    }).as_object().unwrap().clone());
    count(&mut row, "n_observations", Some(1));
    counts_for_support(&mut row, observations, std::slice::from_ref(e))?;
    // Do not turn a tile's device count into independent samples even if a
    // source supplied a label resembling a single cluster.
    count(&mut row, "n_independent_units", None);
    for (field, number) in [
        ("numerator", usize::from(e.failed == Some(true))),
        ("evaluated_denominator", usize::from(e.failed.is_some())),
        ("unknown_denominator", usize::from(e.failed.is_none())),
        ("total_denominator", 1),
    ] {
        row.insert(field.into(), json!(number));
        row.insert(format!("{field}_status"), json!("estimated"));
    }
    row.insert("value".into(), json!(e.failed.map(usize::from)));
    row.insert(
        "value_status".into(),
        json!(if e.failed.is_some() {
            "estimated"
        } else {
            "unknown"
        }),
    );
    measure(
        &mut row,
        "observation_coverage_fraction",
        "observation_coverage_fraction_status",
        Some(1.0),
    );
    complete_row(row)
}

fn prepare_population(ctx: &Context, p: &Parameters) -> Result<Vec<(Value, f64)>> {
    let Some(pop) = &p.population else {
        return Ok(Vec::new());
    };
    let mut rows = Vec::new();
    for r in contracts::rows(&ctx.bundle, "population") {
        if r["area_type"] != pop.area_type
            || r["geography_version"] != pop.geography_version
            || r["population_concept"] != pop.population_concept
            || r["reference_period"] != pop.reference_period
        {
            continue;
        }
        // Unknown or suppressed counts must never silently become zero. Retain
        // a null in the native staging table so any intersecting MB fails the
        // numeric-estimand feasibility gate below.
        let source = r["source_count"]
            .as_f64()
            .filter(|_| r["source_count_status"] == "observed");
        let area = contracts::rows(&ctx.bundle, "area")
            .iter()
            .find(|a| same_area(a, r))
            .context("population area support absent")?
            .clone();
        ensure!(
            area["geometry"].is_string(),
            "population support geometry absent"
        );
        rows.push((area, source.unwrap_or(f64::NAN)));
    }
    ensure!(
        !rows.is_empty(),
        "requested population concept/reference period is unavailable"
    );
    rows.sort_by_key(|(a, _)| area_key(a));
    ensure!(
        rows.len() <= 100000,
        "population selection exceeds bounded support"
    );
    geometry_table(
        ctx,
        "cmp_pop",
        rows.iter()
            .enumerate()
            .map(|(i, (r, _))| json!({"idx":i,"geometry":r["geometry"]}))
            .collect(),
    )?;
    let quantities = rows
        .iter()
        .enumerate()
        .map(|(i, (_, n))| json!({"idx":i,"population":if n.is_nan(){None}else{Some(n)}}))
        .collect::<Vec<_>>();
    let path = ctx.output.join("cmp-population-values.json");
    fs::write(&path, serde_json::to_vec(&quantities)?)?;
    ctx.execute(&format!("CREATE TABLE cmp_pop_values AS SELECT * FROM read_json({},format='array',columns={{idx:'BIGINT',population:'DOUBLE'}});",sql_literal(&path.to_string_lossy())))?;
    Ok(rows)
}

fn population(
    ctx: &Context,
    mut row: Map<String, Value>,
    p: &Parameters,
    area_index: usize,
    observations: &[Observation],
    eligible: &[Eligible],
) -> Result<(Value, Value)> {
    let pass = eligible
        .iter()
        .filter(|e| e.failed == Some(false))
        .map(|e| e.index)
        .collect::<Vec<_>>();
    let fail = eligible
        .iter()
        .filter(|e| e.failed == Some(true))
        .map(|e| e.index)
        .collect::<Vec<_>>();
    let all = eligible.iter().map(|e| e.index).collect::<Vec<_>>();
    let input = ctx.query(&format!("WITH target AS (SELECT p FROM cmp_areas WHERE idx={area_index}), parts AS (SELECT b.idx,b.p,ST_Intersection(b.p,t.p) cut,v.population FROM cmp_pop b JOIN cmp_pop_values v USING(idx) CROSS JOIN target t WHERE ST_Area(ST_Intersection(b.p,t.p))>0) SELECT count(*) n, count(*) FILTER(WHERE population IS NULL) missing,coalesce(sum(ST_Area(cut)),0) sum_area,coalesce(ST_Area(ST_Union_Agg(cut)),0) union_area,(SELECT ST_Area(p) FROM target) target_area FROM parts;"))?;
    let check = &input[0];
    let area = check["target_area"]
        .as_f64()
        .context("invalid target area")?;
    let sum = check["sum_area"].as_f64().unwrap();
    let union = check["union_area"].as_f64().unwrap();
    let tolerance = 1e-7_f64.max(area * 1e-9);
    ensure!(
        check["missing"] == 0,
        "population feasibility: intersecting Mesh Block count is unknown/suppressed"
    );
    ensure!(
        area > 0.0 && (area - union).abs() <= tolerance,
        "population feasibility: source Mesh Blocks do not completely cover selected area"
    );
    ensure!(
        (sum - union).abs() <= tolerance,
        "population feasibility: overlapping Mesh Block interiors would duplicate population mass"
    );
    let pass_union = union_expression("cmp_obs", &pass);
    let fail_union = union_expression("cmp_obs", &fail);
    let all_union = union_expression("cmp_obs", &all);
    let values = ctx.query(&format!("WITH supports AS (SELECT {pass_union} pass,{fail_union} fail,{all_union} all_support), known AS (SELECT ST_Difference(pass,fail) pass,ST_Difference(fail,pass) fail,ST_Intersection(pass,fail) conflict,all_support FROM supports), parts AS (SELECT b.idx,b.p,ST_Intersection(b.p,t.p) cut,v.population FROM cmp_pop b JOIN cmp_pop_values v USING(idx) CROSS JOIN cmp_areas t WHERE t.idx={area_index} AND ST_Area(ST_Intersection(b.p,t.p))>0) SELECT parts.idx, population*ST_Area(cut)/ST_Area(p) total, population*ST_Area(ST_Intersection(cut,known.pass))/ST_Area(p) passing, population*ST_Area(ST_Intersection(cut,known.fail))/ST_Area(p) failing, population*ST_Area(ST_Intersection(cut,known.all_support))/ST_Area(p) observed, population*ST_Area(ST_Intersection(cut,known.conflict))/ST_Area(p) conflicting FROM parts CROSS JOIN known ORDER BY parts.idx;"))?;
    let sum_field = |field: &str| -> f64 {
        values
            .iter()
            .map(|r| r[field].as_f64().unwrap_or(0.0))
            .sum()
    };
    let (total, passing, failing, observed, conflicting) = (
        sum_field("total"),
        sum_field("passing"),
        sum_field("failing"),
        sum_field("observed"),
        sum_field("conflicting"),
    );
    let evaluated = passing + failing;
    let unknown = (total - evaluated).max(0.0);
    ensure!(
        total >= 0.0 && evaluated <= total + 1e-8_f64.max(total * 1e-9),
        "population mass conservation failed"
    );
    row.extend(json!({"metric_id":METRICS[2],"statistic_kind":"population_screening_exposure","unit":"fraction","denominator_unit":"persons",
        "population_weighting_method":"MB_uniform_area_EPSG9473_union_conflicts_unknown_v1","population_reference_period":p.population.as_ref().unwrap().reference_period,
        "denominator_definition":"Area-allocated Mesh Block persons on mutually exclusive evaluable tile-mean supports; uncovered, missing and conflicting support remains unknown. Conditional denominator excludes unknown persons.",
        "observation_coverage_basis":"population","observation_coverage_definition":"Fraction of allocated persons intersecting the union of admitted native tile support, including tiles whose selected performance is unknown."
    }).as_object().unwrap().clone());
    counts_for_support(&mut row, observations, eligible)?;
    // Overall source tile test counts are only context; per-metric valid counts
    // and overlapping devices cannot define a sampling variance for this score.
    count(&mut row, "n_independent_units", None);
    for (field, n) in [
        ("numerator", failing),
        ("evaluated_denominator", evaluated),
        ("unknown_denominator", unknown),
        ("total_denominator", total),
    ] {
        measure(&mut row, field, &format!("{field}_status"), Some(n));
    }
    measure(
        &mut row,
        "value",
        "value_status",
        if evaluated > 0.0 {
            Some(failing / evaluated)
        } else {
            None
        },
    );
    measure(
        &mut row,
        "observation_coverage_fraction",
        "observation_coverage_fraction_status",
        if total > 0.0 {
            Some((observed / total).clamp(0.0, 1.0))
        } else {
            None
        },
    );
    let details = json!({"known_flagged_share_all_population":if total>0.0{Some(failing/total)}else{None},"unknown_share_all_population":if total>0.0{Some(unknown/total)}else{None},"conflicting_population":conflicting,
        "mass_conservation_error":evaluated+unknown-total,"population_concentration_assumption":"Uniform within each original Mesh Block; this is ecological screening exposure, not an individual success probability",
        "source_mb_allocations":values,"area_tolerance_m2":tolerance,"unknown_population_counts":"Rejected before estimation; never converted to zero"});
    Ok((complete_row(row)?, details))
}

fn audit(
    ctx: &Context,
    mut row: Map<String, Value>,
    observations: &[Observation],
    eligible: &[Eligible],
    area_index: usize,
    coverage_union: Option<&str>,
) -> Result<(Value, Value)> {
    let ids = |state: Option<bool>| {
        eligible
            .iter()
            .filter(|e| e.failed == state)
            .map(|e| e.index)
            .collect::<Vec<_>>()
    };
    let aligned = union_expression("cmp_obs", &ids(Some(false)));
    let nonaligned = union_expression("cmp_obs", &ids(Some(true)));
    let unknown = union_expression("cmp_obs", &ids(None));
    let total = union_expression(
        "cmp_obs",
        &eligible.iter().map(|e| e.index).collect::<Vec<_>>(),
    );
    let target = format!("(SELECT p FROM cmp_areas WHERE idx={area_index})");
    let clip = coverage_union.map_or(target.clone(), |c| format!("ST_Intersection({target},{c})"));
    // DuckDB 2.0's explicit geometry_always_xy setting makes spheroid inputs
    // longitude/latitude. PROJ owns inverse projection; GeographicLib (native
    // DuckDB Spatial) owns ellipsoidal metres, never projected Euclidean metres.
    let length = |expr: &str| {
        format!(
            "ST_Length_Spheroid(ST_Transform(ST_CollectionExtract({expr},2),'EPSG:9473','EPSG:4326',always_xy:=true))"
        )
    };
    let values = ctx.query(&format!("SET geometry_always_xy=true; WITH raw AS (SELECT {aligned} aligned,{nonaligned} nonaligned,{unknown} unknown,{total} total,{clip} clip), cuts AS (SELECT ST_Intersection(ST_Difference(ST_Difference(aligned,nonaligned),unknown),clip) aligned,ST_Intersection(ST_Difference(ST_Difference(nonaligned,aligned),unknown),clip) nonaligned,ST_Intersection(total,clip) total FROM raw) SELECT {} aligned,{} nonaligned,{} total FROM cuts;", length("aligned"),length("nonaligned"),length("total")))?;
    let get = |field: &str| {
        values[0][field]
            .as_f64()
            .filter(|n| n.is_finite())
            .with_context(|| format!("invalid geodesic audit {field}"))
    };
    let (aligned, nonaligned, total) = (get("aligned")?, get("nonaligned")?, get("total")?);
    let evaluated = aligned + nonaligned;
    let unknown = (total - evaluated).max(0.0);
    ensure!(
        evaluated <= total + 1e-6_f64.max(total * 1e-9),
        "audit length conservation failed"
    );
    row.extend(json!({"metric_id":METRICS[3],"statistic_kind":"audit_length","unit":"m","denominator_unit":"m",
        "support_definition":"Union of original surveyed road segments clipped to compatible coverage and selected reporting area. Category mapping is separately receipted; no speed-derived labels.",
        "denominator_definition":"Geodesic metres of mutually exclusive aligned and nonaligned segments; contradictory or explicitly unknown categories remain unknown metres.",
        "observation_coverage_basis":"unknown","observation_coverage_definition":"Total road network length is not admitted; surveyed length cannot establish a road-network observation fraction.",
        "uncertainty_status":"not_applicable"
    }).as_object().unwrap().clone());
    counts_for_support(&mut row, observations, eligible)?;
    count(&mut row, "n_independent_units", None);
    for (field, n) in [
        ("value", nonaligned),
        ("numerator", nonaligned),
        ("evaluated_denominator", evaluated),
        ("unknown_denominator", unknown),
        ("total_denominator", total),
    ] {
        measure(&mut row, field, &format!("{field}_status"), Some(n));
    }
    let detail = json!({"aligned_m":aligned,"nonaligned_m":nonaligned,"unknown_m":unknown,"surveyed_union_m":total,"length_method":"DuckDB ST_Length_Spheroid / GeographicLib, inverse EPSG9473 to WGS84, explicit longitude/latitude axes",
        "conflict_rule":"Overlapping aligned/nonaligned or explicitly unknown labels are unknown, counted once","category_source":"Separately hashed audit_categories asset; provider acquisition is outside this adapter","mass_conservation_error":evaluated+unknown-total});
    Ok((complete_row(row)?, detail))
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())
        .context("invalid coverage-compare parameters")?;
    validate_parameters(&p)?;
    let mut native = contracts::rows(&ctx.bundle, "connectivity_observation")
        .iter()
        .filter(|r| r["source_release_id"] == p.observation_source_release_id)
        .cloned()
        .collect::<Vec<_>>();
    ensure!(
        !native.is_empty() && native.len() <= 10000,
        "comparison requires 1..10000 admitted native observations from the pinned source"
    );
    native.sort_by_key(key);
    let methods = native
        .iter()
        .map(|r| (r["method_id"].as_str(), r["method_version"].as_str()))
        .collect::<BTreeSet<_>>();
    ensure!(
        methods.len() == 1,
        "different source methods require separate source-specific comparisons"
    );
    let observations = native
        .into_iter()
        .enumerate()
        .map(|(index, row)| Observation { index, row })
        .collect::<Vec<_>>();
    let mut areas = contracts::rows(&ctx.bundle, "area")
        .iter()
        .filter(|r| {
            r["area_type"] == p.area_type
                && r["geography_version"] == p.geography_version
                && r["area_code"]
                    .as_str()
                    .is_some_and(|c| p.area_codes.iter().any(|x| x == c))
        })
        .cloned()
        .collect::<Vec<_>>();
    areas.sort_by_key(area_key);
    ensure!(
        areas.len() == p.area_codes.len()
            && areas
                .iter()
                .all(|a| a["is_spatial"] == true && a["geometry"].is_string()),
        "each selected canonical area triple requires exactly one spatial boundary"
    );
    let coverage = contracts::rows(&ctx.bundle, "coverage_prediction")
        .iter()
        .filter(|r| {
            p.coverage
                .as_ref()
                .is_some_and(|c| r["source_release_id"] == c.source_release_id)
        })
        .cloned()
        .collect::<Vec<_>>();
    ensure!(
        coverage.len() <= 50000,
        "coverage selection exceeds bounded comparison"
    );
    geometry_table(
        ctx,
        "cmp_obs",
        observations
            .iter()
            .map(|o| json!({"idx":o.index,"geometry":o.row["geometry"]}))
            .collect(),
    )?;
    geometry_table(
        ctx,
        "cmp_areas",
        areas
            .iter()
            .enumerate()
            .map(|(i, a)| json!({"idx":i,"geometry":a["geometry"]}))
            .collect(),
    )?;
    geometry_table(
        ctx,
        "cmp_cov",
        coverage
            .iter()
            .enumerate()
            .map(|(i, c)| json!({"idx":i,"geometry":c["geometry"]}))
            .collect(),
    )?;
    let bad=ctx.query("SELECT count(*) n FROM cmp_areas WHERE NOT ST_IsValid(p) OR ST_IsEmpty(p) OR NOT isfinite(ST_Area(p)) OR ST_Area(p)<=0 OR ST_XMin(g)<92 OR ST_XMax(g)>174 OR ST_YMin(g)<-61 OR ST_YMax(g)>-8;")?;
    ensure!(
        bad[0]["n"] == 0,
        "comparison area is outside qualified Australian support or invalid after projection"
    );
    let overlaps = ctx.query("SELECT count(*) n FROM cmp_areas a JOIN cmp_areas b ON a.idx<b.idx WHERE ST_Area(ST_Intersection(a.p,b.p))>greatest(1e-7,least(ST_Area(a.p),ST_Area(b.p))*1e-9);")?;
    ensure!(
        overlaps[0]["n"] == 0,
        "selected reporting areas have overlapping interiors; boundary point tie policy cannot allocate that overlap"
    );
    let _population_rows = if p.metrics.iter().any(|m| m == METRICS[2]) {
        prepare_population(ctx, &p)?
    } else {
        Vec::new()
    };
    let (coverage_ids, coverage_reason) = coverage_selection(&p, &coverage)?;
    let verified_coverage = verified_coverage_identity(&p, &coverage)?;
    let coverage_union = p
        .coverage
        .as_ref()
        .map(|_| union_expression("cmp_cov", &coverage_ids));
    let predicate = match p.evidence_kind.as_str() {
        "individual_test" => "ST_Covers(a.p,o.p)",
        "tile_aggregate" => "ST_Area(ST_Intersection(a.p,o.p))>0",
        "road_segment" => "ST_Length(ST_Intersection(a.p,o.p))>0",
        _ => unreachable!(),
    };
    let matches=ctx.query(&format!("SELECT a.idx area_index,o.idx observation_index FROM cmp_areas a CROSS JOIN cmp_obs o WHERE o.p IS NOT NULL AND {predicate} ORDER BY o.idx,a.idx;"))?;
    ensure!(
        matches.len() <= 1000000,
        "spatial candidates exceed bounded comparison"
    );
    let mut area_candidates: Vec<Vec<usize>> = vec![Vec::new(); areas.len()];
    let mut seen_points = BTreeSet::new();
    let mut boundary_ties = 0;
    for r in matches {
        let a = r["area_index"].as_u64().unwrap() as usize;
        let o = r["observation_index"].as_u64().unwrap() as usize;
        if p.evidence_kind == "individual_test" && !seen_points.insert(o) {
            boundary_ties += 1;
            continue;
        }
        area_candidates[a].push(o);
    }
    let selected_union = area_candidates
        .iter()
        .flatten()
        .copied()
        .collect::<BTreeSet<_>>();
    let nonspatial = observations
        .iter()
        .filter(|o| o.row["geometry"].is_null())
        .count();
    let mut covered = BTreeSet::new();
    if let Some(cov) = &coverage_union {
        let test = match p.evidence_kind.as_str() {
            "individual_test" => format!("ST_Covers({cov},p)"),
            "tile_aggregate" => {
                format!("ST_Area(ST_Difference(p,{cov}))<=greatest(1e-7,ST_Area(p)*1e-9)")
            }
            "road_segment" => format!("ST_Length(ST_Intersection(p,{cov}))>0"),
            _ => unreachable!(),
        };
        for r in ctx.query(&format!(
            "SELECT idx FROM cmp_obs WHERE p IS NOT NULL AND {test};"
        ))? {
            covered.insert(r["idx"].as_u64().unwrap() as usize);
        }
    }
    let mut categories = BTreeMap::new();
    if p.evidence_kind == "road_segment" {
        let asset = ctx.asset("audit_categories")?;
        let items:Vec<AuditCategory>=serde_json::from_value(contracts::read_json(&asset.path)?).context("audit_categories must be a closed array of observation composite identities and declared categories")?;
        for item in items {
            ensure!(
                ["aligned", "nonaligned", "unknown"].contains(&item.category.as_str()),
                "invalid audit category"
            );
            let id = serde_json::to_string(&json!([
                item.source_release_id,
                item.source_record_id,
                item.metric_support_id
            ]))?;
            ensure!(
                categories.insert(id, item.category).is_none(),
                "duplicate/conflicting audit category identity"
            );
        }
        let identities = observations
            .iter()
            .map(|o| key(&o.row))
            .collect::<BTreeSet<_>>();
        ensure!(
            categories.keys().all(|k| identities.contains(k)),
            "audit category does not resolve to selected source observations"
        );
        ensure!(
            selected_union
                .iter()
                .all(|i| categories.contains_key(&key(&observations[*i].row))),
            "missing audit category for selected native support"
        );
    }
    let mut outputs = Vec::new();
    let mut groups = Vec::new();
    for (a, area) in areas.iter().enumerate() {
        let (stratum_id, context) = stratum(ctx, &p, area)?;
        let candidates = &area_candidates[a];
        for s in &p.scenarios {
            let mut exclusions = REASONS
                .iter()
                .map(|r| (r.to_string(), 0_usize))
                .collect::<BTreeMap<_, _>>();
            let mut excluded = Vec::new();
            let mut eligible = Vec::new();
            for i in candidates {
                let row = &observations[*i].row;
                let reason = support_reason(row, &p, s)?.or(coverage_reason).or_else(|| {
                    if p.coverage.is_some() && !covered.contains(i) {
                        Some("not_predicted_covered")
                    } else {
                        None
                    }
                });
                if let Some(reason) = reason {
                    *exclusions.get_mut(reason).unwrap() += 1;
                    excluded.push(json!({"source_record_id":row["source_record_id"],"metric_support_id":row["metric_support_id"],"reason":reason}));
                } else {
                    let failed = if p.evidence_kind == "road_segment" {
                        match categories[&key(row)].as_str() {
                            "nonaligned" => Some(true),
                            "aligned" => Some(false),
                            _ => None,
                        }
                    } else {
                        failure(row, &s.threshold_scenario)
                    };
                    eligible.push(Eligible { index: *i, failed });
                }
            }
            let base = base_row(
                ctx,
                &p,
                s,
                area,
                &observations,
                candidates,
                &exclusions,
                &stratum_id,
                &verified_coverage,
            )?;
            let footprint = observation_footprint(ctx, &p, a, &eligible)?;
            let mut estimates = Vec::new();
            for metric in &p.metrics {
                match metric.as_str() {
                    "observed_test_failure_fraction" => {
                        let (row, details) =
                            individual(base.clone(), &p, &observations, &eligible)?;
                        estimates.push(json!({"metric_id":metric,"discrepancy_id":row["discrepancy_id"],"details":details}));
                        outputs.push(row);
                    }
                    "mean_tile_threshold_flag" => {
                        for e in &eligible {
                            outputs.push(tile(base.clone(), &observations, e)?);
                        }
                        estimates.push(json!({"metric_id":metric,"native_tile_count":eligible.len(),"variance":"Unavailable: marginal means and overall test/device counts are not individual joint outcomes or sampling variance"}));
                    }
                    "population_weighted_screening_exposure" => {
                        let (row, details) =
                            population(ctx, base.clone(), &p, a, &observations, &eligible)?;
                        estimates.push(json!({"metric_id":metric,"discrepancy_id":row["discrepancy_id"],"details":details}));
                        outputs.push(row);
                    }
                    "audit_nonalignment_length" => {
                        let (row, details) = audit(
                            ctx,
                            base.clone(),
                            &observations,
                            &eligible,
                            a,
                            coverage_union.as_deref(),
                        )?;
                        estimates.push(json!({"metric_id":metric,"discrepancy_id":row["discrepancy_id"],"details":details}));
                        outputs.push(row);
                    }
                    _ => unreachable!(),
                }
            }
            groups.push(json!({"area":area_key(area),"scenario_id":s.threshold_scenario["scenario_id"],"scenario_hash":sha256_bytes(&serde_json::to_vec(&s.threshold_scenario)?),
                "candidate_observations":candidates.len(),"eligible_observations":eligible.len(),"exclusion_counts":exclusions,"excluded":excluded,"native_context":context,"observation_coverage":footprint,"estimates":estimates,
                "verified_map_identity":verified_coverage,"requested_map_identity":p.coverage.as_ref().map(|c|json!({"coverage_regime":c.coverage_regime,"map_model_id":c.model_id,"map_reference_date":c.map_reference_date})),
                "map_identity_rule":"An unavailable requested identity is excluded. Any resulting row retains the single verified actual map identity; ambiguous actual identities fail closed."}));
        }
    }
    outputs.sort_by_key(|r| r["discrepancy_id"].as_str().unwrap().to_string());
    let count = outputs.len();
    ctx.job.parameters["minimum_independent_units"] = json!(p.minimum_independent_units);
    ctx.job.parameters["crs_operations"] = json!([{"source_crs":"EPSG:7844","target_crs":"EPSG:9473","operation_id":"PROJ EPSG:9473 GDA2020 Australian Albers conversion; native GEOS overlay","accuracy_m":0.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"}]);
    if p.evidence_kind == "road_segment" {
        ctx.job.parameters["crs_operations"].as_array_mut().unwrap().push(json!({"source_crs":"EPSG:9473","target_crs":"EPSG:4326","operation_id":"Native inverse GDA2020 Australian Albers followed by EPSG:8450 WGS84 ensemble; epoch unknown","accuracy_m":3.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"}));
    }
    ctx.write_table("coverage_discrepancy", outputs)?;
    Ok(
        json!({"adapter":METHOD,"analysis_protocol_sha256":p.analysis_protocol_sha256,"output_rows":count,"groups":groups,"input_observations":observations.len(),"outside_selection_observations":observations.len()-selected_union.len()-nonspatial,"nonspatial_observations":nonspatial,
        "boundary_point_tie_count":boundary_ties,"point_tie_rule":"Assign a boundary point once to lexicographically first canonical area key; retain tie count",
        "exclusion_reason_ids":REASONS,
        "exclusion_priority":["Source support, whole interval, source network, RAT, setting, selected latency context (first applicable)","Coverage regime/model, reference date, network, RAT, setting and positive mobile coverage (first applicable)","Native coverage containment/intersection"],
        "overlap_policy":"Unions remove duplicated population/road support; pass/fail conflicts are unknown. Missing tile performance does not contradict an overlapping known flag. Explicitly unknown audit categories dominate overlaps. No support is counted twice.",
        "time_matching":"Individual/audit intervals must fit the declared window; each tile interval must equal that whole window. Each endpoint must be within max_time_gap_days of pinned map date; no date-based regime inference",
        "network_policy":"No missing carrier/host/footprint/RAT substitution; network-agnostic outputs are descriptive screens without a carrier map",
        "sampling_policy":"Individual records require same-test joint support and declared independent cluster labels; tile tests are overall source context only, not per-metric/joint evaluable denominators",
        "minimum_independent_units":p.minimum_independent_units,"uncertainty":p.uncertainty,
        "statistical_implementation":{"rng":"rand_chacha 0.9.0 ChaCha12Rng; rand 0.9.2 unbiased uniform index","quantiles":"statrs 0.18.0 Data::quantile Hyndman-Fan type 8","reference":"https://docs.rs/crate/statrs/0.18.0/source/src/statistics/slice_statistics.rs"},
        "limitations":["Research screening thresholds are not clinically validated guarantees", "Self-selected tests do not establish population representativeness", "Area context never identifies an individual's circumstances", "Exact source lineage changes when source bytes change; exact job replay preserves semantic table hashes"]}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn inclusive_boundaries_and_missing_joint_support() {
        let scenario = json!({"upload":{"threshold":5.0},"latency":{"threshold":100.0},"latency_measure":"rtt_ms"});
        assert_eq!(
            failure(&json!({"upload_mbps":5,"rtt_ms":100}), &scenario),
            Some(false)
        );
        assert_eq!(
            failure(&json!({"upload_mbps":5,"rtt_ms":100.1}), &scenario),
            Some(true)
        );
        assert_eq!(
            failure(&json!({"upload_mbps":4.9,"rtt_ms":90}), &scenario),
            Some(true)
        );
        assert_eq!(
            failure(&json!({"upload_mbps":6,"rtt_ms":101}), &scenario),
            Some(true)
        );
        assert_eq!(
            failure(&json!({"upload_mbps":null,"rtt_ms":80}), &scenario),
            None
        );
        assert_eq!(
            failure(
                &json!({"upload_mbps":5,"source_latency_ms":80,"rtt_ms":null}),
                &scenario
            ),
            None
        );
    }

    #[test]
    fn cluster_percentiles_match_independent_exact_enumeration() {
        let u = Uncertainty {
            method: "cluster_bootstrap".into(),
            replicates: Some(2000),
            confidence_level: Some(0.95),
            seed: Some(20261215),
        };
        // Exhaustive two-cluster ordered draws AA,AB,BA,BB independently yield
        // [1/2,2/3,2/3,1]. The 95% percentile endpoints are exactly 1/2 and 1.
        let c = BTreeMap::from([
            ("a".into(), (1, 2)),
            ("b".into(), (1, 1)),
            ("unknown_only".into(), (0, 0)),
        ]);
        assert_eq!(bootstrap(&c, &u).unwrap(), (0.5, 1.0));
        let constant = BTreeMap::from([("a".into(), (1, 2)), ("b".into(), (2, 4))]);
        assert_eq!(bootstrap(&constant, &u).unwrap(), (0.5, 0.5));
        // Independent type-8 interpolation: h=(5+1/3)q+1/3 gives 5/3
        // and 13/3 for q=1/4 and 3/4 on the ordered sample [1,2,3,4,5].
        let mut reference = Data::new(vec![1.0, 2.0, 3.0, 4.0, 5.0]);
        assert!((reference.quantile(0.25) - 5.0 / 3.0).abs() < 1e-14);
        assert!((reference.quantile(0.75) - 13.0 / 3.0).abs() < 1e-14);
    }
}
