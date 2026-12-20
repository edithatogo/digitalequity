"""Verify a retained package against a separately retained build digest."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import package_qualified_binary as package


def parity_fixture(binary, revision):
    """Synthetic pass with separate Python tests, native decisions and numeric probes."""
    probes = [("-0", False), ("0", True), ("-0.0", True), ("18446744073709551616", False),
              ("-9223372036854775809", False), ("1e20", True)]
    failed = json.dumps({"status": "failed", "error": "synthetic rejection"})
    return {
        "status": "passed", "binary_sha256": package.sha(binary),
        "oracle_checkout_commit": revision, "python_test_count": 3, "native_decision_count": 2,
        "decisions": [
            {"test": "__main__.RustIndoorParity.test_valid", "input_sha256": "a" * 64,
             "python_accept": True, "rust_returncode": 0, "rust_stderr": ""},
            {"test": "__main__.RustIndoorParity.test_invalid", "input_sha256": "b" * 64,
             "python_accept": False, "rust_returncode": 1, "rust_stderr": failed},
        ],
        "lexical_checks": [
            {"token": token, "accepted_expected": accept, "returncode": 0 if accept else 1,
             "stderr": "" if accept else failed, "passed": True} for token, accept in probes
        ],
        "fixture_alias": {"returncode": 0, "stdout": json.dumps({"status": "passed"}), "stderr": ""},
    }


class DistributionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "bundle"
        self.binary = self.out.parent / "fixture"
        self.binary.write_bytes(b"synthetic only")
        self.evidence = self.out.parent / "checks"
        self.evidence.mkdir()
        self.parity = self.evidence / package.PARITY
        self.revision = package.output("git", "rev-parse", "HEAD")
        self.valid = parity_fixture(self.binary, self.revision)
        self.parity.write_text(json.dumps(self.valid))
        self.receipt = self.out / "build-receipt.json"
        # Synthetic software evidence tests packaging, never runtime qualification.
        self.source_identity = package.source_identity
        self.identity = {**self.source_identity(package.ROOT), "dirty": False,
                         "untracked_paths": 0}
        self.enterContext(patch.object(package, "source_identity", return_value=self.identity))
        original_output = package.output
        self.enterContext(patch.object(package, "output", side_effect=lambda *args:
                     "synthetic tool metadata" if args[0] in {"rustc", "cargo"}
                     else original_output(*args)))
        self.write_verification()

    def write_verification(self, root=package.ROOT):
        plan = package.verification_plan(root, self.evidence, ("contracts",))
        commands, records, artifacts = [], [{"name": "source/identity", "result": "pass"}], []
        for index, check in enumerate(plan):
            log = f"{index:02d}-" + check.name.replace("/", "-") + ".log"
            (self.evidence / log).write_text("Synthetic command evidence only.\n")
            artifacts.append(log)
            for name in check.outputs:
                if name != package.PARITY:
                    (self.evidence / name).write_text('{"synthetic": true}\n')
                artifacts.append(name)
            records.append({"name": check.name, "result": "pass", "evidence": log})
            commands.append({"name": check.name, "command": list(check.command),
                             "environment": dict(check.environment), "exit_code": 0,
                             "dependencies": list(check.dependencies),
                             "timeout_seconds": check.timeout_seconds})
        records.append({"name": "source/unchanged", "result": "pass"})
        manifest = {"schema_version": 1, "repository": "edithatogo/digitalequity",
                    "profiles": ["contracts"], "source_before": self.identity,
                    "source_after": self.identity, "commands": commands,
                    "native_runtime_qualified": False, "scientific_acceptance": False}
        (self.evidence / "manifest.json").write_text(json.dumps(manifest))
        artifacts.append("manifest.json")
        receipt = {"schema_version": 1, "repository": "edithatogo/digitalequity",
                   "generated_at": "2026-12-20T00:00:00+00:00",
                   "revision": self.revision, "result": "pass", "checks": records,
                   "artifacts": [{"path": name, "sha256": package.sha(self.evidence / name)}
                                 for name in artifacts]}
        (self.evidence / package.VERIFICATION_RECEIPT).write_text(json.dumps(receipt))

    def make(self):
        package.assemble(self.out, self.binary, self.parity)
        return package.sha(self.receipt)

    def test_identity_and_no_replacement(self):
        digest = self.make()
        receipt = package.verify(self.out, digest)
        self.assertEqual(receipt["code_licence"], "Apache-2.0")
        self.assertEqual(receipt["schema_version"], "1.2.0")
        self.assertEqual(receipt["verification_receipt_sha256"],
                         package.sha(self.evidence / package.VERIFICATION_RECEIPT))
        self.assertIn("separate", receipt["native_runtime_qualification"])
        with self.assertRaises(FileExistsError):
            self.make()
        with self.assertRaises(ValueError):
            package.verify(self.out, "0" * 64)

    def test_each_tampered_member_is_refused(self):
        digest = self.make()
        for path in (p for p in self.out.rglob("*") if p.is_file()):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    package.verify(self.out, digest)
                path.write_bytes(original)

    def test_wrong_source_and_unexpected_files_are_refused(self):
        digest = self.make()
        extra = self.out / "extra"
        extra.write_text("unexpected")
        with self.assertRaises(ValueError):
            package.verify(self.out, digest)
        extra.unlink()
        receipt = json.loads(self.receipt.read_bytes())
        receipt["source_tree"] = "a" * 40
        self.receipt.write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):
            package.verify(self.out, package.sha(self.receipt))

    def test_symlink_is_not_a_retained_copy(self):
        digest = self.make()
        (self.out / "dhe").unlink()
        (self.out / "dhe").symlink_to(self.binary)
        with self.assertRaises(ValueError):
            package.verify(self.out, digest)

    def test_failed_parity_leaves_no_destination(self):
        self.binary.write_bytes(b"different")
        with self.assertRaises(ValueError):
            self.make()
        self.assertFalse(self.out.exists())

    def test_parity_alone_cannot_qualify_all_build_gates(self):
        (self.evidence / package.VERIFICATION_RECEIPT).unlink()
        with self.assertRaises((OSError, ValueError)):
            self.make()
        self.assertFalse(self.out.exists())

    def test_partial_failed_or_inconsistent_verification_is_refused(self):
        receipt_path = self.evidence / package.VERIFICATION_RECEIPT
        valid = json.loads(receipt_path.read_bytes())
        rust = next(row for row in valid["checks"] if row["name"] == "contracts/rust-tests")
        for changed in (
            {"result": "partial"}, {"revision": "a" * 40}, {"generated_at": None},
            {"checks": [row for row in valid["checks"] if row is not rust]},
            {"checks": [{**row, "result": "skip"} if row is rust else row
                        for row in valid["checks"]]},
            {"artifacts": valid["artifacts"][:-1]},
            {"artifacts": [valid["artifacts"][0], *valid["artifacts"][:-1]]},
        ):
            with self.subTest(changed=changed):
                receipt_path.write_text(json.dumps({**valid, **changed}))
                with self.assertRaises(ValueError):
                    self.make()
                self.assertFalse(self.out.exists())

    def test_clean_unchanged_source_and_recorded_commands_are_required(self):
        manifest_path = self.evidence / "manifest.json"
        receipt_path = self.evidence / package.VERIFICATION_RECEIPT
        valid = json.loads(manifest_path.read_bytes())
        for changed in (
            {"source_before": {**self.identity, "dirty": True}},
            {"source_after": {**self.identity, "working_files_sha256": "a" * 64}},
            {"profiles": ["automation"]},
            {"native_runtime_qualified": True}, {"scientific_acceptance": True},
            {"commands": [{**row, "exit_code": True} for row in valid["commands"]]},
            {"commands": [{**row, "command": ["true"]} for row in valid["commands"]]},
        ):
            with self.subTest(changed=changed):
                manifest_path.write_text(json.dumps({**valid, **changed}))
                receipt = json.loads(receipt_path.read_bytes())
                for artifact in receipt["artifacts"]:
                    if artifact["path"] == "manifest.json":
                        artifact["sha256"] = package.sha(manifest_path)
                receipt_path.write_text(json.dumps(receipt))
                with self.assertRaises(ValueError):
                    self.make()
                self.assertFalse(self.out.exists())

    def test_missing_changed_and_indirect_evidence_is_refused(self):
        log = next(self.evidence.glob("*.log"))
        original = log.read_bytes()
        log.write_bytes(b"different command evidence")
        with self.assertRaises(ValueError):
            self.make()
        log.unlink()
        with self.assertRaises(ValueError):
            self.make()
        log.symlink_to(self.binary)
        with self.assertRaises(ValueError):
            self.make()
        log.unlink()
        log.write_bytes(original)
        self.assertFalse(self.out.exists())

    def test_historical_package_is_not_upgraded_to_complete_verification(self):
        self.make()
        shutil.rmtree(self.out / package.VERIFICATION)
        receipt = json.loads(self.receipt.read_bytes())
        receipt["schema_version"] = "1.1.0"
        del receipt["verification_receipt_sha256"], receipt["verification_manifest_sha256"]
        self.receipt.write_text(json.dumps(receipt))
        historical = package.verify(self.out, package.sha(self.receipt))
        self.assertEqual(historical["schema_version"], "1.1.0")
        self.assertNotIn("verification_receipt_sha256", historical)

    def test_cli_requires_external_destination_and_accepts_relative_evidence(self):
        root = self.out.parent / "repository"
        root.mkdir()
        for name in ("tools/package_qualified_binary.py", "tools/source_readiness.py", "tools/verify.py",
                     "LICENSE", "Cargo.lock", "rust-toolchain.toml"):
            target = root / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(package.ROOT / name, target)
        (root / ".gitignore").write_text("target/\n")
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=Synthetic fixture", "-c",
                        "user.email=fixture@example.invalid", "commit", "-qm", "synthetic source"],
                       cwd=root, check=True)
        self.binary = root / "target/debug/dhe"
        self.binary.parent.mkdir(parents=True)
        self.binary.write_bytes(b"synthetic binary; not executable or qualified")
        self.identity = self.source_identity(root)
        self.revision = self.identity["revision"]
        self.parity.write_text(json.dumps(parity_fixture(self.binary, self.revision)))
        self.write_verification(root)
        tools = self.out.parent / "synthetic-tools"
        tools.mkdir()
        for name in ("rustc", "cargo"):
            command = tools / name
            command.write_text('#!/bin/sh\nprintf "synthetic tool metadata\\n"\n')
            command.chmod(0o755)
        command = [sys.executable, "-I", "-B", str(root / "tools/package_qualified_binary.py")]
        options = {"cwd": self.out.parent, "capture_output": True, "text": True,
                   "env": {**os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"]}}
        missing = subprocess.run(command, **options)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("--output-dir", missing.stderr)
        inside = root / "qualified-binary"
        rejected = subprocess.run([*command, "--output-dir", str(inside),
                                   "--indoor-receipt", str(self.parity)], **options)
        self.assertEqual(rejected.returncode, 2, rejected.stderr)
        self.assertIn("outside the source repository", rejected.stderr)
        self.assertFalse(inside.exists())
        accepted = subprocess.run([*command, "--output-dir", self.out.name,
                                   "--indoor-receipt", str(self.parity.relative_to(self.out.parent))],
                                  **options)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        fingerprint = json.loads(accepted.stdout)["verified_build_receipt_sha256"]
        replay = subprocess.run([*command, "--output-dir", self.out.name,
                                 "--verify-sha256", fingerprint], **options)
        self.assertEqual(replay.returncode, 0, replay.stderr)

    def test_passed_label_cannot_override_missing_or_contradictory_evidence(self):
        decisions = self.valid["decisions"]
        probes = self.valid["lexical_checks"]
        smoke = self.valid["fixture_alias"]
        for change in (
            {"python_test_count": 0}, {"python_test_count": True},
            {"native_decision_count": 0, "decisions": []}, {"native_decision_count": 2.0},
            {"decisions": decisions[:1]}, {"decisions": [None, None]},
            {"decisions": [decisions[0], decisions[0]]},
            {"decisions": [{**decisions[0], "python_accept": 1}, decisions[1]]},
            {"decisions": [{**decisions[0], "rust_returncode": 1}, decisions[1]]},
            {"decisions": [decisions[0], {**decisions[1], "rust_stderr": "{}"}]},
            {"decisions": [decisions[0], {**decisions[1], "rust_returncode": -9}]},
            {"decisions": [decisions[0], {**decisions[1], "input_sha256": ""}]},
            {"lexical_checks": None}, {"lexical_checks": probes[:-1]},
            {"lexical_checks": [probes[1], *probes[1:]]},
            {"lexical_checks": [{**probes[0], "passed": False}, *probes[1:]]},
            {"lexical_checks": [{**probes[0], "accepted_expected": True, "returncode": 0}, *probes[1:]]},
            {"lexical_checks": [{**probes[0], "returncode": 0}, *probes[1:]]},
            {"fixture_alias": None}, {"fixture_alias": {**smoke, "returncode": False}},
            {"fixture_alias": {**smoke, "returncode": 1}}, {"fixture_alias": {**smoke, "stdout": "{}"}},
        ):
            with self.subTest(change=change):
                self.parity.write_text(json.dumps({**self.valid, **change}))
                with self.assertRaises(ValueError):
                    package.validate_parity(self.parity, self.binary, self.revision)

    def test_unqualified_receipt_fails_assembly_and_replay_even_with_matching_hashes(self):
        self.make()
        altered = {**self.valid, "python_test_count": 0}
        self.parity.write_text(json.dumps(altered))
        with self.assertRaises(ValueError):
            package.assemble(self.out.parent / "other", self.binary, self.parity)
        self.assertFalse((self.out.parent / "other").exists())
        (self.out / package.PARITY).write_bytes(self.parity.read_bytes())
        receipt = json.loads(self.receipt.read_bytes())
        receipt["parity_sha256"] = package.sha(self.parity)
        self.receipt.write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):
            package.verify(self.out, package.sha(self.receipt))
