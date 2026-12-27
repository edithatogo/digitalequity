"""Harness refusal cases use temporary source repositories and harmless commands."""

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify


class VerificationHarnessTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.root = self.work / "source"
        self.root.mkdir()
        (self.root / "fixture.txt").write_text("synthetic fixture\n")
        for args in (("init", "-q", "-b", "main"), ("add", "."),
                     ("-c", "user.name=Harness fixture", "-c", "user.email=fixture@example.invalid",
                      "commit", "-q", "-m", "Synthetic source")):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        self.output = verify.new_output_directory(self.root, self.work / "evidence")
        self.calls = []
        self.exit_codes = {}

    def fake_runner(self, check, root, log):
        self.calls.append(check.name)
        log.write_text("synthetic command diagnostic\n")
        return {"exit_code": self.exit_codes.get(check.name, 0), "duration_seconds": 0,
                "log_truncated": False, "reason": None}

    def run_checks(self, checks, runner=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify.run_checks(self.root, self.output, checks, runner or self.fake_runner)

    def test_failed_prerequisite_blocks_dependents_and_independent_checks_continue(self):
        self.exit_codes["build"] = 7
        checks = [verify.Check("build", ("synthetic",)),
                  verify.Check("parity", ("synthetic",), ("build",)),
                  verify.Check("independent", ("synthetic",))]
        results, commands, _ = self.run_checks(checks)
        self.assertEqual([row["result"] for row in results], ["fail", "skip", "pass"])
        self.assertEqual(self.calls, ["build", "independent"])
        self.assertEqual(commands[0]["exit_code"], 7)
        self.assertIsNone(commands[1]["exit_code"])

    def test_empty_and_ambiguous_plans_are_rejected(self):
        cases = ([], [verify.Check("empty", ())],
                 [verify.Check("same", ("x",)), verify.Check("same", ("y",))],
                 [verify.Check("dependent", ("x",), ("missing",))])
        for checks in cases:
            with self.subTest(checks=checks), self.assertRaises(ValueError):
                verify.validate_plan(checks)

    def test_missing_required_source_is_a_failure_without_execution(self):
        results, _, _ = self.run_checks([verify.Check("source", ("synthetic",), inputs=("absent.py",))])
        self.assertEqual(results[0]["result"], "fail")
        self.assertEqual(self.calls, [])

    def test_missing_program_fails_and_retains_command_log(self):
        checks = [verify.Check("missing", (str(self.work / "unavailable-program"),))]
        results, commands, artifacts = self.run_checks(checks, verify.run_command)
        self.assertEqual(results[0]["result"], "fail")
        self.assertEqual(commands[0]["exit_code"], 127)
        self.assertEqual(len(artifacts), 1)
        self.assertTrue((self.output / artifacts[0]).is_file())

    def test_zero_exit_without_required_receipt_fails(self):
        checks = [verify.Check("receipt", ("synthetic",), outputs=("missing.json",))]
        results, _, _ = self.run_checks(checks)
        self.assertEqual(results[0]["result"], "fail")
        self.assertIn("evidence is missing", results[0]["reason"])

    def test_zero_exit_without_log_does_not_pass(self):
        def no_log(check, root, log):
            return {"exit_code": 0, "duration_seconds": 0}
        results, _, _ = self.run_checks([verify.Check("empty", ("synthetic",))], no_log)
        self.assertEqual(results[0]["result"], "fail")

    def test_existing_receipt_is_not_overwritten(self):
        previous = self.output / "receipt.json"
        previous.write_text("retained evidence")
        results, _, _ = self.run_checks([verify.Check("receipt", ("synthetic",), outputs=("receipt.json",))])
        self.assertEqual(results[0]["result"], "fail")
        self.assertEqual(previous.read_text(), "retained evidence")
        self.assertEqual(self.calls, [])

    def test_output_directory_must_be_new_and_external(self):
        for path in (self.output, self.root / "new-output"):
            with self.subTest(path=path), self.assertRaises((ValueError, FileExistsError)):
                verify.new_output_directory(self.root, path)

    def test_symlinked_destination_is_rejected(self):
        alias = self.work / "alias"
        alias.symlink_to(self.output, target_is_directory=True)
        with self.assertRaises(ValueError):
            verify.new_output_directory(self.root, alias / "new-output")
        with self.assertRaises(ValueError):
            verify.write_json(alias / "new.json", {})
        self.assertFalse((self.output / "new.json").exists())

    def test_symlinked_source_input_is_rejected(self):
        (self.root / "alias.txt").symlink_to(self.root / "fixture.txt")
        results, _, _ = self.run_checks([verify.Check("source", ("synthetic",), inputs=("alias.txt",))])
        self.assertEqual(results[0]["result"], "fail")
        self.assertEqual(self.calls, [])

    def test_log_capture_is_bounded_without_changing_exit_status(self):
        code = f"import sys; sys.stdout.buffer.write(b'x' * {verify.MAX_LOG_BYTES * 3})"
        results, commands, artifacts = self.run_checks(
            [verify.Check("verbose", (sys.executable, "-I", "-B", "-c", code))], verify.run_command)
        self.assertEqual(results[0]["result"], "pass")
        self.assertTrue(commands[0]["log_truncated"])
        self.assertEqual((self.output / artifacts[0]).stat().st_size, verify.MAX_LOG_BYTES)

    def test_command_timeout_fails(self):
        command = (sys.executable, "-I", "-B", "-c", "import time; time.sleep(5)")
        results, _, _ = self.run_checks([verify.Check("timeout", command, timeout_seconds=0.1)], verify.run_command)
        self.assertEqual(results[0]["result"], "fail")
        self.assertIn("time limit", results[0]["reason"])

    def test_empty_and_missing_test_files_cannot_pass(self):
        directory = self.root / "tests"
        directory.mkdir()
        (directory / "test_empty.py").write_text("# Deliberately contains no test cases.\n")
        for name in ("test_empty.py", "test_missing.py"):
            with self.subTest(name=name):
                result = subprocess.run([sys.executable, "-I", "-B", "-c", verify.TEST_RUNNER,
                                         str(self.root), name], capture_output=True, check=False)
                self.assertNotEqual(result.returncode, 0)

    def test_skipped_or_expected_failure_test_cannot_pass(self):
        directory = self.root / "tests"
        directory.mkdir()
        for decoration, statement in (("unittest.skip('missing prerequisite')", "pass"),
                                      ("unittest.expectedFailure", "self.fail('not qualified')")):
            (directory / "test_incomplete.py").write_text(
                "import unittest\nclass Incomplete(unittest.TestCase):\n"
                f"    @{decoration}\n    def test_required(self):\n        {statement}\n")
            with self.subTest(decoration=decoration):
                result = subprocess.run([sys.executable, "-I", "-B", "-c", verify.TEST_RUNNER,
                                         str(self.root), "test_incomplete.py"], capture_output=True, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"did not execute every case", result.stderr)

    def test_empty_required_dependency_declaration_fails(self):
        (self.root / "requirements-description.txt").write_text("# Nothing pinned.\n")
        check = verify.plan(self.root, self.output, ("continuation",))[0]
        results, _, _ = self.run_checks([check], verify.run_command)
        self.assertEqual(results[0]["result"], "fail")

    def test_spatial_reference_uses_the_existing_numerical_lock(self):
        checks = verify.plan(ROOT, self.output, ("continuation", "estimator"))
        unit, = [c for c in checks if c.name == "continuation/test_track23_spatial_equity"]
        self.assertEqual(unit.command[-1], "test_track23_spatial_equity.py")
        reference, = [c for c in checks if c.name == "estimator/spatial-reference"]
        self.assertEqual(reference.dependencies, ("estimator/python-dependencies",))
        self.assertEqual(reference.inputs, ("tests/verify_track23_spatial_reference.py",
                                            "frontier/spatial_equity_decomposition.py"))
        self.assertEqual(reference.command[1:], ("-I", "-B", str(ROOT / reference.inputs[0])))
        self.assertEqual(dict(reference.environment), {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})

    def test_public_support_uses_only_offline_fixtures_in_continuation(self):
        names = ("audit_vintages", "mbsp_award_history", "mbsp_funding_audit", "gp_billing",
                 "licensed_facilities", "ed_activity", "jasper_palmerston", "jasper_power",
                 "priority_links")
        checks = verify.plan(ROOT, self.output, ("continuation",))
        for name in names:
            with self.subTest(module=name):
                filename = f"test_{name}.py"
                matches = [c for c in checks if c.name == f"continuation/test_{name}"]
                self.assertEqual(len(matches), 1)
                case = matches[0]
                self.assertTrue((ROOT / "tests" / filename).is_file())
                self.assertEqual(case.inputs, (f"tests/{filename}",))
                self.assertEqual(case.command[-1], filename)
                self.assertEqual(case.dependencies, ("continuation/python-dependencies",)
                                 if name in ("gp_billing", "ed_activity") else ())
        self.assertFalse(any(arg.startswith(("--source", "--input", "--online"))
                             for check in checks for arg in check.command))

    def test_medallion_cli_requires_current_build_and_retained_receipt(self):
        checks = verify.plan(ROOT, self.output, ("contracts",))
        matching = [check for check in checks if check.name == "contracts/medallion-cli"]
        self.assertEqual(len(matching), 1)
        check = matching[0]
        self.assertEqual(check.dependencies, ("contracts/rust-build", "contracts/python-dependencies"))
        self.assertEqual(check.outputs, ("qualified-medallion-cli.json",))
        self.assertEqual(dict(check.environment)["DHE_BINARY"], str(ROOT / "target/debug/dhe"))
        self.assertIn(str(ROOT / "tools/check_medallion.py"), check.command)

    def test_python_medallion_cli_requires_current_build_and_its_own_receipt(self):
        checks = verify.plan(ROOT, self.output, ("contracts",))
        matching = [check for check in checks if check.name == "contracts/python-medallion-cli"]
        self.assertEqual(len(matching), 1)
        check = matching[0]
        self.assertEqual(check.dependencies, ("contracts/rust-build", "contracts/python-dependencies"))
        self.assertEqual(check.outputs, ("qualified-python-medallion-cli.json",))
        self.assertEqual(dict(check.environment)["DHE_BINARY"], str(ROOT / "target/debug/dhe"))
        self.assertIn(str(ROOT / "tests/qualify_python_medallion.py"), check.command)
        self.assertIn("--receipt", check.command)

    def test_profile_and_check_order_is_canonical(self):
        profiles = verify.selected_profiles(["automation", "contracts", "automation"])
        self.assertEqual(profiles, ("contracts", "automation"))
        self.assertEqual(verify.selected_profiles(["all"]), verify.PROFILES)
        first = verify.plan(ROOT, self.output, profiles)
        second = verify.plan(ROOT, self.output, profiles)
        self.assertEqual(first, second)
        verify.validate_plan(first)

    def test_native_runtime_and_packaging_are_not_software_profiles(self):
        commands = [check.command for check in verify.plan(ROOT, self.output, verify.PROFILES)]
        for forbidden in ("test_native_routing.py", "test_runtime_review.py", "test_spatial_fixtures.py",
                          "package_qualified_binary.py", "test_*.py", "cargo fetch", "pip install"):
            self.assertFalse(any(forbidden in argument for command in commands for argument in command), forbidden)

    def test_dirty_source_has_truthful_immutable_revision_and_working_identity(self):
        clean = verify.source_identity(self.root)
        (self.root / "fixture.txt").write_text("changed synthetic fixture\n")
        dirty = verify.source_identity(self.root)
        self.assertFalse(clean["dirty"])
        self.assertTrue(dirty["dirty"])
        self.assertEqual(clean["revision"], dirty["revision"])
        self.assertEqual(clean["head_tree"], dirty["head_tree"])
        self.assertNotEqual(clean["working_files_sha256"], dirty["working_files_sha256"])

    def test_source_inventory_never_follows_symlink_contents(self):
        external = self.work / "external.txt"
        external.write_text("first value")
        (self.root / "link").symlink_to(external)
        before = verify.source_identity(self.root)
        external.write_text("different value")
        self.assertEqual(before, verify.source_identity(self.root))

    def test_shared_schema_is_unmodified_and_success_receipt_conforms(self):
        import jsonschema
        schema_path = ROOT / verify.SCHEMA_PATH
        self.assertEqual(hashlib.sha256(schema_path.read_bytes()).hexdigest(),
                         "ec2b6902a68328527b1d65e008a98874ca4103015a7535fda989a173b60d6c2e")
        checks = [verify.Check("synthetic/acceptance", (sys.executable, "-I", "-B", "-c", "print('checked')"))]
        with patch.object(verify, "plan", return_value=checks), contextlib.redirect_stdout(io.StringIO()):
            receipt = verify.verify(self.root, self.output, ("automation",))
        jsonschema.Draft202012Validator(json.loads(schema_path.read_text()),
                                       format_checker=jsonschema.FormatChecker()).validate(receipt)
        self.assertEqual(receipt["result"], "pass")
        for artifact in receipt["artifacts"]:
            self.assertEqual(artifact["sha256"], verify.digest(self.output / artifact["path"]))
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertFalse(manifest["source_before"]["dirty"])
        self.assertEqual(manifest["commands"][0]["exit_code"], 0)
        self.assertEqual(manifest["runtime"]["python"], sys.version)
        self.assertIn("no automatic retries", manifest["retry_policy"])

    def test_cli_returns_nonzero_and_keeps_failure_and_skips(self):
        checks = [verify.Check("missing", (str(self.work / "absent-program"),)),
                  verify.Check("dependent", ("unused",), ("missing",))]
        directory = self.work / "cli-evidence"
        with patch.object(verify, "ROOT", self.root), patch.object(verify, "plan", return_value=checks), \
                patch.object(sys, "argv", ["verify.py", "--profile", "automation", "--output-dir", str(directory)]), \
                contextlib.redirect_stdout(io.StringIO()):
            exit_code = verify.main()
        self.assertEqual(exit_code, 1)
        receipt = json.loads((directory / "verification-receipt.json").read_text())
        self.assertEqual(receipt["result"], "fail")
        self.assertEqual([row["result"] for row in receipt["checks"]], ["pass", "fail", "skip", "pass"])

    def test_source_change_during_run_prevents_pass(self):
        command = (sys.executable, "-I", "-B", "-c",
                   "from pathlib import Path; Path('fixture.txt').write_text('changed')")
        with patch.object(verify, "plan", return_value=[verify.Check("mutating-fixture", command)]), \
                contextlib.redirect_stdout(io.StringIO()):
            receipt = verify.verify(self.root, self.output, ("automation",))
        self.assertEqual(receipt["result"], "fail")
        self.assertEqual(receipt["checks"][-1]["name"], "source/unchanged")
        self.assertEqual(receipt["checks"][-1]["result"], "fail")


if __name__ == "__main__":
    unittest.main()
