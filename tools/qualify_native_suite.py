#!/usr/bin/env python3
"""Run an explicit synthetic native profile against an already pinned runtime.

This driver installs nothing and acquires no research sources. Successful
software qualification does not confer scientific or publication acceptance.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("routing", "connectivity", "care", "corridor", "disaster", "indoor", "outcomes")
MPMATH_AUDIT_VERSION = "1.3.0"
DRIVER_RUNNER = """import pathlib, runpy, sys
script = pathlib.Path(sys.argv[1]).resolve()
sys.argv = sys.argv[1:]
sys.path[:0] = [str(script.parent.parent), str(script.parent), str(script.parent.parent / 'tests'), str(script.parent.parent / 'tools')]
runpy.run_path(str(script), run_name='__main__')
"""


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def outside_git(path):
    path = Path(path).resolve()
    if any((ancestor / ".git").exists() for ancestor in (path, *path.parents)):
        raise ValueError("Native evidence must remain outside Git working trees")
    return path


@dataclass(frozen=True)
class Step:
    name: str
    script: str
    arguments: tuple[str, ...]
    receipt: Path
    expected_status: str = "passed"
    evidence_class: str = "native_execution"


def plan(profile, output, binary, runtime, commit, binary_sha):
    """Explicit native paths; reports consume their own actual producers."""
    if profile not in PROFILES:
        raise ValueError("Unknown native profile")
    output = Path(output)
    common = ("--binary", str(binary), "--runtime", str(runtime))
    steps = []

    def add(name, script, flag="--output", extra=(), receipt="qualification.json",
            status="passed", evidence_class="native_execution", native=True):
        directory = output / name
        arguments = (*common, flag, str(directory), *map(str, extra)) if native else tuple(map(str, extra))
        steps.append(Step(name, script, arguments, directory / receipt, status, evidence_class))
        return directory

    if profile == "routing":
        add("routing", "tests/test_native_routing.py", "--work-dir", receipt="acceptance-summary.json")
        return steps
    if profile == "connectivity":
        # These are separate qualifications. The original medallion driver
        # creates its own native comparison/report chain; no importer handoff
        # or shared lineage is invented between these test suites.
        add("connectivity-import", "tests/qualify_connectivity_import.py")
        add("connectivity-compare", "tests/qualify_connectivity_compare.py", "--work-dir")
        add("connectivity-medallion", "tests/native_medallion.py")
        return steps
    if profile == "care":
        add("care-import", "tests/qualify_care_import.py")
        add("care-origins", "tests/qualify_care_origins.py")
        analysis = add("care-access", "tests/qualify_care_access.py", "--work-dir")
        report = add("care-report", "tests/qualify_care_report.py", extra=(
            "--computed-only", "--computed-oracle", "--existing-binary",
            "--analysis-bundle", analysis / "known-120-drive30/bundle.json",
            "--analysis-bundle", analysis / "known-120-drive60/bundle.json"))
        terminal = report / "computed-local-report/manifest.json"
    elif profile == "corridor":
        add("corridor-import", "tests/qualify_corridor_import.py")
        analysis = add("corridor-analysis", "tests/qualify_corridor_analysis.py", extra=("--existing-binary",))
        report = add("corridor-report", "tests/qualify_corridor_report.py", "--work-dir", extra=(
            "--handoff", analysis / "report-producer-handoff.json", "--existing-binary", "--expected-commit", commit))
        terminal = report / "computed-corridor-report/manifest.json"
    elif profile == "disaster":
        add("hazard-import", "tests/qualify_hazard_import.py")
        analysis = add("disaster-analysis", "tests/qualify_disaster_analysis.py", extra=("--existing-binary",))
        report = add("disaster-report", "tests/qualify_disaster_report.py", "--work-dir", extra=(
            "--handoff", analysis / "report-producer-handoff.json", "--existing-binary", "--expected-commit", commit))
        terminal = report / "computed-disaster-report/manifest.json"
    elif profile == "indoor":
        add("indoor-import", "tools/qualify_indoor_import.py", "--work-dir", extra=("--expected-commit", commit))
        analysis = add("indoor-analysis", "tools/qualify_indoor_analysis.py", "--work-dir",
                       extra=("--identity-label", "synthetic_native_suite", "--public-template",
                              ROOT / "fixtures/indoor/native-qualification-job.json"), receipt="receipt.json")
        preparation = output / "indoor-report-preparation"
        add("indoor-report-preparation", "tools/prepare_indoor_report_qualification.py", native=False,
            extra=("--synthetic-only", "--output", preparation,
                   "--synthetic-producer", analysis / "outputs/synthetic",
                   "--incomplete-producer", analysis / "outputs/incomplete-source-domain",
                   "--nodata-producer", analysis / "outputs/nodata-context"),
            receipt="handoff.json", status="ready_for_native_p4_qualification", evidence_class="fixture_preparation_only")
        report = add("indoor-report", "tools/qualify_indoor_report.py", extra=(
            "--execute", "--repo", ROOT, "--expected-binary-sha256", binary_sha,
            "--expected-commit", commit, "--handoff", preparation / "handoff.json"))
        terminal = report / "report-synthetic/manifest.json"
    else:
        add("outcomes-import", "tests/qualify_outcomes_import.py", "--work")
        analysis = add("outcomes-analysis", "tests/qualify_outcomes_analysis.py", "--work")
        report = add("outcomes-report", "tests/qualify_outcomes_report.py", "--work",
                     extra=("--analysis-work", analysis))
        terminal = report / "outputs/synthetic-baseline/manifest.json"
    add("medallion", "tests/qualify_medallion_producers.py", extra=(
        "--family", profile, "--manifest", terminal, "--source-root", output))
    return steps


def verify_step(step, returncode):
    if returncode != 0:
        raise RuntimeError(f"{step.name}: driver exited {returncode}")
    receipt = json.loads(step.receipt.read_text())
    if receipt.get("status") != step.expected_status:
        raise RuntimeError(f"{step.name}: required receipt did not report {step.expected_status}")
    return receipt


def require_profile_prerequisites(profile):
    if profile != "connectivity":
        return {}
    try:
        import mpmath
    except ImportError as error:
        raise ValueError("Connectivity qualification requires the existing mpmath audit oracle; install requirements-native-audit.txt") from error
    if mpmath.__version__ != MPMATH_AUDIT_VERSION:
        raise ValueError("Connectivity qualification requires mpmath " + MPMATH_AUDIT_VERSION + "; install requirements-native-audit.txt")
    return {"mpmath": mpmath.__version__}


def execute(args):
    if sys.version_info[:3] != (3, 15, 1):
        raise ValueError("Native qualification requires CPython 3.15.1")
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("Native execution remains qualified only on Linux x86_64")
    prerequisites = require_profile_prerequisites(args.profile)
    output = outside_git(args.output)
    output.mkdir(parents=True, exist_ok=False)
    evidence = outside_git(args.evidence_copy_dir) if args.evidence_copy_dir else None
    if evidence:
        evidence.mkdir(parents=True, exist_ok=False)
    binary, runtime = args.binary.resolve(strict=True), args.runtime.resolve(strict=True)
    identity = {"binary": {"path": str(binary), "sha256": sha(binary)},
                "runtime": {"path": str(runtime), "sha256": sha(runtime)}}
    result = {"schema_version": "native-suite-1.0.0", "status": "running", "profile": args.profile,
              "started_at": datetime.now(timezone.utc).isoformat(), "python": sys.version,
              "driver_prerequisites": prerequisites,
              "orchestrator_sha256": sha(__file__),
              "expected_compiled_commit": args.expected_commit, "steps": [], **identity,
              "scientific_admission_granted": False, "publication_authorised": False,
              "source_acquisition": False, "scope": "Synthetic native software qualification on the observed Linux x86_64 runtime only"}
    save(output / "qualification.json", result)
    try:
        for step in plan(args.profile, output, binary, runtime, args.expected_commit, identity["binary"]["sha256"]):
            script = ROOT / step.script
            command = [sys.executable, "-I", "-B", "-c", DRIVER_RUNNER, str(script), *step.arguments]
            log = output / (step.name + ".execution.json")
            item = {"name": step.name, "evidence_class": step.evidence_class, "driver": step.script,
                    "driver_sha256": sha(script), "command": command, "status": "running"}
            save(log, item)
            result["steps"].append(item)
            save(output / "qualification.json", result)
            stdout, stderr = output / (step.name + ".stdout"), output / (step.name + ".stderr")
            with stdout.open("wb") as out, stderr.open("wb") as err:
                process = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err, timeout=args.timeout_seconds)
            item.update(returncode=process.returncode, stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
            if step.receipt.is_file():
                item["receipt"] = {"path": str(step.receipt), "sha256": sha(step.receipt)}
                if evidence:
                    shutil.copyfile(step.receipt, evidence / (step.name + ".receipt.json"))
            # Some existing drivers deliberately keep failures under a distinct
            # filename. Preserve those records without accepting them as passes.
            failures = sorted(step.receipt.parent.glob("*failure*.json"))
            if failures:
                item["failure_receipts"] = [{"path": str(path), "sha256": sha(path)} for path in failures]
                if evidence:
                    for path in failures:
                        shutil.copyfile(path, evidence / (step.name + "." + path.name))
            try:
                verify_step(step, process.returncode)
                item["status"] = "passed"
            finally:
                save(log, item)
                if evidence:
                    shutil.copyfile(log, evidence / log.name)
            print(json.dumps({"profile": args.profile, "step": step.name, "status": item["status"]}), flush=True)
        if sha(binary) != identity["binary"]["sha256"] or sha(runtime) != identity["runtime"]["sha256"]:
            raise RuntimeError("Frozen binary or runtime changed during qualification")
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", error=repr(error))
        if result["steps"] and result["steps"][-1]["status"] == "running":
            failed = result["steps"][-1]
            failed.update(status="failed", error=repr(error))
            log = output / (failed["name"] + ".execution.json")
            save(log, failed)
            if evidence:
                shutil.copyfile(log, evidence / log.name)
        raise
    finally:
        result["completed_at"] = datetime.now(timezone.utc).isoformat()
        save(output / "qualification.json", result)
        if evidence:
            shutil.copyfile(output / "qualification.json", evidence / "qualification.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--evidence-copy-dir", type=Path)
    parser.add_argument("--timeout-seconds", type=int, default=7200)
    result = execute(parser.parse_args())
    print(json.dumps({"status": result["status"], "profile": result["profile"], "steps": len(result["steps"])}))


if __name__ == "__main__":
    main()
