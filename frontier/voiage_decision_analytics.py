# SPDX-License-Identifier: Apache-2.0
"""Offline Australian policy scenarios through the locked Voiage provider.

Voiage supplies cross-fitted EVPPI, finite heterogeneity decomposition
and Atkinson/Kolm distributional comparisons. Keep heuristic study
benefits separate from unavailable formal EVSI and ENBS. The Australian
payer comparison and the disclosure decision remain local.

Epistemic guardrails:
- Every output is explicitly tagged ``epistemic_class = "modelled_scenario"``.
- ``TRACK-11`` empirical statuses remain ``not_estimable`` with null empirical
  ``causal_effect``, ``qaly_gain``, and ``icer`` fields.
- Standalone ``mchs`` NWAU is deprecated and unused (``dapane`` only).
- CARE principles: First Nations strata (``ILOC``/``IARE``) require a signed
  ``care_governance_receipt`` before public promotion; zero external outreach.
"""

from __future__ import annotations

import argparse
from functools import partial
import hashlib
import json
import math
import os
import random
import re
import sys
from pathlib import Path
from typing import Any
from collections.abc import Callable

SCHEMA_VERSION = "0.1"
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import voiage_provider as native

PAYER_REFERENCE = "6a785b8facc79b81cd4ba2edfad0624f15703e95"
VOIAGE_PINNED_REVISION = native.PIN
DAPANE_PINNED_REVISION = "1be40cbb801e3ce589ea06f138e09b5736688f0b"
VOP_CONTRACT_VERSION = "1.1.0"

COUNTRY_CODE = "AU"
CURRENCY = "AUD"
SAFE_TABLE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
ALLOWED_TIE_POLICIES = frozenset({"first", "split", "error"})
CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})

POLICY_LEVERS_AU: tuple[dict[str, str], ...] = (
    {
        "id": "mbsp_macro_towers",
        "label": "MBSP macro towers",
        "domain": "terrestrial_macro_coverage",
    },
    {
        "id": "mnhp_hardening",
        "label": "MNHP battery and backhaul hardening",
        "domain": "disaster_power_resilience",
    },
    {
        "id": "uomo_leo_d2d",
        "label": "UOMO LEO Direct-to-Device (Dec 2027)",
        "domain": "satellite_outdoor_d2d",
    },
    {
        "id": "remote_community_wifi",
        "label": "Remote community Wi-Fi and indoor access",
        "domain": "local_indoor_access",
    },
    {
        "id": "digital_health_equity_supports",
        "label": "Demand-side digital health equity supports",
        "domain": "affordability_literacy_navigation",
    },
)

AUSTRALIAN_PERSPECTIVES: tuple[dict[str, Any], ...] = (
    {
        "id": "state_hhs_healthcare",
        "label": "State HHS healthcare (e.g. Queensland Health / CHHHS)",
        "cost_categories": ["hospital_pph_activity", "ed_avoidance", "telehealth_ops"],
        "effect_measures": ["modelled_scenario_net_health_benefit"],
        "discount_rate": 0.05,
    },
    {
        "id": "commonwealth_fiscal",
        "label": "Commonwealth health + telecom fiscal (MBS + MBSP/MNHP/UOMO)",
        "cost_categories": [
            "mbs_telehealth_outlays",
            "mbsp_mnhp_capex",
            "uomo_regulatory_co_funding",
        ],
        "effect_measures": ["modelled_scenario_net_health_benefit"],
        "discount_rate": 0.05,
    },
    {
        "id": "societal_australian",
        "label": "Societal Australian (healthcare + telecom + travel/outage burden)",
        "cost_categories": [
            "hospital_pph_activity",
            "mbs_telehealth_outlays",
            "telecom_capex_opex",
            "patient_travel_time",
            "outage_continuity_loss",
        ],
        "effect_measures": ["modelled_scenario_net_health_benefit"],
        "discount_rate": 0.05,
    },
)

UNMET_GATE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "gate_id": "track_08_operational_timing",
        "track_id": "TRACK-08",
        "parameter": "commissioning_timing_lag",
        "description": "Verified tower commercial switch-on dates and timing adjudication",
        "study_cost_aud": 180_000.0,
        "sample_variance_reduction": 0.65,
    },
    {
        "gate_id": "track_11_identified_effects",
        "track_id": "TRACK-11",
        "parameter": "connectivity_health_effect",
        "description": "Identified causal effect of connectivity on PPH / MBS telehealth",
        "study_cost_aud": 420_000.0,
        "sample_variance_reduction": 0.72,
    },
    {
        "gate_id": "track_11_outcome_utility_mapping",
        "track_id": "TRACK-11",
        "parameter": "eq5d_utility_weight",
        "description": "Preference-based Australian EQ-5D-5L utility mapping",
        "study_cost_aud": 140_000.0,
        "sample_variance_reduction": 0.60,
    },
    {
        "gate_id": "track_12_outage_restoration",
        "track_id": "TRACK-12",
        "parameter": "disaster_outage_duration_scale",
        "description": "Matched disaster outage duration and service restoration curves",
        "study_cost_aud": 210_000.0,
        "sample_variance_reduction": 0.58,
    },
    {
        "gate_id": "track_13_indoor_calibration",
        "track_id": "TRACK-13",
        "parameter": "indoor_entry_loss_db",
        "description": "Empirical outdoor-to-indoor RSRP attenuation calibration in FNQ dwellings",
        "study_cost_aud": 160_000.0,
        "sample_variance_reduction": 0.62,
    },
    {
        "gate_id": "track_07_carrier_coverage",
        "track_id": "TRACK-07",
        "parameter": "coverage_mismatch_bias",
        "description": "National post-June-2026 carrier 100 m coverage reconciliation",
        "study_cost_aud": 150_000.0,
        "sample_variance_reduction": 0.55,
    },
    {
        "gate_id": "track_09_facility_workforce",
        "track_id": "TRACK-09",
        "parameter": "workforce_capacity_multiplier",
        "description": "Dated rural facility capability and GP/specialist workforce capacity",
        "study_cost_aud": 190_000.0,
        "sample_variance_reduction": 0.50,
    },
    {
        "gate_id": "track_11_resource_quantities",
        "track_id": "TRACK-11",
        "parameter": "resource_cost_multiplier",
        "description": "Observed local resource quantities and remote deployment multipliers",
        "study_cost_aud": 120_000.0,
        "sample_variance_reduction": 0.68,
    },
)

EPISTEMIC_GUARDRAILS: dict[str, Any] = {
    "epistemic_class": "modelled_scenario",
    "provider": "voiage",
    "voiage_pinned_revision": VOIAGE_PINNED_REVISION,
    "dapane_pinned_revision": DAPANE_PINNED_REVISION,
    "standalone_mchs_deprecated": True,
    "standalone_mchs_dependency": None,
    "geography_country": COUNTRY_CODE,
    "currency": CURRENCY,
    "external_outreach": "deferred_to_roadmap",
    "emails_sent": 0,
    "track_11_causal_status": "not_estimable",
    "track_11_economic_status": "not_estimable",
    "empirical_design_accepted": False,
    "economic_model_accepted": False,
    "causal_effect": None,
    "qaly_gain": None,
    "icer": None,
    "care_governance_receipt_required_for_first_nations_promotion": True,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite_number(value: Any, name: str) -> float:
    require(not isinstance(value, bool), f"{name} must be numeric, not bool")
    require(isinstance(value, (int, float)), f"{name} must be numeric")
    converted = float(value)
    require(math.isfinite(converted), f"{name} must be finite")
    return converted


def _strict_json_loads(raw: bytes) -> Any:
    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k}")
            out[k] = v
        return out

    def reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=reject_constant,
    )


def _annuity_factor(time_horizon: float, discount_rate: float) -> float:
    """Match ``voiage.analysis.DecisionAnalysis._scale_to_population``."""
    horizon = _finite_number(time_horizon, "time_horizon")
    rate = _finite_number(discount_rate, "discount_rate")
    require(horizon > 0.0, "time_horizon must be positive")
    require(0.0 <= rate <= 1.0, "discount_rate must lie in [0, 1]")
    if rate == 0.0:
        return horizon
    duration = horizon * math.log1p(rate)
    # Subnormal products can lose a fractional period in both implementations.
    require(duration >= sys.float_info.min, "discount and horizon exceed available precision")
    return -math.expm1(-duration) / rate


def _installed():
    """The user opts into a preinstalled, read-only provider checkout."""
    folder = os.environ.get("DHE_VOIAGE_ROOT")
    require(folder and Path(folder).is_absolute(), "set DHE_VOIAGE_ROOT to the qualified Voiage checkout")
    return native.evaluator(Path(folder))


def _captures(gates):
    """A capture assumption has a separate meaning from variance reduction."""
    raw = os.environ.get("DHE_VOIAGE_CAPTURE_FRACTION")
    require(raw is not None, "declare DHE_VOIAGE_CAPTURE_FRACTION for the synthetic planning heuristic")
    fraction = _finite_number(float(raw), "EVPPI capture fraction")
    require(0 <= fraction <= 1, "EVPPI capture fraction outside [0, 1]")
    return {gate["gate_id"]: fraction for gate in gates}


