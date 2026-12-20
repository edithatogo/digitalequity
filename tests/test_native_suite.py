"""Functional boundaries for explicit native profiles; no native-engine mocks."""
from __future__ import annotations

import importlib.util
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace
import io
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bootstrap_native_qualification as BOOTSTRAP
import qualify_platform_boundary as PLATFORM

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("qualify_native_suite", ROOT / "tools/qualify_native_suite.py")
SUITE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SUITE
SPEC.loader.exec_module(SUITE)
MEDALLION_SPEC = importlib.util.spec_from_file_location("qualify_medallion_producers", ROOT / "tests/qualify_medallion_producers.py")
MEDALLION = importlib.util.module_from_spec(MEDALLION_SPEC)
MEDALLION_SPEC.loader.exec_module(MEDALLION)


class NativeSuiteTests(unittest.TestCase):
    @staticmethod
    def fixed_report_scope(schema):
        return {"schema_version": schema, "geometry_included": False, "publication_performed": False,
                "source_licence_report": {"use_scope": "local_review", "output_licence_url": None,
                    "decision": "local_report_no_redistribution_permission",
                    "publication_performed": False, "geometry_included": False}}

    def test_fixed_report_scope_uses_the_emitted_contract(self):
        for family, schema in (("corridor", "track03-portable-report-1"), ("disaster", "track04-portable-report-1")):
            with self.subTest(family=family):
                report = self.fixed_report_scope(schema)
                MEDALLION.assert_local_report_scope(family, {"parameters": {}}, report)
                with self.assertRaisesRegex(AssertionError, "caller scope options"):
                    MEDALLION.assert_local_report_scope(family, {"parameters": {"use_scope": "local_review"}}, report)

    def test_fixed_report_scope_refuses_missing_or_broader_permissions(self):
        for family, schema in (("corridor", "track03-portable-report-1"), ("disaster", "track04-portable-report-1")):
            original = self.fixed_report_scope(schema)
            for field, value in (("use_scope", "permitted_redistribution"),
                                 ("output_licence_url", "https://creativecommons.org/publicdomain/zero/1.0/"),
                                 ("decision", "permitted_for_declared_use"),
                                 ("publication_performed", True), ("geometry_included", True)):
                with self.subTest(family=family, field=field):
                    changed = copy.deepcopy(original)
                    changed["source_licence_report"][field] = value
                    with self.assertRaises(AssertionError):
                        MEDALLION.assert_local_report_scope(family, {"parameters": {}}, changed)
                    del changed["source_licence_report"][field]
                    with self.assertRaises(KeyError):
                        MEDALLION.assert_local_report_scope(family, {"parameters": {}}, changed)
            for field, value in (("schema_version", "unknown-report"), ("publication_performed", True),
                                 ("geometry_included", True)):
                changed = copy.deepcopy(original)
                changed[field] = value
                with self.assertRaises(AssertionError):
                    MEDALLION.assert_local_report_scope(family, {"parameters": {}}, changed)

    def test_cached_download_must_match_reviewed_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "osrm.tar.gz").write_bytes(b"not the reviewed OSRM archive")
            with self.assertRaisesRegex(ValueError, "archive checksum mismatch"):
                BOOTSTRAP.acquire("osrm.tar.gz", root, None)

    def test_archive_links_cannot_become_executables(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.tar"
            with tarfile.open(archive, "w") as stream:
                data = tarfile.TarInfo("tool")
                data.type = tarfile.SYMTYPE
                data.linkname = "/outside/tool"
                stream.addfile(data)
                regular = tarfile.TarInfo("regular")
                regular.size = 4
                stream.addfile(regular, io.BytesIO(b"data"))
            with self.assertRaisesRegex(ValueError, "regular native archive member"):
                BOOTSTRAP.extract_member(archive, "tool", root / "rejected")
            self.assertFalse((root / "rejected").exists())
            BOOTSTRAP.extract_member(archive, "regular", root / "accepted")
            self.assertEqual((root / "accepted").read_bytes(), b"data")

    def test_platform_error_must_be_explicit_refusal_not_any_failure(self):
        error = json.dumps({"status": "failed", "error": PLATFORM.REFUSAL})
        PLATFORM.require_refusal(subprocess.CompletedProcess([], 1, "", error))
        for status, stdout, stderr in [(0, "", error), (2, "", error),
                                       (-11, "", error), (1, "partial output", error),
                                       (1, "", '{"status":"failed","error":"missing input"}')]:
            with self.subTest(status=status, stdout=stdout, stderr=stderr):
                with self.assertRaises(ValueError):
                    PLATFORM.require_refusal(subprocess.CompletedProcess([], status, stdout, stderr))

    def test_native_workflow_is_scoped_read_only_and_uses_standard_runners(self):
        import yaml
        workflow = yaml.safe_load((ROOT / ".github/workflows/native-qualification.yml").read_text())
        events = workflow.get("on", workflow.get(True))
        self.assertEqual(set(events), {"workflow_dispatch", "pull_request"})
        self.assertIsNone(events["workflow_dispatch"])
        self.assertEqual(events["pull_request"], {"paths": ["src/**", "Cargo.toml", "Cargo.lock",
            "rust-toolchain.toml", "tools/qualify_platform_boundary.py", ".github/workflows/native-qualification.yml"]})
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(set(workflow["jobs"]), {"build", "linux", "platform-boundary"})
        self.assertEqual(workflow["jobs"]["build"]["runs-on"], "ubuntu-24.04")
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow["jobs"]["build"]["if"])
        native = workflow["jobs"]["linux"]
        self.assertEqual(native["runs-on"], "ubuntu-24.04")
        self.assertEqual(native["needs"], "build")
        self.assertEqual(native["strategy"]["matrix"]["profile"], list(SUITE.PROFILES))
        self.assertIn("@sha256:", native["container"]["image"])
        commands = "\n".join(step.get("run", "") for step in native["steps"])
        self.assertIn("--only-binary=:all: --require-hashes -r requirements-native-audit.txt", commands)
        audit_lock = (ROOT / "requirements-native-audit.txt").read_text()
        self.assertIn("mpmath==" + SUITE.MPMATH_AUDIT_VERSION, audit_lock)
        self.assertRegex(audit_lock, r"--hash=sha256:[0-9a-f]{64}")
        platforms = workflow["jobs"]["platform-boundary"]["strategy"]["matrix"]["runner"]
        self.assertEqual(platforms, ["macos-15-intel", "windows-2025"])
        for job in workflow["jobs"].values():
            self.assertNotIn("permissions", job)
            self.assertNotIn("continue-on-error", job)
            for step in job["steps"]:
                self.assertNotIn("continue-on-error", step)
                if step.get("uses", "").startswith("actions/checkout@"):
                    self.assertIs(step["with"]["persist-credentials"], False)

    def test_explicit_profiles_have_real_producer_dependencies(self):
        expected = {
            "routing": ["routing"],
            "connectivity": ["connectivity-import", "connectivity-compare", "connectivity-medallion"],
            "care": ["care-import", "care-origins", "care-access", "care-report", "medallion"],
            "corridor": ["corridor-import", "corridor-analysis", "corridor-report", "medallion"],
            "disaster": ["hazard-import", "disaster-analysis", "disaster-report", "medallion"],
            "indoor": ["indoor-import", "indoor-analysis", "indoor-report-preparation", "indoor-report", "medallion"],
            "outcomes": ["outcomes-import", "outcomes-analysis", "outcomes-report", "medallion"],
        }
        self.assertEqual(set(SUITE.PROFILES), set(expected))
        for name, names in expected.items():
            with self.subTest(profile=name):
                steps = SUITE.plan(name, Path("/qualification"), "/dhe", "/runtime.json", "a" * 40, "b" * 64)
                self.assertEqual([step.name for step in steps], names)
                self.assertEqual(len({step.receipt for step in steps}), len(steps))
                if name == "connectivity":
                    self.assertEqual([step.script for step in steps], [
                        "tests/qualify_connectivity_import.py",
                        "tests/qualify_connectivity_compare.py",
                        "tests/native_medallion.py"])
                    self.assertIn("--work-dir", steps[1].arguments)
                    for step in steps:
                        self.assertEqual(step.evidence_class, "native_execution")
                        self.assertEqual(step.expected_status, "passed")
                        self.assertEqual(set(arg for arg in step.arguments if arg.startswith("--")),
                            {"--binary", "--runtime", "--work-dir" if step.name == "connectivity-compare" else "--output"})
                elif name != "routing":
                    self.assertEqual(steps[-1].script, "tests/qualify_medallion_producers.py")
                    self.assertIn("--manifest", steps[-1].arguments)
                    self.assertIn("--source-root", steps[-1].arguments)
                self.assertFalse(any("--public-job" in step.arguments for step in steps))
        with self.assertRaisesRegex(ValueError, "Unknown native profile"):
            SUITE.plan("all-discovered-tests", Path("/q"), "/dhe", "/r", "a", "b")

    def test_connectivity_profile_uses_existing_standalone_cli_contracts(self):
        steps = SUITE.plan("connectivity", Path("/q"), "/dhe", "/runtime.json", "a" * 40, "b" * 64)
        for step in steps:
            with self.subTest(driver=step.script):
                process = subprocess.run([sys.executable, "-I", "-B", "-c", SUITE.DRIVER_RUNNER,
                    str(ROOT / step.script), "--help"], capture_output=True, text=True, timeout=30)
                self.assertEqual(process.returncode, 0, process.stderr)
                for argument in step.arguments:
                    if argument.startswith("--"):
                        self.assertIn(argument, process.stdout)

    def test_missing_audit_oracle_fails_before_any_output_or_native_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            output, evidence = Path(directory) / "output", Path(directory) / "evidence"
            args = SimpleNamespace(profile="connectivity", output=output, evidence_copy_dir=evidence)
            with mock.patch.dict(sys.modules, {"mpmath": None}):
                with self.assertRaisesRegex(ValueError, "requirements-native-audit.txt"):
                    SUITE.execute(args)
            self.assertFalse(output.exists())
            self.assertFalse(evidence.exists())

    def test_audit_version_is_exact_and_other_profiles_do_not_require_it(self):
        with mock.patch.dict(sys.modules, {"mpmath": SimpleNamespace(__version__="1.4.1")}):
            with self.assertRaisesRegex(ValueError, r"requires mpmath 1\.3\.0"):
                SUITE.require_profile_prerequisites("connectivity")
        with mock.patch.dict(sys.modules, {"mpmath": None}):
            for profile in SUITE.PROFILES:
                if profile != "connectivity":
                    self.assertEqual(SUITE.require_profile_prerequisites(profile), {})

    def test_preparation_cannot_be_counted_as_native_execution(self):
        steps = SUITE.plan("indoor", Path("/q"), "/dhe", "/r", "a", "b")
        preparation = next(step for step in steps if "preparation" in step.name)
        self.assertEqual(preparation.evidence_class, "fixture_preparation_only")
        self.assertEqual(preparation.expected_status, "ready_for_native_p4_qualification")
        self.assertIn("--synthetic-only", preparation.arguments)
        report = next(step for step in steps if step.name == "indoor-report")
        self.assertIn(str(preparation.receipt), report.arguments)
        self.assertIn("--execute", report.arguments)

    def test_zero_exit_without_passing_receipt_does_not_qualify(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            step = SUITE.Step("sample", "sample.py", (), path)
            with self.assertRaises(FileNotFoundError):
                SUITE.verify_step(step, 0)
            path.write_text(json.dumps({"status": "failed"}))
            with self.assertRaisesRegex(RuntimeError, "required receipt"):
                SUITE.verify_step(step, 0)
            path.write_text(json.dumps({"status": "passed"}))
            with self.assertRaisesRegex(RuntimeError, "driver exited 1"):
                SUITE.verify_step(step, 1)
            self.assertEqual(SUITE.verify_step(step, 0)["status"], "passed")

    def test_outputs_are_external_to_git(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "source"
            repo.mkdir()
            (repo / ".git").write_text("gitdir: elsewhere\n")
            with self.assertRaisesRegex(ValueError, "outside Git"):
                SUITE.outside_git(repo / "nested" / "results")
            self.assertEqual(SUITE.outside_git(root / "evidence"), root / "evidence")

    def test_isolated_loader_allows_only_explicit_project_siblings(self):
        with tempfile.TemporaryDirectory() as directory:
            tests = Path(directory) / "tests"
            tests.mkdir()
            (tests / "fixture_dependency.py").write_text("ANSWER = 42\n")
            script = tests / "driver.py"
            script.write_text("import sys\nfrom fixture_dependency import ANSWER\nfrom tests.fixture_dependency import ANSWER as NAMESPACE\nassert sys.flags.isolated\nassert ANSWER == NAMESPACE == 42\nprint(sys.argv[1])\n")
            process = subprocess.run([sys.executable, "-I", "-B", "-c", SUITE.DRIVER_RUNNER,
                                      str(script), "actual-driver-argument"], capture_output=True, text=True)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(process.stdout.strip(), "actual-driver-argument")


if __name__ == "__main__":
    unittest.main()
