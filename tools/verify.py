# SPDX-License-Identifier: Apache-2.0
"""Run the explicit software checks locally and in CI, retaining failed evidence.

Provision dependencies before invoking this command. It never downloads them.
Native routing, runtime-review and GDAL spatial fixture drivers require their
separate qualified runtime and are deliberately outside these software profiles.
Binary packaging also remains a separate post-validation operation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("contracts", "estimator", "continuation", "automation")
REPOSITORY = "edithatogo/digitalequity"
MAX_LOG_BYTES = 128 * 1024
SCHEMA_PATH = "tools/standards/verification-receipt.schema.json"
CONTRACT_TESTS = (
    "test_contracts.py", "test_connectivity_contracts.py", "test_care_contracts.py",
    "test_corridor_contracts.py", "test_disaster_contracts.py", "test_indoor_contracts.py",
    "test_indoor_report_oracles.py", "test_outcomes_contracts.py",
    "test_mbsp_inventory_acquisition.py", "test_mbsp_inventory_verification.py",
    "test_medicare_source_extract.py", "test_workflow_contracts.py", "test_distribution.py",
    "test_medallion_python.py",
)
CONTINUATION_TESTS = (
    "test_source_readiness.py", "test_health_atlas_readiness.py", "test_intervention_history.py",
    "test_health_descriptive.py", "test_regional_equity.py",
    "test_seifa_reconciliation.py", "test_national_geography.py", "test_adii_lga.py",
    "test_track07_release.py", "test_equity_join_audit.py", "test_publication_readiness.py",
    "test_dea_water.py", "test_calibration_protocol.py", "test_calibration_holdout.py", "test_intervention_windows.py",
    "test_cci_measurements.py", "test_gotrack_measurements.py",
    "test_operating_observations.py", "test_pph_feasibility.py",
    "test_mobile_audit.py", "test_medicare_ucc.py",
    "test_pharmacy_approvals.py", "test_gp_headcount_review.py", "test_mbsp_identity_review.py",
    "test_carrier_site_editions.py", "test_carrier_map_support.py", "test_mbsp_parcel_review.py",
    "test_mbs_modality_support.py", "test_mbs_enrolment_support.py",
    "test_round_calendar_support.py", "test_commissioning_sensitivity.py",
    "test_economic_support.py", "test_route_time_support.py",
    "test_health_irsd_overlap.py", "test_phidu_atlas.py", "test_rogs_gp.py", "test_abs_telehealth.py",
    "test_phidu_mortality.py", "test_aihw_mortality.py",
    "test_workforce_verification.py", "test_school_primary_care.py", "test_study_calendar.py",
    "test_jasper_water.py", "test_cairns_travel_sources.py", "test_public_area_snapshots.py",
    "test_jasper_restoration.py", "test_outage_validation.py", "test_jasper_support.py", "test_jasper_service_windows.py",
    "test_jasper_gfm.py", "test_jasper_sensitivity.py", "test_jasper_stage.py", "test_coastal_support.py", "test_fnq_traffic.py",
    "test_bitre_support.py", "test_mobile_pair_support.py",
    "test_mobile_audit_support.py", "test_audit_route_inventory.py", "test_audit_vintages.py",
    "test_mbsp_award_history.py", "test_mbsp_funding_audit.py", "test_gp_billing.py",
    "test_licensed_facilities.py", "test_ed_activity.py", "test_jasper_palmerston.py",
    "test_jasper_power.py", "test_priority_links.py", "test_continuation_registry.py",
    "test_frontier_roadmap.py", "test_prepare_medallion_registration.py", "test_adii_context.py",
    "test_study01_support.py",
    "test_study01_report.py",
    "test_study02_joint_barriers.py",
    "test_study03_thresholds.py",
    "test_python_wheels.py",
    "test_temporal_graph.py",
    "test_seifa_sa2.py",
    "test_hospital_workforce.py",
    "test_rfds_references.py",
    "test_sentinel_guide.py",
    "test_jasper_asset.py",
    "test_sentinel_readback.py",
    "test_jasper_catalogue.py",
    "test_jasper_rainfall.py",
    "test_broadband_reference.py",
    "test_track23_spatial_equity.py",
    "test_study04.py",
    "test_study06.py",
    "test_track23_percolation_robust_voi.py",
    "test_study05.py",
    "test_track23_credal_information.py",
    "test_track22_feeder.py",
    "test_calibration_mobile.py",
    "test_track20_ranges.py",
)
# Isolation is retained, with only this checkout and its explicit test directory
# added to import search paths. An absent/empty suite must not produce a pass.
TEST_RUNNER = """import pathlib, sys, unittest
root = pathlib.Path(sys.argv[1])
target = root / 'tests' / sys.argv[2]
if not target.is_file() or target.is_symlink():
    raise SystemExit('required test file is missing or a symlink')
