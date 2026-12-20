#!/usr/bin/env python3
"""Verify native producer ancestry and exact Bronze/Silver/Gold preservation.

Inputs are completed synthetic qualification runs, never substitute manifests.
Authored source-only bundles are registered as acquired synthetic Bronze assets;
their original source receipts stay unchanged and no producing run is invented.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from qualify_native_suite import outside_git, save, sha

GOLD_TABLES = {"coverage_discrepancy", "care_access", "corridor_risk", "corridor_area_allocation",
               "isolation_scenario", "indoor_viability", "event_study_estimate"}
GOLD_OPERATIONS = {"coverage-compare", "connectivity-report", "care-access", "care-report",
                   "corridor-analyse", "corridor-report", "disaster-analyse", "disaster-report",
                   "indoor-scenarios", "indoor-validate", "indoor-report", "outcomes-estimate", "outcomes-report"}
EXPECTED_TABLES = {"care": {"care_access"}, "corridor": {"corridor_risk", "corridor_area_allocation"},
                   "disaster": {"isolation_scenario"}, "indoor": {"indoor_viability"},
                   "outcomes": {"outcome_panel", "exposure_panel", "event_study_estimate"}}
REPORT_SCHEMAS = {"care": "track02-portable-report-1", "corridor": "track03-portable-report-1",
                  "disaster": "track04-portable-report-1", "indoor": "track05-portable-report-1",
                  "outcomes": "outcomes-report-1"}


def read(path):
    return json.loads(Path(path).read_text())


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def assert_local_report_scope(family, manifest, report):
    """Read each owned report contract without inventing optional scope fields."""
    require(family in REPORT_SCHEMAS, "unknown report family")
    require(report["schema_version"] == REPORT_SCHEMAS[family], "report scope contract changed")
    rights = report["source_licences" if family == "outcomes" else "source_licence_report"]
    require(rights["use_scope"] == "local_review"
            and rights["output_licence_url"] is None
            and rights["decision"] == "local_report_no_redistribution_permission"
            and rights["publication_performed"] is False
            and rights["geometry_included"] is False,
            "local report gained publication or geometry rights")
    parameters = manifest["parameters"]
    if family in {"corridor", "disaster"}:
        # These producers enforce local review internally and reject caller
        # scope/licence options. Their emitted licence report is authoritative.
        require("use_scope" not in parameters and "output_licence_url" not in parameters,
                "fixed local report contract gained caller scope options")
    else:
        require(parameters["use_scope"] == "local_review" and parameters["output_licence_url"] is None,
                "local report request gained publication rights")
    if family != "outcomes":
        require(report["geometry_included"] is False, "portable report gained geometry export")
    if family != "care":
        require(report["publication_performed"] is False, "report performed publication")


def ref(path):
    path = Path(path).resolve(strict=True)
    return {"path": str(path), "sha256": sha(path)}


def native_closure(selected):
    """Follow recorded dependencies, keeping source-only bundles separate."""
    runs, source_only, pending = {}, {}, list(selected)
    while pending:
        path = Path(pending.pop()).resolve(strict=True)
        outside_git(path)
        require(path.name == "manifest.json", "expected a native manifest.json")
        manifest = read(path)
        identity = manifest["run_id"]
        if identity in runs:
            require(runs[identity] == path, "duplicate native run identity at a different path")
            continue
        runs[identity] = path
        for receipt in read(path.with_name("input-receipts.json")):
            if "dependency" not in receipt:
                continue
            dependency = Path(receipt["dependency"]).resolve(strict=True)
            require(sha(dependency) == receipt["sha256"], "dependency bytes changed")
            parent = dependency.with_name("manifest.json")
            if parent.is_file():
                pending.append(parent)
            else:
                bundle = read(dependency)
                tables = bundle["tables"]
                require(not tables.get("run_manifest", {}).get("rows", []), "derived dependency has no producing manifest")
                require(all(row.get("run_id") is None for table in tables.values() for row in table["rows"]),
                        "source-only dependency contains derived rows")
                source_only[str(dependency)] = dependency
    return runs, source_only


def collect_inventory(selected, source_root, output):
    runs, source_only = native_closure(selected)
    sources = {}
    # Explicit profile output only. This resolves retained non-input acquired
    # rows without changing their rights or promoting metadata-only candidates.
    candidates = {}
    for original in sorted(source_root.rglob("job.original.json")):
        for asset in read(original).get("assets", []):
            candidates.setdefault(asset["receipt"]["source_release_id"], []).append(asset)

    def add(asset):
        asset = copy.deepcopy(asset)
        asset["path"] = str(Path(asset["path"]).resolve(strict=True))
        asset["terms_path"] = str(Path(asset.get("terms_path") or asset["path"]).resolve(strict=True))
        receipt = asset["receipt"]
        identity = receipt["source_release_id"]
        require(receipt["receipt_status"] == "verified_asset", "Bronze requires actual acquired bytes")
        require(sha(asset["path"]) == receipt["sha256"] and sha(asset["terms_path"]) == receipt["terms_sha256"],
                "source/terms differ from exact native receipt")
        if identity in sources:
            old = sources[identity]
            require(all(old[key] == asset[key] for key in ("path", "terms_path", "receipt")),
                    "native runs disagree on source identity or rights")
        else:
            sources[identity] = asset

    for path in runs.values():
        bundle = read(path.with_name("bundle.json"))
        receipts = {row["source_release_id"]: row for row in bundle["tables"]["source_release"]["rows"]}
        for item in read(path.with_name("input-receipts.json")):
            if "source_release_id" in item:
                add({"role": item["role"], "path": item["asset"], "terms_path": item["terms"],
                     "receipt": receipts[item["source_release_id"]]})
        for identity, receipt in receipts.items():
            if receipt["receipt_status"] == "metadata_only" or identity in sources:
                continue
            matches = [asset for asset in candidates.get(identity, []) if asset["receipt"] == receipt]
            require(matches, "acquired native source has no retained asset/terms binding: " + identity)
            add(matches[0])

    wrapper_ids = {}
    if source_only:
        terms = output / "synthetic-bundle-terms.txt"
        terms.write_text("Project-authored synthetic qualification bundles, CC0-1.0. "
                         "This receipt binds the acquired bundle bytes only. All underlying receipts and terms remain unchanged. "
                         "No empirical, clinical or publication admission is granted.\n")
        template = read(ROOT / "fixtures/foundation/runtime/job.json")["assets"][0]["receipt"]
        for path in source_only.values():
            bundle = read(path)
            underlying = bundle["tables"]["source_release"]["rows"]
            require(underlying and all(row["access_status"] == "synthetic" for row in underlying),
                    "automatic source-only registration is limited to authored synthetic qualification inputs")
            require(all(row["receipt_status"] == "metadata_only" or row["source_release_id"] in sources for row in underlying),
                    "source-only bundle lacks its exact acquired source closure")
            identity = "native_qualification_bundle_" + sha(path)
            receipt = copy.deepcopy(template)
            receipt.update(source_release_id=identity, source_id=identity, asset_uri=str(path), sha256=sha(path),
                           terms_sha256=sha(terms), release_label="authored-source-only-qualification-bundle",
                           retrieved_at=datetime.now(timezone.utc).isoformat(), published_at=None,
                           attribution="Project-authored synthetic qualification bundle; original source rows preserved",
                           limitations="Synthetic local software qualification only. No producing run is invented.")
            add({"role": "authored_source_only_bundle", "path": str(path), "terms_path": str(terms), "receipt": receipt})
            wrapper_ids[str(path)] = identity
    return ({"schema_version": "1.0.0", "sources": [sources[key] for key in sorted(sources)],
             "runs": sorted((ref(path) for path in runs.values()), key=lambda item: item["path"])}, runs, wrapper_ids)


class Qualification:
    def __init__(self, args):
        self.args = args
        self.output = outside_git(args.output)
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "logs").mkdir()
        self.binary, self.runtime = args.binary.resolve(strict=True), args.runtime.resolve(strict=True)
        self.binary_ref, self.runtime_ref = ref(self.binary), ref(self.runtime)
        self.checks, self.calls = [], []

    def record(self, case, **detail):
        self.checks.append({"case": case, "status": "passed", "detail": detail})

    def invoke(self, name, arguments, expected_error=None):
        command = [str(self.binary), "--offline", "medallion", *map(str, arguments)]
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        save(self.output / "logs" / (name + ".command.json"), command)
        (self.output / "logs" / (name + ".stdout")).write_text(process.stdout)
        (self.output / "logs" / (name + ".stderr")).write_text(process.stderr)
        self.calls.append({"name": name, "command": command, "returncode": process.returncode})
        if expected_error:
            require(process.returncode != 0 and expected_error in process.stderr,
                    (name, "expected refusal was not observed", process.returncode, process.stderr))
            return None
        require(process.returncode == 0, (name, process.stderr))
        result = json.loads(process.stdout)
        require(result["status"] == "passed" and not result["scientific_admission_granted"] and not result["publication_authorised"], result)
        return result

    def snapshot(self, name, inventory, output, error=None, expected_sha=None):
        self.invoke(name, ["snapshot", "--inventory", inventory, "--expected-sha256", expected_sha or sha(inventory),
                           "--output", output], error)
        if error and name != "existing-output":
            require(not output.exists(), "refused catalogue left partial output")

    def assert_catalogue(self, catalogue, inventory, runs, wrappers):
        require(len(catalogue["sources"]) == len(inventory["sources"]) and len(catalogue["runs"]) == len(runs),
                "catalogue dropped or added a source/run")
        require(not catalogue["scope"]["publication_authorised"] and not catalogue["scope"]["scientific_admission_granted"],
                "software catalogue granted scientific/publication acceptance")
        sources = {item["receipt"]["source_release_id"]: item for item in inventory["sources"]}
        for item in catalogue["sources"]:
            original = sources[item["receipt"]["source_release_id"]]
            require(item["layer"] == "bronze" and item["receipt"] == original["receipt"], "source rights or receipt changed")
            require(item["asset"] == ref(original["path"]) and item["terms"] == ref(original["terms_path"]), "acquired source binding changed")
        producers = {str(path.with_name("bundle.json")): identity for identity, path in runs.items()}
        parents, source_parents = {}, {}
        for identity, path in runs.items():
            deps = [row for row in read(path.with_name("input-receipts.json")) if "dependency" in row]
            parents[identity] = {producers[row["dependency"]] for row in deps if row["dependency"] in producers}
            source_parents[identity] = {wrappers[row["dependency"]] for row in deps if row["dependency"] in wrappers}
        tables = set()
        reports = []
        for run in catalogue["runs"]:
            path = runs[run["run_id"]]
            manifest, bundle, job = read(path), read(path.with_name("bundle.json")), read(path.with_name("job.original.json"))
            require(run["manifest"] == manifest, "quality, source rights or feasibility metadata changed")
            require(manifest["quality_profile"] and manifest["source_licence_report"], "quality or source rights are absent")
            require(set(run["parent_runs"]) == parents[run["run_id"]], "native parent edge changed")
            require({row["source_release_id"] for row in run["source_only_dependencies"]} == source_parents[run["run_id"]],
                    "source-only dependency was misrepresented as a producing run")
            ancestors, pending = set(), [run["run_id"]]
            while pending:
                current = pending.pop()
                if current not in ancestors:
                    ancestors.add(current)
                    pending.extend(parents[current])
            require(ancestors == {row["run_id"] for row in bundle["tables"]["run_manifest"]["rows"]}, "native lineage is incomplete")
            expected_gold = job["operation"] in GOLD_OPERATIONS or (
                job["operation"] == "canonical-table" and job["parameters"]["table"] in GOLD_TABLES)
            if job["operation"] == "assemble-foundation":
                expected_gold = any(row["table"] in GOLD_TABLES for row in manifest["outputs"])
            require(run["layer"] == ("gold" if expected_gold else "silver"), "operation layer changed")
            for table in run["tables"]:
                name = table["table"]
                tables.add(name)
                require(table["layer"] == ("gold" if name in GOLD_TABLES else "silver"), "canonical table layer changed")
                require(table["row_count"] == len(bundle["tables"][name]["rows"]), "canonical table count changed")
                require(table["canonical_table_contract"]["primary_key"], "canonical table contract lost")
            if job["operation"] == self.args.family + "-report":
                reports.append(run["run_id"])
                portable_path = path.parent / "report/manifest.json"
                if portable_path.is_file():
                    portable = read(portable_path)
                    require(run["report_manifest"] == portable, "portable report rights/manifest changed")
                    report_metadata = portable
                    expected = [{"path": "report/" + item["path"], "sha256": item["sha256"], "layer": "gold"} for item in portable["files"]]
                else:
                    require(self.args.family == "outcomes", "portable report manifest is missing")
                    report_metadata = read(path.parent / "report/summary.json")
                    require(run["report_summary"] == report_metadata, "outcomes summary metadata changed")
                    expected = [{"path": "report/" + name, "sha256": sha(path.parent / "report" / name), "layer": "gold"} for name in
                                ("report.md", "report.html", "summary.json", "source-licences.json", "outcomes.csv", "estimates.csv")]
                require(sorted(run["report_artifacts"], key=lambda item: item["path"]) == sorted(expected, key=lambda item: item["path"]),
                        "exact Gold report artifacts were not retained")
                require(all(sha(path.parent / item["path"]) == item["sha256"] for item in expected), "report member changed")
                assert_local_report_scope(self.args.family, manifest, report_metadata)
        require(reports and EXPECTED_TABLES[self.args.family] <= tables, "selected producer family evidence is incomplete")
        return parents

    def run(self):
        inventory, runs, wrappers = collect_inventory(self.args.manifest, outside_git(self.args.source_root), self.output)
        retained = {str(path): sha(path) for directory in {p.parent for p in runs.values()}
                    for path in directory.rglob("*") if path.is_file()}
        retained.update({asset[key]: sha(asset[key]) for asset in inventory["sources"] for key in ("path", "terms_path")})
        inventory_path, catalogue_path = self.output / "inventory.json", self.output / "catalogue.json"
        save(inventory_path, inventory)
        self.snapshot("snapshot", inventory_path, catalogue_path)
        parents = self.assert_catalogue(read(catalogue_path), inventory, runs, wrappers)
        self.record("native_family_bronze_silver_gold_and_lineage", sources=len(inventory["sources"]), runs=len(runs), source_only_bundles=len(wrappers))
        self.invoke("verify", ["verify", "--input", catalogue_path, "--expected-sha256", sha(catalogue_path)])
        replay = self.output / "replay.json"
        self.snapshot("replay", inventory_path, replay)
        require(replay.read_bytes() == catalogue_path.read_bytes(), "frozen inventory did not replay deterministically")
        self.record("pinned_verification_and_deterministic_replay", inventory=ref(inventory_path), catalogue=ref(catalogue_path))
        negative = self.output / "negative-cases"
        negative.mkdir()
        missing_id = next(iter(set().union(*parents.values())))
        missing = copy.deepcopy(inventory)
        missing["runs"] = [item for item in missing["runs"] if item["path"] != str(runs[missing_id])]
        missing_path = negative / "missing-ancestor.json"
        save(missing_path, missing)
        self.snapshot("missing-ancestor", missing_path, negative / "missing-catalogue.json", "bundle lineage lacks an identical registered manifest")
        self.record("missing_native_ancestor_refused", removed_run=missing_id)
        altered = negative / "altered-terminal"
        terminal = self.args.manifest[0].resolve()
        shutil.copytree(terminal.parent, altered)
        report = altered / "report/report.md"
        report.write_bytes(report.read_bytes() + b"\n")
        changed = copy.deepcopy(inventory)
        changed["runs"] = [ref(altered / "manifest.json") if item["path"] == str(terminal) else item for item in changed["runs"]]
        changed_path = negative / "changed-report.json"
        save(changed_path, changed)
        self.snapshot("changed-report", changed_path, negative / "changed-report-catalogue.json", "checksum mismatch")
        self.record("changed_gold_artifact_refused", original_preserved=True)
        changed_inventory = negative / "changed-inventory.json"
        changed_inventory.write_bytes(inventory_path.read_bytes() + b"\n")
        self.snapshot("changed-inventory", changed_inventory, negative / "changed-inventory-catalogue.json", "checksum mismatch", sha(inventory_path))
        self.record("changed_inventory_refused", original_preserved=True)
        self.snapshot("existing-output", inventory_path, catalogue_path, "catalogue output already exists")
        self.record("existing_catalogue_refused", catalogue=ref(catalogue_path))
        self.invoke("verify-after-refusals", ["verify", "--input", catalogue_path, "--expected-sha256", sha(catalogue_path)])
        require(all(Path(path).is_file() and sha(path) == digest for path, digest in retained.items()), "qualification changed retained producer/source bytes")
        require(ref(self.binary) == self.binary_ref and ref(self.runtime) == self.runtime_ref, "frozen executable/runtime changed")
        self.record("successful_native_sources_and_outputs_unchanged", retained_files=len(retained))
        return {"inventory": ref(inventory_path), "catalogue": ref(catalogue_path), "source_count": len(inventory["sources"]),
                "run_count": len(runs), "source_only_bundle_count": len(wrappers), "retained_file_count": len(retained)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--family", choices=sorted(EXPECTED_TABLES), required=True)
    parser.add_argument("--manifest", type=Path, action="append", required=True)
    args = parser.parse_args()
    qualification = Qualification(args)
    receipt = {"schema_version": "native-producer-medallion-1.0.0", "status": "failed", "family": args.family,
               "binary": qualification.binary_ref, "runtime": qualification.runtime_ref, "driver": ref(__file__),
               "scientific_admission_granted": False, "publication_authorised": False,
               "scope": "Actual synthetic native producer ancestry and reference catalogue preservation only"}
    try:
        receipt.update(qualification.run(), status="passed")
    except Exception as error:
        receipt["error"] = repr(error)
        raise
    finally:
        receipt.update(checks=qualification.checks, cli_calls=qualification.calls)
        save(qualification.output / "qualification.json", receipt)
    print(json.dumps({"status": "passed", "family": args.family, "checks": len(qualification.checks)}))


if __name__ == "__main__":
    main()
