//! Local orchestration, native-engine boundaries, immutable receipts and outputs.
use crate::contracts;
use anyhow::{Context as _, Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::{BufWriter, Read, Write},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::OnceLock,
};
static PROJ_DIRECTORY: OnceLock<PathBuf> = OnceLock::new();

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Asset {
    pub role: String,
    pub path: PathBuf,
    pub receipt: Value,
    #[serde(default)]
    pub terms_path: Option<PathBuf>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FileRef {
    pub path: PathBuf,
    pub sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Job {
    pub operation: String,
    #[serde(default)]
    pub assets: Vec<Asset>,
    #[serde(default = "empty_parameters")]
    pub parameters: Value,
    #[serde(default)]
    pub dependencies: Vec<FileRef>,
}
fn empty_parameters() -> Value {
    json!({})
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ToolPin {
    pub path: PathBuf,
    pub sha256: String,
    pub version: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RuntimeConfig {
    pub schema_version: String,
    pub platform: String,
    pub tools: BTreeMap<String, ToolPin>,
    pub spatial: ToolPin,
    pub proj_version: String,
    pub duckdb_proj_version: String,
    pub proj_database: FileRef,
    #[serde(default)]
    pub proj_grids: Vec<FileRef>,
    #[serde(default)]
    pub native_libraries: Vec<FileRef>,
}
pub fn sha256_bytes(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}
pub fn sha256_file(path: &Path) -> Result<String> {
    let mut f = fs::File::open(path).with_context(|| format!("hash {}", path.display()))?;
    let mut h = Sha256::new();
    let mut b = [0u8; 65536];
    loop {
        let n = f.read(&mut b)?;
        if n == 0 {
            break;
        }
        h.update(&b[..n]);
    }
    Ok(hex::encode(h.finalize()))
}
pub fn executable_sha256() -> Result<String> {
    sha256_file(Path::new("/proc/self/exe"))
}
fn artifact_files(base: &Path, dir: &Path, files: &mut Vec<Value>) -> Result<()> {
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let path = entry.path();
        let kind = entry.file_type()?;
        ensure!(
            !kind.is_symlink(),
            "artifact tree must not contain symlinks"
        );
        if kind.is_dir() {
            artifact_files(base, &path, files)?;
        } else if kind.is_file() {
            files.push(json!({"path":path.strip_prefix(base)?,"sha256":sha256_file(&path)?}));
        } else {
            ensure!(false, "unsupported artifact file type");
        }
    }
    Ok(())
}
pub fn sql_literal(text: &str) -> String {
    format!("'{}'", text.replace('\'', "''"))
}
pub fn sql_ident(text: &str) -> String {
    format!("\"{}\"", text.replace('"', "\"\""))
}
pub(crate) fn sql_type(s: &Value) -> String {
    if let Some(t) = s["x-sql-type"].as_str() {
        return match t {
            "BYTE_ARRAY" | "TEXT" => "VARCHAR".into(),
            other => other.into(),
        };
    }
    if let Some(r) = s["$ref"].as_str() {
        return sql_type(&contracts::schema()["$defs"][r.rsplit('/').next().unwrap()]);
    }
    let kind = s["type"].as_str().or_else(|| {
        s["type"]
            .as_array()
            .and_then(|a| a.iter().filter_map(Value::as_str).find(|t| *t != "null"))
    });
    match kind {
        Some("string") => "VARCHAR".into(),
        Some("number") => "DOUBLE".into(),
        Some("integer") => "BIGINT".into(),
        Some("boolean") => "BOOLEAN".into(),
        Some("array") => format!("{}[]", sql_type(&s["items"])),
        Some("object") if s["properties"].is_object() => format!(
            "STRUCT({})",
            s["properties"]
                .as_object()
                .unwrap()
                .iter()
                .map(|(k, v)| format!("{} {}", sql_ident(k), sql_type(v)))
                .collect::<Vec<_>>()
                .join(",")
        ),
        _ => "JSON".into(),
    }
}
fn local_path(path: &Path, base: &Path) -> Result<PathBuf> {
    let s = path.to_string_lossy();
    ensure!(
        !s.contains("://") && !s.starts_with("/vsi"),
        "only local filesystem assets are accepted"
    );
    let p = if path.is_absolute() {
        path.to_path_buf()
    } else {
        base.join(path)
    };
    fs::canonicalize(&p).with_context(|| format!("missing local input {}", p.display()))
}
pub fn verify_file(file: &FileRef) -> Result<()> {
    ensure!(
        sha256_file(&file.path)? == file.sha256,
        "checksum mismatch: {}",
        file.path.display()
    );
    Ok(())
}
pub fn run_tool(path: &Path, args: &[String], input: Option<&[u8]>) -> Result<String> {
    let mut command = Command::new(path);
    command
        .args(args)
        .env("PROJ_NETWORK", "OFF")
        .env_remove("PROJ_LIB")
        .env_remove("PROJ_AUX_DB")
        .env("GDAL_HTTP_TIMEOUT", "1")
        .env("OMP_NUM_THREADS", "1")
        .env("OPENBLAS_NUM_THREADS", "1")
        .env("TZ", "UTC")
        .env("LC_ALL", "C")
        .env_remove("GDAL_DRIVER_PATH")
        .stdin(if input.is_some() {
            Stdio::piped()
        } else {
            Stdio::null()
        })
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if let Some(path) = PROJ_DIRECTORY.get() {
        command.env("PROJ_DATA", path);
    }
    let mut child = command
        .spawn()
        .with_context(|| format!("start native tool {}", path.display()))?;
    if let Some(data) = input {
        child.stdin.take().unwrap().write_all(data)?;
    }
    let output = child.wait_with_output()?;
    ensure!(
        output.status.success(),
        "{} failed ({}): {}",
        path.display(),
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
    Ok(String::from_utf8(output.stdout)?)
}

/// These qualified JSON drivers keep the complete vector data in the hashed
/// asset. A VRT or loose multi-file dataset can otherwise read undeclared files.
pub fn require_self_contained_json_vector(ctx: &Context, path: &Path) -> Result<()> {
    let metadata = contracts::parse_json(
        &run_tool(
            ctx.tool("ogrinfo")?,
            &[
                "-ro".into(), "-so".into(), "-al".into(), "-json".into(),
                "-if".into(), "GeoJSON".into(), "-if".into(), "ESRIJSON".into(),
                path.to_string_lossy().into_owned(),
            ],
            None,
        ).context("adapter requires self-contained GeoJSON or ESRIJSON; wrapper and sidecar formats are not qualified")?,
    )?;
    ensure!(
        matches!(
            metadata["driverShortName"].as_str(),
            Some("GeoJSON" | "ESRIJSON")
        ),
        "adapter requires self-contained GeoJSON or ESRIJSON"
    );
    Ok(())
}
impl RuntimeConfig {
    pub fn load(path: &Path) -> Result<Self> {
        let mut config: Self = serde_json::from_value(contracts::read_json(path)?)?;
        let base = path.parent().unwrap_or(Path::new("."));
        for pin in config
            .tools
            .values_mut()
            .chain(std::iter::once(&mut config.spatial))
        {
            pin.path = local_path(&pin.path, base)?;
        }
        config.proj_database.path = local_path(&config.proj_database.path, base)?;
        let proj_directory = config
            .proj_database
            .path
            .parent()
            .context("PROJ database has no parent")?
            .to_path_buf();
        if let Some(prior) = PROJ_DIRECTORY.get() {
            ensure!(
                *prior == proj_directory,
                "cannot mix native PROJ databases in one process"
            );
        } else {
            PROJ_DIRECTORY
                .set(proj_directory)
                .map_err(|_| anyhow::anyhow!("PROJ runtime initialization conflict"))?;
        }
        for f in config
            .proj_grids
            .iter_mut()
            .chain(config.native_libraries.iter_mut())
        {
            f.path = local_path(&f.path, base)?;
        }
        config.verify()?;
        Ok(config)
    }
    pub fn verify(&self) -> Result<()> {
        ensure!(
            self.schema_version == "1" && self.platform == "linux-x86_64",
            "unqualified runtime schema/platform"
        );
        ensure!(
            std::env::consts::OS == "linux" && std::env::consts::ARCH == "x86_64",
            "runtime platform mismatch"
        );
        for (name, pin) in &self.tools {
            ensure!(
                sha256_file(&pin.path)? == pin.sha256,
                "tool checksum mismatch: {name}"
            );
        }
        ensure!(
            sha256_file(&self.spatial.path)? == self.spatial.sha256,
            "spatial extension checksum mismatch"
        );
        let duckdb = self.tools.get("duckdb").context("missing DuckDB CLI pin")?;
        ensure!(
            self.spatial.version == duckdb.version,
            "incompatible DuckDB extension version"
        );
        let actual = run_tool(&duckdb.path, &["-no-init".into(), "-version".into()], None)?;
        ensure!(
            actual.split_whitespace().next() == Some(&format!("v{}", duckdb.version)),
            "DuckDB actual version differs from pin"
        );
        let sql = format!(
            "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; LOAD {}; SELECT DuckDB_Proj_Version() AS proj;",
            sql_literal(&self.spatial.path.to_string_lossy())
        );
        let versions = contracts::parse_json(&run_tool(
            &duckdb.path,
            &["-no-init".into(), "-json".into(), "-c".into(), sql],
            None,
        )?)?;
        ensure!(
            versions[0]["proj"] == self.duckdb_proj_version,
            "embedded DuckDB PROJ differs from pin"
        );
        for name in ["ogr2ogr", "ogrinfo", "gdalinfo", "gdal_translate"] {
            if let Some(pin) = self.tools.get(name) {
                let v = run_tool(&pin.path, &["--version".into()], None)?;
                ensure!(
                    v.starts_with(&format!("GDAL {},", pin.version)),
                    "actual {name} version differs from pin"
                );
            }
        }
        if let Some(pin) = self.tools.get("gzip") {
            let version = run_tool(&pin.path, &["--version".into()], None)?;
            ensure!(
                version.lines().next() == Some(&format!("gzip {}", pin.version)),
                "actual gzip version differs from pin"
            );
        }
        verify_file(&self.proj_database)?;
        for f in self.proj_grids.iter().chain(&self.native_libraries) {
            verify_file(f)?;
        }
        Ok(())
    }
    pub fn environment(&self) -> Value {
        json!({"operating_system":"Linux","architecture":"x86_64",
            "tools":self.tools.iter().map(|(n,t)|json!({"name":n,"version":t.version,"sha256":t.sha256})).collect::<Vec<_>>(),
            "duckdb_extensions":[{"name":"spatial","version":self.spatial.version,"sha256":self.spatial.sha256}],
            "proj_version":format!("GDAL PROJ {}; DuckDB embedded PROJ {}",self.proj_version,self.duckdb_proj_version),"proj_database_sha256":self.proj_database.sha256,
            "proj_grid_files":self.proj_grids})
    }
}

// Report consumers retain exact outcome rows, but do not need the complete
// inherited routing inventories. Keep compact bytes for every admitted road so
// removing an unused row never hides a conflict with another dependency.
#[derive(Default)]
struct ReportRoadAdmission {
    rows: BTreeMap<String, Vec<u8>>,
}
impl ReportRoadAdmission {
    fn admit(&mut self, bundle: &Value) -> Result<()> {
        let key_fields = &contracts::catalogue()["tables"]["road_edge"]["primary_key"];
        for row in contracts::rows(bundle, "road_edge") {
            let key = contracts::key(row, key_fields);
            let encoded = serde_json::to_vec(row)?;
            if let Some(old) = self.rows.get(&key) {
                // Equal serialized bytes are the normal fast path. Value Eq
                // remains authoritative for equivalent encodings such as -0.0.
                ensure!(
                    *old == encoded || serde_json::from_slice::<Value>(old)? == *row,
                    "conflicting dependency or output row in road_edge: {key}"
                );
            } else {
                self.rows.insert(key, encoded);
            }
        }
        Ok(())
    }
}

fn project_corridor_report_roads(bundle: &mut Value) -> Result<Value> {
    let before = contracts::rows(bundle, "road_edge").len();
    let result = |status: &str,
                  reason: &str,
                  retained: usize,
                  required: Option<&BTreeSet<String>>|
     -> Result<Value> {
        Ok(json!({"table":"road_edge","status":status,"reason":reason,
            "source_row_count":before,"retained_row_count":retained,"discarded_row_count":before-retained,
            "required_key_count":required.map(BTreeSet::len),
            "required_key_sha256":required.map(|keys|serde_json::to_vec(keys).map(|bytes|sha256_bytes(&bytes))).transpose()?}))
    };
    if before == 0 {
        return result(
            "not_present",
            "No road inventory in this dependency",
            0,
            None,
        );
    }
    // Typed infrastructure references are not catalogue foreign keys. Until a
    // report-specific closure is qualified for them, retain the entire graph.
    if !contracts::rows(bundle, "infrastructure_dependency").is_empty() {
        return result(
            "retained",
            "Typed infrastructure dependencies require the full admitted road inventory",
            before,
            None,
        );
    }
    let key_fields = &contracts::catalogue()["tables"]["road_edge"]["primary_key"];
    let mut required = BTreeSet::new();
    for (name, spec) in contracts::catalogue()["tables"].as_object().unwrap() {
        for fk in spec["foreign_keys"].as_array().unwrap() {
            if fk["table"] != "road_edge" {
                continue;
            }
            if fk["references"] != *key_fields {
                return result(
                    "retained",
                    "Unqualified non-primary-key road relationship",
                    before,
                    None,
                );
            }
            for row in contracts::rows(bundle, name) {
                let values: Vec<_> = fk["fields"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|field| &row[field.as_str().unwrap()])
                    .collect();
                if fk["nullable"] == true && values.iter().all(|value| value.is_null()) {
                    continue;
                }
                required.insert(serde_json::to_string(&values)?);
            }
        }
    }
    for row in contracts::rows(bundle, "corridor_risk") {
        for alias in row["parent_edge_aliases"]
            .as_array()
            .context("corridor road aliases missing")?
        {
            required.insert(serde_json::to_string(&[&row["graph_version"], alias])?);
        }
    }
    let rows = bundle["tables"]["road_edge"]["rows"]
        .as_array_mut()
        .unwrap();
    rows.retain(|row| required.contains(&contracts::key(row, key_fields)));
    let retained = rows.len();
    ensure!(
        retained == required.len(),
        "corridor report road projection lost a required graph-qualified reference"
    );
    result(
        "projected",
        "Exact graph-qualified corridor parent, alias and declared foreign-key support",
        retained,
        Some(&required),
    )
}

fn native_query(runtime: &RuntimeConfig, workspace: &Path, sql: &str) -> Result<Vec<Value>> {
    let args = vec![
        "-no-init".into(),
        "-json".into(),
        workspace.join("work.duckdb").to_string_lossy().into_owned(),
    ];
    let prefix = format!(
        "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; SET TimeZone='UTC'; LOAD {}; ",
        sql_literal(&runtime.spatial.path.to_string_lossy())
    );
    let tool = runtime
        .tools
        .get("duckdb")
        .context("missing pinned native tool duckdb")?;
    let text = run_tool(
        &tool.path,
        &args,
        Some(format!("{prefix}{sql}\n").as_bytes()),
    )?;
    if text.trim().is_empty() {
        return Ok(Vec::new());
    }
    let mut value = contracts::parse_json(text.trim()).with_context(|| {
        format!(
            "native query JSON: {}",
            text.chars().take(400).collect::<String>()
        )
    })?;
    Ok(std::mem::take(
        value
            .as_array_mut()
            .context("native query did not return an array")?,
    ))
}

fn validate_bundle_geometry(
    bundle: &Value,
    runtime: &RuntimeConfig,
    workspace: &Path,
) -> Result<()> {
    #[derive(Serialize)]
    struct Geometry<'a> {
        geometry: &'a str,
        expected: String,
    }
    let path = workspace.join("dependency-geometry.json");
    let mut writer = BufWriter::new(fs::File::create(&path)?);
    writer.write_all(b"[")?;
    let mut count = 0;
    for table in contracts::catalogue()["tables"].as_object().unwrap().keys() {
        if contracts::allowed_geometry_types(table).is_some() {
            for row in contracts::rows(bundle, table) {
                if let Some(geometry) = row["geometry"].as_str() {
                    let expected = contracts::wkb_geometry_type(geometry)?.to_ascii_uppercase();
                    if count > 0 {
                        writer.write_all(b",")?;
                    }
                    serde_json::to_writer(&mut writer, &Geometry { geometry, expected })?;
                    count += 1;
                }
            }
        }
    }
    writer.write_all(b"]")?;
    writer.flush()?;
    drop(writer);
    if count > 0 {
        let result = native_query(
            runtime,
            workspace,
            &format!(
                "SELECT count(*) AS bad FROM (SELECT ST_GeomFromHEXWKB(geometry) AS g, expected FROM read_json({},columns={{geometry:'VARCHAR',expected:'VARCHAR'}})) WHERE NOT ST_IsValid(g) OR ST_IsEmpty(g) OR ST_HasZ(g) OR ST_HasM(g) OR ST_GeometryType(g)::VARCHAR != expected OR NOT isfinite(ST_XMin(g)) OR NOT isfinite(ST_YMin(g)) OR NOT isfinite(ST_XMax(g)) OR NOT isfinite(ST_YMax(g)) OR ST_XMin(g)<-180 OR ST_XMax(g)>180 OR ST_YMin(g)<-90 OR ST_YMax(g)>90;",
                sql_literal(&path.to_string_lossy())
            ),
        )?;
        ensure!(
            result[0]["bad"] == 0,
            "dependency contains invalid or mislabelled canonical geometry"
        );
    }
    fs::remove_file(path)?;
    Ok(())
}

pub struct Context {
    pub job: Job,
    pub output: PathBuf,
    pub run_id: String,
    pub runtime: RuntimeConfig,
    pub bundle: Value,
    job_base: PathBuf,
    produced: BTreeSet<String>,
    input_sources: BTreeMap<String, Value>,
    inputs: BTreeMap<String, Value>,
    file_receipts: Vec<Value>,
    dependency_projection: Vec<Value>,
}
impl Context {
    pub fn new(
        mut job: Job,
        job_base: &Path,
        output: PathBuf,
        runtime: RuntimeConfig,
    ) -> Result<Self> {
        ensure!(job.parameters.is_object(), "parameters must be an object");
        ensure!(
            !output.exists(),
            "output already exists; immutable runs require a new directory"
        );
        let mut roles = BTreeSet::new();
        let mut bundle = contracts::empty_bundle();
        let mut input_sources = BTreeMap::new();
        let mut inputs = BTreeMap::new();
        let mut files = Vec::new();
        let mut report_roads =
            (job.operation == "corridor-report").then(ReportRoadAdmission::default);
        let mut dependency_projection = Vec::new();
        for a in &mut job.assets {
            ensure!(roles.insert(a.role.clone()), "duplicate asset role");
            a.path = local_path(&a.path, job_base)?;
            contracts::validate_row("source_release", &a.receipt)?;
            ensure!(
                a.receipt["receipt_status"] == "verified_asset"
                    && a.receipt["analysis_eligibility"] == "eligible"
                    && a.receipt["reuse_status"] == "permitted",
                "source licence/eligibility does not permit analysis"
            );
            let expected = a.receipt["sha256"]
                .as_str()
                .context("missing source hash")?;
            ensure!(
                sha256_file(&a.path)? == expected,
                "source checksum mismatch for {}",
                a.role
            );
            let terms = if let Some(p) = &a.terms_path {
                local_path(p, job_base)?
            } else {
                ensure!(
                    a.receipt["terms_sha256"] == a.receipt["sha256"],
                    "terms_path required for {}",
                    a.role
                );
                a.path.clone()
            };
            ensure!(
                sha256_file(&terms)? == a.receipt["terms_sha256"].as_str().unwrap(),
                "source terms checksum mismatch"
            );
            a.terms_path = Some(terms.clone());
            let id = a.receipt["source_release_id"].as_str().unwrap().to_string();
            ensure!(
                !input_sources.contains_key(&id),
                "a source release ID must identify exactly one immutable asset"
            );
            input_sources.insert(id.clone(), a.receipt.clone());
            inputs.insert(
                id.clone(),
                json!({"source_release_id":id,"path":a.path,"sha256":expected}),
            );
            files.push(json!({"source_release_id":id,"role":a.role,"asset":a.path,"sha256":expected,"terms":terms,"terms_sha256":a.receipt["terms_sha256"]}));
            contracts::merge(&mut bundle, "source_release", vec![a.receipt.clone()])?;
        }
        for dep in &mut job.dependencies {
            dep.path = local_path(&dep.path, job_base)?;
            verify_file(dep)?;
            let mut prior = contracts::read_json(&dep.path)?;
            let parent = dep.path.parent().context("dependency has no directory")?;
            let prior_receipts = if parent.join("manifest.json").is_file() {
                ensure!(
                    sha256_file(&parent.join("bundle.json"))? == dep.sha256,
                    "dependency differs from its producing bundle"
                );
                verify_manifest_with_bundle(&parent.join("manifest.json"), &prior)?;
                contracts::read_json(&parent.join("input-receipts.json"))?
            } else {
                contracts::validate(&prior)?;
                ensure!(
                    contracts::rows(&prior, "run_manifest").is_empty()
                        && prior["tables"]
                            .as_object()
                            .unwrap()
                            .values()
                            .all(|table| table["rows"]
                                .as_array()
                                .unwrap()
                                .iter()
                                .all(|row| row.get("run_id").is_none_or(Value::is_null))),
                    "derived dependency requires its producing manifest; standalone inputs must be authored source-only rows without run lineage"
                );
                json!([])
            };
            for source in contracts::rows(&prior, "source_release") {
                let id = source["source_release_id"].as_str().unwrap().to_string();
                if source["receipt_status"] != "verified_asset"
                    || source["analysis_eligibility"] != "eligible"
                {
                    continue;
                }
                input_sources
                    .entry(id.clone())
                    .or_insert_with(|| source.clone());
                let old = contracts::rows(&prior, "run_manifest")
                    .iter()
                    .flat_map(|r| r["inputs"].as_array().unwrap())
                    .find(|r| r["source_release_id"] == id);
                let mut input = if let Some(old) = old {
                    old.clone()
                } else {
                    json!({"source_release_id":id,"path":source["asset_uri"],"sha256":source["sha256"]})
                };
                // A dependency receipt is not permission to use changed source
                // bytes. Revalidate its local ancestors before any computation.
                let source_path = local_path(
                    Path::new(
                        input["path"]
                            .as_str()
                            .context("dependency source path missing")?,
                    ),
                    &std::env::current_dir()?,
                )?;
                verify_file(&FileRef {
                    path: source_path.clone(),
                    sha256: input["sha256"].as_str().unwrap().into(),
                })?;
                input["path"] = json!(source_path);
                if !files.iter().any(|f| f["source_release_id"] == id) {
                    if let Some(receipt) = prior_receipts
                        .as_array()
                        .unwrap()
                        .iter()
                        .find(|r| r["source_release_id"] == id)
                    {
                        ensure!(
                            receipt["sha256"] == source["sha256"]
                                && receipt["terms_sha256"] == source["terms_sha256"],
                            "ancestor source/terms receipt mismatch"
                        );
                        let mut inherited = receipt.clone();
                        inherited["via_dependency_sha256"] = json!(dep.sha256);
                        files.push(inherited);
                    } else {
                        ensure!(
                            source["terms_sha256"] == source["sha256"],
                            "standalone dependency requires a declared source asset with verified terms for {id}"
                        );
                        files.push(json!({"source_release_id":id,"role":"inherited_fixture","asset":source_path,"sha256":source["sha256"],"terms":source_path,"terms_sha256":source["terms_sha256"],"via_dependency_sha256":dep.sha256}));
                    }
                }
                inputs.entry(id).or_insert(input);
            }
            if let Some(admission) = report_roads.as_mut() {
                // Validate every original geometry, including roads that will
                // not be retained. The temporary native workspace is owned by
                // this invocation and is discarded on either success or error.
                let workspace = tempfile::Builder::new()
                    .prefix(".dhe-report-admission-")
                    .tempdir_in(output.parent().context("output has no parent")?)?;
                validate_bundle_geometry(&prior, &runtime, workspace.path())?;
                admission.admit(&prior)?;
                let mut projection = project_corridor_report_roads(&mut prior)?;
                contracts::validate(&prior)?;
                projection["dependency_bundle_sha256"] = json!(dep.sha256);
                projection["admission_kind"] =
                    json!(if contracts::rows(&prior, "run_manifest").is_empty() {
                        "validated_standalone_source_only"
                    } else {
                        "verified_producing_manifest"
                    });
                dependency_projection.push(projection);
            }
            // The admitted rows are owned by this dependency. Move them after
            // collecting provenance rather than cloning the entire road inventory.
            // merge still validates every row and rejects conflicting identities.
            for (name, table) in prior["tables"].as_object_mut().unwrap() {
                let rows = std::mem::take(table["rows"].as_array_mut().unwrap());
                contracts::merge(&mut bundle, name, rows)?;
            }
            files.push(json!({"dependency":dep.path,"sha256":dep.sha256}));
        }
        // Conflict evidence is only needed while admitting the dependency set.
        // Do not retain full compact graph inventories during report generation.
        drop(report_roads);
        ensure!(
            !inputs.is_empty(),
            "run requires qualified source provenance, directly or through dependencies"
        );
        // Paths do not identify scientific content. Hashes, parameters, contracts,
        // and every pinned engine do; output directories and wall time do not.
        let seed = json!({"operation":job.operation,"parameters":job.parameters,
            "assets":job.assets.iter().map(|a|json!({"role":a.role,"receipt":a.receipt})).collect::<Vec<_>>(),
            "dependencies":job.dependencies.iter().map(|d|&d.sha256).collect::<Vec<_>>(),
            "engines":runtime.environment(),"native_library_hashes":runtime.native_libraries.iter().map(|f|&f.sha256).collect::<Vec<_>>(),"code_sha256":executable_sha256()?,
            "contract_sha256":sha256_bytes(&serde_json::to_vec(contracts::schema())?),
            "catalogue_sha256":sha256_bytes(&serde_json::to_vec(contracts::catalogue())?)});
        let run_id = format!("dhe_{}", sha256_bytes(&serde_json::to_vec(&seed)?));
        fs::create_dir_all(&output)?;
        fs::write(
            output.join("job.original.json"),
            serde_json::to_vec_pretty(&job)?,
        )?;
        let ctx = Self {
            job,
            job_base: local_path(Path::new("."), job_base)?,
            output,
            run_id,
            runtime,
            bundle,
            produced: BTreeSet::new(),
            input_sources,
            inputs,
            file_receipts: files,
            dependency_projection,
        };
        ctx.validate_dependency_geometry()?;
        Ok(ctx)
    }
    pub(crate) fn dependency_projection(&self) -> Option<Value> {
        (!self.dependency_projection.is_empty()).then(|| json!({
            "policy":"corridor_report_road_inventory_projection_v1",
            "full_producer_bundles_verified":true,
            "full_native_geometry_checked_before_projection":true,
            "all_road_identity_conflicts_checked":true,
            "non_road_tables_unchanged":true,
            "original_bundle_bytes_preserved":true,
            "scope":"Referenced canonical road subset for local reporting; not a complete routing graph",
            "dependencies":self.dependency_projection
        }))
    }
    pub fn asset(&self, role: &str) -> Result<&Asset> {
        self.job
            .assets
            .iter()
            .find(|a| a.role == role)
            .with_context(|| format!("missing asset role {role}"))
    }
    pub fn tool(&self, name: &str) -> Result<&Path> {
        self.runtime
            .tools
            .get(name)
            .map(|t| t.path.as_path())
            .with_context(|| format!("missing pinned native tool {name}"))
    }
    /// Resolve a manifest parameter relative to its original job directory.
    pub fn resolve_parameter_file(&self, file: &FileRef) -> Result<FileRef> {
        let resolved = FileRef {
            path: local_path(&file.path, &self.job_base)?,
            sha256: file.sha256.clone(),
        };
        verify_file(&resolved)?;
        Ok(resolved)
    }
    pub fn row(&self, name: &str, source_id: Option<&str>) -> Result<Map<String, Value>> {
        let props = contracts::schema()["$defs"][name]["properties"]
            .as_object()
            .context("unknown row contract")?;
        let mut row = Map::new();
        for (field, s) in props {
            if let Some(c) = s.get("const") {
                row.insert(field.clone(), c.clone());
            } else if s["type"]
                .as_array()
                .is_some_and(|a| a.contains(&json!("null")))
            {
                row.insert(field.clone(), Value::Null);
            }
        }
        if props.contains_key("source_release_id") {
            row.insert("source_release_id".into(), json!(source_id));
        }
        if props.contains_key("run_id") {
            row.insert("run_id".into(), json!(self.run_id));
        }
        for m in contracts::catalogue()["tables"][name]["measures"]
            .as_array()
            .unwrap()
        {
            let status = m["status"].as_str().unwrap();
            if let Some((parent, child)) = status.split_once('.') {
                row.entry(parent.to_string()).or_insert(json!({}))[child] = json!("unknown");
            } else {
                row.insert(status.to_string(), json!("unknown"));
            }
        }
        Ok(row)
    }
    pub fn query(&self, sql: &str) -> Result<Vec<Value>> {
        native_query(&self.runtime, &self.output, sql)
    }
    pub fn execute(&self, sql: &str) -> Result<()> {
        self.query(sql)?;
        Ok(())
    }
    fn validate_dependency_geometry(&self) -> Result<()> {
        validate_bundle_geometry(&self.bundle, &self.runtime, &self.output)
    }
    pub fn write_table(&mut self, name: &str, rows: Vec<Value>) -> Result<()> {
        contracts::merge(&mut self.bundle, name, rows)?;
        self.produced.insert(name.to_string());
        Ok(())
    }
    fn parquet(&self, name: &str, rows: &[Value]) -> Result<Value> {
        let props = contracts::schema()["$defs"][name]["properties"]
            .as_object()
            .context("table schema missing")?;
        let json_path = self.output.join(format!("{name}.rows.json"));
        fs::write(&json_path, serde_json::to_vec(rows)?)?;
        let mut cols = Vec::new();
        let mut selects = Vec::new();
        for (field, s) in props {
            // JSON envelopes encode WKB as hex text even when the accepted
            // physical field contract names BLOB. Decode only after reading
            // that textual representation; from_hex does not accept a BLOB.
            let sql_type = if field == "geometry" {
                "VARCHAR".into()
            } else {
                sql_type(s)
            };
            cols.push(format!("{}:{}", sql_literal(field), sql_literal(&sql_type)));
            selects.push(if field == "geometry" {
                format!("from_hex({}) AS {}", sql_ident(field), sql_ident(field))
            } else {
                sql_ident(field)
            });
        }
        let query = format!(
            "SELECT {} FROM read_json({},format='array',columns={{{}}},ignore_errors=false)",
            selects.join(","),
            sql_literal(&json_path.to_string_lossy()),
            cols.join(",")
        );
        let path = self.output.join(format!("{name}.parquet"));
        let metadata = self.bundle["tables"][name]
            .get("geo")
            .map(|g| format!(",KV_METADATA {{geo:{}}}", sql_literal(&g.to_string())))
            .unwrap_or_default();
        let order = contracts::catalogue()["tables"][name]["primary_key"]
            .as_array()
            .unwrap()
            .iter()
            .map(|f| sql_ident(f.as_str().unwrap()))
            .collect::<Vec<_>>()
            .join(",");
        self.execute(&format!(
            "COPY ({query} ORDER BY {order}) TO {} (FORMAT PARQUET,COMPRESSION ZSTD{metadata});",
            sql_literal(&path.to_string_lossy())
        ))?;
        if contracts::allowed_geometry_types(name).is_some() {
            self.validate_geometry(&path, name)?;
        }
        let count = self.query(&format!(
            "SELECT count(*) AS n FROM read_parquet({});",
            sql_literal(&path.to_string_lossy())
        ))?;
        ensure!(
            count[0]["n"].as_u64() == Some(rows.len() as u64),
            "Parquet row count differs from canonical rows"
        );
        fs::remove_file(json_path)?;
        Ok(
            json!({"table":name,"path":format!("{name}.parquet"),"sha256":sha256_file(&path)?,"content_sha256":sha256_bytes(&serde_json::to_vec(rows)?)}),
        )
    }
    fn validate_geometry(&self, path: &Path, name: &str) -> Result<()> {
        let p = sql_literal(&path.to_string_lossy());
        // DuckDB 2 decodes GeoParquet WKB to its CRS-aware GEOMETRY type on read.
        let physical=self.query(&format!("SELECT count(*) AS n FROM parquet_schema({p}) WHERE name='geometry' AND type='BYTE_ARRAY';"))?;
        ensure!(
            physical[0]["n"] == 1,
            "geometry must be physical binary WKB"
        );
        let allowed =
            contracts::allowed_geometry_types(name).context("spatial table type set missing")?;
        let expected = allowed
            .iter()
            .map(|kind| sql_literal(&kind.to_ascii_uppercase()))
            .collect::<Vec<_>>()
            .join(",");
        let results=self.query(&format!("SELECT count(*) AS bad FROM (SELECT geometry AS g FROM read_parquet({p}) WHERE geometry IS NOT NULL) WHERE ST_GeometryType(g)::VARCHAR NOT IN ({expected}) OR NOT ST_IsValid(g) OR ST_IsEmpty(g) OR ST_HasZ(g) OR ST_HasM(g) OR NOT isfinite(ST_XMin(g)) OR NOT isfinite(ST_YMin(g)) OR NOT isfinite(ST_XMax(g)) OR NOT isfinite(ST_YMax(g)) OR ST_XMin(g)<-180 OR ST_XMax(g)>180 OR ST_YMin(g)<-90 OR ST_YMax(g)>90;"))?;
        ensure!(
            results[0]["bad"] == 0,
            "invalid/nonfinite/out-of-bounds geometry in {name}"
        );
        let meta = self.query(&format!(
            "SELECT decode(value) AS value FROM parquet_kv_metadata({p}) WHERE decode(key)='geo';"
        ))?;
        ensure!(meta.len() == 1, "GeoParquet metadata missing");
        ensure!(
            contracts::parse_json(meta[0]["value"].as_str().unwrap())?
                == self.bundle["tables"][name]["geo"],
            "GeoParquet CRS metadata mismatch"
        );
        if contracts::catalogue()["tables"][name]["geometry_type"].is_array() {
            let actual = self.query(&format!(
                "SELECT DISTINCT ST_GeometryType(geometry)::VARCHAR AS kind FROM read_parquet({p}) WHERE geometry IS NOT NULL ORDER BY kind;"
            ))?;
            let actual: BTreeSet<_> = actual
                .iter()
                .map(|row| row["kind"].as_str().unwrap().to_owned())
                .collect();
            let declared: BTreeSet<_> =
                self.bundle["tables"][name]["geo"]["columns"]["geometry"]["geometry_types"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|kind| kind.as_str().unwrap().to_ascii_uppercase())
                    .collect();
            ensure!(
                actual == declared,
                "GeoParquet metadata does not describe actual emitted geometry types"
            );
        }
        Ok(())
    }
    pub fn finish(mut self, diagnostics: Value) -> Result<Value> {
        // Recheck after native tools finish, before publishing, to catch inputs
        // or native dependencies changed concurrently with a long operation.
        self.runtime.verify()?;
        for asset in &self.job.assets {
            ensure!(
                sha256_file(&asset.path)? == asset.receipt["sha256"],
                "source changed during execution"
            );
            ensure!(
                sha256_file(asset.terms_path.as_ref().unwrap())? == asset.receipt["terms_sha256"],
                "terms changed during execution"
            );
        }
        for dependency in &self.job.dependencies {
            verify_file(dependency)?;
        }
        for input in self.inputs.values() {
            verify_file(&FileRef {
                path: PathBuf::from(input["path"].as_str().unwrap()),
                sha256: input["sha256"].as_str().unwrap().into(),
            })?;
        }
        for file in &self.file_receipts {
            if let Some(path) = file["terms"].as_str() {
                verify_file(&FileRef {
                    path: PathBuf::from(path),
                    sha256: file["terms_sha256"].as_str().unwrap().into(),
                })?;
            }
        }
        let outputs = self
            .produced
            .iter()
            .map(|name| self.parquet(name, contracts::rows(&self.bundle, name)))
            .collect::<Result<Vec<_>>>()?;
        // Discard disposable top-level native databases/conversion containers;
        // retain the explicitly auditable graph and diagnostic artifacts.
        for entry in fs::read_dir(&self.output)? {
            let p = entry?.path();
            if p.is_file() && !p.extension().is_some_and(|e| e == "parquet" || e == "json") {
                fs::remove_file(p)?;
            }
        }
        fs::write(
            self.output.join("input-receipts.json"),
            serde_json::to_vec_pretty(&self.file_receipts)?,
        )?;
        fs::write(
            self.output.join("runtime-inventory.json"),
            serde_json::to_vec_pretty(&self.runtime)?,
        )?;
        let mut artifacts = Vec::new();
        artifact_files(&self.output, &self.output, &mut artifacts)?;
        artifacts.sort_by_key(|v| v["path"].as_str().unwrap().to_owned());
        // Invocation directories do not identify the source of this binary.
        // Cargo binds this revision at build time; dirty builds are explicit.
        let commit = env!("DHE_BUILD_COMMIT");
        let created = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true);
        let absent = json!({"threshold":null,"comparison":null,"evidence_status":"absent"});
        let licences=self.input_sources.values().map(|s|json!({"source_release_id":s["source_release_id"],"analysis_eligibility":s["analysis_eligibility"],"reuse_status":s["reuse_status"],"redistribution_status":s["redistribution_status"],"attribution":s["attribution"]})).collect::<Vec<_>>();
        let mut parameters = self.job.parameters.clone();
        parameters["executable_sha256"] = json!(executable_sha256()?);
        parameters["build_source_dirty"] = json!(env!("DHE_BUILD_SOURCE_DIRTY") == "true");
        parameters["code_commit_basis"] = json!("embedded build checkout revision");
        parameters["contract_sha256"] =
            json!(sha256_bytes(&serde_json::to_vec(contracts::schema())?));
        parameters["catalogue_sha256"] =
            json!(sha256_bytes(&serde_json::to_vec(contracts::catalogue())?));
        parameters["offline_enforcement"] = json!(
            "Linux seccomp: IPv4/IPv6 socket, connect, sendto denied with EPERM; inherited by native children"
        );
        parameters["dependency_bundle_sha256"] = json!(
            self.job
                .dependencies
                .iter()
                .map(|d| &d.sha256)
                .collect::<Vec<_>>()
        );
        parameters["runtime_inventory_sha256"] =
            json!(sha256_bytes(&serde_json::to_vec_pretty(&self.runtime)?));
        parameters["adapter_diagnostics"] = diagnostics.clone();
        if let Some(projection) = self.dependency_projection() {
            parameters["dependency_projection"] = projection;
        }
        parameters["artifact_files"] = json!(artifacts);
        let crs_operations = self
            .job
            .parameters
            .get("crs_operations")
            .cloned()
            .unwrap_or(json!([]));
        let connectivity = contracts::CONNECTIVITY_TABLES
            .iter()
            .any(|name| self.produced.contains(*name));
        let care = self.job.operation.starts_with("care-");
        let corridor = self.job.operation.starts_with("corridor-");
        let disaster = self.job.operation.starts_with("disaster-");
        let random_seed = if self.produced.contains("coverage_discrepancy")
            && self.job.parameters["uncertainty"]["method"] == "cluster_bootstrap"
        {
            self.job.parameters["uncertainty"]["seed"].clone()
        } else {
            Value::Null
        };
        let run = json!({"schema_version":"0.1.0","run_id":self.run_id,"created_at":created,"code_commit":commit,
            "contract_versions":contracts::contract_versions(&self.bundle),"inputs":self.inputs.values().collect::<Vec<_>>(),"outputs":outputs,
            "command":format!("dhe run {} --offline",self.job.operation),"parameters":parameters,
            "environment":self.runtime.environment(),"crs_operations":crs_operations,"random_seed":random_seed,
            "network_mode":"offline","thread_policy":"single_thread",
            "quality_profile":{"service":if disaster {"bounded_historical_exposure_or_conditional_scenario_not_observed_outage_or_clinical_isolation"} else if corridor {"modelled_bounded_corridor_scenario_no_emergency_call_or_response_claim"} else if care {"modelled_bounded_care_access_no_clinical_or_emergency_routing_claim"} else if connectivity {"source_specific_research_scenarios_in_rows_no_clinical_claim"} else {"foundation_no_clinical_quality_claim"},"upload_mbps":absent,"download_mbps":absent,"rtt_ms":absent,"jitter_ms":absent,"packet_loss_fraction":absent,"availability_fraction":absent},
            "source_licence_report":licences,"validation_results":[{"check_id":if disaster {"disaster_boundary"} else if corridor {"corridor_boundary"} else if care {"care_boundary"} else if connectivity {"connectivity_boundary"} else {"foundation_boundary"},"status":"passed","detail":"Source and terms bytes, dependency hashes, composed row schema, relationships, explicit CRS and physical Parquet checked; network system calls denied."}],"feasibility_status":if self.produced.contains("coverage_discrepancy") || self.produced.contains("care_access") || self.produced.contains("corridor_risk") || self.produced.contains("isolation_scenario") {"descriptive_only"} else {"not_applicable"}});
        contracts::merge(&mut self.bundle, "run_manifest", vec![run.clone()])?;
        contracts::validate(&self.bundle)?;
        let mut bundle_file = BufWriter::new(fs::File::create(self.output.join("bundle.json"))?);
        serde_json::to_writer_pretty(&mut bundle_file, &self.bundle)?;
        bundle_file.flush()?;
        drop(bundle_file);
        fs::write(
            self.output.join("manifest.json"),
            serde_json::to_vec_pretty(&run)?,
        )?;
        Ok(
            json!({"status":"passed","run_id":self.run_id,"outputs":outputs,"diagnostics":diagnostics,"bundle_sha256":sha256_file(&self.output.join("bundle.json"))?}),
        )
    }
}

pub fn verify_manifest(input: &Path) -> Result<Value> {
    let parent = input.parent().unwrap_or(Path::new("."));
    let bundle = contracts::read_json(&parent.join("bundle.json"))?;
    verify_manifest_with_bundle(input, &bundle)
}

// Context has already read the exact dependency bytes and checked their hash
// against the producer bundle. Reuse that value, preserving every manifest,
// source, terms, artifact, dependency and canonical-output check below.
fn verify_manifest_with_bundle(input: &Path, bundle: &Value) -> Result<Value> {
    let manifest = contracts::read_json(input)?;
    contracts::validate_row("run_manifest", &manifest)?;
    let parent = input.parent().unwrap_or(Path::new("."));
    contracts::validate(bundle)?;
    ensure!(
        contracts::rows(bundle, "run_manifest").contains(&manifest),
        "manifest does not occur in canonical bundle"
    );
    let inventory = parent.join("runtime-inventory.json");
    ensure!(
        sha256_file(&inventory)? == manifest["parameters"]["runtime_inventory_sha256"],
        "runtime inventory hash differs from manifest"
    );
    RuntimeConfig::load(&inventory)?;
    let mut artifact_names = BTreeSet::new();
    for file in manifest["parameters"]["artifact_files"]
        .as_array()
        .context("artifact inventory missing")?
    {
        let relative = Path::new(file["path"].as_str().context("artifact path missing")?);
        ensure!(
            artifact_names.insert(relative.to_path_buf()),
            "duplicate artifact path"
        );
        ensure!(
            !relative.as_os_str().is_empty()
                && relative
                    .components()
                    .all(|c| matches!(c, std::path::Component::Normal(_))),
            "artifact path escapes its bundle"
        );
        let path = fs::canonicalize(parent.join(relative))?;
        ensure!(
            path.starts_with(fs::canonicalize(parent)?),
            "artifact resolves outside its bundle"
        );
        verify_file(&FileRef {
            path,
            sha256: file["sha256"]
                .as_str()
                .context("artifact hash missing")?
                .into(),
        })?;
    }
    for required in [
        "input-receipts.json",
        "runtime-inventory.json",
        "job.original.json",
    ] {
        ensure!(
            artifact_names.contains(Path::new(required)),
            "required artifact is not hashed: {required}"
        );
    }
    for item in manifest["inputs"].as_array().unwrap() {
        let p = PathBuf::from(item["path"].as_str().unwrap());
        let p = if p.is_absolute() {
            p
        } else {
            std::env::current_dir()?.join(p)
        };
        verify_file(&FileRef {
            path: p,
            sha256: item["sha256"].as_str().unwrap().to_string(),
        })?;
    }
    for item in manifest["outputs"].as_array().unwrap() {
        let relative = Path::new(item["path"].as_str().unwrap());
        ensure!(
            relative.components().count() == 1 && !relative.is_absolute(),
            "manifest output must be a direct bundle file"
        );
        verify_file(&FileRef {
            path: parent.join(relative),
            sha256: item["sha256"].as_str().unwrap().to_string(),
        })?;
        let rows = contracts::rows(bundle, item["table"].as_str().unwrap());
        ensure!(
            sha256_bytes(&serde_json::to_vec(rows)?) == item["content_sha256"],
            "sorted content hash mismatch"
        );
    }
    let mut receipt_sources = BTreeSet::new();
    let mut dependency_hashes = Vec::new();
    let input_sources: BTreeSet<_> = manifest["inputs"]
        .as_array()
        .unwrap()
        .iter()
        .map(|i| i["source_release_id"].as_str().unwrap().to_owned())
        .collect();
    for receipt in contracts::read_json(&parent.join("input-receipts.json"))?
        .as_array()
        .context("input receipt array missing")?
    {
        if let Some(id) = receipt["source_release_id"].as_str() {
            ensure!(
                receipt_sources.insert(id.to_owned()),
                "duplicate source terms receipt"
            );
            let source = contracts::rows(bundle, "source_release")
                .iter()
                .find(|s| s["source_release_id"] == id)
                .context("receipt source absent")?;
            ensure!(
                source["sha256"] == receipt["sha256"]
                    && source["terms_sha256"] == receipt["terms_sha256"],
                "receipt contradicts source/terms hashes"
            );
            verify_file(&FileRef {
                path: receipt["asset"]
                    .as_str()
                    .context("receipt asset path missing")?
                    .into(),
                sha256: receipt["sha256"]
                    .as_str()
                    .context("receipt asset hash missing")?
                    .into(),
            })?;
            let path = receipt["terms"]
                .as_str()
                .context("receipt terms path missing")?;
            verify_file(&FileRef {
                path: path.into(),
                sha256: receipt["terms_sha256"]
                    .as_str()
                    .context("terms hash missing")?
                    .into(),
            })?;
        } else if let Some(path) = receipt["dependency"].as_str() {
            dependency_hashes.push(
                receipt["sha256"]
                    .as_str()
                    .context("dependency hash missing")?
                    .to_owned(),
            );
            verify_file(&FileRef {
                path: path.into(),
                sha256: receipt["sha256"].as_str().unwrap().into(),
            })?;
        } else {
            anyhow::bail!("unidentified input receipt");
        }
    }
    ensure!(
        receipt_sources == input_sources,
        "terms receipts do not cover all input sources exactly once"
    );
    let mut expected_dependencies = manifest["parameters"]["dependency_bundle_sha256"]
        .as_array()
        .context("dependency inventory missing")?
        .iter()
        .map(|v| {
            v.as_str()
                .context("invalid dependency hash")
                .map(str::to_owned)
        })
        .collect::<Result<Vec<_>>>()?;
    dependency_hashes.sort();
    expected_dependencies.sort();
    ensure!(
        dependency_hashes == expected_dependencies,
        "dependency receipt list differs from manifest"
    );
    Ok(
        json!({"status":"passed","run_id":manifest["run_id"],"verified":"source, terms, dependencies, actual output bytes and canonical content hashes"}),
    )
}

#[cfg(test)]
mod report_admission_tests {
    use super::*;

    fn fixture() -> Value {
        serde_json::from_str(include_str!("../fixtures/corridor/minimal.json")).unwrap()
    }

    #[test]
    fn report_projection_preserves_exact_outcomes_aliases_and_semantic_closure() {
        let mut bundle = fixture();
        let original = bundle.clone();
        let mut unused = contracts::rows(&bundle, "road_edge")[0].clone();
        unused["edge_id"] = json!("UNREFERENCED-ROAD");
        bundle["tables"]["road_edge"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(unused);
        let mut other_graph = contracts::rows(&bundle, "road_edge")[0].clone();
        other_graph["graph_version"] = json!("OTHER-GRAPH-SAME-EDGE-ID");
        bundle["tables"]["road_edge"]["rows"]
            .as_array_mut()
            .unwrap()
            .push(other_graph);
        contracts::validate(&bundle).unwrap();
        let receipt = project_corridor_report_roads(&mut bundle).unwrap();
        assert_eq!(receipt["discarded_row_count"], 2);
        assert_eq!(bundle, original);
        contracts::validate(&bundle).unwrap();
    }

    #[test]
    fn discarded_road_conflict_is_still_rejected() {
        let mut row = contracts::rows(&fixture(), "road_edge")[0].clone();
        row["edge_id"] = json!("UNREFERENCED-ROAD");
        let mut first = json!({"tables":{"road_edge":{"rows":[row.clone()]}}});
        let mut admission = ReportRoadAdmission::default();
        admission.admit(&first).unwrap();
        let projection = project_corridor_report_roads(&mut first).unwrap();
        assert_eq!(projection["retained_row_count"], 0);
        row["surface"] = json!("conflicting-surface");
        let second = json!({"tables":{"road_edge":{"rows":[row]}}});
        assert!(
            admission
                .admit(&second)
                .unwrap_err()
                .to_string()
                .contains("conflicting dependency or output row in road_edge")
        );
    }

    #[test]
    fn compact_conflict_cache_preserves_value_equality_for_signed_zero() {
        let mut negative = contracts::rows(&fixture(), "road_edge")[0].clone();
        negative["duration_s"] = json!(-0.0);
        negative["duration_s_status"] = json!("observed");
        let mut positive = negative.clone();
        positive["duration_s"] = json!(0.0);
        assert_eq!(negative, positive);
        assert_ne!(
            serde_json::to_vec(&negative).unwrap(),
            serde_json::to_vec(&positive).unwrap()
        );
        let mut admission = ReportRoadAdmission::default();
        admission
            .admit(&json!({"tables":{"road_edge":{"rows":[negative]}}}))
            .unwrap();
        admission
            .admit(&json!({"tables":{"road_edge":{"rows":[positive]}}}))
            .unwrap();
    }

    #[test]
    fn unknown_typed_dependency_semantics_keep_the_complete_inventory() {
        let mut bundle = fixture();
        bundle["tables"]["infrastructure_dependency"] =
            json!({"rows":[{"upstream_asset_type":"road_edge"}]});
        let original = bundle.clone();
        let receipt = project_corridor_report_roads(&mut bundle).unwrap();
        assert_eq!(receipt["status"], "retained");
        assert_eq!(receipt["discarded_row_count"], 0);
        assert_eq!(bundle, original);
    }

    #[test]
    fn report_projection_rejects_a_missing_graph_qualified_alias() {
        let mut bundle = fixture();
        bundle["tables"]["corridor_risk"]["rows"][0]["parent_edge_aliases"]
            .as_array_mut()
            .unwrap()
            .push(json!("ABSENT-ALIAS"));
        assert!(
            project_corridor_report_roads(&mut bundle)
                .unwrap_err()
                .to_string()
                .contains("lost a required graph-qualified reference")
        );
    }
}