sys.path[:0] = [str(root), str(root / 'tests')]
suite = unittest.defaultTestLoader.discover(str(root / 'tests'), pattern=target.name)
if suite.countTestCases() == 0:
    raise SystemExit('required test suite contains no checks')
result = unittest.TextTestRunner(verbosity=2).run(suite)
if result.skipped or result.expectedFailures:
    print('required suite did not execute every case: '
          + str(len(result.skipped)) + ' skipped; '
          + str(len(result.expectedFailures)) + ' expected failures', file=sys.stderr)
    raise SystemExit(1)
raise SystemExit(0 if result.wasSuccessful() else 1)
"""


@dataclass(frozen=True)
class Check:
    name: str
    command: tuple[str, ...]
    dependencies: tuple[str, ...] = ()
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    environment: tuple[tuple[str, str], ...] = ()
    timeout_seconds: float = 600


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def no_symlink_components(path: Path) -> Path:
    path = path.absolute()
    if ".." in path.parts:
        raise ValueError("parent traversal is not admitted")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        if current.is_symlink():
            raise ValueError("symlink path component is not admitted")
    return path


def new_output_directory(root: Path, requested: Path | None) -> Path:
    if requested is None:
        output = Path(tempfile.mkdtemp(prefix="digitalequity-verify-"))
        if output.resolve().is_relative_to(root.resolve()):
            output.rmdir()
            raise ValueError("temporary evidence directory must be outside the source repository")
        return no_symlink_components(output)
    output = no_symlink_components(requested)
    if output.is_relative_to(root.resolve()):
        raise ValueError("evidence directory must be outside the source repository")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700, exist_ok=False)
    return output


def write_json(path: Path, value: object) -> None:
    no_symlink_components(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def source_identity(root: Path) -> dict:
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE, timeout=15)

    revision = git("rev-parse", "HEAD").decode().strip()
    tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    index = git("ls-files", "--stage", "-z")
    status_bytes = git("status", "--porcelain=v1", "-z", "--untracked-files=all")
    entries = []
    for raw in filter(None, index.split(b"\0")):
        metadata, raw_path = raw.split(b"\t", 1)
        mode, object_id, stage = metadata.decode().split()
        if stage != "0":
            raise ValueError("unmerged index entries cannot identify a verification candidate")
        entries.append((raw_path.decode("utf-8"), mode, object_id))
    untracked = [p.decode("utf-8") for p in git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0") if p]
    entries.extend((name, "untracked", "") for name in untracked)
    inventory = []
    for name, mode, object_id in sorted(entries):
        path = root / name
        no_symlink_components(path.parent)
        if mode == "160000":
            # These profiles do not execute submodule source. Preserve its exact
            # index identity without reading or initializing the submodule.
            value = {"path": name, "kind": "gitlink", "object": object_id}
        elif path.is_symlink():
            value = {"path": name, "kind": "symlink", "sha256": hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()}
        elif not path.exists():
            value = {"path": name, "kind": "missing"}
        elif stat.S_ISREG(path.stat().st_mode):
            value = {"path": name, "kind": "file", "mode": stat.S_IMODE(path.stat().st_mode), "sha256": digest(path)}
        else:
            raise ValueError("source inventory contains an unsupported file type")
        inventory.append(value)
    encoded = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    return {
        "revision": revision, "head_tree": tree, "dirty": bool(status_bytes),
        "index_sha256": hashlib.sha256(index).hexdigest(),
        "working_files_sha256": hashlib.sha256(encoded).hexdigest(),
        "status_sha256": hashlib.sha256(status_bytes).hexdigest(),
        "inventoried_paths": len(inventory), "untracked_paths": len(untracked),
        "scope": "tracked and nonignored untracked files; symlink bytes and gitlink identities; ignored research data and runtime excluded",
    }


def selected_profiles(names: list[str]) -> tuple[str, ...]:
    if not names or any(name not in (*PROFILES, "all") for name in names):
        raise ValueError("select one or more known profiles")
    chosen = set(PROFILES) if "all" in names else set(names)
    return tuple(name for name in PROFILES if name in chosen)


def plan(root: Path, output: Path, profiles: tuple[str, ...]) -> list[Check]:
    python = (sys.executable, "-I", "-B")
    checks: list[Check] = []

    def test(profile: str, filename: str, dependencies: tuple[str, ...] = ()) -> Check:
        return Check(f"{profile}/{Path(filename).stem}", (*python, "-c", TEST_RUNNER, str(root), filename),
                     dependencies, (f"tests/{filename}",))

    def locked_python(profile: str, requirements: str) -> Check:
        code = """import importlib.metadata, pathlib, re, sys
