#!/usr/bin/env python3
"""Run the existing adversarial contract cases against the Rust production CLI.

The Python checker remains an independent qualification oracle. Production
validation is performed by the Rust process, with its own JSON Schema library.
"""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_contracts as oracle


class RustContractParity(oracle.ContractAcceptance):
    def run_rust(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text(json.dumps(self.data))
            return subprocess.run([os.environ.get("DHE_BINARY", str(ROOT / "target/debug/dhe")),
                                   "contracts", "validate", "--input", str(path)],
                                  capture_output=True, text=True, cwd=ROOT)

    def accepted(self):
        result = self.run_rust()
        self.assertEqual(result.returncode, 0, result.stderr)

    def rejected(self, fragment):
        result = self.run_rust()
        self.assertNotEqual(result.returncode, 0, "Rust accepted an invalid contract")
        self.assertEqual(json.loads(result.stderr)["status"], "failed")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RustContractParity)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
