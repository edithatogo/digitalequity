# SPDX-License-Identifier: Apache-2.0
"""TRACK-23-PR-3: N-k network percolation and dynamic/robust VOI.

Pure-stdlib, deterministic, Australia-only (AU) module tagged
``modelled_scenario``. Preserves TRACK-11 holds and links credal payoff
bounds into minimax-regret and staged value-of-information analysis.
"""

from __future__ import annotations

import math
from itertools import combinations
from typing import Any

GEOGRAPHY = "Australia"
SLICE_ID = "TRACK-23-PR-3"
EPISTEMIC_CLASS = "modelled_scenario"
TRACK_11_STATUS = "not_estimable"
INFRA_LAYERS = ("power", "backhaul", "mnhp_battery", "road")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _cascade_failure(
    nodes: dict[str, dict[str, Any]],
    edges: list[tuple[str, str, str]],
    initial_failed: set[str],
) -> list[list[str]]:
    """Propagate multi-layer dependency failures wave by wave.

    Each edge is ``(provider, dependent, layer)``. A surviving node fails in
    the next wave if it has at least one provider in a layer and ALL providers
    in that layer have failed.
    """
    providers: dict[str, dict[str, set[str]]] = {}
    for src, dst, layer in edges:
        providers.setdefault(dst, {}).setdefault(layer, set()).add(src)

    failed = set(initial_failed)
    waves: list[list[str]] = [sorted(initial_failed)] if initial_failed else []
    while True:
        newly_failed: list[str] = []
        for nid in sorted(nodes):
            if nid in failed:
                continue
            by_layer = providers.get(nid, {})
            if any(srcs and srcs.issubset(failed) for srcs in by_layer.values()):
                newly_failed.append(nid)
        if not newly_failed:
            break
        failed.update(newly_failed)
        waves.append(newly_failed)
    return waves


def nk_percolation(
    nodes: list[dict[str, Any]],
    edges: list[tuple[str, str, str]],
    *,
    failed_nodes: tuple[str, ...] = (),
    k_max: int = 1,
) -> dict[str, Any]:
    """Run deterministic N-k cascading percolation across infrastructure layers."""
    _require(bool(nodes), "nodes must be non-empty")
    _require(k_max >= 0, "k_max must be >= 0")
    node_map = {str(n["node_id"]): n for n in nodes}
    _require(len(node_map) == len(nodes), "duplicate node_id")
    for src, dst, layer in edges:
        _require(src in node_map and dst in node_map, "edge references unknown node")
        _require(layer in INFRA_LAYERS, f"unknown layer {layer}")
    init_set = set(failed_nodes)
    _require(init_set.issubset(node_map), "failed_nodes contains unknown node")

    waves = _cascade_failure(node_map, edges, init_set)
    failed_all = {nid for wave in waves for nid in wave}
    surviving = len(node_map) - len(failed_all)

    # Worst-case N-k contingency screening over combinations of size 1..k_max.
    worst_contingency: dict[str, Any] | None = None
    for k in range(1, min(k_max, len(node_map)) + 1):
        for combo in combinations(sorted(node_map), k):
            c_waves = _cascade_failure(node_map, edges, set(combo))
            c_failed = sum(len(w) for w in c_waves)
            c_surv = (len(node_map) - c_failed) / len(node_map)
            if (
                worst_contingency is None
                or c_surv < worst_contingency["survival_fraction"]
            ):
                worst_contingency = {
                    "k": k,
                    "initial_failures": list(combo),
                    "total_failed": c_failed,
                    "survival_fraction": c_surv,
                }

    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "total_nodes": len(node_map),
        "failed_nodes": sorted(failed_all),
        "surviving_nodes": surviving,
        "survival_fraction": surviving / len(node_map),
        "cascade_waves": waves,
        "worst_case_nk": worst_contingency,
    }


