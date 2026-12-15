//! Validate the exact indoor scenario producer and its native population support.
//! A successful result is a software/support audit, never an empirical calibration.
use crate::{
    contracts, indoor_contracts,
    runtime::{Context, Job, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::BufReader,
    path::{Path, PathBuf},
};

pub(crate) const STATE: &str = "entry_loss_scenarios_not_indoor_service_validation";
pub(crate) const AREA: &[&str] = &["area_type", "area_code", "geography_version"];
const POPULATION: &[&str] = &[
    "eligible_population_persons",
    "evaluated_population_persons",
    "unevaluated_population_persons",
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    analysis_run_ids: Vec<String>,
    validation_kind: String,
    empirical_validation: String,
}

// The shared Context has already verified complete input, artifact and native
// geometry integrity. Read only tables needed by this second, independent audit.
#[derive(Default, Deserialize)]
struct Rows {
    #[serde(default)]
    rows: Vec<Value>,
}
#[derive(Default, Deserialize)]
struct Tables {
    #[serde(default)]
    indoor_viability: Rows,
    #[serde(default)]
    area: Rows,
    #[serde(default)]
    area_crosswalk: Rows,
    #[serde(default)]
    population: Rows,
    #[serde(default)]
    building: Rows,
    #[serde(default)]
    terrain_tile: Rows,
    #[serde(default)]
    classification: Rows,
    #[serde(default)]
    covariate: Rows,
}
#[derive(Deserialize)]
struct Bundle {
    tables: Tables,
}

fn projected_bundle(path: &Path) -> Result<Value> {
    let Bundle { tables } = serde_json::from_reader(BufReader::new(fs::File::open(path)?))?;
    let mut out = Map::new();
    for (name, table) in [
        ("indoor_viability", tables.indoor_viability),
        ("area", tables.area),
        ("area_crosswalk", tables.area_crosswalk),
        ("population", tables.population),
        ("building", tables.building),
        ("terrain_tile", tables.terrain_tile),
        ("classification", tables.classification),
        ("covariate", tables.covariate),
    ] {
        out.insert(name.into(), json!({"rows":table.rows}));
    }
    Ok(json!({"tables":out}))
}

pub(crate) fn text<'a>(value: &'a Value, field: &str) -> Result<&'a str> {
    value[field]
        .as_str()
        .filter(|s| !s.trim().is_empty())
        .with_context(|| format!("indoor validation requires {field}"))
}
pub(crate) fn finite(value: &Value) -> Result<f64> {
    value
        .as_f64()
        .filter(|v| v.is_finite())
        .context("indoor validation requires a finite number")
}
pub(crate) fn fields(row: &Value, keys: &[&str]) -> Value {
    Value::Object(
        keys.iter()
            .map(|k| ((*k).to_owned(), row[*k].clone()))
            .collect(),
    )
}
pub(crate) fn area_key(row: &Value) -> String {
    fields(row, AREA).to_string()
}
fn same_area(row: &Value, area: &Value) -> bool {
    AREA.iter().all(|key| row[*key] == area[*key])
}
fn same_number(actual: &Value, expected: &Value) -> bool {
    (actual.is_null() && expected.is_null())
        || actual
            .as_f64()
            .is_some_and(|n| n.is_finite() && Some(n) == expected.as_f64())
}
fn number_equal(actual: &Value, expected: Option<f64>, name: &str) -> Result<()> {
    match expected {
        Some(expected) => {
            ensure!(
                actual.as_f64().is_some_and(|n| n.is_finite()
                    && (n - expected).abs() <= 1e-8_f64.max(expected.abs() * 1e-12)),
                "indoor support contradicts independently computed {name}"
            )
        }
        None => ensure!(actual.is_null(), "indoor support invents missing {name}"),
    }
    Ok(())
}
fn area_equal(actual: &Value, expected: f64, name: &str) -> Result<()> {
    ensure!(
        actual.as_f64().is_some_and(|n| n.is_finite()
            && n >= 0.0
            && (n == 0.0) == (expected == 0.0)
            && (n - expected).abs() <= 1e-6_f64.max(expected.abs() * 1e-8)),
        "indoor native geometry contradicts {name}"
    );
    Ok(())
}
fn sorted(mut values: Vec<Value>) -> Vec<Value> {
    values.sort_by_key(Value::to_string);
    values
}
fn source_geometry_hash(row: &Value) -> Result<String> {
    Ok(sha256_bytes(&hex::decode(text(row, "geometry")?)?))
}
pub(crate) fn save(path: &Path, value: &Value) -> Result<()> {
    fs::write(path, serde_json::to_vec_pretty(value)?)?;
    Ok(())
}

/// Resolve only an inventory-bound artifact of the selected actual producer.
pub(crate) fn artifact(directory: &Path, run: &Value, name: &str) -> Result<Value> {
    let records = run["parameters"]["artifact_files"]
        .as_array()
        .context("indoor producer artifact inventory absent")?;
    let matches: Vec<_> = records.iter().filter(|r| r["path"] == name).collect();
    ensure!(
        matches.len() == 1,
        "indoor producing artifact absent or ambiguous: {name}"
    );
    let path = directory.join(name);
    ensure!(
        sha256_file(&path)? == matches[0]["sha256"],
        "indoor producer artifact hash mismatch: {name}"
    );
    let raw = fs::read_to_string(path)?;
    indoor_contracts::check_integer_tokens(&raw)?;
    contracts::parse_json(&raw)
}

pub(crate) struct DirectProducer {
    pub directory: PathBuf,
    pub run: Value,
    pub original: Value,
    pub bundle_sha256: String,
    pub manifest_sha256: String,
}
pub(crate) fn direct_producer(ctx: &Context, id: &str, operation: &str) -> Result<DirectProducer> {
    let expected = contracts::rows(&ctx.bundle, "run_manifest")
        .iter()
        .find(|r| r["run_id"] == id)
        .context("selected indoor producer absent from verified inputs")?;
    ensure!(
        expected["command"] == format!("dhe run {operation} --offline"),
        "indoor operation requires an exact {operation} producer"
    );
    let mut direct = None;
    for dep in &ctx.job.dependencies {
        let directory = dep
            .path
            .parent()
            .context("indoor dependency directory absent")?;
        let manifest = directory.join("manifest.json");
        if !manifest.is_file() {
            continue;
        }
        let candidate = contracts::read_json(&manifest)?;
        if candidate["run_id"] != id {
            continue;
        }
        ensure!(
            candidate == *expected,
            "indoor selected manifest differs from direct producer"
        );
        ensure!(
            direct.is_none(),
            "duplicate direct indoor producing dependency"
        );
        ensure!(
            sha256_file(&directory.join("bundle.json"))? == dep.sha256,
            "indoor dependency is not its producing bundle"
        );
        let original = artifact(directory, &candidate, "job.original.json")?;
        ensure!(
            original["operation"] == operation,
            "indoor original job operation differs"
        );
        direct = Some(DirectProducer {
            directory: directory.to_path_buf(),
            run: candidate,
            original,
            bundle_sha256: dep.sha256.clone(),
            manifest_sha256: sha256_file(&manifest)?,
        });
    }
    direct.context("indoor validation/report requires a direct actual producing dependency")
}

fn protocol(ctx: &Context) -> Result<(Value, String)> {
    ensure!(
        ctx.job.assets.len() == 1 && ctx.job.assets[0].role == "protocol",
        "indoor validation/report requires exactly one original protocol asset"
    );
    let source = ctx.asset("protocol")?;
    let raw = fs::read_to_string(&source.path)?;
    indoor_contracts::check_integer_tokens(&raw)?;
    let value = contracts::parse_json(&raw)?;
    let hash = sha256_file(&source.path)?;
    ensure!(
        source.receipt["sha256"] == hash,
        "indoor protocol source hash differs"
    );
    Ok((value, hash))
}

fn source_area<'a>(bundle: &'a Value, key: &Value) -> Result<&'a Value> {
    let candidates: Vec<_> = contracts::rows(bundle, "area")
        .iter()
        .filter(|row| same_area(row, key))
        .collect();
    ensure!(
        candidates.len() == 1,
        "native indoor area absent or ambiguous"
    );
    Ok(candidates[0])
}

fn native_population<'a>(bundle: &'a Value, cell: &Value) -> Result<&'a Value> {
    let candidates: Vec<_> = contracts::rows(bundle, "population")
        .iter()
        .filter(|r| {
            same_area(r, &cell["native_area"])
                && r["population_concept"] == cell["population_concept"]
                && r["reference_period"] == cell["reference_period"]
        })
        .collect();
    ensure!(
        candidates.len() == 1,
        "native indoor population absent or ambiguous"
    );
    Ok(candidates[0])
}

