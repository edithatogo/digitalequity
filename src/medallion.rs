//! Frozen references to existing Bronze sources and verified native Silver/Gold runs.
//! Layer names classify artifacts; they confer no scientific or publication permission.
mod python;

use crate::{contracts, runtime};
use anyhow::{Context as _, Result, bail, ensure};
use runtime::{Asset, FileRef};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::Write,
    path::{Component, Path, PathBuf},
};

const VERSION: &str = "1.0.0";
const PYTHON_VERSION: &str = "1.1.0";
const KIND: &str = "dhe-medallion-reference-catalogue";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inventory {
    schema_version: String,
    sources: Vec<Asset>,
    runs: Vec<FileRef>,
    #[serde(default)]
    python: Option<Value>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Layer {
    Silver,
    Gold,
}

impl Layer {
    fn name(self) -> &'static str {
        match self {
            Self::Silver => "silver",
            Self::Gold => "gold",
        }
    }
}

fn table_layer(name: &str) -> Result<Layer> {
    match name {
        "coverage_discrepancy"
        | "care_access"
        | "corridor_risk"
        | "corridor_area_allocation"
        | "isolation_scenario"
        | "indoor_viability"
        | "event_study_estimate" => Ok(Layer::Gold),
        "source_release"
        | "run_manifest"
        | "area"
        | "area_crosswalk"
        | "population"
        | "covariate"
        | "classification"
        | "coverage_domain"
        | "coverage_prediction"
        | "radio_site"
        | "radio_transmitter"
        | "intervention"
        | "road_edge"
        | "route_time"
        | "facility"
        | "workforce_area"
        | "service_use_area"
        | "connectivity_observation"
        | "care_origin"
        | "crash_event"
        | "hazard_extent"
        | "outage_event"
        | "infrastructure_dependency"
        | "building"
        | "terrain_tile"
        | "outcome_panel"
        | "exposure_panel" => Ok(Layer::Silver),
        _ => bail!("canonical table has no reviewed medallion mapping: {name}"),
    }
}

fn operation_layer(name: &str) -> Result<Layer> {
    match name {
        "coverage-compare"
        | "connectivity-report"
        | "care-access"
        | "care-report"
        | "corridor-analyse"
        | "corridor-report"
        | "disaster-analyse"
        | "disaster-report"
        | "indoor-scenarios"
        | "indoor-validate"
        | "indoor-report"
        | "outcomes-estimate"
        | "outcomes-report" => Ok(Layer::Gold),
        "abs-boundaries"
        | "crosswalk"
        | "abs-covariates"
        | "classification"
        | "coverage"
        | "connectivity-import"
        | "care-origins"
        | "care-import"
        | "corridor-import"
        | "disaster-import-hazard"
        | "indoor-import"
        | "outcomes-import"
        | "outcomes-panel"
        | "rrl"
        | "interventions"
        | "route"
        | "canonical-table"
        | "assemble-foundation" => Ok(Layer::Silver),
        _ => bail!("operation has no reviewed medallion mapping: {name}"),
    }
}

fn text<'a>(value: &'a Value, name: &str) -> Result<&'a str> {
    value[name]
        .as_str()
        .with_context(|| format!("missing string: {name}"))
}

fn digest(value: &str) -> Result<()> {
    ensure!(
        value.len() == 64
            && value
                .bytes()
                .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)),
        "expected a lowercase SHA-256 digest"
    );
    Ok(())
}

/// Inspect every existing component before canonicalization, including links followed by `..`.
fn regular_file(base: &Path, input: &Path) -> Result<PathBuf> {
    ensure!(
        !input.as_os_str().is_empty() && !input.to_string_lossy().contains("://"),
        "expected a local file path"
    );
    let absolute = if input.is_absolute() {
        input.to_path_buf()
    } else {
        base.join(input)
    };
    ensure!(
        absolute.is_absolute(),
        "file resolution needs an absolute base"
    );
    let mut current = PathBuf::new();
    for part in absolute.components() {
        match part {
            Component::Prefix(_) | Component::RootDir => current.push(part.as_os_str()),
            Component::CurDir => (),
            Component::ParentDir => {
                ensure!(current.is_dir(), "parent traversal requires a directory");
                current.pop();
            }
            Component::Normal(name) => {
                current.push(name);
                let metadata = fs::symlink_metadata(&current)?;
                ensure!(
                    !metadata.file_type().is_symlink() && (metadata.is_file() || metadata.is_dir()),
                    "symlinks and special files are not catalogue inputs"
                );
            }
        }
    }
    ensure!(
        fs::symlink_metadata(&current)?.is_file(),
        "catalogue input is not a regular file"
    );
    Ok(fs::canonicalize(current)?)
}

