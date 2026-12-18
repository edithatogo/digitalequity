"""Verify a retained package against a separately retained build digest."""
import json
from pathlib import Path
import tempfile
import unittest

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
        self.parity = self.out.parent / "fixture.json"
        self.revision = package.output("git", "rev-parse", "HEAD")
        self.valid = parity_fixture(self.binary, self.revision)
        self.parity.write_text(json.dumps(self.valid))
        self.receipt = self.out / "build-receipt.json"

    def make(self):
        package.assemble(self.out, self.binary, self.parity)
        return package.sha(self.receipt)

    def test_identity_and_no_replacement(self):
        digest = self.make()
        receipt = package.verify(self.out, digest)
        self.assertEqual(receipt["code_licence"], "Apache-2.0")
        self.assertIn("separate", receipt["native_runtime_qualification"])
        with self.assertRaises(FileExistsError):
            self.make()
        with self.assertRaises(ValueError):
            package.verify(self.out, "0" * 64)

    def test_each_tampered_member_is_refused(self):
        digest = self.make()
        for path in self.out.iterdir():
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
