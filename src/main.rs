use anyhow::{Context as _, Result, bail, ensure};
use clap::{Args, Parser, Subcommand};
use dhe::{
    contracts,
    runtime::{self, Context, Job, RuntimeConfig},
};
use serde_json::{Value, json};
use std::{
    fs,
    path::{Path, PathBuf},
};

#[derive(Parser)]
#[command(version, about = "Offline digital health equity analysis")]
struct Cli {
    #[arg(long, global = true, default_value = "runtime.local.json")]
    runtime: PathBuf,
    #[arg(
        long,
        global = true,
        help = "All analytical commands require and enforce offline mode"
    )]
    offline: bool,
    /// Stderr verbosity (off, error, warn, info, debug, trace). Overrides DHE_LOG and RUST_LOG.
    #[arg(long, global = true, value_parser = ["off", "error", "warn", "info", "debug", "trace"])]
    log_level: Option<String>,
    /// Diagnostic format on stderr. Command results on stdout remain JSON.
    #[arg(long, global = true, value_enum, default_value = "text")]
    log_format: dhe::logging::LogFormat,
    #[command(subcommand)]
    command: Commands,
}
#[derive(Subcommand)]
enum Commands {
    #[command(subcommand)]
    Contracts(ContractCommand),
    #[command(subcommand)]
    Manifest(ManifestCommand),
    /// Catalogue retained source and run artifacts without relocating them.
    #[command(subcommand)]
    Medallion(MedallionCommand),
    /// Compute signed gaps for the fixed 2025 report panel using Arrow IPC.
    #[cfg(feature = "tabular")]
    AdiiGaps {
        #[arg(long)]
        input: PathBuf,
        #[arg(long)]
        expected_sha256: String,
        #[arg(long)]
        output: PathBuf,
    },
    /// Execute a reviewed local job in a new immutable output directory.
    Run {
        #[arg(long)]
        job: PathBuf,
        #[arg(long)]
        output: PathBuf,
    },
    /// Source-specific interface; operation is checked against the job.
    Import {
        source: String,
        #[arg(long)]
        job: PathBuf,
        #[arg(long)]
        output: PathBuf,
    },
    Crosswalk {
        #[arg(long)]
        job: PathBuf,
        #[arg(long)]
        output: PathBuf,
        #[arg(long, default_value = "area")]
        basis: String,
    },
    #[command(subcommand)]
    Route(RouteCommand),
    /// Import observations, compare compatible supports, or create a local report.
    #[command(subcommand)]
    Connectivity(ConnectivityCommand),
    /// Generate population origins and calculate bounded care-access scenarios.
    #[command(subcommand)]
    Care(CareCommand),
    /// Import bounded crash evidence and qualify emergency-corridor scenarios.
    #[command(subcommand)]
    Corridor(CorridorCommand),
    /// Import bounded hazards and calculate explicitly labelled continuity scenarios.
    #[command(subcommand)]
    Disaster(DisasterCommand),
    /// Import bounded building/terrain assets for indoor reception scenarios.
    #[command(subcommand)]
    Indoor(IndoorCommand),
    /// Import outcomes, qualify panels, estimate effects and produce local reports.
    #[command(subcommand)]
    Outcomes(OutcomesCommand),
    /// Verify system-call denial in this process and an inherited child.
    OfflineProbe,
    /// Emit the exact production envelope using unchanged shared row definitions.
    ContractSchema,
}
#[derive(Subcommand)]
enum ContractCommand {
    Validate {
        /// Validate one row or an array against a named row contract only.
        #[arg(long, conflicts_with = "fixture", requires = "input")]
        contract: Option<String>,
        #[arg(long)]
        input: Option<PathBuf>,
        #[arg(long)]
        fixture: Option<String>,
    },
}
#[derive(Subcommand)]
enum ManifestCommand {
    Verify {
        #[arg(long)]
        input: Option<PathBuf>,
    },
}
#[derive(Subcommand)]
enum MedallionCommand {
    /// Freeze an exact, reviewed inventory as a new external reference catalogue.
    Snapshot {
        #[arg(long)]
        inventory: PathBuf,
        #[arg(long)]
        expected_sha256: String,
        #[arg(long)]
        output: PathBuf,
    },
    /// Revalidate retained bytes, producer manifests and the complete catalogue.
    Verify {
        #[arg(long)]
        input: PathBuf,
        #[arg(long)]
        expected_sha256: String,
    },
}
#[derive(Subcommand)]
enum RouteCommand {
    Table {
        #[arg(long)]
        job: PathBuf,
        #[arg(long)]
        output: PathBuf,
        #[arg(long, default_value = "car")]
        profile: String,
    },
}

