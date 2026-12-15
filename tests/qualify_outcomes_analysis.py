#!/usr/bin/env python3
"""Exercise the actual offline outcome CLI with frozen synthetic designs.

The point-effect oracle uses direct differences of original fixture trajectories,
independently of the estimator bridge. The production-shaped data are entirely
authored synthetic observations and establish no empirical effect or power.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import time

from outcomes_fixture import build_panel_job
from qualify_outcomes_import import read, reference, save, sha

ROOT = Path(__file__).resolve().parents[1]


def design_for(metadata):
    """Freeze every choice before any estimated effect is inspected."""
    first = metadata["first_year"]
    return {
        "schema_version": "outcomes-design-0.1.0",
        "design_id": "synthetic-production-commissioning-20261215-v1",
        "qualification_kind": "production", "source_kind": "synthetic",
        "area_type": metadata["area_type"], "geography_version": metadata["geography_version"],
        "outcome_id": metadata["outcome_id"],
        "outcome_definition_version": metadata["outcome_definition_version"],
        "measure_type": metadata["measure_type"], "subgroup_id": metadata["subgroup_id"],
        "exposure_definition_version": metadata["exposure_definition_version"],
        "network_scope_id": metadata["network_scope_id"],
        "event_time_unit": "years", "estimand_id": "commissioning_att_original_rate_units_v1",
        "effect_unit": "synthetic_events_per_100000_persons",
        "minimum_pre_periods": 3, "minimum_post_periods": 2,
        "minimum_clusters": 20, "minimum_treated_clusters": 5, "minimum_control_clusters": 5,
        "control_group": "nevertreated", "anticipation": 0,
        "treatment_alignment": "period_containing_verified_operation",
        "inference": "analytical", "bootstrap_iterations": 199, "seed": 20261215, "alpha": 0.05,
        "periods": [{"start": f"{first+t}-07-01T00:00:00Z", "end": f"{first+t+1}-07-01T00:00:00Z",
                     "label": f"FY{first+t}-{str(first+t+1)[-2:]}"} for t in range(metadata["periods"])],
        "units": [{"area_code": code, "cluster_id": "assignment-" + code, "weight": 1.0}
                  for code in metadata["area_codes"]],
        "assumptions": {
            "parallel_trends": "Authored common trend with distinct deterministic unit/time shocks; no empirical claim.",
            "selective_rollout": "Synthetic treatment assignment only; real rollout selection remains unadjusted.",
            "pandemic_and_billing": "Synthetic years and observations; real COVID and billing changes require review.",
            "migration_and_workforce": "Synthetic closed units; no empirical population or service stability asserted.",
            "affordability_and_fixed_broadband": "Infrastructure site exposure does not measure adoption or affordability.",
            "spillovers": "Authored distinct assignment clusters; real spatial dependence needs substantive review.",
            "indigenous_governance": "No real Indigenous communities or records; no community acceptance asserted.",
            "patient_residence": "Synthetic native area rates; real usual-residence outcomes differ from service location."
        },
        "sensitivities": [
            {"id": "earlier-placebo", "kind": "placebo_timing", "shift_periods": -1,
             "rationale": "Use only clean pre-actual-treatment outcomes; insufficient clean support remains unavailable."},
            {"id": "delayed-horizon", "kind": "outcome_lag", "shift_periods": 1,
             "rationale": "Retain actual treatment and baseline; examine delayed event horizons."},
            {"id": "one-site", "kind": "exposure_threshold", "threshold": 1.0,
             "rationale": "One operational site; this is not a population coverage threshold."},
            {"id": "spillover-exclusion", "kind": "spillover_exclusion", "excluded_area_codes": metadata["area_codes"][-2:],
             "rationale": "Predeclared synthetic boundary exclusion, with reduced comparison support disclosed."},
            {"id": "alternative-geography", "kind": "geography", "rationale": "No independently qualified alternative native panel supplied."},
            {"id": "stable-regime", "kind": "measurement_regime", "required_coverage_regime": "carrier_legacy",
             "rationale": "Retain one explicitly authored legacy measurement regime."},
            {"id": "standardised-outcome", "kind": "standardisation",
             "alternative_outcome_id": "synthetic_standardised_rate", "alternative_definition_version": "synthetic-standard-v1",
             "alternative_measure_type": "direct_standardised_rate", "rationale": "No compatible standardised series supplied; do not reconstruct."}
        ]
    }


def make_estimate_job(directory, name, design, panel, contracts):
    design_path = directory / (name + "-design.json")
    save(design_path, design)
    block = copy.deepcopy(contracts)
    block["designs"] = [{"design_id": design["design_id"], "design_manifest_sha256": sha(design_path), "definition": design}]
    return {"operation": "outcomes-estimate", "assets": [], "dependencies": [reference(panel / "bundle.json")],
            "parameters": {"design": reference(design_path), "panel": reference(panel / "bundle.json"), "outcomes_contracts": block}}


def trajectory(unit, time_index):
    """Independent description of the declared synthetic data-generating rule."""
    untreated = 100 + unit + 10 * time_index
    untreated += 0.7 * math.sin((unit + 1) * (time_index + 1) * 0.37)
    untreated += 0.2 * math.cos((unit + 3) * (time_index + 2) * 0.19)
    effect = 0.0
    if unit < 10 and time_index >= 4:
        effect = (-5 if time_index == 4 else -8) - 0.1 * (unit % 10)
    elif 10 <= unit < 20 and time_index >= 5:
        effect = (-7 if time_index == 5 else -9) - 0.1 * (unit % 10)
    return untreated + effect


def oracle(native):
    cells = []
    expected_dynamic = {}
    for result in native["group_time"]:
        if result["estimate_status"] == "normalized_reference":
            assert result["standard_error"] is None and result["ci_low"] is None
            continue
        cohort, period = int(result["cohort"]), int(result["time"])
        treated = range(10) if cohort == 5 else range(10, 20)
        base, target = cohort - 2, period - 1
        td = [trajectory(i, target) - trajectory(i, base) for i in treated]
        cd = [trajectory(i, target) - trajectory(i, base) for i in range(20, 30)]
        expected = statistics.mean(td) - statistics.mean(cd)
        assert math.isclose(result["estimate"], expected, abs_tol=1e-9), (result, expected)
        assert result["n_units"] == result["n_clusters"] == 20 and result["n_cohorts"] == 1
        expected_dynamic.setdefault(int(result["event_time"]), []).append(expected)
        cells.append({"cohort": cohort, "time": period, "expected": expected, "actual": result["estimate"]})
    for result in native["dynamic"]:
        if result["estimate_status"] == "normalized_reference":
            continue
        expected = statistics.mean(expected_dynamic[int(result["event_time"])])
        assert math.isclose(result["estimate"], expected, abs_tol=1e-9), (result, expected)
        assert math.isclose(sum(x["weight"] for x in result["cohort_weights"]), 1, abs_tol=1e-12)
    return cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.binary = args.binary.resolve(); args.runtime = args.runtime.resolve(); args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=False)
    jobs = args.work / "jobs"; jobs.mkdir()
    outputs = args.work / "outputs"; outputs.mkdir()
    cases = []

    def run(name, job, accept=True, expected_status=None, design_override=None, offline=True):
        job_path = jobs / (name + ".json"); save(job_path, job)
        output = outputs / name
        operation = job["operation"].removeprefix("outcomes-")
        command = [str(args.binary), "--runtime", str(args.runtime)]
        if offline: command += ["--offline"]
        command += ["outcomes", operation, "--manifest", str(job_path), "--output", str(output)]
        if operation == "estimate": command += ["--design", str(design_override or job["parameters"]["design"]["path"])]
        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=300)
        (jobs / (name + ".stdout")).write_text(result.stdout)
        (jobs / (name + ".stderr")).write_text(result.stderr)
        assert (result.returncode == 0) == accept, (name, result.stdout, result.stderr)
        if accept:
            verify = subprocess.run([str(args.binary), "--runtime", str(args.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")],
                                    cwd=ROOT, text=True, capture_output=True, timeout=300)
            assert verify.returncode == 0, (name, verify.stderr)
            for artifact in read(output / "manifest.json")["outputs"]:
                path = output / artifact["path"]
                with path.open("rb") as stream:
                    assert stream.read(4) == b"PAR1"; stream.seek(-4, 2); assert stream.read() == b"PAR1"
                assert sha(path) == artifact["sha256"]
            if expected_status:
                eligible = read(output / "outcomes-eligibility.json")
                assert eligible["status"] == expected_status, (name, eligible)
                if expected_status == "not_estimable":
                    assert not read(output / "bundle.json")["tables"]["event_study_estimate"]["rows"]
                    assert not (output / "estimator-result.json").exists()
                    assert read(output / "outcomes-diagnostics.json")["no_empirical_claim"] is True
        else:
            assert not output.exists(), "Rejected job published an output"
        cases.append({"case": name, "status": "passed", "expected": "accept" if accept else "reject",
                      "scientific_status": expected_status, "command": command, "elapsed_seconds": time.monotonic() - started})
        print(name + ": passed", flush=True)
        return output

    metadata = build_panel_job(args.work / "synthetic-source")
    frozen = design_for(metadata)
    # Persist the prespecified design before any effect calculation.
    save(args.work / "prespecified-design.json", frozen)
    panel = run("production-panel", metadata["job"])
    contracts = metadata["job"]["parameters"]["outcomes_contracts"]
    baseline_job = make_estimate_job(jobs, "baseline", frozen, panel, contracts)
    baseline = run("baseline", baseline_job, expected_status="eligible_under_prespecified_assumptions")
    native = read(baseline / "estimator-result.json")
    cells = oracle(native)
    save(args.work / "independent-effect-oracle.json", {"cells": cells, "source_formula": metadata["source_formula"]})
    diagnostics = read(baseline / "outcomes-diagnostics.json")
    assert len(diagnostics["sensitivities"]) == 7
    placebo = next(s for s in diagnostics["sensitivities"] if s["specification"]["kind"] == "placebo_timing")
    assert placebo["status"] == "not_estimable" and placebo["result"] is None
    repeat = run("baseline-replay", baseline_job, expected_status="eligible_under_prespecified_assumptions")
    assert (baseline / "estimator-result.json").read_bytes() == (repeat / "estimator-result.json").read_bytes()

    for name, edit, expected in [
        ("insufficient-pre", lambda d: d.update(periods=d["periods"][2:]), "not_estimable"),
        ("insufficient-post", lambda d: d.update(periods=d["periods"][:6]), "not_estimable"),
        ("no-controls", lambda d: d.update(units=d["units"][:20]), "not_estimable"),
        ("too-few-clusters", lambda d: [u.update(cluster_id=f"cluster-{i//2}") for i, u in enumerate(d["units"])], "not_estimable"),
        ("arithmetic-not-production", lambda d: d.update(qualification_kind="synthetic_arithmetic"), "not_estimable"),
        ("not-yet-treated", lambda d: d.update(control_group="notyettreated"), "eligible_under_prespecified_assumptions"),
    ]:
        alternate = copy.deepcopy(frozen); alternate["design_id"] += "-" + name; edit(alternate)
        selected_codes = {unit["area_code"] for unit in alternate["units"]}
        for sensitivity in alternate["sensitivities"]:
            if "excluded_area_codes" in sensitivity:
                sensitivity["excluded_area_codes"] = [code for code in sensitivity["excluded_area_codes"] if code in selected_codes]
        job = make_estimate_job(jobs, name, alternate, panel, contracts)
        run(name, job, expected_status=expected)

    bootstrap_design = copy.deepcopy(frozen)
    bootstrap_design.update(design_id=frozen["design_id"] + "-multiplier", inference="multiplier_bootstrap")
    bootstrap_job = make_estimate_job(jobs, "bootstrap", bootstrap_design, panel, contracts)
    bootstrap = run("bootstrap", bootstrap_job, expected_status="eligible_under_prespecified_assumptions")
    bootstrap_native = read(bootstrap / "estimator-result.json")
    assert bootstrap_native["interval_type"] == "simultaneous_multiplier_bootstrap"
    oracle(bootstrap_native)
    bootstrap_replay = run("bootstrap-replay", bootstrap_job, expected_status="eligible_under_prespecified_assumptions")
    assert (bootstrap / "estimator-result.json").read_bytes() == (bootstrap_replay / "estimator-result.json").read_bytes()

    unknown = copy.deepcopy(metadata["job"]); unknown["assets"] = []
    unknown_panel = run("unknown-inventory-panel", unknown)
    unknown_job = make_estimate_job(jobs, "unknown-inventory", frozen, unknown_panel, contracts)
    run("unknown-inventory", unknown_job, expected_status="not_estimable")

    wrong = copy.deepcopy(baseline_job); wrong["parameters"]["design"]["sha256"] = "0" * 64
    run("wrong-design-hash", wrong, accept=False)
    different = jobs / "different-design.json"; save(different, {"not": "the frozen design"})
    run("wrong-design-cli", baseline_job, accept=False, design_override=different)
    mismatch = copy.deepcopy(baseline_job); mismatch["parameters"]["outcomes_contracts"]["designs"][0]["definition"]["estimand_id"] = "changed"
    run("registration-mismatch", mismatch, accept=False)
    run("offline-required", baseline_job, accept=False, offline=False)

    probe = subprocess.run([str(args.binary), "--offline", "offline-probe"], cwd=ROOT, capture_output=True, text=True)
    assert probe.returncode == 0, probe.stderr
    save(args.work / "qualification.json", {
        "schema_version": "outcomes-native-analysis-1", "status": "passed",
        "binary_sha256": sha(args.binary), "runtime_sha256": sha(args.runtime),
        "prespecified_design_sha256": sha(args.work / "prespecified-design.json"),
        "fixture_helper_sha256": sha(ROOT / "tests/outcomes_fixture.py"),
        "driver_sha256": sha(Path(__file__)), "cases": cases, "counts": {"passed": len(cases), "independent_group_time_values": len(cells)},
        "baseline": str(baseline), "panel": str(panel), "native_result_sha256": sha(baseline / "estimator-result.json"),
        "scope": "Authored synthetic production-shaped pipeline; no empirical effect or human scientific acceptance."
    })
    print(json.dumps({"status": "passed", "cases": len(cases), "receipt": str(args.work / "qualification.json")}))


if __name__ == "__main__":
    main()