fn target_population<'a>(bundle: &'a Value, area: &Value, parameters: &Value) -> Result<&'a Value> {
    let candidates: Vec<_> = contracts::rows(bundle, "population")
        .iter()
        .filter(|r| {
            same_area(r, area)
                && r["population_concept"] == parameters["population_concept"]
                && r["reference_period"] == parameters["reference_period"]
        })
        .collect();
    ensure!(
        candidates.len() == 1,
        "target indoor population absent or ambiguous"
    );
    Ok(candidates[0])
}

fn expected_cells(bundle: &Value, parameters: &Value) -> Result<BTreeSet<String>> {
    let targets = parameters["target_areas"]
        .as_array()
        .context("original indoor targets absent")?;
    let mut expected = BTreeSet::new();
    for crosswalk in contracts::rows(bundle, "area_crosswalk") {
        let target = json!({"area_type":crosswalk["target_area_type"],"area_code":crosswalk["target_area_code"],"geography_version":crosswalk["target_geography_version"]});
        if !targets.contains(&target)
            || crosswalk["weight_basis"] != parameters["crosswalk_weight_basis"]
            || crosswalk["reference_period"] != parameters["crosswalk_reference_period"]
            || finite(&crosswalk["weight"])? <= 0.0
        {
            continue;
        }
        let native = json!({"area_type":crosswalk["source_area_type"],"area_code":crosswalk["source_area_code"],"geography_version":crosswalk["source_geography_version"]});
        ensure!(
            expected.insert(json!([native, target]).to_string()),
            "duplicate native/target indoor crosswalk support"
        );
    }
    ensure!(
        !expected.is_empty(),
        "indoor native crosswalk selection is empty"
    );
    Ok(expected)
}

fn p2_domain(producer: &DirectProducer, analysis: &Value) -> Result<Value> {
    let original: Job = serde_json::from_value(producer.original.clone())?;
    let expected = &analysis["p2_producer"];
    for key in [
        "bundle_sha256",
        "manifest_sha256",
        "selection_domain_sha256",
        "admission_sha256",
    ] {
        ensure!(
            expected[key] == producer.original["parameters"]["p2_producer"][key],
            "indoor P2 selection differs from original scenario job"
        );
    }
    let deps: Vec<_> = original
        .dependencies
        .iter()
        .filter(|d| d.sha256 == expected["bundle_sha256"])
        .collect();
    ensure!(
        deps.len() == 1,
        "indoor P2 identity absent or ambiguous in original dependency closure"
    );
    let dep = deps[0];
    ensure!(
        sha256_file(&dep.path)? == dep.sha256,
        "indoor P2 dependency changed"
    );
    let dir = dep.path.parent().context("indoor P2 directory absent")?;
    let manifest_path = dir.join("manifest.json");
    ensure!(
        sha256_file(&manifest_path)? == expected["manifest_sha256"],
        "indoor P2 manifest hash differs"
    );
    let run = contracts::read_json(&manifest_path)?;
    ensure!(
        run["command"] == "dhe run indoor-import --offline" && run["run_id"] == expected["run_id"],
        "indoor P2 is not its exact admitted import producer"
    );
    let domain = artifact(dir, &run, "selection-domain.json")?;
    let admission = artifact(dir, &run, "admission.json")?;
    ensure!(
        sha256_file(&dir.join("admission.json"))? == expected["admission_sha256"]
            && admission["schema_version"] == "track05-import-admission-1",
        "indoor P2 admission identity differs"
    );
    ensure!(
        sha256_file(&dir.join("selection-domain.json"))? == expected["selection_domain_sha256"],
        "indoor P2 selection-domain digest differs"
    );
    ensure!(
        domain["schema_version"] == "track05-selection-domain-1"
            && domain["canonical_crs"] == "EPSG:7844"
            && domain["source_complete_for_declared_selection"].is_boolean(),
        "indoor P2 source-selection domain is not qualified"
    );
    ensure!(
        source_geometry_hash(&domain)? == domain["geometry_sha256"],
        "indoor P2 domain geometry hash differs"
    );
    Ok(domain)
}

