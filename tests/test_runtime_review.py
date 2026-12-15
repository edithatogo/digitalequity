#!/usr/bin/env python3
"""Focused actual-CLI regressions for provenance closure and spatial output checks.

Development-only standard-library driver. Sources are copied into its work
folder before intentional mutations; repository fixtures remain unchanged.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG: argparse.Namespace


def load(path):
    return json.loads(pathlib.Path(path).read_text())


def dump(path, value):
    pathlib.Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


class RuntimeReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = CONFIG.work_dir.resolve()
        cls.work.mkdir(parents=True, exist_ok=True)
        cls.binary = cls.work / "dhe-frozen"
        shutil.copy2(CONFIG.binary.resolve(), cls.binary)
        cls.executable_sha256 = sha(cls.binary)
        cls.runtime = CONFIG.runtime.resolve()
        cls.geography = cls.work / "sources/geography"
        cls.canonical = cls.work / "sources/canonical"
        shutil.copytree(ROOT / "fixtures/foundation/geography", cls.geography)
        shutil.copytree(ROOT / "fixtures/foundation/runtime", cls.canonical)
        (cls.work / "jobs").mkdir()
        cls.geography_job = cls.absolute_job(cls.geography / "job-mb2021.json")
        cls.first, cls.geography_output = cls.run_job("geography-parent", cls.geography_job)
        cls.first_manifest = load(cls.geography_output / "manifest.json")
        cls.call(["manifest", "verify", "--input", cls.geography_output / "manifest.json"], "verify-parent")

        # The middle run adds one independent canonical area. Its output carries
        # the parent's source/terms receipts, so the next run tests two levels.
        middle_job = cls.absolute_job(cls.canonical / "job.json")
        values = load(cls.canonical / "area.json")[:1]
        values[0]["area_code"] = "review-extra"
        values[0]["area_name"] = "Synthetic review-only additional area"
        middle_asset = cls.work / "sources/middle-area.json"
        dump(middle_asset, values)
        middle_job["assets"][0]["path"] = str(middle_asset)
        middle_job["assets"][0]["receipt"].update(
            source_release_id="runtime_review_middle_v1", asset_uri=str(middle_asset), sha256=sha(middle_asset))
        middle_job["dependencies"] = [cls.dependency(cls.geography_output)]
        _, cls.middle_output = cls.run_job("middle", middle_job)
        cls.child_job = {
            "operation": "crosswalk", "assets": [],
            "parameters": {
                "source_area_type": "MB", "source_geography_version": "ASGS2021", "source_codes": ["00123"],
                "target_area_type": "MB", "target_geography_version": "ASGS2021", "target_codes": ["00123"],
                "reference_period": "2021", "period_type": "calendar_year", "date_precision": "year",
                "verify_candidates": True,
            },
            "dependencies": [cls.dependency(cls.middle_output)],
        }
        _, cls.child_output = cls.run_job("grandchild-control", cls.child_job)
        cls.call(["manifest", "verify", "--input", cls.child_output / "manifest.json"], "verify-grandchild")

    @staticmethod
    def absolute_job(path):
        value = load(path)
        for asset in value["assets"]:
            for field in ("path", "terms_path"):
                if field in asset:
                    asset[field] = str((path.parent / asset[field]).resolve())
        return value

    @staticmethod
    def dependency(output):
        path = output / "bundle.json"
        return {"path": str(path), "sha256": sha(path)}

    @classmethod
    def call(cls, arguments, label, success=True, cwd=None):
        process = subprocess.run(
            [str(cls.binary), "--runtime", str(cls.runtime), "--offline", *map(str, arguments)],
            cwd=cwd or ROOT, capture_output=True, text=True, timeout=180,
        )
        (cls.work / f"{label}.stdout.json").write_text(process.stdout)
        (cls.work / f"{label}.stderr.txt").write_text(process.stderr)
        try:
            value = json.loads(process.stdout if process.stdout.strip() else process.stderr)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"{label}: invalid CLI JSON: {process.stdout!r} {process.stderr!r}") from exc
        if success:
            if process.returncode or value.get("status") != "passed":
                raise AssertionError(f"{label}: unexpected failure: {value}")
        elif process.returncode == 0 or value.get("status") != "failed":
            raise AssertionError(f"{label}: invalid input unexpectedly accepted: {value}")
        return value

    @classmethod
    def run_job(cls, name, job, success=True):
        job_path = cls.work / "jobs" / f"{name}.json"
        output = cls.work / name
        dump(job_path, job)
        value = cls.call(["run", "--job", job_path, "--output", output], name, success)
        if not success and output.exists():
            raise AssertionError(f"{name}: failed run published partial output")
        return value, output

    def copy_output(self, name):
        output = self.work / name
        shutil.copytree(self.geography_output, output)
        return output

    @staticmethod
    def replace_manifest(output, manifest):
        """Update both metadata copies to exercise deeper semantic checks."""
        bundle = load(output / "bundle.json")
        manifests = bundle["tables"]["run_manifest"]["rows"]
        for i, value in enumerate(manifests):
            if value["run_id"] == manifest["run_id"]:
                manifests[i] = manifest
        dump(output / "manifest.json", manifest)
        dump(output / "bundle.json", bundle)

    def test_original_geography_job_replays_same_identity_and_content(self):
        original_path = self.geography_output / "job.original.json"
        original = load(original_path)
        self.assertNotIn("crs_operations", original["parameters"])
        self.assertEqual(len(self.first_manifest["crs_operations"]), 1)
        self.assertIn("crs_operations", self.first_manifest["parameters"])
        output = self.work / "original-job-replay"
        result = self.call(["run", "--job", original_path, "--output", output], "original-job-replay")
        self.assertEqual(result["run_id"], self.first["run_id"])
        self.assertEqual({r["table"]: r["content_sha256"] for r in result["outputs"]},
                         {r["table"]: r["content_sha256"] for r in self.first["outputs"]})
        inventory = {r["path"]: r["sha256"] for r in self.first_manifest["parameters"]["artifact_files"]}
        self.assertEqual(inventory["job.original.json"], sha(original_path))
        self.assertEqual(self.first_manifest["parameters"]["executable_sha256"], self.executable_sha256)

    def test_code_revision_is_bound_to_binary_not_invocation_directory(self):
        elsewhere = self.work / "outside-any-git-checkout"
        elsewhere.mkdir()
        output = self.work / "replay-outside-checkout"
        result = self.call(
            ["run", "--job", self.geography_output / "job.original.json", "--output", output],
            "replay-outside-checkout", cwd=elsewhere)
        manifest = load(output / "manifest.json")
        self.assertEqual(result["run_id"], self.first["run_id"])
        self.assertEqual(manifest["code_commit"], self.first_manifest["code_commit"])
        self.assertEqual(manifest["parameters"]["code_commit_basis"], "embedded build checkout revision")
        self.assertIsInstance(manifest["parameters"]["build_source_dirty"], bool)

    def test_input_receipts_tampering_and_removal_are_rejected(self):
        for name, mutation in [("receipts-tamper", "tamper"), ("receipts-delete", "delete")]:
            with self.subTest(mutation=mutation):
                output = self.copy_output(name)
                path = output / "input-receipts.json"
                if mutation == "tamper":
                    dump(path, [])
                else:
                    path.unlink()
                failed = self.call(["manifest", "verify", "--input", output / "manifest.json"], name, success=False)
                self.assertTrue(failed["error"])

        # Updating a file hash cannot erase the required source/terms closure.
        output = self.copy_output("receipts-rehashed-removal")
        receipt_path = output / "input-receipts.json"
        dump(receipt_path, [])
        manifest = load(output / "manifest.json")
        for item in manifest["parameters"]["artifact_files"]:
            if item["path"] == "input-receipts.json":
                item["sha256"] = sha(receipt_path)
        self.replace_manifest(output, manifest)
        failed = self.call(["manifest", "verify", "--input", output / "manifest.json"], "receipts-rehashed-removal", success=False)
        self.assertIn("terms receipts do not cover", failed["error"])

        # Removing the mandatory inventory entry is independently prohibited.
        output = self.copy_output("receipts-unlisted-removal")
        (output / "input-receipts.json").unlink()
        manifest = load(output / "manifest.json")
        manifest["parameters"]["artifact_files"] = [r for r in manifest["parameters"]["artifact_files"] if r["path"] != "input-receipts.json"]
        self.replace_manifest(output, manifest)
        failed = self.call(["manifest", "verify", "--input", output / "manifest.json"], "receipts-unlisted-removal", success=False)
        self.assertIn("required artifact is not hashed: input-receipts.json", failed["error"])

    def test_stale_ancestor_source_blocks_dependent_processing(self):
        path = self.geography / "boundaries-2021.geojson"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b"\n ")
            failed, _ = self.run_job("stale-grandparent-source", self.child_job, success=False)
            self.assertIn("checksum mismatch", failed["error"])
            self.assertIn(path.name, failed["error"])
            failed = self.call(["manifest", "verify", "--input", self.child_output / "manifest.json"], "stale-source-invalidates-existing-grandchild", success=False)
            self.assertIn("checksum mismatch", failed["error"])
        finally:
            path.write_bytes(original)

    def test_ancestor_terms_are_flattened_and_tamper_rejected(self):
        receipts = load(self.child_output / "input-receipts.json")
        source_ids = {r["source_release_id"] for r in receipts if "source_release_id" in r}
        inputs = load(self.child_output / "manifest.json")["inputs"]
        self.assertEqual(source_ids, {r["source_release_id"] for r in inputs})
        self.assertEqual(source_ids, {"mb2021", "runtime_review_middle_v1"})
        ancestor = next(r for r in receipts if r.get("source_release_id") == "mb2021")
        self.assertEqual(pathlib.Path(ancestor["terms"]), self.geography / "terms.txt")
        path = self.geography / "terms.txt"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b"\nIntentional review mutation.\n")
            failed, _ = self.run_job("stale-grandparent-terms", self.child_job, success=False)
            self.assertIn("checksum mismatch", failed["error"])
            self.assertIn(str(path), failed["error"])
            failed = self.call(["manifest", "verify", "--input", self.child_output / "manifest.json"], "stale-terms-invalidates-existing-grandchild", success=False)
            self.assertIn("checksum mismatch", failed["error"])
        finally:
            path.write_bytes(original)

    def test_derived_dependency_cannot_omit_its_producing_manifest(self):
        orphan = self.work / "orphan-derived"
        orphan.mkdir()
        bundle = load(self.geography_output / "bundle.json")
        bundle["tables"]["area"]["rows"][0]["area_name"] = "Changed without reprocessing"
        dump(orphan / "bundle.json", bundle)
        # Declaring the original source and terms does not prove that these
        # changed derived rows came from the recorded producing run.
        job = copy.deepcopy(self.child_job)
        job["assets"] = copy.deepcopy(self.geography_job["assets"])
        job["dependencies"] = [self.dependency(orphan)]
        failed, _ = self.run_job("orphan-derived-rejected", job, success=False)
        self.assertIn("derived dependency requires its producing manifest", failed["error"])

    def test_vector_wrapper_cannot_read_an_unreceipted_source(self):
        for family, role in [("coverage", "coverage"), ("interventions", "interventions")]:
            with self.subTest(family=family):
                fixture = self.work / "sources" / family
                shutil.copytree(ROOT / "fixtures/foundation" / family, fixture)
                job = self.absolute_job(fixture / "job.json")
                asset = next(a for a in job["assets"] if a["role"] == role)
                source = pathlib.Path(asset["path"])
                layer = load(source).get("name", source.stem)
                wrapper = fixture / "wrapper.json"
                wrapper.write_text(
                    '<OGRVRTDataSource><OGRVRTLayer name="wrapper">'
                    f'<SrcDataSource>{escape(str(source))}</SrcDataSource>'
                    f'<SrcLayer>{escape(layer)}</SrcLayer>'
                    '</OGRVRTLayer></OGRVRTDataSource>')
                asset["path"] = str(wrapper)
                asset["receipt"].update(asset_uri=str(wrapper), sha256=sha(wrapper))
                failed, _ = self.run_job(f"{family}-vrt-rejected", job, success=False)
                self.assertIn("self-contained GeoJSON or ESRIJSON", failed["error"])

    def test_valid_point_cannot_be_published_as_multipolygon(self):
        job = self.absolute_job(self.canonical / "job.json")
        values = load(self.canonical / "area.json")
        # Reuse independently qualified POINT WKB; corrupt bytes would not test
        # the missing valid-but-wrong-type invariant.
        facility = load(ROOT / "fixtures/foundation/routing/facilities.bundle.json")
        point = facility["tables"]["facility"]["rows"][0]["geometry"]
        self.assertTrue(point.startswith("0101000000"))
        values[0]["geometry"] = point
        path = self.work / "sources/wrong-output-type.json"
        dump(path, values)
        job["assets"][0]["path"] = str(path)
        job["assets"][0]["receipt"].update(sha256=sha(path), asset_uri=str(path))
        failed, _ = self.run_job("valid-point-as-area", job, success=False)
        # The typed WKB prefix guard can reject this before Parquet is
        # written; the physical output check remains a second boundary.
        error = failed["error"]
        self.assertTrue("geometry in area" in error or
                        ("area row contract" in error and "0106000000" in error), error)

    def test_utc_spellings_and_fractional_seconds_compare_as_instants(self):
        baseline = load(ROOT / "fixtures/contracts/minimal.json")
        cases = [
            ("equal-z-offset", "2026-01-01T01:00:00Z", "2026-01-01T01:00:00+00:00", False),
            ("equal-offset-z", "2026-01-01T01:00:00+00:00", "2026-01-01T01:00:00Z", False),
            ("fraction-after-whole", "2026-01-01T01:00:00Z", "2026-01-01T01:00:00.1+00:00", True),
            ("fraction-increasing", "2026-01-01T01:00:00.09Z", "2026-01-01T01:00:00.1+00:00", True),
            ("fraction-equal", "2026-01-01T01:00:00.100Z", "2026-01-01T01:00:00.10+00:00", False),
            ("fraction-reversed", "2026-01-01T01:00:00.2+00:00", "2026-01-01T01:00:00.1Z", False),
        ]
        for name, start, end, valid in cases:
            with self.subTest(case=name):
                value = copy.deepcopy(baseline)
                source = value["tables"]["source_release"]["rows"][0]
                source.update(observed_start=start, observed_end=end)
                path = self.work / "jobs" / f"{name}.json"
                dump(path, value)
                result = self.call(["contracts", "validate", "--input", path], name, success=valid)
                if not valid:
                    self.assertIn("invalid half-open date interval", result["error"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=pathlib.Path, default=ROOT / "target/debug/dhe")
    parser.add_argument("--runtime", type=pathlib.Path, default=ROOT / "runtime.local.json")
    parser.add_argument("--work-dir", type=pathlib.Path)
    CONFIG, remaining = parser.parse_known_args()
    if CONFIG.work_dir is None:
        CONFIG.work_dir = pathlib.Path(tempfile.mkdtemp(prefix="dhe-runtime-review-"))
    program = unittest.main(argv=[sys.argv[0], *remaining], exit=False, verbosity=2)
    summary = {"status": "passed" if program.result.wasSuccessful() else "failed",
               "tests_run": program.result.testsRun, "failures": len(program.result.failures),
               "errors": len(program.result.errors), "work_dir": str(CONFIG.work_dir),
               "executable_sha256": getattr(RuntimeReview, "executable_sha256", None),
               "scope": "actual offline Rust CLI: terms/provenance closure, original replay, output geometry type, UTC intervals"}
    dump(CONFIG.work_dir / "review-summary.json", summary)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if program.result.wasSuccessful() else 1)
