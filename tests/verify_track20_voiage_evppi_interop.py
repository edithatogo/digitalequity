# SPDX-License-Identifier: Apache-2.0
"""Qualify the pinned cross-fitted estimator, not equivalence to its old mirror.

Only fictional finite distributions and the existing synthetic AU scenario are
used. Provider Python stays isolated from the qualified consumer interpreter.
"""
import argparse
import hashlib
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
import json
import math
import random
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "e69341fa6e38c41a9f7fa4b8ea094c699041c24d"
METHOD = "cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic"
TOL = 1e-10
REFERENCE_REVISION = "eb5adcbeed141debb682376a0ae30cb9cbea5e3c"
REFERENCE_SHA256 = "a1584a8e0121d6da07aa263116dc90c925cbd85de7b690fc6a8f37f41e63bb39"


QUALIFIED_REVISION = "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"
QUALIFIED_SHA256 = "34b6c462c40ba2e8b6f6b8a99c93904d5648873ed1e8e1252f70180c84dc25d6"
STAGE = ROOT / "conductor/verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json"
STAGE_SHA256 = "e56d831eb27b581105ebeabb1d945b30adbf91b6bab366d1272cc50379aea4ee"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision(path):
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def provider(voh=False, dcea=False):
    if sys.version_info[:3] != (3, 15, 2):
        raise ValueError("wrong provider Python")
    from voiage.methods import blocker_bounty_evppi
    import voiage

    assert Path(voiage.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    request = json.load(sys.stdin)
    if voh:
        from voiage.methods.heterogeneity_value import heterogeneity_value_decomposition
        print(json.dumps(heterogeneity_value_decomposition(request).to_contract_dict(), allow_nan=False))
        return
    if dcea:
        from voiage.methods.dcea import dcea_atkinson_kolm
        print(json.dumps({"python": ".".join(map(str, sys.version_info[:3])),
                          "version": version("voiage"),
                          "result": dcea_atkinson_kolm(**request).to_dict()}, allow_nan=False))
        return
    runtime = {"python": ".".join(map(str, sys.version_info[:3])),
               "version": version("voiage"), "numpy": version("numpy"),
               "pyarrow": version("pyarrow")}

    def evaluate(item):
        return {**runtime, "result": blocker_bounty_evppi(**item).to_dict()}

    response = [evaluate(item) for item in request] if isinstance(request, list) else evaluate(request)
    print(json.dumps(response, allow_nan=False))


def invoke(root, request):
    return invoke_batch(root, [request])[0]


def invoke_batch(root, requests):
    proc = subprocess.run(
        [str(root / ".venv/bin/python"), "-I", "-B", str(Path(__file__).resolve()),
         "--provider"],
        input=json.dumps(requests, allow_nan=False), text=True, capture_output=True,
        timeout=180, check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    responses = json.loads(proc.stdout)
    assert isinstance(responses, list) and len(responses) == len(requests)
    return [validate_response(req, resp) for req, resp in zip(requests, responses, strict=True)]


def validate_response(request, response):
    assert response["python"] == "3.15.2"
    assert response["version"] == "3.1.0"
    result = response["result"]
    assert result["value_estimation_method"] == METHOD
    assert result["n_folds"] == request["n_folds"]
    assert result["n_samples"] == len(request["nb_matrix"])
    assert result["strategy_names"] == request["strategy_names"]
    assert math.isfinite(result["evpi_per_decision"])
    assert result["evpi_per_decision"] >= 0
    rows = {row["gate_id"]: row for row in result["blocker_bounty_table"]}
    assert len(rows) == len(request["gate_definitions"])
    assert set(rows) == {g["gate_id"] for g in request["gate_definitions"]}
    for row in rows.values():
        value = row["evppi_per_decision"]
        assert 0 <= value <= result["evpi_per_decision"] + TOL
        assert math.isfinite(value)
        assert math.isclose(row["heuristic_study_value_population"],
                            row["evppi_population"] * row["expected_evppi_capture_fraction"],
                            abs_tol=TOL, rel_tol=1e-12)
        assert "evsi_population" not in row and "evsi_per_decision" not in row
    return response


def finite_case(root, interaction):
    # Five identical copies of each state give every interleaved held-out fold
    # the entire finite support. These are quadrature points, not patient draws.
    states = [state for state in product((-1, 1), repeat=3) for _ in range(5)]
    columns = {name: [float(s[i]) for s in states]
               for i, name in enumerate(("x", "z", "noise"))}
    nb = [[0.0, 3.0*x*z+0.25 if interaction else 4.0*x+z] for x, z, _ in states]
    expected = ({"x": 0.0, "z": 0.0, "noise": 0.0, "joint": 1.375}
                if interaction else {"x": 2.0, "z": 0.5, "noise": 0.0, "joint": 2.0})
    # Exact finite-support oracle: for the additive case mean B=0,
    # E[max(A,B)]=2; conditioning on z gives E[max(0,z)]=0.5.
    # For interaction mean B=.25 and perfect mean=1.625, so EVPPI_joint=1.375.
    gates = [{"gate_id": key, "parameters": ["x", "z"] if key == "joint" else [key],
              "study_cost": 0.25, "expected_evppi_capture_fraction": 0.5}
             for key in expected]
    request = {
        "nb_matrix": nb, "strategy_names": ["A", "B"], "parameter_samples": columns,
        "gate_definitions": gates, "population": 1.0, "time_horizon_years": 1.0,
        "discount_rate": 0.0, "n_folds": 5, "ridge": 1e-6,
    }
    response = invoke(root, request)
    result = response["result"]
    assert math.isclose(result["evpi_per_decision"], expected["joint"], abs_tol=TOL)
    actual = {row["gate_id"]: row["evppi_per_decision"]
              for row in result["blocker_bounty_table"]}
    for name, value in expected.items():
        assert math.isclose(actual[name], value, abs_tol=TOL, rel_tol=0), (name, actual[name], value)
    for row in result["blocker_bounty_table"]:
        assert math.isclose(row["heuristic_enbs"],
                            0.5 * expected[row["gate_id"]] - 0.25, abs_tol=TOL)
    return {"case": "interaction" if interaction else "additive",
            "oracle": expected, "observed": actual,
            "evpi": result["evpi_per_decision"], "n_rows": len(states),
            "input_sha256": hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest(),
            "provider_runtime": {k: v for k, v in response.items() if k != "result"}}


def load_reference(root):
    if revision(root) != REFERENCE_REVISION:
        raise ValueError("wrong historical comparator checkout")
    path = root / "frontier/voiage_decision_analytics.py"
    if digest(path) != REFERENCE_SHA256:
        raise ValueError("historical comparator bytes differ")
    spec = spec_from_file_location("track20_historical_voiage_reference", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def qualified_reference():
    """Read the five-fold comparator only in verification, outside the active consumer."""
    root = Path(os.environ.get("DHE_VOIAGE_REFERENCE", ""))
    if not root.is_absolute() or revision(root) != QUALIFIED_REVISION:
        raise ValueError("wrong five-fold comparator checkout")
    path = root / "frontier/voiage_decision_analytics.py"
    if digest(path) != QUALIFIED_SHA256 or digest(STAGE) != STAGE_SHA256:
        raise ValueError("changed five-fold comparator or Stage A evidence")
    receipt = json.loads(STAGE.read_bytes())
    if receipt["stage_a_complete"] is not True or receipt["provider_pins"]["voiage"] != PIN:
        raise ValueError("unqualified provider pin")
    spec = spec_from_file_location("track20_five_fold_reference", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare_frozen_section(section, reference):
    expected = dict(reference)
    assert expected.pop("voiage_pinned_revision") == "6a785b8facc79b81cd4ba2edfad0624f15703e95"
    actual = dict(section)
    assert actual.pop("voiage_pinned_revision") == PIN
    assert actual == expected, "consumer section differs from the frozen comparator"


def compare_au(root, local):

    scenario = local.build_default_au_scenario(n_samples=200, seed=42)
    args = {"nb_matrix": scenario["nb_2d"], "strategy_names": scenario["strategy_names"],
            "parameter_samples": scenario["parameter_samples"],
            "population": scenario["population"], "time_horizon_years": scenario["time_horizon_years"],
            "discount_rate": scenario["discount_rate"]}
    mirror = local.compute_blocker_bounty(**args, gate_definitions=scenario["gate_definitions"])
    # Capture is a separate illustrative assumption. Do not equate it to
    # the mirror's parameter variance reduction or compare its heuristic EVSI.
    gates = [{"gate_id": g["gate_id"], "parameters": [g["parameter"]],
              "study_cost": g["study_cost_aud"], "expected_evppi_capture_fraction": 0.5}
             for g in scenario["gate_definitions"]]
    request = {**args, "gate_definitions": gates, "n_folds": 5, "ridge": 1e-6}
    native = invoke(root, request)["result"]
    assert math.isclose(native["evpi_population"], mirror["evpi_population_aud"], abs_tol=0.0050001)
    old = {g["gate_id"]: g for g in mirror["blocker_bounty_table"]}
    rows = []
    for row in native["blocker_bounty_table"]:
        before = old[row["gate_id"]]
        rows.append({"gate_id": row["gate_id"], "cross_fitted_evppi_population": row["evppi_population"],
                     "in_sample_evppi_population": before["evppi_population_aud"],
                     "difference": row["evppi_population"] - before["evppi_population_aud"],
                     "cross_fitted_rank": row["bounty_rank"], "in_sample_rank": before["bounty_rank"]})
    return {"case": "existing_au_synthetic_scenario_seed42", "rows": rows,
            "cross_fitted_top_gate": native["top_blocker_gate_id"],
            "in_sample_top_gate": mirror["top_blocker_gate_id"],
            "evpi_population": native["evpi_population"], "capture_fraction_assumption": 0.5,
            "difference_disposition": "method_change_not_numerical_parity",
            "input_sha256": hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()}


def finite_sample_benchmark(root, local):
    """Descriptive predeclared paired benchmark; no new acceptance tolerance."""
    reference_sha = digest(Path(local.__file__))
    if reference_sha != "a1584a8e0121d6da07aa263116dc90c925cbd85de7b690fc6a8f37f41e63bb39":
        raise ValueError("historical in-sample comparator changed; version the comparison")
    cases = {
        "additive": {"x": 2.0, "z": 0.5, "noise": 0.0, "joint": 2.0},
        "interaction": {"x": 0.0, "z": 0.0, "noise": 0.0, "joint": 1.375},
    }
    sample_sizes, seeds, folds = (100, 1000), range(12), (5, 10)
    requests, identities, samples = [], [], {}
    for law_index, (law, truth) in enumerate(cases.items()):
        for n in sample_sizes:
            for seed in seeds:
                rng = random.Random(20261224 + 100000 * law_index + seed)
                states = [tuple(rng.choice((-1, 1)) for _ in range(3)) for _ in range(n)]
                columns = {name: [float(state[i]) for state in states]
                           for i, name in enumerate(("x", "z", "noise"))}
                nb = [[0.0, 4.0*x+z if law == "additive" else 3.0*x*z+0.25]
                      for x, z, _ in states]
                gates = [{"gate_id": key, "parameters": ["x", "z"] if key == "joint" else [key],
                          "study_cost": 0.25, "expected_evppi_capture_fraction": 0.5}
                         for key in truth]
                args = {"nb_matrix": nb, "strategy_names": ["A", "B"],
                        "parameter_samples": columns, "population": 1.0,
                        "time_horizon_years": 1.0, "discount_rate": 0.0}
                baseline = local.compute_blocker_bounty(
                    **args, gate_definitions=[
                        {"gate_id": g["gate_id"], "track_id": "SYNTHETIC",
                         "parameters": g["parameters"], "study_cost_aud": 0.25,
                         "sample_variance_reduction": 0.5} for g in gates
                    ])
                key = (law, n, seed)
                sample_evpi = math.fsum(max(row) for row in nb)/n - max(
                    math.fsum(row[j] for row in nb)/n for j in range(2))
                assert math.isclose(baseline["evpi_per_decision_aud"], sample_evpi, abs_tol=5.1e-7)
                samples[key] = {
                    "sample_evpi": sample_evpi,
                    "in_sample": {g["gate_id"]: g["evppi_per_decision_aud"]
                                  for g in baseline["blocker_bounty_table"]},
                    "sample_sha256": hashlib.sha256(
                        json.dumps(states, separators=(",", ":")).encode()).hexdigest(),
                }
                original = list(range(n))
                shuffled = original.copy()
                random.Random(78101 + seed).shuffle(shuffled)
                for k in folds:
                    for order, ids in (("original", original), ("shuffled", shuffled)):
                        request = {**args, "nb_matrix": [nb[i] for i in ids],
                                   "parameter_samples": {p: [col[i] for i in ids]
                                                         for p, col in columns.items()},
                                   "gate_definitions": gates, "n_folds": k, "ridge": 1e-6}
                        identities.append((key, k, order, hashlib.sha256(
                            json.dumps(request, sort_keys=True, allow_nan=False).encode()).hexdigest()))
                        requests.append(request)

    rows = []
    for identity, response in zip(identities, invoke_batch(root, requests), strict=True):
        (law, n, seed), k, order, input_sha = identity
        result = response["result"]
        sample = samples[(law, n, seed)]
        assert math.isclose(result["evpi_per_decision"], sample["sample_evpi"], abs_tol=TOL)
        actual = {g["gate_id"]: g["evppi_per_decision"] for g in result["blocker_bounty_table"]}
        assert set(actual) == set(cases[law])
        rows.append({"law": law, "n": n, "seed": seed, "folds": k, "order": order,
                     "input_sha256": input_sha, **sample, "cross_fitted": actual,
                     "top_gate": result["top_blocker_gate_id"]})

    summary, paired_order = [], []

    def error_summary(values, target):
        errors = [v-target for v in values]
        return {"count": len(values), "bias": math.fsum(errors)/len(errors),
                "mae": math.fsum(abs(e) for e in errors)/len(errors),
                "rmse": math.sqrt(math.fsum(e*e for e in errors)/len(errors)),
                "zero_estimates": sum(v == 0 for v in values)}

    for law, truth in cases.items():
        for n in sample_sizes:
            for gate, target in truth.items():
                # One baseline per sample, not four copies treated as independent.
                old_values = [samples[(law, n, seed)]["in_sample"][gate] for seed in seeds]
                summary.append({"law": law, "n": n, "gate": gate, "truth": target,
                                "method": "in_sample", **error_summary(old_values, target)})
                for k in folds:
                    for order in ("original", "shuffled"):
                        group = [row for row in rows if
                                 (row["law"], row["n"], row["folds"], row["order"]) == (law, n, k, order)]
                        assert len(group) == len(seeds)
                        summary.append({"law": law, "n": n, "gate": gate, "truth": target,
                                        "method": "cross_fitted", "folds": k, "order": order,
                                        **error_summary([row["cross_fitted"][gate] for row in group], target)})
                    original = {row["seed"]: row for row in rows if
                                (row["law"], row["n"], row["folds"], row["order"]) == (law, n, k, "original")}
                    shuffled = {row["seed"]: row for row in rows if
                                (row["law"], row["n"], row["folds"], row["order"]) == (law, n, k, "shuffled")}
                    deltas = [abs(original[i]["cross_fitted"][gate] -
                                  shuffled[i]["cross_fitted"][gate]) for i in seeds]
                    paired_order.append({"law": law, "n": n, "folds": k, "gate": gate,
                                         "mean_absolute_difference": math.fsum(deltas)/len(deltas),
                                         "max_absolute_difference": max(deltas)})

    ranking = []
    for law, truth in cases.items():
        acceptable = {gate for gate, value in truth.items() if value == max(truth.values())}
        for n in sample_sizes:
            for k in folds:
                subset = [row for row in rows if (row["law"], row["n"], row["folds"]) == (law, n, k)]
                orig = {row["seed"]: row["top_gate"] for row in subset if row["order"] == "original"}
                perm = {row["seed"]: row["top_gate"] for row in subset if row["order"] == "shuffled"}
                ranking.append({"law": law, "n": n, "folds": k,
                                "true_top_gate_set": sorted(acceptable),
                                "correct_top_original": sum(v in acceptable for v in orig.values()),
                                "correct_top_shuffled": sum(v in acceptable for v in perm.values()),
                                "paired_top_changes": sum(orig[i] != perm[i] for i in seeds),
                                "count_per_order": len(seeds)})
    assert len(rows) == 192 and len(samples) == 48
    return {"scope": "bounded_finite_sample_method_characterisation",
            "status": "descriptive_only_no_cutover_approval",
            "comparator_sha256": reference_sha, "truth": cases, "sample_sizes": list(sample_sizes),
            "seed_indices": list(seeds), "fold_counts": list(folds), "cases": rows,
            "summary": summary, "paired_order": paired_order, "ranking": ranking,
            "limitations": ["Finite synthetic laws, not empirical health effects or costs",
                            "Twelve seeds per cell; descriptive errors, not general coverage guarantees",
                            "Nested sample sizes and paired fold/order comparisons are not independent replicates",
                            "Zero estimates may reflect clipping or learned-policy error",
                            "No threshold chosen after results; separate method acceptance required"]}


def verify_voh(root, reference):
    fixture = root / "specs/frontier/heterogeneity-value/v1/fixtures/normative/input.json"
    base = json.loads(fixture.read_text())
    original = {"C0": 8, "Cf": 9, "P0": 9, "Pf": 9.5,
                "static_voh": 1, "dynamic_voh": 0.5,
                "evpi_common": 1, "evpi_stratified": 0.5}
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as current
    results = []
    for direction in ("maximize", "minimize"):
        spec = json.loads(json.dumps(base))
        spec["objective"]["direction"] = direction
        spec["sample_information"] = None
        if direction == "minimize":
            for state in spec["states"]:
                for values in state["subgroup_action_values"].values():
                    for action in values:
                        values[action] = -values[action]
        run = subprocess.run(
            [str(root / ".venv/bin/python"), "-I", "-B", str(Path(__file__).resolve()),
             "--voh-provider"], input=json.dumps(spec), text=True, capture_output=True,
            timeout=90, check=False)
        if run.returncode:
            raise RuntimeError(run.stderr)
        native = json.loads(run.stdout)
        f = native["four_value_decomposition"]
        p = native["perfect_information"]
        observed = {"C0": f["c0"], "Cf": f["cf"], "P0": f["p0"], "Pf": f["pf"],
                    "static_voh": f["static_value"], "dynamic_voh": f["dynamic_value"],
                    "evpi_common": p["population_common_evpi"],
                    "evpi_stratified": p["subgroup_policy_evpi"]}
        args = {"subgroups": spec["subgroups"], "states": spec["states"],
                "direction": direction}
        for out in (reference.compute_value_of_heterogeneity(**args),
                    current.compute_value_of_heterogeneity(**args, specification=spec)):
            for key, expected in original.items():
                target = -expected if direction == "minimize" and key in ("C0", "Cf", "P0", "Pf") else expected
                assert math.isclose(observed[key], target, abs_tol=TOL, rel_tol=0)
                assert math.isclose(out["values"][key], target, abs_tol=TOL, rel_tol=0)
        assert native["method_maturity"] == "experimental"
        assert f["identity_residual"] == 0 and native["sample_information"] is None
        assert native["assurance"]["identity_verified"]
        results.append({"direction": direction, "values": observed,
                        "identity_residual": f["identity_residual"]})
    # Governance belongs to the consumer, not the generic upstream estimator.
    groups = json.loads(json.dumps(base["subgroups"]))
    groups[0]["geography_type"] = "ILOC"
    hold = current.compute_value_of_heterogeneity(
        subgroups=groups, states=base["states"], specification={**base, "sample_information": None})
    assert hold["care_safeguards"]["public_promotion_hold"]
    assert hold["track_11_economic_status"] == "not_estimable"
    return {"scope": "synthetic_finite_four_value_parity",
            "fixture_sha256": digest(fixture), "cases": results,
            "care_hold_preserved": True, "sample_information_qualified": False,
            "method_maturity": "experimental", "scientific_admission": False}


def invoke_method(root, method, payload):
    # Use the received isolated provider environment for both extra capabilities.
    if method == "heterogeneity_value_decomposition":
        flag, request = "--voh-provider", payload["specification"]
    elif method == "dcea_atkinson_kolm":
        flag, request = "--dcea-provider", payload
    else:
        raise ValueError("unsupported parity method")
    proc = subprocess.run(
        [str(root / ".venv/bin/python"), "-I", "-B", str(Path(__file__).resolve()), flag],
        input=json.dumps(request, allow_nan=False), text=True, capture_output=True,
        timeout=90, check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    response = json.loads(proc.stdout)
    if method == "heterogeneity_value_decomposition":
        return {"result": response}
    assert response["python"] == "3.15.2"
    assert response["version"] == "3.1.0"
    return response


def verify_voh_parity(root):
    local = qualified_reference()

    norm_spec = json.loads(
        (root / "specs/frontier/heterogeneity-value/v1/fixtures/normative/input.json").read_text(encoding="utf-8")
    )
    scenario = local.build_default_au_scenario(n_samples=64)
    au_spec = json.loads(json.dumps(norm_spec))
    au_spec["analysis_id"] = "au-default-voh-64"
    au_spec["actions"] = [
        {"action_id": aid, "label": aid}
        for aid in sorted({a for g in scenario["voh_subgroups"] for a in g["eligible_action_ids"]})
    ]
    au_spec["subgroups"] = [
        {
            "subgroup_id": g["subgroup_id"],
            "label": g.get("label", g["subgroup_id"]),
            "weight": g["weight"],
            "eligible_action_ids": g["eligible_action_ids"],
        }
        for g in scenario["voh_subgroups"]
    ]
    au_spec["states"] = scenario["voh_states"]
    state_ids = [s["state_id"] for s in scenario["voh_states"]]
    au_spec["sample_information"] = {
        "research_action_id": "synthetic-uninformative-probe",
        "cost": {"amount": 0.0, "unit": "net-monetary-benefit-per-person", "basis": "population-average acquisition cost"},
        "signals": [
            {"signal_id": "s0", "likelihood_by_state": {sid: 0.5 for sid in state_ids}},
            {"signal_id": "s1", "likelihood_by_state": {sid: 0.5 for sid in state_ids}},
        ],
    }
    cases = []
    for name, spec, subgroups, states, direction in (
        ("normative_finite_fixture", norm_spec, norm_spec["subgroups"], norm_spec["states"], norm_spec["objective"]["direction"]),
        ("au_default_scenario_64", au_spec, scenario["voh_subgroups"], scenario["voh_states"], "maximize"),
    ):
        up = invoke_method(root, "heterogeneity_value_decomposition", {"specification": spec})["result"]
        loc = local.compute_value_of_heterogeneity(subgroups=subgroups, states=states, direction=direction)["values"]
        fvd = up["four_value_decomposition"]
        pi = up["perfect_information"]
        pairs = {
            "C0": (fvd["c0"], loc["C0"]),
            "Cf": (fvd["cf"], loc["Cf"]),
            "P0": (fvd["p0"], loc["P0"]),
            "Pf": (fvd["pf"], loc["Pf"]),
            "static_voh": (fvd["static_value"], loc["static_voh"]),
            "dynamic_voh": (fvd["dynamic_value"], loc["dynamic_voh"]),
            "evpi_common": (pi["population_common_evpi"], loc["evpi_common"]),
            "evpi_stratified": (pi["subgroup_policy_evpi"], loc["evpi_stratified"]),
        }
        max_err = max(abs(u - l) for u, l in pairs.values())
        assert max_err <= 1e-12, (name, pairs)
        cases.append({"case": name, "max_abs_error": max_err, "values": {k: u for k, (u, _) in pairs.items()}})
    return {"status": "passed", "cases": cases}


def verify_dcea_parity(root):
    local = qualified_reference()

    strata = [{"stratum_id": f"S{i}", "population_share": 0.25} for i in range(1, 5)]
    base = [10.0, 12.0, 14.0, 16.0]
    intv = [12.0, 13.5, 15.0, 16.5]
    up = invoke_method(root, "dcea_atkinson_kolm", {
        "baseline_health": base, "intervention_health": intv,
        "group_weights": [0.25, 0.25, 0.25, 0.25],
        "group_labels": ["S1", "S2", "S3", "S4"],
        "atkinson_epsilon": 1.5, "kolm_alpha": 0.1,
    })["result"]
    loc = local.compute_dcea_atkinson_kolm(
        strata=strata, baseline_health=base,
        strategy_outcomes={"policy": intv},
        atkinson_epsilons=[1.5], kolm_alphas=[0.1],
    )
    atk = loc["atkinson_plane"][0]
    kolm = loc["kolm_plane"][0]
    assert round(up["delta_atkinson_edeh"], 6) == atk["delta_edeh"]
    assert round(up["delta_kolm_edeh"], 6) == kolm["delta_edeh"]
    assert up["equity_efficiency_quadrant_atkinson"] == atk["quadrant"]
    assert up["equity_efficiency_quadrant_kolm"] == kolm["quadrant"]
    return {
        "status": "passed",
        "atkinson_epsilon_1_5": {"upstream": up["delta_atkinson_edeh"], "local": atk["delta_edeh"], "quadrant": atk["quadrant"]},
        "kolm_alpha_0_1": {"upstream": up["delta_kolm_edeh"], "local": kolm["delta_edeh"], "quadrant": kolm["quadrant"]},
    }


def verify_current_evppi_parity(root):
    current = qualified_reference()

    scenario = current.build_default_au_scenario(n_samples=200, seed=42)
    args = {"nb_matrix": scenario["nb_2d"], "strategy_names": scenario["strategy_names"],
            "parameter_samples": scenario["parameter_samples"], "population": scenario["population"],
            "time_horizon_years": scenario["time_horizon_years"],
            "discount_rate": scenario["discount_rate"]}
    local = current.compute_blocker_bounty(**args, gate_definitions=scenario["gate_definitions"])
    gates = [{"gate_id": g["gate_id"], "parameters": g.get("parameters") or [g["parameter"]],
              "study_cost": g["study_cost_aud"], "expected_evppi_capture_fraction": 0.5}
             for g in scenario["gate_definitions"]]
    request = {**args, "gate_definitions": gates, "n_folds": 5, "ridge": 1e-6}
    upstream = invoke(root, request)["result"]
    assert round(upstream["evpi_per_decision"], 6) == local["evpi_per_decision_aud"]
    assert round(upstream["evpi_population"], 2) == local["evpi_population_aud"]
    local_rows = {g["gate_id"]: g for g in local["blocker_bounty_table"]}
    assert set(local_rows) == {g["gate_id"] for g in upstream["blocker_bounty_table"]}
    rows = []
    for g in upstream["blocker_bounty_table"]:
        l = local_rows[g["gate_id"]]
        assert round(g["evppi_per_decision"], 6) == l["evppi_per_decision_aud"], g["gate_id"]
        assert round(g["evppi_population"], 2) == l["evppi_population_aud"], g["gate_id"]
        rows.append({"gate_id": g["gate_id"], "upstream_evppi": g["evppi_per_decision"],
                     "local_evppi_6dp": l["evppi_per_decision_aud"],
                     "upstream_population_evppi": g["evppi_population"],
                     "local_population_evppi_2dp": l["evppi_population_aud"]})
    assert local["track_11_economic_status"] == "not_estimable"
    assert local["epistemic_class"] == "modelled_scenario"
    return {"status": "passed", "scope": "versioned_current_cross_fitted_evppi_only",
            "input_sha256": hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest(),
            "local_reference_sha256": QUALIFIED_SHA256,
            "rows": rows, "evpi_population": upstream["evpi_population"],
            "reporting_precision": {"per_decision": 6, "population": 2},
            "heuristic_study_value_equivalence_claimed": False, "formal_evsi_qualified": False}


def verify_dcea_consumer(root):
    """Exercise the real bundle through the locked installed provider."""
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

    calls = []
    def evaluate(request):
        calls.append(request)
        return invoke_method(root, "dcea_atkinson_kolm", request)["result"]

    scenario = local.build_default_au_scenario(n_samples=64, seed=42)
    scenario["atkinson_epsilons"] = [0.0, 0.5, 1.0, 2.0, 5.0]
    scenario["kolm_alphas"] = [0.0, 0.1, 0.5]
    expected = local.run_decision_analytics_bundle(scenario)
    assert not hasattr(local, "_atkinson_edeh") and not hasattr(local, "_kolm_edeh")
    actual = local.run_decision_analytics_bundle(scenario, dcea_evaluator=evaluate)
    assert len(calls) == 25
    execution = actual["dcea_atkinson_kolm"].pop("voiage_execution")
    assert execution["mode"] == "explicit_voiage_evaluator"
    assert len(execution["upstream_classifications"]) == 40
    assert any(row["upstream_quadrant"] == "neutral" and row["local_quadrant"] == "win_win"
               for row in execution["upstream_classifications"])
    actual.pop("bundle_sha256")
    expected.pop("bundle_sha256")
    assert execution == expected["dcea_atkinson_kolm"].pop("voiage_execution")
    assert actual == expected, "batched and individual calls differ"
    compare_frozen_section(actual["dcea_atkinson_kolm"],
                           qualified_reference().run_decision_analytics_bundle(scenario)["dcea_atkinson_kolm"])
    assert actual["track_11_economic_status"] == "not_estimable"
    assert actual["icer"] is None

    def refuse(_request):
        raise ValueError("provider unavailable")

    try:
        local.run_decision_analytics_bundle(scenario, dcea_evaluator=refuse)
    except ValueError as exc:
        assert str(exc) == "provider unavailable"
    else:
        raise AssertionError("explicit provider failure silently fell back")
    return {"scope": "actual_bundle_dcea_consumption_synthetic_only",
            "provider_calls": len(calls), "atkinson_rows": 25, "kolm_rows": 15,
            "current_batched_and_explicit_views_equal": True, "frozen_dcea_values_equal": True,
            "local_edeh_called": False,
            "upstream_classifications": execution["upstream_classifications"],
            "provider_failure_propagated": True,
            "default_changed": True, "scientific_admission": False}


def verify_voh_consumer(root):
    """Compare actual finite VOH consumption, without sample information."""
    from copy import deepcopy
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

    template = json.loads((root / "specs/frontier/heterogeneity-value/v1/fixtures/normative/input.json").read_text())
    template["sample_information"] = None
    calls = []

    def evaluate(spec):
        calls.append(spec)
        return invoke_method(root, "heterogeneity_value_decomposition", {"specification": spec})["result"]

    def without_execution(result):
        execution = result.pop("voiage_execution")
        assert execution["mode"] == "explicit_voiage_evaluator"
        assert execution["method_maturity"] == "experimental"
        assert execution["sample_information_qualified"] is False
        assert len(execution["input_sha256"]) == 64
        return execution

    cases = []
    for direction in ("maximize", "minimize"):
        spec = deepcopy(template)
        spec["objective"]["direction"] = direction
        if direction == "minimize":
            for state in spec["states"]:
                for values in state["subgroup_action_values"].values():
                    for aid in values:
                        values[aid] = -values[aid]
        groups = deepcopy(spec["subgroups"])
        groups[0]["geography_type"] = "ILOC"
        args = {"subgroups": groups, "states": spec["states"], "direction": direction}
        expected = qualified_reference().compute_value_of_heterogeneity(**args)
        actual = local.compute_value_of_heterogeneity(**args, evaluator=evaluate, specification=spec)
        execution = without_execution(actual)
        compare_frozen_section(actual, expected)
        assert actual["care_safeguards"]["public_promotion_hold"]
        assert actual["track_11_economic_status"] == "not_estimable"
        assert actual["values"]["static_voh"] == 1.0
        assert actual["values"]["dynamic_voh"] == 0.5
        cases.append({"direction": direction, "values": actual["values"], "execution": execution})

    # Explicit synthetic metadata, not inherited clinical or research provenance.
    scenario = local.build_default_au_scenario(n_samples=64, seed=42)
    groups, states = scenario["voh_subgroups"], scenario["voh_states"]
    spec = deepcopy(template)
    spec.update(analysis_id="stage-b-au-synthetic-voh",
                subgroups=[{k: g[k] for k in ("subgroup_id", "label", "weight", "eligible_action_ids")} for g in groups],
                states=states,
                actions=[{"action_id": aid, "label": aid}
                         for aid in sorted({a for g in groups for a in g["eligible_action_ids"]})],
                provenance={"subgroup_source": "synthetic AU scenario",
                            "effect_source": "synthetic finite values",
                            "research_model_source": "not applicable: finite VOH only",
                            "software_version": "voiage experimental contract v1"})
    spec["subgroup_specification"] = {
        "specification_id": "synthetic-au-geographic-partition",
        "covariates": ["illustrative geography", "illustrative deprivation"],
        "selection_policy": "fixed synthetic fixture",
        "multiplicity_policy": "single fixed partition",
        "fairness_constraints": "fixture eligibility only",
        "privacy_constraints": "synthetic aggregate finite fixture",
    }
    spec["estimator_assurance"]["model_revision"] = "synthetic-au-finite-voh-v1"
    expected = local.run_decision_analytics_bundle(scenario)
    actual = local.run_decision_analytics_bundle(scenario, voh_evaluator=evaluate, voh_specification=spec)
    execution = without_execution(actual["value_of_heterogeneity"])
    without_execution(expected["value_of_heterogeneity"])
    compare_frozen_section(actual["value_of_heterogeneity"],
                           qualified_reference().run_decision_analytics_bundle(scenario)["value_of_heterogeneity"])
    actual.pop("bundle_sha256")
    expected.pop("bundle_sha256")
    assert actual == expected
    assert actual["track_11_economic_status"] == "not_estimable"
    assert len(calls) == 3

    def refuse(_spec):
        raise ValueError("provider unavailable")

    def must_refuse(**options):
        try:
            local.run_decision_analytics_bundle(scenario, **options)
        except ValueError:
            return
        raise AssertionError("invalid or failed VOH provider request accepted")

    wrong = deepcopy(spec)
    wrong["states"][0]["probability"] = 0.0
    must_refuse(voh_evaluator=evaluate, voh_specification=wrong)
    must_refuse(voh_evaluator=evaluate)
    must_refuse(voh_specification=spec)
    sample = deepcopy(spec)
    sample["sample_information"] = {"not_qualified": True}
    must_refuse(voh_evaluator=evaluate, voh_specification=sample)
    must_refuse(voh_evaluator=refuse, voh_specification=spec)
    assert len(calls) == 3, "incompatible specifications reached the provider"
    return {"scope": "actual_finite_voh_consumer_synthetic_only", "normative_cases": cases,
            "au_bundle_execution": execution, "provider_calls": len(calls),
            "current_default_and_explicit_views_equal": True, "frozen_voh_values_equal": True,
            "care_hold_preserved": True,
            "refusal_cases": 5, "sample_information_qualified": False,
            "default_changed": True, "scientific_admission": False}


def verify_evppi_consumer(root):
    """Use the installed provider in the bundle; do not relabel heuristics as EVSI."""
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

    scenario = local.build_default_au_scenario(n_samples=200, seed=42)
    fractions = {g["gate_id"]: (0.0, 0.25, 0.5, 1.0)[i % 4]
                 for i, g in enumerate(scenario["gate_definitions"])}
    expected = local.run_decision_analytics_bundle(scenario)
    calls = []

    def evaluate(request):
        response = invoke(root, request)["result"]
        calls.append((request, response))
        return response

    assert not hasattr(local, "_cross_fitted_blocker_bounty_predictions")
    actual = local.run_decision_analytics_bundle(
        scenario, evppi_evaluator=evaluate, evppi_capture_fractions=fractions,
    )
    assert len(calls) == 1
    request, upstream = calls[0]
    assert request["n_folds"] == 5 and request["ridge"] == 1e-6
    assert {g["gate_id"]: g["expected_evppi_capture_fraction"]
            for g in request["gate_definitions"]} == fractions
    bounty = actual.pop("blocker_bounty")
    expected.pop("blocker_bounty")
    old = qualified_reference().run_decision_analytics_bundle(scenario)["blocker_bounty"]
    actual.pop("bundle_sha256")
    expected.pop("bundle_sha256")
    assert actual == expected, "unrelated bundle outputs changed"
    assert bounty["track_11_economic_status"] == "not_estimable"
    assert bounty["icer"] is None and bounty["epistemic_class"] == "modelled_scenario"
    assert bounty["evpi_population_aud"] == old["evpi_population_aud"]
    assert bounty["evpi_per_decision_aud"] == old["evpi_per_decision_aud"]
    legacy = {row["gate_id"]: row for row in old["blocker_bounty_table"]}
    native = {row["gate_id"]: row for row in upstream["blocker_bounty_table"]}
    assert [row["gate_id"] for row in bounty["blocker_bounty_table"]] == [
        row["gate_id"] for row in upstream["blocker_bounty_table"]]
    assert bounty["top_blocker_gate_id"] == upstream["top_blocker_gate_id"]
    assert bounty["voiage_execution"]["formal_evsi_qualified"] is False
    from frontier import epistemic_figures as figures
    def render():
        canvas, metadata = figures.render_fig3_blocker_bounty_evppi_waterfall(
            {"blocker_bounty": bounty}, code_sha256=figures.module_code_sha256())
        return metadata, canvas.to_svg(metadata).encode("utf-8"), canvas.to_pdf(metadata)

    metadata, svg, pdf = render()
    assert (metadata, svg, pdf) == render()
    assert metadata["ranked_gate_ids"] == [r["gate_id"] for r in bounty["blocker_bounty_table"]]
    assert metadata["positive_enbs_gate_count"] == 0
    assert metadata["unavailable_enbs_gate_count"] == len(native)
    assert metadata["licence"]["commercial_redistribution_cleared"] is False
    assert metadata["licence"]["effective_licence"] is None
    assert svg.count(b"ENBS n/a") == len(native) and b"redistribution unverified" in svg
    assert pdf.startswith(b"%PDF") and b"redistribution unverified" in pdf
    for row in bounty["blocker_bounty_table"]:
        gid = row["gate_id"]
        assert row["evppi_per_decision_aud"] == legacy[gid]["evppi_per_decision_aud"]
        assert row["evppi_population_aud"] == legacy[gid]["evppi_population_aud"]
        assert row["expected_evppi_capture_fraction"] == fractions[gid]
        assert row["heuristic_study_value_population_aud"] == round(
            native[gid]["heuristic_study_value_population"], 2)
        assert row["heuristic_enbs_aud"] == round(native[gid]["heuristic_enbs"], 2)
        assert all(row[key] is None for key in (
            "sample_variance_reduction", "evsi_per_decision_aud",
            "evsi_population_aud", "enbs_aud", "benefit_cost_ratio", "positive_enbs",
        ))
        assert row["empirical_gate_resolved"] is False

    def must_refuse(**options):
        try:
            local.run_decision_analytics_bundle(scenario, **options)
        except ValueError:
            return
        raise AssertionError("incomplete or invalid provider context accepted")

    def refuse(_request):
        raise ValueError("provider unavailable")

    must_refuse(evppi_evaluator=evaluate)
    must_refuse(evppi_capture_fractions=fractions)
    partial = dict(fractions)
    partial.pop(next(iter(partial)))
    must_refuse(evppi_evaluator=evaluate, evppi_capture_fractions=partial)
    invalid = dict(fractions)
    invalid[next(iter(invalid))] = 1.01
    must_refuse(evppi_evaluator=evaluate, evppi_capture_fractions=invalid)
    must_refuse(evppi_evaluator=refuse, evppi_capture_fractions=fractions)
    # Ordinary result-contract check, with no new provider call.
    wrong = deepcopy(upstream)
    wrong["blocker_bounty_table"].pop()
    must_refuse(evppi_evaluator=lambda _request: wrong, evppi_capture_fractions=fractions)
    with TemporaryDirectory() as tmp:
        must_refuse(evppi_evaluator=evaluate, evppi_capture_fractions=fractions,
                    parquet_dir=Path(tmp))
        assert not list(Path(tmp).iterdir())
    assert len(calls) == 1
    return {"scope": "actual_bundle_evpi_evppi_consumer_synthetic_only",
            "provider_calls": 1, "qualified_gates": len(native),
            "figure": {"code_sha256": metadata["code_sha256"], "input_sha256": metadata["input_sha256"],
                       "svg_sha256": hashlib.sha256(svg).hexdigest(), "pdf_sha256": hashlib.sha256(pdf).hexdigest(),
                       "byte_identical_repeat": True, "commercial_redistribution_cleared": False},
            "legacy_evpi_evppi_parity": True, "unrelated_bundle_unchanged": True,
            "capture_fractions": fractions, "top_gate": bounty["top_blocker_gate_id"],
            "ranking_basis": bounty["voiage_execution"]["ranking_basis"],
            "refusal_cases": 7, "formal_evsi_qualified": False,
            "native_parquet_qualified": False, "default_changed": True,
            "scientific_admission": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider", action="store_true")
    parser.add_argument("--voh-provider", action="store_true")
    parser.add_argument("--dcea-provider", action="store_true")
    parser.add_argument("--reference-root", type=Path)
    parser.add_argument("--provider-root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("hosted qualification only")
    if args.provider or args.voh_provider or args.dcea_provider:
        provider(voh=args.voh_provider, dcea=args.dcea_provider)
        return
    assert sys.version_info[:3] == (3, 15, 1)
    assert args.provider_root is not None and args.output is not None and args.reference_root is not None
    reference = load_reference(args.reference_root.resolve())
    root = args.provider_root.resolve()
    assert revision(root) == PIN
    result = {"scope": "synthetic_cross_fitted_evppi_method_qualification",
              "status": "passed_bounded_oracles", "consumer_python": "3.15.1",
              "provider_revision": PIN, "provider_lock_sha256": digest(root / "uv.lock"),
              "provider_cargo_lock_sha256": digest(root / "rust/Cargo.lock"),
              "consumer_revision": revision(ROOT),
              "consumer_reference_sha256": digest(ROOT / "frontier/voiage_decision_analytics.py"),
              "test_sha256": digest(Path(__file__)),
              "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
              "finite_oracles": [finite_case(root, False), finite_case(root, True)],
              "historical_comparator_revision": REFERENCE_REVISION,
              "historical_comparator_sha256": REFERENCE_SHA256,
              "paired_scenario": compare_au(root, reference),
              "finite_sample_benchmark": finite_sample_benchmark(root, reference),
              "finite_voh": verify_voh(root, reference),
              "voh_parity": verify_voh_parity(root),
              "dcea_parity": verify_dcea_parity(root),
              "stage_b_dcea_consumer": verify_dcea_consumer(root),
              "stage_b_voh_consumer": verify_voh_consumer(root),
              "stage_b_evppi_consumer": verify_evppi_consumer(root),
              "current_evppi_parity": verify_current_evppi_parity(root),
              "stage_a_complete": True, "stage_a_sha256": STAGE_SHA256, "stage_b_started": True,
              "five_fold_comparator_revision": QUALIFIED_REVISION, "five_fold_comparator_sha256": QUALIFIED_SHA256,
              "scientific_admission": False, "publication_authorised": False}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Two finite EVPPI oracles passed; paired AU differences retained; 192 finite-sample cases completed.")


if __name__ == "__main__":
    main()
