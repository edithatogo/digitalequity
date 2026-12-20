# SPDX-License-Identifier: Apache-2.0
"""Offline receiving checks; synthetic receipts execute no native producer."""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import qualify_native_suite as SUITE
import retain_native_evidence as RETAIN


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class NativeEvidenceVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="native-evidence-receiving-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.git_environment = {
            **os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "Native verifier fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Native verifier fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "GIT_AUTHOR_DATE": "2000-01-01T00:00:00+00:00",
            "GIT_COMMITTER_DATE": "2000-01-01T00:00:00+00:00",
        }
        self.git("init", "--quiet")
        source_paths = {"tools/qualify_native_suite.py"}
        for profile in SUITE.PROFILES:
            steps, _ = RETAIN.required_evidence(profile, self.root)
            source_paths.update(step.script for step in steps)
        self.source_bytes = {}
        for name in sorted(source_paths):
            # These are inert source objects. The verifier must never execute them.
            raw = (ROOT / name).read_bytes() if name == "tools/qualify_native_suite.py" else (
                "raise RuntimeError('fixture source must not execute')\n# " + name + "\n").encode()
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            self.source_bytes[name] = raw
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Synthetic source identity")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.binary_sha256 = "b" * 64
        self.serial = 0

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.source,
                                       env=self.git_environment, stderr=subprocess.PIPE)

    def bundle(self, profile="routing"):
        staging = self.root / "runner-temp"
        steps, required = RETAIN.required_evidence(profile, staging)
        runtime = encoded({"tools": {}, "fixture": "retained-byte verification only"})
        binary = {"path": "/observed/native-binary/dhe", "sha256": self.binary_sha256}
        runtime_identity = {"path": "/observed/native-runtime/runtime.json", "sha256": sha(runtime)}
        flags = {"scientific_admission_granted": False,
                 "publication_authorised": False, "source_acquisition": False}
        files = {
            "native-runtime/runtime.json": runtime,
            "native-runtime/runtime-verification.json": encoded({"status": "passed"}),
            "native-runtime/bootstrap-receipt.json": encoded({
                "schema_version": "native-bootstrap-1.0.0", "status": "pinned_and_runtime_verified",
                "binary": binary, "runtime": runtime_identity, **flags}),
        }
        records = []
        for step in steps:
            receipt = encoded({"status": step.expected_status})
            stdout, stderr = (step.name + " retained output\n").encode(), b""
            item = {
                "name": step.name, "driver": step.script,
                "driver_sha256": sha(self.source_bytes[step.script]),
                "status": "passed", "returncode": 0, "evidence_class": step.evidence_class,
                "receipt": {"path": "/observed/native-profile/" + step.name + "/receipt.json",
                            "sha256": sha(receipt)},
                "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr),
            }
            records.append(item)
            files.update({
                f"native-receipts/{step.name}.receipt.json": receipt,
                f"native-receipts/{step.name}.execution.json": encoded(item),
                f"native-profile/{step.name}.stdout": stdout,
                f"native-profile/{step.name}.stderr": stderr,
            })
        qualification = {
            "schema_version": "native-suite-1.0.0", "status": "passed", "profile": profile,
            "expected_compiled_commit": self.commit, "binary": binary,
            "runtime": runtime_identity,
            "orchestrator_sha256": sha(self.source_bytes["tools/qualify_native_suite.py"]),
            "steps": records, **flags,
        }
        files["native-profile/qualification.json"] = encoded(qualification)
        files["native-receipts/qualification.json"] = encoded(qualification)
        inventory = {
            "schema_version": RETAIN.SCHEMA, "profile": profile, "status": "complete",
            "upstream": {"bootstrap": "success", "native": "success"},
            "required_files": required, "missing_required_files": [], "validation_errors": [],
            "scope": "Synthetic receiving fixture only", **flags,
        }
        self.reinventory(files, inventory)
        return files

    @staticmethod
    def reinventory(files, inventory=None):
        inventory = inventory or json.loads(files["inventory.json"])
        inventory["files"] = [{"path": name, "size_bytes": len(raw), "sha256": sha(raw)}
                              for name, raw in sorted(files.items()) if name != "inventory.json"]
        files["inventory.json"] = encoded(inventory)

    def archive(self, files, modes=None):
        self.serial += 1
        archive = self.root / f"artifact-{self.serial}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
            for name, raw in files.items():
                if modes and name in modes:
                    info = zipfile.ZipInfo(name)
                    info.create_system = 3
                    info.external_attr = modes[name] << 16
                    zipped.writestr(info, raw)
                else:
                    zipped.writestr(name, raw)
        return archive

    def verify(self, files=None, *, profile="routing", **overrides):
        artifact = self.archive(self.bundle(profile) if files is None else files)
        return self.verify_archive(artifact, profile=profile, **overrides)

    def verify_archive(self, artifact, *, profile="routing", **overrides):
        verifier = importlib.import_module("verify_native_evidence")
        self.serial += 1
        arguments = {
            "artifact": artifact, "expected_artifact_sha256": sha(artifact.read_bytes()),
            "profile": profile, "expected_commit": self.commit,
            "expected_binary_sha256": self.binary_sha256, "source_repo": self.source,
            "output": self.root / f"verification-{self.serial}",
        }
        arguments.update(overrides)
        before = artifact.read_bytes()
        result = verifier.verify_native_evidence(**arguments)
        self.assertEqual(artifact.read_bytes(), before)
        self.assertEqual(json.loads((arguments["output"] / "verification.json").read_text()), result)
        self.assertEqual(list(arguments["output"].iterdir()), [arguments["output"] / "verification.json"])
        return result

    @staticmethod
    def alter_qualification(files, mutate):
        qualification = json.loads(files["native-profile/qualification.json"])
        mutate(qualification)
        for name in RETAIN.QUALIFICATION_FILES:
            files[name] = encoded(qualification)
        for item in qualification["steps"]:
            files[f"native-receipts/{item['name']}.execution.json"] = encoded(item)
        NativeEvidenceVerificationTests.reinventory(files)

    def assert_refused(self, result, message=None):
        self.assertEqual(result["status"], "failed", result)
        self.assertIs(result["evidence_integrity_verified"], False)
        self.assertTrue(result["errors"])
        for key in ("native_runtime_qualified", "scientific_admission_granted",
                    "publication_authorised", "source_acquisition"):
            self.assertIs(result[key], False)
        if message:
            self.assertIn(message, " ".join(result["errors"]))

    def test_complete_downloaded_routing_evidence_binds_independent_identities(self):
        result = self.verify()
        self.assertEqual(result["status"], "verified", result.get("errors"))
        self.assertTrue(result["evidence_integrity_verified"])
        self.assertEqual(result["checked_file_count"], 9)
        self.assertEqual(result["checked_step_count"], 1)
        self.assertEqual(result["expected_compiled_commit"], self.commit)
        for key in ("native_runtime_qualified", "scientific_admission_granted",
                    "publication_authorised", "source_acquisition"):
            self.assertIs(result[key], False)

    def test_all_seven_profiles_have_independent_expected_counts_and_classes(self):
        expected = {"routing": (1, 9), "connectivity": (3, 17), "care": (5, 25),
                    "corridor": (4, 21), "disaster": (4, 21), "indoor": (5, 25),
                    "outcomes": (4, 21)}
        native = preparation = 0
        for profile, (steps, files) in expected.items():
            with self.subTest(profile=profile):
                result = self.verify(profile=profile)
                self.assertEqual(result["status"], "verified", result["errors"])
                self.assertEqual(result["checked_file_count"], files)
                self.assertEqual(result["checked_step_count"], steps)
                for item in result["steps"]:
                    if item["evidence_class"] == "fixture_preparation_only":
                        self.assertEqual((profile, item["name"]), ("indoor", "indoor-report-preparation"))
                        preparation += 1
                    else:
                        self.assertEqual(item["evidence_class"], "native_execution")
                        native += 1
        self.assertEqual((native, preparation), (25, 1))

    def test_archive_anchor_is_checked_before_opening_the_zip(self):
        verifier = importlib.import_module("verify_native_evidence")
        artifact = self.archive(self.bundle())
        with mock.patch.object(verifier.zipfile, "ZipFile", side_effect=AssertionError("Archive opened")):
            result = self.verify_archive(artifact, expected_artifact_sha256="0" * 64)
        self.assert_refused(result, "qualified edition")

    def test_malformed_independent_identities_are_refused(self):
        for key, value in (("expected_artifact_sha256", "missing"),
                           ("expected_binary_sha256", "B" * 64),
                           ("expected_commit", self.commit[:7])):
            with self.subTest(key=key):
                self.assert_refused(self.verify(**{key: value}), "exact lowercase hexadecimal")

    def test_wrong_compiled_source_and_independent_binary_are_refused(self):
        self.assert_refused(self.verify(expected_commit="a" * 40), "compiled source")
        self.assert_refused(self.verify(expected_binary_sha256="c" * 64), "qualified binary")
        files = self.bundle()
        bootstrap = json.loads(files["native-runtime/bootstrap-receipt.json"])
        bootstrap["binary"]["sha256"] = "c" * 64
        files["native-runtime/bootstrap-receipt.json"] = encoded(bootstrap)
        self.alter_qualification(files, lambda value: value["binary"].update(sha256="c" * 64))
        self.assert_refused(self.verify(files), "independently qualified binary")

    def test_consistent_invalid_partial_or_skipped_inventories_remain_failures(self):
        changes = [
            {"status": "invalid"}, {"status": "partial"}, {"profile": "care"},
            {"upstream": {"bootstrap": "success", "native": "skipped"}},
            {"upstream": {"bootstrap": "failure", "native": "success"}},
            {"validation_errors": ["retained earlier failure"]},
            {"missing_required_files": ["native-profile/routing.stderr"]},
            {"schema_version": "future-native-evidence"},
        ]
        for change in changes:
            with self.subTest(change=change):
                files = self.bundle()
                inventory = json.loads(files["inventory.json"])
                inventory.update(change)
                self.reinventory(files, inventory)
                self.assert_refused(self.verify(files))

    def test_self_reported_required_files_cannot_omit_reorder_or_duplicate_a_requirement(self):
        for mutation in (lambda names: names[:-1], lambda names: list(reversed(names)),
                         lambda names: names + names[:1]):
            files = self.bundle()
            inventory = json.loads(files["inventory.json"])
            inventory["required_files"] = mutation(inventory["required_files"])
            self.reinventory(files, inventory)
            self.assert_refused(self.verify(files), "required files")

    def test_every_required_payload_stays_required_after_inventory_rewrite(self):
        reference = self.bundle()
        for name in json.loads(reference["inventory.json"])["required_files"]:
            with self.subTest(name=name):
                files = dict(reference)
                del files[name]
                self.reinventory(files)
                self.assert_refused(self.verify(files))

    def test_changed_runtime_receipt_and_logs_fail_after_inventory_rewrite(self):
        for name in ("native-runtime/runtime.json", "native-receipts/routing.receipt.json",
                     "native-profile/routing.stdout", "native-profile/routing.stderr"):
            with self.subTest(name=name):
                files = self.bundle()
                files[name] += b"\n"
                self.reinventory(files)
                self.assert_refused(self.verify(files), "sha256 differs")

    def test_qualification_and_execution_copies_cannot_disagree(self):
        for name in ("native-receipts/qualification.json", "native-receipts/routing.execution.json"):
            with self.subTest(name=name):
                files = self.bundle()
                value = json.loads(files[name])
                value["status"] = "failed"
                files[name] = encoded(value)
                self.reinventory(files)
                self.assert_refused(self.verify(files))

    def test_execution_copy_preserves_json_types_even_with_equal_python_values(self):
        for value in (False, 0.0):
            with self.subTest(returncode=value, kind=type(value).__name__):
                files = self.bundle()
                copied = json.loads(files["native-receipts/routing.execution.json"])
                copied["returncode"] = value
                files["native-receipts/routing.execution.json"] = encoded(copied)
                self.reinventory(files)
                self.assert_refused(self.verify(files), "typed execution copy")

    def test_nested_execution_copy_values_also_preserve_json_types(self):
        files = self.bundle()
        self.alter_qualification(files, lambda value: value["steps"][0].update(
            fixture_metadata={"native_zero": 0, "checks": [1, True]}))
        for nested in ({"native_zero": False, "checks": [1, True]},
                       {"native_zero": 0, "checks": [True, True]},
                       {"native_zero": 0, "checks": [1.0, True]}):
            with self.subTest(nested=nested):
                candidate = dict(files)
                copied = json.loads(candidate["native-receipts/routing.execution.json"])
                copied["fixture_metadata"] = nested
                candidate["native-receipts/routing.execution.json"] = encoded(copied)
                self.reinventory(candidate)
                self.assert_refused(self.verify(candidate), "typed execution copy")

    def test_coherently_rehashed_failed_receipt_and_boolean_exit_code_remain_invalid(self):
        files = self.bundle()
        files["native-receipts/routing.receipt.json"] = encoded({"status": "failed"})
        self.alter_qualification(files, lambda value: value["steps"][0]["receipt"].update(
            sha256=sha(files["native-receipts/routing.receipt.json"])))
        self.assert_refused(self.verify(files), "receipt did not record passed")
        files = self.bundle()
        self.alter_qualification(files, lambda value: value["steps"][0].update(returncode=False))
        self.assert_refused(self.verify(files), "execution record")

    def test_wrong_missing_and_reordered_steps_remain_invalid(self):
        mutations = [lambda value: value.update(steps=[]),
                     lambda value: value["steps"].reverse(),
                     lambda value: value["steps"][0].update(name="unplanned-step")]
        for mutate in mutations:
            files = self.bundle("connectivity")
            self.alter_qualification(files, mutate)
            self.assert_refused(self.verify(files, profile="connectivity"), "complete ordered profile")

    def test_indoor_preparation_cannot_be_reclassified_as_native_execution(self):
        files = self.bundle("indoor")
        self.alter_qualification(files, lambda value: value["steps"][2].update(evidence_class="native_execution"))
        self.assert_refused(self.verify(files, profile="indoor"), "fixture_preparation_only")
        files = self.bundle("indoor")
        name = "native-receipts/indoor-report-preparation.receipt.json"
        files[name] = encoded({"status": "passed"})
        self.alter_qualification(files, lambda value: value["steps"][2]["receipt"].update(sha256=sha(files[name])))
        self.assert_refused(self.verify(files, profile="indoor"), "ready_for_native_p4_qualification")

    def test_promoted_missing_or_nonboolean_acceptance_flags_are_refused(self):
        for record in ("inventory.json", "native-runtime/bootstrap-receipt.json",
                       "native-profile/qualification.json"):
            for flag in ("scientific_admission_granted", "publication_authorised", "source_acquisition"):
                for promoted in (True, 0, None, "missing"):
                    with self.subTest(record=record, flag=flag, promoted=promoted):
                        files = self.bundle()
                        value = json.loads(files[record])
                        if promoted == "missing":
                            value.pop(flag)
                        else:
                            value[flag] = promoted
                        files[record] = encoded(value)
                        if record == "native-profile/qualification.json":
                            files["native-receipts/qualification.json"] = files[record]
                        self.reinventory(files, value if record == "inventory.json" else None)
                        self.assert_refused(self.verify(files), "cannot grant")

    def test_changed_drivers_and_orchestrator_do_not_inherit_source_qualification(self):
        for change, message in (
            (lambda value: value.update(orchestrator_sha256="c" * 64), "Orchestrator digest"),
            (lambda value: value["steps"][0].update(driver="tests/other.py"), "explicit profile"),
            (lambda value: value["steps"][0].update(driver_sha256="d" * 64), "driver digest"),
        ):
            files = self.bundle()
            self.alter_qualification(files, change)
            self.assert_refused(self.verify(files), message)

    def test_selected_source_need_not_be_current_head_or_its_ancestor(self):
        tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        independent = self.git("-c", "commit.gpgsign=false", "commit-tree", tree,
                               "-m", "Synthetic squash reception with no prior parent").decode().strip()
        self.git("update-ref", "HEAD", independent)
        ancestry = subprocess.run(["git", "merge-base", "--is-ancestor", self.commit, "HEAD"],
                                  cwd=self.source, env=self.git_environment, capture_output=True)
        self.assertEqual(ancestry.returncode, 1)
        self.assertNotEqual(self.git("rev-parse", "HEAD").decode().strip(), self.commit)
        result = self.verify()
        self.assertEqual(result["status"], "verified", result["errors"])

    def test_missing_or_noncommit_source_objects_are_refused(self):
        tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        for identity in ("0" * 40, tree):
            files = self.bundle()
            self.alter_qualification(files, lambda value: value.update(expected_compiled_commit=identity))
            self.assert_refused(self.verify(files, expected_commit=identity))

    def test_source_driver_symlink_is_not_a_regular_blob(self):
        driver = self.source / "tests/test_native_routing.py"
        driver.unlink()
        driver.symlink_to("../tools/qualify_native_suite.py")
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Synthetic nonregular source")
        revision = self.git("rev-parse", "HEAD").decode().strip()
        files = self.bundle()
        self.alter_qualification(files, lambda value: value.update(expected_compiled_commit=revision))
        self.assert_refused(self.verify(files, expected_commit=revision), "regular Git blob")

    def test_different_profile_plan_edition_is_not_silently_interpreted(self):
        script = self.source / "tools/qualify_native_suite.py"
        script.write_bytes(script.read_bytes() + b"\n# A distinct unqualified plan edition\n")
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Synthetic different plan")
        revision = self.git("rev-parse", "HEAD").decode().strip()
        files = self.bundle()
        self.alter_qualification(files, lambda value: value.update(
            expected_compiled_commit=revision, orchestrator_sha256=sha(script.read_bytes())))
        self.assert_refused(self.verify(files, expected_commit=revision), "unsupported native profile plan")

    def test_diagnostic_extras_empty_logs_and_original_runner_paths_are_preserved(self):
        files = self.bundle()
        files["native-receipts/routing.failure.json"] = encoded({
            "status": "failed", "scope": "retained diagnostic, not an accepted producer step"})
        self.reinventory(files)
        result = self.verify(files)
        self.assertEqual(result["status"], "verified", result["errors"])
        self.assertEqual(result["checked_file_count"], 10)
        self.assertEqual(files["native-profile/routing.stderr"], b"")
        self.assertFalse(Path("/observed/native-binary/dhe").exists())

    def test_unlisted_duplicate_missing_and_changed_inventory_entries_are_refused(self):
        for variant in ("extra", "duplicate", "missing", "size", "hash"):
            files = self.bundle()
            inventory = json.loads(files["inventory.json"])
            if variant == "extra":
                files["native-receipts/unlisted.json"] = encoded({"diagnostic": True})
            else:
                if variant == "duplicate":
                    inventory["files"].append(inventory["files"][0])
                elif variant == "missing":
                    inventory["files"].pop()
                elif variant == "size":
                    inventory["files"][0]["size_bytes"] = True
                else:
                    inventory["files"][0]["sha256"] = "f" * 64
                files["inventory.json"] = encoded(inventory)
            self.assert_refused(self.verify(files), "Inventory byte verification failed")

    def test_duplicate_and_nonfinite_json_is_refused_before_lenient_readers(self):
        payloads = [b'{"status":"failed","status":"passed"}',
                    b'{"status":"passed","number":NaN}',
                    b'{"status":"passed","number":1e309}']
        for raw in payloads:
            with self.subTest(raw=raw):
                files = self.bundle()
                files["native-runtime/runtime-verification.json"] = raw
                self.reinventory(files)
                self.assert_refused(self.verify(files))

    def test_legacy_receipts_only_artifact_is_not_complete_evidence(self):
        files = self.bundle()
        legacy = {"__w/_temp/" + name: raw for name, raw in files.items()
                  if name.startswith("native-receipts/")}
        self.assertEqual(len(legacy), 3)
        self.assert_refused(self.verify(legacy), "canonical root inventory.json")

    def test_duplicate_noncanonical_and_nonregular_archive_members_are_refused(self):
        artifact = self.archive(self.bundle())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(artifact, "a") as zipped:
                zipped.writestr("inventory.json", b"{}")
        self.assert_refused(self.verify_archive(artifact), "duplicate member")
        for name in ("../unselected.json", "/native-receipts/absolute.json",
                     "native-receipts/./extra.json", "native-receipts\\extra.json",
                     "native-receipts/extra/child.json", "unselected.txt"):
            with self.subTest(name=name):
                files = self.bundle()
                files[name] = b"{}"
                self.assert_refused(self.verify(files))
        artifact = self.archive(self.bundle(), {"native-profile/routing.stdout": stat.S_IFLNK | 0o777})
        self.assert_refused(self.verify_archive(artifact), "regular files")

    def test_archive_bounds_are_checked_without_large_test_payloads(self):
        verifier = importlib.import_module("verify_native_evidence")
        for name, value in (("MAX_ARCHIVE_BYTES", 10), ("MAX_MEMBER_BYTES", 10),
                            ("MAX_TOTAL_BYTES", 10), ("MAX_MEMBERS", 2)):
            with self.subTest(name=name), mock.patch.object(verifier, name, value):
                self.assert_refused(self.verify(), "bound")

    def test_bad_zip_and_indirect_artifact_paths_retain_failed_receipts(self):
        artifact = self.root / "not-a-zip"
        artifact.write_bytes(b"ordinary invalid fixture\n")
        self.assert_refused(self.verify_archive(artifact))
        original = self.archive(self.bundle())
        linked = self.root / "indirect.zip"
        linked.symlink_to(original)
        self.assert_refused(self.verify_archive(linked), "symlink")

    def test_decoder_failure_retains_a_failed_receipt_and_no_extracted_payload(self):
        verifier = importlib.import_module("verify_native_evidence")
        artifact = self.archive(self.bundle())
        with mock.patch.object(verifier.zipfile.ZipFile, "read", side_effect=verifier.zlib.error("invalid compressed fixture")):
            self.assert_refused(self.verify_archive(artifact), "invalid compressed fixture")

    def test_fresh_output_required_and_git_worktrees_remain_unchanged(self):
        verifier = importlib.import_module("verify_native_evidence")
        artifact = self.archive(self.bundle())
        output = self.root / "existing-result"
        output.mkdir()
        original = b"prior verification is immutable\n"
        (output / "verification.json").write_bytes(original)
        args = {"artifact": artifact, "expected_artifact_sha256": sha(artifact.read_bytes()),
                "profile": "routing", "expected_commit": self.commit,
                "expected_binary_sha256": self.binary_sha256, "source_repo": self.source}
        with self.assertRaises(FileExistsError):
            verifier.verify_native_evidence(**args, output=output)
        self.assertEqual((output / "verification.json").read_bytes(), original)
        with self.assertRaises(ValueError):
            verifier.verify_native_evidence(**args, output=self.source / "must-stay-absent")
        self.assertFalse((self.source / "must-stay-absent").exists())
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_cli_retains_success_and_failure_and_requires_independent_anchors(self):
        artifact = self.archive(self.bundle())
        tool = ROOT / "tools/verify_native_evidence.py"
        base = [sys.executable, "-I", "-B", str(tool), "--artifact", str(artifact),
                "--profile", "routing", "--expected-commit", self.commit,
                "--expected-binary-sha256", self.binary_sha256,
                "--source-repo", str(self.source)]
        for name, expected_digest, expected_exit in (("pass", sha(artifact.read_bytes()), 0),
                                                      ("fail", "0" * 64, 1)):
            output = self.root / ("cli-" + name)
            process = subprocess.run([*base, "--expected-artifact-sha256", expected_digest,
                                      "--output", str(output)], capture_output=True, text=True, timeout=20)
            self.assertEqual(process.returncode, expected_exit, process.stderr)
            summary = json.loads(process.stdout)
            receipt = json.loads((output / "verification.json").read_text())
            self.assertEqual(summary["status"], receipt["status"])
            self.assertEqual(receipt["evidence_integrity_verified"], expected_exit == 0)
        missing = self.root / "missing-anchor"
        process = subprocess.run([*base, "--output", str(missing)], capture_output=True, text=True, timeout=20)
        self.assertEqual(process.returncode, 2)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
