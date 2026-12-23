# SPDX-License-Identifier: Apache-2.0
"""Bounded TRACK-20-PR-1 parity against the merged Dapane CLI.

Synthetic only; no runtime cutover, source-data analysis or stage promotion.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from fractions import Fraction
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier.dapane_adapter import discount_cash_flows

PIN = "2c3d1474c371f895c8417e55c2b25b2f754fdf83"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision(path):
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def rational(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def request(binary, amounts, rate, timing, basis="real", scale=2):
    return subprocess.run(
        [str(binary), "evaluate-discount", "-"],
        input=json.dumps({
            "schema_version": "0.1", "basis": basis, "real_rate": rate,
            "timing": timing, "scale": scale, "annual_amounts": amounts,
        }),
        text=True, capture_output=True, timeout=20, check=False,
    )


def verify(root):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("run the installed-provider comparison in GitHub Actions")
    if sys.version_info[:3] != (3, 15, 1):
        raise ValueError("require pinned consumer Python")
    if revision(root) != PIN:
        raise ValueError("wrong immutable provider revision")
    binary = root / "target/debug/dapane"
    scenarios = [
        ("pbac-5-start", ["100", "105", "110.25"], "0.05", "start_of_year", "300.00"),
        ("qld-7-end", ["107", "114.49"], "0.07", "end_of_year", "200.00"),
        ("zero", ["10", "20.50", "0.50"], "0", "start_of_year", "31.00"),
        ("round-total-not-periods", ["0.005", "0.005"], "0", "start_of_year", "0.01"),
        ("half-even-up", ["0.015"], "0", "start_of_year", "0.02"),
    ]
    costs = ["500000", "40000", "40000", "40000", "40000"]
    for rate in ("0", "0.035", "0.05", "0.07"):
        scenarios.append(("five-year-" + rate, costs, rate, "start_of_year",
                          "660000.00" if rate == "0" else None))
    passed = []
    for name, amounts, rate, timing, expected in scenarios:
        local = discount_cash_flows(amounts, real_rate=rate, timing=timing)
        execution = request(binary, amounts, rate, timing)
        if execution.returncode:
            raise RuntimeError(name + ": " + execution.stderr)
        native = json.loads(execution.stdout)
        assert native["schema_version"] == "0.1", name
        assert native["method_version"] == "dapane-discount-v0.1.0", name
        assert native["scale"] == 2, name
        for field in ("basis", "timing", "horizon_years", "present_value_rounded"):
            assert native[field] == local[field], (name, field)
        assert rational(native["real_rate"]) == Fraction(local["real_rate"]), name
        assert rational(native["present_value_exact"]) == rational(local["present_value_rational"]), name
        assert len(native["periods"]) == len(local["periods"]) == len(amounts), name
        for actual, reference in zip(native["periods"], local["periods"], strict=True):
            for field in ("year_index", "exponent", "present_value_rounded"):
                assert actual[field] == reference[field], (name, field)
            for field in ("undiscounted_exact", "present_value_exact"):
                assert rational(actual[field]) == Fraction(reference[field]), (name, field)
        if expected is not None:
            assert native["present_value_rounded"] == expected, name
        passed.append({"case": name, "present_value_exact": native["present_value_exact"],
                       "present_value_rounded": native["present_value_rounded"]})

    rejected = []
    for name, amounts, rate, timing, basis, expected_code in (
        ("nominal", ["100"], "0.05", "start_of_year", "nominal", "basis_mismatch"),
        ("high-rate", ["100"], "0.51", "start_of_year", "real", "invalid_rate"),
        ("empty", [], "0.05", "start_of_year", "real", "invalid_request"),
    ):
        try:
            discount_cash_flows(amounts, real_rate=rate, timing=timing, basis=basis)
        except ValueError:
            pass
        else:
            raise AssertionError("local reference accepted " + name)
        execution = request(binary, amounts, rate, timing, basis)
        assert execution.returncode != 0 and not execution.stdout.strip(), name
        assert json.loads(execution.stderr)["code"] == expected_code, name
        rejected.append(name)
    return {
        "status": "passed",
        "scope": "synthetic_discount_cli_parity_only",
        "provider_revision": PIN,
        "provider_binary_sha256": digest(binary),
        "provider_lock_sha256": digest(root / "Cargo.lock"),
        "consumer_revision": revision(ROOT),
        "consumer_adapter_sha256": digest(ROOT / "frontier/dapane_adapter.py"),
        "test_sha256": digest(Path(__file__)),
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "passed_cases": passed,
        "rejected_cases": rejected,
        "stage_a_complete": False,
        "stage_b_started": False,
        "scientific_admission": False,
        "publication_authorised": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.provider_root.resolve())
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Passed {len(result['passed_cases'])} positive and "
          f"{len(result['rejected_cases'])} rejection cases")
