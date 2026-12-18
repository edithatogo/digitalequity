"""Maintenance adoption must fail closed on unsafe or ambiguous source changes."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_maintenance_contract import inspect, read_regular


class MaintenanceContractTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name) / "repository"
        (self.root / ".github/workflows").mkdir(parents=True)
        self.pin = "b" * 40
        self.config = {
            "schema_version": 1,
            "repository": "edithatogo/digitalequity",
            "upstream": {"repository": "edithatogo/repository-standards",
                         "revision": self.pin,
                         "component": ".github/workflows/rust-audit.yml"},
            "dependency_provider": "renovate",
            "automatic_merge": False,
            "research_data_upload": False,
            "paid_compute": False,
            "new_credentials": False,
        }
        self.workflow = (
            "name: Minimal fixture\non:\n  pull_request:\n"
            "permissions:\n  contents: read\njobs:\n  advisory:\n"
            "    uses: edithatogo/repository-standards/.github/workflows/rust-audit.yml@" + self.pin + "\n"
            "  source:\n    runs-on: ubuntu-24.04\n    steps:\n"
            "      - uses: actions/checkout@" + "c" * 40 + "\n"
            "        with:\n          persist-credentials: false\n"
        )
        self.write_config(self.config)
        self.write_workflow(self.workflow)
        (self.root / "renovate.json").write_text(json.dumps({
            "extends": ["local>edithatogo/renovate-config"]}), encoding="utf-8")

    def write_config(self, value):
        (self.root / ".github/repository-standards.json").write_text(json.dumps(value), encoding="utf-8")

    def write_workflow(self, text):
        (self.root / ".github/workflows/fixture.yml").write_text(text, encoding="utf-8")

    def result(self, tracked=()):
        return inspect(self.root, list(tracked))

    def assert_failure(self, phrase):
        result = self.result()
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any(phrase in failure for failure in result["failures"]), result)

    def test_valid_pins_pass_without_claiming_execution_or_licence(self):
        result = self.result()
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual(result["open_gates"]["repository_licence"], "owner_decision_required")
        self.assertEqual(result["open_gates"]["hosted_execution"], "not_established_by_source_check")
        self.assertEqual(result["open_gates"]["native_spatial_runtime"], "separate_qualification_required")
        self.assertEqual(len(result["source_sha256"][".github/workflows/fixture.yml"]), 64)
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_existing_licence_is_presence_only(self):
        (self.root / "LICENSE").write_text("not legal advice", encoding="utf-8")
        result = self.result()
        self.assertEqual(result["open_gates"]["repository_licence"], "present_not_legally_assessed")

    def test_floating_or_dynamic_action_rejected(self):
        for reference in ("v4", "main", "${{ inputs.ref }}"):
            with self.subTest(reference=reference):
                self.write_workflow(self.workflow.replace("c" * 40, reference))
                self.assert_failure("full commit pin")

    def test_wrong_standard_revision_rejected(self):
        self.write_workflow(self.workflow.replace(self.pin, "d" * 40))
        self.assert_failure("standards revision disagree")

    def test_multiple_standard_callers_rejected(self):
        self.write_workflow(self.workflow + "  other:\n    uses: edithatogo/repository-standards/.github/workflows/rust-audit.yml@" + self.pin + "\n")
        self.assert_failure("exactly one")

    def test_missing_read_only_default_rejected(self):
        self.write_workflow(self.workflow.replace("permissions:\n  contents: read\n", ""))
        self.assert_failure("contents-read")

    def test_write_permission_rejected(self):
        self.write_workflow(self.workflow.replace("contents: read", "contents: read\n  issues: write"))
        self.assert_failure("write permission")

    def test_inline_permissions_not_silently_interpreted(self):
        self.write_workflow(self.workflow.replace("  source:\n", "  source:\n    permissions: {contents: write}\n"))
        self.assert_failure("inline permissions")

    def test_privileged_triggers_and_inherited_secrets_rejected(self):
        for replacement in ("  pull_request_target:", "  workflow_run:", "  secrets: inherit"):
            with self.subTest(replacement=replacement):
                self.write_workflow(self.workflow.replace("  pull_request:", replacement))
                self.assert_failure("privileged trigger or inherited secrets")

    def test_persisted_checkout_credentials_rejected(self):
        self.write_workflow(self.workflow.replace("persist-credentials: false", "persist-credentials: true"))
        self.assert_failure("credentials must not persist")

    def test_unapproved_capabilities_rejected(self):
        for key in ("automatic_merge", "research_data_upload", "paid_compute", "new_credentials"):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.config)
                changed[key] = True
                self.write_config(changed)
                self.assert_failure("unadmitted maintenance capability")

    def test_dependency_provider_and_preset_preserved(self):
        self.write_config({**self.config, "dependency_provider": "dependabot"})
        self.assert_failure("Renovate provider")
        self.write_config(self.config)
        (self.root / "renovate.json").write_text('{"extends":[]}', encoding="utf-8")
        self.assert_failure("Renovate preset absent")

    def test_invalid_configuration_types_fail_with_receipt(self):
        cases = ([], None, {**self.config, "upstream": []},
                 {**self.config, "upstream": None}, {**self.config, "schema_version": True})
        for value in cases:
            with self.subTest(value=value):
                self.write_config(value)
                self.assertEqual(self.result()["status"], "fail")

    def test_wrong_reusable_component_rejected(self):
        changed = copy.deepcopy(self.config)
        changed["upstream"]["component"] = ".github/workflows/other.yml"
        self.write_config(changed)
        self.assert_failure("component")

    def test_invalid_renovate_type_fails_with_receipt(self):
        (self.root / "renovate.json").write_text("[]", encoding="utf-8")
        self.assertEqual(self.result()["status"], "fail")

    def test_tracked_local_only_material_rejected(self):
        for name in ("data/real.csv", "artifacts/native.zip", "outputs/real.csv", "secrets/token",
                     "runtime.local.json", "project/.env"):
            with self.subTest(name=name):
                result = self.result([name])
                self.assertEqual(result["status"], "fail")
                self.assertIn(name, result["failures"][-1])

    def test_synthetic_receipt_paths_permitted(self):
        result = self.result(["conductor/verification/synthetic/receipt.json", "tests/fixtures/example.csv"])
        self.assertEqual(result["status"], "pass", result)

    def test_symlink_and_parent_escape_rejected(self):
        target = self.root / "renovate.json"
        (self.root / "alias.json").symlink_to(target)
        for relative in ("alias.json", "../outside.json"):
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                read_regular(self.root, relative)

    def test_symlinked_policy_input_fails_with_receipt(self):
        policy = self.root / ".github/repository-standards.json"
        actual = self.root / "actual.json"
        policy.rename(actual)
        policy.symlink_to(actual)
        self.assert_failure("symlink not admitted")

    def test_output_within_source_repository_refused(self):
        command = Path(__file__).resolve().parents[1] / "tools/check_maintenance_contract.py"
        output = self.root / "receipt.json"
        result = subprocess.run([sys.executable, "-I", "-B", str(command), "--repository", str(self.root),
                                 "--output", str(output)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(output.exists())

    def test_existing_receipt_is_not_overwritten(self):
        command = Path(__file__).resolve().parents[1] / "tools/check_maintenance_contract.py"
        output = Path(self.work.name) / "receipt.json"
        output.write_text("previous evidence", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", "-B", str(command), "--repository", str(self.root),
                                 "--output", str(output)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(output.read_text(encoding="utf-8"), "previous evidence")


if __name__ == "__main__":
    unittest.main()