def compute_evpi(
    nb_matrix: list[list[float]],
    *,
    population: float | None = None,
    time_horizon: float | None = None,
    discount_rate: float | None = None,
) -> float:
    """Compute per-decision or population-scaled EVPI matching ``voiage``."""
    require(
        isinstance(nb_matrix, list) and bool(nb_matrix),
        "nb_matrix must be a non-empty 2D list",
    )
    n_samples = len(nb_matrix)
    n_strategies = len(nb_matrix[0])
    require(n_strategies >= 1, "at least one strategy required")
    cleaned: list[list[float]] = []
    for row in nb_matrix:
        require(
            isinstance(row, list) and len(row) == n_strategies,
            "nb_matrix rows must have consistent strategy count",
        )
        cleaned.append([_finite_number(v, "nb_matrix cell") for v in row])

    if n_strategies == 1:
        per_decision = 0.0
    else:
        expected_max = math.fsum(max(row) for row in cleaned) / n_samples
        strategy_means = [
            math.fsum(cleaned[s][d] for s in range(n_samples)) / n_samples
            for d in range(n_strategies)
        ]
        max_expected = max(strategy_means)
        per_decision = max(0.0, expected_max - max_expected)

    if population is not None and time_horizon is not None:
        pop = _finite_number(population, "population")
        require(pop > 0.0, "population must be positive")
        dr = (
            0.0
            if discount_rate is None
            else _finite_number(discount_rate, "discount_rate")
        )
        return float(per_decision * pop * _annuity_factor(time_horizon, dr))

    require(
        population is None and time_horizon is None and discount_rate is None,
        "population and time_horizon must both be provided for population scaling",
    )
    return float(per_decision)