/// Independent native overlay. It uses the admitted source polygons, not the
/// producer's reported area arithmetic; duplicates and overlaps enter one union.
fn native_cells(
    ctx: &Context,
    bundle: &Value,
    cells: &[Value],
    domain: &Value,
    tag: &str,
) -> Result<BTreeMap<String, Value>> {
    let directory = ctx.output.join("validation");
    fs::create_dir_all(&directory)?;
    let mut inputs = Vec::new();
    let mut units = Vec::new();
    for cell in cells {
        ensure!(
            cell["cell_geometry_crs"] == "EPSG:9473",
            "indoor cell geometry CRS is not explicit EPSG:9473"
        );
        ensure!(
            sha256_bytes(&hex::decode(text(cell, "cell_geometry")?)?)
                == cell["cell_geometry_sha256"],
            "indoor recorded cell geometry hash differs"
        );
        let native = source_area(bundle, &cell["native_area"])?;
        let target = source_area(bundle, &cell["target_area"])?;
        ensure!(
            cell["source_geometry_hashes"]["native_area"] == source_geometry_hash(native)?
                && cell["source_geometry_hashes"]["target_area"] == source_geometry_hash(target)?
                && cell["source_geometry_hashes"]["selection_domain"] == domain["geometry_sha256"],
            "indoor cell source geometry identities differ"
        );
        inputs.push(json!({"cell_id":cell["cell_id"],"native_geometry":native["geometry"],"target_geometry":target["geometry"],"reported_cell_geometry":cell["cell_geometry"],"domain_geometry":domain["geometry"]}));
        for unit in cell["union_component_units"]
            .as_array()
            .context("indoor union units absent")?
        {
            ensure!(
                source_geometry_hash(unit)? == unit["geometry_sha256"]
                    && unit["geometry_crs"] == "EPSG:9473",
                "indoor union component geometry hash differs"
            );
            units.push(json!({"cell_id":cell["cell_id"],"unit_id":unit["unit_id"],"geometry":unit["geometry"]}));
        }
    }
    let buildings: Vec<_> = contracts::rows(bundle, "building")
        .iter()
        .map(|r| fields(r, &["source_release_id", "source_building_id", "geometry"]))
        .collect();
    let input_path = directory.join(format!("native-cells-{tag}.json"));
    let buildings_path = directory.join(format!("native-buildings-{tag}.json"));
    let units_path = directory.join(format!("native-units-{tag}.json"));
    save(&input_path, &json!(inputs))?;
    save(&buildings_path, &json!(buildings))?;
    save(&units_path, &json!(units))?;
    let cells_sql = format!(
        "SELECT cell_id,ST_Area(ST_Transform(ST_GeomFromHEXWKB(native_geometry),'EPSG:7844','EPSG:9473',always_xy:=true)) native_area_m2,ST_Intersection(ST_Transform(ST_GeomFromHEXWKB(native_geometry),'EPSG:7844','EPSG:9473',always_xy:=true),ST_Transform(ST_GeomFromHEXWKB(target_geometry),'EPSG:7844','EPSG:9473',always_xy:=true)) g,ST_GeomFromHEXWKB(reported_cell_geometry) reported,ST_Transform(ST_GeomFromHEXWKB(domain_geometry),'EPSG:7844','EPSG:9473',always_xy:=true) domain FROM read_json({},columns={{cell_id:'VARCHAR',native_geometry:'VARCHAR',target_geometry:'VARCHAR',reported_cell_geometry:'VARCHAR',domain_geometry:'VARCHAR'}})",
        sql_literal(&input_path.to_string_lossy())
    );
    let buildings_sql = format!(
        "SELECT source_release_id,source_building_id,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy:=true) g FROM read_json({},columns={{source_release_id:'VARCHAR',source_building_id:'VARCHAR',geometry:'VARCHAR'}})",
        sql_literal(&buildings_path.to_string_lossy())
    );
    let units_sql = format!(
        "SELECT cell_id,unit_id,ST_GeomFromHEXWKB(geometry) g FROM read_json({},columns={{cell_id:'VARCHAR',unit_id:'VARCHAR',geometry:'VARCHAR'}})",
        sql_literal(&units_path.to_string_lossy())
    );
    let query = format!(
        "WITH cells AS ({cells_sql}), buildings AS ({buildings_sql}), units AS ({units_sql}), intersections AS (SELECT c.cell_id,b.source_release_id,b.source_building_id,ST_Intersection(c.g,b.g) g FROM cells c JOIN buildings b ON ST_Intersects(c.g,b.g)), positive AS (SELECT * FROM intersections WHERE ST_Area(g)>0), supports AS (SELECT cell_id,ST_Union_Agg(g) g,sum(ST_Area(g)) raw_sum,list(struct_pack(source_release_id:=source_release_id,source_building_id:=source_building_id) ORDER BY source_release_id,source_building_id) members FROM positive GROUP BY cell_id), reported AS (SELECT cell_id,ST_Union_Agg(g) g,sum(ST_Area(g)) unit_sum FROM units GROUP BY cell_id) SELECT c.cell_id,c.native_area_m2,ST_Area(c.g) cell_area_m2,ST_Area(ST_Intersection(c.g,c.domain)) source_domain_intersection_area_m2,ST_Area(ST_Difference(c.g,c.domain)) source_domain_uncovered_area_m2,ST_Area(ST_Difference(c.g,c.reported))+ST_Area(ST_Difference(c.reported,c.g)) cell_difference_m2,coalesce(ST_Area(s.g),0) footprint_union_area_m2,coalesce(s.raw_sum,0) raw_footprint_intersection_area_sum_m2,coalesce(r.unit_sum,0) reported_unit_sum_m2,CASE WHEN s.g IS NULL AND r.g IS NULL THEN 0 WHEN s.g IS NULL THEN ST_Area(r.g) WHEN r.g IS NULL THEN ST_Area(s.g) ELSE ST_Area(ST_Difference(s.g,r.g))+ST_Area(ST_Difference(r.g,s.g)) END union_difference_m2,s.members FROM cells c LEFT JOIN supports s USING(cell_id) LEFT JOIN reported r USING(cell_id) ORDER BY c.cell_id;"
    );
    let result = ctx.query(&query)?;
    let overlap = ctx.query(&format!("WITH cells AS ({cells_sql}) SELECT coalesce(max(ST_Area(ST_Intersection(a.g,b.g))),0) max_overlap_m2 FROM cells a JOIN cells b ON a.cell_id<b.cell_id AND ST_Intersects(a.g,b.g);"))?;
    ensure!(
        finite(&overlap[0]["max_overlap_m2"])? <= 1e-6,
        "indoor cells have overlapping native support"
    );
    let unit_checks = ctx.query(&format!("WITH cells AS ({cells_sql}),units AS ({units_sql}),buildings AS ({buildings_sql}) SELECT u.cell_id,u.unit_id,ST_Area(u.g) area_m2,ST_Area(ST_Difference(u.g,c.g)) outside_cell_m2,(SELECT list(struct_pack(source_release_id:=b.source_release_id,source_building_id:=b.source_building_id) ORDER BY b.source_release_id,b.source_building_id) FROM buildings b WHERE ST_Intersects(u.g,b.g) AND ST_Area(ST_Intersection(u.g,b.g))>0) members FROM units u JOIN cells c USING(cell_id) ORDER BY u.cell_id,u.unit_id;"))?;
    for row in &unit_checks {
        let cell = cells
            .iter()
            .find(|c| c["cell_id"] == row["cell_id"])
            .context("native unit lost its cell")?;
        let matches: Vec<_> = cell["union_component_units"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|u| u["unit_id"] == row["unit_id"])
            .collect();
        ensure!(
            matches.len() == 1,
            "duplicate indoor union component identity"
        );
        let unit = matches[0];
        area_equal(
            &unit["area_m2"],
            finite(&row["area_m2"])?,
            "union component area",
        )?;
        ensure!(
            finite(&row["outside_cell_m2"])? <= 1e-6,
            "indoor union component extends outside its native cell"
        );
        ensure!(
            sorted(
                unit["source_building_keys"]
                    .as_array()
                    .context("unit source membership absent")?
                    .clone()
            ) == sorted(row["members"].as_array().cloned().unwrap_or_default()),
            "indoor union component source membership differs from native intersection"
        );
    }
    ensure!(
        unit_checks.len() == units.len(),
        "indoor union component audit lost rows"
    );
    save(
        &directory.join(format!("native-recompute-{tag}.json")),
        &json!({"cells":result,"units":unit_checks,"overlap":overlap,"area_crs":"EPSG:9473"}),
    )?;
    for path in [input_path, buildings_path, units_path] {
        fs::remove_file(path)?;
    }
    let mut map = BTreeMap::new();
    for row in result {
        let id = text(&row, "cell_id")?.to_owned();
        ensure!(
            map.insert(id, row).is_none(),
            "duplicate native indoor cell identity"
        );
    }
    Ok(map)
}

fn allocations(
    cell: &Value,
    definition: &Value,
) -> Result<(Option<f64>, Option<f64>, Option<f64>)> {
    let population = cell["cell_population_persons"].as_f64();
    let area = finite(&cell["cell_area_m2"])?;
    let union = finite(&cell["footprint_union_area_m2"])?;
    ensure!(
        area > 0.0 && union >= 0.0 && union <= area + 1e-6_f64.max(area * 1e-8),
        "invalid indoor cell or union area"
    );
    let allocation = &definition["model_parameters"]["population_allocation"];
    ensure!(
        allocation["residential_assumption"]
            == "all_selected_footprints_assumed_residential_for_scenario"
            && allocation["height_weighting"] == "none",
        "indoor allocation lacks the explicit qualified residential assumption"
    );
    let mut fraction = match text(definition, "weight_method")? {
        "mb_uniform_area_to_footprint_union" => (union / area).min(1.0),
        "mb_footprint_area_conditional" => {
            if cell["source_domain_complete"] == true && union > 0.0 {
                1.0
            } else {
                0.0
            }
        }
        _ => anyhow::bail!("unqualified indoor population allocation method"),
    };
    if matches!(
        definition["model_kind"].as_str(),
        Some("ordinal_susceptibility" | "not_estimable")
    ) {
        fraction = 0.0;
    }
    let evaluated = population.map(|p| p * fraction);
    Ok((
        population,
        evaluated,
        population.zip(evaluated).map(|(p, e)| p - e),
    ))
}

