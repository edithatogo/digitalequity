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
    # Count live supplies independently in each dependency layer.
    # A failed supply is processed once. Propagation advances one wave at a time.
    remaining = {}
    targets = {key: [] for key in nodes}
    for src, dst, layer in edges:
        key = dst, layer
        remaining[key] = remaining.get(key, 0) + 1
        targets[src].append(key)
    failed = set(initial_failed)
    wave = failed.copy()
    waves = []
    while wave:
        waves.append(sorted(wave))
        next_wave = set()
        for src in wave:
            for key in targets[src]:
                remaining[key] -= 1
                if remaining[key] == 0 and key[0] not in failed:
                    next_wave.add(key[0])
        failed.update(next_wave)
        wave = next_wave
    return waves


def nk_percolation(
    nodes: list[dict[str, Any]],
    edges: list[tuple[str, str, str]],
    *,
    failed_nodes: tuple[str, ...] = (),
    k_max: int = 1,
) -> dict[str, Any]:
    """Run deterministic N-k cascading percolation across infrastructure layers."""
    from graphlib import TopologicalSorter

    _require(type(nodes) is list and nodes and all(
        type(n) is dict and type(n.get("node_id")) is str and n["node_id"].strip() == n["node_id"]
        and n["node_id"] and n.get("layer") in INFRA_LAYERS for n in nodes), "invalid node")
    node_map = {n["node_id"]: n for n in nodes}
    _require(len(node_map) == len(nodes), "duplicate node_id")
    _require(type(k_max) is int and 0 <= k_max <= len(nodes), "invalid k")
    # Reject oversized screens before running even the first contingency.
    budget = 0
    for count in range(1, k_max + 1):
        budget += math.comb(len(nodes), count)
        _require(budget <= 50_000, "exhaustive screen exceeds 50000 combinations")
    _require(type(edges) is list and all(type(e) in (tuple, list) and len(e) == 3
             and all(type(v) is str for v in e) for e in edges), "malformed dependency")
    _require(budget * (len(nodes) + len(edges)) <= 50_000_000,
             "exhaustive screen exceeds node and edge budget")
    _require(len(set(map(tuple, edges))) == len(edges), "duplicate dependency")
    ordering = TopologicalSorter()
    for src, dst, layer in edges:
        _require(src in node_map and dst in node_map and src != dst, "invalid dependency endpoints")
        _require(layer in INFRA_LAYERS, f"unknown layer {layer}")
        ordering.add(dst, src)
    ordering.prepare()  # A cycle has no grounded supply rule in this model.
    _require(type(failed_nodes) in (tuple, list) and all(type(x) is str for x in failed_nodes)
             and len(set(failed_nodes)) == len(failed_nodes), "invalid initial failure set")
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


def timed_access() -> dict[str, Any]:
    """Replay only the fixed Track 26 paths with hypothetical four-hour tower backup."""
    from collections import Counter
    from datetime import timedelta
    from hashlib import sha256
    import json

    from tools import temporal_graph as graph
    import temporal_routes as routes

    receipt = graph.pinned_source()
    nodes, edges = graph.project(graph.strict_json(graph.FIXTURE / "network.json"), receipt)
    walked = routes.walk(nodes, edges)
    digest = sha256(json.dumps(sorted(walked, key=routes.key), sort_keys=True,
                               separators=(",", ":")).encode()).hexdigest()
    _require(len(walked) == 64 and digest == routes.CELLS_SHA256
             and routes.file_sha256(routes.RECEIPT) == routes.RECEIPT_SHA256,
             "Track 26 route evidence changed")
    patterns = routes.patterns(walked)
    cases, strata = [], []
    supplies = {e["source"]: e["target"] for e in edges if e["relation"] == "requires_power"}
    batteries = {n["id"]: "battery:" + n["id"].split(":")[1] for n in nodes if n["type"] == "tower"}
    dependencies = [(src, dst, "power") for dst, src in [*supplies.items(), *batteries.items()]]
    grid_nodes = {n["id"] for n in nodes if n["type"] in {"power", "tower", "exchange"}}
    circuit = dict.fromkeys(grid_nodes.union(batteries.values()), {})

    for phase, start in routes.TIMES.items():
        live = {e["id"]: e for e in edges if e["valid_from"] <= start < e["valid_to"]}
        _require(all(e["valid_to"] > start + timedelta(hours=4) for e in live.values()),
                 "route change inside outage horizon")
        roads = {e["source"] for e in live.values()
                 if e["relation"] == "road_leg" and e["source"].startswith("road:")
                 and e["status"] == "available"}
        links = {e["id"] for e in live.values() if e["relation"] == "backhaul"}
        candidates = sorted(set(supplies.values()).union(roads, links, batteries.values()))
        _require(len(candidates) == (10 if phase == "start" else 9), "failure set changed")
        # The reference walk supplies route status and ordered edge identities.
        # The outage walk is reserved for checking the result, not for propagation.
        paths = {}
        for r in walked:
            if r["phase"] != phase or r["scenario"] != "reference":
                continue
            required = set()
            for link in r["path"].split(">") if r["path"] else ():
                edge = live[link]
                if edge["relation"] == "requires_power":
                    required.add(edge["source"])
                elif edge["relation"] == "backhaul":
                    required.add(link)
                elif edge["relation"] == "road_leg" and edge["source"].startswith("road:"):
                    required.add(edge["source"])
            paths[r["area"], r["mode"], r["clinic"]] = (routes.SYMBOL[r["status"]], required)

        for hour in (0, 3, 4):
            for k in (0, 1, 2):
                group = []
                for cut in combinations(candidates, k):
                    failed = set(cut)
                    unavailable = failed.intersection(circuit)
                    if hour >= 4:
                        unavailable.update(b for tower, b in batteries.items() if supplies[tower] in failed)
                    for wave in _cascade_failure(circuit, dependencies, unavailable):
                        failed.update(wave)
                    output = []
                    for area in routes.AREAS:
                        codes = []
                        for mode in routes.MODES:
                            for clinic in routes.CLINICS:
                                status, needed = paths[area, mode, clinic]
                                codes.append("x" if needed & failed else status)
                        output.append("".join(codes))
                    if not cut or cut == ("power:north",) and hour == 4:
                        key = phase, "north_off" if cut else "reference"
                        _require(tuple(output) == patterns[key], "Track 26 reference does not match")
                    counts = Counter("available" if "+" in code else "suppressed" if "s" in code
                                     else "unknown" if "?" in code else "blocked" for code in output)
                    group.append(counts)
                    cases.append(dict(phase=phase, hours=hour, k=k, failed=list(cut),
                                      patterns=output, area_counts=dict(counts)))
                limits = {}
                for name in ("available", "blocked", "suppressed", "unknown"):
                    values = [c[name] for c in group]
                    limits[name] = [min(values), max(values)]
                strata.append(dict(phase=phase, hours=hour, k=k, cases=len(group), range=limits))
    return dict(slice_id=SLICE_ID, geography=GEOGRAPHY, epistemic_class=EPISTEMIC_CLASS, synthetic=True,
                checked_baseline_cells=len(walked), cells_sha256=digest, battery_hours=4,
                enumerated=True, cases=cases, strata=strata, observed_outages=False,
                public_promotion_hold=True, publication_authorised=False, empirical_design_accepted=False,
                care_approval=False, economic_model_accepted=False, empirical_admission=False,
                track_11_causal_status=TRACK_11_STATUS, track_11_economic_status=TRACK_11_STATUS,
                causal_effect=None, qaly_gain=None, icer=None, emails_sent=0)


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
        ("battery_1", "tower_1", "power"),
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
