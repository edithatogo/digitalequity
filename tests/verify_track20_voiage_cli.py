# SPDX-License-Identifier: Apache-2.0
"""Check the complete, invented Australian bundle against the existing reference."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import voiage_decision_analytics as au, voiage_provider as native

sys.path.insert(0, str(ROOT / "tests"))
import verify_track20_voiage_evppi_interop as checks

STAGE = checks.STAGE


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


def check_transport(root, requests, answers):
    """Check the real worker against independent installed calls, including a batched grid."""
    traces = {}
    validator = native.manifest_validator()
    for method, query, expected in (
        ("evppi", requests[0], answers[0]), ("voh", requests[1], answers[1]),
        ("dcea", requests[2], answers[2]), ("dcea_grid", {"grid": requests[2:]}, answers[2:]),
    ):
        command = [str(root / ".venv/bin/python"), "-I", "-B", str(Path(native.__file__).resolve()),
                   "--offline", method]
        message = native.packet(method, query, validator=validator)
        response = subprocess.check_output(command, input=message, cwd=root, timeout=90)
        reply = native.unpack(method, response, native.digest(query), validator=validator)
        actual = native.checked_reply(method, query, reply)
        if method == "dcea_grid":
            actual = native.verified_grid(query["grid"], actual)
        au.require(native.encode(expected) == native.encode(actual), "changed Voiage IPC result")
        traces[method] = [hashlib.sha256(raw).hexdigest() for raw in (message, response)]
        if method == "dcea":
            refused = subprocess.run(command, input=native.encode(query), cwd=root, capture_output=True, timeout=90)
            au.require(refused.returncode != 0 and not refused.stdout and b"ValueError" in refused.stderr,
                       "worker must reject a plain JSON request")
    return traces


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
        for family, field in (("atkinson", "atkinson_epsilon"), ("kolm", "kolm_alpha")):
            for index in range(offset, offset + 5):
                key = name, family, grid[index][field]
                upstream[key] = answers[index + 2]["equity_efficiency_quadrant_" + family]
    return (calls, upstream, answers[0]["blocker_bounty_table"]), check_transport(root, requests, answers)


def validate_response(raw, reference, direct):
    """Match a rehashed response to the reference and 27 independent direct calls."""
    report = au._strict_json_loads(raw)
    checksum = report.pop("bundle_sha256")
    au.require(native.digest(report) == checksum, "bundle digest mismatch")
    calls, upstream, direct_gates = direct
    au.require(len(calls) == len({r["input_sha256"] for r in calls}) == 27, "incomplete exchanges")
    control = deepcopy(reference)
    del control["bundle_sha256"]
    control.update(voiage_pinned_revision=native.PIN, scientific_admission=False, publication_authorised=False)
    control["voiage_execution"] = dict(runtime=native.RUNTIME, methods=["evppi", "voh", "dcea"], exchanges=calls,
                                       evppi_capture_fraction=0.25, scope="synthetic_default_au_only",
                                       formal_evsi_qualified=False, native_parquet_qualified=False)
    payer = control["value_of_perspective"]
    payer.update(provider="local_reference", reference_revision=payer.pop("voiage_pinned_revision"))
    mode = "explicit_voiage_evaluator"
    gates = control["blocker_bounty"]
    gates.update(voiage_pinned_revision=native.PIN, n_folds=5,
                 value_estimation_method="cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic",
                 voiage_execution=dict(mode=mode, input_sha256=calls[0]["input_sha256"],
                                       formal_evsi_qualified=False, native_parquet_qualified=False,
                                       ranking_basis="provider_raw_evppi_then_heuristic_enbs"))
    au.require(gates["n_samples"] == 256 and len(direct_gates) == 8, "wrong default case")
    for row, source in zip(gates["blocker_bounty_table"], direct_gates, strict=True):
        au.require(row["gate_id"] == source["gate_id"] and row["empirical_gate_resolved"] is False,
                   "gate identity or hold mismatch")
        # Use the unrounded amount so only the final display conversion can round it.
        benefit = 0.25 * source["evppi_population"]
        net = benefit - row["study_cost_aud"]
        row.update(expected_evppi_capture_fraction=0.25, evsi_population_aud=None,
                   evsi_per_decision_aud=None, enbs_aud=None, benefit_cost_ratio=None,
                   positive_enbs=None, sample_variance_reduction=None,
                   heuristic_study_value_population_aud=round(benefit, 2), heuristic_enbs_aud=round(net, 2),
                   heuristic_benefit_cost_ratio=round(benefit / row["study_cost_aud"], 4),
                   positive_heuristic_enbs=net > 0)
    voh = control["value_of_heterogeneity"]
    voh["voiage_pinned_revision"] = native.PIN
    voh["voiage_execution"] = dict(mode=mode, input_sha256=calls[1]["input_sha256"],
                                   analysis_id="stage-b-au-synthetic-voh", method_maturity="experimental",
                                   sample_information_qualified=False)
    planes = control["dcea_atkinson_kolm"]
    planes["voiage_pinned_revision"] = native.PIN
    local = {(r["strategy"], family, r["aversion_parameter"]): r["quadrant"]
             for family in ("atkinson", "kolm") for r in planes[family + "_plane"]}
    au.require(local.keys() == upstream.keys() and len(local) == 50, "incomplete DCEA grid")
    labels = [dict(strategy=name, family=family, aversion_parameter=level, upstream_quadrant=provider_label,
                   local_quadrant=local[name, family, level])
              for (name, family, level), provider_label in upstream.items()]
    zero = [r for r in labels if r["aversion_parameter"] == 0]
    au.require(len(zero) == 10 and all((r["upstream_quadrant"], r["local_quadrant"]) == ("neutral", "win_win")
                                       for r in zero), "changed zero-aversion convention")
    planes["voiage_execution"] = dict(mode=mode, upstream_classifications=labels)
    for view in (control, gates, voh, payer, planes):
        au.require(view["track_11_causal_status"] == view["track_11_economic_status"] == "not_estimable"
                   and view["icer"] is view["qaly_gain"] is view["causal_effect"] is None
                   and view["empirical_design_accepted"] is view["economic_model_accepted"] is False
                   and view["care_governance_receipt_required_for_first_nations_promotion"] is True
                   and view["epistemic_class"] == "modelled_scenario", "empirical hold missing")
    au.require(control["parquet_outputs"] == [] and native.encode(report) == native.encode(control),
               "changed CLI result, trace or approval")
    return checksum, calls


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
        ("blocker_bounty.blocker_bounty_table.3.heuristic_study_value_population_aud", -0.01),
        ("blocker_bounty.blocker_bounty_table.3.heuristic_enbs_aud", -149999.995),
        ("blocker_bounty.blocker_bounty_table.3.heuristic_benefit_cost_ratio", -0.0001),
    )
    original = au._strict_json_loads(raw)
    for section, key in (("blocker_bounty", "formal_evsi_qualified"),
                         ("value_of_heterogeneity", "sample_information_qualified"),
                         ("dcea_atkinson_kolm", "upstream_classifications")):
        trace = original[section]["voiage_execution"]
        changes += ((section + ".voiage_execution", [[key, True], *trace.items()]),)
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
    reference = checks.qualified_reference().run_decision_analytics_bundle(au.build_default_au_scenario())
    direct, transport = direct_exchanges(root)
    checksum, exchanges = validate_response(first, reference, direct)
    rejected = check_resealed_changes(first, reference, direct)
    return dict(transport="dhe.voiage.exchange.v1", format="arrow_ipc_stream",
                comparator_transport="json", consumer_schema_validation="2020-12",
                packet_pairs_sha256=transport, plain_json_request_rejected=True,
                resealed_changes_rejected=rejected, dcea_classifications=50, zero_aversion_pairs=10,
                status="passed_synthetic_cli_only", runtime=dict(native.RUNTIME), consumer_python="3.15.1",
                provider_revision=native.PIN, bundle_sha256=checksum,
                comparator_revision=checks.QUALIFIED_REVISION, comparator_sha256=checks.QUALIFIED_SHA256,
                response_sha256=hashlib.sha256(first).hexdigest(), exchanges_sha256=native.digest(exchanges),
                runs=2, direct_exchanges_checked=27, evppi_gates=8, finite_voh=True, paired_dcea_calls=25, payer_comparison="local_reference",
                formal_evsi_qualified=False, scientific_admission=False, publication_authorised=False,
                source_sha256={str(path.relative_to(ROOT)): native.file_digest(path)
                               for path in (Path(au.__file__), Path(native.__file__), native.EXCHANGE_SCHEMA,
                                            Path(native.ipc.__file__),
                                            Path(__file__).resolve(), Path(checks.__file__), STAGE)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--provider-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.provider_root.resolve(strict=True)), indent=2, sort_keys=True, allow_nan=False))