fn checked_ref(base: &Path, file: &FileRef) -> Result<FileRef> {
    digest(&file.sha256)?;
    let checked = FileRef {
        path: regular_file(base, &file.path)?,
        sha256: file.sha256.clone(),
    };
    runtime::verify_file(&checked)?;
    Ok(checked)
}

fn pinned_json(file: &FileRef) -> Result<Value> {
    let bytes = fs::read(&file.path)?;
    ensure!(
        runtime::sha256_bytes(&bytes) == file.sha256,
        "JSON bytes differ from their pin"
    );
    contracts::parse_json(std::str::from_utf8(&bytes)?)
}

fn source_inventory(sources: Vec<Asset>, base: &Path) -> Result<BTreeMap<String, Value>> {
    let mut result = BTreeMap::new();
    for source in sources {
        ensure!(!source.role.trim().is_empty(), "source role is empty");
        contracts::validate_row("source_release", &source.receipt)?;
        ensure!(
            source.receipt["receipt_status"] == "verified_asset",
            "Bronze requires acquired bytes"
        );
        let asset = checked_ref(
            base,
            &FileRef {
                path: source.path,
                sha256: text(&source.receipt, "sha256")?.to_owned(),
            },
        )?;
        let terms = checked_ref(
            base,
            &FileRef {
                path: source.terms_path.unwrap_or_else(|| asset.path.clone()),
                sha256: text(&source.receipt, "terms_sha256")?.to_owned(),
            },
        )?;
        let id = text(&source.receipt, "source_release_id")?.to_owned();
        let admitted = source.receipt["analysis_eligibility"] == "eligible"
            && source.receipt["reuse_status"] == "permitted";
        ensure!(
            result
                .insert(
                    id,
                    json!({
                        "layer":"bronze", "role":source.role, "asset":asset, "terms":terms,
                        "receipt":source.receipt, "analytical_admission":admitted
                    })
                )
                .is_none(),
            "duplicate or conflicting source release identity"
        );
    }
    Ok(result)
}

fn source_closure(bundle: &Value, bronze: &BTreeMap<String, Value>) -> Result<Vec<Value>> {
    let mut metadata = BTreeMap::new();
    for receipt in contracts::rows(bundle, "source_release") {
        let id = text(receipt, "source_release_id")?;
        if receipt["receipt_status"] == "metadata_only" {
            ensure!(
                !bronze.contains_key(id),
                "metadata-only candidate conflicts with an acquired Bronze identity"
            );
            metadata.insert(
                id.to_owned(),
                json!({
                    "receipt":receipt, "artifact":null, "analytical_admission":false,
                    "reason":"unacquired_metadata_only"
                }),
            );
        } else {
            let source = bronze
                .get(id)
                .with_context(|| format!("missing Bronze source: {id}"))?;
            ensure!(
                source["receipt"] == *receipt,
                "derived source conflicts with its Bronze receipt"
            );
        }
    }
    Ok(metadata.into_values().collect())
}

fn validate_native_inputs(manifest: &Value, bronze: &BTreeMap<String, Value>) -> Result<()> {
    let current = std::env::current_dir()?;
    for input in manifest["inputs"]
        .as_array()
        .context("missing native input inventory")?
    {
        let id = text(input, "source_release_id")?;
        let source = bronze
            .get(id)
            .context("native input is absent from Bronze")?;
        ensure!(
            source["analytical_admission"] == true,
            "native input is not admitted"
        );
        let actual = checked_ref(
            &current,
            &FileRef {
                path: text(input, "path")?.into(),
                sha256: text(input, "sha256")?.to_owned(),
            },
        )?;
        ensure!(
            serde_json::to_value(actual)? == source["asset"],
            "native input differs from its Bronze asset"
        );
    }
    Ok(())
}

fn inspect_runtime_paths(path: &Path) -> Result<()> {
    let config: runtime::RuntimeConfig = serde_json::from_value(contracts::read_json(path)?)?;
    let base = path.parent().context("runtime has no parent")?;
    for pin in config
        .tools
        .values()
        .chain(std::iter::once(&config.spatial))
    {
        regular_file(base, &pin.path)?;
    }
    for file in std::iter::once(&config.proj_database)
        .chain(config.proj_grids.iter())
        .chain(config.native_libraries.iter())
    {
        regular_file(base, &file.path)?;
    }
    Ok(())
}

