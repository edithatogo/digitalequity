# SPDX-License-Identifier: Apache-2.0
"""Check the complete, invented Australian bundle against the existing reference."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import voiage_decision_analytics as au, voiage_provider as native

STAGE = ROOT / "conductor/verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json"


DIRECT = r"""
import json, sys
from voiage.methods import blocker_bounty_evppi
from voiage.methods.dcea import dcea_atkinson_kolm
from voiage.methods.heterogeneity_value import heterogeneity_value_decomposition

gates, groups, *grid = json.load(sys.stdin)
results = [blocker_bounty_evppi(**gates).to_dict(),
           heterogeneity_value_decomposition(groups).to_contract_dict()]
results.extend(dcea_atkinson_kolm(**cell).to_dict() for cell in grid)
print(json.dumps(results, allow_nan=False, sort_keys=True))
"""


def direct_exchanges(root):
    """Recreate the default grid and call the three installed APIs outside the CLI adapter."""
    scenario = au.build_default_au_scenario()
    gates = [dict(gate_id=g["gate_id"], parameters=[g["parameter"]], study_cost=g["study_cost_aud"],
                  expected_evppi_capture_fraction=0.25) for g in scenario["gate_definitions"]]
    bounty = dict(nb_matrix=scenario["nb_2d"], strategy_names=scenario["strategy_names"],
                  parameter_samples=scenario["parameter_samples"], gate_definitions=gates,
                  population=286008.0, time_horizon_years=10.0, discount_rate=0.05,
                  n_folds=5, ridge=1e-6)
    groups = au._synthetic_voh_specification(scenario)
    grid = [
        dict(baseline_health=scenario["dcea_baseline_health"], intervention_health=outcomes,
             group_weights=[s["population_share"] for s in scenario["dcea_strata"]],
             group_labels=[s["stratum_id"] for s in scenario["dcea_strata"]],
             atkinson_epsilon=epsilon, kolm_alpha=alpha)
        for outcomes in scenario["dcea_strategy_outcomes"].values()
        for epsilon, alpha in ((0.0, 0.0), (0.5, 0.05), (1.0, 0.1), (2.0, 0.25), (5.0, 0.5))
    ]
    requests = [bounty, groups, *grid]
    answers = au._strict_json_loads(subprocess.check_output(
        [str(root / ".venv/bin/python"), "-I", "-B", "-c", DIRECT], cwd=root,
        input=native.encode(requests), timeout=90))
    calls = [dict(method=method, input_sha256=native.digest(request), result_sha256=native.digest(result))
             for method, request, result in zip(["evppi", "voh"] + ["dcea"] * 25, requests, answers, strict=True)]
    upstream = {}
    for name, offset in zip(scenario["dcea_strategy_outcomes"], range(0, 25, 5), strict=True):
        for index in range(offset, offset + 5):
            for family, field in (("atkinson", "atkinson_epsilon"), ("kolm", "kolm_alpha")):
                key = name, family, grid[index][field]
                upstream[key] = answers[index + 2]["equity_efficiency_quadrant_" + family]
    return calls, upstream


def compare_labels(planes, labels, upstream):
    """Bind the source labels and the separate Australian classifications by grid cell."""
    local = {(r["strategy"], family, r["aversion_parameter"]): r["quadrant"]
             for family in ("atkinson", "kolm") for r in planes[family + "_plane"]}
    au.require(local.keys() == upstream.keys() and len(local) == len(labels) == 50, "incomplete DCEA grid")
    remaining = dict(upstream)
    zero = 0
    for row in labels:
        key = row["strategy"], row["family"], row["aversion_parameter"]
        au.require(type(key[2]) is float and key in remaining and set(row) == {"strategy", "family", "aversion_parameter",
                                                    "upstream_quadrant", "local_quadrant"}
                   and row["upstream_quadrant"] == remaining.pop(key)
                   and row["local_quadrant"] == local[key], "unmatched DCEA classification")
        if key[2] == 0:
            au.require((upstream[key], local[key]) == ("neutral", "win_win"), "changed zero-aversion convention")
            zero += 1
    au.require(zero == 10, "missing zero-aversion comparison")
    return zero


def validate_response(raw, reference, direct):
    """Verify the default fixture even if an internally inconsistent response is rehashed."""
    report = au._strict_json_loads(raw)
    checksum = report.pop("bundle_sha256")
    au.require(native.digest(report) == checksum, "bundle digest mismatch")
    calls, upstream = direct
    audit = report["voiage_execution"]
    exchanges = audit["exchanges"]
    expected_audit = dict(runtime=native.RUNTIME, methods=["evppi", "voh", "dcea"], exchanges=calls,
                          evppi_capture_fraction=0.25, scope="synthetic_default_au_only",
                          formal_evsi_qualified=False, native_parquet_qualified=False)
    au.require(native.encode(audit) == native.encode(expected_audit)
               and len({r["input_sha256"] for r in exchanges}) == 27, "CLI exchanges differ from direct calls")
    sections = ("value_of_heterogeneity", "dcea_atkinson_kolm", "value_of_perspective", "blocker_bounty")
    header = {k: v for k, v in report.items() if k not in sections and k != "voiage_execution"}
    control = {k: v for k, v in reference.items() if k not in sections and k != "bundle_sha256"}
    control.update(voiage_pinned_revision=native.PIN, scientific_admission=False, publication_authorised=False)
    au.require(native.encode(header) == native.encode(control) and header["parquet_outputs"] == [],
               "provider identity, scenario or hold mismatch")
    for name in (None, *sections):
        view = report if name is None else report[name]
        au.require(view["track_11_causal_status"] == view["track_11_economic_status"] == "not_estimable"
                   and view["icer"] is view["qaly_gain"] is view["causal_effect"] is None
                   and view["empirical_design_accepted"] is view["economic_model_accepted"] is False
                   and view["care_governance_receipt_required_for_first_nations_promotion"] is True
                   and view["epistemic_class"] == "modelled_scenario", "empirical hold missing")
    mode = "explicit_voiage_evaluator"
    traces = {
        "blocker_bounty": dict(mode=mode, input_sha256=calls[0]["input_sha256"],
                               formal_evsi_qualified=False, native_parquet_qualified=False,
                               ranking_basis="provider_raw_evppi_then_heuristic_enbs"),
        "value_of_heterogeneity": dict(mode=mode, input_sha256=calls[1]["input_sha256"],
                                       analysis_id="stage-b-au-synthetic-voh", method_maturity="experimental",
                                       sample_information_qualified=False),
        "dcea_atkinson_kolm": dict(mode=mode),
    }
    for section in sections:
        observed, expected = dict(report[section]), dict(reference[section])
        if section == "value_of_perspective":
            au.require(observed.pop("provider") == "local_reference", "payer comparison source")
            expected.pop("provider")
            au.require(observed.pop("reference_revision") == expected.pop("voiage_pinned_revision"),
                       "payer reference mismatch")
        else:
            au.require(observed.pop("voiage_pinned_revision") == native.PIN, "wrong executed revision")
            expected.pop("voiage_pinned_revision")
            trace = dict(observed.pop("voiage_execution"))
            if section == "dcea_atkinson_kolm":
                compare_labels(expected, trace.pop("upstream_classifications"), upstream)
            au.require(native.encode(trace) == native.encode(traces[section]), "wrong execution trace " + section)
        if section != "blocker_bounty":
            au.require(native.encode(observed) == native.encode(expected), "changed " + section)
            continue
        rows, controls = observed.pop("blocker_bounty_table"), expected.pop("blocker_bounty_table")
        expected.update(n_folds=5, value_estimation_method="cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic")
        au.require(native.encode(observed) == native.encode(expected), "gate context")
        au.require(len(rows) == 8 and observed["n_samples"] == 256, "wrong default case")
        for row, old in zip(rows, controls, strict=True):
            fixed = dict(old, expected_evppi_capture_fraction=0.25, evsi_population_aud=None,
                         evsi_per_decision_aud=None, enbs_aud=None, benefit_cost_ratio=None,
                         positive_enbs=None, sample_variance_reduction=None)
            heuristic_keys = {"heuristic_study_value_population_aud", "heuristic_enbs_aud",
                              "heuristic_benefit_cost_ratio", "positive_heuristic_enbs"}
            details = {k: v for k, v in row.items() if k not in heuristic_keys}
            au.require(native.encode(details) == native.encode(fixed) and row["empirical_gate_resolved"] is False
                       and all(type(row.get(k)) is float for k in heuristic_keys - {"positive_heuristic_enbs"}),
                       "gate or empirical hold mismatch")
            heuristic = 0.25 * old["evppi_population_aud"]
            au.require(abs(row["heuristic_study_value_population_aud"] - heuristic) <= 0.01
                       and abs(row["heuristic_enbs_aud"] - (heuristic - old["study_cost_aud"])) <= 0.01
                       and abs(row["heuristic_benefit_cost_ratio"] - heuristic / old["study_cost_aud"]) <= 0.0001
                       and row["positive_heuristic_enbs"] is (heuristic > old["study_cost_aud"]),
                       "capture heuristic discrepancy")
    return checksum, exchanges


def check_resealed_changes(raw, reference, direct):
    """Exercise semantic checks even when a changed report has a fresh digest."""
    labels = "dcea_atkinson_kolm.voiage_execution.upstream_classifications"
    changes = (
        ("economic_model_accepted", True), ("empirical_design_accepted", True),
        ("track_11_economic_status", "estimable"), ("care_governance_receipt_required_for_first_nations_promotion", False),
        ("causal_effect", 0.5), ("qaly_gain", 1.5), ("epistemic_class", "observed"),
        ("blocker_bounty.voiage_execution.formal_evsi_qualified", True),
        ("blocker_bounty.voiage_execution.input_sha256", "0" * 64),
        ("value_of_heterogeneity.voiage_execution.input_sha256", "0" * 64),
        ("value_of_heterogeneity.voiage_execution.sample_information_qualified", True),
        ("blocker_bounty.blocker_bounty_table.0.epistemic_class", "observed"),
        (labels, []), (labels + ".0.local_quadrant", "neutral"), (labels + ".0.upstream_quadrant", "win_win"),
    )
    for path, value in changes:
        data = au._strict_json_loads(raw)
        del data["bundle_sha256"]
        *keys, name = path.split(".")
        target = data
        for key in keys:
            target = target[int(key)] if isinstance(target, list) else target[key]
        au.require(target[name] != value, "ineffective refusal case " + path)
        target[name] = value
        data["bundle_sha256"] = native.digest(data)
        try:
            validate_response(native.encode(data), reference, direct)
        except ValueError:
            continue
        raise ValueError("accepted changed report " + path)
    return len(changes)


def verify(root):
    au.require(sys.version_info[:3] == (3, 15, 1), "use the qualified consumer interpreter")
    acceptance = au._strict_json_loads(STAGE.read_bytes())
    au.require(acceptance["stage_a_complete"] is True
               and acceptance["provider_pins"]["voiage"] == native.PIN == "e69341fa6e38c41a9f7fa4b8ea094c699041c24d",
               "unverified Voiage pin")
    command = [sys.executable, "-I", "-B", str(Path(au.__file__)), "--offline", "--default-au-scenario",
               "--voiage-root", str(root), "--evppi-capture-fraction", "0.25"]
    first, second = [subprocess.check_output(command, timeout=240) for _ in range(2)]
    au.require(first == second, "non-repeatable CLI response")
    reference = au.run_decision_analytics_bundle(au.build_default_au_scenario())
    direct = direct_exchanges(root)
    checksum, exchanges = validate_response(first, reference, direct)
    rejected = check_resealed_changes(first, reference, direct)
    return dict(resealed_changes_rejected=rejected, dcea_classifications=50, zero_aversion_pairs=10,
                status="passed_synthetic_cli_only", runtime=dict(native.RUNTIME), consumer_python="3.15.1",
                provider_revision=native.PIN, bundle_sha256=checksum,
                response_sha256=hashlib.sha256(first).hexdigest(), exchanges_sha256=native.digest(exchanges),
                runs=2, direct_exchanges_checked=27, evppi_gates=8, finite_voh=True, paired_dcea_calls=25, payer_comparison="local_reference",
                formal_evsi_qualified=False, scientific_admission=False, publication_authorised=False,
                source_sha256={str(path.relative_to(ROOT)): native.file_digest(path)
                               for path in (Path(au.__file__), Path(native.__file__), Path(__file__).resolve(), STAGE)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--provider-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.provider_root.resolve(strict=True)), indent=2, sort_keys=True, allow_nan=False))
