#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the Rust CLI and its embedded Python adapters with synthetic receipts.

This qualifies the reference adapter boundary only. It does not rerun the
research producers or confer native/scientific qualification on their receipts.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from test_medallion_python import Fixture, save
from source_readiness import sha256, strict_json
from verify import no_symlink_components, source_identity, write_json

BINARY = Path(os.environ.get("DHE_BINARY", str(ROOT / "target/debug/dhe")))
DECISIONS = []


class PythonMedallionCLI(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="dhe-python-medallion-cli-")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        self.fixture = Fixture(self.work)
        self.catalogue = self.work / "catalogue.json"

    def invoke(self, *args, accepted=True, offline=True):
        command = [str(BINARY), *(["--offline"] if offline else []), "medallion", *map(str, args)]
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=90)
        record = {"test": self.id(), "operation": args[0], "accepted_expected": accepted,
                  "returncode": process.returncode, "stdout": process.stdout, "stderr": process.stderr}
        DECISIONS.append(record)
        self.assertEqual(process.returncode == 0, accepted, json.dumps(record, indent=2))
        result = json.loads(process.stdout if accepted else process.stderr)
        self.assertEqual(result["status"], "passed" if accepted else "failed")
        return result

    def snapshot(self, output=None, accepted=True, offline=True):
        self.fixture.freeze()
        return self.invoke("snapshot", "--inventory", self.fixture.path,
            "--expected-sha256", sha256(self.fixture.path), "--output", output or self.catalogue,
            accepted=accepted, offline=offline)

    def verify(self, accepted=True):
        return self.invoke("verify", "--input", self.catalogue, "--expected-sha256", sha256(self.catalogue),
                           accepted=accepted)

    def test_native_cli_uses_explicit_python_boundary_and_deterministic_replay(self):
        before = {str(path): sha256(path) for path in self.work.rglob("*") if path.is_file()}
        result = self.snapshot()
        self.assertEqual(result["python_run_count"], 5)
        self.assertEqual(result["python_source_lock_count"], 1)
        self.assertEqual(result["source_count"], 0)
        self.assertEqual(result["run_count"], 0)
        self.assertFalse(result["scientific_admission_granted"])
        self.assertFalse(result["publication_authorised"])
        self.snapshot(self.work / "replay.json")
        self.assertEqual(self.catalogue.read_bytes(), (self.work / "replay.json").read_bytes())
        self.verify()
        catalogue = strict_json(self.catalogue)
        self.assertEqual(catalogue["schema_version"], "1.1.0")
        self.assertEqual(catalogue["python"]["interpreter"]["version"], "3.15.1")
        self.assertEqual(catalogue["python"]["adapter_sha256"], sha256(ROOT / "tools/medallion_python.py"))
        self.assertEqual(catalogue["python"]["source_verifier_sha256"], sha256(ROOT / "tools/source_readiness.py"))
        for run in catalogue["python"]["runs"]:
            self.assertEqual(run["receipt"], self.fixture.receipt(run["id"]))
            self.assertFalse(run["native_dhe_qualification"])
            self.assertFalse(run["scientific_admission_granted"])
        self.assertEqual(before, {path: sha256(Path(path)) for path in before})

    def test_changed_retained_evidence_invalidates_saved_catalogue(self):
        self.snapshot()
        for path in (self.fixture.sources / "terms.txt", self.work / "regional-national/report.md",
                     self.work / "health_descriptive.py"):
            original = path.read_bytes()
            path.write_bytes(original + b"\nsynthetic change\n")
            with self.subTest(path=path.name):
                self.verify(accepted=False)
            path.write_bytes(original)
        self.verify()

    def test_native_version_does_not_silently_admit_python_extensions(self):
        self.fixture.inventory["schema_version"] = "1.0.0"
        self.snapshot(accepted=False)
        self.assertFalse(self.catalogue.exists())
        self.fixture.inventory["schema_version"] = "1.1.0"
        del self.fixture.inventory["python"]
        self.snapshot(accepted=False)
        self.assertFalse(self.catalogue.exists())

    def test_pinned_interpreter_cannot_add_commands_or_drift(self):
        interpreter = self.fixture.inventory["python"]["interpreter"]
        for key, value in (("sha256", "0" * 64), ("version", "3.12.16"),
                           ("version_args", ["-c", "raise RuntimeError('unreviewed')"])):
            original = copy.deepcopy(interpreter)
            interpreter[key] = value
            with self.subTest(field=key):
                self.snapshot(accepted=False)
                self.assertFalse(self.catalogue.exists())
            interpreter.clear()
            interpreter.update(original)

    def test_missing_lineage_and_unsupported_receipts_fail_without_an_output(self):
        ancestor = self.fixture.named("health-fnq")
        self.fixture.runs.remove(ancestor)
        self.snapshot(accepted=False)
        self.assertFalse(self.catalogue.exists())
        self.fixture.runs.append(ancestor)
        ancestor["adapter"] = "arbitrary-json/1"
        self.snapshot(accepted=False)
        self.assertFalse(self.catalogue.exists())

    def test_catalogue_cannot_promote_scope_or_overwrite_evidence(self):
        self.snapshot()
        original = self.catalogue.read_bytes()
        self.snapshot(accepted=False)
        self.assertEqual(self.catalogue.read_bytes(), original)
        altered = strict_json(self.catalogue)
        altered["python"]["scientific_admission_granted"] = True
        save(self.catalogue, altered)
        self.verify(accepted=False)

    def test_offline_mode_and_input_paths_are_enforced(self):
        self.snapshot(accepted=False, offline=False)
        self.assertFalse(self.catalogue.exists())
        alias = self.work / "producer-alias.py"
        original = self.work / "health_descriptive.py"
        alias.symlink_to(original)
        self.fixture.named("health-fnq")["producer_files"]["health_descriptive.py"]["path"] = str(alias)
        self.snapshot(accepted=False)
        self.assertFalse(self.catalogue.exists())


