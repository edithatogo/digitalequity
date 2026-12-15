#!/usr/bin/env python3
"""Native Track05 validation/report qualification against exact actual P3 producers.

Requires a ready handoff of immutable producer identities, pre-authored jobs and
independent expected outcomes. No acquisition, build, binary copy or empirical
calibration is performed. Every native pass requires recorded executed commands.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
STATE = "entry_loss_scenarios_not_indoor_service_validation"
OPERATIONS = {"indoor-validate": "validate", "indoor-report": "report"}
PORTABLE = {"report.md", "report.html", "area-results.csv", "summary.json", "source-licences.json", "manifest.json"}
FORBIDDEN_KEYS = {"geometry", "coordinates", "latitude", "longitude", "source_building_id",
                  "source_building_keys", "source_record_index", "source_properties",
                  "unit_weights", "raster_values", "sample_id"}
MAX_JSON_BYTES = 32 * 1024 * 1024


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    path = Path(path)
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError(f"Qualification refuses an unbounded JSON read: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def safe_child(directory, relative):
    rel = Path(relative)
    if rel.is_absolute() or not rel.parts or any(p in {"..", "."} for p in rel.parts):
        raise ValueError("Artifact path must be relative and contained")
    target = directory / rel
    if not target.resolve().is_relative_to(directory.resolve()):
        raise ValueError("Artifact resolves outside its directory")
    return target


def pointer(value, path):
    if path == "":
        return value
    if not path.startswith("/"):
        raise ValueError("A JSON pointer must start with /")
    for raw in path[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def all_keys(value):
    if isinstance(value, dict):
        return set(value).union(*(all_keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(v) for v in value))
    return set()


class OfflineHtml(HTMLParser):
    """Checks passive local output structure; this is not browser execution."""
    def __init__(self):
        super().__init__()
        self.in_style = False

    @staticmethod
    def check_css(value):
        if re.search(r"(?i)@import|url\s*\(\s*['\"]?(?:https?:|//|data:)", value):
            raise AssertionError("External CSS resource in local HTML")

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "iframe", "object", "embed", "base"}:
            raise AssertionError(f"Unexpected active HTML element: {tag}")
        if tag == "style":
            self.in_style = True
        for key, value in attrs:
            if key.lower().startswith("on"):
                raise AssertionError("Event-handler attribute in local HTML")
            if key in {"src", "srcset"} and value and re.search(r"(?i)(?:https?:|//|data:|javascript:)", value):
                raise AssertionError("Unexpected externally loaded HTML resource")
            if key == "href" and value and value.strip().lower().startswith("javascript:"):
                raise AssertionError("Active link in local HTML")
            if tag == "meta" and key == "http-equiv" and (value or "").lower() == "refresh":
                raise AssertionError("HTML refresh is not a passive report")
            if key == "style" and value:
                self.check_css(value)

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, value):
        if self.in_style:
            self.check_css(value)


def passive_html(path):
    text = path.read_text(encoding="utf-8")
    parser = OfflineHtml()
    parser.feed(text)
    parser.close()


def oracle(output, rule, work):
    file = safe_child(output, rule["file"])
    op = rule["op"]
    if op in {"json_equal", "json_number_near"}:
        value = pointer(read(file), rule.get("pointer", ""))
        if "select" in rule:
            matches = [r for r in value if all(r.get(k) == v for k, v in rule["select"].items())]
            if len(matches) != 1:
                raise AssertionError(("Expected one exact selected row", rule, len(matches)))
            value = pointer(matches[0], rule.get("value_pointer", ""))
        if op == "json_equal":
            if value != rule["expected"] or isinstance(value, bool) != isinstance(rule["expected"], bool):
                raise AssertionError((rule, value))
        else:
            expected = rule["expected"]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise AssertionError(("Expected finite numeric result", rule, value))
            tolerance = max(rule.get("absolute_tolerance", 1e-8), abs(expected) * rule.get("relative_tolerance", 1e-12))
            if abs(value - expected) > tolerance:
                raise AssertionError((rule, value))
    elif op in {"text_contains", "text_absent"}:
        contains = rule["text"] in file.read_text(encoding="utf-8")
        if contains != (op == "text_contains"):
            raise AssertionError(rule)
    elif op in {"csv_column_all_equal", "csv_column_has_value"}:
        with file.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        values = [r[rule["column"]] for r in rows]
        if not values:
            raise AssertionError("CSV oracle needs actual rows")
        passed = all(v == rule["expected"] for v in values) if op.endswith("all_equal") else rule["expected"] in values
        if not passed:
            raise AssertionError((rule, values))
    elif op == "same_sha256_as":
        previous = safe_child(work, rule["reference_file"])
        if sha(file) != sha(previous):
            raise AssertionError(("Replay bytes differ", rule))
    else:
        raise ValueError(f"Unknown explicit oracle operation: {op}")


class Qualification:
    def __init__(self, repo, binary, runtime, output, expected_binary_sha, expected_commit=None):
        self.repo = Path(repo).resolve()
        self.binary = Path(binary).resolve()
        self.runtime = Path(runtime).resolve()
        self.output = Path(output).resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "logs").mkdir()
        (self.output / "resolved-jobs").mkdir()
        self.expected_binary_sha = expected_binary_sha
        self.expected_commit = expected_commit
        self.checks = []
        self.verified_producers = {}
        self.validations = {}
        self.case_outputs = {}
        if sha(self.binary) != expected_binary_sha:
            raise AssertionError("Executable differs from supplied immutable identity")
        self.runtime_sha = sha(self.runtime)

    def invoke(self, name, args):
        if sha(self.binary) != self.expected_binary_sha or sha(self.runtime) != self.runtime_sha:
            raise AssertionError("Executable/runtime changed during qualification")
        start = time.perf_counter()
        result = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", *args],
                                cwd=self.repo, text=True, capture_output=True, timeout=300)
        log = self.output / "logs" / name
        log.with_suffix(".stdout").write_text(result.stdout, encoding="utf-8")
        log.with_suffix(".stderr").write_text(result.stderr, encoding="utf-8")
        evidence = {"command": [str(self.binary), "--runtime", str(self.runtime), "--offline", *args],
                    "returncode": result.returncode, "elapsed_seconds": time.perf_counter() - start,
                    "stdout_path": str(log.with_suffix(".stdout")), "stderr_path": str(log.with_suffix(".stderr"))}
        save(log.with_suffix(".execution.json"), evidence)
        return result, evidence

    def verify_producer(self, producer, index):
        path = Path(producer["bundle"]["path"]).resolve()
        if sha(path) != producer["bundle"]["sha256"]:
            raise AssertionError("P3 producer bundle differs from handoff")
        manifest_path = path.parent / "manifest.json"
        if Path(producer["manifest"]["path"]).resolve() != manifest_path or sha(manifest_path) != producer["manifest"]["sha256"]:
            raise AssertionError("P3 manifest path/hash differs from handoff")
        manifest = read(manifest_path)
        if manifest["command"] != "dhe run indoor-scenarios --offline":
            raise AssertionError("A native positive requires an actual P3 producer")
        if manifest["run_id"] != producer["run_id"]:
            raise AssertionError("P3 producer ID differs from handoff")
        if manifest["code_commit"] != producer["code_commit"] or manifest["parameters"]["executable_sha256"] != producer["binary_sha256"]:
            raise AssertionError("P3 code/executable identity differs from handoff")
        if manifest["parameters"]["build_source_dirty"] != producer["build_source_dirty"]:
            raise AssertionError("P3 clean/dirty identity differs from handoff")
        result, evidence = self.invoke(f"producer-{index:02d}-verify",
                                       ["manifest", "verify", "--input", str(manifest_path)])
        if result.returncode:
            raise AssertionError(("P3 manifest verification failed", evidence))
        self.verified_producers[manifest["run_id"]] = {"path": str(path), "sha256": producer["bundle"]["sha256"]}

    def verify_output(self, name, operation, output):
        result, evidence = self.invoke(name + "-verify", ["manifest", "verify", "--input", str(output / "manifest.json")])
        if result.returncode:
            raise AssertionError(("Output manifest verification failed", evidence))
        outer = read(output / "manifest.json")
        if outer["command"] != f"dhe run {operation} --offline":
            raise AssertionError("Output producer operation differs")
        if outer["parameters"]["executable_sha256"] != self.expected_binary_sha:
            raise AssertionError("Output binary identity differs")
        if self.expected_commit is not None:
            if outer["code_commit"] != self.expected_commit or outer["parameters"]["build_source_dirty"] is not False:
                raise AssertionError("Clean source identity differs")
        if operation == "indoor-validate":
            receipt = read(output / "validation/indoor-validation.json")
            expected = {"status": "passed", "qualification_kind": "scenario_integrity_and_support_only",
                        "empirical_calibration": "unavailable", "empirical_model_validated": False,
                        "calibration_receipt_created": False, "scientific_review_state": STATE}
            for key, value in expected.items():
                if receipt.get(key) != value:
                    raise AssertionError(("Validation meaning differs", key, receipt.get(key)))
        else:
            self.verify_report(output)
        return outer

    def verify_report(self, output):
        directory = output / "report"
        if {p.name for p in directory.iterdir()} != PORTABLE:
            raise AssertionError("Portable file set differs from the accepted P4 interface")
        manifest = read(directory / "manifest.json")
        if {e["path"] for e in manifest["files"]} != PORTABLE - {"manifest.json"}:
            raise AssertionError("Portable inventory is incomplete or overbroad")
        for entry in manifest["files"]:
            if sha(safe_child(directory, entry["path"])) != entry["sha256"]:
                raise AssertionError("Portable artifact hash differs")
        rights = manifest["source_licence_report"]
        if rights["use_scope"] != "local_review" or rights["output_licence_url"] is not None:
            raise AssertionError("Report upgraded source rights")
        if rights["decision"] != "local_report_no_redistribution_permission":
            raise AssertionError("Unexpected redistribution claim")
        if manifest["geometry_included"] is not False or manifest["publication_performed"] is not False:
            raise AssertionError("Portable geometry/publication boundary differs")
        for name in ("summary.json", "manifest.json"):
            if all_keys(read(directory / name)) & FORBIDDEN_KEYS:
                raise AssertionError(("Raw spatial/private evidence in portable output", name))
        with (directory / "area-results.csv").open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            columns = set(reader.fieldnames or [])
            actual_rows = list(reader)
        schema = read(self.repo / "contracts/track-05/0.1.0/schema.json")
        required = set(schema["$defs"]["indoor_viability"]["properties"])
        if not required <= columns or not actual_rows:
            raise AssertionError(("Missing result/status columns or rows", sorted(required - columns)))
        for row in actual_rows:
            if row["assessment_status"] == "scenario_only" and row["calibrated_score"] != "":
                raise AssertionError("Scenario report acquired a calibrated score")
        passive_html(directory / "report.html")
        map_path = output / "local-map/map.html"
        passive_html(map_path)
        if not (output / "local-map/map-manifest.json").is_file():
            raise AssertionError("Local-map provenance is absent")
        local = read(output / "local-map/map-manifest.json")
        if local["geometry_crs"] != "EPSG:7844" or local["display_crs"] != "EPSG:9473":
            raise AssertionError("Local-map CRS identity changed")
        if local["result_row_count"] != len(actual_rows) or local["calibrated_score_available"] is not False:
            raise AssertionError("Local-map grain or scientific meaning changed")
        for entry in local["files"]:
            if sha(safe_child(output / "local-map", entry["path"])) != entry["sha256"]:
                raise AssertionError("Local-map inventory hash differs")

    def execute_case(self, case):
        name = case["name"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", name):
            raise ValueError("Unsafe case output name")
        operation = case["operation"]
        if operation not in OPERATIONS:
            raise ValueError("Only indoor validate/report commands are admitted")
        job_path = Path(case["job_path"]).resolve()
        if sha(job_path) != case["job_sha256"]:
            raise AssertionError("Pre-authored case job changed")
        job = read(job_path)
        if job["operation"] != operation:
            raise AssertionError("Case job operation differs")
        if case["expected"] not in {"pass", "reject"}:
            raise ValueError("Case needs explicit expected outcome")
        template_sha = case["job_sha256"]
        if "bind_validation_from_case" in case:
            if operation != "indoor-report" or job["parameters"].get("validation_run_id") is not None:
                raise ValueError("Validation binding is only an explicit null slot in a report template")
            previous = self.validations[case["bind_validation_from_case"]]
            if set(job["parameters"]["analysis_run_ids"]) != set(previous["analysis_run_ids"]):
                raise AssertionError("Report template selects a different analysis set")
            job["parameters"]["validation_run_id"] = previous["run_id"]
            bundle = previous["output"] / "bundle.json"
            job["dependencies"].append({"path": str(bundle), "sha256": sha(bundle)})
            job_path = self.output / "resolved-jobs" / (name + ".json")
            save(job_path, job)
        if case["expected"] == "pass":
            selected = job["parameters"].get("analysis_run_ids", [])
            if not selected or len(set(selected)) != len(selected):
                raise AssertionError("Positive case requires distinct actual P3 analyses")
            for producer_id in selected:
                identity = self.verified_producers[producer_id]
                if identity not in job["dependencies"]:
                    raise AssertionError("Positive case does not directly bind its verified P3 producer")
        output = self.output / name
        result, evidence = self.invoke(name, ["indoor", OPERATIONS[operation], "--manifest", str(job_path), "--output", str(output)])
        if case["expected"] == "reject":
            token = case["expected_error_contains"]
            if not token or result.returncode == 0 or token not in result.stderr or output.exists():
                raise AssertionError(("Rejection or atomic publication expectation failed", case, evidence))
        else:
            if result.returncode != 0:
                raise AssertionError(("Expected native success", case, evidence))
            if not case.get("oracle_checks"):
                raise ValueError("A positive native case needs an independent expected-result predicate")
            manifest = self.verify_output(name, operation, output)
            for rule in case["oracle_checks"]:
                oracle(output, rule, self.output)
            if operation == "indoor-validate":
                self.validations[name] = {"run_id": manifest["run_id"], "output": output,
                                          "analysis_run_ids": job["parameters"]["analysis_run_ids"]}
            self.case_outputs[name] = {"output": output, "job_path": job_path, "operation": operation}
        item = {"case_id": case["case_id"], "name": name, "status": "passed",
                "expected_outcome": case["expected"], "template_sha256": template_sha,
                "executed_job_sha256": sha(job_path),
                "execution": evidence, "oracle_count": len(case.get("oracle_checks", []))}
        self.checks.append(item)
        print(json.dumps(item), flush=True)

    def post_case(self, rule):
        previous = self.case_outputs[rule["case"]]
        original = previous["output"]
        def snapshot():
            return {str(p.relative_to(original)): sha(p) for p in original.rglob("*") if p.is_file()}
        before = snapshot()
        if rule["kind"] == "tamper":
            if sum(p.stat().st_size for p in original.rglob("*") if p.is_file()) > 16*1024*1024:
                raise ValueError("Post-run tamper requires bounded synthetic output")
            name = "reject-tampered-"+rule["artifact"].replace("/", "-").replace(".", "-")
            candidate = self.output / "mutations" / name
            candidate.parent.mkdir(exist_ok=True)
            shutil.copytree(original, candidate, copy_function=os.link)
            path = safe_child(candidate, rule["artifact"])
            changed = path.read_bytes()+b"\n"
            path.unlink()
            path.write_bytes(changed)
            result, evidence = self.invoke(name, ["manifest", "verify", "--input", str(candidate / "manifest.json")])
            if result.returncode == 0 or "checksum mismatch" not in result.stderr:
                raise AssertionError(("Artifact tamper accepted", evidence))
        elif rule["kind"] == "preexisting":
            name = "reject-preexisting-"+rule["case"]
            result, evidence = self.invoke(name, ["indoor", OPERATIONS[previous["operation"]],
                "--manifest", str(previous["job_path"]), "--output", str(original)])
            if result.returncode == 0 or "output already exists" not in result.stderr:
                raise AssertionError(("Immutable output overwritten", evidence))
        else:
            raise ValueError("Unknown explicit post-run qualification kind")
        if snapshot() != before:
            raise AssertionError("Negative control changed immutable original bytes")
        item = {"case_id": name, "name": name, "status": "passed", "expected_outcome": "reject",
                "execution": evidence, "original_artifact_count": len(before), "original_bytes_unchanged": True}
        self.checks.append(item)
        print(json.dumps(item), flush=True)

    def receipt(self, status, error=None):
        value = {"status": status, "scope": "Executed native P4 scenario integrity/report checks only; not empirical indoor calibration.",
                 "binary_path": str(self.binary), "binary_sha256": self.expected_binary_sha,
                 "runtime_sha256": self.runtime_sha, "expected_clean_commit": self.expected_commit,
                 "executed_case_count": len(self.checks), "checks": self.checks,
                 "source_acquisition": False, "production_build": False, "empirical_calibration": False}
        if error is not None:
            value["error"] = repr(error)
        save(self.output / ("qualification.json" if status == "passed" else "qualification-failure.json"), value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Run only after actual P3/P4 implementation and qualified handoff.")
    parser.add_argument("--repo")
    parser.add_argument("--binary")
    parser.add_argument("--expected-binary-sha256")
    parser.add_argument("--expected-commit")
    parser.add_argument("--runtime")
    parser.add_argument("--handoff")
    parser.add_argument("--output")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"status": "not_executed", "native_checks_executed": 0,
                          "requirements": "Use --execute with actual P3 producer identities, frozen binary/runtime, pre-authored jobs and independent expected-result predicates."}, indent=2))
        return 0
    for key in ("repo", "binary", "expected_binary_sha256", "runtime", "handoff", "output"):
        if not getattr(args, key):
            parser.error(f"--execute requires --{key.replace('_', '-')}")
    handoff = read(args.handoff)
    if handoff.get("status") != "ready_for_native_p4_qualification":
        parser.error("Execution requires an actual ready handoff, not the design template")
    if not handoff.get("producers") or not handoff.get("native_cases"):
        parser.error("Actual producer identities and native cases are required")
    q = Qualification(args.repo, args.binary, args.runtime, args.output,
                      args.expected_binary_sha256, args.expected_commit)
    try:
        for index, producer in enumerate(handoff["producers"]):
            q.verify_producer(producer, index)
        for case in handoff["native_cases"]:
            q.execute_case(case)
        for case in handoff.get("post_cases", []):
            q.post_case(case)
        q.receipt("passed")
    except Exception as error:
        q.receipt("failed", error)
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