def _voiage_evppi_view(
    *,
    evaluator: Callable[[dict[str, Any]], dict[str, Any]],
    capture_fractions: dict[str, float],
    nb_matrix: list[list[float]],
    strategy_names: list[str],
    parameter_samples: dict[str, list[float]],
    gates: list[dict[str, Any]],
    population: float,
    time_horizon_years: float,
    discount_rate: float,
    annuity: float,
    strategy_means: list[float],
    evpi_reference: float,
) -> dict[str, Any]:
    """Map the upstream estimator without assigning its heuristic value to EVSI."""
    require(isinstance(capture_fractions, dict)
            and set(capture_fractions) == {g["gate_id"] for g in gates},
            "explicit capture fractions required for exactly the supplied gates")
    native_gates = []
    for gate in gates:
        gid = gate["gate_id"]
        fraction = _finite_number(capture_fractions[gid], f"capture fraction[{gid}]")
        require(0.0 <= fraction <= 1.0, "capture fraction must lie in [0, 1]")
        native_gates.append({
            "gate_id": gid, "parameters": gate["parameters"],
            "study_cost": gate["study_cost_aud"],
            "expected_evppi_capture_fraction": fraction,
        })
    request = {
        "nb_matrix": nb_matrix, "strategy_names": strategy_names,
        "parameter_samples": parameter_samples, "gate_definitions": native_gates,
        "population": population, "time_horizon_years": time_horizon_years,
        "discount_rate": discount_rate, "ridge": 1e-6, "n_folds": 5,
    }
    input_sha = hashlib.sha256(json.dumps(
        request, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()
    report = evaluator(request)
    require(isinstance(report, dict), "Voiage EVPPI report must be an object")

    def number(row, key):
        return _finite_number(row.get(key), f"provider {key}")

    def same(left, right):
        return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-10)

    means = report.get("expected_net_benefit_by_strategy")
    method = "cross_fitted_polynomial_ridge_evppi_with_capture_fraction_heuristic"
    require(report.get("analysis_type") == "blocker_bounty_voi"
            and report.get("value_estimation_method") == method
            and report.get("n_folds") == 5
            and report.get("n_samples") == len(nb_matrix)
            and report.get("strategy_names") == strategy_names
            and same(number(report, "population"), population)
            and same(number(report, "time_horizon_years"), time_horizon_years)
            and same(number(report, "discount_rate"), discount_rate)
            and same(number(report, "annuity_factor"), annuity)
            and isinstance(means, dict) and set(means) == set(strategy_names)
            and all(same(number(means, name), expected)
                    for name, expected in zip(strategy_names, strategy_means, strict=True)),
            "Voiage EVPPI report context mismatch")
    optimum = report.get("current_optimal_strategy")
    require(optimum in strategy_names and same(number(means, optimum), max(strategy_means)),
            "Voiage optimum mismatch")
    evpi = number(report, "evpi_per_decision")
    evpi_pop = number(report, "evpi_population")
    require(evpi >= 0 and same(evpi, evpi_reference)
            and same(evpi_pop, evpi * population * annuity),
            "Voiage EVPI identity mismatch")
    received = report.get("blocker_bounty_table")
    require(isinstance(received, list) and len(received) == len(gates)
            and all(isinstance(row, dict) for row in received),
            "Voiage gate inventory mismatch")
    original = {gate["gate_id"]: gate for gate in gates}
    specs = {gate["gate_id"]: gate for gate in native_gates}
    require(all(isinstance(row.get("gate_id"), str) for row in received)
            and {row["gate_id"] for row in received} == set(original),
            "Voiage gate inventory mismatch")
    rows, order = [], []
    for rank, raw in enumerate(received, start=1):
        gid = raw["gate_id"]
        gate, spec = original[gid], specs[gid]
        value = number(raw, "evppi_per_decision")
        total = number(raw, "evppi_population")
        fraction = number(raw, "expected_evppi_capture_fraction")
        cost = number(raw, "study_cost")
        heuristic = number(raw, "heuristic_study_value_population")
        net = number(raw, "heuristic_enbs")
        bcr = raw.get("heuristic_benefit_cost_ratio")
        require(raw.get("bounty_rank") == rank
                and raw.get("parameters") == spec["parameters"]
                and 0 <= value <= evpi + 1e-10
                and same(total, value * population * annuity)
                and same(fraction, spec["expected_evppi_capture_fraction"])
                and same(cost, spec["study_cost"])
                and same(heuristic, total * fraction) and same(net, heuristic - cost)
                and raw.get("positive_heuristic_enbs") is (net > 0)
                and ((cost == 0 and bcr is None)
                     or (cost > 0 and same(_finite_number(bcr, "provider heuristic BCR"), heuristic / cost)))
                and not any(key in raw for key in ("evsi_per_decision", "evsi_population")),
                "Voiage gate result mismatch")
        order.append((-total, -net, gid))
        rows.append({
            "bounty_rank": rank, "gate_id": gid, "track_id": gate["track_id"],
            "parameters": gate["parameters"], "description": gate["description"],
            "evppi_per_decision_aud": round(value, 6),
            "evppi_population_aud": round(total, 2),
            "evppi_share_of_evpi": round(value / evpi if evpi > 0 else 0.0, 6),
            "expected_evppi_capture_fraction": fraction,
            "heuristic_study_value_population_aud": round(heuristic, 2),
            "heuristic_enbs_aud": round(net, 2),
            "heuristic_benefit_cost_ratio": round(bcr, 4) if bcr is not None else None,
            "positive_heuristic_enbs": net > 0,
            "sample_variance_reduction": None, "evsi_per_decision_aud": None,
            "evsi_population_aud": None, "study_cost_aud": round(cost, 2),
            "enbs_aud": None, "benefit_cost_ratio": None, "positive_enbs": None,
            "empirical_gate_resolved": False, "epistemic_class": "modelled_scenario",
        })
    require(order == sorted(order) and report.get("top_blocker_gate_id") == rows[0]["gate_id"],
            "Voiage gate ranking mismatch")
    return {
        "analysis_type": "blocker_bounty_voi", "n_samples": len(nb_matrix),
        "n_folds": 5, "value_estimation_method": method,
        "strategy_names": list(strategy_names), "current_optimal_strategy": optimum,
        "expected_net_benefit_by_strategy": {name: round(means[name], 6) for name in strategy_names},
        "population": population, "time_horizon_years": time_horizon_years,
        "discount_rate": discount_rate, "annuity_factor": round(annuity, 8),
        "evpi_per_decision_aud": round(evpi, 6), "evpi_population_aud": round(evpi_pop, 2),
        "blocker_bounty_table": rows, "top_blocker_gate_id": rows[0]["gate_id"],
        "voiage_execution": {"mode": "explicit_voiage_evaluator", "input_sha256": input_sha,
                             "ranking_basis": "provider_raw_evppi_then_heuristic_enbs",
                             "formal_evsi_qualified": False, "native_parquet_qualified": False},
        **EPISTEMIC_GUARDRAILS,
    }


def compute_blocker_bounty(
    *,
    nb_matrix: list[list[float]],
    strategy_names: list[str],
    parameter_samples: dict[str, list[float]],
    gate_definitions: list[dict[str, Any]],
    population: float,
    time_horizon_years: float,
    discount_rate: float = 0.05,
    evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    capture_fractions: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Use cross-fitted Voiage estimates with a separately declared capture assumption."""
    require(evaluator is None or capture_fractions is not None,
            "an explicit evaluator requires explicit capture fractions")
    require(
        isinstance(strategy_names, list) and bool(strategy_names),
        "strategy_names required",
    )
    require(
        len(set(strategy_names)) == len(strategy_names),
        "strategy_names must be unique",
    )
    require(
        isinstance(nb_matrix, list) and len(nb_matrix) >= 8,
        "nb_matrix must contain at least 8 PSA samples",
    )
    n_samples = len(nb_matrix)
    n_strategies = len(strategy_names)
    cleaned_nb: list[list[float]] = []
    for row in nb_matrix:
        require(
            isinstance(row, list) and len(row) == n_strategies,
            "nb_matrix column count must match strategy_names",
        )
        cleaned_nb.append([_finite_number(v, "nb_matrix cell") for v in row])

    require(
        isinstance(parameter_samples, dict) and bool(parameter_samples),
        "parameter_samples mapping required",
    )
    cleaned_params: dict[str, list[float]] = {}
    for pname, col in parameter_samples.items():
        require(
            isinstance(pname, str) and bool(pname.strip()),
            "valid parameter name required",
        )
        require(
            isinstance(col, list) and len(col) == n_samples,
            f"parameter {pname!r} length must match nb_matrix sample count",
        )
        cleaned_params[pname] = [_finite_number(v, f"param[{pname}]") for v in col]

    pop = _finite_number(population, "population")
    require(pop > 0.0, "population must be positive")
    horizon = _finite_number(time_horizon_years, "time_horizon_years")
    dr = _finite_number(discount_rate, "discount_rate")
    annuity = _annuity_factor(horizon, dr)

    strategy_means = [
        math.fsum(cleaned_nb[s][d] for s in range(n_samples)) / n_samples
        for d in range(n_strategies)
    ]
    evpi_per_decision = compute_evpi(cleaned_nb)

    require(
        isinstance(gate_definitions, list) and bool(gate_definitions),
        "gate_definitions required",
    )
    seen_gates: set[str] = set()
    validated_gates: list[dict[str, Any]] = []
    for gate in gate_definitions:
        require(isinstance(gate, dict), "gate definition must be an object")
        gid = gate.get("gate_id")
        require(
            isinstance(gid, str) and bool(gid.strip()) and gid not in seen_gates,
            f"unique gate_id required: {gid!r}",
        )
        seen_gates.add(gid)
        track_id = gate.get("track_id")
        require(
            isinstance(track_id, str) and bool(track_id.strip()), "track_id required"
        )

        raw_params = gate.get("parameters")
        if raw_params is None:
            single = gate.get("parameter")
            require(
                isinstance(single, str) and bool(single.strip()),
                f"parameter required for {gid}",
            )
            param_names = [single]
        else:
            require(
                isinstance(raw_params, list) and bool(raw_params),
                f"parameters list required for {gid}",
            )
            param_names = [str(p) for p in raw_params]
        for pname in param_names:
            require(
                pname in cleaned_params,
                f"gate {gid} references unknown parameter {pname!r}",
            )

        width = len(param_names)
        features = 1 + 2 * width + width * (width - 1) // 2
        require(n_samples - math.ceil(n_samples / 5) >= max(10, 2 * features),
                "insufficient samples for the five training folds")
        study_cost = _finite_number(
            gate.get("study_cost_aud", 0.0), f"study_cost_aud[{gid}]"
        )
        require(study_cost >= 0.0, f"study_cost_aud must be non-negative for {gid}")
        var_red = _finite_number(
            gate.get("sample_variance_reduction", 0.5),
            f"sample_variance_reduction[{gid}]",
        )
        require(
            0.0 <= var_red <= 1.0,
            f"sample_variance_reduction must lie in [0, 1] for {gid}",
        )

        validated_gates.append({
            "gate_id": gid, "track_id": track_id, "parameters": param_names,
            "description": str(gate.get("description", "")),
            "study_cost_aud": study_cost, "sample_variance_reduction": var_red,
        })

    if capture_fractions is None:
        capture_fractions = _captures(validated_gates)
    if evaluator is None:
        evaluator = partial(_installed(), "evppi")
    return _voiage_evppi_view(
        evaluator=evaluator, capture_fractions=capture_fractions,
        nb_matrix=cleaned_nb, strategy_names=strategy_names,
        parameter_samples=cleaned_params, gates=validated_gates,
        population=pop, time_horizon_years=horizon, discount_rate=dr,
        annuity=annuity, strategy_means=strategy_means, evpi_reference=evpi_per_decision,
    )


def compute_value_of_perspective(
    *,
    net_benefits_3d: list[list[list[float]]],
    strategy_names: list[str],
    perspectives: list[dict[str, Any]],
    perspective_weights: list[float] | dict[str, float] | None = None,
    reference_perspective: str | int | None = None,
    tie_policy: str = "first",
    tie_tolerance: float = 1e-12,
) -> dict[str, Any]:
    """Compute Value of Perspective matching ``voiage.methods.perspective``."""
    require(
        tie_policy in ALLOWED_TIE_POLICIES,
        "tie_policy must be 'first', 'split', or 'error'",
    )
    tol = _finite_number(tie_tolerance, "tie_tolerance")
    require(tol >= 0.0, "tie_tolerance must be non-negative")
    require(
        isinstance(net_benefits_3d, list) and bool(net_benefits_3d),
        "net_benefits_3d must be non-empty (samples x strategies x perspectives)",
    )
    n_samples = len(net_benefits_3d)
    n_strategies = len(strategy_names)
    n_perspectives = len(perspectives)
    require(
        n_strategies >= 1 and len(set(strategy_names)) == n_strategies,
        "unique strategy_names required",
    )
    require(n_perspectives >= 1, "at least one perspective required")

    perspective_ids: list[str] = []
    perspective_labels: list[str] = []
    for p in perspectives:
        require(isinstance(p, dict), "perspective entry must be an object")
        pid = str(p.get("id", "")).strip()
        require(
            bool(pid) and pid not in perspective_ids,
            f"unique perspective id required: {pid!r}",
        )
        perspective_ids.append(pid)
        perspective_labels.append(str(p.get("label") or pid))

    cleaned: list[list[list[float]]] = []
    for sample in net_benefits_3d:
        require(
            isinstance(sample, list) and len(sample) == n_strategies,
            "strategy dimension mismatch",
        )
        row_out: list[list[float]] = []
        for strategy_row in sample:
            require(
                isinstance(strategy_row, list) and len(strategy_row) == n_perspectives,
                "perspective dimension mismatch",
            )
            row_out.append(
                [_finite_number(v, "net_benefits_3d cell") for v in strategy_row]
            )
        cleaned.append(row_out)

    # Normalize normative stakeholder weights (not probabilities)
    if perspective_weights is None:
        raw_weights = [1.0 / n_perspectives] * n_perspectives
    elif isinstance(perspective_weights, dict):
        missing = [pid for pid in perspective_ids if pid not in perspective_weights]
        require(not missing, f"perspective_weights missing keys: {missing}")
        raw_weights = [
            _finite_number(perspective_weights[pid], f"weight[{pid}]")
            for pid in perspective_ids
        ]
    else:
        require(
            len(perspective_weights) == n_perspectives,
            "perspective_weights length mismatch",
        )
        raw_weights = [
            _finite_number(w, "perspective_weight") for w in perspective_weights
        ]
    require(
        all(w >= 0.0 for w in raw_weights), "perspective_weights must be non-negative"
    )
    w_sum = math.fsum(raw_weights)
    require(w_sum > 0.0, "perspective_weights must sum to a positive value")
    weights = [w / w_sum for w in raw_weights]

    if reference_perspective is None:
        ref_idx = 0
    elif isinstance(reference_perspective, int) and not isinstance(
        reference_perspective, bool
    ):
        require(
            0 <= reference_perspective < n_perspectives,
            "reference_perspective index out of range",
        )
        ref_idx = reference_perspective
    else:
        require(
            isinstance(reference_perspective, str)
            and reference_perspective in perspective_ids,
            f"unknown reference_perspective: {reference_perspective!r}",
        )
        ref_idx = perspective_ids.index(reference_perspective)

    # expected_net_benefits: shape (n_perspectives, n_strategies)
    enb: list[list[float]] = [
        [
            math.fsum(cleaned[s][d][p] for s in range(n_samples)) / n_samples
            for d in range(n_strategies)
        ]
        for p in range(n_perspectives)
    ]

    optimal_masks: list[list[bool]] = []
    optimal_indices: list[int] = []
    optimal_enb: list[float] = []
    ties_detected: list[bool] = []
    for p in range(n_perspectives):
        max_val = max(enb[p])
        mask = [abs(v - max_val) <= tol for v in enb[p]]
        has_tie = sum(mask) > 1
        require(
            not (tie_policy == "error" and has_tie),
            "tied expected-value optima detected",
        )
        ties_detected.append(has_tie)
        optimal_masks.append(mask)
        first_idx = mask.index(True)
        optimal_indices.append(first_idx)
        optimal_enb.append(enb[p][first_idx])

    regret: list[list[float]] = [[0.0] * n_perspectives for _ in range(n_perspectives)]
    for i in range(n_perspectives):
        for j in range(n_perspectives):
            if tie_policy == "split":
                selected_idxs = [d for d, flag in enumerate(optimal_masks[j]) if flag]
                eval_val = math.fsum(enb[i][d] for d in selected_idxs) / len(
                    selected_idxs
                )
            else:
                eval_val = enb[i][optimal_indices[j]]
            regret[i][j] = max(0.0, optimal_enb[i] - eval_val)

    switching_values = [regret[i][ref_idx] for i in range(n_perspectives)]
    weighted_vop_value = math.fsum(
        weights[i] * switching_values[i] for i in range(n_perspectives)
    )

    consensus_by_strategy = [
        math.fsum(weights[p] * enb[p][d] for p in range(n_perspectives))
        for d in range(n_strategies)
    ]
    consensus_idx = max(range(n_strategies), key=lambda d: consensus_by_strategy[d])
    robust_by_strategy = [
        min(enb[p][d] for p in range(n_perspectives)) for d in range(n_strategies)
    ]
    robust_idx = max(range(n_strategies), key=lambda d: robust_by_strategy[d])

    # Pareto undominated strategies across perspectives
    pareto_indices: list[int] = []
    for cand in range(n_strategies):
        dominated = False
        for chal in range(n_strategies):
            if chal == cand:
                continue
            if all(enb[p][chal] >= enb[p][cand] for p in range(n_perspectives)) and any(
                enb[p][chal] > enb[p][cand] for p in range(n_perspectives)
            ):
                dominated = True
                break
        if not dominated:
            pareto_indices.append(cand)

    # Exploratory plug-in SE and 95% CI for switching values (matches voiage.methods.perspective)
    ref_selected = (
        [d for d, f in enumerate(optimal_masks[ref_idx]) if f]
        if tie_policy == "split"
        else [optimal_indices[ref_idx]]
    )
    switching_se: list[float] = []
    switching_ci95: list[list[float]] = []
    for p in range(n_perspectives):
        own_selected = (
            [d for d, f in enumerate(optimal_masks[p]) if f]
            if tie_policy == "split"
            else [optimal_indices[p]]
        )
        losses = [
            (math.fsum(cleaned[s][d][p] for d in own_selected) / len(own_selected))
            - (math.fsum(cleaned[s][d][p] for d in ref_selected) / len(ref_selected))
            for s in range(n_samples)
        ]
        if n_samples > 1:
            mean_loss = math.fsum(losses) / n_samples
            var = math.fsum((x - mean_loss) ** 2 for x in losses) / (n_samples - 1)
            se = math.sqrt(var / n_samples)
        else:
            se = 0.0
        est = switching_values[p]
        switching_se.append(se)
        switching_ci95.append([max(0.0, est - 1.96 * se), est + 1.96 * se])

    directional_regret_rows = [
        {
            "choose_under": perspective_ids[source],
            "evaluate_under": perspective_ids[target],
            "chosen_strategy": strategy_names[optimal_indices[source]],
            "target_strategy": strategy_names[optimal_indices[target]],
            "directional_current_information_evop": regret[target][source],
        }
        for source in range(n_perspectives)
        for target in range(n_perspectives)
    ]

    return {
        "analysis_type": "value_of_perspective",
        "method_contract_version": VOP_CONTRACT_VERSION,
        "estimand": "directional_current_information_evop",
        "value": weighted_vop_value,
        "reference_perspective_id": perspective_ids[ref_idx],
        "perspective_ids": perspective_ids,
        "perspective_labels": perspective_labels,
        "perspective_weights": weights,
        "perspective_weight_semantics": "normative_stakeholder_importance",
        "strategy_names": list(strategy_names),
        "expected_net_benefits": enb,
        "optimal_strategy_indices": optimal_indices,
        "optimal_strategy_names": [strategy_names[idx] for idx in optimal_indices],
        "optimal_expected_net_benefits": optimal_enb,
        "regret_matrix": regret,
        "switching_values": switching_values,
        "switching_standard_errors": switching_se,
        "switching_ci95": switching_ci95,
        "switching_ci95_status": "exploratory_plugin_interval",
        "consensus_strategy_index": consensus_idx,
        "consensus_strategy_name": strategy_names[consensus_idx],
        "consensus_weighted_expected_net_benefit": consensus_by_strategy[consensus_idx],
        "robust_strategy_index": robust_idx,
        "robust_strategy_name": strategy_names[robust_idx],
        "pareto_strategy_indices": pareto_indices,
        "pareto_strategy_names": [strategy_names[idx] for idx in pareto_indices],
        "tie_policy": tie_policy,
        "ties_detected": ties_detected,
        "directional_regret_rows": directional_regret_rows,
        **{key: value for key, value in EPISTEMIC_GUARDRAILS.items() if key != "voiage_pinned_revision"},
        "provider": "local_reference",
        "reference_revision": PAYER_REFERENCE,
    }


def _care_governed(group: dict[str, Any]) -> bool:
    geography = group.get("geography_type", "SA3")
    flag = group.get("first_nations_stratum", False)
    require(isinstance(geography, str) and geography.strip() and isinstance(flag, bool),
            "invalid CARE geography or First Nations flag")
    return geography.strip().upper() in CARE_GEOGRAPHY_TYPES or flag


def compute_value_of_heterogeneity(
    *,
    subgroups: list[dict[str, Any]],
    states: list[dict[str, Any]],
    direction: str = "maximize",
    care_governance_receipt: dict[str, Any] | None = None,
    evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    specification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Consume an explicit finite, experimental heterogeneity contract."""
    require(specification is not None, "finite VOH needs a complete specification")
    require(
        direction in {"maximize", "minimize"},
        "direction must be 'maximize' or 'minimize'",
    )
    require(isinstance(subgroups, list) and bool(subgroups), "subgroups required")
    require(isinstance(states, list) and bool(states), "states required")

    groups = sorted(subgroups, key=lambda item: str(item.get("subgroup_id", "")))
    ordered_states = sorted(states, key=lambda item: str(item.get("state_id", "")))

    weights: dict[str, float] = {}
    eligible: dict[str, list[str]] = {}
    care_flagged: list[str] = []
    for g in groups:
        require(isinstance(g, dict), "subgroup entry must be an object")
        gid = str(g.get("subgroup_id", "")).strip()
        require(
            bool(gid) and gid not in weights, f"unique subgroup_id required: {gid!r}"
        )
        w = _finite_number(g.get("weight"), f"weight[{gid}]")
        require(w > 0.0, f"subgroup weight must be positive for {gid}")
        weights[gid] = w
        acts = g.get("eligible_action_ids")
        require(
            isinstance(acts, list) and bool(acts),
            f"eligible_action_ids required for {gid}",
        )
        eligible[gid] = sorted({str(a) for a in acts})
        if _care_governed(g):
            care_flagged.append(gid)

    total_w = math.fsum(weights.values())
    require(
        math.isclose(total_w, 1.0, rel_tol=0.0, abs_tol=1e-9),
        "subgroup weights must sum to 1",
    )
    common_actions = sorted(set.intersection(*(set(v) for v in eligible.values())))
    require(bool(common_actions), "subgroups must share at least one common action")

    probs: dict[str, float] = {}
    for st in ordered_states:
        require(isinstance(st, dict), "state entry must be an object")
        sid = str(st.get("state_id", "")).strip()
        require(bool(sid) and sid not in probs, f"unique state_id required: {sid!r}")
        p = _finite_number(st.get("probability"), f"probability[{sid}]")
        require(p >= 0.0, f"state probability must be non-negative: {sid}")
        probs[sid] = p
    require(
        math.isclose(math.fsum(probs.values()), 1.0, rel_tol=0.0, abs_tol=1e-9),
        "state probabilities must sum to 1",
    )

    def _best(vals: dict[str, float]) -> float:
        return max(vals.values()) if direction == "maximize" else min(vals.values())

    def _selected(vals: dict[str, float]) -> str:
        opt = _best(vals)
        return min(k for k, v in vals.items() if v == opt)

    def _gain(new: float, old: float) -> float:
        return (new - old) if direction == "maximize" else (old - new)

    def _val(st: dict[str, Any], gid: str, aid: str) -> float:
        table = st.get("subgroup_action_values")
        require(
            isinstance(table, dict) and gid in table,
            f"missing subgroup {gid} in state {st['state_id']}",
        )
        require(
            aid in table[gid],
            f"missing action {aid} for subgroup {gid} in state {st['state_id']}",
        )
        return _finite_number(table[gid][aid], f"value[{st['state_id']}][{gid}][{aid}]")

    require(isinstance(specification, dict)
            and specification.get("schema_version") == "1.0.0"
            and specification.get("analysis_type") == "heterogeneity_value_decomposition"
            and specification.get("method_maturity") == "experimental"
            and isinstance(specification.get("objective"), dict)
            and specification["objective"].get("direction") == direction
            and "sample_information" in specification
            and specification["sample_information"] is None,
            "explicit finite VOH specification required; sample information is not qualified")
    expected_groups = [
        {"subgroup_id": gid, "label": str(g.get("label", gid)),
         "weight": weights[gid], "eligible_action_ids": eligible[gid]}
        for g in groups for gid in [str(g["subgroup_id"])]
    ]
    expected_states = [
        {"state_id": sid, "probability": probs[sid],
         "subgroup_action_values": {gid: {aid: _val(st, gid, aid) for aid in aids}
                                     for gid, aids in eligible.items()}}
        for st in ordered_states for sid in [str(st["state_id"])]
    ]
    supplied_groups = specification.get("subgroups")
    supplied_states = specification.get("states")
    supplied_actions = specification.get("actions")
    require(all(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
                for rows in (supplied_groups, supplied_states, supplied_actions)),
            "VOH specification requires group, state and action inventories")
    try:
        canonical_groups = sorted(
            [{**g, "eligible_action_ids": sorted(g["eligible_action_ids"])} for g in supplied_groups],
            key=lambda g: g["subgroup_id"],
        )
        require(canonical_groups == expected_groups
                and sorted(supplied_states, key=lambda st: st["state_id"]) == expected_states
                and sorted(a["action_id"] for a in supplied_actions)
                    == sorted({a for aids in eligible.values() for a in aids}),
                "VOH specification differs from consumer inputs")
    except (KeyError, TypeError) as exc:
        raise ValueError("invalid VOH specification inventory") from exc

    input_sha = hashlib.sha256(json.dumps(
        specification, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()
    if evaluator is None:
        evaluator = partial(_installed(), "voh")
    report = evaluator(specification)
    require(isinstance(report, dict), "Voiage VOH report must be an object")
    assurance = report["assurance"]
    require(report["schema_version"] == "1.0.0"
            and report["analysis_type"] == "heterogeneity_value_decomposition_result"
            and report["analysis_id"] == specification["analysis_id"]
            and report["objective"] == specification["objective"]
            and report["method_maturity"] == "experimental"
            and report["sample_information"] is None
            and assurance["input_contract"] == specification
            and assurance["input_sha256"] == input_sha
            and assurance["estimator"] == "exact_enumeration"
            and assurance["candidate_space_complete"] is True
            and assurance["identity_verified"] is True
            and assurance["states_evaluated"] == len(probs)
            and assurance["subgroups_evaluated"] == len(weights)
            and assurance["common_actions_evaluated"] == len(common_actions),
            "Voiage VOH report does not match its finite specification")

    def same(left, right):
        return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-10)

    def number(row, key):
        return _finite_number(row[key], f"provider {key}")

    fvd, pi = report["four_value_decomposition"], report["perfect_information"]
    c0, cf, p0, pf = (number(fvd, key) for key in ("c0", "cf", "p0", "pf"))
    static_voh, dynamic_voh = (number(fvd, key) for key in ("static_value", "dynamic_value"))
    evpi_common, evpi_stratified = (number(pi, key) for key in
                                   ("population_common_evpi", "subgroup_policy_evpi"))
    require(all(same(observed, _gain(new, old)) and observed >= -1e-10
                for observed, new, old in ((static_voh, cf, c0), (dynamic_voh, pf, p0),
                                           (evpi_common, p0, c0), (evpi_stratified, pf, cf)))
            and same(number(fvd, "identity_residual"), 0.0),
            "Voiage VOH decomposition identity mismatch")
    static_voh, dynamic_voh, evpi_common, evpi_stratified = (
        max(0.0, value) for value in (static_voh, dynamic_voh, evpi_common, evpi_stratified)
    )
    common = report["policy_audit"]["current_population_common"]
    common_values = {key: _finite_number(value, "provider common action value")
                     for key, value in common["action_values"].items()}
    selected_common = common["selected_action_id"]
    require(set(common_values) == set(common_actions)
            and selected_common == _selected(common_values) and same(c0, _best(common_values)),
            "Voiage VOH common policy mismatch")
    native_rows = {row["subgroup_id"]: row for row in report["subgroup_results"]}
    require(len(native_rows) == len(report["subgroup_results"]) == len(groups)
            and set(native_rows) == set(weights), "Voiage VOH subgroup inventory mismatch")
    subgroup_rows = []
    for g in groups:
        gid = str(g["subgroup_id"])
        row = native_rows[gid]
        current, perfect, evpi = (number(row, key) for key in
                                 ("current_value", "perfect_information_value", "evpi"))
        action_values = {key: _finite_number(value, "provider subgroup action value")
                         for key, value in row["current_action_values"].items()}
        selected = row["selected_current_action_id"]
        require(row["label"] == str(g.get("label", gid))
                and same(number(row, "weight"), weights[gid])
                and set(action_values) == set(eligible[gid])
                and selected == _selected(action_values)
                and same(current, _best(action_values))
                and same(evpi, _gain(perfect, current)) and evpi >= -1e-10,
                "Voiage VOH subgroup policy mismatch")
        subgroup_rows.append({
            "subgroup_id": gid, "label": str(g.get("label", gid)),
            "geography_type": g.get("geography_type", "SA3").strip().upper(), "weight": weights[gid],
            "selected_current_action_id": selected, "current_value": current,
            "perfect_information_value": perfect, "evpi": max(0.0, evpi),
            "care_governed_stratum": gid in care_flagged,
        })
    require(same(cf, math.fsum(row["weight"] * row["current_value"] for row in subgroup_rows))
            and same(pf, math.fsum(row["weight"] * row["perfect_information_value"]
                                  for row in subgroup_rows)),
            "Voiage VOH subgroup decomposition mismatch")
    execution = {"mode": "explicit_voiage_evaluator", "method_maturity": "experimental",
                 "analysis_id": report["analysis_id"], "input_sha256": input_sha,
                 "sample_information_qualified": False}

    receipt_id = (
        care_governance_receipt.get("receipt_id")
        if isinstance(care_governance_receipt, dict)
        else None
    )
    signed_by = (
        care_governance_receipt.get("signed_by")
        if isinstance(care_governance_receipt, dict)
        else None
    )
    care_receipt_valid = (
        isinstance(receipt_id, str)
        and bool(receipt_id.strip())
        and isinstance(signed_by, str)
        and bool(signed_by.strip())
    )
    care_hold_active = bool(care_flagged) and not care_receipt_valid
    for row in subgroup_rows:
        row["care_governance_receipt_supplied"] = care_receipt_valid
        row["care_public_promotion_hold"] = (
            row["care_governed_stratum"] and not care_receipt_valid
        )

    return {
        "analysis_type": "value_of_heterogeneity_decomposition",
        "direction": direction,
        "common_action_ids": common_actions,
        "selected_population_common_action": selected_common,
        "voiage_execution": execution,
        "values": {
            "C0": c0,
            "Cf": cf,
            "P0": p0,
            "Pf": pf,
            "static_voh": static_voh,
            "dynamic_voh": dynamic_voh,
            "evpi_common": evpi_common,
            "evpi_stratified": evpi_stratified,
        },
        "subgroups": subgroup_rows,
        "care_safeguards": {
            "first_nations_strata_present": bool(care_flagged),
            "flagged_subgroup_ids": care_flagged,
            "care_governance_receipt_supplied": care_receipt_valid,
            "public_promotion_hold": care_hold_active,
            "non_deficit_framing_enforced": True,
        },
        **EPISTEMIC_GUARDRAILS,
    }


def _equity_efficiency_quadrant(
    delta_mean: float, delta_equity: float, tol: float = 1e-12
) -> str:
    if delta_mean >= -tol and delta_equity >= -tol:
        return "win_win"
    if delta_mean >= -tol and delta_equity < -tol:
        return "efficiency_gain_equity_loss"
    if delta_mean < -tol and delta_equity >= -tol:
        return "equity_gain_efficiency_loss"
    return "lose_lose"


def _voiage_dcea_metrics(
    reports: list[dict[str, Any]],
    *,
    baseline: list[float],
    intervention: list[float],
    labels: list[str],
    weights: list[float],
    epsilons: list[float],
    alphas: list[float],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Consume the paired upstream method once per grid position.

    The caller provisions the qualified provider; this adapter performs no
    implicit import, installation, or fallback. Only the positive-health
    domain supported by the upstream paired method is admitted.
    """
    require(len(reports) == max(len(epsilons), len(alphas)), "incomplete Voiage DCEA reports")
    atk, kolm = [], []

    def same(left, right):
        return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12)

    for i in range(max(len(epsilons), len(alphas))):
        eps, alpha = epsilons[min(i, len(epsilons) - 1)], alphas[min(i, len(alphas) - 1)]
        report = reports[i]
        require(isinstance(report, dict), "Voiage DCEA report must be an object")
        returned_weights = report["group_weights"]
        require(
            report["analysis_type"] == "dcea_atkinson_kolm"
            and report["group_labels"] == labels
            and len(returned_weights) == len(weights)
            and all(same(_finite_number(w, "provider weight"), expected)
                    for w, expected in zip(returned_weights, weights, strict=True))
            and report["atkinson_epsilon"] == eps and report["kolm_alpha"] == alpha,
            "Voiage DCEA report context mismatch",
        )
        delta_mean = _finite_number(report["delta_mean_health"], "provider mean change")
        expected_mean = math.fsum(w * v for w, v in zip(weights, intervention, strict=True)) - math.fsum(
            w * v for w, v in zip(weights, baseline, strict=True)
        )
        require(same(delta_mean, expected_mean), "Voiage DCEA mean mismatch")
        for family, target, grid, param in (
            ("atkinson", atk, epsilons, eps), ("kolm", kolm, alphas, alpha),
        ):
            if i >= len(grid):
                continue
            base_edeh = _finite_number(report["baseline"][f"{family}_edeh"], "provider baseline EDEH")
            intervention_edeh = _finite_number(
                report["intervention"][f"{family}_edeh"], "provider intervention EDEH"
            )
            delta = _finite_number(report[f"delta_{family}_edeh"], "provider EDEH change")
            equity = _finite_number(report[f"delta_{family}_equity"], "provider equity change")
            quadrant = report[f"equity_efficiency_quadrant_{family}"]
            require(same(delta, intervention_edeh - base_edeh) and same(equity, delta - delta_mean),
                    "Voiage DCEA change identity mismatch")
            require(quadrant in {"neutral", "win_win", "equity_tradeoff", "efficiency_tradeoff", "lose_lose"},
                    "unknown upstream quadrant")
            target.append({
                "baseline_edeh": base_edeh, "strategy_edeh": intervention_edeh,
                "delta_edeh": delta, "delta_equity": equity, "delta_mean": delta_mean,
                "upstream_quadrant": quadrant,
            })
    return atk, kolm


def compute_dcea_atkinson_kolm(
    *,
    strata: list[dict[str, Any]],
    baseline_health: list[float],
    strategy_outcomes: dict[str, list[float]],
    atkinson_epsilons: list[float] | None = None,
    kolm_alphas: list[float] | None = None,
    evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Translate the native Atkinson and Kolm grid into Australian policy comparisons."""
    require(
        isinstance(strata, list) and len(strata) >= 2,
        "at least two equity strata required",
    )
    n_strata = len(strata)
    stratum_ids: list[str] = []
    raw_weights: list[float] = []
    for item in strata:
        require(isinstance(item, dict), "stratum entry must be an object")
        # This provider has no separate approval channel for protected equity strata.
        require(not _care_governed(item), "CARE hold on protected DCEA strata")
        sid = str(item.get("stratum_id", "")).strip()
        require(
            bool(sid) and sid not in stratum_ids, f"unique stratum_id required: {sid!r}"
        )
        stratum_ids.append(sid)
        w = _finite_number(item.get("population_share"), f"population_share[{sid}]")
        require(w > 0.0, f"population_share must be positive: {sid}")
        raw_weights.append(w)
    w_total = math.fsum(raw_weights)
    require(
        math.isclose(w_total, 1.0, rel_tol=0.0, abs_tol=1e-9),
        "population_share must sum to 1",
    )
    weights = [w / w_total for w in raw_weights]

    require(
        isinstance(baseline_health, list) and len(baseline_health) == n_strata,
        "baseline_health length must match strata",
    )
    base = [_finite_number(v, "baseline_health") for v in baseline_health]
    base_mean = math.fsum(w * v for w, v in zip(weights, base, strict=True))

    require(
        isinstance(strategy_outcomes, dict) and bool(strategy_outcomes),
        "strategy_outcomes mapping required",
    )
    epsilons = (
        [0.0, 0.5, 1.0, 2.0, 5.0]
        if atkinson_epsilons is None
        else [_finite_number(e, "atkinson_epsilon") for e in atkinson_epsilons]
    )
    alphas = (
        [0.0, 0.05, 0.1, 0.25, 0.5]
        if kolm_alphas is None
        else [_finite_number(a, "kolm_alpha") for a in kolm_alphas]
    )
    require(bool(epsilons) and bool(alphas), "aversion grids must be non-empty")

    atkinson_rows: list[dict[str, Any]] = []
    kolm_rows: list[dict[str, Any]] = []
    strategy_summaries: list[dict[str, Any]] = []
    classifications: list[dict[str, Any]] = []

    prepared = {}
    for sname, raw_vals in strategy_outcomes.items():
        require(
            isinstance(sname, str) and bool(sname.strip()),
            "valid strategy name required",
        )
        require(
            isinstance(raw_vals, list) and len(raw_vals) == n_strata,
            f"strategy {sname!r} outcomes length must match strata",
        )
        vals = [_finite_number(v, f"outcome[{sname}]") for v in raw_vals]
        require(all(v > 0 for v in vals + base), "Voiage DCEA requires strictly positive health")
        prepared[sname] = vals
    require(all(v >= 0 for v in epsilons + alphas), "inequality aversion must be non-negative")
    width = max(len(epsilons), len(alphas))
    grid = [
        {"baseline_health": base, "intervention_health": values, "group_weights": weights,
         "group_labels": stratum_ids, "atkinson_epsilon": epsilons[min(i, len(epsilons)-1)],
         "kolm_alpha": alphas[min(i, len(alphas)-1)]}
        for values in prepared.values() for i in range(width)
    ]
    if evaluator is None:
        reply = _installed()("dcea_grid", {"grid": grid})
        reports = native.verified_grid(grid, reply)
    else:
        reports = [evaluator(query) for query in grid]

    for offset, (sname, vals) in enumerate(prepared.items()):
        mean_val = math.fsum(w * v for w, v in zip(weights, vals, strict=True))
        delta_mean = mean_val - base_mean
        native_atk, native_kolm = _voiage_dcea_metrics(
            reports[offset*width:(offset+1)*width], baseline=base, intervention=vals, labels=stratum_ids,
            weights=weights, epsilons=epsilons, alphas=alphas,
        )

        for family, grid_values, metrics, rows in (
                ("atkinson", epsilons, native_atk, atkinson_rows), ("kolm", alphas, native_kolm, kolm_rows)):
            for aversion, pair in zip(grid_values, metrics, strict=True):
                quadrant = _equity_efficiency_quadrant(delta_mean, pair["delta_equity"])
                rows.append({
                    "strategy": sname, "family": family, "aversion_parameter": aversion,
                    "baseline_edeh": round(pair["baseline_edeh"], 6),
                    "strategy_edeh": pair["strategy_edeh"],
                    "delta_mean_nhb": round(delta_mean, 6),
                    "delta_edeh": round(pair["delta_edeh"], 6),
                    "delta_equity_impact": round(pair["delta_equity"], 6),
                    "quadrant": quadrant, "epistemic_class": "modelled_scenario",
                })
                classifications.append({
                    "strategy": sname, "family": family, "aversion_parameter": aversion,
                    "upstream_quadrant": pair["upstream_quadrant"], "local_quadrant": quadrant,
                })
        atk_points = atkinson_rows[-len(epsilons):]
        kolm_points = kolm_rows[-len(alphas):]
        atk_max = max(atk_points, key=lambda r: r["aversion_parameter"])
        kolm_max = max(kolm_points, key=lambda r: r["aversion_parameter"])
        strategy_summaries.append(
            {
                "strategy": sname,
                "mean_outcome": round(mean_val, 6),
                "delta_mean_nhb": round(delta_mean, 6),
                "atkinson_max_aversion_delta_edeh": atk_max["delta_edeh"],
                "atkinson_max_aversion_quadrant": atk_max["quadrant"],
                "kolm_max_aversion_delta_edeh": kolm_max["delta_edeh"],
                "kolm_max_aversion_quadrant": kolm_max["quadrant"],
            }
        )

    best_by_atkinson = {
        str(eps): max(
            (r for r in atkinson_rows if r["aversion_parameter"] == eps),
            key=lambda r: (r["strategy_edeh"], r["strategy"]),
        )["strategy"]
        for eps in epsilons
    }
    best_by_kolm = {
        str(alpha): max(
            (r for r in kolm_rows if r["aversion_parameter"] == alpha),
            key=lambda r: (r["strategy_edeh"], r["strategy"]),
        )["strategy"]
        for alpha in alphas
    }

    # Resolve exact ties by strategy name. Round only the display fields.
    for row in atkinson_rows + kolm_rows:
        row["strategy_edeh"] = round(row["strategy_edeh"], 6)

    return {
        "analysis_type": "dcea_atkinson_kolm",
        "strata": [
            {
                "stratum_id": stratum_ids[i],
                "label": str(strata[i].get("label", stratum_ids[i])),
                "population_share": weights[i],
                "baseline_health": base[i],
            }
            for i in range(n_strata)
        ],
        "baseline_mean_health": round(base_mean, 6),
        "atkinson_epsilons": epsilons,
        "kolm_alphas": alphas,
        "strategy_summaries": strategy_summaries,
        "atkinson_plane": atkinson_rows,
        "kolm_plane": kolm_rows,
        "optimal_strategy_by_atkinson_epsilon": best_by_atkinson,
        "optimal_strategy_by_kolm_alpha": best_by_kolm,
        "voiage_execution": {"mode": "explicit_voiage_evaluator",
                             "upstream_classifications": classifications},
        **EPISTEMIC_GUARDRAILS,
    }


def build_default_au_scenario(
    *, n_samples: int = 256, seed: int = 20261222
) -> dict[str, Any]:
    """Build deterministic bounded Australian scenario inputs for offline verification."""
    require(type(n_samples) is int and n_samples >= 32, "n_samples must be int >= 32")
    rng = random.Random(seed)
    strategies = [lever["id"] for lever in POLICY_LEVERS_AU]

    # Sample bounded prior parameters mapped to unmet TRACK-07..13 gates
    params: dict[str, list[float]] = {g["parameter"]: [] for g in UNMET_GATE_CATALOG}
    nb_2d: list[list[float]] = []
    nb_3d: list[list[list[float]]] = []

    for _ in range(n_samples):
        eff = rng.gauss(0.14, 0.08)  # connectivity_health_effect (TRACK-11)
        lag = rng.uniform(0.0, 2.0)  # commissioning_timing_lag years (TRACK-08)
        util = rng.gauss(0.08, 0.03)  # eq5d_utility_weight (TRACK-11)
        outage = rng.gauss(1.0, 0.35)  # disaster_outage_duration_scale (TRACK-12)
        indoor = rng.gauss(14.0, 4.5)  # indoor_entry_loss_db (TRACK-13)
        cov_bias = rng.gauss(0.15, 0.08)  # coverage_mismatch_bias (TRACK-07)
        wf = rng.gauss(0.85, 0.15)  # workforce_capacity_multiplier (TRACK-09)
        cost_m = rng.gauss(1.0, 0.20)  # resource_cost_multiplier (TRACK-11)

        params["connectivity_health_effect"].append(eff)
        params["commissioning_timing_lag"].append(lag)
        params["eq5d_utility_weight"].append(util)
        params["disaster_outage_duration_scale"].append(outage)
        params["indoor_entry_loss_db"].append(indoor)
        params["coverage_mismatch_bias"].append(cov_bias)
        params["workforce_capacity_multiplier"].append(wf)
        params["resource_cost_multiplier"].append(cost_m)

        # Modelled per-person net monetary benefit (AUD, scenario-only) across 5 AU levers
        # Perspectives: [0] State HHS, [1] Commonwealth fiscal, [2] Societal AU
        nb_mbsp_state = 180.0 * eff * wf + 55.0 * util * 10.0 - 20.0 * lag
        nb_mbsp_cwlth = 110.0 * eff * wf - 85.0 * cost_m - 25.0 * cov_bias - 18.0 * lag
        nb_mbsp_soc = nb_mbsp_state + 0.65 * nb_mbsp_cwlth + 30.0 * (1.0 - cov_bias)

        nb_mnhp_state = 140.0 * outage * util * 10.0 + 45.0 * eff - 12.0 * lag
        nb_mnhp_cwlth = 65.0 * outage - 78.0 * cost_m - 10.0 * lag
        nb_mnhp_soc = nb_mnhp_state + 0.70 * nb_mnhp_cwlth + 40.0 * outage

        nb_uomo_state = 135.0 * eff * wf - 3.8 * indoor + 40.0 * outage
        nb_uomo_cwlth = 125.0 * eff - 28.0 * cost_m - 3.2 * indoor + 25.0 * outage
        nb_uomo_soc = nb_uomo_state + 0.80 * nb_uomo_cwlth - 1.5 * indoor

        nb_wifi_state = 120.0 * eff * wf + 2.5 * indoor + 35.0 * util * 10.0
        nb_wifi_cwlth = 95.0 * eff - 42.0 * cost_m + 1.8 * indoor
        nb_wifi_soc = nb_wifi_state + 0.75 * nb_wifi_cwlth + 2.0 * indoor

        nb_dh_state = 155.0 * eff * wf + 65.0 * util * 10.0
        nb_dh_cwlth = 125.0 * eff * wf - 22.0 * cost_m + 20.0 * util * 10.0
        nb_dh_soc = nb_dh_state + 0.80 * nb_dh_cwlth + 25.0 * wf

        nb_2d.append([nb_mbsp_soc, nb_mnhp_soc, nb_uomo_soc, nb_wifi_soc, nb_dh_soc])
        nb_3d.append(
            [
                [nb_mbsp_state, nb_mbsp_cwlth, nb_mbsp_soc],
                [nb_mnhp_state, nb_mnhp_cwlth, nb_mnhp_soc],
                [nb_uomo_state, nb_uomo_cwlth, nb_uomo_soc],
                [nb_wifi_state, nb_wifi_cwlth, nb_wifi_soc],
                [nb_dh_state, nb_dh_cwlth, nb_dh_soc],
            ]
        )

    # Exact finite VOH across 4 Australian MMM / IRSD / SA3 strata
    voh_subgroups = [
        {
            "subgroup_id": "MMM1_IRSD_HIGH",
            "label": "Major Cities (MMM1) - Higher IRSD",
            "geography_type": "SA3",
            "weight": 0.45,
            "eligible_action_ids": strategies,
        },
        {
            "subgroup_id": "MMM2_3_REGIONAL",
            "label": "Regional Centres (MMM2-3) - Mid IRSD",
            "geography_type": "SA3",
            "weight": 0.28,
            "eligible_action_ids": strategies,
        },
        {
            "subgroup_id": "MMM4_5_RURAL",
            "label": "Rural Towns (MMM4-5) - Lower IRSD",
            "geography_type": "SA3",
            "weight": 0.17,
            "eligible_action_ids": strategies,
        },
        {
            "subgroup_id": "MMM6_7_REMOTE",
            "label": "Remote / Very Remote (MMM6-7) - Low IRSD / Cyclone-Exposed",
            "geography_type": "SA3",
            "weight": 0.10,
            "eligible_action_ids": strategies,
        },
    ]
    voh_states = [
        {
            "state_id": "baseline_cyclone_moderate_indoor_loss",
            "probability": 0.55,
            "subgroup_action_values": {
                "MMM1_IRSD_HIGH": {
                    "mbsp_macro_towers": 25.0,
                    "mnhp_hardening": 30.0,
                    "uomo_leo_d2d": 35.0,
                    "remote_community_wifi": 20.0,
                    "digital_health_equity_supports": 85.0,
                },
                "MMM2_3_REGIONAL": {
                    "mbsp_macro_towers": 65.0,
                    "mnhp_hardening": 72.0,
                    "uomo_leo_d2d": 68.0,
                    "remote_community_wifi": 55.0,
                    "digital_health_equity_supports": 78.0,
                },
                "MMM4_5_RURAL": {
                    "mbsp_macro_towers": 95.0,
                    "mnhp_hardening": 110.0,
                    "uomo_leo_d2d": 92.0,
                    "remote_community_wifi": 102.0,
                    "digital_health_equity_supports": 88.0,
                },
                "MMM6_7_REMOTE": {
                    "mbsp_macro_towers": 120.0,
                    "mnhp_hardening": 155.0,
                    "uomo_leo_d2d": 105.0,
                    "remote_community_wifi": 168.0,
                    "digital_health_equity_supports": 132.0,
                },
            },
        },
        {
            "state_id": "severe_disaster_high_indoor_attenuation",
            "probability": 0.45,
            "subgroup_action_values": {
                "MMM1_IRSD_HIGH": {
                    "mbsp_macro_towers": 20.0,
                    "mnhp_hardening": 42.0,
                    "uomo_leo_d2d": 28.0,
                    "remote_community_wifi": 24.0,
                    "digital_health_equity_supports": 80.0,
                },
                "MMM2_3_REGIONAL": {
                    "mbsp_macro_towers": 58.0,
                    "mnhp_hardening": 105.0,
                    "uomo_leo_d2d": 54.0,
                    "remote_community_wifi": 74.0,
                    "digital_health_equity_supports": 76.0,
                },
                "MMM4_5_RURAL": {
                    "mbsp_macro_towers": 88.0,
                    "mnhp_hardening": 162.0,
                    "uomo_leo_d2d": 70.0,
                    "remote_community_wifi": 138.0,
                    "digital_health_equity_supports": 90.0,
                },
                "MMM6_7_REMOTE": {
                    "mbsp_macro_towers": 110.0,
                    "mnhp_hardening": 230.0,
                    "uomo_leo_d2d": 76.0,
                    "remote_community_wifi": 205.0,
                    "digital_health_equity_supports": 140.0,
                },
            },
        },
    ]

    # DCEA quality-adjusted life expectancy / scenario health distribution across 4 AU strata
    dcea_strata = [
        {
            "stratum_id": "IRSD_Q1_REMOTE",
            "label": "IRSD Q1 (Most Disadvantaged / Remote)",
            "population_share": 0.20,
        },
        {
            "stratum_id": "IRSD_Q2_RURAL",
            "label": "IRSD Q2 (Outer Regional / Rural)",
            "population_share": 0.25,
        },
        {
            "stratum_id": "IRSD_Q3_4_REGIONAL",
            "label": "IRSD Q3-Q4 (Inner Regional / Suburban)",
            "population_share": 0.30,
        },
        {
            "stratum_id": "IRSD_Q5_METRO",
            "label": "IRSD Q5 (Least Disadvantaged / Metro)",
            "population_share": 0.25,
        },
    ]
    dcea_baseline = [62.0, 66.5, 70.5, 74.5]
    dcea_outcomes = {
        "mbsp_macro_towers": [62.45, 67.15, 70.85, 74.55],
        "mnhp_hardening": [62.85, 67.10, 70.70, 74.50],
        "uomo_leo_d2d": [62.35, 66.95, 71.10, 74.95],
        "remote_community_wifi": [63.10, 67.05, 70.60, 74.50],
        "digital_health_equity_supports": [63.25, 67.25, 70.75, 74.55],
    }

    scenario = {
        "scenario_id": "au-public-data-frontier-scenario-v1",
        "seed": seed,
        "n_samples": n_samples,
        "population": 286_008.0,  # FNQ 6-SA3 usual residents baseline (docs/continuation-20261218.md)
        "time_horizon_years": 10.0,
        "discount_rate": 0.05,
        "strategy_names": strategies,
        "nb_2d": nb_2d,
        "nb_3d": nb_3d,
        "parameter_samples": params,
        "gate_definitions": list(UNMET_GATE_CATALOG),
        "perspectives": list(AUSTRALIAN_PERSPECTIVES),
        "voh_subgroups": voh_subgroups,
        "voh_states": voh_states,
        "dcea_strata": dcea_strata,
        "dcea_baseline_health": dcea_baseline,
        "dcea_strategy_outcomes": dcea_outcomes,
    }
    scenario["voh_specification"] = _synthetic_voh_specification(scenario)
    return scenario


TABLE_NAMES = ("blocker_bounty", "vop_directional_regret", "voh_subgroups", "dcea_equity_efficiency_plane")


def _fresh_output(path: Path) -> Path:
    path = path.parent.resolve() / path.name
    require(path.name not in {"", ".."} and not path.is_symlink() and not path.exists(),
            f"refusing existing output: {path}")
    for parent in path.parents:
        if parent.exists() or parent.is_symlink():
            require(parent.is_dir(), f"invalid output directory: {parent}")
            break
    return path


def _validate_parquet_targets(
    parquet_dir: Path, tables: dict[str, list[dict[str, Any]]]
) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    """Validate table identifiers and output path containment before any export."""
    require(not parquet_dir.is_symlink(), "refusing symlink Parquet directory")
    resolved_root = parquet_dir.resolve()
    plan: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for table_id, rows in sorted(tables.items()):
        require(
            isinstance(table_id, str)
            and SAFE_TABLE_ID_RE.fullmatch(table_id) is not None,
            f"unsafe parquet table identifier: {table_id!r}",
        )
        dest = _fresh_output(resolved_root / f"{table_id}.parquet")
        require(dest.parent == resolved_root, f"invalid parquet destination: {table_id!r}")
        plan.append((table_id, dest, rows))
    return plan


def write_optional_parquet(
    parquet_dir: Path,
    tables: dict[str, list[dict[str, Any]]],
    *,
    extra_metadata: dict[bytes, bytes] | None = None,
) -> list[str]:
    """Export canonical decision-analytics tables to Arrow/Parquet if pyarrow is available."""
    plan = _validate_parquet_targets(parquet_dir, tables)
    import pyarrow as pa
    import pyarrow.parquet as pq

    parquet_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for table_id, dest, rows in plan:
        table = pa.Table.from_pylist(rows)
        metadata = dict(table.schema.metadata or {})
        metadata.update(
            {
                b"digitalequity.slice_id": b"TRACK-17-PR-2",
                b"digitalequity.epistemic_class": b"modelled_scenario",
                b"digitalequity.publication_authorised": b"false",
                b"digitalequity.scientific_admission": b"false",
                b"digitalequity.track_11_economic_status": b"not_estimable",
                b"digitalequity.track_11_causal_status": b"not_estimable",
            }
        )
        if table_id == "vop_directional_regret":
            metadata[b"digitalequity.reference_revision"] = PAYER_REFERENCE.encode()
        else:
            metadata[b"digitalequity.voiage_revision"] = VOIAGE_PINNED_REVISION.encode()
        if extra_metadata:
            require(not metadata.keys() & extra_metadata.keys(), "conflicting table metadata")
            metadata.update(extra_metadata)
        with dest.open("xb") as stream:
            pq.write_table(table.replace_schema_metadata(metadata), stream)
        written.append(str(dest))
    return written


def run_decision_analytics_bundle(
    scenario: dict[str, Any],
    *,
    parquet_dir: Path | None = None,
    dcea_evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    voh_evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    voh_specification: dict[str, Any] | None = None,
    evppi_evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    evppi_capture_fractions: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Execute the full TRACK-17-PR-2 Blocker-Bounty, VOP, VOH, and DCEA bundle."""
    require((evppi_evaluator is None) == (evppi_capture_fractions is None),
            "an injected gate evaluator and its capture assumptions must be supplied together")
    require((voh_evaluator is None) == (voh_specification is None),
            "an injected finite evaluator and specification must be supplied together")
    require(parquet_dir is None or (evppi_evaluator is None and voh_evaluator is None and dcea_evaluator is None),
            "Parquet output requires all installed evaluators")
    if voh_evaluator is None:
        voh_specification = scenario.get("voh_specification")
        require(isinstance(voh_specification, dict), "a finite VOH specification is required")
    if evppi_evaluator is None:
        evppi_capture_fractions = scenario.get("evppi_capture_fractions")
        if evppi_capture_fractions is None:
            evppi_capture_fractions = _captures(scenario["gate_definitions"])
    bounty = compute_blocker_bounty(
        nb_matrix=scenario["nb_2d"],
        strategy_names=scenario["strategy_names"],
        parameter_samples=scenario["parameter_samples"],
        gate_definitions=scenario["gate_definitions"],
        population=scenario["population"],
        time_horizon_years=scenario["time_horizon_years"],
        discount_rate=scenario.get("discount_rate", 0.05),
        evaluator=evppi_evaluator, capture_fractions=evppi_capture_fractions,
    )
    vop = compute_value_of_perspective(
        net_benefits_3d=scenario["nb_3d"],
        strategy_names=scenario["strategy_names"],
        perspectives=scenario["perspectives"],
        perspective_weights=scenario.get("perspective_weights"),
        reference_perspective=scenario.get(
            "reference_perspective", "state_hhs_healthcare"
        ),
    )
    voh = compute_value_of_heterogeneity(
        subgroups=scenario["voh_subgroups"],
        states=scenario["voh_states"],
        care_governance_receipt=scenario.get("care_governance_receipt"),
        evaluator=voh_evaluator, specification=voh_specification,
    )
    dcea = compute_dcea_atkinson_kolm(
        strata=scenario["dcea_strata"],
        baseline_health=scenario["dcea_baseline_health"],
        strategy_outcomes=scenario["dcea_strategy_outcomes"],
        atkinson_epsilons=scenario.get("atkinson_epsilons"),
        kolm_alphas=scenario.get("kolm_alphas"),
        evaluator=dcea_evaluator,
    )

    parquet_files: list[str] = []
    if parquet_dir is not None:
        tables = {
            "blocker_bounty": [
                {
                    "bounty_rank": r["bounty_rank"],
                    "gate_id": r["gate_id"],
                    "track_id": r["track_id"],
                    "evppi_population_aud": r["evppi_population_aud"],
                    "expected_evppi_capture_fraction": r["expected_evppi_capture_fraction"],
                    "heuristic_study_value_population_aud": r["heuristic_study_value_population_aud"],
                    "heuristic_enbs_aud": r["heuristic_enbs_aud"],
                    "evsi_population_aud": r["evsi_population_aud"],
                    "study_cost_aud": r["study_cost_aud"],
                    "enbs_aud": r["enbs_aud"],
                    "epistemic_class": r["epistemic_class"],
                }
                for r in bounty["blocker_bounty_table"]
            ],
            "vop_directional_regret": vop["directional_regret_rows"],
            "voh_subgroups": voh["subgroups"],
            "dcea_equity_efficiency_plane": dcea["atkinson_plane"] + dcea["kolm_plane"],
        }
        require(tuple(tables) == TABLE_NAMES, "Parquet inventory differs from output plan")
        care_meta = {
            b"digitalequity.care_first_nations_strata_present": (
                b"true"
                if voh["care_safeguards"]["first_nations_strata_present"]
                else b"false"
            ),
            b"digitalequity.care_governance_receipt_supplied": (
                b"true"
                if voh["care_safeguards"]["care_governance_receipt_supplied"]
                else b"false"
            ),
            b"digitalequity.care_public_promotion_hold": (
                b"true" if voh["care_safeguards"]["public_promotion_hold"] else b"false"
            ),
        }
        parquet_files = write_optional_parquet(
            parquet_dir, tables, extra_metadata=care_meta
        )

    payload = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-17-PR-2",
        "scenario_id": str(scenario.get("scenario_id", "custom-scenario")),
        "offline": True,
        "blocker_bounty": bounty,
        "value_of_perspective": vop,
        "value_of_heterogeneity": voh,
        "dcea_atkinson_kolm": dcea,
        "parquet_outputs": parquet_files,
        "scientific_admission": False, "publication_authorised": False,
        **EPISTEMIC_GUARDRAILS,
    }
    digest_bytes = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    payload["bundle_sha256"] = hashlib.sha256(digest_bytes).hexdigest()
    return payload


def _synthetic_voh_specification(scenario):
    """Bind the exact finite scenario and avoid inheriting clinical study metadata."""
    groups = scenario["voh_subgroups"]
    actions = sorted({a for g in groups for a in g["eligible_action_ids"]})
    return {
        "schema_version": "1.0.0", "analysis_id": "stage-b-au-synthetic-voh",
        "analysis_type": "heterogeneity_value_decomposition", "method_maturity": "experimental",
        "objective": {"direction": "maximize", "value_unit": "net-monetary-benefit-per-person",
                      "population_basis": "synthetic Australian subgroups",
                      "horizon_basis": "one illustrative decision horizon",
                      "discount_basis": "already discounted"},
        "subgroup_specification": {
            "specification_id": "synthetic-au-geographic-partition",
            "covariates": ["illustrative geography", "illustrative deprivation"],
            "selection_policy": "fixed synthetic fixture",
            "multiplicity_policy": "single fixed partition",
            "fairness_constraints": "fixture eligibility only",
            "privacy_constraints": "synthetic aggregate finite fixture",
        },
        "actions": [{"action_id": aid, "label": aid} for aid in actions],
        "subgroups": [{key: group[key] for key in ("subgroup_id", "label", "weight", "eligible_action_ids")}
                      for group in groups],
        "states": scenario["voh_states"], "sample_information": None,
        "tolerances": {"probability_sum": 1e-12, "absolute_tie": 1e-12, "relative_tie": 1e-12},
        "estimator_assurance": {"estimator": "exact_enumeration", "candidate_space_complete": True,
                                "model_revision": "synthetic-au-finite-voh-v1"},
        "provenance": {"subgroup_source": "synthetic AU scenario", "effect_source": "synthetic finite values",
                       "research_model_source": "not applicable to finite VOH",
                       "software_version": "voiage experimental contract v1"},
    }


def run_voiage_scenario(root: Path, capture_fraction: float) -> dict[str, Any]:
    """Record individual exchanges for the fixed synthetic fixture."""
    fraction = _finite_number(capture_fraction, "EVPPI capture fraction")
    require(0 <= fraction <= 1, "EVPPI capture fraction outside [0, 1]")
    scenario = build_default_au_scenario()
    call = native.evaluator(root)
    exchanges = []

    def evaluate(method, request):
        requested = native.digest(request)
        result = call(method, request)
        require(native.digest(request) == requested, "changed Voiage request")
        exchanges.append({"method": method, "input_sha256": requested, "result_sha256": native.digest(result)})
        return result

    report = run_decision_analytics_bundle(
        scenario, evppi_evaluator=lambda req: evaluate("evppi", req),
        evppi_capture_fractions={g["gate_id"]: fraction for g in scenario["gate_definitions"]},
        voh_evaluator=lambda req: evaluate("voh", req),
        voh_specification=_synthetic_voh_specification(scenario),
        dcea_evaluator=lambda req: evaluate("dcea", req),
    )
    # Five strategies and five paired inequality-aversion settings require 25 calls.
    require(tuple(row["method"] for row in exchanges) == ("evppi", "voh") + ("dcea",) * 25,
            "incomplete Voiage execution")
    del report["bundle_sha256"]
    report["voiage_pinned_revision"] = native.PIN
    for name in ("blocker_bounty", "value_of_heterogeneity", "dcea_atkinson_kolm"):
        require(report[name]["voiage_execution"]["mode"] == "explicit_voiage_evaluator",
                "missing explicit Voiage result")
        report[name]["voiage_pinned_revision"] = native.PIN
    report.update(
        voiage_execution={"runtime": dict(native.RUNTIME), "methods": list(native.METHODS),
                          "exchanges": exchanges,
                          "scope": "synthetic_default_au_only", "evppi_capture_fraction": fraction,
                          "formal_evsi_qualified": False, "native_parquet_qualified": False},
        scientific_admission=False, publication_authorised=False,
    )
    report["bundle_sha256"] = native.digest(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--offline",
        action="store_true",
        required=True,
        help="require offline execution",
    )
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument(
        "--default-au-scenario",
        action="store_true",
        help="run deterministic bounded Australian public-data frontier scenario",
    )
    src_group.add_argument(
        "--scenario",
        type=Path,
        help="path to strict JSON scenario definition",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="optional path to write strict JSON decision-analytics report",
    )
    parser.add_argument(
        "--parquet-dir",
        type=Path,
        help="optional external directory for Arrow/Parquet table exports",
    )
    parser.add_argument("--voiage-root", type=Path, help="trusted locked Voiage checkout for the default scenario")
    parser.add_argument("--evppi-capture-fraction", type=float,
                        help="explicit heuristic capture share for every evidence gate")
    args = parser.parse_args(argv)
    try:
        if args.output is not None:
            args.output = _fresh_output(args.output)
        if args.parquet_dir is not None:
            files = _validate_parquet_targets(args.parquet_dir, {name: [] for name in TABLE_NAMES})
            if args.output is not None:
                for _, path, _ in files:
                    require(not (path.is_relative_to(args.output) or args.output.is_relative_to(path)),
                            "JSON and Parquet output paths overlap")
        direct = args.voiage_root is not None
        require(direct == (args.evppi_capture_fraction is not None),
                "supply --voiage-root and --evppi-capture-fraction together")
        if direct:
            require(args.default_au_scenario and args.parquet_dir is None,
                    "Voiage supports the default scenario and JSON only")
            require(0 <= args.evppi_capture_fraction <= 1, "EVPPI capture fraction outside [0, 1]")
            report = run_voiage_scenario(args.voiage_root, args.evppi_capture_fraction)
        elif args.default_au_scenario:
            scenario = build_default_au_scenario()
        else:
            scenario = _strict_json_loads(args.scenario.read_bytes())
            require(isinstance(scenario, dict), "scenario JSON must be an object")
        if not direct:
            report = run_decision_analytics_bundle(scenario, parquet_dir=args.parquet_dir)
        encoded = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as output:
                output.write(encoded)
        else:
            sys.stdout.write(encoded)
    except (ValueError, TypeError, KeyError, OSError, ImportError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
