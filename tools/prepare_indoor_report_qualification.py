#!/usr/bin/env python3
"""Freeze P4 qualification jobs against actual completed P3 producers.

This only prepares jobs and independent expected results. It makes no native
pass claim. Synthetic answers are the authored rectangle arithmetic from the P3
qualification fixture; public counts are the unchanged complete cohort.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import shutil

from qualify_indoor_report import read, save, sha


def ref(path):
    return {"path": str(path), "sha256": sha(path)}


def selected(file, pointer, scenario, area, field, expected, tolerance=None):
    result = {"op": "json_equal" if tolerance is None else "json_number_near",
              "file": file, "pointer": pointer,
              "select": {"scenario_id": scenario, "area_code": area},
              "value_pointer": "/" + field, "expected": expected}
    if tolerance is not None:
        result["absolute_tolerance"] = tolerance
        result["relative_tolerance"] = 1e-8
    return result


def report_oracles(kind):
    file, pointer = "report/summary.json", "/area_results"
    rules = [{"op": "json_equal", "file": file,
              "pointer": "/calibrated_score_available", "expected": False},
             {"op": "csv_column_all_equal", "file": "report/area-results.csv",
              "column": "calibrated_score", "expected": ""},
             {"op": "json_equal", "file": file,
              "pointer": "/admitted_joint_indoor_samples", "expected": 0}]
    if kind == "public":
        for scenario in ["itu2109_traditional_0p7ghz_areal", "itu2109_traditional_0p7ghz_footprint_conditional"]:
            for area, count in [("30601113802", 419), ("30601113810", 487)]:
                rules.append(selected(file, pointer, scenario, area,
                                      "eligible_population_persons", count, 1e-8))
        rules.append({"op": "json_number_near", "file": file,
                      "pointer": "/context/0/terrain/0/native_grid_support/summary/valid_cells",
                      "expected": 39277})
    else:
        # These values come from the authored 100 m2 rectangles, not P3 results.
        for area, eligible, evaluated in [("disjoint", 100, 50), ("duplicate", 100, 50),
                                         ("overlap", 100, 40), ("empty", 40, 0),
                                         ("zero", 0, 0), ("fraction", 75, 20),
                                         ("boundary_a", 100, 10), ("boundary_b", 200, 40),
                                         ("partial", 100, 20)]:
            for field, value in [("eligible_population_persons", eligible),
                                 ("evaluated_population_persons", evaluated),
                                 ("unevaluated_population_persons", eligible-evaluated)]:
                rules.append(selected(file, pointer, "areal", "SA1_"+area, field, value, 2e-6))
        rules.extend([
            selected(file, pointer, "areal", "SA1_unknown_a", "eligible_population_persons", None),
            selected(file, pointer, "areal", "SA1_unknown_a", "partial_known_population_persons", 100, 2e-6),
            selected(file, pointer, "areal", "SA1_unknown_a", "missing_population_cell_count", 1),
            selected(file, pointer, "areal", "SA1_zero", "evaluated_fraction", None),
            selected(file, pointer, "areal", "SA1_zero", "evaluated_fraction_status", "not_applicable"),
            selected(file, pointer, "ordinal_unknown", "SA1_disjoint", "assessment_status", "not_estimable"),
            selected(file, pointer, "ordinal_unknown", "SA1_disjoint", "attenuation_lower_db", None),
            selected(file, pointer, "ordinal_unknown", "SA1_disjoint", "evaluated_population_persons", 0, 1e-8),
            selected(file, pointer, "ordinal_unknown", "SA1_disjoint", "unevaluated_population_persons", 100, 2e-6),
            selected(file, pointer, "conditional", "SA1_partial", "evaluated_population_persons", 0, 1e-8),
            {"op": "csv_column_has_value", "file": "report/area-results.csv",
             "column": "scenario_id", "expected": "'=1+1"},
            {"op": "text_contains", "file": "report/report.html",
             "text": "without a percentile interpretation"},
            {"op": "text_contains", "file": "report/report.html",
             "text": "ordinal evidence is not converted to dB"},
            {"op": "text_contains", "file": "local-map/map.html", "text": "#b497ce"},
        ])
        rules.append(selected(file, pointer, "conditional", "SA1_disjoint",
                              "evaluated_population_persons", 0 if kind == "incomplete" else 100, 2e-6))
        if kind == "nodata":
            prefix = "/context/0/terrain/0/native_grid_support"
            for key, value in [("/summary/pixel_count", 6), ("/summary/valid_cells", 5),
                               ("/summary/masked_cells", 1), ("/summary/nodata_cells", 1),
                               ("/summary/zero_valid_cells", 1), ("/summary/negative_valid_cells", 1),
                               ("/invalid_cell_count", 1), ("/incomplete_support", True)]:
                rules.append({"op": "json_equal", "file": file, "pointer": prefix+key, "expected": value})
            rules.append({"op": "text_contains", "file": "report/report.html", "text": "<td>5 / 6</td>"})
    return rules


def prepare(args):
    work = args.output.resolve()
    work.mkdir(parents=True, exist_ok=False)
    (work / "jobs").mkdir()
    (work / "candidates").mkdir()
    producers, cases, entries = [], [], {}

    def case(name, job, expected="pass", rules=None, error=None, validation=None):
        path = work / "jobs" / (name + ".json")
        save(path, job)
        value = {"case_id": name, "name": name, "operation": job["operation"],
                 "job_path": str(path), "job_sha256": sha(path), "expected": expected}
        if rules:
            value["oracle_checks"] = rules
        if error:
            value["expected_error_contains"] = error
        if validation:
            value["bind_validation_from_case"] = validation
        cases.append(value)

    kinds = ["synthetic", "incomplete", "nodata"] if args.synthetic_only else ["public", "synthetic", "incomplete", "nodata"]
    for kind in kinds:
        directory = getattr(args, kind + "_producer").resolve()
        manifest = read(directory / "manifest.json")
        if manifest["command"] != "dhe run indoor-scenarios --offline":
            raise ValueError("Qualification requires an actual completed P3 producer")
        original = read(directory / "job.original.json")
        analysis = read(directory / "indoor-analysis.json")
        producer = {"bundle": ref(directory / "bundle.json"), "manifest": ref(directory / "manifest.json"),
                    "run_id": manifest["run_id"], "code_commit": manifest["code_commit"],
                    "binary_sha256": manifest["parameters"]["executable_sha256"],
                    "build_source_dirty": manifest["parameters"]["build_source_dirty"]}
        producers.append(producer)
        validate = {"operation": "indoor-validate", "assets": original["assets"],
                    "dependencies": [producer["bundle"]],
                    "parameters": {"analysis_run_ids": [manifest["run_id"]],
                                   "validation_kind": "scenario_integrity_and_support_v1",
                                   "empirical_validation": "unavailable_no_admitted_joint_indoor_holdout"}}
        case("validate-"+kind, validate, rules=[{"op": "json_equal", "file": "validation/indoor-validation.json",
             "pointer": "/qualification_kind", "expected": "scenario_integrity_and_support_only"}])
        baseline = "itu2109_traditional_0p7ghz_areal" if kind == "public" else "areal"
        scenario = next(s for s in analysis["indoor_contracts"]["scenarios"] if s["definition"]["scenario_id"] == baseline)
        report = {"operation": "indoor-report", "assets": original["assets"],
                  "dependencies": [producer["bundle"]], "parameters": {
                      "analysis_run_ids": [manifest["run_id"]], "validation_run_id": None,
                      "baseline_scenario_manifest_sha256": scenario["scenario_manifest_sha256"],
                      "report_title": "Track 05 " + kind + " scenario qualification",
                      "use_scope": "local_review", "output_licence_url": None, "export_geometry": False}}
        case("report-"+kind, report, rules=report_oracles(kind), validation="validate-"+kind)
        entries[kind] = {"directory": directory, "manifest": manifest, "original": original,
                         "analysis": analysis, "validate": validate, "report": report}

    replay_kind = "synthetic" if args.synthetic_only else "public"
    payloads = ["report/"+name for name in ["report.md", "report.html", "area-results.csv", "summary.json", "source-licences.json", "manifest.json"]]
    payloads += ["local-map/"+name for name in ["map.html", "map-manifest.json", "area-support.parquet"]]
    case("report-"+replay_kind+"-replay", copy.deepcopy(entries[replay_kind]["report"]),
         rules=[{"op": "same_sha256_as", "file": path,
                 "reference_file": "report-"+replay_kind+"/"+path} for path in payloads], validation="validate-"+replay_kind)
    synthetic = entries["synthetic"]
    injection = copy.deepcopy(synthetic["report"])
    title = '<svg onload=alert(1)>[click](javascript:alert(1)) & "quoted"'
    injection["parameters"]["report_title"] = title
    case("report-literal-title", injection, validation="validate-synthetic", rules=[
        {"op": "json_equal", "file": "report/summary.json", "pointer": "/report_title", "expected": title},
        {"op": "text_absent", "file": "report/report.html", "text": "<svg onload"},
        {"op": "text_contains", "file": "report/report.html", "text": "&lt;svg onload"},
        {"op": "text_absent", "file": "report/report.md", "text": "](javascript:"},
        {"op": "csv_column_has_value", "file": "report/area-results.csv", "column": "scenario_id", "expected": "'=1+1"}])
    stipulated = copy.deepcopy(synthetic["report"])
    definitions = synthetic["analysis"]["indoor_contracts"]["scenarios"]
    baseline = next(s for s in definitions if s["definition"]["scenario_id"] == "=1+1")
    alternative = next(s for s in definitions if s["definition"]["scenario_id"] == "synthetic_loss_30")
    stipulated["parameters"]["baseline_scenario_manifest_sha256"] = baseline["scenario_manifest_sha256"]
    case("report-stipulated-comparison", stipulated, validation="validate-synthetic", rules=[{
        "op": "json_equal", "file": "report/summary.json", "pointer": "/scenario_comparisons",
        "select": {"alternative_scenario_manifest_sha256": alternative["scenario_manifest_sha256"]},
        "value_pointer": "/changed_dimensions", "expected": [
            {"dimension": "loss_lower_db", "baseline": 20, "alternative": 30},
            {"dimension": "loss_upper_db", "baseline": 20, "alternative": 30}]}])

    duplicate = copy.deepcopy(synthetic["validate"])
    duplicate["parameters"]["analysis_run_ids"] *= 2
    case("reject-duplicate-producer", duplicate, "reject", error="duplicate selected indoor analysis run")
    wrong = copy.deepcopy(synthetic["validate"])
    wrong["parameters"]["analysis_run_ids"] = [synthetic["analysis"]["p2_producer"]["run_id"]]
    case("reject-wrong-operation", wrong, "reject", error="requires an exact indoor-scenarios producer")
    empirical = copy.deepcopy(synthetic["validate"])
    empirical["parameters"]["empirical_validation"] = "passed"
    case("reject-empirical-upgrade", empirical, "reject", error="empirical calibration is unavailable")
    for name, field, value, error in [
        ("baseline", "baseline_scenario_manifest_sha256", "0"*64, "baseline indoor scenario is not selected"),
        ("redistribution", "use_scope", "redistribution", "local_review only"),
        ("output-licence", "output_licence_url", "https://creativecommons.org/licenses/by/4.0/", "local_review only"),
        ("geometry-export", "export_geometry", True, "local_review only")]:
        job = copy.deepcopy(synthetic["report"])
        job["parameters"][field] = value
        case("reject-"+name, job, "reject", error=error, validation="validate-synthetic")
    wrong = copy.deepcopy(synthetic["report"])
    wrong["parameters"]["validation_run_id"] = synthetic["manifest"]["run_id"]
    case("reject-wrong-validator", wrong, "reject", error="requires an exact indoor-validate producer")
    for name in ["indoor-allocation-audit.json", "indoor-analysis.json", "indoor-protocol.json", "indoor-cohort-receipt.json"]:
        source = synthetic["directory"]
        if sum(p.stat().st_size for p in source.rglob("*") if p.is_file()) > 16*1024*1024:
            raise ValueError("Tamper control requires a bounded synthetic producer")
        candidate = work / "candidates" / name.removesuffix(".json")
        shutil.copytree(source, candidate, copy_function=os.link)
        target = candidate / name
        original_hash = sha(source / name)
        data = target.read_bytes() + b"\n"
        target.unlink()  # Never write through a link to the immutable original.
        target.write_bytes(data)
        assert sha(source / name) == original_hash
        job = copy.deepcopy(synthetic["validate"])
        job["dependencies"] = [ref(candidate / "bundle.json")]
        case("reject-tampered-"+name.removesuffix(".json"), job, "reject", error="checksum mismatch")
    result = {"status": "ready_for_native_p4_qualification", "preparation_is_native_evidence": False,
              "generator": ref(Path(__file__).resolve()), "producers": producers, "native_cases": cases,
              "post_cases": [{"kind": "tamper", "case": "report-synthetic", "artifact": "local-map/map.html"},
                             {"kind": "tamper", "case": "report-synthetic", "artifact": "report/summary.json"},
                             {"kind": "preexisting", "case": "report-synthetic"}],
              "expected_result_basis": ("Authored P3 synthetic rectangles only" if args.synthetic_only else "Authored P3 synthetic rectangles and frozen complete public cohort")+"; no population or loss expected answer is inferred from the candidate result."}
    save(work / "handoff.json", result)
    print(json.dumps({"handoff": str(work / "handoff.json"), "native_cases_prepared": len(cases),
                      "native_checks_executed": 0}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic-only", action="store_true", help="Qualify authored fixtures without acquiring or implying a public cohort.")
    for kind in ["public", "synthetic", "incomplete", "nodata"]:
        parser.add_argument("--"+kind+"-producer", required=kind != "public", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.synthetic_only == bool(args.public_producer):
        parser.error("Supply --public-producer or explicitly select --synthetic-only")
    prepare(args)


if __name__ == "__main__":
    main()