fn report_members(
    operation: &str,
    manifest: &Value,
    base: &Path,
) -> Result<(Vec<Value>, Value, Value)> {
    let schema = match operation {
        "connectivity-report" => Some("track01-portable-report-1"),
        "care-report" => Some("track02-portable-report-1"),
        "corridor-report" => Some("track03-portable-report-1"),
        "disaster-report" => Some("track04-portable-report-1"),
        "indoor-report" => Some("track05-portable-report-1"),
        "outcomes-report" => None,
        _ => return Ok((vec![], Value::Null, Value::Null)),
    };
    let inventory = manifest["parameters"]["artifact_files"]
        .as_array()
        .context("missing artifacts")?;
    let mut artifacts = BTreeMap::new();
    for item in inventory {
        ensure!(
            artifacts
                .insert(text(item, "path")?.to_owned(), item)
                .is_none(),
            "duplicate artifact path"
        );
    }
    let report_file = if schema.is_some() {
        "report/manifest.json"
    } else {
        "report/summary.json"
    };
    let declaration = artifacts
        .get(report_file)
        .context("native report declaration is absent")?;
    let retained = pinned_json(&checked_ref(
        base,
        &FileRef {
            path: report_file.into(),
            sha256: text(declaration, "sha256")?.to_owned(),
        },
    )?)?;
    let files = if let Some(schema) = schema {
        ensure!(
            manifest["parameters"]["adapter_diagnostics"]["portable_manifest"] == report_file
                && retained["schema_version"] == schema
                && retained["report_run_id"] == manifest["run_id"],
            "portable report declaration disagrees with native run"
        );
        retained["files"]
            .as_array()
            .context("missing portable report members")?
            .clone()
    } else {
        ensure!(
            retained["schema_version"] == "outcomes-report-1"
                && manifest["parameters"]["adapter_diagnostics"]["files"] == 6,
            "outcomes report contract changed"
        );
        [
            "summary.json",
            "source-licences.json",
            "outcomes.csv",
            "estimates.csv",
            "report.md",
            "report.html",
        ]
        .into_iter()
        .map(|name| {
            let entry = artifacts
                .get(&format!("report/{name}"))
                .context("missing outcomes report member")?;
            Ok(json!({"path":name, "sha256":entry["sha256"]}))
        })
        .collect::<Result<Vec<_>>>()?
    };
    ensure!(!files.is_empty(), "report member inventory is empty");
    let mut result = BTreeMap::new();
    for member in files {
        let name = Path::new(text(&member, "path")?);
        ensure!(
            name.components().count() == 1
                && name.components().all(|c| matches!(c, Component::Normal(_))),
            "portable report member must be a direct report file"
        );
        let path = format!("report/{}", name.to_string_lossy());
        let native = artifacts
            .get(&path)
            .context("portable report member is not a native artifact")?;
        ensure!(
            native["sha256"] == member["sha256"],
            "report member digest disagrees with native artifact"
        );
        let mut record = (*native).clone();
        record["layer"] = json!("gold");
        ensure!(
            result.insert(path, record).is_none(),
            "duplicate report member"
        );
    }
    Ok((
        result.into_values().collect(),
        if schema.is_some() {
            retained.clone()
        } else {
            Value::Null
        },
        if schema.is_none() {
            retained
        } else {
            Value::Null
        },
    ))
}

struct Run {
    id: String,
    bundle: FileRef,
    dependencies: Vec<FileRef>,
    lineage: BTreeMap<String, Value>,
    layer: Layer,
    value: Value,
}