fn verify_audit(
    ctx: &Context,
    producer: &DirectProducer,
    bundle: &Value,
    analysis: &Value,
    audit: &Value,
    envelope: &Value,
    recompute_native: bool,
) -> Result<Vec<Value>> {
    let rows: Vec<_> = contracts::rows(bundle, "indoor_viability")
        .iter()
        .filter(|r| r["run_id"] == producer.run["run_id"])
        .collect();
    ensure!(
        audit["schema_version"] == "track05-allocation-audit-1"
            && audit["run_id"] == producer.run["run_id"]
            && audit["protocol_sha256"] == analysis["protocol"]["sha256"]
            && audit["dependency_bundle_sha256s"] == analysis["dependency_bundle_sha256s"]
            && audit["p2_selection_domain_sha256"]
                == analysis["p2_producer"]["selection_domain_sha256"]
            && audit["native_area_crs"] == "EPSG:9473",
        "indoor allocation audit identity differs from selected producer"
    );
    let cells = audit["cells"]
        .as_array()
        .context("indoor cell audit absent")?;
    let actual: BTreeSet<_> = cells
        .iter()
        .map(|c| json!([c["native_area"], c["target_area"]]).to_string())
        .collect();
    ensure!(
        cells.len() == actual.len()
            && actual == expected_cells(bundle, &producer.original["parameters"])?,
        "indoor allocation audit omits or duplicates native cohort cells"
    );
    let mut cell_ids = BTreeSet::new();
    for cell in cells {
        ensure!(
            cell_ids.insert(text(cell, "cell_id")?),
            "duplicate indoor cell ID"
        );
    }
    let domain = p2_domain(producer, analysis)?;
    let tag = sha256_bytes(text(&producer.run, "run_id")?.as_bytes());
    let native = if recompute_native {
        native_cells(ctx, bundle, cells, &domain, &tag[..16])?
    } else {
        BTreeMap::new()
    };
    let definitions: BTreeMap<_, _> = envelope["scenarios"]
        .as_array()
        .context("indoor scenarios absent")?
        .iter()
        .map(|s| {
            Ok((
                text(s, "scenario_manifest_sha256")?.to_owned(),
                &s["definition"],
            ))
        })
        .collect::<Result<_>>()?;
    let mut verified_cells = Vec::new();
    for cell in cells {
        let population = native_population(bundle, cell)?;
        let basis = text(cell, "population_basis")?;
        ensure!(
            ["source_count", "population_estimate"].contains(&basis),
            "unqualified native population basis"
        );
        let status_key = format!("{basis}_status");
        ensure!(
            same_number(&cell["native_population_persons"], &population[basis])
                && cell["native_population_status"] == population[&status_key],
            "indoor cell changes native population value or missingness"
        );
        let matches: Vec<_> = contracts::rows(bundle, "area_crosswalk")
            .iter()
            .filter(|r| {
                r["source_area_type"] == cell["native_area"]["area_type"]
                    && r["source_area_code"] == cell["native_area"]["area_code"]
                    && r["source_geography_version"] == cell["native_area"]["geography_version"]
                    && r["target_area_type"] == cell["target_area"]["area_type"]
                    && r["target_area_code"] == cell["target_area"]["area_code"]
                    && r["target_geography_version"] == cell["target_area"]["geography_version"]
                    && r["weight_basis"] == cell["crosswalk_weight_basis"]
                    && r["reference_period"] == cell["crosswalk_reference_period"]
            })
            .collect();
        ensure!(
            matches.len() == 1,
            "indoor cell crosswalk absent or ambiguous"
        );
        let crosswalk = matches[0];
        ensure!(
            same_number(&cell["crosswalk_weight"], &crosswalk["weight"])
                && same_number(
                    &cell["crosswalk_uncovered_weight"],
                    &crosswalk["uncovered_weight"]
                )
                && cell["crosswalk_weight_basis"]
                    == producer.original["parameters"]["crosswalk_weight_basis"]
                && cell["crosswalk_reference_period"]
                    == producer.original["parameters"]["crosswalk_reference_period"],
            "indoor cell changes its original crosswalk"
        );
        let expected = population[basis]
            .as_f64()
            .map(|p| p * crosswalk["weight"].as_f64().unwrap());
        number_equal(
            &cell["cell_population_persons"],
            expected,
            "native population times crosswalk weight",
        )?;
        if expected.is_none() {
            ensure!(
                cell["cell_population_status"] == population[&status_key],
                "indoor missing native population status changed"
            );
        } else {
            ensure!(
                cell["cell_population_status"] == "estimated",
                "allocated cell population is an estimate"
            );
        }
        if recompute_native {
            let n = native
                .get(text(cell, "cell_id")?)
                .context("native indoor recomputation lost a cell")?;
            for field in [
                "cell_area_m2",
                "native_area_m2",
                "footprint_union_area_m2",
                "raw_footprint_intersection_area_sum_m2",
                "source_domain_intersection_area_m2",
                "source_domain_uncovered_area_m2",
            ] {
                area_equal(&cell[field], finite(&n[field])?, field)?;
            }
            let area = finite(&n["cell_area_m2"])?;
            let union = finite(&n["footprint_union_area_m2"])?;
            let tolerance = 1e-6_f64.max(area * 1e-8);
            let expected_weight = area / finite(&n["native_area_m2"])?;
            ensure!(
                (finite(&cell["crosswalk_weight"])? - expected_weight).abs()
                    <= 1e-8_f64.max(expected_weight.abs() * 1e-8),
                "indoor crosswalk weight differs from native cell area support"
            );
            ensure!(
                finite(&n["cell_difference_m2"])? <= tolerance
                    && finite(&n["union_difference_m2"])? <= tolerance,
                "indoor recorded cell/union geometry differs from native source overlay"
            );
            area_equal(
                &n["reported_unit_sum_m2"],
                union,
                "nonoverlapping union component support",
            )?;
            let complete = domain["source_complete_for_declared_selection"] == true
                && finite(&n["source_domain_uncovered_area_m2"])? <= tolerance;
            ensure!(
                cell["source_domain_complete"] == complete
                    && cell["no_footprints"] == (union == 0.0),
                "indoor domain or footprint absence contradicts native geometry"
            );
            let mut hashes = Vec::new();
            for member in n["members"].as_array().into_iter().flatten() {
                let b = contracts::rows(bundle, "building")
                    .iter()
                    .find(|b| {
                        b["source_release_id"] == member["source_release_id"]
                            && b["source_building_id"] == member["source_building_id"]
                    })
                    .context("native building membership absent")?;
                hashes.push(json!({"source_release_id":b["source_release_id"],"source_building_id":b["source_building_id"],"geometry_sha256":source_geometry_hash(b)?}));
            }
            ensure!(
                sorted(hashes)
                    == sorted(
                        cell["source_geometry_hashes"]["building_keys_and_geometry_hashes"]
                            .as_array()
                            .context("indoor building geometry identities absent")?
                            .clone()
                    ),
                "indoor source footprint membership or geometry differs"
            );
        }
        let entries = cell["scenario_allocations"]
            .as_array()
            .context("indoor cell scenario allocations absent")?;
        let mut seen = BTreeSet::new();
        for entry in entries {
            let hash = text(entry, "scenario_manifest_sha256")?;
            ensure!(
                seen.insert(hash),
                "duplicate indoor cell scenario allocation"
            );
            let definition = definitions
                .get(hash)
                .context("cell scenario is outside exact producing definitions")?;
            ensure!(
                entry["scenario_id"] == definition["scenario_id"]
                    && entry["weight_method"] == definition["weight_method"],
                "indoor cell scenario identity differs"
            );
            let values = allocations(cell, definition)?;
            for (field, value) in POPULATION.iter().zip([values.0, values.1, values.2]) {
                number_equal(&entry[*field], value, field)?;
                let expected_status = if value.is_some() {
                    "estimated"
                } else {
                    text(population, &status_key)?
                };
                ensure!(
                    entry[format!("{field}_status")] == expected_status,
                    "indoor cell allocation missingness differs"
                );
            }
            let units = cell["union_component_units"].as_array().unwrap();
            let weights = entry["unit_weights"]
                .as_array()
                .context("indoor unit weights absent")?;
            ensure!(
                weights.len() == units.len(),
                "indoor component weights omit source support"
            );
            let union = finite(&cell["footprint_union_area_m2"])?;
            let mut unit_ids = BTreeSet::new();
            for w in weights {
                let id = text(w, "unit_id")?;
                ensure!(unit_ids.insert(id), "duplicate indoor component weight");
                let unit = units
                    .iter()
                    .find(|u| u["unit_id"] == id)
                    .context("indoor component weight outside support")?;
                let expected = values.1.map(|p| {
                    if union > 0.0 {
                        p * unit["area_m2"].as_f64().unwrap() / union
                    } else {
                        0.0
                    }
                });
                number_equal(&w["weight_persons"], expected, "component weight")?;
                ensure!(
                    w["weight_persons_status"]
                        == if expected.is_some() {
                            "estimated"
                        } else {
                            text(population, &status_key)?
                        },
                    "indoor component weight missingness differs"
                );
            }
            number_equal(
                &entry["partial_known_population"],
                Some(values.0.unwrap_or(0.0)),
                "cell partial known population",
            )?;
            ensure!(
                entry["missing_population_cell_count"] == u64::from(values.0.is_none()),
                "indoor cell missing population count differs"
            );
        }
        ensure!(
            seen.len() == definitions.len(),
            "indoor cell is missing a selected scenario allocation"
        );
        verified_cells.push(cell);
    }
    let declared_summaries = audit["target_summaries"]
        .as_array()
        .context("indoor target audit absent")?;
    ensure!(
        declared_summaries.len() == rows.len(),
        "indoor target audit count differs from canonical result count"
    );
    let mut summaries = Vec::new();
    for row in rows {
        let parameters = &producer.original["parameters"];
        for field in [
            "population_concept",
            "population_basis",
            "reference_period",
            "period_type",
            "date_precision",
        ] {
            ensure!(
                row[field] == parameters[field],
                "indoor result changes target population or temporal meaning"
            );
        }
        let population = target_population(bundle, row, parameters)?;
        let basis = text(parameters, "population_basis")?;
        let target_cells: Vec<_> = verified_cells
            .iter()
            .copied()
            .filter(|c| same_area(row, &c["target_area"]))
            .collect();
        ensure!(
            !target_cells.is_empty(),
            "canonical indoor area has no audited source support"
        );
        let hash = text(row, "scenario_manifest_sha256")?;
        let definition = definitions
            .get(hash)
            .context("canonical indoor scenario definition missing")?;
        let mut values = [Some(0.0); 3];
        let mut partial = 0.0;
        let mut missing = 0_u64;
        let mut zero = 0_u64;
        let mut incomplete = 0_u64;
        let mut no_footprints = 0_u64;
        for c in target_cells {
            let v = allocations(c, definition)?;
            for (sum, value) in values.iter_mut().zip([v.0, v.1, v.2]) {
                *sum = sum.zip(value).map(|(a, b)| a + b);
            }
            if let Some(p) = v.0 {
                partial += p;
                if p == 0.0 {
                    zero += 1;
                }
            } else {
                missing += 1;
            }
            if c["source_domain_complete"] != true {
                incomplete += 1;
            }
            if c["no_footprints"] == true {
                no_footprints += 1;
            }
        }
        let declared: Vec<_> = declared_summaries
            .iter()
            .filter(|s| same_area(row, &s["target_area"]) && s["scenario_manifest_sha256"] == hash)
            .collect();
        ensure!(
            declared.len() == 1,
            "indoor canonical target summary absent or ambiguous"
        );
        let declared = declared[0];
        number_equal(&population[basis], values[0], "native target denominator")?;
        for (field, value) in POPULATION.iter().zip(values) {
            number_equal(&row[*field], value, field)?;
            number_equal(&declared[*field], value, field)?;
            ensure!(
                row[format!("{field}_status")] == declared[format!("{field}_status")]
                    && row[format!("{field}_status")]
                        == if value.is_some() {
                            "estimated"
                        } else {
                            text(population, &format!("{basis}_status"))?
                        },
                "indoor canonical and audit population statuses differ"
            );
        }
        let model = crate::indoor_analysis::model_evaluation(definition)?;
        for field in ["attenuation_lower_db", "attenuation_upper_db"] {
            number_equal(&row[field], model[field].as_f64(), field)?;
            ensure!(
                row[format!("{field}_status")]
                    == if model[field].is_number() {
                        "estimated"
                    } else {
                        "unknown"
                    },
                "indoor attenuation status differs from model support"
            );
        }
        let threshold = definition["model_parameters"]["exposure_predicate"]["threshold"].as_f64();
        let exposure = values[0].zip(threshold).map(|(eligible, t)| {
            let evaluated = values[1].unwrap_or(0.0);
            let lower = if model["attenuation_lower_db"]
                .as_f64()
                .is_some_and(|n| n >= t)
            {
                evaluated
            } else {
                0.0
            };
            let upper = if model["attenuation_upper_db"]
                .as_f64()
                .is_some_and(|n| n >= t)
            {
                evaluated
            } else {
                0.0
            };
            (
                lower,
                (upper + (eligible - evaluated).max(0.0)).min(eligible),
            )
        });
        number_equal(
            &row["exposed_population_lower_persons"],
            exposure.map(|v| v.0),
            "lower exposed population",
        )?;
        number_equal(
            &row["exposed_population_upper_persons"],
            exposure.map(|v| v.1),
            "upper exposed population",
        )?;
        let expected_assessment = if model["attenuation_lower_db"].is_number() {
            "scenario_only"
        } else {
            "not_estimable"
        };
        ensure!(
            row["assessment_status"] == expected_assessment,
            "indoor assessment state contradicts quantitative support"
        );
        number_equal(
            &declared["partial_known_population"],
            Some(partial),
            "partial known population",
        )?;
        for (field, value) in [
            ("missing_population_cell_count", missing),
            ("zero_population_cell_count", zero),
            ("source_domain_incomplete_cell_count", incomplete),
            ("no_footprint_cell_count", no_footprints),
        ] {
            ensure!(
                declared[field] == value,
                "indoor target audit contradicts {field}"
            );
        }
        ensure!(
            row["calibrated_score"].is_null()
                && row["score_lower"].is_null()
                && row["score_upper"].is_null()
                && row["validation_receipt_uri"].is_null()
                && row["validation_receipt_sha256"].is_null()
                && ["scenario_only", "not_estimable"].contains(&text(row, "assessment_status")?),
            "indoor scenario integrity cannot certify a calibrated service score"
        );
        let fraction = values[0]
            .filter(|n| *n > 0.0)
            .zip(values[1])
            .map(|(p, e)| e / p);
        let fraction_status = if fraction.is_some() {
            "estimated"
        } else if values[0] == Some(0.0) {
            "not_applicable"
        } else {
            text(row, "eligible_population_persons_status")?
        };
        summaries.push(json!({"area":fields(row,AREA),"scenario_manifest_sha256":hash,"partial_known_population_persons":partial,"missing_population_cell_count":missing,"zero_population_cell_count":zero,"source_domain_incomplete_cell_count":incomplete,"no_footprint_cell_count":no_footprints,"evaluated_fraction":fraction,"evaluated_fraction_status":fraction_status,"source_domain_complete":incomplete==0}));
    }
    Ok(sorted(summaries))
}

