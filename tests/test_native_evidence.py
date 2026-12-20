"""Retention checks for native evidence; these fixtures execute no native engines."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import retain_native_evidence as EVIDENCE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


class NativeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "runner-temp"
        self.source.mkdir()
        self.output = self.source / "native-evidence"

    def fixture(self, profile="routing"):
        runtime = self.source / "native-runtime/runtime.json"
        write_json(runtime, {"fixture": "retention only", "tools": {}})
        binary = {"path": str(self.source / "native-binary/dhe"), "sha256": "b" * 64}
        identity = {"path": str(runtime), "sha256": digest(runtime)}
        write_json(self.source / "native-runtime/bootstrap-receipt.json", {
            "schema_version": "native-bootstrap-1.0.0", "status": "pinned_and_runtime_verified",
            "binary": binary, "runtime": identity,
        })
        write_json(self.source / "native-runtime/runtime-verification.json", {
            "status": "passed", "offline_enforcement": "kernel seccomp",
        })
        names = ["routing"] if profile == "routing" else [
            "indoor-import", "indoor-analysis", "indoor-report-preparation", "indoor-report", "medallion"]
        steps = []
        for name in names:
            preparation = name == "indoor-report-preparation"
            receipt = self.source / f"native-receipts/{name}.receipt.json"
            write_json(receipt, {"status": "ready_for_native_p4_qualification" if preparation else "passed"})
            stdout = self.source / f"native-profile/{name}.stdout"
            stderr = self.source / f"native-profile/{name}.stderr"
            stdout.parent.mkdir(exist_ok=True)
            stdout.write_text(f"{name} retained stdout\n")
            stderr.write_bytes(b"")
            item = {
                "name": name, "status": "passed", "returncode": 0,
                "evidence_class": "fixture_preparation_only" if preparation else "native_execution",
                "receipt": {"path": str(self.source / "native-profile" / name / "receipt.json"),
                            "sha256": digest(receipt)},
                "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr),
            }
            steps.append(item)
            write_json(self.source / f"native-receipts/{name}.execution.json", item)
        qualification = {
            "schema_version": "native-suite-1.0.0", "status": "passed", "profile": profile,
            "binary": binary, "runtime": identity, "expected_compiled_commit": "a" * 40,
            "steps": steps, "scientific_admission_granted": False,
            "publication_authorised": False, "source_acquisition": False,
        }
        self.save_qualification(qualification)
        return qualification

    def save_qualification(self, value):
        write_json(self.source / "native-profile/qualification.json", value)
        write_json(self.source / "native-receipts/qualification.json", value)

    def stage(self, profile="routing", bootstrap="success", native="success"):
        return EVIDENCE.stage_evidence(self.source, self.output, profile, bootstrap, native)

    def test_complete_evidence_has_exact_bytes_and_a_valid_inventory(self):
        self.fixture()
        # The runtime directory also contains native binaries and downloaded archives.
        # Neither these nor generated analytical tables belong in the receipt upload.
        (self.source / "native-runtime/duckdb").write_bytes(b"unselected native binary")
        (self.source / "native-runtime/downloads").mkdir()
        (self.source / "native-runtime/downloads/archive.zip").write_bytes(b"unselected archive")
        write_json(self.source / "native-profile/routing/analytical-output.json", {"unselected": True})
        inventory = self.stage()
        self.assertEqual(inventory["status"], "complete")
        self.assertEqual(inventory["missing_required_files"], [])
        self.assertEqual(inventory["validation_errors"], [])
        self.assertEqual(len(inventory["files"]), 9)
        self.assertEqual(EVIDENCE.validate_inventory(self.output), [])
        for item in inventory["files"]:
            with self.subTest(path=item["path"]):
                staged = self.output / item["path"]
                self.assertEqual(staged.read_bytes(), (self.source / item["path"]).read_bytes())
                self.assertEqual(item["sha256"], digest(staged))
                self.assertEqual(item["size_bytes"], staged.stat().st_size)
        self.assertFalse((self.output / "native-runtime/duckdb").exists())
        self.assertFalse((self.output / "native-runtime/downloads").exists())
        self.assertFalse((self.output / "native-profile/routing").exists())
        self.assertFalse(inventory["scientific_admission_granted"])
        self.assertFalse(inventory["publication_authorised"])

    def test_receipts_only_upload_is_not_complete_success_evidence(self):
        self.fixture()
        shutil.rmtree(self.source / "native-runtime")
        shutil.rmtree(self.source / "native-profile")
        inventory = self.stage()
        self.assertEqual(inventory["status"], "invalid")
        self.assertEqual(len(inventory["files"]), 3)
        self.assertEqual(len(inventory["missing_required_files"]), 6)
        self.assertIn("native-runtime/runtime.json", inventory["missing_required_files"])
        self.assertIn("native-profile/routing.stderr", inventory["missing_required_files"])
        self.assertTrue(inventory["validation_errors"])
        self.assertTrue((self.output / "inventory.json").is_file())

    def test_each_required_success_file_is_required(self):
        self.fixture()
        required = [
            "native-runtime/bootstrap-receipt.json", "native-runtime/runtime-verification.json",
            "native-runtime/runtime.json", "native-profile/qualification.json",
            "native-receipts/qualification.json", "native-receipts/routing.receipt.json",
            "native-receipts/routing.execution.json", "native-profile/routing.stdout",
            "native-profile/routing.stderr",
        ]
        for index, relative in enumerate(required):
            with self.subTest(path=relative):
                original = (self.source / relative).read_bytes()
                (self.source / relative).unlink()
                self.output = self.source / f"evidence-{index}"
                inventory = self.stage()
                self.assertEqual(inventory["status"], "invalid")
                self.assertIn(relative, inventory["missing_required_files"])
                (self.source / relative).write_bytes(original)

    def test_recorded_runtime_receipt_and_log_hashes_are_checked(self):
        qualification = self.fixture()
        for index, relative in enumerate(("native-runtime/runtime.json",
                "native-receipts/routing.receipt.json", "native-profile/routing.stdout")):
            with self.subTest(path=relative):
                original = (self.source / relative).read_bytes()
                (self.source / relative).write_bytes(original + b"\n")
                self.output = self.source / f"changed-{index}"
                inventory = self.stage()
                self.assertEqual(inventory["status"], "invalid")
                self.assertTrue(any("sha256" in error for error in inventory["validation_errors"]))
                (self.source / relative).write_bytes(original)
        qualification["binary"]["sha256"] = "c" * 64
        self.save_qualification(qualification)
        self.output = self.source / "different-binary"
        self.assertEqual(self.stage()["status"], "invalid")

    def test_success_requires_the_actual_profile_steps_and_receipt_status(self):
        original = self.fixture()
        for index, mutation in enumerate(("profile", "steps", "status", "execution", "receipt")):
            with self.subTest(mutation=mutation):
                qualification = copy.deepcopy(original)
                if mutation == "profile":
                    qualification["profile"] = "care"
                elif mutation == "steps":
                    qualification["steps"] = []
                elif mutation == "status":
                    qualification["status"] = "failed"
                elif mutation == "execution":
                    write_json(self.source / "native-receipts/routing.execution.json", {"status": "failed"})
                else:
                    receipt = self.source / "native-receipts/routing.receipt.json"
                    write_json(receipt, {"status": "failed"})
                    qualification["steps"][0]["receipt"]["sha256"] = digest(receipt)
                    write_json(self.source / "native-receipts/routing.execution.json", qualification["steps"][0])
                self.save_qualification(qualification)
                self.output = self.source / f"inconsistent-{index}"
                self.assertEqual(self.stage()["status"], "invalid")
                self.fixture()

    def test_indoor_preparation_retains_its_distinct_status(self):
        self.fixture("indoor")
        inventory = self.stage("indoor")
        self.assertEqual(inventory["status"], "complete", inventory["validation_errors"])
        retained = json.loads((self.output / "native-receipts/indoor-report-preparation.receipt.json").read_text())
        self.assertEqual(retained["status"], "ready_for_native_p4_qualification")
        self.assertEqual(len(inventory["files"]), 25)

    def test_failed_bootstrap_retains_original_failure_and_inventory(self):
        receipt = self.source / "native-runtime/bootstrap-receipt.json"
        write_json(receipt, {"status": "failed", "error": "fixture bootstrap failure"})
        original = receipt.read_bytes()
        inventory = self.stage(bootstrap="failure", native="skipped")
        self.assertEqual(inventory["status"], "partial")
        self.assertEqual(inventory["upstream"], {"bootstrap": "failure", "native": "skipped"})
        self.assertEqual(inventory["files"][0]["path"], "native-runtime/bootstrap-receipt.json")
        self.assertEqual((self.output / "native-runtime/bootstrap-receipt.json").read_bytes(), original)
        self.assertEqual(receipt.read_bytes(), original)
        self.assertTrue(inventory["missing_required_files"])

    def test_copy_error_retains_other_files_and_records_the_failure(self):
        self.fixture()
        copyfile = shutil.copyfile

        def copy_with_one_failure(source, destination):
            if source.name == "routing.stdout":
                raise OSError("fixture copy failure")
            return copyfile(source, destination)

        with mock.patch.object(EVIDENCE.shutil, "copyfile", side_effect=copy_with_one_failure):
            inventory = self.stage()
        self.assertEqual(inventory["status"], "invalid")
        self.assertEqual(len(inventory["files"]), 8)
        self.assertTrue(any("fixture copy failure" in error for error in inventory["validation_errors"]))
        self.assertEqual(EVIDENCE.validate_inventory(self.output), [])

    def test_malformed_success_json_is_retained_and_reported(self):
        self.fixture()
        receipt = self.source / "native-runtime/bootstrap-receipt.json"
        receipt.write_bytes(b"incomplete JSON output\n")
        inventory = self.stage()
        self.assertEqual(inventory["status"], "invalid")
        self.assertEqual(len(inventory["files"]), 9)
        self.assertEqual((self.output / "native-runtime/bootstrap-receipt.json").read_bytes(), receipt.read_bytes())
        self.assertTrue(inventory["validation_errors"])

    def test_failed_native_execution_preserves_all_available_logs_and_failure_receipts(self):
        qualification = self.fixture()
        qualification.update(status="failed", error="fixture native failure")
        qualification["steps"][0].update(status="failed", returncode=1)
        self.save_qualification(qualification)
        failure = self.source / "native-receipts/routing.failure.json"
        write_json(failure, {"status": "failed", "error": "fixture producer failure"})
        inventory = self.stage(native="failure")
        self.assertEqual(inventory["status"], "partial")
        self.assertIn("native-receipts/routing.failure.json", [item["path"] for item in inventory["files"]])
        self.assertEqual((self.output / "native-receipts/routing.failure.json").read_bytes(), failure.read_bytes())
        self.assertEqual(json.loads((self.output / "native-profile/qualification.json").read_text())["status"], "failed")

    def test_skipped_execution_cannot_be_reclassified_from_stale_passed_receipts(self):
        self.fixture()
        inventory = self.stage(bootstrap="skipped", native="skipped")
        self.assertEqual(inventory["status"], "partial")

    def test_inventory_detects_later_missing_changed_and_unlisted_payloads(self):
        self.fixture()
        self.stage()
        stdout = self.output / "native-profile/routing.stdout"
        original = stdout.read_bytes()
        stdout.write_bytes(b"changed log\n")
        self.assertTrue(EVIDENCE.validate_inventory(self.output))
        stdout.unlink()
        self.assertTrue(EVIDENCE.validate_inventory(self.output))
        stdout.write_bytes(original)
        extra = self.output / "unexpected.txt"
        extra.write_text("not inventoried")
        self.assertTrue(EVIDENCE.validate_inventory(self.output))
        extra.unlink()
        self.assertEqual(EVIDENCE.validate_inventory(self.output), [])

    def test_retention_refuses_overwrite_and_does_not_follow_evidence_links(self):
        self.fixture()
        self.stage()
        original = (self.output / "inventory.json").read_bytes()
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual((self.output / "inventory.json").read_bytes(), original)
        self.output = self.source / "linked-input"
        log = self.source / "native-profile/routing.stdout"
        log.unlink()
        log.symlink_to(self.source / "native-runtime/runtime.json")
        inventory = self.stage()
        self.assertEqual(inventory["status"], "invalid")
        self.assertFalse((self.output / "native-profile/routing.stdout").exists())

    def test_cli_returns_nonzero_and_keeps_an_inventory_for_partial_evidence(self):
        command = [sys.executable, "-I", "-B", str(ROOT / "tools/retain_native_evidence.py"),
            "--source-root", str(self.source), "--output", str(self.output), "--profile", "routing",
            "--bootstrap-outcome", "failure", "--native-outcome", "skipped"]
        process = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertNotEqual(process.returncode, 0, process.stdout)
        self.assertEqual(json.loads((self.output / "inventory.json").read_text())["status"], "partial")
        self.fixture()
        self.output = self.source / "successful-cli"
        command[command.index("--output") + 1] = str(self.output)
        command[command.index("--bootstrap-outcome") + 1] = "success"
        command[command.index("--native-outcome") + 1] = "success"
        process = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads((self.output / "inventory.json").read_text())["status"], "complete")

    def test_workflow_always_stages_and_uploads_one_container_resolved_directory(self):
        import yaml
        steps = yaml.safe_load((ROOT / ".github/workflows/native-qualification.yml").read_text())["jobs"]["linux"]["steps"]
        by_id = {step["id"]: step for step in steps if "id" in step}
        stage = by_id["native-evidence"]
        self.assertEqual(stage["if"], "always()")
        self.assertIn('"$RUNNER_TEMP/native-evidence"', stage["run"])
        self.assertIn('"$GITHUB_OUTPUT"', stage["run"])
        self.assertLess(stage["run"].index("GITHUB_OUTPUT"), stage["run"].index("retain_native_evidence.py"))
        self.assertEqual(stage["env"]["BOOTSTRAP_OUTCOME"], "${{ steps.native-bootstrap.outcome }}")
        self.assertEqual(stage["env"]["NATIVE_OUTCOME"], "${{ steps.native-producers.outcome }}")
        self.assertNotIn("${{ runner.temp }}", stage["run"])
        upload = next(step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@"))
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "${{ steps.native-evidence.outputs.directory }}")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertLess(steps.index(stage), steps.index(upload))


if __name__ == "__main__":
    unittest.main()