fn read_run(file: FileRef, bronze: &BTreeMap<String, Value>) -> Result<Run> {
    ensure!(
        file.path.file_name().is_some_and(|n| n == "manifest.json"),
        "run must pin native manifest.json"
    );
    let base = file.path.parent().context("manifest has no parent")?;
    let manifest = pinned_json(&file)?;
    contracts::validate_row("run_manifest", &manifest)?;
    let bundle_path = regular_file(base, Path::new("bundle.json"))?;
    let bundle = FileRef {
        sha256: runtime::sha256_file(&bundle_path)?,
        path: bundle_path,
    };
    let bundle_value = pinned_json(&bundle)?;
    contracts::validate(&bundle_value)?;
    let metadata = source_closure(&bundle_value, bronze)?;
    validate_native_inputs(&manifest, bronze)?;
    let current = std::env::current_dir()?;
    let artifacts = manifest["parameters"]["artifact_files"]
        .as_array()
        .context("missing artifact inventory")?;
    for artifact in artifacts {
        let relative = Path::new(text(artifact, "path")?);
        ensure!(
            relative
                .components()
                .all(|c| matches!(c, Component::Normal(_))),
            "artifact must remain within its run"
        );
        regular_file(base, relative)?;
    }
    let receipts_path = regular_file(base, Path::new("input-receipts.json"))?;
    let runtime_path = regular_file(base, Path::new("runtime-inventory.json"))?;
    let original_path = regular_file(base, Path::new("job.original.json"))?;
    inspect_runtime_paths(&runtime_path)?;
    let receipts = contracts::read_json(&receipts_path)?;
    let mut dependencies = Vec::new();
    for receipt in receipts
        .as_array()
        .context("invalid native input receipts")?
    {
        if let Some(path) = receipt["dependency"].as_str() {
            dependencies.push(checked_ref(
                &current,
                &FileRef {
                    path: path.into(),
                    sha256: text(receipt, "sha256")?.to_owned(),
                },
            )?);
        } else {
            regular_file(&current, Path::new(text(receipt, "asset")?))?;
            regular_file(&current, Path::new(text(receipt, "terms")?))?;
        }
    }
    let job: runtime::Job = serde_json::from_value(contracts::read_json(&original_path)?)?;
    let mut layer = if job.operation == "canonical-table" {
        // An authored canonical import uses its explicit table contract, not an inferred filename.
        let name = text(&job.parameters, "table")?;
        let outputs = manifest["outputs"]
            .as_array()
            .context("missing native outputs")?;
        ensure!(
            outputs.len() == 1 && outputs[0]["table"] == name,
            "canonical import output differs from its declared table"
        );
        table_layer(name)?
    } else {
        operation_layer(&job.operation)?
    };
    let mut tables = BTreeMap::new();
    for output in manifest["outputs"]
        .as_array()
        .context("missing native outputs")?
    {
        let name = text(output, "table")?;
        let tier = table_layer(name)?;
        if job.operation == "assemble-foundation" {
            // Assembly preserves every emitted table, including existing analytical outputs.
            layer = layer.max(tier);
        }
        ensure!(tier <= layer, "native operation reverses its table layer");
        let mut record = output.clone();
        record["layer"] = json!(tier.name());
        record["row_count"] = json!(contracts::rows(&bundle_value, name).len());
        record["canonical_table_contract"] = contracts::catalogue()["tables"][name].clone();
        ensure!(
            tables.insert(name.to_owned(), record).is_none(),
            "duplicate native output table"
        );
    }
    // Reuse the native verifier, including its installed runtime verification.
    // Merely presenting a JSON receipt with a passed status is never sufficient.
    let verification = runtime::verify_manifest(&file.path)?;
    let (report_artifacts, report_manifest, report_summary) =
        report_members(&job.operation, &manifest, base)?;
    runtime::verify_file(&file)?;
    runtime::verify_file(&bundle)?;
    let id = text(&manifest, "run_id")?.to_owned();
    let lineage = contracts::rows(&bundle_value, "run_manifest")
        .iter()
        .map(|row| Ok((text(row, "run_id")?.to_owned(), row.clone())))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let value = json!({
        "run_id":id, "layer":layer.name(), "manifest_ref":file, "bundle_ref":bundle,
        "operation":job.operation, "manifest":manifest,
        "tables":tables.into_values().collect::<Vec<_>>(),
        "supporting_artifacts":artifacts, "catalogued_source_metadata":metadata,
        "report_artifacts":report_artifacts, "report_manifest":report_manifest, "report_summary":report_summary,
        "verification":verification, "parent_runs":[], "source_only_dependencies":[]
    });
    Ok(Run {
        id,
        bundle,
        dependencies,
        lineage,
        layer,
        value,
    })
}

fn validate_graph(graph: &BTreeMap<String, (Layer, BTreeSet<String>)>) -> Result<()> {
    let mut completed = BTreeSet::new();
    for (layer, parents) in graph.values() {
        for parent in parents {
            let (parent_layer, _) = graph.get(parent).context("missing ancestor run")?;
            ensure!(
                parent_layer <= layer,
                "Gold cannot be promoted back to Silver"
            );
        }
    }
    loop {
        let ready: Vec<_> = graph
            .iter()
            .filter(|(id, (_, parents))| !completed.contains(*id) && parents.is_subset(&completed))
            .map(|(id, _)| id.clone())
            .collect();
        if ready.is_empty() {
            break;
        }
        completed.extend(ready);
    }
    ensure!(completed.len() == graph.len(), "cyclic run ancestry");
    Ok(())
}

