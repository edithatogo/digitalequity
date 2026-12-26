//! Exercise the production binary. The global subscriber cannot be reset in process.

use serde_json::Value;
use std::process::{Command, Output};

fn validate(args: &[&str], env: &[(&str, &str)]) -> Output {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_dhe"));
    cmd.env_remove("DHE_LOG").env_remove("RUST_LOG");
    cmd.envs(env.iter().copied())
        .args(["contracts", "validate", "--fixture", "minimal"])
        .args(args)
        .output()
        .unwrap()
}

#[test]
fn json_logs_are_separate_from_command_output() {
    let quiet = validate(&[], &[]);
    assert!(quiet.status.success());
    assert!(quiet.stderr.is_empty());
    let verbose = validate(
        &["--log-format", "json", "--log-level", "info"],
        &[("DHE_LOG", "off"), ("RUST_LOG", "off")],
    );
    assert!(verbose.status.success());
    assert_eq!(quiet.stdout, verbose.stdout);
    let _: Value = serde_json::from_slice(&verbose.stdout).unwrap();
    let log: Value = serde_json::from_slice(&verbose.stderr).unwrap();
    assert_eq!(log["level"], "INFO");
    assert_eq!(log["fields"]["message"], "dhe.offline.enabled");
    assert_eq!(log["fields"].as_object().unwrap().len(), 1);
}

#[test]
fn filter_precedence_and_invalid_inputs() {
    let defaults = validate(&[], &[("RUST_LOG", "dhe=info")]);
    assert!(defaults.status.success());
    assert!(
        String::from_utf8(defaults.stderr)
            .unwrap()
            .contains("dhe.offline.enabled")
    );
    let silent = validate(&[], &[("RUST_LOG", "info"), ("DHE_LOG", "off")]);
    assert!(silent.status.success());
    assert!(silent.stderr.is_empty());
    for args in [
        ["--log-level", "unknown"],
        ["--log-level", ""],
        ["--log-level", "5"],
        ["--log-format", "xml"],
    ] {
        let rejected = validate(&args, &[]);
        assert!(!rejected.status.success());
        assert!(rejected.stdout.is_empty());
    }
}

#[test]
fn inherited_diagnostics_preserve_one_structured_failure_for_automation() {
    for (name, level) in [("DHE_LOG", "trace"), ("RUST_LOG", "dhe=info")] {
        let result = Command::new(env!("CARGO_BIN_EXE_dhe"))
            .env_remove("DHE_LOG")
            .env_remove("RUST_LOG")
            .env(name, level)
            .args(["contracts", "validate", "--fixture", "invalid"])
            .output()
            .unwrap();
        assert_eq!(result.status.code(), Some(1));
        assert!(result.stdout.is_empty());
        let error: Value = serde_json::from_slice(&result.stderr).unwrap();
        assert_eq!(error["status"], "failed");
    }
}

#[test]
fn offline_guard_still_rejects_job_without_offline_flag() {
    let result = Command::new(env!("CARGO_BIN_EXE_dhe"))
        .args([
            "--log-level",
            "info",
            "--log-format",
            "json",
            "run",
            "--job",
            "missing.json",
            "--output",
            "unused",
        ])
        .output()
        .unwrap();
    assert!(!result.status.success());
    assert!(result.stdout.is_empty());
    let lines: Vec<Value> = String::from_utf8(result.stderr)
        .unwrap()
        .lines()
        .map(|line| serde_json::from_str(line).unwrap())
        .collect();
    assert_eq!(lines.len(), 2);
    assert_eq!(lines[1]["status"], "failed");
    assert!(lines[1]["error"].as_str().unwrap().contains("--offline"));
}
