# SPDX-License-Identifier: Apache-2.0
"""Offline Dapane and Voiage comparison on the Study 03 finite example."""

from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import study03_thresholds as project

METHOD = "cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic"
RIDGE = 1e-6


def group_actions(gains, axis):
    """Use the opposite fold at each level. Keep the trajectory on ties."""
    decisions = tuple(zip(project.STATES, gains, strict=True))
    choices = []
    for i, (state, _) in enumerate(decisions):
        training = [gain for s, gain in decisions[1 - i % 2::2] if state[axis] == s[axis]]
        if not training:
            raise ValueError("empty training group")
        choices.append(sum(training) > 0)
    return choices


def holdout(gains):
    """Separate unbounded, out-of-fold group-mean oracle for the balanced grid."""
    result = {}
    for axis, name in enumerate(project.AXES):
        actions = group_actions(gains, axis)
        value = sum(gain for gain, build in zip(gains, actions, strict=True) if build)
        result[name] = Fraction(value - max(0, sum(gains)), len(gains))
    return result


def check_fields(actual, expected):
    if not isinstance(actual, dict) or actual.keys() != expected.keys():
        raise ValueError("wrong provider fields")
    for k, target in expected.items():
        item = actual[k]
        if type(target) in (float, int):
            if type(item) not in (int, float) or not math.isfinite(item) or item != target:
                raise ValueError(f"unexpected number in {k}")
        elif type(item) is not type(target) or item != target:
            raise ValueError(f"unexpected provider field {k}")


def compare(response, target):
    if not isinstance(response, dict):
        raise ValueError("expected a provider record")
    report = response.copy()
    rows = report.pop("blocker_bounty_table", None)
    strategies = report.pop("expected_net_benefit_by_strategy", None)
    order = sorted(target["evppi"], key=lambda key: (-target["evppi"][key], key))
    check_fields(report, {
        "analysis_type": "blocker_bounty_voi", "value_estimation_method": METHOD,
        "n_folds": 2, "n_samples": 32, "strategy_names": ["trajectory", "build"],
        "current_optimal_strategy": target["action"], "evpi_per_decision": target["evpi"],
        "evpi_population": target["evpi"], "population": 1, "discount_rate": 0,
        "time_horizon_years": 1, "annuity_factor": 1, "top_blocker_gate_id": order[0],
    })
    check_fields(strategies, {"trajectory": 0, "build": target["net_benefit"]})
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("wrong decision dimensions")
    for rank, (key, row) in enumerate(zip(order, rows, strict=True), 1):
        amount = target["evppi"][key]
        check_fields(row, {"gate_id": key, "bounty_rank": rank, "parameters": [key],
                           "evppi_per_decision": amount, "evppi_population": amount,
                           "expected_evppi_capture_fraction": 0, "study_cost": 0,
                           "heuristic_benefit_cost_ratio": None, "heuristic_enbs": 0,
                           "heuristic_study_value_population": 0, "positive_heuristic_enbs": False,
                           "metadata": {}})


def ledger(price):
    """A capital asset and one incremental maintenance line, each charged once."""
    source = dict(id="study03-example", version="1", evidence="synthetic",
                  access="public", validation="unvalidated")
    request = {
        "run_id": f"study03-{price}", "knowledge_cutoff": "2026-12-22",
        "policy": {"id": "study03-resources", "version": "1.0.0", "currency": "AUD",
                   "price_year": 2026, "perspective": "health_focused_full_project",
                   "basis": "economic_cost", "rounding": {"mode": "half_even", "scale": 2}},
        "quotes": [], "usage": [], "allocations": [],
    }
    for target, unit, qty, rate, day in (
        ("build", "site", 1, price, "2026-01-01"),
        ("technician", "hour", project.HOURS, project.HOURLY_RATE, "2026-07-01"),
    ):
        common = dict(target=target, unit=unit, source=source, kind="resource_use")
        quote = f"{target}-rate"
        request["quotes"].append(dict(**common, id=quote, amount=str(rate), per_quantity="1",
                                      currency="AUD", price_year=2026, basis="economic_cost",
                                      valid_from="2026-01-01", valid_to="2027-01-01",
                                      known_from="2026-01-01", components=[target]))
        request["usage"].append(dict(**common, id=target, use_id=target, service_date=day,
                                     quantity=str(qty), quote_id=quote, attribution_object_id="project"))
    return request


