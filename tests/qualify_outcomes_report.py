#!/usr/bin/env python3
"""Exercise the offline report CLI using genuine analysis producer outputs."""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from outcomes_fixture import build_panel_job
from qualify_outcomes_analysis import design_for, make_estimate_job
from qualify_outcomes_import import read, reference, save, sha, scope_id

ROOT = Path(__file__).resolve().parents[1]
HOSTILE_TITLE = '<img src="https://example.invalid/x" onerror="alert(1)"> [literal](javascript:alert(2))'
LITERAL_PERIOD = "\n=1+1"


class PassiveHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.policies = []

    def handle_starttag(self, tag, attrs):
        assert tag in {"html", "meta", "title", "style", "main", "pre"}, tag
        for name, _ in attrs:
            assert not name.lower().startswith("on") and name not in {"src", "href", "srcdoc"}
        attributes = dict(attrs)
        if tag == "meta" and attributes.get("http-equiv") == "Content-Security-Policy":
            self.policies.append(attributes.get("content", ""))


def report_job(analysis, title="Synthetic native outcome report"):
    dependency = reference(analysis / "bundle.json")
    return {"operation": "outcomes-report", "assets": [], "dependencies": [dependency],
            "parameters": {"analysis": dependency, "title": title,
                           "research_question": "Are effects, unknowns and independent support retained exactly?",
                           "population": "Declared native areas; synthetic cases are not observed people",
                           "use_scope": "local_review", "output_licence_url": None}}


def replace_identity(value, before, after):
    if isinstance(value, dict):
        return {key: replace_identity(item, before, after) for key, item in value.items()}
    if isinstance(value, list):
        return [replace_identity(item, before, after) for item in value]
    return after if value == before else value


def literal_source(directory):
    """Author hostile source text before executing genuine panel/estimate jobs."""
    metadata = build_panel_job(directory)
    job = metadata["job"]
    bundle_path = Path(job["dependencies"][0]["path"])
    bundle = read(bundle_path)
    source = bundle["tables"]["source_release"]["rows"][0]
    original = Path(source["asset_uri"])
    raw = read(original)
    raw["native_source_tables"]["outcome_panel"]["rows"][0]["source_period_label"] = LITERAL_PERIOD
    save(original, raw)
    old_source = source["source_release_id"]
    new_source = "synthetic_report_literal_" + sha(original)[:16]
    bundle = replace_identity(bundle, old_source, new_source)
    bundle["tables"]["outcome_panel"]["rows"][0]["source_period_label"] = LITERAL_PERIOD
    source = bundle["tables"]["source_release"]["rows"][0]
    source["sha256"] = source["terms_sha256"] = sha(original)
    save(bundle_path, bundle)
    job = replace_identity(job, old_source, new_source)
    old_scope = metadata["network_scope_id"]
    new_scope = scope_id(job["parameters"]["outcomes_contracts"]["network_scopes"][0]["definition"])
    job = replace_identity(job, old_scope, new_scope)
    job["dependencies"] = [reference(bundle_path)]
    inventory_path = Path(job["assets"][0]["path"])
    save(inventory_path, replace_identity(read(inventory_path), old_scope, new_scope))
    receipt = job["assets"][0]["receipt"]
    receipt["sha256"] = receipt["terms_sha256"] = sha(inventory_path)
    receipt["source_release_id"] = "synthetic_report_literal_inventory_" + sha(inventory_path)[:16]
    metadata.update(network_scope_id=new_scope, source_bundle=reference(bundle_path), job=job)
    return metadata


def compact_json_lexemes(text):
    """Preserve the producer's exact floating-point spellings when rehashing."""
    result, quoted, escaped = [], False, False
    for char in text:
        if quoted:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            result.append(char)
            quoted = True
        elif not char.isspace():
            result.append(char)
    return "".join(result)


def rows_slice(text, table):
    start = text.index("[", text.index('"rows"', text.index('"' + table + '"')))
    depth, quoted, escaped = 0, False, False
    for end in range(start, len(text)):
        char = text[end]
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return start, end + 1
    raise AssertionError("Unterminated producer table")


def tamper_support(genuine, destination):
    """Alter a count in a COPY of a real producer, retaining its native fit."""
    shutil.copytree(genuine, destination)
    text = (destination / "bundle.json").read_text()
    begin, end = rows_slice(text, "event_study_estimate")
    original = text[begin:end]
    match = re.search(r'"n_units"\s*:\s*(\d+)', original)
    assert match is not None
    altered = original[:match.start(1)] + str(int(match.group(1)) + 1) + original[match.end(1):]
    bundle = json.loads(text[:begin] + altered + text[end:])
    manifest = read(destination / "manifest.json")
    output = next(item for item in manifest["outputs"] if item["table"] == "event_study_estimate")
    output["content_sha256"] = hashlib.sha256(compact_json_lexemes(altered).encode()).hexdigest()
    runs = bundle["tables"]["run_manifest"]["rows"]
    runs[next(i for i, row in enumerate(runs) if row["run_id"] == manifest["run_id"])] = manifest
    save(destination / "bundle.json", bundle)
    save(destination / "manifest.json", manifest)


