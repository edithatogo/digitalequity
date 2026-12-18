#!/usr/bin/env python3
"""Cross-check Indoor mutation decisions using the independent oracle and Rust CLI."""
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
sys.path.insert(0, str(ROOT / "tests"))
import test_indoor_contracts as oracle

BINARY = Path(os.environ.get("DHE_BINARY", str(ROOT / "target/debug/dhe"))).resolve()
DECISIONS = []


def invoke(raw):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "bundle.json"
        path.write_bytes(raw)
        return subprocess.run([str(BINARY), "--offline", "contracts", "validate",
                               "--input", str(path)], cwd=ROOT, capture_output=True, text=True)


class RustIndoorParity(oracle.IndoorContracts):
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "qualified-indoor-contracts.json",
                        help="Fresh qualification receipt destination")
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("receipt already exists; refusing to overwrite evidence")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RustIndoorParity)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    lexical = []
    fixture = oracle.read(ROOT / "fixtures/indoor/minimal.json")
    for token, accepted in [("-0", False), ("0", True), ("-0.0", True),
                            ("18446744073709551616", False),
                            ("-9223372036854775809", False), ("1e20", True)]:
        fixture["tables"]["run_manifest"]["rows"][0]["parameters"]["numeric_domain_probe"] = "__LEXICAL_TOKEN__"
        raw = json.dumps(fixture).replace('"__LEXICAL_TOKEN__"', token).encode()
        check = invoke(raw)
        lexical.append({"token": token, "accepted_expected": accepted,
                        "returncode": check.returncode, "stderr": check.stderr,
                        "passed": (check.returncode == 0) == accepted})
    smoke = subprocess.run([str(BINARY), "--offline", "contracts", "validate",
                            "--fixture", "indoor-small"], cwd=ROOT, capture_output=True, text=True)
    success = result.wasSuccessful() and all(item["passed"] for item in lexical) and smoke.returncode == 0
    with BINARY.open("rb") as stream:
        binary_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    receipt = {"status": "passed" if success else "failed",
               "oracle_checkout_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "binary_sha256": binary_hash, "python_test_count": result.testsRun,
               "native_decision_count": len(DECISIONS), "decisions": DECISIONS,
               "lexical_checks": lexical,
               "fixture_alias": {"returncode": smoke.returncode, "stdout": smoke.stdout, "stderr": smoke.stderr}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as target:
        target.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ["status", "oracle_checkout_commit", "binary_sha256",
                                                  "python_test_count", "native_decision_count"]}))
    sys.exit(not success)
