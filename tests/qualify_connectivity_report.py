#!/usr/bin/env python3
"""Exercise the actual portable-report CLI, export rights and artifact hashes.

Synthetic canonical input rows have independent known values. An optional
comparison bundle also exercises the complete accepted empirical path. No source
acquisition, statistical estimation or remote publication occurs in this driver.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NC_SA = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(text):
    return "'" + str(text).replace("'", "''") + "'"


class Qualification:
    def __init__(self, binary, runtime, output):
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        for name in ("jobs", "sources", "failed-candidates"):
            (self.output / name).mkdir()
        self.binary = self.output / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.checks = []

    def record(self, case, detail):
        item = {"case": case, "status": "passed", "detail": detail}
        self.checks.append(item)
        print(json.dumps(item), flush=True)

    def invoke(self, args):
        return subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", *args],
                              text=True, capture_output=True, cwd=ROOT)

    def run(self, name, job, error=None, alias=False):
        path = self.output / "jobs" / (name + ".json")
        save(path, job)
        output = self.output / name
        command = ["connectivity", "report"] if alias else ["run"]
        proc = self.invoke([*command, "--job", str(path), "--output", str(output)])
        path.with_suffix(".stdout").write_text(proc.stdout)
        path.with_suffix(".stderr").write_text(proc.stderr)
        if error:
            assert proc.returncode != 0 and error in proc.stderr, (name, proc.returncode, proc.stderr)
            assert not output.exists(), "Failed export must not publish a partial report"
            save(self.output / "failed-candidates" / (name + ".json"), {
                "candidate": name, "status": "rejected", "job_sha256": sha(path),
                "expected_reason": error, "stderr": proc.stderr, "partial_output": False,
            })
            self.record(name, {"reason": error, "partial_output": False})
            return None
        assert proc.returncode == 0, (name, proc.stderr)
        assert json.loads(proc.stdout)["status"] == "passed"
        return output

    def source(self, name, rows, licence=CC0, redistribution="permitted"):
        path = self.output / "sources" / (name + ".json")
        terms = path.with_suffix(".terms.txt")
        save(path, rows)
        terms.write_text(f"Project-authored synthetic report acceptance fixture. No real people. Declared licence for this test: {licence}; redistribution status: {redistribution}.\n")
        receipt = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/job.json")["assets"][0]["receipt"])
        receipt.update(source_release_id=name, source_id=name, asset_uri=str(path), sha256=sha(path),
                       terms_sha256=sha(terms), licence_url=licence, licence_name="Synthetic declared source licence",
                       redistribution_status=redistribution, attribution="Synthetic report qualification source " + name)
        return {"role": "table", "path": str(path), "terms_path": str(terms), "receipt": receipt}

    def canonical(self, name, table, rows, dependencies=(), licence=CC0, redistribution="permitted"):
        asset = self.source(name, rows, licence, redistribution)
        job = {"operation": "canonical-table", "assets": [asset], "dependencies": list(dependencies),
               "parameters": {"table": table, "minimum_independent_units": 2, "uncertainty": {"method": "none"}}}
        output = self.run(name + "-canonical", job)
        return {"path": str(output / "bundle.json"), "sha256": sha(output / "bundle.json")}

    def report_job(self, dependency, geometry=False, licence=None, purpose="local_review"):
        return {"operation": "connectivity-report", "assets": [], "dependencies": [dependency],
                "parameters": {"title": "Synthetic coverage discrepancy report", "research_question": "Are known evaluable and unknown counts retained?",
                               "population": "Four synthetic tests; no real people", "period": "2025 Q1",
                               "export_geometry": geometry, "use_scope": purpose, "output_licence_url": licence}}

    def verify(self, output, geometry):
        check = self.invoke(["manifest", "verify", "--input", str(output / "manifest.json")])
        assert check.returncode == 0, check.stderr
        report = output / "report"
        manifest = read(report / "manifest.json")
        assert manifest["geometry_included"] is geometry and manifest["network_mode"] == "offline"
        assert manifest["executable_sha256"] == sha(self.binary)
        expected = {"report.md", "coverage-discrepancy.csv", "source-licences.json"}
        if geometry:
            expected.add("coverage-discrepancy.parquet")
        assert {f["path"] for f in manifest["files"]} == expected
        assert {p.name for p in report.iterdir()} == expected | {"manifest.json"}
        for artifact in manifest["files"]:
            assert sha(report / artifact["path"]) == artifact["sha256"]
        with (report / "coverage-discrepancy.csv").open(newline="") as f:
            reader = csv.DictReader(f)
            fields = set(reader.fieldnames)
            rows = list(reader)
        assert not fields.intersection({"observation_id", "source_record_id", "cluster_id", "geometry", "ip_address"})
        assert fields.issuperset({"operator_id", "host_network_id", "network_sharing_group", "brand_id", "footprint_id",
                                  "technology", "technology_mode", "support_definition", "method_id", "method_version", "run_id"})
        assert len(rows) == manifest["row_count"]
        assert all(r["source_sha256"] and r["terms_sha256"] and r["attribution"]
                   for r in manifest["source_licence_report"]["sources"])
        assert manifest["analysis_runs"] and manifest["source_run_ids"]
        outer = read(output / "manifest.json")
        assert any(f["path"] == "report/manifest.json" for f in outer["parameters"]["artifact_files"])
        return rows, manifest

    def native(self, sql):
        prefix = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        proc = subprocess.run([self.config["tools"]["duckdb"]["path"], "-no-init", "-json", ":memory:", "-c", prefix + sql],
                              text=True, capture_output=True)
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout or "[]")

    def geometry(self, output, expected_rows):
        path = output / "report/coverage-discrepancy.parquet"
        physical = self.native("SELECT type FROM parquet_schema(" + literal(path) + ") WHERE name='geometry';")
        assert physical == [{"type": "BYTE_ARRAY"}]
        metadata = self.native("SELECT decode(value) AS v FROM parquet_kv_metadata(" + literal(path) + ") WHERE decode(key)='geo';")
        geo = json.loads(metadata[0]["v"])
        assert geo["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        data = self.native("SELECT count(*) AS n, count(*) FILTER (WHERE geometry IS NOT NULL AND (NOT ST_IsValid(geometry) OR ST_IsEmpty(geometry))) AS bad FROM read_parquet(" + literal(path) + ");")
        assert data == [{"n": expected_rows, "bad": 0}], data

    def synthetic(self):
        template = copy.deepcopy(read(ROOT / "fixtures/connectivity/minimal.json")["tables"]["coverage_discrepancy"]["rows"][0])
        template.update(coverage_source_release_id=None, map_model_id=None, map_reference_date=None,
                        coverage_regime="unknown", uncertainty_status="unavailable")
        area = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/area.json")[0])
        area.update(area_type=template["area_type"], area_code=template["area_code"], geometry=template["geometry"], valid_to=None)
        area_dependency = self.canonical("report_area", "area", [area])
        comparison = self.canonical("report_counts", "coverage_discrepancy", [template], [area_dependency])
        job = self.report_job(comparison)
        output = self.run("local-report", job, alias=True)
        rows, manifest = self.verify(output, False)
        row, = rows
        assert abs(float(row["value"]) - 2 / 3) < 1e-12
        assert [float(row[k]) for k in ("numerator", "evaluated_denominator", "unknown_denominator", "total_denominator")] == [2, 3, 1, 4]
        assert row["n_devices"] == "" and row["n_devices_status"] == "unknown"
        assert manifest["analysis_runs"][0]["minimum_independent_units"] == 2
        markdown = (output / "report/report.md").read_text()
        for phrase in ("research screening", "Missing RTT", "Unknown", "source-latency", "minimum independent units"):
            assert phrase in markdown, phrase
        self.record("known_counts_nulls_and_producing_configuration_retained", {"value": 2 / 3, "evaluated": 3, "unknown": 1, "total": 4})
        self.record("portable_files_exclude_personal_fields_and_geometry_by_default", {"files": len(manifest["files"]), "all_files_hashed": True})
        replay = self.run("local-report-replay", job)
        self.verify(replay, False)
        assert all(sha(p) == sha(replay / "report" / p.name) for p in (output / "report").iterdir())
        self.record("identical_job_replay_preserves_all_portable_file_hashes", {"files_including_manifest": 4})
        geometry_job = self.report_job(comparison, True, CC0, "permitted_redistribution")
        spatial = self.run("cc0-geometry", geometry_job)
        self.verify(spatial, True)
        self.geometry(spatial, 1)
        self.record("qualified_geometry_is_physical_geoparquet_with_native_validation", {"crs": "EPSG:7844", "encoding": "WKB", "rows": 1})
        mismatch = copy.deepcopy(job)
        mismatch["operation"] = "assemble-foundation"
        self.run("alias-operation-mismatch", mismatch, "job operation does not match selected command", alias=True)
        changed = copy.deepcopy(job)
        changed["parameters"]["unreviewed_option"] = True
        self.run("unknown-report-option", changed, "unknown field")
        restricted = self.canonical("report_nc_sa", "coverage_discrepancy", [template], [area_dependency], NC_SA, "conditional")
        nc_job = self.report_job(restricted, True, NC_SA, "noncommercial_research")
        nc = self.run("noncommercial-sharealike-export", nc_job)
        _, nc_manifest = self.verify(nc, True)
        self.geometry(nc, 1)
        assert nc_manifest["source_licence_report"]["decision"] == "permitted_for_declared_use"
        self.record("noncommercial_sharealike_export_retains_exact_source_terms", {"output_licence": NC_SA})
        numeric_export = copy.deepcopy(nc_job)
        numeric_export["parameters"]["export_geometry"] = False
        numeric = self.run("noncommercial-numeric-export", numeric_export)
        _, numeric_manifest = self.verify(numeric, False)
        assert numeric_manifest["source_licence_report"]["decision"] == "permitted_for_declared_use"
        self.record("numeric_exports_preserve_the_same_source_conditions", {"geometry": False, "output_licence": NC_SA})
        changed = copy.deepcopy(numeric_export)
        changed["parameters"].update(use_scope="permitted_redistribution", output_licence_url=CC0)
        self.run("numeric-export-cannot-bypass-noncommercial-sharealike", changed, "CC BY-NC-SA exports require")
        changed = copy.deepcopy(job)
        changed["parameters"]["output_licence_url"] = CC0
        self.run("local-review-cannot-grant-redistribution", changed, "a local report cannot grant")
        changed = copy.deepcopy(nc_job)
        changed["parameters"]["use_scope"] = "permitted_redistribution"
        self.run("noncommercial-source-not-upgraded", changed, "CC BY-NC-SA exports require")
        changed = copy.deepcopy(nc_job)
        changed["parameters"]["output_licence_url"] = CC0
        self.run("sharealike-not-stripped", changed, "CC BY-NC-SA exports require")
        changed = copy.deepcopy(nc_job)
        changed["parameters"]["use_scope"] = "local_review"
        changed["parameters"]["output_licence_url"] = None
        self.run("geometry-purpose-required", changed, "geometry export requires an explicit redistribution purpose")
        unknown = self.canonical("report_unknown_rights", "coverage_discrepancy", [template], [area_dependency], NC_SA, "unknown")
        self.run("unresolved-redistribution-rejected", self.report_job(unknown, True, NC_SA, "noncommercial_research"), "redistribution is prohibited or unresolved")
        local_unknown = self.run("unresolved-rights-local-report", self.report_job(unknown))
        self.verify(local_unknown, False)
        self.record("local_aggregate_report_preserves_unresolved_redistribution", {"geometry": False, "redistribution_granted": False})
        second = copy.deepcopy(template)
        second["discrepancy_id"] = "second_sharealike_source"
        conflicting = self.canonical("report_by_sa", "coverage_discrepancy", [second], [restricted], BY_SA, "permitted")
        self.run("incompatible-sharealike-rejected", self.report_job(conflicting, True, NC_SA, "noncommercial_research"), "incompatible share-alike")
        broken = self.output / "tampered-report"
        shutil.copytree(output, broken)
        with (broken / "report/coverage-discrepancy.csv").open("a") as f:
            f.write("unrecorded change\n")
        check = self.invoke(["manifest", "verify", "--input", str(broken / "manifest.json")])
        assert check.returncode != 0 and "checksum mismatch" in check.stderr
        self.verify(output, False)
        self.record("report_tampering_fails_manifest_verification_original_stays_valid", {"tampered_field": "CSV bytes"})
        text_row = copy.deepcopy(template)
        text_row["native_resolution_description"] = "\n=1+1"
        text_dependency = self.canonical("report_literal_text", "coverage_discrepancy", [text_row], [area_dependency])
        text_output = self.run("leading-control-text", self.report_job(text_dependency))
        text_rows, _ = self.verify(text_output, False)
        assert text_rows[0]["native_resolution_description"] == "'\n=1+1"
        canonical = read(text_output / "bundle.json")["tables"]["coverage_discrepancy"]["rows"][0]
        assert canonical["native_resolution_description"] == "\n=1+1"
        self.record("csv_leading_control_formula_text_is_literal_canonical_text_unchanged", {"prefix": "apostrophe", "spreadsheet_execution_tested": False})
        self.group_exclusions()

    def group_exclusions(self):
        """Three authored tiles, one incompatible setting, two emitted rows."""
        def polygon(x0, x1):
            wkt = f"MULTIPOLYGON((({x0:.2f} -17,{x1:.2f} -17,{x1:.2f} -16.99,{x0:.2f} -16.99,{x0:.2f} -17)))"
            return self.native("SELECT lower(ST_AsHEXWKB(ST_GeomFromText(" + literal(wkt) + "))) g;")[0]["g"]

        area = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/area.json")[0])
        area.update(area_type="SA2", area_code="EXCLUSIONS", geography_version="ASGS2021",
                    geometry=polygon(145, 145.03), valid_to=None)
        area_dependency = self.canonical("report_group_area", "area", [area])
        fixture = read(ROOT / "fixtures/connectivity/minimal.json")["tables"]["connectivity_observation"]["rows"]
        template = next(r for r in fixture if r["evidence_kind"] == "tile_aggregate")
        observations = []
        for i in range(3):
            row = copy.deepcopy(template)
            row.update(observation_id=f"group-tile-{i}", source_record_id=f"group-tile-{i}",
                       metric_support_id=f"group-support-{i}", geometry=polygon(145 + i / 100, 145 + (i + 1) / 100),
                       observed_start="2025-01-01T00:00:00Z", observed_end="2025-04-01T00:00:00Z",
                       setting="indoor" if i == 2 else "unknown")
            observations.append(row)
        observation_dependency = self.canonical("report_group_tiles", "connectivity_observation", observations, [area_dependency])
        scenario = {
            "scenario_id": "source-latency", "upload": {"threshold": 5, "comparison": ">=", "evidence_status": "scenario_only"},
            "latency": {"threshold": 100, "comparison": "<=", "evidence_status": "scenario_only"},
            "latency_measure": "source_latency_ms", "latency_context": "source_default", "interpretation": "research_screening",
        }
        comparison_job = {"operation": "coverage-compare", "assets": [], "dependencies": [observation_dependency], "parameters": {
            "observation_source_release_id": "report_group_tiles", "evidence_kind": "tile_aggregate",
            "area_type": "SA2", "geography_version": "ASGS2021", "area_codes": ["EXCLUSIONS"],
            "observed_start": "2025-01-01T00:00:00Z", "observed_end": "2025-04-01T00:00:00Z", "setting": "unknown",
            "network": {"scope": "network_agnostic", "operator_id": None, "host_network_id": None, "brand_id": None,
                        "footprint_id": None, "network_sharing_group": None, "technology": None, "technology_mode": None},
            "metrics": ["mean_tile_threshold_flag"], "scenarios": [{"threshold_scenario": scenario, "max_time_gap_days": 90}],
            "minimum_independent_units": 20, "uncertainty": {"method": "none"},
        }}
        comparison = self.run("report-group-comparison", comparison_job)
        dependency = {"path": str(comparison / "bundle.json"), "sha256": sha(comparison / "bundle.json")}
        output = self.run("report-group-exclusions", self.report_job(dependency))
        rows, manifest = self.verify(output, False)
        group, = manifest["analysis_runs"][0]["group_summaries"]
        assert group["candidate_observations"] == 3 and group["eligible_observations"] == 2
        assert group["exclusion_counts"]["setting_mismatch"] == 1 and sum(group["exclusion_counts"].values()) == 1
        assert len(rows) == 2 and all(sum(json.loads(r["exclusion_counts"]).values()) == 0 for r in rows)
        markdown = (output / "report/report.md").read_text()
        assert "SA2:EXCLUSIONS@ASGS2021 / source-latency" in markdown
        assert 'candidates **3**, eligible **2**' in markdown and '"setting_mismatch":1' in markdown
        assert "excluded candidates that produced no tile row" in markdown
        self.record("tile_report_discloses_excluded_candidates_with_area_and_scenario", {
            "candidates": 3, "eligible": 2, "setting_exclusions": 1, "csv_rows": 2,
            "per_tile_counts_unchanged": True, "aggregate_diagnostic_visible_in_markdown": True,
        })

    def empirical(self, bundle):
        dependency = {"path": str(bundle.resolve()), "sha256": sha(bundle)}
        job = self.report_job(dependency, True, NC_SA, "noncommercial_research")
        job["parameters"].update(title="Brinsmead mobile performance screening — 2025 Q1",
                                research_question="What do the admitted original tile means show under the frozen research scenarios, and which questions remain unresolved?",
                                population="Public Ookla mobile tiles intersecting Brinsmead SA2 306011138 (ASGS2021); self-selected tests, not a representative resident sample.")
        output = self.run("public-brinsmead-report", job, alias=True)
        rows, manifest = self.verify(output, True)
        self.geometry(output, len(rows))
        baseline = [r for r in rows if json.loads(r["threshold_scenario"])["scenario_id"] == "video-upload5-rtt100"]
        assert baseline and all(r["value"] == "" for r in baseline)
        assert all(r["n_independent_units"] == "" and r["uncertainty_status"] != "available" for r in rows)
        assert all(r["network_scope"] == "network_agnostic" for r in rows)
        groups = [g for run in manifest["analysis_runs"] for g in run["group_summaries"]]
        assert len(groups) == 6 and all(abs(g["observation_coverage"]["fraction"] - 0.4174546503376417) < 1e-10 for g in groups)
        assert all(next(c for c in g["native_context"] if c["classification_id"] == "MMM")["status"] == "unknown" for g in groups)
        markdown = (output / "report/report.md").read_text()
        assert "41.75%" in markdown and "1059.603666" in markdown and "IRSD_NATIONAL_DECILE" in markdown
        repeated = self.run("public-brinsmead-report-replay", job)
        self.verify(repeated, True)
        assert all(sha(p) == sha(repeated / "report" / p.name) for p in (output / "report").iterdir())
        self.record("bounded_empirical_report_preserves_unknowns_rights_and_repeat_hashes", {"rows": len(rows), "baseline_rows_unknown": len(baseline), "report": str(output / "report"), "manifest_sha256": sha(output / "report/manifest.json")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--comparison-bundle", type=Path)
    args = parser.parse_args()
    qualification = Qualification(args.binary, args.runtime, args.output)
    qualification.synthetic()
    if args.comparison_bundle:
        qualification.empirical(args.comparison_bundle)
    save(qualification.output / "qualification.json", {"status": "passed", "checks_passed": len(qualification.checks),
         "checks": qualification.checks, "binary_sha256": sha(qualification.binary), "runtime_sha256": sha(qualification.runtime)})


if __name__ == "__main__":
    main()
