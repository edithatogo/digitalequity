#!/usr/bin/env python3
"""Qualify equivalent JSON integer spellings through native estimate and report.

Use an already admitted synthetic estimate job and a local report job as inputs.
The three frozen design byte sequences remain distinct: only their typed numeric
meaning and analytical/report values must agree. No source data are rewritten.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
UNSIGNED_FIELDS = (
    "minimum_pre_periods", "minimum_post_periods", "minimum_clusters",
    "minimum_treated_clusters", "minimum_control_clusters", "anticipation",
    "bootstrap_iterations", "seed",
)


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reference(path):
    return {"path": str(Path(path).resolve()), "sha256": sha(path)}


def encode_design(design, spelling):
    value = copy.deepcopy(design)
    fields = list(UNSIGNED_FIELDS) + ["shift_periods"]
    for field in UNSIGNED_FIELDS:
        assert type(value[field]) is int and 0 <= value[field] <= 2 ** 53 - 1
        if spelling == "decimal":
            value[field] = float(value[field])
    for sensitivity in value["sensitivities"]:
        if "shift_periods" in sensitivity:
            assert type(sensitivity["shift_periods"]) is int
            if spelling == "decimal":
                sensitivity["shift_periods"] = float(sensitivity["shift_periods"])
    encoded = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if spelling == "exponent":
        pattern = r'("(?:' + "|".join(fields) + r')"\s*:\s*)(-?\d+)(?=\s*[,}])'
        encoded, changes = re.subn(pattern, lambda match: match[1] + match[2] + "e0", encoded)
        assert changes >= len(UNSIGNED_FIELDS)
    return encoded


def canonical_effects(output):
    rows = read(output / "bundle.json")["tables"]["event_study_estimate"]["rows"]
    return [{key: value for key, value in row.items()
             if key not in {"run_id", "design_manifest_sha256"}} for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--baseline-job", type=Path, required=True)
    parser.add_argument("--report-job", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    for name in ["binary", "runtime", "baseline_job", "report_job", "work"]:
        setattr(args, name, getattr(args, name).resolve())
    args.work.mkdir(parents=True, exist_ok=False)
    jobs = args.work / "jobs"
    jobs.mkdir()
    outputs = args.work / "outputs"
    outputs.mkdir()
    baseline = read(args.baseline_job)
    report_template = read(args.report_job)
    assert baseline["operation"] == "outcomes-estimate"
    assert report_template["operation"] == "outcomes-report"
    design = read(baseline["parameters"]["design"]["path"])
    assert design["source_kind"] == "synthetic"
    cases, accepted = [], {}

    def invoke(name, command, accept=True):
        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=300)
        (jobs / (name + ".stdout")).write_text(result.stdout)
        (jobs / (name + ".stderr")).write_text(result.stderr)
        cases.append({"name": name, "command": command, "expected_accept": accept,
                      "returncode": result.returncode, "seconds": time.monotonic() - started})
        save(args.work / "commands.json", cases)
        assert (result.returncode == 0) == accept, (name, result.stdout, result.stderr)

    def estimate(name, encoded, accept=True):
        design_path = jobs / (name + "-design.json")
        design_path.write_text(encoded)
        definition = json.loads(encoded)
        job = copy.deepcopy(baseline)
        job["parameters"]["design"] = reference(design_path)
        job["parameters"]["outcomes_contracts"]["designs"] = [{
            "design_id": definition["design_id"],
            "design_manifest_sha256": sha(design_path), "definition": definition,
        }]
        job_path = jobs / (name + "-estimate.json")
        save(job_path, job)
        output = outputs / (name + "-estimate")
        command = [str(args.binary), "--runtime", str(args.runtime), "--offline", "outcomes",
                   "estimate", "--manifest", str(job_path), "--design", str(design_path),
                   "--output", str(output)]
        invoke(name + "-estimate", command, accept)
        if not accept:
            assert not (output / "manifest.json").exists()
            return None
        assert (output / "design.json").read_bytes() == design_path.read_bytes()
        assert read(output / "outcomes-eligibility.json")["design_manifest_sha256"] == sha(design_path)
        assert read(output / "outcomes-eligibility.json")["reasons"] == []
        invoke(name + "-estimate-verify", [str(args.binary), "--runtime", str(args.runtime),
               "--offline", "manifest", "verify", "--input", str(output / "manifest.json")])
        return output

    def report(name, analysis):
        job = copy.deepcopy(report_template)
        job["parameters"]["analysis"] = reference(analysis / "bundle.json")
        job["dependencies"] = [job["parameters"]["analysis"]]
        path = jobs / (name + "-report.json")
        save(path, job)
        output = outputs / (name + "-report")
        invoke(name + "-report", [str(args.binary), "--runtime", str(args.runtime), "--offline",
               "outcomes", "report", "--manifest", str(path), "--output", str(output)])
        invoke(name + "-report-verify", [str(args.binary), "--runtime", str(args.runtime),
               "--offline", "manifest", "verify", "--input", str(output / "manifest.json")])
        summary = read(output / "report/summary.json")
        assert summary["assessment_status"] == "identified_under_assumptions"
        assert summary["empirical_causal_claim"] is False
        assert summary["design_manifest_sha256"] == sha(analysis / "design.json")
        return output

    for spelling in ["integer", "decimal", "exponent"]:
        analysis = estimate(spelling, encode_design(design, spelling))
        accepted[spelling] = {"analysis": analysis, "report": report(spelling, analysis)}
    original = accepted["integer"]
    identities = set()
    for spelling, result in accepted.items():
        identities.add(sha(result["analysis"] / "design.json"))
        assert (result["analysis"] / "estimator-result.json").read_bytes() == (
            original["analysis"] / "estimator-result.json").read_bytes()
        assert canonical_effects(result["analysis"]) == canonical_effects(original["analysis"])
        for name in ["outcomes.csv", "estimates.csv"]:
            assert (result["report"] / "report" / name).read_bytes() == (
                original["report"] / "report" / name).read_bytes()
        assert read(result["analysis"] / "outcomes-diagnostics.json")["sensitivities"] == read(
            original["analysis"] / "outcomes-diagnostics.json")["sensitivities"]
    assert len(identities) == 3, "Equivalent values must retain distinct frozen byte identities"

    for name, field, invalid in [
        ("fractional", "minimum_pre_periods", 3.5),
        ("negative", "minimum_clusters", -1),
        ("boolean", "bootstrap_iterations", True),
        ("overflow", "seed", float(2 ** 64)),
    ]:
        malformed = copy.deepcopy(design)
        malformed[field] = invalid
        estimate(name, json.dumps(malformed, indent=2) + "\n", accept=False)

    receipt = {
        "schema_version": "outcomes-design-numeric-parity-1", "status": "passed",
        "binary": reference(args.binary), "runtime": reference(args.runtime),
        "test": reference(__file__), "baseline_job": reference(args.baseline_job),
        "report_template": reference(args.report_job), "cases": cases,
        "accepted_design_spellings": list(accepted), "distinct_design_hashes": sorted(identities),
        "original_design_bytes_preserved": True, "native_estimator_result_bytes_identical": True,
        "canonical_effects_identical_except_recorded_run_and_design_hash": True,
        "public_format_csv_bytes_identical": True, "sensitivity_results_identical": True,
        "negative_design_cases": 4, "scope": "Synthetic computation and provenance only; no empirical claim.",
    }
    save(args.work / "qualification.json", receipt)
    print(json.dumps({"status": "passed", "commands": len(cases),
                      "receipt": str(args.work / "qualification.json")}))


if __name__ == "__main__":
    main()