def exercise():
    from frontier import dapane_adapter as dapane
    from frontier import voiage_provider as voiage

    root = Path(os.environ["DHE_VOIAGE_ROOT"])
    if not root.is_absolute():
        raise ValueError("absolute Voiage checkout required")
    evaluate = voiage.evaluator(root)
    costs = {}
    ledgers = []
    for price in project.PRICES:
        reply = dapane.evaluate_conserving_ledger(ledger(price))
        record = project.costs(price)
        amount = dapane.parse_exact_fraction(reply["totals"]["exact"])
        if (reply["execution_mode"] != "native_dapane_verified"
                or not reply["conservation"]["conserved"] or amount != record["resource_cost"]
                or record["commonwealth"] + record["state"] + record["operator"] != amount):
            raise ValueError("resource cost or payer cash differs")
        costs[price] = int(amount)
        ledgers.append(dict(price=price, **record, **reply["valuation_execution"]))

    columns = {name: [float(s[i]) for s in project.STATES] for i, name in enumerate(project.AXES)}
    cases = []
    for value, recovery in project.CASES:
        gains = tuple(u * e * value + price * recovery // 100 - costs[price]
                      for u, e, price in project.STATES)
        reference = project.evaluate(value, recovery)
        if gains != project.increments(value, recovery) or holdout(gains) != reference["evppi"]:
            raise ValueError("Dapane gains or held-out values differ from exact support")
        request = {
            "strategy_names": ["trajectory", "build"], "nb_matrix": [[0., float(g)] for g in gains],
            "parameter_samples": columns, "population": 1., "time_horizon_years": 1.,
            "discount_rate": 0., "n_folds": 2, "ridge": RIDGE,
            "gate_definitions": [dict(gate_id=k, parameters=[k], study_cost=0.,
                                      expected_evppi_capture_fraction=0.) for k in project.AXES],
        }
        result = evaluate("evppi", request)
        compare(result, reference)
        cases.append(dict(reference, request_sha256=voiage.digest(request), result_sha256=voiage.digest(result)))
    return dict(status="passed_synthetic_study03", voiage=voiage.RUNTIME, ledgers=ledgers, cases=cases,
                units="constant_2026_AUD_per_project", horizon_years=1, unique_joint_states=len(project.STATES),
                paired_draws_sha256=voiage.digest(project.STATES), folds=2, scientific_admission=False,
                evidence_based_sampling_design=False, publication_authorised=False)


def main():
    if (sys.argv[1:] != ["--offline"] or sys.version_info[:3] != (3, 15, 1)
            or not sys.flags.isolated or not sys.dont_write_bytecode):
        raise SystemExit("use Python 3.15.1 -I -B with --offline")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    digests = {}
    for path in (Path(__file__).resolve(), Path(project.__file__).resolve(),
                 ROOT / "frontier/dapane_adapter.py", ROOT / "frontier/voiage_provider.py",
                 ROOT / "frontier/voiage-exchange.schema.json",
                 ROOT / "frontier/provider_ipc.py", ROOT / "frontier/dapane_exchange.py",
                 ROOT / "frontier/dapane-exchange.schema.json",
                 ROOT / "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-03.md"):
        key = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if data != subprocess.check_output(["git", "show", revision + ":" + key], cwd=ROOT):
            raise ValueError("changed study source")
        digests[key] = hashlib.sha256(data).hexdigest()
    report = exercise()
    print(json.dumps(dict(report, consumer_revision=revision, source_sha256=digests),
                     indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
