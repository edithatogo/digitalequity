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
    DAPANE_PINNED_REVISION, IHACPA_NEP26_DEFAULT, discount_cash_flows,
    evaluate_interval_schedule, evaluate_nwau_funding_view,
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


def verify_funding(root, binary):
    # Use the provider's existing activity and resource valuation contracts.
    # The NEP quote is the consumer's existing scenario benchmark, not an
    # observed payment or an independent validation of the published tariff.
    funding = json.loads((root / "fixtures/activity-funding.json").read_text())
    resource = json.loads((root / "fixtures/workforce.json").read_text())
    quote = IHACPA_NEP26_DEFAULT
    funding["run_id"] = "synthetic-nep26-funding"
    funding["knowledge_cutoff"] = "2026-12-22"
    fq = funding["quotes"][0]
    fq.update(target="acute_activity", unit=quote["unit"], amount=quote["amount"],
              per_quantity=quote["per_quantity"], valid_from=quote["effective_from"],
              valid_to=quote["effective_to"], known_from=quote["known_from"])
    funding["usage"][0].update(target=fq["target"], unit=fq["unit"],
                               quantity="1.25", service_date="2026-08-15")

    def execute(data):
        return subprocess.run([str(binary), "evaluate", "-"],
                              input=json.dumps(data), text=True, capture_output=True,
                              timeout=20, check=False)

    def valued(data):
        run = execute(data)
        if run.returncode:
            raise RuntimeError(run.stderr)
        return json.loads(run.stdout)

    f = valued(funding)
    c = valued(resource)
    assert f["policy"]["basis"] == "funding"
    assert c["policy"]["basis"] == "economic_cost"
    assert rational(f["totals"]["exact"]) == Fraction(18545, 2)
    assert rational(c["totals"]["exact"]) == 30
    assert f["totals"]["rounded"] == "9272.50"
    assert c["totals"]["rounded"] == "30.00"
    mirror = evaluate_nwau_funding_view(
        activities=[{"id": "synthetic-activity", "service_date": "2026-08-15",
                     "classification_code": "SYNTHETIC", "nwau": "1.25"}],
        nep_quote=quote,
        resource_cost_report={"totals": {"basis": c["policy"]["basis"],
            "exact": str(rational(c["totals"]["exact"])), "rounded": c["totals"]["rounded"]}},
    )
    assert mirror["views"]["funding"]["total_funding_rounded_aud"] == f["totals"]["rounded"]
    assert mirror["views"]["resource_cost"]["total_rounded_aud"] == c["totals"]["rounded"]
    assert mirror["combined_total_omitted"] and not mirror["opportunity_cost_combined_with_funding"]
    assert all(mirror[key] is None for key in ("causal_effect", "qaly_gain", "icer"))

    # Separate basis and half-open service-date contracts must still refuse.
    mixed = json.loads(json.dumps(funding))
    mixed["policy"]["basis"] = "economic_cost"
    late = json.loads(json.dumps(funding))
    late["usage"][0]["service_date"] = quote["effective_to"]
    for bad in (mixed, late):
        run = execute(bad)
        assert run.returncode != 0 and not run.stdout.strip()
    return {"scope": "synthetic_supplied_activity_funding_and_resource_cost_views",
            "funding_exact": f["totals"]["exact"], "funding_rounded": f["totals"]["rounded"],
            "resource_exact": c["totals"]["exact"], "resource_rounded": c["totals"]["rounded"],
            "combined_total_omitted": True, "rejected_cases": ["basis_mismatch", "outside_window"],
            "activity_calculator_qualified": False, "actual_payment_verified": False,
            "publication_authorised": False}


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


def verify_native_threshold_consumer(root, binary):
    """Exercise the actual AU consumer, not only a direct CLI reference."""
    from unittest.mock import patch
    from frontier import track11_pr2a_audit as consumer

    binary_sha = digest(binary)
    inputs = {"scenario_id": "stage-b-synthetic-nep26",
              "annual_project_resource_costs_aud": ["500000", "40000", "40000", "40000", "40000"]}
    cases = []
    for timing in ("start_of_year", "end_of_year"):
        expected = consumer.compute_nep26_scenario_thresholds(**inputs, timing=timing)
        with patch.object(subprocess, "run", wraps=subprocess.run) as calls:
            actual = consumer.compute_nep26_scenario_thresholds(
                **inputs, timing=timing, provider_root=root,
                provider_binary_sha256=binary_sha,
            )
        invocations = [call for call in calls.call_args_list
                       if call.args and call.args[0] == [str(binary), "evaluate-discount", "-"]]
        assert len(invocations) == 8, "four cost and four unit-annuity native calculations"
        execution = actual.pop("discount_execution")
        assert execution == {"mode": "native_dapane_cli", "provider_revision": PIN,
                             "provider_binary_sha256": binary_sha}
        assert actual == expected, timing
        assert actual["scientific_status"]["economic"] == "not_estimable"
        assert actual["scientific_status"]["icer"] is None
        assert actual["opportunity_cost_combined_with_funding"] is False
        cases.append({"timing": timing, "native_calls": len(invocations),
                      "discount_rate_scenarios": actual["discount_rate_scenarios"]})
    for options in ({"provider_root": root},
                    {"provider_root": root, "provider_binary_sha256": "0" * 64}):
        try:
            consumer.compute_nep26_scenario_thresholds(**inputs, **options)
        except ValueError:
            pass
        else:
            raise AssertionError("missing or mismatched binary identity accepted")
    return {"scope": "opt_in_native_nep26_scenario_discount_consumer",
            "cases": cases, "missing_and_mismatched_identity_rejected": True,
            "legacy_reference_retained": True, "default_changed": False,
            "consumer_source_sha256": digest(ROOT / "frontier/track11_pr2a_audit.py"),
            "scientific_admission": False, "publication_authorised": False}