fn canonical_projection(rows: &[Value]) -> Vec<Value> {
    let mut projection = rows.to_vec();
    for row in &mut projection {
        row.as_object_mut().unwrap().remove("run_id");
    }
    sorted(projection)
}

fn verify_cohort(
    producer: &DirectProducer,
    bundle: &Value,
    protocol: &Value,
    audit: &Value,
) -> Result<()> {
    let cohort = artifact(
        &producer.directory,
        &producer.run,
        "indoor-cohort-receipt.json",
    )?;
    ensure!(
        sha256_file(&producer.directory.join("indoor-cohort-receipt.json"))?
            == producer.original["parameters"]["cohort_receipt"]["sha256"]
            && cohort["status"] == "passed",
        "indoor cohort receipt identity differs"
    );
    let policy = &protocol["complete_population_support"];
    ensure!(
        policy["sha256"] == producer.original["parameters"]["cohort_receipt"]["sha256"],
        "indoor cohort differs from frozen protocol"
    );
    let membership = policy["full_cohort_manifest"]
        .as_object()
        .context("indoor frozen native cohort absent")?;
    let parameters = &producer.original["parameters"];
    let targets = parameters["target_areas"]
        .as_array()
        .context("indoor frozen target cohort absent")?;
    ensure!(
        membership.keys().cloned().collect::<BTreeSet<_>>()
            == targets
                .iter()
                .map(|a| text(a, "area_code").map(str::to_owned))
                .collect::<Result<BTreeSet<_>>>()?,
        "indoor selected targets differ from frozen complete cohort"
    );
    for (parameter, frozen) in [
        ("population_concept", "target_population_concept"),
        ("population_basis", "target_population_basis"),
        ("reference_period", "population_reference_period"),
        ("crosswalk_weight_basis", "crosswalk_weight_basis"),
        ("crosswalk_reference_period", "crosswalk_reference_period"),
    ] {
        ensure!(
            parameters[parameter] == policy[frozen],
            "indoor population meaning differs from frozen protocol"
        );
    }
    let cells = audit["cells"]
        .as_array()
        .context("indoor allocation cells absent")?;
    let mut all_native = BTreeMap::new();
    for (target, members) in membership {
        let declared: BTreeSet<_> = members
            .as_array()
            .context("indoor frozen target members absent")?
            .iter()
            .map(|v| v.as_str().context("indoor cohort identifiers must be text"))
            .collect::<Result<_>>()?;
        let selected: Vec<_> = cells
            .iter()
            .filter(|c| c["target_area"]["area_code"] == *target)
            .collect();
        let actual: BTreeSet<_> = selected
            .iter()
            .map(|c| text(&c["native_area"], "area_code"))
            .collect::<Result<_>>()?;
        ensure!(
            actual == declared && actual.len() == selected.len(),
            "indoor audit omits or duplicates a frozen cohort member including observed zero"
        );
        for c in selected {
            ensure!(
                c["native_area"]["area_type"] == "MB"
                    && c["native_area"]["geography_version"] == policy["geography_version"]
                    && c["target_area"]["area_type"] == "SA1"
                    && c["target_area"]["geography_version"] == policy["geography_version"]
                    && c["population_concept"] == policy["native_population_concept"]
                    && c["population_basis"] == policy["native_population_basis"]
                    && c["reference_period"] == policy["population_reference_period"],
                "indoor native cohort meaning differs from frozen policy"
            );
            let row = native_population(bundle, c)?;
            all_native.insert(area_key(&c["native_area"]), row.clone());
        }
    }
    let recorded = cohort["native_population_rows"]
        .as_array()
        .context("indoor frozen native population records absent")?;
    ensure!(
        sorted(recorded.clone()) == sorted(all_native.values().cloned().collect()),
        "indoor native population differs from its frozen cohort receipt"
    );
    let target_rows = targets
        .iter()
        .map(|target| target_population(bundle, target, parameters).cloned())
        .collect::<Result<Vec<_>>>()?;
    ensure!(
        sorted(target_rows.clone())
            == sorted(
                cohort["sa1_population_rows"]
                    .as_array()
                    .context("indoor frozen target population records absent")?
                    .clone()
            ),
        "indoor target population differs from its frozen cohort receipt"
    );
    if let Some(estimates) = policy["target_population_estimates"].as_object() {
        ensure!(
            estimates.len() == targets.len(),
            "indoor frozen target estimate count differs"
        );
        for row in &target_rows {
            let value = estimates
                .get(text(row, "area_code")?)
                .context("indoor frozen target estimate absent")?;
            number_equal(
                value,
                row[text(parameters, "population_basis")?].as_f64(),
                "frozen target population estimate",
            )?;
        }
    }
    let native_basis = text(policy, "native_population_basis")?;
    let mut known = 0.0;
    let mut uncovered = 0.0;
    let mut missing = 0_u64;
    let mut zero = 0_u64;
    for (key, row) in &all_native {
        let selected: Vec<_> = cells
            .iter()
            .filter(|cell| area_key(&cell["native_area"]) == *key)
            .collect();
        let weight = selected
            .iter()
            .map(|cell| finite(&cell["crosswalk_weight"]))
            .collect::<Result<Vec<_>>>()?
            .iter()
            .sum::<f64>();
        ensure!(
            weight > 0.0 && weight <= 1.0 + 1e-8,
            "indoor native source mass is allocated more than once"
        );
        let remainder = (1.0 - weight).max(0.0);
        for cell in selected {
            number_equal(
                &cell["crosswalk_uncovered_weight"],
                Some(remainder),
                "native crosswalk uncovered weight",
            )?;
        }
        if let Some(value) = row[native_basis].as_f64() {
            known += value;
            uncovered += value * remainder;
            zero += u64::from(value == 0.0);
        } else {
            missing += 1;
        }
    }
    ensure!(
        policy["native_mb_count"] == all_native.len() && policy["observed_zero_mb_count"] == zero,
        "indoor complete or observed-zero native cohort count differs"
    );
    number_equal(
        &policy["native_population_total_persons"],
        (missing == 0).then_some(known),
        "frozen native population total",
    )?;
    let mass = &audit["global_native_mass"];
    for (field, expected) in [
        ("source_population", (missing == 0).then_some(known)),
        (
            "allocated_target_population",
            (missing == 0).then_some(known - uncovered),
        ),
        (
            "crosswalk_uncovered_population",
            (missing == 0).then_some(uncovered),
        ),
        ("known_partial_source_population", Some(known)),
    ] {
        number_equal(&mass[field], expected, field)?;
    }
    ensure!(
        mass["complete_native_mb_count"] == all_native.len()
            && mass["missing_native_population_count"] == missing
            && mass["observed_zero_mb_count"] == zero,
        "indoor global native support count differs"
    );
    Ok(())
}