fn link_runs(runs: &mut BTreeMap<String, Run>, bronze: &BTreeMap<String, Value>) -> Result<()> {
    let bundles: BTreeMap<_, _> = runs
        .values()
        .map(|r| {
            (
                r.bundle.path.clone(),
                (r.bundle.sha256.clone(), r.id.clone()),
            )
        })
        .collect();
    ensure!(
        bundles.len() == runs.len(),
        "multiple run identities share one bundle path"
    );
    let manifests: BTreeMap<_, _> = runs
        .iter()
        .map(|(id, run)| (id.clone(), run.value["manifest"].clone()))
        .collect();
    let mut graph = BTreeMap::new();
    for run in runs.values_mut() {
        for (id, manifest) in &run.lineage {
            ensure!(
                manifests.get(id) == Some(manifest),
                "bundle lineage lacks an identical registered manifest"
            );
        }
        let mut parents = BTreeSet::new();
        let mut source_only = BTreeMap::new();
        for dependency in &run.dependencies {
            if let Some((sha256, id)) = bundles.get(&dependency.path) {
                ensure!(
                    *sha256 == dependency.sha256,
                    "dependency conflicts with registered run"
                );
                ensure!(parents.insert(id.clone()), "repeated dependency run");
            } else {
                let matches: Vec<_> = bronze
                    .iter()
                    .filter(|(_, source)| {
                        source["asset"]["path"] == json!(dependency.path)
                            && source["asset"]["sha256"] == dependency.sha256
                            && source["analytical_admission"] == true
                    })
                    .collect();
                ensure!(
                    matches.len() == 1,
                    "dependency lacks a registered producer or unambiguous Bronze source"
                );
                let (id, _) = matches[0];
                let bundle = pinned_json(dependency)?;
                contracts::validate(&bundle)?;
                ensure!(
                    contracts::rows(&bundle, "run_manifest").is_empty()
                        && bundle["tables"]
                            .as_object()
                            .context("missing source tables")?
                            .values()
                            .all(|table| table["rows"].as_array().is_some_and(|rows| {
                                rows.iter()
                                    .all(|row| row.get("run_id").is_none_or(Value::is_null))
                            })),
                    "derived dependency requires a registered producing run"
                );
                source_closure(&bundle, bronze)?;
                ensure!(
                    source_only
                        .insert(
                            id.clone(),
                            json!({
                                "source_release_id":id, "bundle_ref":dependency,
                                "basis":"verified_source_only_bundle_without_run_lineage"
                            })
                        )
                        .is_none(),
                    "repeated source-only dependency"
                );
            }
        }
        run.value["parent_runs"] = json!(parents);
        run.value["source_only_dependencies"] =
            json!(source_only.into_values().collect::<Vec<_>>());
        graph.insert(run.id.clone(), (run.layer, parents));
    }
    validate_graph(&graph)?;
    for run in runs.values() {
        let mut ancestors = BTreeSet::new();
        let mut pending = vec![run.id.clone()];
        while let Some(id) = pending.pop() {
            if ancestors.insert(id.clone()) {
                pending.extend(graph[&id].1.iter().cloned());
            }
        }
        ensure!(
            run.lineage.keys().cloned().collect::<BTreeSet<_>>() == ancestors,
            "canonical run lineage differs from registered dependency ancestry"
        );
    }
    Ok(())
}

fn build(inventory_ref: &FileRef) -> Result<Value> {
    let document = pinned_json(inventory_ref)?;
    let inventory: Inventory = serde_json::from_value(document.clone())?;
    ensure!(
        inventory.schema_version == VERSION || inventory.schema_version == PYTHON_VERSION,
        "unsupported medallion inventory version"
    );
    ensure!(
        inventory.schema_version != VERSION || document.get("python").is_none(),
        "Python receipt configuration requires inventory version 1.1.0"
    );
    ensure!(
        inventory.schema_version != PYTHON_VERSION || inventory.python.is_some(),
        "inventory 1.1.0 requires explicit Python receipt configuration"
    );
    let base = inventory_ref
        .path
        .parent()
        .context("inventory has no parent")?;
    let bronze = source_inventory(inventory.sources, base)?;
    let mut runs = BTreeMap::new();
    for file in inventory.runs {
        let run = read_run(checked_ref(base, &file)?, &bronze)?;
        ensure!(
            runs.insert(run.id.clone(), run).is_none(),
            "duplicate or conflicting run identity"
        );
    }
    link_runs(&mut runs, &bronze)?;
    let python = match &inventory.python {
        Some(section) => Some(python::verify(section, inventory_ref)?),
        None => None,
    };
    ensure!(
        !bronze.is_empty()
            || python.as_ref().is_some_and(|value| {
                value["source_locks"]
                    .as_array()
                    .is_some_and(|locks| !locks.is_empty())
            }),
        "catalogue requires at least one acquired Bronze source"
    );
    // Recheck mutable filesystem references before sealing the reference-only catalogue.
    runtime::verify_file(inventory_ref)?;
    for source in bronze.values() {
        for key in ["asset", "terms"] {
            let file: FileRef = serde_json::from_value(source[key].clone())?;
            checked_ref(base, &file)?;
        }
    }
    let mut catalogue = json!({
        "schema_version":VERSION, "kind":KIND, "inventory":inventory_ref,
        "contract_sha256":runtime::sha256_bytes(&serde_json::to_vec(contracts::schema())?),
        "table_catalogue_sha256":runtime::sha256_bytes(&serde_json::to_vec(contracts::catalogue())?),
        "sources":bronze.into_values().collect::<Vec<_>>(),
        "runs":runs.into_values().map(|r|r.value).collect::<Vec<_>>(),
        "scope":{
            "storage":"references_to_original_immutable_files",
            "native_runs":"existing_runtime_and_manifest_verifier",
            "gold":"local_analytical_consumption_preserving_original_evidence_status",
            "scientific_admission_granted":false, "publication_authorised":false,
            "python_supplement_producers":"not_registered_by_this_native_inventory"
        }
    });
    if inventory.schema_version == PYTHON_VERSION {
        catalogue["schema_version"] = json!(PYTHON_VERSION);
        catalogue["python"] = python.unwrap_or(Value::Null);
        catalogue["scope"]["python_supplement_producers"] =
            json!("explicit_versioned_receipt_adapters_without_native_or_scientific_promotion");
    }
    Ok(catalogue)
}