def minimax_regret_decision(
    payoff_bounds: dict[str, dict[str, tuple[float, float]]],
) -> dict[str, Any]:
    """Select the minimax-regret strategy from credal interval payoff bounds.

    ``payoff_bounds`` maps ``strategy -> {scenario: (low, high)}`` (e.g. from
    ``paignia`` credal payoff hulls). Worst-case regret for strategy ``s`` in
    scenario ``w`` is ``max_{s' != s} high(s', w) - low(s, w)``, clamped >= 0.
    """
    _require(len(payoff_bounds) >= 2, "at least two strategies are required")
    strategies = sorted(payoff_bounds)
    scenarios = sorted(payoff_bounds[strategies[0]])
    _require(bool(scenarios), "at least one scenario is required")
    for s in strategies:
        _require(set(payoff_bounds[s]) == set(scenarios), "scenario mismatch")
        for w in scenarios:
            lo, hi = payoff_bounds[s][w]
            _require(
                math.isfinite(lo) and math.isfinite(hi) and lo <= hi, "invalid bounds"
            )

    max_regrets: dict[str, float] = {}
    for s in strategies:
        worst = 0.0
        for w in scenarios:
            best_other_hi = max(payoff_bounds[o][w][1] for o in strategies if o != s)
            regret = max(0.0, best_other_hi - payoff_bounds[s][w][0])
            worst = max(worst, regret)
        max_regrets[s] = worst

    chosen = min(strategies, key=lambda s: (max_regrets[s], s))
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "criterion": "minimax_regret",
        "recommended_strategy": chosen,
        "minimax_regret": max_regrets[chosen],
        "max_regret_by_strategy": max_regrets,
    }


def staged_evsi(
    stage_values: list[float],
    stage_costs: list[float],
    *,
    discount_rate: float = 0.05,
) -> dict[str, Any]:
    """Compute discounted multi-period heuristic staged study value net of cost.

    Labelled ``heuristic_staged_value`` to stay distinct from exact
    preposterior EVSI.
    """
    _require(
        len(stage_values) == len(stage_costs) and len(stage_values) > 0,
        "stage_values and stage_costs must be non-empty and equal length",
    )
    _require(
        discount_rate >= 0.0 and math.isfinite(discount_rate), "invalid discount_rate"
    )
    pv_value = 0.0
    pv_cost = 0.0
    stages: list[dict[str, float]] = []
    for idx, (val, cost) in enumerate(zip(stage_values, stage_costs, strict=True)):
        _require(val >= 0.0 and cost >= 0.0, "stage values/costs must be non-negative")
        df = math.exp(-idx * math.log1p(discount_rate))
        pv_v = val * df
        pv_c = cost * df
        pv_value += pv_v
        pv_cost += pv_c
        stages.append(
            {
                "stage": float(idx),
                "discount_factor": df,
                "pv_value": pv_v,
                "pv_cost": pv_c,
                "pv_net": pv_v - pv_c,
            }
        )
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "metric": "heuristic_staged_value",
        "discount_rate": discount_rate,
        "pv_value": pv_value,
        "pv_cost": pv_cost,
        "pv_net": pv_value - pv_cost,
        "proceed": pv_value > pv_cost,
        "stages": stages,
    }


def run_percolation_robust_voi_pipeline() -> dict[str, Any]:
    """Run deterministic synthetic AU benchmark for TRACK-23-PR-3."""
    nodes = [
        {"node_id": "substation_a", "layer": "power"},
        {"node_id": "tower_1", "layer": "backhaul"},
        {"node_id": "battery_1", "layer": "mnhp_battery"},
        {"node_id": "clinic_1", "layer": "road"},
    ]
    edges = [
        ("substation_a", "tower_1", "power"),
        ("battery_1", "tower_1", "mnhp_battery"),
        ("tower_1", "clinic_1", "backhaul"),
    ]
    perc = nk_percolation(nodes, edges, failed_nodes=("substation_a",), k_max=2)
    rob = minimax_regret_decision(
        {
            "status_quo": {"baseline": (10.0, 12.0), "cyclone": (2.0, 5.0)},
            "battery_hardening": {"baseline": (9.0, 11.5), "cyclone": (8.0, 10.5)},
            "satellite_backhaul": {"baseline": (8.5, 11.0), "cyclone": (9.0, 11.0)},
        }
    )
    voi = staged_evsi([12.0, 18.0], [4.0, 5.0], discount_rate=0.05)
    return {
        "slice_id": SLICE_ID,
        "epistemic_class": EPISTEMIC_CLASS,
        "geography": GEOGRAPHY,
        "track_11_causal_status": TRACK_11_STATUS,
        "emails_sent": 0,
        "standalone_mchs_dependency": None,
        "percolation": perc,
        "robust_decision": rob,
        "staged_voi": voi,
    }
