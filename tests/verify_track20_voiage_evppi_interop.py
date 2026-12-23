# SPDX-License-Identifier: Apache-2.0
"""Qualify the pinned cross-fitted estimator, not equivalence to its old mirror.

Only fictional finite distributions and the existing synthetic AU scenario are
used. Provider Python stays isolated from the qualified consumer interpreter.
"""
import argparse
import hashlib
from importlib.metadata import version
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "e69341fa6e38c41a9f7fa4b8ea094c699041c24d"
METHOD = "cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic"
TOL = 1e-10


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision(path):
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def provider():
    if sys.version_info[:3] != (3, 15, 2):
        raise ValueError("wrong provider Python")
    import voiage

    assert Path(voiage.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    request = json.load(sys.stdin)
    method = request.pop("_method", "blocker_bounty_evppi")
    if method == "blocker_bounty_evppi":
        from voiage.methods import blocker_bounty_evppi
        result = blocker_bounty_evppi(**request).to_dict()
    elif method == "heterogeneity_value_decomposition":
        from voiage.methods.heterogeneity_value import heterogeneity_value_decomposition
        result = heterogeneity_value_decomposition(request["specification"]).to_contract_dict()
    elif method == "dcea_atkinson_kolm":
        from voiage.methods.dcea import dcea_atkinson_kolm
        result = dcea_atkinson_kolm(**request).to_dict()
    else:
        raise ValueError(f"unsupported provider method: {method}")
    print(json.dumps({
        "python": ".".join(map(str, sys.version_info[:3])),
        "version": version("voiage"),
        "numpy": version("numpy"),
        "pyarrow": version("pyarrow"),
        "result": result,
    }, allow_nan=False))


def invoke_method(root, method, payload):
    proc = subprocess.run(
        [str(root / ".venv/bin/python"), "-I", "-B", str(Path(__file__).resolve()),
         "--provider"],
        input=json.dumps({**payload, "_method": method}, allow_nan=False),
        text=True, capture_output=True, timeout=90, check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    response = json.loads(proc.stdout)
    assert response["python"] == "3.15.2"
    assert response["version"] == "3.1.0"
    return response


def invoke(root, request):
    proc = subprocess.run(
        [str(root / ".venv/bin/python"), "-I", "-B", str(Path(__file__).resolve()),
         "--provider"],
        input=json.dumps(request, allow_nan=False), text=True, capture_output=True,
        timeout=90, check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    response = json.loads(proc.stdout)
    assert response["python"] == "3.15.2"
    assert response["version"] == "3.1.0"
    result = response["result"]
    assert result["value_estimation_method"] == METHOD and result["n_folds"] == 5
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


def compare_au(root):
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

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


def verify_voh_parity(root):
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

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
    sys.path.insert(0, str(ROOT))
    from frontier import voiage_decision_analytics as local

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


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider", action="store_true")
    parser.add_argument("--provider-root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("hosted qualification only")
    if args.provider:
        provider()
        return
    assert sys.version_info[:3] == (3, 15, 1)
    assert args.provider_root is not None and args.output is not None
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
              "paired_scenario": compare_au(root),
              "voh_parity": verify_voh_parity(root),
              "dcea_parity": verify_dcea_parity(root),
              "stage_a_complete": False, "stage_b_started": False,
              "scientific_admission": False, "publication_authorised": False}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Two finite EVPPI oracles passed; paired synthetic AU method differences retained.")


if __name__ == "__main__":
    main()