fn output_path(output: &Path) -> Result<PathBuf> {
    let current = std::env::current_dir()?;
    let absolute = if output.is_absolute() {
        output.to_path_buf()
    } else {
        current.join(output)
    };
    let name = absolute
        .file_name()
        .context("output must name a new JSON file")?;
    ensure!(
        absolute.extension().is_some_and(|e| e == "json"),
        "catalogue output must be JSON"
    );
    let parent = absolute.parent().context("output has no parent")?;
    // Inspect the existing parent components; creating directories is outside this command.
    let mut checked = PathBuf::new();
    for part in parent.components() {
        checked.push(part.as_os_str());
        let info = fs::symlink_metadata(&checked)?;
        ensure!(
            info.is_dir() && !info.file_type().is_symlink(),
            "output parent must be a real directory"
        );
    }
    let parent = fs::canonicalize(parent)?;
    for ancestor in parent.ancestors() {
        match fs::symlink_metadata(ancestor.join(".git")) {
            Ok(_) => bail!("catalogue output must stay outside a Git working tree"),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (),
            Err(e) => return Err(e.into()),
        }
    }
    let output = parent.join(name);
    match fs::symlink_metadata(&output) {
        Ok(_) => bail!("catalogue output already exists"),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => (),
        Err(e) => return Err(e.into()),
    }
    Ok(output)
}

fn summary(catalogue: &Value, file: &FileRef) -> Value {
    let mut result = json!({"status":"passed", "catalogue":file,
        "source_count":catalogue["sources"].as_array().map_or(0, Vec::len),
        "run_count":catalogue["runs"].as_array().map_or(0, Vec::len),
        "publication_authorised":false, "scientific_admission_granted":false});
    if catalogue["schema_version"] == PYTHON_VERSION {
        result["python_run_count"] =
            json!(catalogue["python"]["runs"].as_array().map_or(0, Vec::len));
        result["python_source_lock_count"] = json!(
            catalogue["python"]["source_locks"]
                .as_array()
                .map_or(0, Vec::len)
        );
    }
    result
}

/// Build one immutable external reference catalogue. Existing objects are never copied or changed.
pub fn snapshot(inventory: &Path, expected_sha256: &str, output: &Path) -> Result<Value> {
    let output = output_path(output)?;
    let inventory = checked_ref(
        &std::env::current_dir()?,
        &FileRef {
            path: inventory.into(),
            sha256: expected_sha256.into(),
        },
    )?;
    let catalogue = build(&inventory)?;
    let mut bytes = serde_json::to_vec_pretty(&catalogue)?;
    bytes.push(b'\n');
    let mut temporary =
        tempfile::NamedTempFile::new_in(output.parent().context("output has no parent")?)?;
    temporary.write_all(&bytes)?;
    temporary.as_file().sync_all()?;
    temporary.persist_noclobber(&output).map_err(|e| e.error)?;
    Ok(summary(
        &catalogue,
        &FileRef {
            path: output,
            sha256: runtime::sha256_bytes(&bytes),
        },
    ))
}

