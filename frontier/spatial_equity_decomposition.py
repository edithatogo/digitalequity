# SPDX-License-Identifier: Apache-2.0
"""TRACK-23-PR-1: BYM2 spatial smoothing and equity decompositions.

Pure-stdlib, deterministic, Australia-only (AU) module tagged
``modelled_scenario``. Preserves complementary suppression without
reconstruction and enforces CARE / TRACK-11 holds.
"""

from __future__ import annotations

import math
from typing import Any

from frontier.australian_atlas import validate_care_receipt

GEOGRAPHY = "Australia"
SLICE_ID = "TRACK-23-PR-1"
EPISTEMIC_CLASS = "modelled_scenario"
TRACK_11_STATUS = "not_estimable"
HIERARCHY_LEVELS = ("SA1", "SA2", "SA3", "PHN")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _solve_linear(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Solve Ax = b via Gaussian elimination with partial pivoting."""
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        _require(abs(aug[pivot][col]) > 1e-12, "singular design matrix")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        diag = aug[col][col]
        for r in range(col + 1, n):
            factor = aug[r][col] / diag
            for c in range(col, n + 1):
                aug[r][c] -= factor * aug[col][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        val = aug[i][n] - sum(aug[i][j] * x[j] for j in range(i + 1, n))
        x[i] = val / aug[i][i]
    return x


def bym2_smooth(
    areas: list[dict[str, Any]],
    adjacency: dict[str, list[str]],
    *,
    phi: float = 0.5,
    tau: float = 1.0,
    max_iter: int = 200,
    tol: float = 1e-10,
    care_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Empirical-Bayes BYM2-style small-area smoother with suppression holds.

    Combines an unstructured random effect (shrunk toward the global rate)
    and an ICAR spatially structured effect (shrunk toward unsuppressed
    neighbours) with mixing weight ``phi in [0, 1]`` and precision ``tau > 0``.
    Suppressed areas are never reconstructed and never inform neighbours.
    """
    _require(bool(areas), "areas must be non-empty")
    _require(0.0 <= phi <= 1.0, "phi must be in [0, 1]")
    _require(tau > 0.0 and math.isfinite(tau), "tau must be finite and > 0")

    has_iloc_iare = any(
        str(a.get("geography_level", "")).upper() in {"ILOC", "IARE"} for a in areas
    )
    care_hold = has_iloc_iare and not validate_care_receipt(care_receipt)

    observed: dict[str, tuple[float, float]] = {}
    suppressed_ids: set[str] = set()
    for a in areas:
        aid = str(a["area_id"])
        is_supp = bool(a.get("suppressed")) or a.get("observed_count") is None
        if is_supp:
            suppressed_ids.add(aid)
            continue
        pop = float(a["population"])
        cnt = float(a["observed_count"])
        _require(pop > 0.0 and math.isfinite(pop), f"invalid population for {aid}")
        _require(cnt >= 0.0 and math.isfinite(cnt), f"invalid count for {aid}")
        observed[aid] = (cnt, pop)

    total_pop = sum(p for _, p in observed.values())
    total_cnt = sum(c for c, _ in observed.values())
    global_rate = total_cnt / total_pop if total_pop > 0.0 else 0.0

    # Iterative fixed-point solution for empirical-Bayes BYM2 posterior means.
    rates = {
        aid: (cnt + tau * global_rate) / (pop + tau)
        for aid, (cnt, pop) in observed.items()
    }
    iterations = 0
    for it in range(1, max_iter + 1):
        iterations = it
        max_delta = 0.0
        updated: dict[str, float] = {}
        for aid, (cnt, pop) in observed.items():
            nbrs = [n for n in adjacency.get(aid, []) if n in observed and n != aid]
            spatial_prior = (
                sum(rates[n] for n in nbrs) / len(nbrs) if nbrs else global_rate
            )
            prior_mean = phi * spatial_prior + (1.0 - phi) * global_rate
            new_rate = (cnt + tau * prior_mean) / (pop + tau)
            max_delta = max(max_delta, abs(new_rate - rates[aid]))
            updated[aid] = new_rate
        rates = updated
        if max_delta <= tol:
            break

    results: list[dict[str, Any]] = []
    for a in areas:
        aid = str(a["area_id"])
        level = str(a.get("geography_level", "SA2"))
        parent_id = a.get("parent_id")
        if aid in suppressed_ids:
            results.append(
                {
                    "area_id": aid,
                    "geography_level": level,
                    "parent_id": parent_id,
                    "suppressed": True,
                    "observed_rate": None,
                    "smoothed_rate": None,
                    "epistemic_class": "suppressed_held",
                }
            )
        else:
            cnt, pop = observed[aid]
            results.append(
                {
                    "area_id": aid,
                    "geography_level": level,
                    "parent_id": parent_id,
                    "suppressed": False,
                    "observed_rate": cnt / pop,
                    "smoothed_rate": rates[aid],
                    "population": pop,
                    "epistemic_class": EPISTEMIC_CLASS,
                }
            )

    # Parent rollup propagates suppression transitively through parent_id chains.
    parent_of = {
        str(a["area_id"]): str(a["parent_id"])
        for a in areas
        if a.get("parent_id") is not None
    }
    by_parent: dict[str, list[dict[str, Any]]] = {}
    for row in results:
        pid = row.get("parent_id")
        if pid is not None:
            by_parent.setdefault(str(pid), []).append(row)
    suppressed_parents = {
        pid
        for pid, children in by_parent.items()
        if any(r["suppressed"] for r in children)
    }
    queue = list(suppressed_parents)
    while queue:
        cur = queue.pop()
        anc = parent_of.get(cur)
        if anc is not None and anc not in suppressed_parents:
            suppressed_parents.add(anc)
            queue.append(anc)
    parent_rollups = {
        pid: {
            "suppressed": pid in suppressed_parents,
            "child_count": len(children),
            "smoothed_rate": (
                None
                if pid in suppressed_parents
                else (
                    sum(r["smoothed_rate"] * r["population"] for r in children)
                    / sum(r["population"] for r in children)
                )
            ),
        }
        for pid, children in sorted(by_parent.items())
    }

    return {
        "slice_id": SLICE_ID,
        "epistemic_class": EPISTEMIC_CLASS,
        "geography": GEOGRAPHY,
        "phi": phi,
        "tau": tau,
        "iterations": iterations,
        "global_rate": global_rate,
        "suppressed_count": len(suppressed_ids),
        "public_promotion_hold": care_hold,
        "areas": results,
        "parent_rollups": parent_rollups,
    }


def _active_strata(strata: list[dict[str, Any]]) -> list[dict[str, Any]]:
    active = [s for s in strata if not s.get("suppressed")]
    _require(len(active) >= 2, "at least two unsuppressed strata are required")
    return active


def slope_relative_inequality(strata: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute population-weighted Slope (SII) and Relative (RII) Index of Inequality.

    ``strata`` must be ordered from most disadvantaged to least disadvantaged
    with positive ``population`` and finite ``outcome``.
    """
    active = _active_strata(strata)
    pops = [float(s["population"]) for s in active]
    outcomes = [float(s["outcome"]) for s in active]
    _require(all(p > 0.0 for p in pops), "populations must be positive")
    total_pop = sum(pops)
    cum = 0.0
    ridits: list[float] = []
    for p in pops:
        ridits.append((cum + 0.5 * p) / total_pop)
        cum += p
    mean_r = sum(p * r for p, r in zip(pops, ridits, strict=True)) / total_pop
    mean_y = sum(p * y for p, y in zip(pops, outcomes, strict=True)) / total_pop
    var_r = sum(p * (r - mean_r) ** 2 for p, r in zip(pops, ridits, strict=True))
    _require(var_r > 0.0, "degenerate ridit variance")
    cov_ry = sum(
        p * (r - mean_r) * (y - mean_y)
        for p, r, y in zip(pops, ridits, outcomes, strict=True)
    )
    sii = cov_ry / var_r
    intercept = mean_y - sii * mean_r
    rii = (intercept + sii) / intercept if intercept > 0.0 else None
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "sii": sii,
        "rii": rii,
        "intercept": intercept,
        "mean_outcome": mean_y,
        "n_strata": len(active),
        "n_suppressed_excluded": len(strata) - len(active),
    }


def _weighted_concentration(
    pops: list[float], values: list[float], *, descending_order: bool = False
) -> float:
    """Compute exact population-weighted Gini / Concentration index."""
    if descending_order:
        pops = list(reversed(pops))
        values = list(reversed(values))
    total_pop = sum(pops)
    total_val = sum(p * v for p, v in zip(pops, values, strict=True))
    _require(total_pop > 0.0 and total_val > 0.0, "totals must be positive")
    cum_p_prev = 0.0
    cum_v_prev = 0.0
    area = 0.0
    for p, v in zip(pops, values, strict=True):
        cum_p = cum_p_prev + p / total_pop
        cum_v = cum_v_prev + (p * v) / total_val
        area += 0.5 * (cum_v_prev + cum_v) * (cum_p - cum_p_prev)
        cum_p_prev = cum_p
        cum_v_prev = cum_v
    return 1.0 - 2.0 * area


def kakwani_index(strata: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Kakwani progressivity index ``C_payment - G_ability``.

    ``strata`` are ordered from lowest to highest ability to pay. Positive
    values indicate progressive financing (richer pay a larger share than
    their income/ability share); negative values indicate regressive burden.
    """
    active = _active_strata(strata)
    pops = [float(s["population"]) for s in active]
    abilities = [float(s["ability"]) for s in active]
    payments = [float(s["payment"]) for s in active]
    _require(all(p > 0.0 for p in pops), "populations must be positive")
    _require(all(a >= 0.0 for a in abilities), "abilities must be non-negative")
    _require(all(pay >= 0.0 for pay in payments), "payments must be non-negative")
    gini_ability = _weighted_concentration(pops, abilities)
    conc_payment = _weighted_concentration(pops, payments)
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "kakwani": conc_payment - gini_ability,
        "concentration_payment": conc_payment,
        "gini_ability": gini_ability,
        "n_strata": len(active),
        "n_suppressed_excluded": len(strata) - len(active),
    }


def kitagawa_decomposition(
    group_a: list[dict[str, Any]], group_b: list[dict[str, Any]]
) -> dict[str, Any]:
    """Exact Kitagawa decomposition separating composition vs rate differences."""
    map_a = {str(r["category"]): r for r in group_a}
    map_b = {str(r["category"]): r for r in group_b}
    cats_a = set(map_a)
    cats_b = set(map_b)
    _require(bool(cats_a) and cats_a == cats_b, "groups must share matching categories")
    cats = sorted(cats_a)
    tot_a = sum(float(map_a[c]["population"]) for c in cats)
    tot_b = sum(float(map_b[c]["population"]) for c in cats)
    _require(tot_a > 0.0 and tot_b > 0.0, "group populations must be positive")
    comp = 0.0
    rate = 0.0
    mean_a = 0.0
    mean_b = 0.0
    for c in cats:
        p_a = float(map_a[c]["population"]) / tot_a
        p_b = float(map_b[c]["population"]) / tot_b
        r_a = float(map_a[c]["rate"])
        r_b = float(map_b[c]["rate"])
        mean_a += p_a * r_a
        mean_b += p_b * r_b
        comp += (p_a - p_b) * 0.5 * (r_a + r_b)
        rate += (r_a - r_b) * 0.5 * (p_a + p_b)
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "mean_a": mean_a,
        "mean_b": mean_b,
        "total_gap": mean_a - mean_b,
        "composition_effect": comp,
        "rate_effect": rate,
    }