def verify_native_valuation_consumers(root, binary):
    """Exercise native interval/funding adapters, retaining legacy output contracts."""
    from copy import deepcopy
    from unittest.mock import patch

    binary_sha = digest(binary)
    options = {"provider_root": root, "provider_binary_sha256": binary_sha}

    def check_execution(out):
        receipt = out.pop("valuation_execution")
        assert receipt["mode"] == "native_dapane_cli"
        assert receipt["provider_revision"] == PIN
        assert receipt["provider_binary_sha256"] == binary_sha
        assert receipt["input_digest"] and receipt["output_digest"]
        return receipt

    def check_refusal(function, *args, **kwargs):
        try:
            function(*args, **kwargs)
        except ValueError:
            return
        raise AssertionError("native valuation accepted invalid or incomplete input")

    data = json.loads((root / "fixtures/intervals/rate-boundary.json").read_text())
    two = deepcopy(data)
    two["intervals"][0]["id"] = "z-original"
    extra = deepcopy(two["intervals"][0])
    extra.update(id="a-second", use_id="second-use", quantity="0.0001")
    two["intervals"].append(extra)
    interval_results = []
    for name, request_data in (("rate-boundary", data), ("ordered-two-intervals", two)):
        expected = evaluate_interval_schedule(request_data)
        with patch.object(subprocess, "run", wraps=subprocess.run) as calls:
            result = evaluate_interval_schedule(request_data, **options)
        receipt = check_execution(result)
        assert result == expected, name
        assert sum(call.args[0] == [str(binary), "evaluate-intervals", "-"]
                   for call in calls.call_args_list if call.args) == 1
        interval_results.append({"case": name, "segments": len(result["segments"]),
                                 "totals": result["totals"], "execution": receipt})
    for quote_index, field, value in ((1, "valid_from", "2026-02-02"),
                                      (0, "valid_to", "2026-02-02")):
        bad = deepcopy(data)
        bad["request"]["quotes"][quote_index][field] = value
        check_refusal(evaluate_interval_schedule, bad, **options)
    check_refusal(evaluate_interval_schedule, data, provider_root=root)
    check_refusal(evaluate_interval_schedule, data, provider_root=root,
                  provider_binary_sha256="0" * 64)

    source = {"id": "synthetic-stage-b-funding", "version": "1",
              "evidence": "synthetic", "access": "public", "validation": "unvalidated"}
    quote = {**IHACPA_NEP26_DEFAULT, "source": source}
    activities = [
        {"id": "activity-a", "service_date": "2026-08-15", "nwau": "1.25", "source": source},
        {"id": "activity-b", "service_date": "2026-09-15", "nwau": "0.50", "source": source},
        {"id": "activity-zero", "service_date": "2026-10-15", "nwau": "0", "source": source},
    ]
    resource = {"totals": {"basis": "economic_cost", "exact": "30", "rounded": "30.00"}}
    inputs = {"activities": activities, "nep_quote": quote, "resource_cost_report": resource}
    expected = evaluate_nwau_funding_view(**inputs)
    with patch.object(subprocess, "run", wraps=subprocess.run) as calls:
        result = evaluate_nwau_funding_view(**inputs, **options, knowledge_cutoff="2026-12-22")
    receipt = check_execution(result)
    assert result == expected
    assert result["views"]["funding"]["total_funding_rounded_aud"] == "12981.50"
    assert result["views"]["resource_cost"]["total_rounded_aud"] == "30.00"
    assert result["combined_total_omitted"] and not result["opportunity_cost_combined_with_funding"]
    assert all(result[key] is None for key in ("causal_effect", "qaly_gain", "icer"))
    assert sum(call.args[0] == [str(binary), "evaluate", "-"]
               for call in calls.call_args_list if call.args) == 1
    check_refusal(evaluate_nwau_funding_view, **inputs, **options)
    check_refusal(evaluate_nwau_funding_view, **inputs, **options, knowledge_cutoff="2026-02-01")
    without_source = deepcopy(inputs)
    without_source["activities"][0].pop("source")
    check_refusal(evaluate_nwau_funding_view, **without_source, **options,
                  knowledge_cutoff="2026-12-22")
    return {"scope": "native_interval_and_supplied_activity_funding_consumption",
            "interval_cases": interval_results,
            "funding_case": {"funding": result["views"]["funding"],
                             "resource_cost": result["views"]["resource_cost"],
                             "execution": receipt},
            "refusal_cases": 7, "legacy_reference_retained": True, "default_changed": False,
            "actual_payment_verified": False, "activity_calculator_qualified": False,
            "scientific_admission": False, "publication_authorised": False}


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
        "scope": "synthetic_discount_interval_and_funding_cli_parity",
        "funding": verify_funding(root, binary),
        "nwau_funding_vs_opportunity_cost": verify_nwau_funding_vs_opportunity_cost(binary),
        "interval": verify_interval(root, binary),
        "stage_b_discount_consumer": verify_native_threshold_consumer(root, binary),
        "stage_b_valuation_consumers": verify_native_valuation_consumers(root, binary),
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
