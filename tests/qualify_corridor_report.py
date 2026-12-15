#!/usr/bin/env python3
"""Qualify the actual aggregate corridor report against computed producers.

This consumes the analysis driver's frozen handoff; it does not fabricate an
analysis manifest, acquire data, reroute roads or claim scientific validation.
All outputs and negative-case receipts belong in a fresh external work directory.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
from pathlib import Path
import signal
import shutil
import struct
import subprocess
import time

from qualify_connectivity_report import ROOT, read, save, sha

STATE = "descriptive_fixture_and_bounded_source_qualified_pending_external_scientific_review"
FORBIDDEN = {
    "source_crash_id", "crash_key", "matched_crash_refs", "source_coordinates",
    "geometry", "origin_id", "route_origin_id", "corridor_id", "segment_id",
    "parent_edge_id", "parent_edge_aliases", "raw_record", "facility_point",
    "latitude", "longitude", "coordinates", "edge_ids", "coverage_feature_id",
}


def all_keys(value):
    if isinstance(value, dict):
        return set(value).union(*(all_keys(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(item) for item in value))
    return set()


def near(actual, expected, tolerance=.02):
    assert actual is not None and abs(actual - expected) <= tolerance, (actual, expected)


class Qualification:
    def __init__(self, binary, runtime, work, existing_binary=False, expected_commit=None):
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=False)
        for name in ("jobs", "sources", "failed-candidates", "invocations"):
            (self.work / name).mkdir()
        self.runtime = Path(runtime).resolve()
        self.binary = Path(binary).resolve()
        if not existing_binary:
            frozen = self.work / "dhe-under-test"
            shutil.copy2(self.binary, frozen)
            self.binary = frozen
        self.binary_sha256 = sha(self.binary)
        self.expected_commit = expected_commit
        self.checks = []
        self.invocation_count = 0
        self.last_invocation_receipt = None

    def record(self, case, detail):
        item = {"case": case, "status": "passed", "detail": detail}
        self.checks.append(item)
        print(json.dumps(item), flush=True)

    def invoke(self, args):
        assert sha(self.binary) == self.binary_sha256, "Frozen executable changed"
        self.invocation_count += 1
        stem = self.work / "invocations" / f"{self.invocation_count:04d}"
        command = [str(self.binary), "--runtime", str(self.runtime), "--offline", *args]
        self.last_invocation_receipt = str(stem.with_suffix(".json"))
        receipt = {"status": "running", "command": command, "binary_sha256": self.binary_sha256,
                   "returncode": None, "signal_number": None, "signal_name": None,
                   "stdout_path": str(stem.with_suffix(".stdout")), "stderr_path": str(stem.with_suffix(".stderr"))}
        save(self.last_invocation_receipt, receipt)
        started = time.monotonic()
        try:
            result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        except OSError as error:
            stem.with_suffix(".stdout").write_text("")
            stem.with_suffix(".stderr").write_text(str(error))
            receipt.update({"status": "launch_failed", "elapsed_s": time.monotonic() - started, "error": str(error)})
            save(self.last_invocation_receipt, receipt)
            raise
        stem.with_suffix(".stdout").write_text(result.stdout)
        stem.with_suffix(".stderr").write_text(result.stderr)
        signal_number = -result.returncode if result.returncode < 0 else None
        try:
            signal_name = signal.Signals(signal_number).name if signal_number is not None else None
        except ValueError:
            signal_name = f"UNKNOWN_SIGNAL_{signal_number}"
        receipt.update({"status": "exited", "elapsed_s": time.monotonic() - started,
                        "returncode": result.returncode, "signal_number": signal_number,
                        "signal_name": signal_name,
                        "stdout_sha256": sha(stem.with_suffix(".stdout")),
                        "stderr_sha256": sha(stem.with_suffix(".stderr"))})
        save(self.last_invocation_receipt, receipt)
        return result

    def run(self, name, job, error=None, alias=False):
        path = self.work / "jobs" / (name + ".json")
        save(path, job)
        output = self.work / name
        command = ["corridor", "report"] if alias else ["run"]
        result = self.invoke([*command, "--job", str(path), "--output", str(output)])
        path.with_suffix(".stdout").write_text(result.stdout)
        path.with_suffix(".stderr").write_text(result.stderr)
        if error is not None:
            assert result.returncode != 0 and error in result.stderr, (name, result.returncode, result.stderr)
            assert not output.exists(), "Rejected report published partial output"
            save(self.work / "failed-candidates" / (name + ".json"), {
                "case": name, "status": "rejected", "expected_reason": error,
                "job_sha256": sha(path), "stderr": result.stderr, "partial_output": False,
            })
            self.record(name, {"expected_reason": error, "partial_output": False})
            return None
        assert result.returncode == 0, (name, result.returncode, result.stderr, self.last_invocation_receipt)
        assert json.loads(result.stdout)["status"] == "passed"
        return output

    @staticmethod
    def producer(bundle):
        bundle = Path(bundle).resolve()
        manifest = read(bundle.parent / "manifest.json")
        assert manifest["command"] == "dhe run corridor-analyse --offline"
        original = read(bundle.parent / "job.original.json")
        protocol = next(a for a in original["assets"] if a["role"] == "protocol")
        assert sha(protocol["path"]) == protocol["receipt"]["sha256"]
        return manifest, original, protocol

    def job(self, bundles, baseline=None):
        producers = [self.producer(path) for path in bundles]
        protocol = copy.deepcopy(producers[0][2])
        assert all(p[2]["receipt"]["sha256"] == protocol["receipt"]["sha256"] for p in producers)
        baseline = baseline or producers[0][0]["parameters"]["scenario_id"]
        return {"operation": "corridor-report", "assets": [protocol],
                "dependencies": [{"path": str(Path(path).resolve()), "sha256": sha(path)} for path in bundles],
                "parameters": {"analysis_run_ids": [p[0]["run_id"] for p in producers],
                               "baseline_scenario_id": baseline, "report_title": "Bounded emergency-corridor research"}}

    def unused_road_dependencies(self):
        """Authored source-only rows, with real local source/terms receipts.

        These are not analysis manifests. The original computed producers remain
        unchanged; the extra road has no corridor reference and should be pruned
        only after full native geometry and cross-dependency identity checks.
        """
        fixture = read(ROOT / "fixtures/corridor/minimal.json")
        row = copy.deepcopy(fixture["tables"]["road_edge"]["rows"][0])
        row.update(source_release_id="corridor_report_unused_road_guard",
                   run_id=None, graph_version="SYN-REPORT-UNUSED-GRAPH", edge_id="UNUSED-REPORT-ROAD")
        conflicting = copy.deepcopy(row)
        conflicting["surface"] = "gravel"
        invalid = copy.deepcopy(row)
        # A well-formed 2D LineString WKB with two identical finite points.
        # Its native topology is invalid, while its row/header/CRS remain valid.
        invalid["geometry"] = struct.pack("<BIIdddd", 1, 2, 2, 145.0, -16.0, 145.0, -16.0).hex()
        path = self.work / "sources" / "unused-road-source-and-terms.json"
        save(path, {"purpose": "Project-authored synthetic admission-boundary controls",
                    "licence": "CC0 1.0 Universal", "attribution": "Project-authored synthetic road controls; not empirical evidence.",
                    "variants": {"valid": row, "invalid_geometry": invalid, "conflicting_identity": conflicting}})
        source = copy.deepcopy(fixture["tables"]["source_release"]["rows"][0])
        source.update(source_release_id="corridor_report_unused_road_guard", source_id="project_report_unused_road",
                      asset_uri=str(path), release_label="corridor_report_unused_road_guard", sha256=sha(path), terms_sha256=sha(path),
                      attribution="Project-authored synthetic road controls; not empirical evidence.")
        dependencies = {}
        for name, candidate in (("valid", row), ("invalid_geometry", invalid), ("conflicting_identity", conflicting)):
            bundle = {"schema_version": "0.1.0", "bundle_kind": "canonical", "tables": {
                "source_release": {"rows": [source]},
                "road_edge": {"rows": [candidate], "geo": fixture["tables"]["road_edge"]["geo"]},
            }}
            target = self.work / "sources" / f"unused-road-{name}.bundle.json"
            save(target, bundle)
            dependencies[name] = {"path": str(target), "sha256": sha(target)}
        return dependencies

    def verify(self, output, bundles):
        result = self.invoke(["manifest", "verify", "--input", str(output / "manifest.json")])
        assert result.returncode == 0, (result.returncode, result.stderr, self.last_invocation_receipt)
        outer = read(output / "manifest.json")
        portable = output / "report"
        manifest = read(portable / "manifest.json")
        summary = read(portable / "summary.json")
        expected = {"report.md", "summary.json", "sensitivity.csv", "source-licences.json"}
        assert {r["path"] for r in manifest["files"]} == expected
        assert {p.name for p in portable.iterdir()} == expected | {"manifest.json"}
        assert manifest["executable_sha256"] == self.binary_sha256
        assert manifest["network_mode"] == "offline" and manifest["geometry_included"] is False
        assert manifest["scientific_review_state"] == STATE and summary["scientific_review_state"] == STATE
        assert manifest["publication_performed"] is False and summary["publication_performed"] is False
        projection = outer["parameters"]["dependency_projection"]
        assert projection == summary["canonical_dependency_admission"] == manifest["canonical_dependency_admission"]
        assert projection["policy"] == "corridor_report_road_inventory_projection_v1"
        for field in ("full_producer_bundles_verified", "full_native_geometry_checked_before_projection",
                      "all_road_identity_conflicts_checked", "non_road_tables_unchanged", "original_bundle_bytes_preserved"):
            assert projection[field] is True
        for admitted in projection["dependencies"]:
            assert admitted["source_row_count"] == admitted["retained_row_count"] + admitted["discarded_row_count"]
        if self.expected_commit:
            assert manifest["code_commit"] == outer["code_commit"] == self.expected_commit
            assert manifest["build_source_dirty"] is False and outer["parameters"]["build_source_dirty"] is False
        for item in manifest["files"]:
            assert sha(portable / item["path"]) == item["sha256"]
        assert any(r["path"] == "report/manifest.json" for r in outer["parameters"]["artifact_files"])
        rights = manifest["source_licence_report"]
        assert rights["decision"] == "local_report_no_redistribution_permission"
        assert rights["use_scope"] == "local_review" and rights["output_licence_url"] is None
        assert all(r["source_sha256"] and r["terms_sha256"] and r["attribution"] for r in rights["sources"])
        assert all(r["sha256"] and r["terms_sha256"] for r in summary["source_vintages"])
        assert not (all_keys(summary) & FORBIDDEN), sorted(all_keys(summary) & FORBIDDEN)
        assert not (all_keys(manifest) & FORBIDDEN), sorted(all_keys(manifest) & FORBIDDEN)
        with (portable / "sensitivity.csv").open(newline="") as stream:
            reader = csv.DictReader(stream)
            fields = set(reader.fieldnames)
            csv_rows = list(reader)
        assert not fields & FORBIDDEN
        assert len(csv_rows) == len(summary["scenarios"]) == manifest["scenario_count"]
        content = "\n".join(p.read_text() for p in portable.iterdir())
        for path in bundles:
            tables = read(path)["tables"]
            for table in ("crash_event", "facility"):
                for row in tables.get(table, {}).get("rows", []):
                    if row.get("geometry"):
                        assert row["geometry"] not in content, "Raw point WKB escaped the aggregate boundary"
        return summary, manifest, csv_rows

    def synthetic(self, handoff):
        handoff = read(handoff)
        bundles = [Path(handoff["baseline"]), Path(handoff["sixty_five"])]
        job = self.job(bundles)
        road_controls = self.unused_road_dependencies()
        job["dependencies"].append(road_controls["valid"])
        output = self.run("computed-corridor-report", job, alias=True)
        summary, manifest, csv_rows = self.verify(output, bundles)
        extra = next(r for r in summary["canonical_dependency_admission"]["dependencies"]
                     if r["dependency_bundle_sha256"] == road_controls["valid"]["sha256"])
        assert extra["source_row_count"] == extra["discarded_row_count"] == 1 and extra["retained_row_count"] == 0
        canonical = read(output / "bundle.json")
        assert all(r["edge_id"] != "UNUSED-REPORT-ROAD" for r in canonical["tables"]["road_edge"]["rows"])
        required = {(r["graph_version"], alias) for r in canonical["tables"]["corridor_risk"]["rows"]
                    for alias in [r["parent_edge_id"], *r["parent_edge_aliases"]]}
        assert required == {(r["graph_version"], r["edge_id"]) for r in canonical["tables"]["road_edge"]["rows"]}
        baseline_id = job["parameters"]["baseline_scenario_id"]
        baseline = next(r for r in summary["scenarios"] if r["scenario_id"] == baseline_id)
        higher = next(r for r in summary["scenarios"] if r["scenario_id"] != baseline_id)
        for field, expected in {"length_m": 10000, "covered_length_m": 2000,
                                "uncovered_length_m": 3000, "unknown_length_m": 5000,
                                "no_coverage_lower_length_m": 3000, "no_coverage_upper_length_m": 8000,
                                "no_coverage_over_30min_length_m": 3000,
                                "no_coverage_over_60min_length_m": 0, "unreachable_length_m": 5000}.items():
            near(baseline["summary"][field], expected)
        assert baseline["summary"]["crash_count"] == 2 and baseline["summary"]["fatal_crash_count"] == 1
        assert baseline["summary"]["fatalities"]["value"] == 2
        assert baseline["summary"]["hospitalised_casualties"]["value"] == 1
        near(higher["summary"]["no_coverage_over_30min_length_m"], 3000)
        near(higher["summary"]["no_coverage_over_60min_length_m"], 3000)
        self.record("independent_ten_kilometre_counts_and_30_60_sensitivity", {"baseline_known_gap_m": 3000, "unknown_m": 5000, "fatal_crashes": 1, "fatalities": 2, "sixty_five_gap_m": 3000})
        assert summary["protocol"]["matched_exact_producing_settings"] is True
        assert summary["protocol"]["prospective_preregistration_verified"] is False
        assert higher["comparison_to_baseline"]["same_source_asset_hashes"] is False
        assert higher["comparison_to_baseline"]["same_physical_road_support"] is True
        assert higher["comparison_to_baseline"]["changed_setting_fields"]
        self.record("exact_protocol_retains_different_input_identities", {"same_road_support": True, "same_source_assets": False, "prospective_claim": False})
        for scenario in summary["scenarios"]:
            assert scenario["summary"]["traffic_vehicle_km"] is None
            assert scenario["summary"]["crash_rate_per_million_vehicle_km"] is None
            assert scenario["summary"]["casualty_rate_per_million_vehicle_km"] is None
            assert scenario["source_time_support"]["source_timezone"] == [None]
            assert "may_be_revised" in scenario["source_time_support"]["revision_status"]
            assert scenario["source_time_support"]["unknown_coordinate_accuracy_records"] == 2
            assert scenario["crash_origin_access"]["total_matched_crashes"] == 2
            assert scenario["crash_origin_access"]["unreachable_crashes"] == 1
        self.record("unknown_exposure_source_time_and_separate_crash_access", {"rates": None, "unknown_accuracy": 2, "unreachable_crash_origins": 1})
        assert all(row["traffic_vehicle_km"] == "" for row in csv_rows)
        markdown = (output / "report/report.md").read_text()
        for phrase in ("External scientific review is pending", "local review only", "not a confidence interval",
                       "sent to hospital", "Missing carrier or polygon evidence remains unknown", "ODbL",
                       "RFDS", "Native area population", "not occurrence dates", "No cross-scenario causal"):
            assert phrase in markdown, phrase
        self.record("portable_privacy_source_terms_and_interpretation", {"files": 5, "raw_identifiers_or_points": False, "redistribution_granted": False})
        replay = self.run("computed-corridor-replay", job)
        self.verify(replay, bundles)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("exact_replay_preserves_every_portable_hash", {"files": 5})
        selected_job = self.job(bundles[:1])
        selected = self.run("baseline-only-report", selected_job)
        one, _, _ = self.verify(selected, bundles[:1])
        assert one["protocol"]["reported_scenarios"] == 1
        assert one["protocol"]["not_reported_scenario_ids"] == [higher["scenario_id"]]
        self.record("subset_report_discloses_unreported_frozen_scenario", {"reported": 1, "unreported": 1})
        wrong = copy.deepcopy(selected_job)
        wrong["dependencies"].append(road_controls["invalid_geometry"])
        self.run("discarded-road-invalid-native-geometry-rejected", wrong,
                 "dependency contains invalid or mislabelled canonical geometry")
        wrong = copy.deepcopy(selected_job)
        wrong["dependencies"].extend([road_controls["valid"], road_controls["conflicting_identity"]])
        self.run("discarded-road-conflicting-identity-rejected", wrong,
                 "conflicting dependency or output row in road_edge")
        wrong = copy.deepcopy(job); wrong["parameters"]["baseline_scenario_id"] = "absent"
        self.run("absent-baseline-rejected", wrong, "baseline scenario was not selected")
        wrong = copy.deepcopy(job); wrong["parameters"]["analysis_run_ids"].append(wrong["parameters"]["analysis_run_ids"][0])
        self.run("duplicate-selected-analysis-rejected", wrong, "duplicate selected corridor analysis run")
        original_bundle = read(bundles[0])
        ancestor = next(r["run_id"] for r in original_bundle["tables"]["run_manifest"]["rows"] if r["command"] == "dhe run canonical-table --offline")
        wrong = copy.deepcopy(selected_job); wrong["parameters"]["analysis_run_ids"] = [ancestor]
        self.run("authored-canonical-source-is-not-qualified-analysis", wrong, "exact corridor-analyse producer")
        wrong = copy.deepcopy(job); wrong["parameters"]["export_geometry"] = True
        self.run("raw-geometry-option-rejected", wrong, "unknown field")
        wrong = copy.deepcopy(job); wrong["parameters"]["output_licence_url"] = "https://creativecommons.org/publicdomain/zero/1.0/"
        self.run("rights-upgrade-option-rejected", wrong, "unknown field")
        wrong = copy.deepcopy(job); wrong["assets"] = []
        self.run("missing-protocol-rejected", wrong, "exactly one protocol asset")
        wrong = copy.deepcopy(job)
        protocol = read(wrong["assets"][0]["path"])
        protocol["created_at"] = "2026-05-01T00:00:00Z"
        path = self.work / "sources" / "different-protocol.json"; save(path, protocol)
        asset = wrong["assets"][0]
        asset["path"] = str(path)
        asset["receipt"].update(source_release_id="corridor-report-protocol-mutation", source_id="corridor-report-protocol-mutation", asset_uri=str(path), sha256=sha(path))
        self.run("different-protocol-hash-rejected", wrong, "protocol hash or identity mismatch")
        if handoff.get("ambiguous"):
            ambiguous_bundle = Path(handoff["ambiguous"])
            ambiguous = self.run("ambiguous-crash-visible", self.job([ambiguous_bundle]))
            value, _, _ = self.verify(ambiguous, [ambiguous_bundle])
            matching = value["scenarios"][0]["crash_matching"]
            assert matching["matched_crash_count"] == 0
            assert matching["unmatched_crash_count"] == matching["ambiguous_crash_count"] == 1
            assert "ambiguous: 1" in (ambiguous / "report/report.md").read_text()
            self.record("nonzero_ambiguous_unmatched_counts_visible_without_ids", {"matched": 0, "unmatched_including_ambiguous": 1, "ambiguous": 1})
        self.record("canonical_producer_lineage_and_artifact_hashes_verified", {"analysis_runs": len(manifest["analysis_run_ids"]), "selected_operation": "corridor-analyse"})
        return output

    def public(self, bundle):
        bundles = [Path(bundle)]
        job = self.job(bundles)
        output = self.run("bounded-public-corridor-report", job, alias=True)
        summary, manifest, _ = self.verify(output, bundles)
        source_urls = {row["licence_url"] for row in manifest["source_licence_report"]["sources"]}
        assert any("opendatacommons.org/licenses/odbl" in (url or "") for url in source_urls)
        assert any("creativecommons.org/licenses/by-nd/4.0" in (url or "") for url in source_urls)
        assert any(row["redistribution_status"] == "conditional" for row in manifest["source_licence_report"]["sources"])
        assert summary["source_admission_summaries"]
        self.record("bounded_public_aggregate_keeps_odbl_nd_and_source_omissions", {"scenario_count": 1, "source_count": len(source_urls), "redistribution": "not granted", "source_admission_summaries": len(summary["source_admission_summaries"])})
        replay = self.run("bounded-public-corridor-replay", job)
        self.verify(replay, bundles)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("bounded_public_report_exact_replay", {"files": 5})
        return output

    def finish(self):
        receipt = {"status": "passed", "checks_passed": len(self.checks), "checks": self.checks,
                   "binary": str(self.binary), "binary_sha256": self.binary_sha256,
                   "runtime_sha256": sha(self.runtime), "expected_clean_commit": self.expected_commit,
                   "scientific_review_state": STATE,
                   "scope": "Actual offline report CLI, computed producer lineage and local aggregate artefacts. No source acquisition, routing rerun, publication or external scientific validation."}
        save(self.work / "qualification.json", receipt)
        print(json.dumps({"status": "passed", "checks_passed": len(self.checks)}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--public-bundle", type=Path)
    parser.add_argument("--existing-binary", action="store_true")
    parser.add_argument("--expected-commit")
    args = parser.parse_args()
    if not args.handoff and not args.public_bundle:
        parser.error("a computed analysis handoff or public bundle is required")
    qualification = Qualification(args.binary, args.runtime, args.work_dir, args.existing_binary, args.expected_commit)
    try:
        if args.handoff:
            qualification.synthetic(args.handoff)
        if args.public_bundle:
            qualification.public(args.public_bundle)
        qualification.finish()
    except Exception as error:
        save(qualification.work / "failure.json", {"status": "failed", "checks_passed": len(qualification.checks),
                                                   "binary_sha256": qualification.binary_sha256, "error": str(error),
                                                   "last_invocation_receipt": qualification.last_invocation_receipt})
        raise


if __name__ == "__main__":
    main()