fn verify_context(
    ctx: &Context,
    producer: &DirectProducer,
    bundle: &Value,
    analysis: &Value,
) -> Result<Vec<Value>> {
    let context = &analysis["native_context"];
    for (array, table) in [("health_and_seifa", "covariate"), ("mmm", "classification")] {
        for claimed in context[array]
            .as_array()
            .context("indoor native contextual rows absent")?
        {
            let mut canonical = claimed.clone();
            canonical.as_object_mut().unwrap().remove("native_area");
            canonical.as_object_mut().unwrap().remove("source_sha256");
            ensure!(
                same_area(&canonical, &claimed["native_area"]),
                "indoor context relabels native geographical support"
            );
            let matches: Vec<_> = contracts::rows(bundle, table)
                .iter()
                .filter(|r| {
                    let mut r = (*r).clone();
                    r.as_object_mut().unwrap().remove("run_id");
                    r == canonical
                })
                .collect();
            ensure!(
                matches.len() == 1,
                "indoor contextual values or statuses differ from native source rows"
            );
            ensure!(
                contracts::rows(&ctx.bundle, "source_release")
                    .iter()
                    .any(|s| s["source_release_id"] == claimed["source_release_id"]
                        && s["sha256"] == claimed["source_sha256"]),
                "indoor context source hash differs"
            );
        }
    }
    ensure!(
        context["health_rates_downscaled"] == false
            && context["empirical_rural_holdout_validated"] == false,
        "indoor context claims unperformed downscaling or rural validation"
    );
    // Bind the bounded terrain summary to its actual P2 inventory. Raster cells,
    // source paths and transforms stay outside the portable report projection.
    p2_domain(producer, analysis)?;
    let original: Job = serde_json::from_value(producer.original.clone())?;
    let dependency = original
        .dependencies
        .iter()
        .find(|d| d.sha256 == analysis["p2_producer"]["bundle_sha256"])
        .context("indoor terrain producer absent")?;
    let directory = dependency
        .path
        .parent()
        .context("indoor terrain producer directory absent")?;
    let manifest = contracts::read_json(&directory.join("manifest.json"))?;
    let grid = artifact(directory, &manifest, "terrain-cells.json")?;
    let artifact_sha256 = sha256_file(&directory.join("terrain-cells.json"))?;
    ensure!(
        grid["schema_version"] == "track05-terrain-cells-1",
        "indoor native terrain cell artifact schema differs"
    );
    let claims = context["terrain"]
        .as_array()
        .context("indoor terrain context absent")?;
    let tiles = contracts::rows(bundle, "terrain_tile");
    ensure!(
        claims.len() == tiles.len() && !tiles.is_empty(),
        "indoor terrain context omits native support"
    );
    let mut safe = Vec::new();
    for tile in tiles {
        let matches: Vec<_> = claims
            .iter()
            .filter(|c| {
                c["asset_id"] == tile["asset_id"]
                    && c["source_release_id"] == tile["source_release_id"]
            })
            .collect();
        ensure!(
            matches.len() == 1,
            "indoor terrain context absent or ambiguous"
        );
        let claim = matches[0];
        for (key, value) in tile
            .as_object()
            .context("indoor native terrain row absent")?
        {
            if key != "geometry" && key != "run_id" {
                ensure!(
                    claim[key] == *value,
                    "indoor terrain context changes a native field"
                );
            }
        }
        ensure!(
            grid["asset_sha256"] == tile["asset_sha256"]
                && grid["source_release_id"] == tile["source_release_id"],
            "indoor terrain cell artifact source differs"
        );
        let qualification = &claim["native_mask_qualification"];
        ensure!(
            qualification["artifact"] == "terrain-cells.json"
                && qualification["artifact_sha256"] == artifact_sha256
                && qualification["import_run_id"] == manifest["run_id"]
                && qualification["manifest_sha256"] == analysis["p2_producer"]["manifest_sha256"],
            "indoor terrain mask qualification identity differs"
        );
        for key in ["summary", "geotransform", "native_mask", "native_nodata"] {
            ensure!(
                claim["native_grid_metadata"][key] == grid[key],
                "indoor terrain context changes native grid support"
            );
        }
        ensure!(
            claim["usage"] == "context_only"
                && claim["native_grid_metadata"]["usage"] == "context_only",
            "indoor terrain context acquired an unsupported propagation role"
        );
        let count = grid["summary"]["pixel_count"]
            .as_u64()
            .context("indoor terrain pixel count absent")?;
        let valid = grid["summary"]["valid_cells"]
            .as_u64()
            .context("indoor terrain valid count absent")?;
        ensure!(
            valid <= count,
            "indoor terrain support count exceeds native grid"
        );
        let mut value = fields(
            tile,
            &[
                "asset_id",
                "asset_sha256",
                "source_release_id",
                "acquired_from",
                "acquired_to",
                "published_at",
                "date_precision",
                "horizontal_crs",
                "vertical_crs",
                "vertical_crs_status",
                "height_unit",
                "height_unit_status",
                "nodata_encoding",
                "nodata_status",
                "pixel_size_x",
                "pixel_size_y",
                "pixel_size_unit",
                "product_kind",
            ],
        );
        value["usage"] = json!("context_only");
        value["native_capture_status"] = json!(if tile["acquired_from"].is_null() {
            "unknown"
        } else {
            "source_documented"
        });
        value["native_grid_support"] = json!({"summary":grid["summary"],"native_nodata":grid["native_nodata"],"invalid_cell_count":count-valid,"incomplete_support":valid<count,"mask_qualification":qualification,"interpretation":"Native terrain context only; masked or nodata cells are unavailable and do not alter entry-loss or population allocation formulas"});
        safe.push(value);
    }
    Ok(sorted(safe))
}