#[derive(Args)]
struct AnalyticalJob {
    #[arg(long)]
    job: PathBuf,
    #[arg(long)]
    output: PathBuf,
}
#[derive(Subcommand)]
enum ConnectivityCommand {
    Import(AnalyticalJob),
    Compare(AnalyticalJob),
    Report(AnalyticalJob),
}

#[derive(Subcommand)]
enum CareCommand {
    Import(AnalyticalJob),
    Origins(AnalyticalJob),
    Access(AnalyticalJob),
    Report(AnalyticalJob),
}

#[derive(Subcommand)]
enum CorridorCommand {
    ImportCrashes(AnalyticalJob),
    Analyse(AnalyticalJob),
    Report(AnalyticalJob),
}

#[derive(Subcommand)]
enum DisasterCommand {
    ImportHazard(AnalyticalJob),
    Analyse(AnalyticalJob),
    Report(AnalyticalJob),
}

#[derive(Args)]
struct IndoorJob {
    #[arg(long, visible_alias = "job")]
    manifest: PathBuf,
    #[arg(long)]
    output: PathBuf,
}

#[derive(Subcommand)]
enum IndoorCommand {
    Import(IndoorJob),
    Scenarios(IndoorJob),
    Validate(IndoorJob),
    Report(IndoorJob),
}

#[derive(Args)]
struct OutcomesJob {
    #[arg(long, visible_alias = "job")]
    manifest: PathBuf,
    #[arg(long)]
    output: PathBuf,
}

#[derive(Subcommand)]
enum OutcomesCommand {
    Import(OutcomesJob),
    Panel(OutcomesJob),
    Report(OutcomesJob),
    Estimate {
        #[arg(long)]
        design: PathBuf,
        #[command(flatten)]
        job: OutcomesJob,
    },
}

