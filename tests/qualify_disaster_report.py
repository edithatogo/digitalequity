#!/usr/bin/env python3
"""Qualify the native Track 04 report using computed, frozen analysis producers.

This driver acquires no source data and fabricates no analytical manifests. All
outputs, copies for negative cases and execution receipts stay in a new external
directory. Staged execution requires --repo for the admitted local project paths.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess

STATE = "conditional_and_exposure_scenarios_not_empirically_validated"
FORBIDDEN = {"geometry", "coordinates", "origin_id", "origin_ids", "feature_id", "source_event_id",
             "source_properties", "upstream_asset_id", "downstream_asset_id", "facility_point",
             "latitude", "longitude", "dependency_edge_id", "asset_id", "asset_version",
             "object_key", "hazard_key", "intersections"}
MEASURES = ("baseline_population", "scenario_population", "partial_known_population",
            "exposed_population_lower", "exposed_population_upper", "mobile_loss_lower", "mobile_loss_upper",
            "ground_route_loss_lower", "ground_route_loss_upper", "joint_isolation_lower", "joint_isolation_upper",
            "unknown_population", "comparable_route_population", "conditional_person_hours_lower",
            "conditional_person_hours_upper", "vulnerability_union_lower", "vulnerability_union_upper",
            "mobile_outage_duration_lower_s", "mobile_outage_duration_upper_s", "mean_route_change_s")


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def keys(value):
    if isinstance(value, dict):
        return set(value).union(*(keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(keys(v) for v in value))
    return set()


def near(actual, expected):
    assert actual is not None and abs(actual - expected) <= max(1e-8, abs(expected) * 1e-12), (actual, expected)


def csv_rows(output):
    with (output / "report/scenarios.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def markdown_exposure(output, row):
    raw = (output / "report/report.md").read_text()
    assert "not\\ applicable" not in raw, "Status labels must be humanized before Markdown escaping"
    # Compare the literal fixture labels after CommonMark punctuation escapes,
    # not the serializer's backslashes. HTML entities are literal text here.
    lines = [html.unescape(re.sub(r"\\([^\w\s]|_)", r"\1", line)) for line in raw.splitlines()]
    header = next(line for line in lines if line.startswith("| Scenario |"))
    index = [cell.strip() for cell in header.strip("|").split("|")].index("Exposed population")
    area = f"{row['area_type']} {row['area_code']} / {row['geography_version']}"
    matching = [line for line in lines if line.startswith(f"| {row['scenario_id']} | {area} |")]
    assert len(matching) == 1
    value = [cell.strip() for cell in matching[0].strip("|").split("|")][index]
    if row["exposed_population_lower"] is not None:
        lower, upper = map(float, value.split("–"))
        near(lower, row["exposed_population_lower"])
        near(upper, row["exposed_population_upper"])
    else:
        assert value == row["exposed_population_lower_status"].replace("_", " ")


class Qualification:
    def __init__(self, repo, binary, runtime, work, existing_binary=False, expected_commit=None):
        self.repo = Path(repo).resolve()
        self.binary, self.runtime, self.work = map(lambda p: Path(p).resolve(), (binary, runtime, work))
        self.work.mkdir(parents=True, exist_ok=False)
        for name in ("jobs", "sources", "negative-candidates"):
            (self.work / name).mkdir()
        if not existing_binary:
            frozen = self.work / "dhe-under-test"
            shutil.copy2(self.binary, frozen)
            self.binary = frozen
        self.binary_sha256, self.expected_commit, self.checks = sha(self.binary), expected_commit, []

    def record(self, case, detail):
        value = {"case": case, "status": "passed", "detail": detail}
        self.checks.append(value)
        print(json.dumps(value), flush=True)

    def invoke(self, arguments):
        assert sha(self.binary) == self.binary_sha256, "Frozen executable changed"
        return subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", *arguments],
                              cwd=self.repo, text=True, capture_output=True)

    def run(self, name, job, error=None, alias=False):
        path, output = self.work / "jobs" / (name + ".json"), self.work / name
        save(path, job)
        command = ["disaster", "report"] if alias else ["run"]
        result = self.invoke([*command, "--job", str(path), "--output", str(output)])
        path.with_suffix(".stdout").write_text(result.stdout)
        path.with_suffix(".stderr").write_text(result.stderr)
        if error is not None:
            assert result.returncode != 0 and error in result.stderr, (name, result.returncode, result.stderr)
            assert not output.exists(), "Rejected report published a partial output"
            save(self.work / "negative-candidates" / (name + ".json"), {
                "case": name, "status": "rejected", "expected_reason": error,
                "stderr": result.stderr, "job_sha256": sha(path), "partial_output": False,
            })
            self.record(name, {"reason": error, "partial_output": False})
            return None
        assert result.returncode == 0, (name, result.stderr)
        assert read(path)["operation"] == "disaster-report"
        assert json.loads(result.stdout)["status"] == "passed"
        return output

    @staticmethod
    def producer(bundle):
        bundle = Path(bundle).resolve()
        manifest, original = read(bundle.parent / "manifest.json"), read(bundle.parent / "job.original.json")
        assert manifest["command"] == "dhe run disaster-analyse --offline"
        asset = next(a for a in original["assets"] if a["role"] == "protocol")
        assert sha(asset["path"]) == asset["receipt"]["sha256"]
        return manifest, original, asset

    def job(self, bundles):
        producers = [self.producer(path) for path in bundles]
        asset = copy.deepcopy(producers[0][2])
        assert all(p[2]["receipt"]["sha256"] == asset["receipt"]["sha256"] for p in producers)
        return {"operation": "disaster-report", "assets": [asset],
                "dependencies": [{"path": str(Path(path).resolve()), "sha256": sha(path)} for path in bundles],
                "parameters": {"analysis_run_ids": [p[0]["run_id"] for p in producers],
                               "baseline_scenario_id": producers[0][1]["parameters"]["scenario_id"],
                               "report_title": "Bounded disaster continuity scenarios"}}

    def verify(self, output, bundles):
        checked = self.invoke(["manifest", "verify", "--input", str(output / "manifest.json")])
        assert checked.returncode == 0, checked.stderr
        outer, summary = read(output / "manifest.json"), read(output / "report/summary.json")
        manifest = read(output / "report/manifest.json")
        names = {"report.md", "summary.json", "scenarios.csv", "source-licences.json"}
        assert {r["path"] for r in manifest["files"]} == names
        assert {p.name for p in (output / "report").iterdir()} == names | {"manifest.json"}
        for entry in manifest["files"]:
            assert sha(output / "report" / entry["path"]) == entry["sha256"]
        assert manifest["executable_sha256"] == self.binary_sha256
        assert manifest["scientific_review_state"] == summary["scientific_review_state"] == STATE
        assert manifest["geometry_included"] is False and manifest["publication_performed"] is False
        assert manifest["observed_outage_validation_available"] is False
        assert summary["observed_outage_validation_available"] is False
        assert not (keys(summary) & FORBIDDEN), keys(summary) & FORBIDDEN
        assert not (keys(manifest) & FORBIDDEN), keys(manifest) & FORBIDDEN
        rights = manifest["source_licence_report"]
        assert rights["use_scope"] == "local_review" and rights["output_licence_url"] is None
        assert rights["decision"] == "local_report_no_redistribution_permission"
        assert all(s["source_sha256"] and s["terms_sha256"] and s["attribution"] for s in rights["sources"])
        if self.expected_commit:
            assert manifest["code_commit"] == outer["code_commit"] == self.expected_commit
            assert manifest["build_source_dirty"] is False and outer["parameters"]["build_source_dirty"] is False
        with (output / "report/scenarios.csv").open(newline="") as stream:
            reader = csv.DictReader(stream)
            assert not (set(reader.fieldnames) & FORBIDDEN)
            assert {"unknown_population_origins", "scenario_start", "scenario_end", "reference_period"}.issubset(reader.fieldnames)
            for field in MEASURES:
                assert field in reader.fieldnames and field + "_status" in reader.fieldnames, field
            csv_rows = list(reader)
        area_rows = [r for s in summary["scenarios"] for r in s["per_area"]]
        assert len(csv_rows) == len(area_rows)
        markdown = (output / "report/report.md").read_text()
        for exported, row in zip(csv_rows, area_rows):
            for field in ("scenario_id", "area_type", "area_code", "geography_version", "vulnerability_stratum",
                          "scenario_start", "scenario_end", "reference_period"):
                assert exported[field] == row[field]
            assert int(exported["unknown_population_origins"]) == row["unknown_population_origins"]
            for field in MEASURES:
                assert exported[field + "_status"] == row[field + "_status"]
                if row[field] is None:
                    assert exported[field] == ""
                else:
                    near(float(exported[field]), row[field])
            markdown_exposure(output, row)
            assert row["scenario_start"] in markdown and row["scenario_end"] in markdown and row["reference_period"] in markdown
        scenarios = {s["analysis_run_id"]: s for s in summary["scenarios"]}
        for bundle in bundles:
            producing_run = read(Path(bundle).parent / "manifest.json")["run_id"]
            objects = read(Path(bundle).parent / "disaster-exposure-evidence.json")["objects"]
            expected = {}
            for obj in objects:
                count = expected.setdefault(obj["asset"]["asset_type"], dict.fromkeys(
                    ("object_count", "geometric_intersection_count", "no_geometric_intersection_count",
                     "unknown_geometry_count", "exposure_positive_count", "exposure_negative_count", "exposure_unknown_count"), 0))
                count["object_count"] += 1
                geometric = "unknown_geometry_count" if not obj["geometry_available"] else (
                    "geometric_intersection_count" if obj["intersecting_feature_count"] else "no_geometric_intersection_count")
                count[geometric] += 1
                state = obj["exposure_state"]
                count["exposure_unknown_count" if state is None else "exposure_positive_count" if state else "exposure_negative_count"] += 1
            counts = scenarios[producing_run]["asset_exposure_support"]
            assert counts["object_count"] == len(objects) and counts["by_asset_type"] == expected
            assert counts["object_identities_exported"] is False and counts["topology_exported"] is False
        content = "\n".join(p.read_text() for p in (output / "report").iterdir())
        for path in bundles:
            for name in ("care_origin", "hazard_extent", "infrastructure_dependency", "facility"):
                for row in read(path)["tables"].get(name, {}).get("rows", []):
                    if row.get("geometry"):
                        assert row["geometry"] not in content, "Raw geometry escaped the portable boundary"
        local_map = output / "local-map/map.html"
        assert local_map.is_file() and manifest["local_map_included"] is False
        map_receipt = next(r for r in outer["parameters"]["artifact_files"] if r["path"] == "local-map/map.html")
        assert sha(local_map) == map_receipt["sha256"]
        html = local_map.read_text()
        for expected in ("<svg", "<title>", "<desc>", "<caption>", "Local analytical view only", "nonmetric geographic view"):
            assert expected in html
        assert "<script" not in html and "<iframe" not in html and "<img" not in html
        return summary, manifest

    @staticmethod
    def area(summary, scenario_id):
        scenario = next(s for s in summary["scenarios"] if s["scenario_id"] == scenario_id)
        assert len(scenario["per_area"]) == 1
        return scenario["per_area"][0]

    def synthetic(self, handoff):
        handoff = read(handoff)
        bundles = [Path(handoff[k]) for k in ("known", "incomplete", "exposure", "power")]
        job = self.job(bundles)
        output = self.run("computed-disaster-report", job, alias=True)
        summary, manifest = self.verify(output, bundles)
        ids = {k: self.producer(handoff[k])[1]["parameters"]["scenario_id"] for k in ("known", "incomplete", "exposure", "power")}
        known = self.area(summary, ids["known"])
        for field, value in {"scenario_population": 100, "mobile_loss_lower": 75, "mobile_loss_upper": 75,
                             "ground_route_loss_lower": 35, "ground_route_loss_upper": 35,
                             "joint_isolation_lower": 35, "joint_isolation_upper": 35, "unknown_population": 0}.items():
            near(known[field], value)
        self.record("independent_new_loss_75_35_35_conserves_100", {"mobile": 75, "ground": 35, "joint": 35, "population": 100})
        incomplete = self.area(summary, ids["incomplete"])
        for field, value in {"mobile_loss_lower": 40, "mobile_loss_upper": 75, "ground_route_loss_lower": 35,
                             "ground_route_loss_upper": 35, "joint_isolation_lower": 0, "joint_isolation_upper": 35,
                             "unknown_population": 35}.items():
            near(incomplete[field], value)
        self.record("incomplete_link_retains_40_75_and_0_35", {"unknown": 35})
        exposure = self.area(summary, ids["exposure"])
        near(exposure["exposed_population_lower"], 75)
        assert exposure["mobile_loss_lower"] is None and exposure["joint_isolation_upper"] is None
        assert exposure["mobile_loss_lower_status"] == "not_applicable"
        self.record("exposure_does_not_assign_service_failure", {"exposed_context": 75, "loss": None})
        exposure_csv = next(r for r in csv_rows(output) if r["scenario_id"] == ids["exposure"])
        assert exposure_csv["mobile_loss_lower"] == "" and exposure_csv["mobile_loss_lower_status"] == "not_applicable"
        self.record("exposure_markdown_and_csv_preserve_bounds_and_not_applicable", {"exposed_context": 75, "csv_loss_status": "not_applicable"})
        power = self.area(summary, ids["power"])
        near(power["mobile_outage_duration_lower_s"], 14400)
        near(power["mobile_outage_duration_upper_s"], 14400)
        near(power["conditional_person_hours_lower"], 300)
        near(power["conditional_person_hours_upper"], 300)
        self.record("shared_backup_window_has_300_conditional_person_hours", {"duration_s": 14400, "person_hours": 300})
        self.record("exact_protocol_privacy_source_rights_and_local_map", {"portable_files": 5, "map_separate": True, "redistribution_granted": False})
        replay = self.run("computed-disaster-replay", job)
        self.verify(replay, bundles)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        assert sha(output / "local-map/map.html") == sha(replay / "local-map/map.html")
        self.record("exact_report_and_map_replay", {"portable_files": 5, "local_map": True})
        vulnerability = Path(handoff["vulnerability"])
        vout = self.run("vulnerability-report", self.job([vulnerability]))
        vs, _ = self.verify(vout, [vulnerability])
        values = [r for s in vs["scenarios"] for r in s["per_area"]]
        assert any(r["vulnerability_union_lower"] == 30 and r["vulnerability_union_upper"] == 40 for r in values)
        assert not any(r["vulnerability_union_upper"] == 50 for r in values)
        self.record("overlapping_vulnerability_union_is_30_40_not_50", {"lower": 30, "upper": 40})
        shuffled = Path(handoff["shuffled"])
        sout = self.run("shuffled-report", self.job([shuffled]))
        ss, _ = self.verify(sout, [shuffled])
        shuffled_row = ss["scenarios"][0]["per_area"][0]
        # Permutation changes dependency bytes and their receipt hash. Preserve
        # each exact receipt while comparing the scientific row independently.
        for reported, producer_bundle in [(known, bundles[0]), (shuffled_row, shuffled)]:
            producer_manifest, producer_job, _ = self.producer(producer_bundle)
            produced = [r for r in read(producer_bundle)["tables"]["isolation_scenario"]["rows"]
                        if r["run_id"] == producer_manifest["run_id"]
                        and all(r[k] == reported[k] for k in ("area_type", "area_code", "geography_version", "vulnerability_stratum"))]
            assert len(produced) == 1
            receipt_id = reported["facility_receipt_id"]
            assert receipt_id == produced[0]["facility_receipt_id"]
            assert reported["facility_versions"] == produced[0]["facility_versions"]
            assert any(d["sha256"] == receipt_id and sha(d["path"]) == receipt_id
                       for d in producer_job["dependencies"])
        provenance = {"scenario_id", "facility_receipt_id"}
        assert {k:v for k,v in shuffled_row.items() if k not in provenance} == {k:v for k,v in known.items() if k not in provenance}
        self.record("shuffled_producer_retains_sorted_scientific_metrics", {"same_area_measures": True, "exact_facility_receipts_preserved": True})
        wrong = copy.deepcopy(job); wrong["parameters"]["baseline_scenario_id"] = "absent"
        self.run("absent-baseline-rejected", wrong, "baseline scenario was not selected")
        wrong = copy.deepcopy(job); wrong["parameters"]["analysis_run_ids"].append(wrong["parameters"]["analysis_run_ids"][0])
        self.run("duplicate-producer-rejected", wrong, "duplicate selected disaster analysis run")
        wrong = copy.deepcopy(job); wrong["assets"] = []
        self.run("missing-protocol-rejected", wrong, "exactly one protocol asset")
        wrong = copy.deepcopy(job)
        protocol = read(wrong["assets"][0]["path"]); protocol["created_at"] = "2026-01-01T00:00:00Z"
        changed = self.work / "sources/different-protocol.json"; save(changed, protocol)
        asset = wrong["assets"][0]; asset["path"] = str(changed)
        asset["receipt"].update(source_release_id="disaster-report-protocol-mutation", source_id="disaster-report-protocol-mutation", asset_uri=str(changed), sha256=sha(changed))
        self.run("different-protocol-rejected", wrong, "protocol hash or identity mismatch")
        for field, value, name in [("export_geometry", True, "geometry-export-option-rejected"),
                                   ("sum_overlapping_strata", True, "overlapping-strata-sum-option-rejected"),
                                   ("empirically_validated", True, "unverified-scientific-upgrade-rejected"),
                                   ("output_licence_url", "https://creativecommons.org/publicdomain/zero/1.0/", "rights-upgrade-option-rejected")]:
            wrong = copy.deepcopy(job); wrong["parameters"][field] = value
            self.run(name, wrong, "unknown field")
        ancestor = next(r["run_id"] for r in read(bundles[0])["tables"]["run_manifest"]["rows"] if r["command"] == "dhe run canonical-table --offline")
        wrong = self.job(bundles[:1]); wrong["parameters"]["analysis_run_ids"] = [ancestor]
        self.run("authored-canonical-bundle-is-not-analysis", wrong, "exact disaster-analyse producer")
        copied = self.work / "tampered-producer"
        shutil.copytree(bundles[0].parent, copied)
        evidence = read(copied / "disaster-origin-evidence.json")
        evidence["origins"][0]["population"] = 999
        save(copied / "disaster-origin-evidence.json", evidence)
        wrong = self.job(bundles[:1]); wrong["dependencies"] = [{"path": str(copied / "bundle.json"), "sha256": sha(copied / "bundle.json")}]
        self.run("tampered-origin-evidence-rejected", wrong, "checksum mismatch")
        if handoff.get("missing_population"):
            missing = Path(handoff["missing_population"])
            mout = self.run("missing-population-report", self.job([missing]))
            ms, _ = self.verify(mout, [missing])
            row = ms["scenarios"][0]["per_area"][0]
            # The native source count is unknown, so all three weighted origins
            # are unknown. Nulling one weighted origin of a known source count
            # would violate the inherited population contract.
            assert row["scenario_population"] is None
            assert row["unknown_population_origins"] == 3
            near(row["partial_known_population"], 0)
            assert row["evidence_mode"] == "conditional_infrastructure_scenario"
            for field in ("mobile_loss_lower", "mobile_loss_upper", "ground_route_loss_lower",
                          "ground_route_loss_upper", "joint_isolation_lower", "joint_isolation_upper",
                          "mean_route_change_s"):
                assert row[field] is None and row[field + "_status"] == "unknown"
            for field in ("mobile_outage_duration_lower_s", "mobile_outage_duration_upper_s",
                          "conditional_person_hours_lower", "conditional_person_hours_upper"):
                assert row[field] is None and row[field + "_status"] == "not_applicable"
            self.record("missing_population_preserves_partial_mass_only", {
                "total": None, "partial": 0, "unknown_population_origins": 3,
                "applicable_loss_status": "unknown", "unassessed_duration_status": "not_applicable"})
            missing_csv = csv_rows(mout)[0]
            assert missing_csv["scenario_population"] == "" and missing_csv["scenario_population_status"] == "unknown"
            assert missing_csv["mobile_loss_lower"] == "" and missing_csv["mobile_loss_lower_status"] == "unknown"
            assert missing_csv["conditional_person_hours_lower"] == "" and missing_csv["conditional_person_hours_lower_status"] == "not_applicable"
            near(float(missing_csv["partial_known_population"]), 0)
            assert int(missing_csv["unknown_population_origins"]) == 3
            self.record("csv_distinguishes_unknown_mass_from_unassessed_duration", {
                "partial_known_population": 0, "unknown_population_origins": 3,
                "mobile_loss_status": "unknown", "person_hours_status": "not_applicable"})
        return output

    def public(self, bundle):
        bundles = [Path(bundle)]
        job = self.job(bundles)
        output = self.run("bounded-public-disaster-report", job, alias=True)
        summary, manifest = self.verify(output, bundles)
        assert summary["source_admission_summaries"]
        admission = next(a["summary"] for a in summary["source_admission_summaries"] if a["summary"]["source_feature_count"] == 19)
        assert admission["admitted_feature_count"] == 15 and admission["excluded_feature_count"] == 4
        assert admission["incident_identity"] == "source_feature_proxy"
        assert any(s["redistribution_status"] == "conditional" for s in manifest["source_licence_report"]["sources"])
        self.record("public_source_19_15_4_feature_proxy_and_local_only", {"original": 19, "admitted": 15, "excluded": 4, "observed_outage_validation": False})
        areas = summary["scenarios"][0]["per_area"]
        assert sorted(r["scenario_population"] for r in areas) == [0, 94]
        for row in areas:
            near(row["exposed_population_lower"], 0)
            near(row["exposed_population_upper"], 0)
            assert row["mobile_loss_lower"] is None and row["mobile_loss_lower_status"] == "not_applicable"
            markdown_exposure(output, row)
        support = summary["scenarios"][0]["asset_exposure_support"]
        assert support["object_count"] == 117 and support["selected_feature_count"] == 15
        for asset_type, expected in {"care_origin": 2, "facility": 5, "road_edge": 110}.items():
            count = support["by_asset_type"][asset_type]
            assert count["object_count"] == count["no_geometric_intersection_count"] == count["exposure_negative_count"] == expected
            assert count["geometric_intersection_count"] == count["unknown_geometry_count"] == count["exposure_positive_count"] == count["exposure_unknown_count"] == 0
        self.record("public_zero_exposure_is_visible_with_117_selected_objects", {
            "population_support": [0, 94], "exposure_bounds": [0, 0], "objects": 117, "features": 15,
            "geometric_intersections": 0, "new_loss_status": "not_applicable"})
        replay = self.run("bounded-public-disaster-replay", job)
        self.verify(replay, bundles)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("public_aggregate_exact_replay", {"portable_files": 5})
        return output

    def finish(self):
        value = {"status": "passed", "checks_passed": len(self.checks), "checks": self.checks,
                 "binary": str(self.binary), "binary_sha256": self.binary_sha256,
                 "runtime_sha256": sha(self.runtime), "expected_clean_commit": self.expected_commit,
                 "scientific_review_state": STATE, "scope": "Actual local report CLI on computed scenario producers, with verified private evidence and independent aggregate arithmetic. No source acquisition, publication or empirical outage validation."}
        save(self.work / "qualification.json", value)
        print(json.dumps({"status": "passed", "checks_passed": len(self.checks)}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--public-bundle", type=Path)
    parser.add_argument("--existing-binary", action="store_true")
    parser.add_argument("--expected-commit")
    args = parser.parse_args()
    if not args.handoff and not args.public_bundle:
        parser.error("a computed handoff or public analysis is required")
    q = Qualification(args.repo, args.binary, args.runtime, args.work_dir, args.existing_binary, args.expected_commit)
    try:
        if args.handoff: q.synthetic(args.handoff)
        if args.public_bundle: q.public(args.public_bundle)
        q.finish()
    except Exception as error:
        save(q.work / "failure.json", {"status": "failed", "checks_passed": len(q.checks), "binary_sha256": q.binary_sha256, "error": str(error)})
        raise


if __name__ == "__main__":
    main()
