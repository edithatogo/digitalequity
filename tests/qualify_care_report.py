#!/usr/bin/env python3
"""Qualify the actual local care-report CLI and portable export boundary.

Authored aggregate rows establish reporting oracles, not computed access claims.
Optional computed bundles exercise the protocol-bound access/report handoff.
No source acquisition or remote publication occurs in this driver.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
from pathlib import Path

from qualify_connectivity_report import (
    Qualification as ReportQualification, ROOT, NC_SA, CC0, read, save, sha, literal,
)


class Qualification(ReportQualification):
    def __init__(self, binary, runtime, output, existing_binary=False):
        if not existing_binary:
            super().__init__(binary, runtime, output)
            return
        # A frozen executable may already be retained in the qualification root.
        # Its actual bytes are hashed in every receipt; no mutable build is made.
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        for name in ("jobs", "sources", "failed-candidates"):
            (self.output / name).mkdir()
        self.binary = binary.resolve()
        self.checks = []

    def run(self, name, job, error=None, alias=False):
        path = self.output / "jobs" / (name + ".json")
        save(path, job)
        output = self.output / name
        command = ["care", "report"] if alias else ["run"]
        proc = self.invoke([*command, "--job", str(path), "--output", str(output)])
        path.with_suffix(".stdout").write_text(proc.stdout)
        path.with_suffix(".stderr").write_text(proc.stderr)
        if error:
            assert proc.returncode != 0 and error in proc.stderr, (name, proc.returncode, proc.stderr)
            assert not output.exists(), "Rejected report must not publish partial output"
            save(self.output / "failed-candidates" / (name + ".json"), {
                "candidate": name, "status": "rejected", "job_sha256": sha(path),
                "expected_reason": error, "stderr": proc.stderr, "partial_output": False,
            })
            self.record(name, {"reason": error, "partial_output": False})
            return None
        assert proc.returncode == 0, (name, proc.stderr)
        assert json.loads(proc.stdout)["status"] == "passed"
        return output

    def canonical(self, name, table, rows, dependencies=(), licence=CC0, redistribution="permitted"):
        asset = self.source(name, rows, licence, redistribution)
        job = {"operation": "canonical-table", "assets": [asset], "dependencies": list(dependencies),
               "parameters": {"table": table}}
        output = self.run(name + "-canonical", job)
        return {"path": str(output / "bundle.json"), "sha256": sha(output / "bundle.json")}

    def report_job(self, dependencies, geometry=False, licence=None, purpose="local_review"):
        return {"operation": "care-report", "assets": [], "dependencies": dependencies,
                "parameters": {"title": "Bounded hospital care-access report",
                               "research_question": "Which population support has joint predicted travel and coverage concern?",
                               "population": "Declared synthetic or admitted reporting-area population support; no patients",
                               "period": "Actual source periods and scenario dates retained below",
                               "export_geometry": geometry, "use_scope": purpose, "output_licence_url": licence}}

    def verify(self, output, geometry=False):
        proc = self.invoke(["manifest", "verify", "--input", str(output / "manifest.json")])
        assert proc.returncode == 0, proc.stderr
        report = output / "report"
        manifest = read(report / "manifest.json")
        assert manifest["geometry_included"] is geometry and manifest["network_mode"] == "offline"
        assert manifest["executable_sha256"] == sha(self.binary)
        names = {"report.md", "care-access.csv", "source-licences.json"}
        if geometry:
            names.add("care-access.parquet")
        assert {x["path"] for x in manifest["files"]} == names
        assert {p.name for p in report.iterdir()} == names | {"manifest.json"}
        for item in manifest["files"]:
            assert sha(report / item["path"]) == item["sha256"]
        with (report / "care-access.csv").open(newline="") as stream:
            reader = csv.DictReader(stream)
            fields = set(reader.fieldnames)
            rows = list(reader)
        assert len(rows) == manifest["row_count"]
        assert not fields.intersection({"origin_id", "geometry", "patient_id", "raw_latitude", "raw_longitude"})
        assert fields.issuperset({"run_id", "source_release_id", "unknown_population", "unreachable_population",
                                  "finite_route_evaluable_population", "joint_evaluable_population", "total_population",
                                  "population_basis", "reference_period", "population_status", "joint_fraction_total_status"})
        assert manifest["source_run_ids"] and manifest["analysis_runs"] and manifest["lineage_runs"]
        assert all(x["source_sha256"] and x["terms_sha256"] and x["attribution"]
                   for x in manifest["source_licence_report"]["sources"])
        assert all(x["sha256"] and x["terms_sha256"] for x in manifest["source_vintages"])
        outer = read(output / "manifest.json")
        assert any(x["path"] == "report/manifest.json" for x in outer["parameters"]["artifact_files"])
        canonical = read(output / "bundle.json")["tables"]["care_access"]["rows"]
        assert {r["run_id"] for r in rows} == {r["run_id"] for r in canonical}
        assert outer["run_id"] not in {r["run_id"] for r in rows}, "The report must preserve the producing access run"
        return rows, manifest

    def geometry(self, output, expected_rows):
        path = output / "report/care-access.parquet"
        assert self.native("SELECT type FROM parquet_schema(" + literal(path) + ") WHERE name='geometry';") == [{"type": "BYTE_ARRAY"}]
        metadata = self.native("SELECT decode(value) AS v FROM parquet_kv_metadata(" + literal(path) + ") WHERE decode(key)='geo';")
        geo = json.loads(metadata[0]["v"])
        assert geo["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        assert geo["columns"]["geometry"]["geometry_types"] == ["MultiPolygon"]
        data = self.native("SELECT count(*) AS n, count(*) FILTER (WHERE geometry IS NOT NULL AND (NOT ST_IsValid(geometry) OR ST_IsEmpty(geometry))) AS bad FROM read_parquet(" + literal(path) + ");")
        assert data == [{"n": expected_rows, "bad": 0}], data

    def synthetic(self):
        template = copy.deepcopy(read(ROOT / "fixtures/care/minimal.json")["tables"]["care_access"]["rows"][0])
        template["coverage_source_release_id"] = None
        area = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/area.json")[0])
        area.update(area_type=template["area_type"], area_code=template["area_code"],
                    geography_version=template["geography_version"], geometry=template["geometry"], valid_to=None)
        boundary = self.canonical("care_report_area", "area", [area])
        aggregate = self.canonical("care_report_aggregate", "care_access", [template], [boundary])
        job = self.report_job([aggregate])
        # Omit defaults to qualify the actual default boundary, not just explicit values.
        for key in ("use_scope", "export_geometry", "output_licence_url"):
            del job["parameters"][key]
        output = self.run("local-default-report", job, alias=True)
        rows, manifest = self.verify(output)
        row, = rows
        assert [float(row[k]) for k in ("joint_flagged_population", "finite_route_evaluable_population", "joint_evaluable_population", "total_population", "unknown_population")] == [50, 90, 90, 120, 30]
        assert abs(float(row["joint_fraction_evaluable"]) - 50 / 90) < 1e-12
        assert abs(float(row["joint_fraction_total"]) - 50 / 120) < 1e-12
        assert row["area_code"] == "00123"
        assert manifest["source_licence_report"]["use_scope"] == "local_review"
        assert manifest["source_licence_report"]["output_licence_url"] is None
        assert not manifest["analysis_runs"][0]["qualified_method"]
        assert manifest["threshold_comparison"]["status"] == "unavailable_no_qualified_threshold_pairs"
        markdown = (output / "report/report.md").read_text()
        for phrase in ("local unqualified", "hospital selection is bounded", "GP, pharmacy", "not_marked_closed", "Clinical capability",
                       "Observed-data uncertainty", "Source incompleteness", "Model sensitivity", "can overlap", "patient flows", "absence of evaluable evidence"):
            assert phrase in markdown, phrase
        self.record("local_defaults_preserve_denominators_producer_and_unqualified_method", {"flagged": 50, "finite": 90, "joint": 90, "total": 120, "unknown": 30})
        self.record("portable_allowlist_preserves_source_vintages_and_excludes_point_records", {"files": 4, "all_hashes_verified": True})
        replay = self.run("local-default-replay", job)
        self.verify(replay)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("identical_report_replay_preserves_all_portable_hashes", {"files": 4})

        special = []
        unreachable = copy.deepcopy(template)
        unreachable.update(access_id="unreachable", scenario_id="unreachable", total_population=130.0,
                           unreachable_population=10.0, joint_fraction_total=50 / 130)
        special.append(unreachable)
        null = copy.deepcopy(template)
        null.update(access_id="missing-population", scenario_id="missing-population", population_status="suppressed",
                    unknown_population_origins=1, joint_fraction_evaluable=None, joint_fraction_evaluable_status="unknown",
                    joint_fraction_total=None, joint_fraction_total_status="unknown")
        values = read(ROOT / "contracts/track-02/0.1.0/catalogue.json")["tables"]["care_access"]["measures"]
        for measure in values:
            if measure["status"] == "population_status":
                null[measure["value"]] = None
        special.append(null)
        zero = copy.deepcopy(template)
        zero.update(access_id="zero-population", scenario_id="zero-population", joint_fraction_evaluable=None,
                    joint_fraction_evaluable_status="not_applicable", joint_fraction_total=None, joint_fraction_total_status="not_applicable")
        for measure in values:
            if measure["status"] == "population_status":
                zero[measure["value"]] = 0.0
        special.append(zero)
        mixed = self.canonical("care_report_special", "care_access", special, [boundary])
        mixed_output = self.run("explicit-zero-suppressed-unreachable", self.report_job([mixed]))
        rows, _ = self.verify(mixed_output)
        values = {r["access_id"]: r for r in rows}
        assert float(values["unreachable"]["unreachable_population"]) == 10
        assert float(values["unreachable"]["unknown_population"]) == 30
        assert values["missing-population"]["total_population"] == ""
        assert values["missing-population"]["population_status"] == "suppressed"
        assert values["zero-population"]["joint_fraction_total"] == ""
        assert values["zero-population"]["joint_fraction_total_status"] == "not_applicable"
        self.record("unknown_suppressed_zero_and_unreachable_remain_distinct", {"unreachable": 10, "unknown": 30, "suppressed_total": None, "zero_denominator_fraction": None})

        spatial = self.run("cc0-geometry", self.report_job([aggregate], True, CC0, "permitted_redistribution"))
        self.verify(spatial, True)
        self.geometry(spatial, 1)
        self.record("optional_allowed_area_geometry_is_actual_7844_geoparquet", {"rows": 1, "physical_geometry": "BYTE_ARRAY"})
        restricted = self.canonical("care_report_nc_sa", "care_access", [template], [boundary], NC_SA, "conditional")
        numeric = self.run("noncommercial-numeric", self.report_job([restricted], False, NC_SA, "noncommercial_research"))
        _, rights = self.verify(numeric)
        assert rights["source_licence_report"]["decision"] == "permitted_for_declared_use"
        assert any(x["redistribution_status"] == "conditional" for x in rights["source_licence_report"]["sources"])
        self.record("conditional_numeric_export_retains_noncommercial_sharealike", {"output_licence": NC_SA})
        self.run("numeric-rights-cannot-be-upgraded", self.report_job([restricted], False, CC0, "permitted_redistribution"), "CC BY-NC-SA exports require")
        unknown = self.canonical("care_report_unknown_rights", "care_access", [template], [boundary], "https://example.invalid/source-terms", "conditional")
        local = self.run("conditional-source-local-report", self.report_job([unknown]))
        _, rights = self.verify(local)
        assert rights["source_licence_report"]["decision"] == "local_report_no_redistribution_permission"
        self.record("unqualified_source_redistribution_keeps_local_report_only", {"geometry": False, "output_licence": None})
        self.run("unknown-terms-numeric-export-blocked", self.report_job([unknown], False, CC0, "permitted_redistribution"), "not qualified for redistribution")
        self.run("local-review-cannot-grant-output-licence", self.report_job([aggregate], False, CC0), "local report cannot grant")
        self.run("geometry-requires-declared-rights", self.report_job([aggregate], True), "geometry export requires")
        extra = self.report_job([aggregate])
        extra["parameters"]["invented_precision"] = True
        self.run("unknown-report-option", extra, "unknown field")
        mismatch = self.report_job([aggregate])
        mismatch["operation"] = "assemble-foundation"
        self.run("alias-operation-mismatch", mismatch, "job operation does not match selected command", alias=True)
        injected = copy.deepcopy(template)
        injected.update(access_id="literal-text", scenario_id="\n=1+1")
        injection = self.canonical("care_report_formula", "care_access", [injected], [boundary])
        escaped = self.run("literal-csv-text", self.report_job([injection]))
        rows, _ = self.verify(escaped)
        assert rows[0]["scenario_id"] == "'\n=1+1"
        original = read(escaped / "bundle.json")["tables"]["care_access"]["rows"][0]
        assert original["scenario_id"] == "\n=1+1"
        self.record("csv_control_prefix_is_literal_without_changing_canonical_values", {"prefix": "apostrophe", "canonical_preserved": True})

    def computed(self, bundles, oracle=False):
        dependencies = [{"path": str(Path(p).resolve()), "sha256": sha(p)} for p in bundles]
        job = self.report_job(dependencies)
        output = self.run("computed-local-report", job, alias=True)
        rows, manifest = self.verify(output)
        assert all(r["qualified_method"] for r in manifest["analysis_runs"]), manifest["analysis_runs"]
        assert manifest["threshold_comparison"]["checks"], manifest["threshold_comparison"]
        if oracle:
            checks = manifest["threshold_comparison"]["checks"]
            assert any(c["lower_threshold_joint_flagged_population"] == 50 and c["higher_threshold_joint_flagged_population"] == 20
                       and c["unknown_population"] == 30 and c["status"] == "passed" for c in checks), checks
        assert all(r["scientific_settings"]["facility_versions"] for r in manifest["analysis_runs"])
        assert manifest["selected_facility_attributes"]
        assert all("geometry" not in facility and "source_location_id" not in facility
                   for facility in manifest["selected_facility_attributes"])
        self.record("computed_access_handoff_binds_method_inputs_and_threshold_comparison", {"rows": len(rows), "comparisons": len(manifest["threshold_comparison"]["checks"]),
                                                                                           "status": manifest["threshold_comparison"]["status"]})
        replay = self.run("computed-local-replay", job)
        self.verify(replay)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("computed_report_exact_replay_and_all_hashes", {"files": 4, "source_count": len(manifest["source_vintages"])})
        return output

    def finish(self):
        receipt = {"status": "passed", "checks_passed": len(self.checks), "checks": self.checks,
                   "binary": str(self.binary), "binary_sha256": sha(self.binary), "runtime": str(self.runtime),
                   "runtime_sha256": sha(self.runtime), "publication_performed": False}
        save(self.output / "qualification.json", receipt)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--analysis-bundle", type=Path, action="append", default=[])
    parser.add_argument("--computed-oracle", action="store_true")
    parser.add_argument("--computed-only", action="store_true")
    parser.add_argument("--existing-binary", action="store_true",
                        help="Reference an already retained immutable executable instead of copying it")
    args = parser.parse_args()
    q = Qualification(args.binary, args.runtime, args.output, args.existing_binary)
    if not args.computed_only:
        q.synthetic()
    if args.analysis_bundle:
        q.computed(args.analysis_bundle, args.computed_oracle)
    assert q.checks, "No qualification stage selected"
    print(json.dumps(q.finish()), flush=True)


if __name__ == "__main__":
    main()