fn context(bundle: &Value, targets: &[Value]) -> Value {
    let classifications: Vec<_> = contracts::rows(bundle, "classification")
        .iter()
        .filter(|r| targets.iter().any(|a| same_area(r, a)))
        .cloned()
        .collect();
    let absent: Vec<_> = targets
        .iter()
        .filter(|a| !classifications.iter().any(|r| same_area(r, a)))
        .cloned()
        .collect();
    json!({
        "classifications":sorted(classifications),
        "areas_with_classification_unavailable":absent,
        "covariates_at_native_support":sorted(contracts::rows(bundle,"covariate").to_vec()),
        "covariate_to_target_area_linkage":"unlinked_native_context_panels_no_downscaling",
        "empirical_rural_validation_performed":false,
        "interpretation":"Every native class and assignment weight is retained. Covariates remain at their original geographical support; no ecological value describes an individual."
    })
}

fn endpoint_panels(value: &Value) -> Result<Value> {
    let panels = value
        .as_array()
        .context("indoor endpoint scenarios absent")?;
    ensure!(!panels.is_empty(), "indoor endpoint scenarios empty");
    let mut ids = BTreeSet::new();
    let mut result = Vec::new();
    for panel in panels {
        ensure!(
            ids.insert(text(panel, "scenario_id")?),
            "duplicate indoor endpoint scenario"
        );
        ensure!(
            finite(&panel["minimum_upload_mbps"])? > 0.0
                && finite(&panel["maximum_rtt_ms"])? > 0.0
                && panel["assessment_status"] == "not_estimable"
                && panel["matched_sample_count"] == 0
                && panel["clinical_universality_claim"] == false,
            "indoor endpoint panel claims unsupported empirical validation"
        );
        let mut copy = panel.clone();
        copy["calibrated_score"] = Value::Null;
        copy["calibrated_score_status"] = json!("not_applicable");
        copy["admitted_joint_sample_count"] = json!(0);
        result.push(copy);
    }
    Ok(json!(sorted(result)))
}

/// Inspect exact selected runs. The report repeats identity/arithmetic checks;
/// native overlay is performed by validation and bound by that actual producer.
pub(crate) fn inspect(ctx: &Context, ids: &[String], recompute_native: bool) -> Result<Value> {
    ensure!(
        !ids.is_empty() && ids.len() <= 100,
        "indoor selection requires one to 100 producers"
    );
    let requested: BTreeSet<_> = ids.iter().cloned().collect();
    ensure!(
        requested.len() == ids.len(),
        "duplicate selected indoor analysis run"
    );
    let (protocol, protocol_hash) = protocol(ctx)?;
    let mut producers = Vec::new();
    let mut results = Vec::new();
    let mut supports = Vec::new();
    let mut scenarios = BTreeMap::new();
    let mut contexts = Vec::new();
    let mut scientific_keys = BTreeSet::new();
    let mut endpoints = None;
    for id in requested {
        let producer = direct_producer(ctx, &id, "indoor-scenarios")?;
        let original = &producer.original["parameters"];
        ensure!(
            original["protocol_sha256"] == protocol_hash
                && original["protocol_id"] == protocol["protocol_id"]
                && producer.original["assets"]
                    .as_array()
                    .context("indoor original assets absent")?
                    .iter()
                    .any(|a| a["role"] == "protocol" && a["receipt"]["sha256"] == protocol_hash),
            "indoor producer uses a different frozen protocol"
        );
        let envelope = crate::indoor_analysis::protocol_bound_definitions(&protocol, original)?;
        ensure!(
            producer.run["parameters"]["indoor_contracts"] == envelope,
            "indoor producing definitions differ from original job"
        );
        let analysis = artifact(&producer.directory, &producer.run, "indoor-analysis.json")?;
        let audit = artifact(
            &producer.directory,
            &producer.run,
            "indoor-allocation-audit.json",
        )?;
        ensure!(
            analysis["schema_version"] == "track05-analysis-1"
                && analysis["run_id"] == id
                && analysis["protocol"]["sha256"] == protocol_hash
                && analysis["hash_algorithm"] == indoor_contracts::HASH_ALGORITHM,
            "indoor analysis artifact identity differs"
        );
        let actual_dependencies = producer.original["dependencies"]
            .as_array()
            .context("indoor original dependencies absent")?
            .iter()
            .map(|d| d["sha256"].clone())
            .collect::<Vec<_>>();
        ensure!(
            sorted(actual_dependencies.clone())
                == sorted(
                    analysis["dependency_bundle_sha256s"]
                        .as_array()
                        .context("indoor analysis dependencies absent")?
                        .clone()
                ),
            "indoor analysis dependency hashes differ"
        );
        let bundle = projected_bundle(&producer.directory.join("bundle.json"))?;
        verify_cohort(&producer, &bundle, &protocol, &audit)?;
        let terrain = verify_context(ctx, &producer, &bundle, &analysis)?;
        let rows: Vec<_> = contracts::rows(&bundle, "indoor_viability")
            .iter()
            .filter(|r| r["run_id"] == id)
            .cloned()
            .collect();
        let targets = original["target_areas"]
            .as_array()
            .context("indoor original targets absent")?;
        let definitions = envelope["scenarios"]
            .as_array()
            .context("indoor definitions absent")?;
        ensure!(
            rows.len() == targets.len() * definitions.len(),
            "indoor producer is missing target/scenario result rows"
        );
        for row in &rows {
            ensure!(
                targets.iter().any(|a| same_area(row, a)),
                "indoor result outside selected area cohort"
            );
            let mut key = row.clone();
            key.as_object_mut().unwrap().remove("run_id");
            let key = fields(
                &key,
                &[
                    "area_type",
                    "area_code",
                    "geography_version",
                    "period_start",
                    "period_end",
                    "network_scope_id",
                    "scenario_id",
                    "model_version",
                    "metric_kind",
                ],
            );
            ensure!(
                scientific_keys.insert(key.to_string()),
                "duplicate scientific indoor result selected from replay or overlapping producers"
            );
        }
        let source_hashes: Vec<_> = producer.run["inputs"]
            .as_array()
            .context("indoor producer source inputs absent")?
            .iter()
            .map(|source| fields(source, &["source_release_id", "sha256"]))
            .collect();
        ensure!(
            indoor_contracts::definition_sha256(&analysis["scientific_projection"])?
                == analysis["scientific_projection_sha256"]
                && analysis["scientific_projection"]["protocol_sha256"] == protocol_hash
                && analysis["scientific_projection"]["resolved_scenario_definitions"] == envelope
                && analysis["scientific_projection"]["allocation_summaries"]
                    == audit["target_summaries"]
                && analysis["scientific_projection"]["native_context"]
                    == analysis["native_context"]
                && sorted(
                    analysis["scientific_projection"]["source_hashes"]
                        .as_array()
                        .context("indoor projection source hashes absent")?
                        .clone()
                ) == sorted(source_hashes)
                && sorted(
                    analysis["scientific_projection"]["canonical_result_rows"]
                        .as_array()
                        .context("indoor scientific projection rows absent")?
                        .clone()
                ) == canonical_projection(&rows),
            "indoor scientific projection or canonical values differ"
        );
        let models = analysis["model_evaluations"]
            .as_array()
            .context("indoor model evaluations absent")?;
        ensure!(
            models.len() == definitions.len(),
            "indoor model evaluations omit or add scenarios"
        );
        for scenario in definitions {
            let definition = &scenario["definition"];
            let hash = text(scenario, "scenario_manifest_sha256")?;
            ensure!(
                indoor_contracts::definition_sha256(definition)? == hash,
                "indoor scenario definition hash differs"
            );
            let matches: Vec<_> = models
                .iter()
                .filter(|m| m["scenario_manifest_sha256"] == hash)
                .collect();
            ensure!(
                matches.len() == 1,
                "indoor model evaluation absent or ambiguous"
            );
            let expected = crate::indoor_analysis::model_evaluation(definition)?;
            ensure!(
                *matches[0] == expected,
                "indoor model evaluation differs from its qualified parameter definition"
            );
            if let Some(prior) = scenarios.insert(hash.to_owned(), scenario.clone()) {
                ensure!(
                    prior == *scenario,
                    "conflicting selected indoor scenario definitions"
                );
            }
        }
        let support = verify_audit(
            ctx,
            &producer,
            &bundle,
            &analysis,
            &audit,
            &envelope,
            recompute_native,
        )?;
        let panels = endpoint_panels(&analysis["illustrative_endpoint_sensitivities"])?;
        ensure!(
            analysis["illustrative_endpoint_sensitivities"]
                == original["illustrative_endpoint_sensitivities"]
                && original["illustrative_endpoint_sensitivities"]
                    == protocol["illustrative_endpoint_sensitivities"],
            "indoor endpoint thresholds differ from frozen protocol"
        );
        if let Some(prior) = &endpoints {
            ensure!(*prior == panels, "incompatible endpoint scenario cohorts");
        }
        endpoints = Some(panels);
        contexts.push(json!({"analysis_run_id":id,"native_context":context(&bundle,targets),"terrain":terrain}));
        let sources: Vec<_> = producer.run["inputs"]
            .as_array()
            .context("indoor producer source inputs absent")?
            .iter()
            .map(|s| fields(s, &["source_release_id", "sha256"]))
            .collect();
        producers.push(json!({
            "analysis_run_id":id,"bundle_sha256":producer.bundle_sha256,"manifest_sha256":producer.manifest_sha256,
            "code_commit":producer.run["code_commit"],"build_source_dirty":producer.run["parameters"]["build_source_dirty"],"executable_sha256":producer.run["parameters"]["executable_sha256"],
            "scenario_manifest_sha256s":definitions.iter().map(|s|s["scenario_manifest_sha256"].clone()).collect::<Vec<_>>(),
            "scientific_projection_sha256":analysis["scientific_projection_sha256"],
            "analysis_artifact_sha256":sha256_file(&producer.directory.join("indoor-analysis.json"))?,
            "audit_artifact_sha256":sha256_file(&producer.directory.join("indoor-allocation-audit.json"))?,
            "dependency_bundle_sha256s":sorted(actual_dependencies),"source_asset_sha256s":sorted(sources)
        }));
        results.extend(rows);
        supports.extend(support);
    }
    Ok(
        json!({"protocol":{"protocol_id":protocol["protocol_id"],"sha256":protocol_hash,"prospective_preregistration_verified":false},"selected_producers":sorted(producers),"canonical_rows":sorted(results),"area_support":sorted(supports),"scenarios":scenarios.into_values().collect::<Vec<_>>(),"context":sorted(contexts),"illustrative_endpoint_sensitivities":endpoints,"scientific_review_state":STATE}),
    )
}

