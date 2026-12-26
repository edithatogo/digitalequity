# SPDX-License-Identifier: Apache-2.0
"""Offline admission checks for the five Python dependency groups."""
from pathlib import Path
import hashlib
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_python_wheels as wheels


class WheelAdmissionTests(unittest.TestCase):
    def directory(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return Path(temp.name)

    def test_project_and_legacy_views_bind_the_same_lock(self):
        packages = wheels.locked_packages(ROOT)
        self.assertEqual(len(packages), 36)
        self.assertEqual(packages["rpds-py"][0], "2026.9.1")
        self.assertEqual({p.stem.removeprefix("requirements-")
                          for p in ROOT.glob("requirements-*.txt")}, wheels.GROUPS)

    def test_changed_pin_missing_hash_and_conflicting_lock_fail(self):
        root = self.directory()
        files = [ROOT / "pyproject.toml", ROOT / "uv.lock", *ROOT.glob("requirements-*.txt")]
        for p in files:
            shutil.copyfile(p, root / p.name)
        for name, before, after in [
            ("pyproject.toml", "attrs==26.1.0", "attrs==26.1.1"),
            ("uv.lock", 'version = "3.1.5"', 'version = "3.1.6"'),
            ("requirements-contracts.txt", "PyYAML==6.0.5", "PyYAML>=6.0.5"),
            ("requirements-native-audit.txt", "--hash=sha256:", "--hash=sha256:0"),
            ("requirements-native-audit.txt", "a0b2b9fe", "00000000"),
            ("requirements-contracts.txt", "PyYAML==6.0.5", "jsonschema==4.26.0"),
        ]:
            with self.subTest(name=name, before=before):
                path = root / name
                original = path.read_text()
                self.assertIn(before, original)
                path.write_text(original.replace(before, after, 1))
                with self.assertRaises(ValueError):
                    wheels.locked_packages(root)
                path.write_text(original)
        (root / "requirements-native-audit.txt").write_text("mpmath==1.3.0\n")
        with self.assertRaisesRegex(ValueError, "missing hashes"):
            wheels.locked_packages(root)

    def setUp(self):
        self.cache = self.directory()
        self.file = self.cache / "a-1-py3-none-any.whl"
        self.file.write_bytes(b"abc")
        self.sha = "sha256:" + hashlib.sha256(b"abc").hexdigest()
        self.package = {"a": ("1", {self.file.name: (3, self.sha)})}

    def test_canonical_output(self):
        b = self.cache / "b-1-py3-none-any.whl"
        b.write_bytes(b"abc")
        self.package["b"] = ("1", {b.name: (3, self.sha)})
        self.assertEqual(wheels.wheel_lock(self.cache, self.package),
                         f"a==1 --hash={self.sha}\nb==1 --hash={self.sha}\n")

    def test_missing_wrong_size_or_same_size_mutation(self):
        for data in (b"def", b"abcd"):
            self.file.write_bytes(data)
            with self.assertRaises(ValueError):
                wheels.wheel_lock(self.cache, self.package)
        self.file.unlink()
        with self.assertRaisesRegex(ValueError, "missing wheels"):
            wheels.wheel_lock(self.cache, self.package)

    def test_symlinks_and_additional_files(self):
        source = self.directory() / self.file.name
        self.file.rename(source)
        self.file.symlink_to(source)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            wheels.wheel_lock(self.cache, self.package)
        self.file.unlink()
        self.file.hardlink_to(source)
        self.assertEqual(wheels.wheel_lock(self.cache, self.package),
                         f"a==1 --hash={self.sha}\n")
        (self.cache / "extra").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            wheels.wheel_lock(self.cache, self.package)

    def test_two_candidate_wheels_for_one_project(self):
        second = self.cache / "a-1-py2.py3-none-any.whl"
        second.write_bytes(b"abc")
        self.package["a"][1][second.name] = (3, self.sha)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            wheels.wheel_lock(self.cache, self.package)


if __name__ == "__main__":
    unittest.main()
