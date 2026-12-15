#!/usr/bin/env python3
"""Compare independent Track 06 fixture decisions with the actual Rust CLI.

This tests contract admission and tiny arithmetic only. It does not run an
estimator or qualify a scientific design, empirical effect, or interval.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_outcomes_contracts as oracle

BINARY = Path(os.environ.get("DHE_BINARY", str(ROOT / "target/debug/dhe"))).resolve()
DECISIONS = []


def invoke(raw):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "bundle.json"
        path.write_bytes(raw)
        return subprocess.run([str(BINARY), "--offline", "contracts", "validate",
                               "--input", str(path)], cwd=ROOT, capture_output=True, text=True)


class RustOutcomesParity(oracle.OutcomesContracts):
    def errors(self, bundle):
        expected = super().errors(bundle)
        raw = json.dumps(bundle, ensure_ascii=False, allow_nan=False).encode()
        result = invoke(raw)
        record = {"test": self.id(), "input_sha256": hashlib.sha256(raw).hexdigest(),
                  "python_accept": not expected, "rust_returncode": result.returncode,
                  "rust_stderr": result.stderr}
        DECISIONS.append(record)
        self.assertEqual(result.returncode == 0, not expected, json.dumps(record, indent=2))
        if expected:
            self.assertEqual(json.loads(result.stderr)["status"], "failed")
        return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Native qualification receipt destination")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RustOutcomesParity))
    lexical = []
    fixture = oracle.read(ROOT / "fixtures/outcomes/minimal.json")
    for token, accepted in [("-0", False), ("0", True), ("-0.0", True),
                            ("18446744073709551616", False),
                            ("-9223372036854775809", False), ("1e20", True)]:
        fixture["tables"]["run_manifest"]["rows"][0]["parameters"]["numeric_domain_probe"] = "__LEXICAL_TOKEN__"
        raw = json.dumps(fixture).replace('"__LEXICAL_TOKEN__"', token).encode()
        check = invoke(raw)
        lexical.append({"token": token, "expected_accept": accepted, "returncode": check.returncode,
                        "stderr": check.stderr, "passed": (check.returncode == 0) == accepted})
    smoke = subprocess.run([str(BINARY), "--offline", "contracts", "validate", "--fixture", "outcomes-small"],
                           cwd=ROOT, capture_output=True, text=True)
    success = result.wasSuccessful() and all(item["passed"] for item in lexical) and smoke.returncode == 0
    source_files = ["src/outcomes_contracts.rs", "src/contracts.rs", "src/lib.rs", "src/main.rs", "tools/check_contracts.py",
                    "tests/test_outcomes_contracts.py", "tools/check_outcomes_contracts.py",
                    "contracts/track-06/0.1.0/schema.json", "contracts/track-06/0.1.0/catalogue.json",
                    "fixtures/outcomes/minimal.json", "fixtures/outcomes/numerical-reference.json",
                    "fixtures/outcomes/window-reference.json", "fixtures/outcomes/design.json"]
    receipt = {"status": "passed" if success else "failed", "scope": "Track 06 contract admission; no estimator or empirical inference",
               "checkout_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "working_tree_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
               "qualified_source_hashes": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in source_files},
               "binary_sha256": hashlib.sha256(BINARY.read_bytes()).hexdigest(), "python_test_count": result.testsRun,
               "native_decision_count": len(DECISIONS), "decisions": DECISIONS, "lexical_checks": lexical,
               "fixture_alias": {"returncode": smoke.returncode, "stdout": smoke.stdout, "stderr": smoke.stderr}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ["status", "checkout_commit", "binary_sha256", "python_test_count", "native_decision_count"]}))
    return not success


if __name__ == "__main__":
    sys.exit(main())
