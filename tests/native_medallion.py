#!/usr/bin/env python3
"""Qualify native Silver/Gold catalogue closure using retained synthetic runs.

Reuse the connectivity comparison and portable-report qualification fixtures.
This explicit native driver requires an independently pinned local runtime; it
does not install tools, acquire research data or authorise scientific use.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from pin_runtime import digest
from qualify_connectivity_compare import Qualification as Comparison, read, save, scenario
from qualify_connectivity_report import Qualification as Report


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def tree_identity(*roots):
    return {str(path): digest(path) for root in roots
            for path in sorted(root.rglob("*")) if path.is_file()}


def collect_inventory(*roots):
    sources, runs = {}, []
    for root in roots:
        for original in sorted(root.rglob("job.original.json")):
            manifest = original.with_name("manifest.json")
            require(manifest.is_file(), "native producer has no completed manifest")
            runs.append({"path": str(manifest), "sha256": digest(manifest)})
            for asset in read(original)["assets"]:
                identity = asset["receipt"]["source_release_id"]
                require(identity not in sources or sources[identity] == asset,
                        "native jobs disagree about an acquired source")
                sources[identity] = asset
    return {"schema_version": "1.0.0", "sources": [sources[key] for key in sorted(sources)],
            "runs": sorted(runs, key=lambda item: item["path"])}


class Qualification:
    def __init__(self, binary, runtime, output):
        self.output = output.resolve()
        require(not any((p / ".git").exists() for p in (self.output, *self.output.parents)),
                "native evidence must remain outside Git working trees")
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "logs").mkdir()
        self.runtime = runtime.resolve(strict=True)
        self.comparison = Comparison(binary, self.runtime, self.output / "comparison")
        self.report = Report(binary, self.runtime, self.output / "reporting")
        self.binary = self.comparison.binary
        self.checks = []

    def record(self, name, detail):
        entry = {"case": name, "status": "passed", "detail": detail}
        self.checks.append(entry)
        print(json.dumps(entry), flush=True)

    def invoke(self, name, args, expected_error=None):
        command = [str(self.binary), "--offline", "medallion", *args]
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
        save(self.output / "logs" / (name + ".command.json"), command)
        (self.output / "logs" / (name + ".stdout")).write_text(process.stdout)
        (self.output / "logs" / (name + ".stderr")).write_text(process.stderr)
        if expected_error:
            require(process.returncode != 0 and expected_error in process.stderr,
                    (name, process.returncode, process.stderr))
            return None
        require(process.returncode == 0, (name, process.returncode, process.stderr))
        result = json.loads(process.stdout)
        require(result["status"] == "passed", result)
        require(result["publication_authorised"] is False and
                result["scientific_admission_granted"] is False, result)
        return result

    def snapshot(self, name, inventory, output, expected_error=None, expected_sha256=None):
        result = self.invoke(name, ["snapshot", "--inventory", str(inventory),
                                   "--expected-sha256", expected_sha256 or digest(inventory),
                                   "--output", str(output)], expected_error)
        if expected_error and name != "existing-output":
            require(not output.exists(), "refused catalogue left a partial output")
        return result

    def assert_catalogue(self, catalogue, inventory):
        require(len(catalogue["sources"]) == 4 and len(catalogue["runs"]) == 6,
                "expected four acquired sources and six actual native runs")
        require(catalogue["scope"]["publication_authorised"] is False and
                catalogue["scope"]["scientific_admission_granted"] is False,
                "catalogue upgraded its acceptance scope")
        sources = {item["receipt"]["source_release_id"]: item for item in inventory["sources"]}
        for source in catalogue["sources"]:
            original = sources[source["receipt"]["source_release_id"]]
            require(source["layer"] == "bronze" and source["receipt"] == original["receipt"],
                    "acquired receipt or rights changed")
            require(source["asset"] == {"path": original["path"], "sha256": original["receipt"]["sha256"]}
                    and source["terms"]["sha256"] == original["receipt"]["terms_sha256"],
                    "source or terms identity changed")

        manifests = {read(ref["path"])["run_id"]: Path(ref["path"]) for ref in inventory["runs"]}
        producers = {str(path.with_name("bundle.json")): identity for identity, path in manifests.items()}
        expected_parents = {}
        for identity, path in manifests.items():
            job = read(path.with_name("job.original.json"))
            expected_parents[identity] = {producers[dep["path"]] for dep in job["dependencies"]}
        observed_tables = set()
        for run in catalogue["runs"]:
            path = manifests[run["run_id"]]
            original, bundle = read(path), read(path.with_name("bundle.json"))
            require(run["manifest"] == original, "producer quality, rights or feasibility metadata changed")
            require(run["manifest"]["quality_profile"] and run["manifest"]["source_licence_report"],
                    "producer quality or source rights are absent")
            require(set(run["parent_runs"]) == expected_parents[run["run_id"]] and
                    run["source_only_dependencies"] == [], "native dependency edge changed")
            ancestors, pending = set(), [run["run_id"]]
            while pending:
                identity = pending.pop()
                if identity not in ancestors:
                    ancestors.add(identity)
                    pending.extend(expected_parents[identity])
            require(ancestors == {row["run_id"] for row in bundle["tables"]["run_manifest"]["rows"]},
                    "registered native ancestry is incomplete")
            expected_layer = "silver" if run["operation"] == "canonical-table" else "gold"
            require(run["layer"] == expected_layer, "native operation is assigned to the wrong layer")
            for table in run["tables"]:
                name = table["table"]
                expected = "gold" if name == "coverage_discrepancy" else "silver"
                require(table["layer"] == expected, "native table is assigned to the wrong layer")
                require(table["row_count"] == len(bundle["tables"][name]["rows"]),
                        "canonical row count changed")
                require(table["canonical_table_contract"]["primary_key"], "table contract is missing")
                observed_tables.add(name)
            if run["operation"] == "connectivity-report":
                artifacts = {item["path"] for item in run["supporting_artifacts"]}
                require({"report/report.md", "report/coverage-discrepancy.csv", "report/source-licences.json"}
                        <= artifacts, "Gold report artifacts were dropped")
                portable = read(path.parent / "report" / "manifest.json")
                require(run["report_manifest"] == portable,
                        "portable report source rights or original metadata changed")
                expected_artifacts = [{"path": "report/" + item["path"], "sha256": item["sha256"],
                                       "layer": "gold"} for item in portable["files"]]
                require(sorted(run["report_artifacts"], key=lambda item: item["path"])
                        == sorted(expected_artifacts, key=lambda item: item["path"]),
                        "portable report members were not classified as exact Gold artifacts")
                require(all(digest(path.parent / item["path"]) == item["sha256"]
                            for item in run["report_artifacts"]), "Gold report member bytes changed")
                require(run["manifest"]["parameters"]["use_scope"] == "local_review" and
                        run["manifest"]["parameters"]["output_licence_url"] is None,
                        "local report gained publication rights")
        require({"area", "population", "connectivity_observation", "coverage_discrepancy"}
                <= observed_tables, "native Silver or Gold table evidence missing")
        self.record("native_layers_lineage_rights_and_quality", {
            "sources": 4, "runs": 6, "tables": sorted(observed_tables),
            "scientific_admission_granted": False, "publication_authorised": False})

    def execute(self):
        self.comparison.prepare()
        # The existing comparison contract requires a coverage map for an
        # individual-test failure fraction. Reuse its qualified map-free tile
        # support and independent population-mass oracle instead.
        tiles, source = self.comparison.canonical(
            "synthetic_tiles", "connectivity_observation", self.comparison.tile_rows(),
            [self.comparison.pop_dep])
        job = self.comparison.job(source, tiles, "tile_aggregate",
                                  ["population_weighted_screening_exposure"], coverage=False)
        job["parameters"].update(
            setting="unknown", uncertainty={"method": "none"}, minimum_independent_units=20,
            population={"area_type": "MB", "geography_version": "ASGS2021",
                        "population_concept": "usual_residence", "reference_period": "2021-08-10"},
            scenarios=[scenario("source-latency", measure="source_latency_ms", context="source_default")])
        compared, _ = self.comparison.run("comparison", job)
        self.comparison.verify(compared)
        dependency = {"path": str(compared / "bundle.json"), "sha256": digest(compared / "bundle.json")}
        report_job = self.report.report_job(dependency)
        report_job["parameters"].update(
            title="Synthetic population screening report",
            research_question="Are known population masses and unknown support retained?",
            population="500 synthetic residents on three polygons; no real people")
        reported = self.report.run("local-report", report_job, alias=True)
        rows, _ = self.report.verify(reported, False)
        require(len(rows) == 1 and abs(float(rows[0]["value"]) - 0.25) < 1e-6,
                "native report differs from the independent known fraction")
        require(all(abs(float(rows[0][key]) - expected) < 1e-6 for key, expected in zip(
            ("numerator", "evaluated_denominator", "unknown_denominator", "total_denominator"),
            (100, 400, 100, 500))), "native report changed known and unknown population masses")
        self.record("real_native_comparison_and_local_report", {"value": 0.25, "population_masses": [100, 400, 100, 500]})

        inventory = collect_inventory(self.comparison.work, self.report.output)
        inventory_path = self.output / "inventory.json"
        save(inventory_path, inventory)
        retained = tree_identity(self.comparison.work, self.report.output)
        catalogue_path = self.output / "catalogue.json"
        reply = self.snapshot("snapshot", inventory_path, catalogue_path)
        require(reply["catalogue"]["sha256"] == digest(catalogue_path), "returned catalogue pin differs")
        self.assert_catalogue(read(catalogue_path), inventory)
        catalogue_digest = digest(catalogue_path)
        self.invoke("verify", ["verify", "--input", str(catalogue_path), "--expected-sha256", catalogue_digest])
        replay = self.output / "replay.json"
        self.snapshot("replay", inventory_path, replay)
        require(replay.read_bytes() == catalogue_path.read_bytes(), "same frozen inventory did not replay exactly")
        self.record("pinned_snapshot_verification_and_deterministic_replay", {
            "inventory_sha256": digest(inventory_path), "catalogue_sha256": catalogue_digest})

        negatives = self.output / "negative-cases"
        negatives.mkdir()
        missing = copy.deepcopy(inventory)
        missing["runs"] = [ref for ref in missing["runs"] if Path(ref["path"]).parent.name != "synthetic_areas-canonical"]
        require(len(missing["runs"]) == 5, "ancestor fixture did not remove exactly one producer")
        missing_path = negatives / "missing-ancestor.json"
        save(missing_path, missing)
        self.snapshot("missing-ancestor", missing_path, negatives / "missing-catalogue.json",
                      "bundle lineage lacks an identical registered manifest")
        self.record("missing_registered_ancestor_refused", {"remaining_runs": 5, "partial_output": False})

        changed = copy.deepcopy(inventory)
        source_copy = negatives / "altered-source.json"
        shutil.copyfile(changed["sources"][0]["path"], source_copy)
        with source_copy.open("a") as stream:
            stream.write("\n")
        changed["sources"][0]["path"] = str(source_copy)
        changed_path = negatives / "changed-source-inventory.json"
        save(changed_path, changed)
        self.snapshot("altered-source", changed_path, negatives / "changed-source-catalogue.json", "checksum mismatch")
        self.record("changed_source_bytes_refused", {"original_source_retained": True, "partial_output": False})

        inventory_copy = negatives / "altered-inventory.json"
        shutil.copyfile(inventory_path, inventory_copy)
        original_digest = digest(inventory_copy)
        with inventory_copy.open("a") as stream:
            stream.write("\n")
        self.snapshot("altered-inventory", inventory_copy, negatives / "changed-inventory-catalogue.json",
                      "checksum mismatch", original_digest)
        self.record("changed_inventory_bytes_refused", {"original_inventory_retained": True, "partial_output": False})
        self.snapshot("existing-output", inventory_path, catalogue_path, "catalogue output already exists")
        require(digest(catalogue_path) == catalogue_digest, "existing snapshot was overwritten")
        self.record("existing_catalogue_preserved", {"sha256": catalogue_digest})

        self.invoke("verify-original-after-refusals", ["verify", "--input", str(catalogue_path),
                                                     "--expected-sha256", catalogue_digest])
        require(tree_identity(self.comparison.work, self.report.output) == retained,
                "cataloguing or failure checks changed retained native evidence")
        self.record("all_successful_native_outputs_remain_unchanged", {"retained_files": len(retained)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(sys.version_info[:3] == (3, 15, 1), "qualification requires the project Python 3.15.1 pin")
    qualification = Qualification(args.binary, args.runtime, args.output)
    receipt = {"scope": "synthetic native connectivity-to-medallion qualification",
               "binary_sha256": digest(qualification.binary), "runtime_sha256": digest(qualification.runtime),
               "driver_sha256": digest(Path(__file__)), "python": sys.version,
               "scientific_admission_granted": False, "publication_authorised": False}
    try:
        qualification.execute()
    except Exception as error:
        receipt.update(status="failed", error=str(error), checks=qualification.checks)
        save(qualification.output / "qualification.json", receipt)
        raise
    receipt.update(status="passed", checks_passed=len(qualification.checks), checks=qualification.checks)
    save(qualification.output / "qualification.json", receipt)


if __name__ == "__main__":
    main()