if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit('Python 3.15.1 is required')
count = 0
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    match = re.match(r'^([A-Za-z0-9_.-]+)==([^ \\\\]+)', line)
    if match:
        count += 1
        if importlib.metadata.version(match[1]) != match[2]:
            raise SystemExit('installed dependency differs from the declared lock: ' + match[1])
if not count:
    raise SystemExit('required dependency declaration is empty')
"""
        return Check(f"{profile}/python-dependencies", (*python, "-c", code, str(root / requirements)), inputs=(requirements,))

    if "contracts" in profiles:
        try:
            pin = tomllib.loads((root / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        except (OSError, ValueError, KeyError):
            pin = "unavailable"
        if not isinstance(pin, str):
            pin = "unavailable"
        rust_env = (("RUSTUP_TOOLCHAIN", pin), ("RUSTUP_AUTO_INSTALL", "0"), ("CARGO_NET_OFFLINE", "true"),
                    ("CARGO_BUILD_JOBS", "2"), ("CARGO_INCREMENTAL", "0"),
                    ("CARGO_PROFILE_DEV_DEBUG", "0"), ("CARGO_PROFILE_TEST_DEBUG", "0"))
        code = r"""import re, subprocess, sys
assert re.fullmatch(r'\d+\.\d+\.\d+', sys.argv[1]), 'Rust toolchain must be an exact version'
rustc = subprocess.check_output(['rustc', '--version'], text=True).strip()
cargo = subprocess.check_output(['cargo', '--version'], text=True).strip()
print(rustc)
print(cargo)
assert rustc.split()[1] == sys.argv[1], 'installed Rust differs from rust-toolchain.toml'
"""
        checks += [Check("contracts/rust-toolchain", (*python, "-c", code, pin), inputs=("rust-toolchain.toml",), environment=rust_env),
                   locked_python("contracts", "requirements-contracts.txt")]
        for name, args in (
            ("rust-format", ("fmt", "--all", "--", "--check")),
            ("rust-tests", ("test", "--locked", "--offline", "--lib")),
            ("rust-publication", ("test", "--locked", "--offline", "--bin", "dhe", "publication_tests")),
            ("rust-logging", ("test", "--locked", "--offline", "--test", "cli_logging")),
            ("rust-clippy", ("clippy", "--locked", "--offline", "--all-targets", "--", "-D", "warnings")),
            ("rust-build", ("build", "--locked", "--offline")),
        ):
            checks.append(Check(f"contracts/{name}", ("cargo", *args), ("contracts/rust-toolchain",),
                                ("Cargo.toml", "Cargo.lock"), environment=rust_env))
        checks += [test("contracts", name, ("contracts/python-dependencies",)) for name in CONTRACT_TESTS]
        for name, script, extra, outputs in (
            ("rust-parity", "tools/check_rust_contracts.py", (), ()),
            ("indoor-parity", "tools/check_indoor_contracts.py", ("--output", str(output / "qualified-indoor-contracts.json")), ("qualified-indoor-contracts.json",)),
            ("outcomes-parity", "tools/check_outcomes_contracts.py", ("--output", str(output / "qualified-outcomes-contracts.json")), ("qualified-outcomes-contracts.json",)),
            ("medallion-cli", "tools/check_medallion.py", ("--output", str(output / "qualified-medallion-cli.json")), ("qualified-medallion-cli.json",)),
            ("python-medallion-cli", "tests/qualify_python_medallion.py", ("--receipt", str(output / "qualified-python-medallion-cli.json")), ("qualified-python-medallion-cli.json",)),
        ):
            checks.append(Check(f"contracts/{name}", (*python, str(root / script), *extra),
                                ("contracts/rust-build", "contracts/python-dependencies"), (script,), outputs,
                                (("DHE_BINARY", str(root / "target/debug/dhe")),)))
    if "estimator" in profiles:
        checks += [locked_python("estimator", "requirements-outcomes.txt"),
                   Check("estimator/numerical-qualification", (*python, str(root / "tests/qualify_outcomes_estimator.py"),
                         "--receipt", str(output / "qualified-outcomes-estimator.json")), ("estimator/python-dependencies",),
                         ("tests/qualify_outcomes_estimator.py",), ("qualified-outcomes-estimator.json",),
                         (("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1"), ("PYTHONDONTWRITEBYTECODE", "1")))]
        checks.append(test("estimator", "test_track20_exact_allocation.py", ("estimator/python-dependencies",)))
        checks.append(test("estimator", "test_epistemic_publication.py", ("estimator/python-dependencies",)))
        checks.append(test("estimator", "test_track20_manski.py", ("estimator/python-dependencies",)))
        checks.append(test("estimator", "test_track20_mars_prediction.py", ("estimator/python-dependencies",)))
        checks.append(test("estimator", "test_track20_manifests.py", ("estimator/python-dependencies",)))
        checks.append(test("estimator", "test_track20_kairos_stateful.py", ("estimator/python-dependencies",)))
        checks.append(Check(
            "estimator/spatial-reference",
            (*python, str(root / "tests/verify_track23_spatial_reference.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_track23_spatial_reference.py", "frontier/spatial_equity_decomposition.py"),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
        checks.append(Check(
            "estimator/spatial-posterior",
            (*python, str(root / "tests/test_track23_spatial_posterior.py")),
            ("estimator/python-dependencies",),
            ("tests/test_track23_spatial_posterior.py", "frontier/spatial_posterior.py",
             "frontier/spatial_equity_decomposition.py"),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
        checks.append(Check(
            "estimator/study04-fits",
            (*python, str(root / "tests/verify_study04_fits.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_study04_fits.py",
             "frontier/grouped_hinges.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
        checks.append(Check(
            "estimator/study04-holdouts",
            (*python, str(root / "tests/verify_study04_holdouts.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_study04_holdouts.py",
             "frontier/outer_holdouts.py",
             "frontier/grouped_hinges.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
        checks.append(Check(
            "estimator/shutdown-dose",
            (*python, str(root / "tests/test_track23_shutdown_dose.py")),
            ("estimator/python-dependencies",),
            ("tests/test_track23_shutdown_dose.py",
             "frontier/shutdown_dose.py",
             "tools/outcomes_estimator.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1"), ("POLARS_MAX_THREADS", "1")),
        ))
    if "continuation" in profiles:
        checks.append(locked_python("continuation", "requirements-description.txt"))
        checks += [test("continuation", name, ("continuation/python-dependencies",) if name in
                        ("test_seifa_sa2.py", "test_ed_activity.py", "test_health_descriptive.py", "test_regional_equity.py", "test_seifa_reconciliation.py",
                         "test_national_geography.py", "test_phidu_atlas.py", "test_rogs_gp.py", "test_gp_billing.py",
                         "test_abs_telehealth.py", "test_workforce_verification.py", "test_pph_feasibility.py") else ()) for name in CONTINUATION_TESTS]
    if "automation" in profiles:
        checks += [Check("automation/source-contract", (*python, str(root / "tools/check_maintenance_contract.py"),
                         "--output", str(output / "maintenance-source-contract.json")),
                         inputs=("tools/check_maintenance_contract.py",), outputs=("maintenance-source-contract.json",)),
                   test("automation", "test_maintenance_contract.py"),
                   test("automation", "test_operational_acceptance.py"),
                   test("automation", "test_native_suite.py"),
                   test("automation", "test_native_evidence.py"),
                   test("automation", "test_coverage_reconciliation.py"),
                   test("automation", "test_verification_harness.py")]
    return checks


def validate_plan(checks: list[Check]) -> None:
    if not checks:
        raise ValueError("an empty verification plan cannot pass")
    seen: set[str] = set()
    for check in checks:
        if not check.name or check.name in seen or not check.command or not all(isinstance(item, str) and item for item in check.command):
            raise ValueError("checks require unique names and a nonempty explicit command")
        if check.timeout_seconds <= 0 or any(name not in seen for name in check.dependencies):
            raise ValueError("invalid timeout or missing/forward check dependency")
        seen.add(check.name)


def run_command(check: Check, root: Path, log: Path) -> dict:
    """Retain a bounded diagnostic prefix while draining output and enforcing time."""
    started = time.monotonic()
    written = total = 0
    reason = None
    with log.open("xb") as target:
        try:
            process = subprocess.Popen(check.command, cwd=root, env={**os.environ, **dict(check.environment)},
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as exc:
            message = f"command could not start: {type(exc).__name__}\n".encode()
            target.write(message)
            return {"exit_code": 127, "duration_seconds": time.monotonic() - started,
                    "reason": message.decode().strip(), "log_truncated": False}
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map() or process.poll() is None:
                if reason is None and time.monotonic() - started > check.timeout_seconds:
                    reason = "command exceeded its time limit"
                    os.killpg(process.pid, signal.SIGKILL)
                for key, _ in selector.select(timeout=0.1):
                    block = os.read(key.fileobj.fileno(), 65536)
                    if not block:
                        selector.unregister(key.fileobj)
                        continue
                    total += len(block)
                    remaining = MAX_LOG_BYTES - written
                    if remaining > 0:
                        target.write(block[:remaining])
                        written += min(len(block), remaining)
            process.stdout.close()
            code = process.wait()
    return {"exit_code": code, "duration_seconds": time.monotonic() - started,
            "reason": reason, "log_truncated": total > MAX_LOG_BYTES}


def run_checks(root: Path, output: Path, checks: list[Check], runner=run_command) -> tuple[list[dict], list[dict], list[str]]:
    validate_plan(checks)
    records, commands, artifacts = [], [], []
    results = {}
    for index, check in enumerate(checks):
        record = {"name": check.name, "result": "fail"}
        command = {"name": check.name, "command": list(check.command), "environment": dict(check.environment),
                   "exit_code": None, "dependencies": list(check.dependencies), "timeout_seconds": check.timeout_seconds}
        failed_dependencies = [name for name in check.dependencies if results[name] != "pass"]
        if failed_dependencies:
            record.update(result="skip", reason="required checks did not pass: " + ", ".join(failed_dependencies))
        else:
            try:
                for relative in check.inputs:
                    path = no_symlink_components(root / relative)
                    if not path.is_relative_to(root) or not path.is_file():
                        raise ValueError("required source file is missing")
                for relative in check.outputs:
                    path = no_symlink_components(output / relative)
                    if not path.is_relative_to(output) or path.exists():
                        raise ValueError("required evidence destination is not fresh")
                filename = f"{index:02d}-" + re.sub(r"[^A-Za-z0-9_.-]", "-", check.name) + ".log"
                result = runner(check, root, output / filename)
                command.update(result)
                record.update(result="pass" if result["exit_code"] == 0 else "fail",
                              duration_seconds=result["duration_seconds"], evidence=filename)
                if result.get("reason"):
                    record["reason"] = result["reason"]
                if not no_symlink_components(output / filename).is_file():
                    raise ValueError("required command log is missing")
                artifacts.append(filename)
                for relative in check.outputs:
                    path = no_symlink_components(output / relative)
                    if not path.is_file():
                        raise ValueError("required check evidence is missing")
                    artifacts.append(relative)
            except (OSError, ValueError) as exc:
                record.update(result="fail", reason=str(exc))
        results[check.name] = record["result"]
        records.append(record)
        commands.append(command)
        print(f"{record['result']}: {check.name}", flush=True)
    return records, commands, artifacts


def verify(root: Path, output: Path, profiles: tuple[str, ...]) -> dict:
    started = datetime.now(UTC).isoformat()
    before = after = None
    records, commands, artifacts = [], [], []
    try:
        before = source_identity(root)
        records.append({"name": "source/identity", "result": "pass", "evidence": "manifest.json"})
        checks = plan(root, output, profiles)
        results, commands, artifacts = run_checks(root, output, checks)
        records.extend(results)
        after = source_identity(root)
        records.append({"name": "source/unchanged", "result": "pass" if before == after else "fail",
                        "reason": "source identity is unchanged" if before == after else "source changed during verification"})
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        records.append({"name": "harness/prerequisite", "result": "fail", "reason": str(exc)})
    outcome = "fail" if any(row["result"] == "fail" for row in records) else "partial" if any(row["result"] == "skip" for row in records) else "pass"
    manifest = {"schema_version": 1, "repository": REPOSITORY, "profiles": list(profiles),
                "source_before": before, "source_after": after, "commands": commands,
                "log_limit_bytes": MAX_LOG_BYTES, "native_runtime_qualified": False,
                "scientific_acceptance": False, "dependency_provisioning": "external prerequisite",
                "runtime": {"python": sys.version, "implementation": platform.python_implementation(),
                            "system": platform.system(), "machine": platform.machine()},
                "retry_policy": "no automatic retries; each new run uses a new evidence directory",
                "fixture_seeds": "No shared seed imposed; existing fixture and qualifier seeds are retained in their source and receipts."}
    write_json(output / "manifest.json", manifest)
    artifacts.append("manifest.json")
    receipt = {"schema_version": 1, "repository": REPOSITORY,
               "revision": before["revision"] if before else "unavailable", "generated_at": started,
               "result": outcome, "checks": records,
               "artifacts": [{"path": name, "sha256": digest(output / name)} for name in dict.fromkeys(artifacts)]}
    write_json(output / "verification-receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", nargs="+", choices=(*PROFILES, "all"), default=["all"])
    parser.add_argument("--output-dir", type=Path, help="new evidence directory outside the source checkout")
    args = parser.parse_args()
    try:
        output = new_output_directory(ROOT, args.output_dir)
        receipt = verify(ROOT, output, selected_profiles(args.profile))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"result": receipt["result"], "receipt": str(output / "verification-receipt.json")}))
    return 0 if receipt["result"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