def _ols_with_intercept(
    x_rows: list[list[float]], y: list[float]
) -> tuple[list[float], list[float]]:
    n = len(y)
    _require(n == len(x_rows) and n >= 2, "invalid design matrix dimensions")
    p = len(x_rows[0])
    design = [[1.0] + list(row) for row in x_rows]
    k = p + 1
    xtx = [
        [sum(design[i][r] * design[i][c] for i in range(n)) for c in range(k)]
        for r in range(k)
    ]
    xty = [sum(design[i][r] * y[i] for i in range(n)) for r in range(k)]
    beta = _solve_linear(xtx, xty)
    means = [sum(design[i][c] for i in range(n)) / n for c in range(k)]
    return beta, means


def oaxaca_blinder_twofold(
    x_a: list[list[float]],
    y_a: list[float],
    x_b: list[list[float]],
    y_b: list[float],
    *,
    feature_names: list[str],
) -> dict[str, Any]:
    """Twofold Oaxaca-Blinder decomposition using group A as reference."""
    _require(bool(x_a) and bool(x_b), "design matrices must be non-empty")
    n_features = len(feature_names)
    _require(len(set(feature_names)) == n_features, "duplicate feature_names")
    _require(
        all(len(row) == n_features for row in x_a)
        and all(len(row) == n_features for row in x_b),
        "feature_names length mismatch",
    )
    beta_a, mean_a = _ols_with_intercept(x_a, y_a)
    beta_b, mean_b = _ols_with_intercept(x_b, y_b)
    mean_y_a = sum(y_a) / len(y_a)
    mean_y_b = sum(y_b) / len(y_b)
    endowment_by_feature = {
        name: (mean_a[idx + 1] - mean_b[idx + 1]) * beta_a[idx + 1]
        for idx, name in enumerate(feature_names)
    }
    endowment = sum(endowment_by_feature.values())
    coefficient = sum(
        mean_b[j] * (beta_a[j] - beta_b[j]) for j in range(len(feature_names) + 1)
    )
    return {
        "epistemic_class": EPISTEMIC_CLASS,
        "mean_y_a": mean_y_a,
        "mean_y_b": mean_y_b,
        "total_gap": mean_y_a - mean_y_b,
        "endowment_effect": endowment,
        "coefficient_effect": coefficient,
        "endowment_by_feature": endowment_by_feature,
    }