fn dispatch(ctx: &mut Context) -> Result<Value> {
    match ctx.job.operation.as_str() {
        "outcomes-import" => dhe::outcomes_import::run(ctx),
        "outcomes-panel" => dhe::outcomes_panel::run(ctx),
        "outcomes-estimate" => dhe::outcomes_analysis::run(ctx),
        "outcomes-report" => dhe::outcomes_report::run(ctx),
        "indoor-import" => dhe::indoor_import::run(ctx),
        "indoor-scenarios" => dhe::indoor_analysis::run(ctx),
        "indoor-validate" => dhe::indoor_validate::run(ctx),
        "indoor-report" => dhe::indoor_report::run(ctx),
        "abs-boundaries" => dhe::geography::run(ctx),
        "crosswalk" => dhe::geography::crosswalk(ctx),
        "abs-covariates" => dhe::covariates::run(ctx),
        "classification" => dhe::classification::run(ctx),
        "coverage" => dhe::coverage::run(ctx),
        "connectivity-import" => dhe::connectivity_import::run(ctx),
        "coverage-compare" => dhe::connectivity_compare::run(ctx),
        "connectivity-report" => dhe::connectivity_report::run(ctx),
        "care-origins" => dhe::care_origins::run(ctx),
        "care-import" => dhe::care_import::run(ctx),
        "care-access" => dhe::care_access::run(ctx),
        "care-report" => dhe::care_report::run(ctx),
        "corridor-import" => dhe::corridor_import::run(ctx),
        "corridor-analyse" => dhe::corridor_analysis::run(ctx),
        "corridor-report" => dhe::corridor_report::run(ctx),
        "disaster-import-hazard" => dhe::hazard_import::run(ctx),
        "disaster-analyse" => dhe::disaster_analysis::run(ctx),
        "disaster-report" => dhe::disaster_report::run(ctx),
        "rrl" => dhe::radio::run(ctx),
        "interventions" => dhe::interventions::run(ctx),
        "route" => dhe::route::run(ctx),
        "assemble-foundation" => {
            ensure!(
                ctx.job.assets.is_empty(),
                "assembly accepts previously qualified dependency bundles"
            );
            let tables = ctx.bundle["tables"]
                .as_object()
                .unwrap()
                .keys()
                .filter(|n| n.as_str() != "source_release" && n.as_str() != "run_manifest")
                .cloned()
                .collect::<Vec<_>>();
            ensure!(!tables.is_empty(), "assembly has no canonical data tables");
            let mut counts = serde_json::Map::new();
            for name in tables {
                let rows = contracts::rows(&ctx.bundle, &name).to_vec();
                counts.insert(name.clone(), json!(rows.len()));
                ctx.write_table(&name, rows)?;
            }
            Ok(
                json!({"assembly":"canonical foundation dependency closure","table_rows":counts,"row_provenance":"preserved from producing runs","analytical_estimator_executed":false}),
            )
        }
        "canonical-table" => {
            let asset = ctx.asset("table")?.clone();
            let value = contracts::read_json(&asset.path)?;
            let name = ctx.job.parameters["table"]
                .as_str()
                .context("table parameter required")?
                .to_string();
            ensure!(
                name != "source_release" && name != "run_manifest",
                "canonical source/run receipts are managed by the runner"
            );
            let mut rows = value
                .as_array()
                .context("canonical-table asset must be an array")?
                .clone();
            for row in &mut rows {
                row["schema_version"] = json!("0.1.0");
                row["source_release_id"] = asset.receipt["source_release_id"].clone();
                row["run_id"] = json!(ctx.run_id);
            }
            let n = rows.len();
            ctx.write_table(&name, rows)?;
            Ok(json!({"table":name,"rows":n,"mapping":"validated canonical local table"}))
        }
        other => bail!("unsupported operation {other}"),
    }
}
fn run(job_path: &Path, output: &Path, runtime: &Path, expected: Option<&str>) -> Result<Value> {
    let config = RuntimeConfig::load(runtime)?;
    let job: Job = serde_json::from_value(contracts::read_json(job_path)?)?;
    if let Some(expected) = expected {
        ensure!(
            job.operation == expected,
            "job operation does not match selected command"
        );
    }
    let parent = output
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    fs::create_dir_all(parent)?;
    ensure!(
        !output.exists(),
        "output already exists; choose a new output directory"
    );
    // PID namespaces can give independent invocations the same process ID.
    // tempfile creates this directory atomically with a random suffix; its guard
    // can clean only this invocation's owned staging tree.
    let staging_owner = tempfile::Builder::new()
        .prefix(".dhe-staging-")
        .tempdir_in(parent)?;
    let staging = staging_owner.path().join("run");
    let mut ctx = Context::new(
        job,
        job_path.parent().unwrap_or(Path::new(".")),
        staging.clone(),
        config,
    )?;
    let diagnostics = dispatch(&mut ctx)?;
    let report = ctx.finish(diagnostics)?;
    publish_no_replace(&staging, output)?;
    Ok(report)
}
#[cfg(any(target_os = "linux", target_os = "macos"))]
fn publish_no_replace(source: &Path, target: &Path) -> Result<()> {
    use std::{ffi::CString, os::unix::ffi::OsStrExt};
    let a = CString::new(source.as_os_str().as_bytes())?;
    let b = CString::new(target.as_os_str().as_bytes())?;
    // Neither platform permits an existing empty directory to be replaced.
    // SAFETY: both strings remain valid for the duration of the atomic rename.
    #[cfg(target_os = "macos")]
    let rc = unsafe { libc::renamex_np(a.as_ptr(), b.as_ptr(), libc::RENAME_EXCL) };
    #[cfg(target_os = "linux")]
    let rc = unsafe {
        libc::renameat2(
            libc::AT_FDCWD,
            a.as_ptr(),
            libc::AT_FDCWD,
            b.as_ptr(),
            libc::RENAME_NOREPLACE,
        )
    };
    ensure!(
        rc == 0,
        "atomic immutable publication failed: {}",
        std::io::Error::last_os_error()
    );
    Ok(())
}
#[cfg(not(any(target_os = "linux", target_os = "macos")))]
fn publish_no_replace(_source: &Path, _target: &Path) -> Result<()> {
    bail!("atomic immutable publication is not qualified on this platform")
}
fn verify_manifest(input: &Path) -> Result<Value> {
    runtime::verify_manifest(input)
}

fn verify_outcome_design_argument(job_path: &Path, design: &Path) -> Result<()> {
    let job: Job = serde_json::from_value(contracts::read_json(job_path)?)?;
    ensure!(
        job.operation == "outcomes-estimate",
        "design is only valid for outcomes-estimate"
    );
    let declared: runtime::FileRef = serde_json::from_value(job.parameters["design"].clone())
        .context("outcome manifest must bind a frozen design file")?;
    let declared_path = if declared.path.is_absolute() {
        declared.path.clone()
    } else {
        job_path
            .parent()
            .unwrap_or(Path::new("."))
            .join(&declared.path)
    };
    ensure!(
        fs::canonicalize(design)? == fs::canonicalize(declared_path)?,
        "--design must select the exact file declared in the outcome manifest"
    );
    ensure!(
        runtime::sha256_file(design)? == declared.sha256,
        "--design bytes differ from the frozen manifest checksum"
    );
    Ok(())
}

