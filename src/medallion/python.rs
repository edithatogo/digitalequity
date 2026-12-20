//! Fixed, embedded Python receipt adapters. Receipt-supplied programs are never run.
use crate::{contracts, runtime};
use anyhow::{Context as _, Result, ensure};
use runtime::{FileRef, ToolPin};
use serde::Deserialize;
use serde_json::{Value, json};
use std::fs;

const ADAPTER: &str = include_str!("../../tools/medallion_python.py");
const SOURCE_VERIFIER: &str = include_str!("../../tools/source_readiness.py");

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Configuration {
    schema_version: String,
    interpreter: ToolPin,
    runs: Vec<Value>,
}

pub(super) fn verify(section: &Value, inventory: &FileRef) -> Result<Value> {
    let config: Configuration = serde_json::from_value(section.clone())?;
    ensure!(
        config.schema_version == "1.0.0" && !config.runs.is_empty(),
        "unsupported or empty Python receipt configuration"
    );
    ensure!(
        config.interpreter.version == "3.15.1",
        "Python receipt adapters require CPython 3.15.1"
    );
    let base = inventory.path.parent().context("inventory has no parent")?;
    let interpreter = super::checked_ref(
        base,
        &FileRef {
            path: config.interpreter.path,
            sha256: config.interpreter.sha256,
        },
    )?;
    let directory = tempfile::tempdir()?;
    let script = directory.path().join("medallion_python.py");
    fs::write(&script, ADAPTER)?;
    fs::write(
        directory.path().join("source_readiness.py"),
        SOURCE_VERIFIER,
    )?;
    // Isolated Python ignores PYTHONPATH/user packages. Only these embedded,
    // repository-owned helpers are imported; all retained producers are data.
    let output = runtime::run_tool(
        &interpreter.path,
        &[
            "-I".into(),
            "-B".into(),
            script.to_string_lossy().into_owned(),
            "--inventory".into(),
            inventory.path.to_string_lossy().into_owned(),
            "--expected-sha256".into(),
            inventory.sha256.clone(),
        ],
        None,
    )?;
    let mut result = contracts::parse_json(&output)?;
    ensure!(
        result["kind"] == "dhe-python-continuation-references"
            && result["adapter_sha256"] == runtime::sha256_bytes(ADAPTER.as_bytes())
            && result["source_verifier_sha256"]
                == runtime::sha256_bytes(SOURCE_VERIFIER.as_bytes()),
        "Python receipt verifier identity differs from embedded helpers"
    );
    super::checked_ref(base, &interpreter)?;
    super::checked_ref(base, inventory)?;
    result["interpreter"] = json!({"file":interpreter, "version":"3.15.1"});
    Ok(result)
}
