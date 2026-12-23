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
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier.dapane_adapter import (
    DAPANE_PINNED_REVISION, discount_cash_flows, evaluate_interval_schedule,
    evaluate_nwau_funding_view,
)

PIN = "1be40cbb801e3ce589ea06f138e09b5736688f0b"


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


def verify_interval(root, binary):
    # Reuse the actual upstream synthetic rate-boundary fixture.
    fixture = root / "fixtures/intervals/rate-boundary.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))

    def native(request_data):
        return subprocess.run(
            [str(binary), "evaluate-intervals", "-"],
            input=json.dumps(request_data), text=True, capture_output=True,
            timeout=20, check=False,
        )

    reference = evaluate_interval_schedule(data)
    run = native(data)
    if run.returncode:
        raise RuntimeError("interval rate boundary: " + run.stderr)
    report = json.loads(run.stdout)
    segments = sorted(report["segments"], key=lambda row: (row["interval_id"], row["start"]))
    expected = sorted(reference["segments"], key=lambda row: (row["interval_id"], row["start"]))
    assert len(segments) == len(expected) == 2
    valued = {row["id"]: row for row in report["report"]["lines"]}
    assert len(valued) == 2
    for actual, mirror, quantity, cost in zip(
        segments, expected, (Fraction(1, 3), Fraction(2, 3)),
        ("30.00", "80.00"), strict=True,
    ):
        for field in ("interval_id", "quote_id", "start", "end"):
            assert actual[field] == mirror[field], field
        assert rational(actual["quantity"]) == Fraction(mirror["quantity_exact"]) == quantity
        line = valued[actual["line_id"]]
        assert line["quote_id"] == actual["quote_id"]
        assert rational(line["quantity"]) == quantity
        assert rational(line["exact"]) == Fraction(mirror["amount_exact"]) == Fraction(cost)
        assert line["rounded"] == mirror["amount_rounded"] == cost
    totals = report["report"]["totals"]
    assert rational(totals["exact"]) == Fraction(reference["totals"]["exact"]) == 110
    assert totals["rounded"] == reference["totals"]["sum_of_rounded_segments"] == "110.00"
    assert sum((rational(row["quantity"]) for row in segments), Fraction(0)) == 1
    rejected = []
    for name, quote_index, field, value, code in (
        ("gap", 1, "valid_from", "2026-02-02", "quote_gap"),
        ("overlap", 0, "valid_to", "2026-02-02", "quote_overlap"),
    ):
        bad = json.loads(fixture.read_text(encoding="utf-8"))
        bad["request"]["quotes"][quote_index][field] = value
        try:
            evaluate_interval_schedule(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("local reference accepted interval " + name)
        execution = native(bad)
        assert execution.returncode != 0 and not execution.stdout.strip(), name
        assert json.loads(execution.stderr)["code"] == code, name
        rejected.append({"case": name, "native_error": code})
    return {
        "scope": "synthetic_rate_boundary_only",
        "fixture_sha256": digest(fixture),
        "segments": [
            {"quote_id": row["quote_id"], "start": row["start"], "end": row["end"],
             "quantity": row["quantity"], "rounded": valued[row["line_id"]]["rounded"]}
            for row in segments
        ],
        "total_exact": totals["exact"],
        "total_rounded": totals["rounded"],
        "passed_cases": ["rate-boundary"],
        "rejected_cases": rejected,
    }


def verify_nwau_funding_vs_opportunity_cost(binary):
    """Verify exact NWAU/NEP26 funding vs economic_cost separation on native CLI."""
    def run_eval(payload):
        return subprocess.run(
            [str(binary), "evaluate", "-"],
            input=json.dumps(payload),
            text=True, capture_output=True, timeout=30, check=False,
        )

    src = {
        "id": "ihacpa-nep26-synthetic",
        "version": "2026-27",
        "evidence": "synthetic",
        "access": "public",
        "validation": "unvalidated",
    }
    funding_req = {
        "schema_version": "0.1",
        "run_id": "track20-nwau-funding",
        "knowledge_cutoff": "2026-09-01",
        "policy": {
            "id": "au-nep26-funding", "version": "1", "currency": "AUD",
            "price_year": 2026, "perspective": "payer", "basis": "funding",
            "rounding": {"scale": 2, "mode": "half_even"},
        },
        "quotes": [{
            "id": "nep26-nwau", "kind": "activity_measure",
            "target": "synthetic-pph-acute", "unit": "NWAU",
            "amount": "7418", "per_quantity": "1", "currency": "AUD",
            "price_year": 2026, "basis": "funding",
            "components": ["activity_funding"],
            "valid_from": "2026-07-01", "valid_to": "2027-07-01",
            "known_from": "2026-03-01", "source": src,
        }],
        "usage": [{
            "id": "line-pph-acute-01", "use_id": "pph-acute-synthetic-01",
            "quote_id": "nep26-nwau", "kind": "activity_measure",
            "target": "synthetic-pph-acute", "unit": "NWAU",
            "quantity": "1.25", "service_date": "2026-08-15", "source": src,
        }],
    }
    econ_req = {
        "schema_version": "0.1",
        "run_id": "track20-economic-cost",
        "knowledge_cutoff": "2026-09-01",
        "policy": {
            "id": "au-economic-cost", "version": "1", "currency": "AUD",
            "price_year": 2026, "perspective": "provider", "basis": "economic_cost",
            "rounding": {"scale": 2, "mode": "half_even"},
        },
        "quotes": [{
            "id": "tower-capex-quote", "kind": "resource_use",
            "target": "tower-capex", "unit": "tower",
            "amount": "603000", "per_quantity": "1", "currency": "AUD",
            "price_year": 2026, "basis": "economic_cost",
            "components": ["capital"],
            "valid_from": "2026-07-01", "valid_to": "2027-07-01",
            "known_from": "2026-03-01", "source": src,
        }],
        "usage": [{
            "id": "line-tower-1", "use_id": "tower-1",
            "quote_id": "tower-capex-quote", "kind": "resource_use",
            "target": "tower-capex", "unit": "tower",
            "quantity": "1", "service_date": "2026-08-15", "source": src,
        }],
    }
    fund_run = run_eval(funding_req)
    if fund_run.returncode:
        raise RuntimeError("funding evaluation failed: " + fund_run.stderr)
    econ_run = run_eval(econ_req)
    if econ_run.returncode:
        raise RuntimeError("economic_cost evaluation failed: " + econ_run.stderr)
    fund_doc = json.loads(fund_run.stdout)
    econ_doc = json.loads(econ_run.stdout)
    wrapped_econ = {
        **econ_doc,
        "totals": {
            **econ_doc["totals"],
            "basis": econ_doc["policy"]["basis"],
            "exact": str(rational(econ_doc["totals"]["exact"])),
        },
    }
    local = evaluate_nwau_funding_view(
        activities=[{
            "id": "pph-acute-synthetic-01",
            "classification_code": "SYNTHETIC-PPH-DRG",
            "service_date": "2026-08-15",
            "nwau": "1.25",
        }],
        resource_cost_report=wrapped_econ,
    )
    assert rational(fund_doc["totals"]["exact"]) == Fraction(local["views"]["funding"]["total_funding_exact_aud"])
    assert fund_doc["totals"]["rounded"] == local["views"]["funding"]["total_funding_rounded_aud"]
    assert rational(econ_doc["totals"]["exact"]) == Fraction(local["views"]["resource_cost"]["total_exact_aud"])
    assert econ_doc["totals"]["rounded"] == local["views"]["resource_cost"]["total_rounded_aud"]
    assert local["opportunity_cost_combined_with_funding"] is False
    assert local["combined_total_omitted"] is True

    rejected = []
    bad_date = json.loads(json.dumps(funding_req))
    bad_date["usage"][0]["service_date"] = "2025-08-15"
    bad_basis = json.loads(json.dumps(funding_req))
    bad_basis["policy"]["basis"] = "economic_cost"
    for name, payload, code in (
        ("out-of-window-date", bad_date, "quote_not_effective"),
        ("mixed-basis", bad_basis, "valuation_mismatch"),
    ):
        execution = run_eval(payload)
        assert execution.returncode != 0 and not execution.stdout.strip(), name
        assert json.loads(execution.stderr)["code"] == code, name
        rejected.append({"case": name, "native_error": code})
    return {
        "scope": "synthetic_nwau_nep26_funding_vs_economic_cost_only",
        "funding_exact": fund_doc["totals"]["exact"],
        "funding_rounded_aud": fund_doc["totals"]["rounded"],
        "economic_cost_exact": econ_doc["totals"]["exact"],
        "economic_cost_rounded_aud": econ_doc["totals"]["rounded"],
        "combined_total_omitted": True,
        "rejected_cases": rejected,
    }


def verify(root):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("run the installed-provider comparison in GitHub Actions")
    if sys.version_info[:3] != (3, 15, 1):
        raise ValueError("require pinned consumer Python")
    if revision(root) != PIN or DAPANE_PINNED_REVISION != PIN:
        raise ValueError("wrong immutable provider revision")
    requires_python = tomllib.loads((root / "pyproject.toml").read_text())["project"]["requires-python"]
    assert requires_python == ">=3.15.1,<3.16"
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
        "scope": "synthetic_discount_interval_and_nwau_cli_parity_only",
        "interval": verify_interval(root, binary),
        "nwau_funding_vs_opportunity_cost": verify_nwau_funding_vs_opportunity_cost(binary),
        "provider_revision": PIN,
        "transport": "native_cli_json",
        "consumer_python": "3.15.1",
        "python_package_requires_python": requires_python,
        "python_package_installed": False,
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
          f"{len(result['rejected_cases'])} rejection cases; "
          f"interval: {len(result['interval']['passed_cases'])} positive and "
          f"{len(result['interval']['rejected_cases'])} rejection cases")