/// Rebuild from the pinned inventory, reverify all retained inputs and require exact catalogue bytes.
pub fn verify(catalogue: &Path, expected_sha256: &str) -> Result<Value> {
    let file = checked_ref(
        &std::env::current_dir()?,
        &FileRef {
            path: catalogue.into(),
            sha256: expected_sha256.into(),
        },
    )?;
    let retained = pinned_json(&file)?;
    ensure!(
        (retained["schema_version"] == VERSION || retained["schema_version"] == PYTHON_VERSION)
            && retained["kind"] == KIND,
        "unsupported catalogue"
    );
    let inventory: FileRef = serde_json::from_value(retained["inventory"].clone())?;
    ensure!(
        inventory.path.is_absolute(),
        "catalogue inventory reference must be absolute"
    );
    let inventory = checked_ref(file.path.parent().unwrap(), &inventory)?;
    let rebuilt = build(&inventory)?;
    let mut bytes = serde_json::to_vec_pretty(&rebuilt)?;
    bytes.push(b'\n');
    ensure!(
        runtime::sha256_bytes(&bytes) == file.sha256 && rebuilt == retained,
        "catalogue differs from verified inputs"
    );
    Ok(summary(&rebuilt, &file))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture(dir: &Path) -> FileRef {
        let bytes = b"synthetic retained input and terms\n";
        fs::write(dir.join("source.txt"), bytes).unwrap();
        let bundle: Value =
            serde_json::from_str(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        let mut receipt = contracts::rows(&bundle, "source_release")[0].clone();
        receipt["asset_uri"] = json!("source.txt");
        receipt["sha256"] = json!(runtime::sha256_bytes(bytes));
        receipt["terms_sha256"] = receipt["sha256"].clone();
        receipt["analysis_eligibility"] = json!("conditional");
        receipt["reuse_status"] = json!("unknown");
        let inventory = json!({"schema_version":VERSION, "sources":[{
            "role":"synthetic", "path":"source.txt", "receipt":receipt
        }], "runs":[]});
        let path = dir.join("inventory.json");
        fs::write(&path, serde_json::to_vec(&inventory).unwrap()).unwrap();
        FileRef {
            sha256: runtime::sha256_file(&path).unwrap(),
            path,
        }
    }

    #[test]
    fn held_bronze_is_retained_deterministically_without_promotion() {
        let dir = tempfile::tempdir().unwrap();
        let inventory = fixture(dir.path());
        let first = build(&inventory).unwrap();
        assert_eq!(first, build(&inventory).unwrap());
        let source = &first["sources"][0];
        assert_eq!(source["layer"], "bronze");
        assert_eq!(source["receipt"]["reuse_status"], "unknown");
        assert_eq!(source["analytical_admission"], false);
        let derived = json!({"tables":{"source_release":{"rows":[source["receipt"].clone()]}}});
        let mut sources = BTreeMap::new();
        sources.insert(
            text(&source["receipt"], "source_release_id")
                .unwrap()
                .into(),
            source.clone(),
        );
        assert!(source_closure(&derived, &sources).is_ok());
        let mut input = source["asset"].clone();
        input["source_release_id"] = source["receipt"]["source_release_id"].clone();
        let manifest = json!({"inputs":[input]});
        assert!(validate_native_inputs(&manifest, &sources).is_err());
        sources.values_mut().next().unwrap()["analytical_admission"] = json!(true);
        assert!(validate_native_inputs(&manifest, &sources).is_ok());
        sources.values_mut().next().unwrap()["receipt"]["attribution"] = json!("changed");
        assert!(source_closure(&derived, &sources).is_err());
    }

    #[test]
    fn native_metadata_candidates_do_not_become_bronze_or_admitted_data() {
        let fixture: Value =
            serde_json::from_str(include_str!("../fixtures/contracts/minimal.json")).unwrap();
        let receipt = contracts::rows(&fixture, "source_release")[1].clone();
        let bundle = json!({"tables":{"source_release":{"rows":[receipt.clone()]}}});
        let result = source_closure(&bundle, &BTreeMap::new()).unwrap();
        assert_eq!(result[0]["receipt"], receipt);
        assert_eq!(result[0]["artifact"], Value::Null);
        assert_eq!(result[0]["analytical_admission"], false);
    }

    #[test]
    fn mappings_cover_the_current_catalogue_and_reject_unknown_tables() {
        for name in contracts::catalogue()["tables"].as_object().unwrap().keys() {
            table_layer(name).unwrap();
        }
        assert_eq!(table_layer("outcome_panel").unwrap(), Layer::Silver);
        assert_eq!(table_layer("event_study_estimate").unwrap(), Layer::Gold);
        assert!(table_layer("new_unreviewed_measure").is_err());
        assert!(operation_layer("arbitrary_passed_receipt").is_err());
        let dispatch = include_str!("main.rs")
            .split("fn dispatch(")
            .nth(1)
            .unwrap()
            .split("\nfn run(")
            .next()
            .unwrap();
        let mut count = 0;
        for line in dispatch.lines() {
            if let Some((name, tail)) = line
                .trim()
                .strip_prefix('"')
                .and_then(|s| s.split_once('"'))
                && tail.trim_start().starts_with("=>")
            {
                operation_layer(name).unwrap();
                count += 1;
            }
        }
        assert!(count > 0, "native dispatch inventory must not be empty");
    }

    #[test]
    fn ancestry_rejects_missing_parents_cycles_and_tier_reversal() {
        let mut graph = BTreeMap::from([
            ("silver".into(), (Layer::Silver, BTreeSet::new())),
            (
                "gold".into(),
                (Layer::Gold, BTreeSet::from(["silver".into()])),
            ),
        ]);
        validate_graph(&graph).unwrap();
        graph.get_mut("silver").unwrap().1.insert("absent".into());
        assert!(validate_graph(&graph).is_err());
        graph.get_mut("silver").unwrap().1 = BTreeSet::from(["gold".into()]);
        assert!(validate_graph(&graph).is_err());
        graph.get_mut("silver").unwrap().0 = Layer::Gold;
        assert!(validate_graph(&graph).is_err());
    }

    #[test]
    fn snapshot_is_no_clobber_and_replay_detects_changes() {
        let dir = tempfile::tempdir().unwrap();
        let inventory = fixture(dir.path());
        let target = dir.path().join("catalogue.json");
        let result = snapshot(&inventory.path, &inventory.sha256, &target).unwrap();
        let digest = result["catalogue"]["sha256"].as_str().unwrap();
        assert_eq!(verify(&target, digest).unwrap()["status"], "passed");
        let original = fs::read(&target).unwrap();
        assert!(snapshot(&inventory.path, &inventory.sha256, &target).is_err());
        assert_eq!(fs::read(&target).unwrap(), original);
        fs::write(dir.path().join("source.txt"), "changed").unwrap();
        assert!(verify(&target, digest).is_err());
        assert!(
            snapshot(
                &inventory.path,
                &"0".repeat(64),
                &dir.path().join("other.json")
            )
            .is_err()
        );
        assert!(!dir.path().join("other.json").exists());
    }

    #[test]
    fn inventory_is_closed_and_conflicting_identities_are_refused() {
        let dir = tempfile::tempdir().unwrap();
        let inventory = fixture(dir.path());
        let mut value = pinned_json(&inventory).unwrap();
        value["unsupported"] = json!(true);
        assert!(serde_json::from_value::<Inventory>(value.clone()).is_err());
        value.as_object_mut().unwrap().remove("unsupported");
        let duplicate = value["sources"][0].clone();
        value["sources"].as_array_mut().unwrap().push(duplicate);
        let parsed: Inventory = serde_json::from_value(value).unwrap();
        assert!(source_inventory(parsed.sources, dir.path()).is_err());
    }

    #[test]
    fn output_in_a_git_worktree_is_refused() {
        let dir = tempfile::tempdir().unwrap();
        fs::write(dir.path().join(".git"), "gitdir: elsewhere").unwrap();
        assert!(output_path(&dir.path().join("catalogue.json")).is_err());
    }

    #[test]
    fn report_members_retain_rights_and_must_agree_with_native_artifacts() {
        let dir = tempfile::tempdir().unwrap();
        fs::create_dir(dir.path().join("report")).unwrap();
        let file = json!({"path":"report.md", "sha256":"a".repeat(64)});
        let report = json!({"schema_version":"track01-portable-report-1", "report_run_id":"test",
            "files":[file], "source_licence_report":{"decision":"local_only"}});
        let path = dir.path().join("report/manifest.json");
        fs::write(&path, serde_json::to_vec(&report).unwrap()).unwrap();
        let mut manifest = json!({"run_id":"test", "parameters":{
        "adapter_diagnostics":{"portable_manifest":"report/manifest.json"},
        "artifact_files":[
            {"path":"report/manifest.json", "sha256":runtime::sha256_file(&path).unwrap()},
            {"path":"report/report.md", "sha256":"a".repeat(64)},
            {"path":"runtime-inventory.json", "sha256":"b".repeat(64)}
        ]}});
        let (gold, original, summary) =
            report_members("connectivity-report", &manifest, dir.path()).unwrap();
        assert_eq!(gold.len(), 1);
        assert_eq!(gold[0]["path"], "report/report.md");
        assert_eq!(gold[0]["layer"], "gold");
        assert_eq!(original, report);
        assert!(summary.is_null());
        manifest["parameters"]["artifact_files"][1]["sha256"] = json!("c".repeat(64));
        assert!(report_members("connectivity-report", &manifest, dir.path()).is_err());
        // This exercises metadata agreement only; the installed native verifier owns file qualification.
    }

    #[cfg(unix)]
    #[test]
    fn links_and_special_file_inputs_are_refused() {
        use std::os::unix::fs::symlink;
        let dir = tempfile::tempdir().unwrap();
        let inventory = fixture(dir.path());
        symlink(&inventory.path, dir.path().join("linked.json")).unwrap();
        assert!(regular_file(dir.path(), Path::new("linked.json")).is_err());
        // No socket creation is needed to exercise refusal of a non-regular input.
        assert!(regular_file(dir.path(), Path::new("/dev/null")).is_err());
    }
}