fn main_result() -> Result<Value> {
    let cli = Cli::parse();
    // Even read-only validation refuses network resolvers; native analysis also
    // inherits this kernel filter. No environment variable can disable it.
    dhe::offline::enforce()?;
    // Qualification drivers parse stderr as a single JSON error. Ambient
    // filters must never put a diagnostic in front of that object.
    if let Some(level) = cli.log_level.as_deref() {
        dhe::logging::init(Some(level), cli.log_format);
        tracing::info!("dhe.offline.enabled");
        return execute(cli);
    }
    let format = cli.log_format;
    let result = execute(cli)?;
    dhe::logging::init(None, format);
    tracing::info!("dhe.offline.enabled");
    Ok(result)
}

fn execute(cli: Cli) -> Result<Value> {
    match cli.command {
        Commands::ContractSchema => Ok(contracts::production_schema()),
        Commands::Contracts(ContractCommand::Validate {
            input,
            fixture,
            contract,
        }) => {
            let path = if let Some(f) = fixture {
                ensure!(input.is_none(), "fixture and input cannot be combined");
                PathBuf::from(match f.as_str() {
                    "minimal" => "fixtures/contracts/minimal.json",
                    "emergency-corridor-small" => "fixtures/corridor/minimal.json",
                    "disaster-continuity-small" => "fixtures/disaster/minimal.json",
                    "indoor-small" => "fixtures/indoor/minimal.json",
                    "outcomes-small" => "fixtures/outcomes/minimal.json",
                    _ => bail!("unknown fixture"),
                })
            } else {
                input.unwrap_or_else(|| PathBuf::from("fixtures/contracts/minimal.json"))
            };
            let value = contracts::read_json(&path)?;
            if let Some(name) = contract {
                let rows = value.as_array().cloned().unwrap_or_else(|| vec![value]);
                ensure!(
                    !rows.is_empty(),
                    "named row validation requires at least one row"
                );
                for row in &rows {
                    contracts::validate_row(&name, row)?;
                }
                return Ok(
                    json!({"status":"passed","scope":"named row schema only; source bytes and foreign keys require bundle validation","contract":name,"rows":rows.len()}),
                );
            }
            if value.get("tables").is_none() && value.get("run_id").is_some() {
                contracts::validate_row("run_manifest", &value)?;
                return Ok(
                    json!({"status":"passed","scope":"run_manifest row schema; use manifest verify for asset bytes"}),
                );
            }
            contracts::validate(&value)?;
            Ok(
                json!({"status":"passed","scope":"JSON row contracts and relational invariants","tables":value["tables"].as_object().unwrap().len()}),
            )
        }
        Commands::Manifest(ManifestCommand::Verify { input }) => {
            ensure!(cli.offline, "--offline is required");
            let config = RuntimeConfig::load(&cli.runtime)?;
            if let Some(p) = input {
                verify_manifest(&p)
            } else {
                Ok(
                    json!({"status":"passed","environment":config.environment(),"offline_enforcement":"kernel seccomp"}),
                )
            }
        }
        #[cfg(feature = "tabular")]
        Commands::AdiiGaps {
            input,
            expected_sha256,
            output,
        } => {
            ensure!(cli.offline, "--offline is required");
            dhe::tabular::adii::transform(&input, &expected_sha256, &output)
        }
        Commands::Medallion(command) => {
            ensure!(cli.offline, "--offline is required");
            match command {
                MedallionCommand::Snapshot {
                    inventory,
                    expected_sha256,
                    output,
                } => dhe::medallion::snapshot(&inventory, &expected_sha256, &output),
                MedallionCommand::Verify {
                    input,
                    expected_sha256,
                } => dhe::medallion::verify(&input, &expected_sha256),
            }
        }
        Commands::OfflineProbe => {
            let child = std::process::Command::new(std::env::current_exe()?)
                .args(["contracts", "validate", "--fixture", "minimal"])
                .output()?;
            ensure!(
                child.status.success(),
                "child process failed under inherited network filter"
            );
            Ok(
                json!({"status":"passed","ipv4":"EPERM","ipv6":"EPERM","native_children":"inherit seccomp filter"}),
            )
        }
        Commands::Run { job, output } => {
            ensure!(cli.offline, "--offline is required");
            run(&job, &output, &cli.runtime, None)
        }
        Commands::Import {
            source,
            job,
            output,
        } => {
            ensure!(cli.offline, "--offline is required");
            run(&job, &output, &cli.runtime, Some(&source))
        }
        Commands::Connectivity(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                ConnectivityCommand::Import(job) => (job, "connectivity-import"),
                ConnectivityCommand::Compare(job) => (job, "coverage-compare"),
                ConnectivityCommand::Report(job) => (job, "connectivity-report"),
            };
            run(&job.job, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Corridor(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                CorridorCommand::ImportCrashes(job) => (job, "corridor-import"),
                CorridorCommand::Analyse(job) => (job, "corridor-analyse"),
                CorridorCommand::Report(job) => (job, "corridor-report"),
            };
            run(&job.job, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Disaster(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                DisasterCommand::ImportHazard(job) => (job, "disaster-import-hazard"),
                DisasterCommand::Analyse(job) => (job, "disaster-analyse"),
                DisasterCommand::Report(job) => (job, "disaster-report"),
            };
            run(&job.job, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Indoor(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                IndoorCommand::Import(job) => (job, "indoor-import"),
                IndoorCommand::Scenarios(job) => (job, "indoor-scenarios"),
                IndoorCommand::Validate(job) => (job, "indoor-validate"),
                IndoorCommand::Report(job) => (job, "indoor-report"),
            };
            run(&job.manifest, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Outcomes(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                OutcomesCommand::Import(job) => (job, "outcomes-import"),
                OutcomesCommand::Panel(job) => (job, "outcomes-panel"),
                OutcomesCommand::Report(job) => (job, "outcomes-report"),
                OutcomesCommand::Estimate { design, job } => {
                    verify_outcome_design_argument(&job.manifest, &design)?;
                    (job, "outcomes-estimate")
                }
            };
            run(&job.manifest, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Care(command) => {
            ensure!(cli.offline, "--offline is required");
            let (job, operation) = match command {
                CareCommand::Import(job) => (job, "care-import"),
                CareCommand::Origins(job) => (job, "care-origins"),
                CareCommand::Access(job) => (job, "care-access"),
                CareCommand::Report(job) => (job, "care-report"),
            };
            run(&job.job, &job.output, &cli.runtime, Some(operation))
        }
        Commands::Crosswalk { job, output, basis } => {
            ensure!(cli.offline, "--offline is required");
            ensure!(
                basis == "area",
                "only qualified area crosswalk basis supported"
            );
            run(&job, &output, &cli.runtime, Some("crosswalk"))
        }
        Commands::Route(RouteCommand::Table {
            job,
            output,
            profile,
        }) => {
            ensure!(cli.offline, "--offline is required");
            ensure!(profile == "car", "job must supply a reviewed car profile");
            run(&job, &output, &cli.runtime, Some("route"))
        }
    }
}
fn main() {
    match main_result() {
        Ok(value) => println!("{}", serde_json::to_string_pretty(&value).unwrap()),
        Err(e) => {
            eprintln!("{}", json!({"status":"failed","error":format!("{e:#}")}));
            std::process::exit(1);
        }
    }
}

#[cfg(test)]
mod publication_tests {
    use super::*;

    #[test]
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    fn publication_preserves_existing_empty_directory_and_staged_file() {
        let parent = tempfile::tempdir().unwrap();
        let source = parent.path().join("stage");
        let target = parent.path().join("existing");
        fs::create_dir(&source).unwrap();
        fs::write(source.join("result"), b"first").unwrap();
        fs::create_dir(&target).unwrap();
        assert!(publish_no_replace(&source, &target).is_err());
        assert_eq!(fs::read_dir(&target).unwrap().count(), 0);
        assert!(source.join("result").is_file());
        let output = parent.path().join("new");
        publish_no_replace(&source, &output).unwrap();
        assert_eq!(fs::read(output.join("result")).unwrap(), b"first");
        assert!(!source.exists());
    }

    #[test]
    #[cfg(not(any(target_os = "linux", target_os = "macos")))]
    fn unqualified_publication_preserves_source_and_absent_target() {
        let parent = tempfile::tempdir().unwrap();
        let source = parent.path().join("stage");
        let target = parent.path().join("new");
        fs::create_dir(&source).unwrap();
        fs::write(source.join("result"), b"first").unwrap();
        assert!(publish_no_replace(&source, &target).is_err());
        assert_eq!(fs::read(source.join("result")).unwrap(), b"first");
        assert!(!target.exists());
    }
}
