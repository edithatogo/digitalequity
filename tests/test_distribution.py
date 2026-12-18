"""Verify a retained package against a separately retained build digest."""
import json
from pathlib import Path
import tempfile
import unittest

from tools import package_qualified_binary as package


class DistributionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "bundle"
        self.binary = self.out.parent / "fixture"
        self.binary.write_bytes(b"synthetic only")
        self.parity = self.out.parent / "fixture.json"
        self.parity.write_text(json.dumps({
            "status": "passed", "binary_sha256": package.sha(self.binary),
            "oracle_checkout_commit": package.output("git", "rev-parse", "HEAD"),
        }))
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