pub(crate) fn future_requirements() -> Value {
    json!({
        "status":"not_performed_no_admitted_joint_indoor_measurements",
        "setting":"Verified indoor location/context; same-support upload and correctly defined RTT, exact network/technology and timestamps",
        "holdouts":"Predeclare separate geographical/building-cluster and temporal holdouts before fitting; never reuse held-out outcomes for model selection",
        "dependence":"Identify repeated tests/devices without publishing identities and use clustered evaluation/uncertainty",
        "transportability":"Report supported rurality, network, device and time strata, absent strata and measurement-selection limitations",
        "acceptance":"Prespecify the estimand and performance criteria before observing validation results; no universal sample size or clinical threshold is inferred",
        "unavailable_substitutes":"Signal strength, outdoor tiers, marginal tile means and separate upload/latency samples do not establish joint indoor adequacy"
    })
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        p.validation_kind == "scenario_integrity_and_support_v1"
            && p.empirical_validation == "unavailable_no_admitted_joint_indoor_holdout",
        "indoor validation supports scenario integrity only; empirical calibration is unavailable"
    );
    let selection = inspect(ctx, &p.analysis_run_ids, true)?;
    let receipt = json!({
        "schema_version":"track05-scenario-validation-1","validation_run_id":ctx.run_id,
        "status":"passed","qualification_kind":"scenario_integrity_and_support_only",
        "empirical_calibration":"unavailable","empirical_model_validated":false,"calibration_receipt_created":false,
        "protocol_sha256":selection["protocol"]["sha256"],"selected_producers":selection["selected_producers"],
        "selection":selection,"checks":["actual_direct_producer_and_complete_artifact_identity","frozen_protocol_and_typed_model_definition_hashes","native_source_cell_and_footprint_union_recompute","exact_population_crosswalk_and_component_mass","complete_target_scenario_result_set","missing_suppressed_zero_and_unevaluated_support","null_calibrated_scores","native_context_and_unavailable_joint_endpoint_panels"],
        "future_empirical_requirements":future_requirements(),"scientific_review_state":STATE,
        "limitations":["This verifies scenario software and source support; it is not empirical indoor service validation.","Footprint detection, residential use and household occupancy remain uncertain.","Model quantiles are not a confidence interval for local service adequacy."]
    });
    fs::create_dir_all(ctx.output.join("validation"))?;
    save(
        &ctx.output.join("validation/indoor-validation.json"),
        &receipt,
    )?;
    Ok(
        json!({"validation_artifact":"validation/indoor-validation.json","validation_artifact_sha256":sha256_file(&ctx.output.join("validation/indoor-validation.json"))?,"qualification_kind":"scenario_integrity_and_support_only","empirical_calibration":"unavailable","empirical_model_validated":false,"calibration_receipt_created":false,"analysis_run_ids":p.analysis_run_ids,"scientific_review_state":STATE}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn native_numeric_identity_preserves_value_and_missingness() {
        assert!(same_number(&json!(80.0), &json!(80)));
        assert!(same_number(&json!(0.0), &json!(0)));
        assert!(same_number(&Value::Null, &Value::Null));
        assert!(!same_number(&Value::Null, &json!(0)));
        assert!(!same_number(&json!(80.000000001), &json!(80)));
        assert!(area_equal(&json!(1e-12), 1e-12, "positive sliver").is_ok());
        assert!(area_equal(&json!(0.0), 1e-12, "positive sliver").is_err());
    }
    fn definition(method: &str) -> Value {
        json!({"weight_method":method,"model_parameters":{"population_allocation":{"residential_assumption":"all_selected_footprints_assumed_residential_for_scenario","height_weighting":"none"}}})
    }
    #[test]
    fn support_preserves_missing_zero_and_unallocated_population() {
        let mut cell = json!({"cell_population_persons":100.0,"cell_area_m2":100.0,"footprint_union_area_m2":50.0,"source_domain_complete":true});
        assert_eq!(
            allocations(&cell, &definition("mb_uniform_area_to_footprint_union")).unwrap(),
            (Some(100.0), Some(50.0), Some(50.0))
        );
        assert_eq!(
            allocations(&cell, &definition("mb_footprint_area_conditional")).unwrap(),
            (Some(100.0), Some(100.0), Some(0.0))
        );
        cell["source_domain_complete"] = json!(false);
        assert_eq!(
            allocations(&cell, &definition("mb_footprint_area_conditional")).unwrap(),
            (Some(100.0), Some(0.0), Some(100.0))
        );
        cell["cell_population_persons"] = Value::Null;
        assert_eq!(
            allocations(&cell, &definition("mb_uniform_area_to_footprint_union")).unwrap(),
            (None, None, None)
        );
        cell["cell_population_persons"] = json!(0.0);
        assert_eq!(
            allocations(&cell, &definition("mb_uniform_area_to_footprint_union")).unwrap(),
            (Some(0.0), Some(0.0), Some(0.0))
        );
    }
    #[test]
    fn no_footprint_does_not_remove_residents_or_create_a_score() {
        let c = json!({"cell_population_persons":40.0,"cell_area_m2":100.0,"footprint_union_area_m2":0.0,"source_domain_complete":true});
        for method in [
            "mb_uniform_area_to_footprint_union",
            "mb_footprint_area_conditional",
        ] {
            assert_eq!(
                allocations(&c, &definition(method)).unwrap(),
                (Some(40.0), Some(0.0), Some(40.0))
            );
        }
    }
    #[test]
    fn projection_retains_every_scientific_field() {
        let row = json!({"run_id":"volatile","eligible_population_persons":null,"eligible_population_persons_status":"suppressed","area_code":"001","feature_source_hashes":[{"source_release_id":"s","sha256":"h"}]});
        let projection = canonical_projection(std::slice::from_ref(&row));
        assert!(projection[0].get("run_id").is_none());
        let mut expected = row;
        expected.as_object_mut().unwrap().remove("run_id");
        assert_eq!(projection[0], expected);
    }
    #[test]
    fn endpoint_validation_rejects_fabricated_samples() {
        let mut p = json!([{"scenario_id":"x","minimum_upload_mbps":5,"maximum_rtt_ms":100,"assessment_status":"not_estimable","matched_sample_count":0,"clinical_universality_claim":false}]);
        assert!(endpoint_panels(&p).is_ok());
        p[0]["matched_sample_count"] = json!(1);
        assert!(endpoint_panels(&p).is_err());
    }
}