def tamper_sensitivity(genuine, destination, edit):
    """Change one embedded fit in a COPY, retaining the genuine panel/design.

    Rehash its diagnostics and canonical manifest so the consumer's scientific
    checks, rather than a stale artifact checksum, must detect the contradiction.
    Leave the exact canonical table number spellings untouched.
    """
    shutil.copytree(genuine, destination)
    diagnostics_path = destination / "outcomes-diagnostics.json"
    diagnostics = read(diagnostics_path)
    sensitivity = next(row for row in diagnostics["sensitivities"] if row["id"] == "one-site")
    edit(sensitivity["result"])
    save(diagnostics_path, diagnostics)
    manifest = read(destination / "manifest.json")
    manifest["parameters"]["adapter_diagnostics"] = copy.deepcopy(diagnostics)
    artifact = next(row for row in manifest["parameters"]["artifact_files"]
                    if row["path"] == "outcomes-diagnostics.json")
    artifact["sha256"] = sha(diagnostics_path)
    text = (destination / "bundle.json").read_text()
    begin, end = rows_slice(text, "run_manifest")
    runs = json.loads(text[begin:end])
    runs[next(i for i, row in enumerate(runs) if row["run_id"] == manifest["run_id"])] = manifest
    (destination / "bundle.json").write_text(
        text[:begin] + json.dumps(runs, indent=2, sort_keys=True, allow_nan=False) + text[end:])
    save(destination / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-work", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--public-analysis", type=Path)
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=False)
    jobs, outputs = args.work / "jobs", args.work / "outputs"
    jobs.mkdir()
    outputs.mkdir()
    binary = args.work / "dhe-under-test"
    shutil.copy2(args.binary.resolve(), binary)
    runtime = args.runtime.resolve()
    source_receipt = read(args.analysis_work / "qualification.json")
    assert source_receipt["status"] == "passed"
    baseline, panel = Path(source_receipt["baseline"]), Path(source_receipt["panel"])
    unavailable = args.analysis_work.resolve() / "outputs/unknown-inventory"
    assert (unavailable / "manifest.json").is_file()
    cases = []

    def invoke(arguments):
        return subprocess.run([str(binary), "--runtime", str(runtime), "--offline", *arguments],
                              cwd=ROOT, capture_output=True, text=True, timeout=300)

    def verify(directory):
        result = invoke(["manifest", "verify", "--input", str(directory / "manifest.json")])
        assert result.returncode == 0, result.stderr

    def run(name, job, error=None):
        path, output = jobs / (name + ".json"), outputs / name
        save(path, job)
        operation = job["operation"].removeprefix("outcomes-")
        command = ["outcomes", operation, "--manifest", str(path), "--output", str(output)]
        if operation == "estimate":
            command += ["--design", job["parameters"]["design"]["path"]]
        started = time.monotonic()
        result = invoke(command)
        path.with_suffix(".stdout").write_text(result.stdout)
        path.with_suffix(".stderr").write_text(result.stderr)
        if error:
            assert result.returncode != 0 and error in result.stderr, (name, result.returncode, result.stderr)
            assert not output.exists(), "Rejected job published an output"
        else:
            assert result.returncode == 0, (name, result.stderr)
            verify(output)
        cases.append({"case": name, "status": "passed", "expected": "reject" if error else "accept",
                      "expected_reason": error, "command": command, "elapsed_seconds": time.monotonic() - started})
        print(name + ": passed", flush=True)
        return output

    def check_report(directory, expected_status, expected_source, inference="analytical"):
        report = directory / "report"
        names = {"summary.json", "source-licences.json", "outcomes.csv", "estimates.csv", "report.md", "report.html"}
        assert {p.name for p in report.iterdir()} == names
        artifacts = {item["path"]: item["sha256"] for item in read(directory / "manifest.json")["parameters"]["artifact_files"]}
        assert all(artifacts["report/" + name] == sha(report / name) for name in names)
        summary = read(report / "summary.json")
        assert summary["assessment_status"] == expected_status and summary["source_kind"] == expected_source
        assert summary["empirical_causal_claim"] is False and summary["publication_performed"] is False
        assert summary["diagnostics"]["no_empirical_claim"] is True
        assert summary["source_licences"]["sources"]
        assert summary["estimator_warnings"] == summary["diagnostics"]["estimator_warnings"]
        with (report / "outcomes.csv").open(newline="") as handle:
            outcomes = list(csv.DictReader(handle))
        with (report / "estimates.csv").open(newline="") as handle:
            estimates = list(csv.DictReader(handle))
        assert len(outcomes) == len(summary["outcomes"]) and len(estimates) == len(summary["estimates"])
        for csv_row, canonical in zip(estimates, summary["estimates"]):
            assert float(csv_row["effect"]) == canonical["effect"]
            assert int(csv_row["n_clusters"]) == canonical["n_clusters"]
            assert not csv_row["effect"].startswith("'")
        if expected_status == "not_estimable":
            assert summary["causal_estimate_available"] is False and not estimates
            assert "not evidence of no effect" in (report / "report.md").read_text()
        else:
            assert summary["causal_estimate_available"] is True and estimates
            markdown = (report / "report.md").read_text()
            if inference == "multiplier_bootstrap":
                assert "95.0% simultaneous cluster multiplier-bootstrap bands" in markdown
                assert all(row["uncertainty_type"] == "simultaneous_cluster_multiplier_bootstrap"
                           for row in summary["estimates"])
            else:
                assert "95.0% pointwise cluster-robust analytical" in markdown
            assert "declared minimum delayed horizon" in markdown
        html = PassiveHTML()
        html.feed((report / "report.html").read_text())
        assert html.policies and "default-src 'none'" in html.policies[0]
        return summary, outcomes

    # Remaining cases below are deliberately driven through the public CLI.
    baseline_job = report_job(baseline)
    accepted = run("synthetic-baseline", baseline_job)
    summary, _ = check_report(accepted, "identified_under_assumptions", "synthetic")
    assert summary["data_support"]["n_units"] == summary["data_support"]["n_clusters"] == 30
    assert summary["estimates"] == [row for row in read(baseline / "bundle.json")["tables"]["event_study_estimate"]["rows"]
                                   if row["run_id"] == read(baseline / "manifest.json")["run_id"]]
    replay = run("synthetic-replay", baseline_job)
    check_report(replay, "identified_under_assumptions", "synthetic")
    for path in (accepted / "report").iterdir():
        assert path.read_bytes() == (replay / "report" / path.name).read_bytes(), path.name
    bootstrap = run("bootstrap-report", report_job(args.analysis_work.resolve() / "outputs/bootstrap"))
    check_report(bootstrap, "identified_under_assumptions", "synthetic", "multiplier_bootstrap")
    not_yet = run("not-yet-treated-report", report_job(args.analysis_work.resolve() / "outputs/not-yet-treated"))
    check_report(not_yet, "identified_under_assumptions", "synthetic")
    # The new native-result consumer independently reconstructs control sets
    # and reference periods, including nonzero anticipation.
    anticipated_design = read(baseline / "design.json")
    anticipated_design.update(design_id=anticipated_design["design_id"] + "-anticipation-one",
                              anticipation=1, control_group="notyettreated")
    anticipated_job = make_estimate_job(jobs, "anticipation-one", anticipated_design, panel,
                                        read(baseline / "job.original.json")["parameters"]["outcomes_contracts"])
    anticipated_analysis = run("anticipation-one-analysis", anticipated_job)
    anticipated_report = run("anticipation-one-report", report_job(anticipated_analysis))
    check_report(anticipated_report, "identified_under_assumptions", "synthetic")
    nonestimable = run("nonestimable", report_job(unavailable))
    check_report(nonestimable, "not_estimable", "synthetic")
    narrowed = run("narrowed-periods", report_job(args.analysis_work.resolve() / "outputs/insufficient-pre"))
    narrowed_summary, narrowed_rows = check_report(narrowed, "not_estimable", "synthetic")
    assert len(narrowed_rows) == 240 and narrowed_summary["data_support"]["omitted_outcome_rows"] == 60
    narrowed_units = run("narrowed-units", report_job(args.analysis_work.resolve() / "outputs/no-controls"))
    unit_summary, unit_rows = check_report(narrowed_units, "not_estimable", "synthetic")
    assert len({row["area_code"] for row in unit_rows}) == unit_summary["data_support"]["n_units"] == 20
    assert unit_summary["data_support"]["omitted_outcome_rows"] == 100
    unmatched_design = read(baseline / "design.json")
    unmatched_design["design_id"] += "-unmatched-subgroup"
    unmatched_design["subgroup_id"] = "unadmitted_subgroup"
    original_job = read(baseline / "job.original.json")
    unmatched_job = make_estimate_job(jobs, "unmatched-subgroup", unmatched_design, panel,
                                      original_job["parameters"]["outcomes_contracts"])
    unmatched_analysis = run("unmatched-subgroup-analysis", unmatched_job)
    unmatched = run("unmatched-subgroup-report", report_job(unmatched_analysis))
    unmatched_summary, unmatched_rows = check_report(unmatched, "not_estimable", "synthetic")
    assert not unmatched_rows and unmatched_summary["data_support"]["omitted_outcome_rows"] == 300
    hostile = run("passive-html", report_job(baseline, HOSTILE_TITLE))
    hostile_summary, _ = check_report(hostile, "identified_under_assumptions", "synthetic")
    assert hostile_summary["title"] == HOSTILE_TITLE
    assert "&lt;img" in (hostile / "report/report.html").read_text()

    changed = copy.deepcopy(baseline_job)
    changed["dependencies"] = []
    run("missing-direct-dependency", changed, "qualified source provenance")
    changed = copy.deepcopy(baseline_job)
    changed["dependencies"] = [reference(panel / "bundle.json")]
    run("unselected-analysis-dependency", changed, "exactly one direct analysis producer")
    changed = copy.deepcopy(baseline_job)
    changed["parameters"]["analysis"]["sha256"] = "0" * 64
    run("wrong-analysis-binding", changed, "checksum mismatch")
    run("wrong-producer", report_job(panel), "outcome estimation producer")
    changed = copy.deepcopy(baseline_job)
    del changed["parameters"]["analysis"]
    run("missing-analysis-binding", changed, "missing field")
    changed = copy.deepcopy(baseline_job)
    changed["parameters"]["unregistered_option"] = True
    run("unknown-report-option", changed, "unknown field")

    metadata = literal_source(args.work / "literal-source")
    literal_panel = run("literal-panel", metadata["job"])
    design = design_for(metadata)
    design["design_id"] += "-literal-report"
    literal_job = make_estimate_job(jobs, "literal", design, literal_panel,
                                    metadata["job"]["parameters"]["outcomes_contracts"])
    literal_analysis = run("literal-analysis", literal_job)
    literal = run("literal-csv", report_job(literal_analysis))
    literal_summary, csv_rows = check_report(literal, "identified_under_assumptions", "synthetic")
    source_row = next(row for row in literal_summary["outcomes"] if row["source_period_label"] == LITERAL_PERIOD)
    csv_row = next(row for row in csv_rows if row["area_code"] == source_row["area_code"]
                   and row["period_start"] == source_row["period_start"])
    assert csv_row["source_period_label"] == "'" + LITERAL_PERIOD
    assert source_row["source_period_label"] == LITERAL_PERIOD

    tampered = args.work / "tampered-real-producer-copy"
    tamper_support(baseline, tampered)
    verify(tampered)
    run("rehashed-count-tamper", report_job(tampered), "canonical n_units differs")

    def event_zero(result):
        return next(row for row in result["dynamic"] if row["event_time"] == 0)

    for name, edit, reason in [
        ("cohort-count99", lambda result: event_zero(result).update(n_cohorts=99),
         "native dynamic support differs at n_cohorts"),
        ("cohort-count-within-bound", lambda result: event_zero(result).update(n_cohorts=1),
         "native dynamic support differs at n_cohorts"),
        ("inference-options", lambda result: result["options"].update(alpha=0.10),
         "native estimator options differ"),
        ("duplicate-event", lambda result: result["dynamic"][0].update(
            event_time=result["dynamic"][1]["event_time"]), "native dynamic"),
        ("cohort-weight", lambda result: event_zero(result)["cohort_weights"][0].update(weight=0.75),
         "native dynamic composition differs"),
    ]:
        changed = args.work / ("tampered-sensitivity-" + name)
        tamper_sensitivity(baseline, changed, edit)
        verify(changed)
        run("rehashed-sensitivity-" + name, report_job(changed), reason)
    if args.public_analysis:
        public = run("bounded-public-feasibility", report_job(args.public_analysis.resolve(), "Bounded public outcome feasibility"))
        check_report(public, "not_estimable", "public")
    receipt = {"schema_version": "outcomes-native-report-1", "status": "passed", "cases": cases,
               "counts": {"passed": len(cases)}, "binary_sha256": sha(binary), "runtime_sha256": sha(runtime),
               "driver_sha256": sha(Path(__file__)), "analysis_qualification_sha256": sha(args.analysis_work / "qualification.json"),
               "baseline_report": str(accepted), "scope": "Local consumer qualification; no publication or empirical causal claim.",
               "rehashed_tamper_started_from_genuine_producer": True,
               "native_sensitivity_support_and_options_checked": True,
               "spreadsheet_execution_tested": False}
    save(args.work / "qualification.json", receipt)
    print(json.dumps({"status": "passed", "cases": len(cases), "receipt": str(args.work / "qualification.json")}))


if __name__ == "__main__":
    main()
