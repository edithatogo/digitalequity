# SPDX-License-Identifier: Apache-2.0
"""Check the complete, invented Australian bundle against the existing reference."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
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
    return [dict(method=method, input_sha256=native.digest(request), result_sha256=native.digest(result))
            for method, request, result in zip(["evppi", "voh"] + ["dcea"] * 25, requests, answers, strict=True)]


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
    report = au._strict_json_loads(first)
    checksum = report.pop("bundle_sha256")
    au.require(native.digest(report) == checksum, "bundle digest mismatch")
    reference = au.run_decision_analytics_bundle(au.build_default_au_scenario())
    audit = report["voiage_execution"]
    exchanges = audit["exchanges"]
    au.require(audit["runtime"] == native.RUNTIME and audit["methods"] == ["evppi", "voh", "dcea"]
               and audit["evppi_capture_fraction"] == 0.25 and audit["scope"] == "synthetic_default_au_only"
               and audit["formal_evsi_qualified"] is audit["native_parquet_qualified"] is False
               and [r["method"] for r in exchanges] == ["evppi", "voh"] + ["dcea"] * 25,
               "method inventory mismatch")
    for key in ("input_sha256", "result_sha256"):
        au.require(all(re.fullmatch("[0-9a-f]{64}", r[key]) for r in exchanges), "invalid exchange digest")
    au.require(len({r["input_sha256"] for r in exchanges}) == 27, "repeated input")
    au.require(exchanges == direct_exchanges(root), "CLI exchanges differ from direct calls")
    au.require(report["voiage_pinned_revision"] == native.PIN and report["parquet_outputs"] == []
               and report["scientific_admission"] is report["publication_authorised"] is False,
               "provider identity or hold mismatch")
    for section in ("value_of_heterogeneity", "dcea_atkinson_kolm", "value_of_perspective", "blocker_bounty"):
        observed, expected = dict(report[section]), dict(reference[section])
        au.require(observed["track_11_causal_status"] == observed["track_11_economic_status"] == "not_estimable"
                   and observed["icer"] is observed["qaly_gain"] is observed["causal_effect"] is None
                   and observed["epistemic_class"] == "modelled_scenario", "empirical hold missing")
        if section == "value_of_perspective":
            au.require(observed.pop("provider") == "local_reference", "payer comparison source")
            expected.pop("provider")
            au.require(observed.pop("reference_revision") == expected.pop("voiage_pinned_revision"),
                       "payer reference mismatch")
        else:
            au.require(observed.pop("voiage_pinned_revision") == native.PIN, "wrong executed revision")
            expected.pop("voiage_pinned_revision")
            trace = observed.pop("voiage_execution")
            au.require(trace["mode"] == "explicit_voiage_evaluator", "local fallback")
        if section != "blocker_bounty":
            au.require(observed == expected, "changed " + section)
            continue
        for key in ("evpi_per_decision_aud", "evpi_population_aud", "strategy_names", "n_samples",
                    "current_optimal_strategy", "expected_net_benefit_by_strategy", "top_blocker_gate_id"):
            au.require(observed[key] == expected[key], "gate context " + key)
        rows = observed["blocker_bounty_table"]
        au.require(len(rows) == 8 and observed["n_samples"] == 256, "wrong default case")
        for row, old in zip(rows, expected["blocker_bounty_table"], strict=True):
            for field in ("gate_id", "bounty_rank", "evppi_per_decision_aud", "evppi_population_aud",
                          "study_cost_aud", "parameters"):
                au.require(row[field] == old[field], "gate discrepancy " + field)
            au.require(row["expected_evppi_capture_fraction"] == 0.25
                       and row["evsi_population_aud"] is row["evsi_per_decision_aud"] is row["enbs_aud"] is None
                       and row["benefit_cost_ratio"] is row["positive_enbs"] is row["sample_variance_reduction"] is None
                       and row["empirical_gate_resolved"] is False, "heuristic presented as formal value")
            heuristic = 0.25 * old["evppi_population_aud"]
            au.require(abs(row["heuristic_study_value_population_aud"] - heuristic) <= 0.01
                       and abs(row["heuristic_enbs_aud"] - (heuristic - old["study_cost_aud"])) <= 0.01
                       and abs(row["heuristic_benefit_cost_ratio"] - heuristic / old["study_cost_aud"]) <= 0.0001
                       and row["positive_heuristic_enbs"] is (heuristic > old["study_cost_aud"]),
                       "capture heuristic discrepancy")
    return dict(status="passed_synthetic_cli_only", runtime=audit["runtime"], consumer_python="3.15.1",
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