def main():
    global BINARY
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True, help="Fresh external qualification receipt")
    parser.add_argument("--binary", type=Path, default=BINARY)
    args = parser.parse_args()
    if sys.version_info[:3] != (3, 15, 1) or sys.implementation.name != "cpython":
        parser.error("qualify with the pinned CPython 3.15.1")
    BINARY = no_symlink_components(args.binary).resolve(strict=True)
    receipt = no_symlink_components(args.receipt)
    if receipt.exists() or any((parent / ".git").exists() for parent in receipt.parents):
        parser.error("receipt must be a fresh external file")
    if not BINARY.is_file():
        parser.error("build the pinned Rust CLI first")
    binary_before = sha256(BINARY)
    source_before = source_identity(ROOT)
    source_paths = ("src/medallion.rs", "src/medallion/python.rs", "tools/medallion_python.py",
                    "tools/source_readiness.py", "tests/test_medallion_python.py", "tests/qualify_python_medallion.py")
    source_files = {path: sha256(ROOT / path) for path in source_paths}
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PythonMedallionCLI))
    source_after = source_identity(ROOT)
    stable = (binary_before == sha256(BINARY) and source_after == source_before
              and source_files == {path: sha256(ROOT / path) for path in source_paths})
    success = result.wasSuccessful() and result.testsRun > 0 and not result.skipped and stable
    record = {"schema_version": "1.0.0", "status": "passed" if success else "failed",
        "source": source_before, "source_after": source_after, "source_files": source_files,
        "source_and_binary_stable": stable,
        "binary_sha256": binary_before, "python_test_count": result.testsRun,
        "native_decision_count": len(DECISIONS), "decisions": DECISIONS,
        "qualification_scope": "synthetic retained-receipt adapters through Rust and isolated CPython; no producer numerical reanalysis",
        "original_producer_runtime_qualified": False, "scientific_admission_granted": False,
        "publication_authorised": False}
    receipt.parent.mkdir(parents=True, exist_ok=True)
    write_json(receipt, record)
    print(json.dumps({key: record[key] for key in ("status", "python_test_count", "native_decision_count", "binary_sha256")}))
    return int(not success)


if __name__ == "__main__":
    raise SystemExit(main())
