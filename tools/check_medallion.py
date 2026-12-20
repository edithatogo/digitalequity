#!/usr/bin/env python3
"""Qualify the offline medallion CLI using retained synthetic source contracts.

This check needs the built Rust executable and no native spatial runtime. The
separate tests/native_medallion.py driver qualifies Silver/Gold native lineage.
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
sys.path.insert(0, str(ROOT / "tools"))
from source_readiness import sha256, strict_json
from verify import write_json

BINARY = Path(os.environ.get("DHE_BINARY", str(ROOT / "target/debug/dhe"))).resolve()
DECISIONS: list[dict] = []


class MedallionCLI(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="dhe-medallion-cli-")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        fixture = ROOT / "fixtures/foundation/runtime"
        self.source = self.work / "area.json"
        self.terms = self.work / "terms.txt"
        self.source.write_bytes((fixture / "area.json").read_bytes())
        self.terms.write_bytes((fixture / "terms.txt").read_bytes())
        self.asset = strict_json(fixture / "job.json")["assets"][0]
        self.asset["path"] = self.source.name
        self.asset["terms_path"] = self.terms.name
        self.assertEqual(sha256(self.source), self.asset["receipt"]["sha256"])
        self.assertEqual(sha256(self.terms), self.asset["receipt"]["terms_sha256"])
        self.inventory = self.work / "inventory.json"
        self.catalogue = self.work / "catalogue.json"
        self.freeze({"schema_version": "1.0.0", "sources": [self.asset], "runs": []})

    def freeze(self, value):
        self.inventory.write_text(json.dumps(value, indent=2) + "\n")

    def invoke(self, *args, accepted=True, offline=True):
        command = [str(BINARY), *(["--offline"] if offline else []), "medallion", *map(str, args)]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
        record = {"test": self.id(), "operation": args[0], "accepted_expected": accepted,
                  "returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
        DECISIONS.append(record)
        self.assertEqual(result.returncode == 0, accepted, json.dumps(record, indent=2))
        value = json.loads(result.stdout if accepted else result.stderr)
        self.assertEqual(value["status"], "passed" if accepted else "failed")
        return value

    def snapshot(self, output=None, expected=None, accepted=True, offline=True):
        return self.invoke("snapshot", "--inventory", self.inventory,
                           "--expected-sha256", expected or sha256(self.inventory),
                           "--output", output or self.catalogue,
                           accepted=accepted, offline=offline)

    def verify(self, path=None, expected=None, accepted=True):
        path = path or self.catalogue
        return self.invoke("verify", "--input", path, "--expected-sha256", expected or sha256(path),
                           accepted=accepted)

    def test_replay_is_deterministic_and_preserves_full_receipt_and_scope(self):
        initial = {p.name: sha256(p) for p in (self.source, self.terms, self.inventory)}
        self.snapshot()
        alternate = self.work / "second-catalogue.json"
        self.snapshot(alternate)
        self.assertEqual(self.catalogue.read_bytes(), alternate.read_bytes())
        result = self.verify()
        self.assertEqual(result["source_count"], 1)
        self.assertEqual(result["run_count"], 0)
        catalogue = strict_json(self.catalogue)
        self.assertEqual(catalogue["sources"][0]["receipt"], self.asset["receipt"])
        self.assertEqual(catalogue["sources"][0]["layer"], "bronze")
        self.assertEqual(catalogue["inventory"]["sha256"], sha256(self.inventory))
        self.assertFalse(catalogue["scope"]["scientific_admission_granted"])
        self.assertFalse(catalogue["scope"]["publication_authorised"])
        self.assertEqual(initial, {p.name: sha256(p) for p in (self.source, self.terms, self.inventory)})

    def test_acquired_held_source_keeps_its_restrictions(self):
        held = copy.deepcopy(self.asset)
        held["receipt"]["source_release_id"] = "synthetic_held_v1"
        held["receipt"]["analysis_eligibility"] = "conditional"
        held["receipt"]["analysis_eligibility_reason"] = "Synthetic rights review still pending"
        held["receipt"]["reuse_status"] = "unknown"
        held["receipt"]["redistribution_status"] = "unknown"
        self.freeze({"schema_version": "1.0.0", "sources": [self.asset, held], "runs": []})
        self.snapshot()
        rows = {row["receipt"]["source_release_id"]: row for row in strict_json(self.catalogue)["sources"]}
        self.assertEqual(rows["synthetic_held_v1"]["receipt"], held["receipt"])
        self.assertFalse(rows["synthetic_held_v1"]["analytical_admission"])
        self.verify()

    def test_wrong_input_pins_and_existing_output_are_refused(self):
        self.snapshot(expected="0" * 64, accepted=False)
        self.assertFalse(self.catalogue.exists())
        self.snapshot()
        before = self.catalogue.read_bytes()
        self.snapshot(accepted=False)
        self.assertEqual(self.catalogue.read_bytes(), before)
        self.verify(expected="0" * 64, accepted=False)

    def test_source_and_terms_changes_invalidate_retained_catalogue(self):
        self.snapshot()
        for path in (self.source, self.terms):
            with self.subTest(changed=path.name):
                before = path.read_bytes()
                path.write_bytes(before + b"\nchanged synthetic fixture\n")
                self.verify(accepted=False)
                path.write_bytes(before)
        self.verify()

    def test_catalogue_and_frozen_inventory_changes_are_detected(self):
        self.snapshot()
        original = self.catalogue.read_bytes()
        altered = strict_json(self.catalogue)
        altered["scope"]["publication_authorised"] = True
        path = self.work / "altered-catalogue.json"
        write_json(path, altered)
        self.verify(path, accepted=False)
        self.assertEqual(self.catalogue.read_bytes(), original)
        self.inventory.write_text(self.inventory.read_text() + "\n")
        self.verify(accepted=False)

    def test_duplicate_source_id_and_unknown_inventory_fields_are_refused(self):
        original = strict_json(self.inventory)
        duplicate = copy.deepcopy(original)
        duplicate["sources"].append(copy.deepcopy(self.asset))
        unknown = copy.deepcopy(original)
        unknown["unreviewed_permission"] = True
        for value in (duplicate, unknown):
            with self.subTest(inventory=value):
                self.freeze(value)
                self.snapshot(accepted=False)
                self.assertFalse(self.catalogue.exists())

    def test_offline_mode_is_required(self):
        self.snapshot(accepted=False, offline=False)
        self.assertFalse(self.catalogue.exists())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New verification receipt file")
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("receipt already exists; refusing to overwrite evidence")
    if not BINARY.is_file():
        parser.error("build the pinned Rust CLI before qualifying medallion commands")
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MedallionCLI))
    success = result.wasSuccessful() and result.testsRun > 0 and not result.skipped
    receipt = {"status": "passed" if success else "failed",
               "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "binary_sha256": sha256(BINARY), "python_test_count": result.testsRun,
               "native_decision_count": len(DECISIONS), "decisions": DECISIONS,
               "qualification_scope": "synthetic offline Bronze CLI; no native spatial or scientific qualification"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, receipt)
    print(json.dumps({key: receipt[key] for key in ("status", "python_test_count", "native_decision_count", "binary_sha256")}))
    return int(not success)


if __name__ == "__main__":
    sys.exit(main())