def run_spatial_equity_pipeline() -> dict[str, Any]:
    """Run deterministic synthetic AU benchmark for TRACK-23-PR-1."""
    areas = [
        {
            "area_id": "SA2-30601",
            "geography_level": "SA2",
            "parent_id": "SA3-306",
            "population": 1200,
            "observed_count": 300,
        },
        {
            "area_id": "SA2-30602",
            "geography_level": "SA2",
            "parent_id": "SA3-306",
            "population": 80,
            "observed_count": 12,
        },
        {
            "area_id": "SA2-30603",
            "geography_level": "SA2",
            "parent_id": "SA3-306",
            "population": 15,
            "observed_count": None,
            "suppressed": True,
        },
    ]
    adjacency = {
        "SA2-30601": ["SA2-30602"],
        "SA2-30602": ["SA2-30601", "SA2-30603"],
        "SA2-30603": ["SA2-30602"],
    }
    smoothed = bym2_smooth(areas, adjacency, phi=0.6, tau=50.0)
    strata = [
        {"population": 100, "outcome": 0.45, "ability": 10.0, "payment": 2.0},
        {"population": 100, "outcome": 0.60, "ability": 20.0, "payment": 2.5},
        {"population": 100, "outcome": 0.75, "ability": 35.0, "payment": 3.0},
        {"population": 100, "outcome": 0.85, "ability": 55.0, "payment": 3.5},
    ]
    kitagawa = kitagawa_decomposition(
        [
            {"category": "metro", "population": 800, "rate": 0.82},
            {"category": "remote", "population": 200, "rate": 0.55},
        ],
        [
            {"category": "metro", "population": 500, "rate": 0.76},
            {"category": "remote", "population": 500, "rate": 0.48},
        ],
    )
    return {
        "slice_id": SLICE_ID,
        "epistemic_class": EPISTEMIC_CLASS,
        "geography": GEOGRAPHY,
        "track_11_causal_status": TRACK_11_STATUS,
        "emails_sent": 0,
        "standalone_mchs_dependency": None,
        "bym2": smoothed,
        "inequality": slope_relative_inequality(strata),
        "kakwani": kakwani_index(strata),
        "kitagawa": kitagawa,
    }
