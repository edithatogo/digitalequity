# SPDX-License-Identifier: Apache-2.0
"""TRACK-23-PR-1: BYM2 spatial smoothing and equity decompositions.

Pure-stdlib, deterministic, Australia-only (AU) module tagged
``modelled_scenario``. Preserves complementary suppression without
reconstruction and enforces CARE / TRACK-11 holds.
"""

from __future__ import annotations

import math
import sys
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
    _require(all(math.isfinite(x) for row in aug for x in row), "non-finite linear system")
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        _require(math.isfinite(aug[pivot][col]), "non-finite elimination pivot")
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
        _require(math.isfinite(x[i]), "non-finite solution")
    return x


_HOLDS = ("care_governed_stratum", "care_public_promotion_hold", "public_promotion_hold")
_SUPPORT_FIELDS = {
    *_HOLDS, "suppressed", "value_status", "country_code", "synthetic", "population",
    "geography_type", "geography_level", "vintage", "geography_vintage", "boundary_vintage",
}
_AREA_FIELDS = _SUPPORT_FIELDS | {"area_id", "parent_id", "observed_count"}


def _support_keys(row):
    """Read the supplied geography once. Do not infer a real boundary."""
    _require(row.get("synthetic", True) is True, "expected a synthetic fixture")
    _require(row.get("country_code", "AU") == "AU", "expected Australian support")
    _require(all(type(row.get(key, False)) is bool for key in (*_HOLDS, "suppressed")),
             "hold flags must be boolean")
    level = row.get("geography_level", row.get("geography_type", "SA2"))
    _require(level in (*HIERARCHY_LEVELS, "ILOC", "IARE")
             and row.get("geography_type", level) == level, "unknown or inconsistent geography")
    vintages = [row[key] for key in ("geography_vintage", "boundary_vintage", "vintage") if key in row]
    _require(all(type(v) in (int, str) and str(v).strip() == str(v) and str(v) for v in vintages)
             and len(set(map(str, vintages))) <= 1, "unknown or inconsistent vintage")
    return level, str(vintages[0]) if vintages else None


def _hierarchy(areas, adjacency):
    """Build the declared tree before reading counts or forming graph components."""
    by_id, levels, parent, children, vintages = {}, {}, {}, {}, {}
    for area in areas:
        _require(area.keys() <= _AREA_FIELDS, "unknown area field or conflicting status metadata")
        key = area.get("area_id")
        level, vintage = _support_keys(area)
        _require(isinstance(key, str) and key.strip() == key and key and key not in by_id,
                 "area must have a unique nonblank identifier")
        _require(vintages.setdefault(level, vintage) == vintage, "mixed vintages within a level")
        levels[key] = level
        by_id[key] = area
        if area.get("parent_id") is not None:
            pid = area["parent_id"]
            _require(isinstance(pid, str) and pid and pid.strip() == pid
                     and pid != key and level in HIERARCHY_LEVELS[:-1], "invalid parent")
            parent[key] = pid
            children.setdefault(pid, []).append(key)
    for key, pid in parent.items():
        next_level = HIERARCHY_LEVELS[HIERARCHY_LEVELS.index(levels[key]) + 1]
        _require(levels.setdefault(pid, next_level) == next_level, "inconsistent hierarchy")
    _require(all(type(row) is list for row in adjacency.values()), "expected neighbour lists")
    for key, neighbours in adjacency.items():
        _require(key in by_id and all(
            isinstance(other, str) and other in by_id and other != key
            and levels[other] == levels[key] and key in adjacency.get(other, [])
            for other in neighbours) and len(neighbours) == len(set(neighbours)),
            "expected reciprocal, within-level, unique neighbour links")
    return by_id, levels, children, vintages


def _support(by_id, levels, children):
    held = {}
    for key, area in by_id.items():
        status = area.get("value_status", "observed")
        _require(status in ("observed", "missing", "suppressed", "not_licensed",
                            "not_applicable", "complementary_suppressed"),
                 "unsupported value status")
        if area.get("suppressed"):
            held[key] = "suppressed"
        elif status != "observed":
            held[key] = status
        elif (levels[key] in ("ILOC", "IARE") or area.get("care_governed_stratum")
              or area.get("care_public_promotion_hold")):
            held[key] = "care_held"
        elif area.get("public_promotion_hold"):
            held[key] = "promotion_held"
        elif key not in children and area.get("observed_count") is None:
            held[key] = "missing"
        elif key not in children and area.get("population") == area.get("observed_count") == 0:
            _require(type(area["population"]) is type(area["observed_count"]) is int,
                     "invalid zero population")
            held[key] = "zero_population"

    # A blocked child blocks the whole upward chain. If a total was
    # supplied, or is itself suppressed, also mask all its constituents.
    # Otherwise a visible sibling and an external total could reveal a cell.
    for level in HIERARCHY_LEVELS[1:]:
        for key, kids in children.items():
            if levels[key] == level and any(k in held for k in kids):
                held.setdefault(key, "complementary_suppressed")

    def cover(key):
        for child in children.get(key, []):
            held.setdefault(child, "complementary_suppressed")
            cover(child)

    for key in children:
        row = by_id.get(key, {})
        if key in held and (row.get("observed_count") is not None
                            or row.get("population") is not None or row.get("suppressed")
                            or any(row.get(field) for field in _HOLDS)
                            or row.get("value_status") in ("suppressed", "complementary_suppressed")):
            cover(key)
    return held


def _parent_weights(children, levels, by_id, held, cells):
    """Check available totals only. A held branch is never differenced."""
    totals = dict(cells)
    for level in HIERARCHY_LEVELS[1:]:
        for key, kids in children.items():
            if levels[key] != level or key in held:
                continue
            cases = sum(totals[k][0] for k in kids)
            size = sum(totals[k][1] for k in kids)
            row = by_id.get(key, {})
            for field, expected in (("population", size), ("observed_count", cases)):
                value = row.get(field)
                _require(value is None or (type(value) is int and value == expected),
                         "supplied parent total differs from its children")
            totals[key] = cases, size
            yield key, {k: totals[k][1] for k in sorted(kids)}, size


def scaled_icar(keys: list[str], graph: dict[str, list[str]]) -> list[list[float]]:
    """Unit geometric-mean marginal variance on one connected component."""
    _require(isinstance(keys, list) and 1 <= len(keys) <= 64 and isinstance(graph, dict)
             and all(type(k) is str and isinstance(graph.get(k), list) for k in keys)
             and len(set(keys)) == len(keys), "invalid component")
    for k in keys:
        neighbours = graph[k]
        _require(all(v in keys and v != k and k in graph[v] for v in neighbours)
                 and len(set(neighbours)) == len(neighbours), "invalid component edges")
    _require(len(next(_components({k: graph[k] for k in keys}))) == len(keys),
             "expected one connected component")
    n = len(keys)
    if n == 1:
        # An island has no spatial contrasts. Give it an independent effect.
        return [[1.0]]
    # On the sum-to-zero subspace L^+ = (L + J/n)^-1 - J/n.
    laplacian = [[(len(graph[key]) if key == other else -int(other in graph[key])) + 1/n
                  for other in keys] for key in keys]
    matrix = [[x - 1/n for x in _solve_linear(laplacian, [float(i == j) for j in range(n)])]
              for i in range(n)]
    scale = math.exp(math.fsum(math.log(row[i]) for i, row in enumerate(matrix)) / n)
    return [[x / scale for x in row] for row in matrix]


def _component_mode(keys, graph, cells, offset, phi, tau, tol, max_iter):
    """Binomial logit BYM2 conditional mode at fixed intercept, phi and tau."""
    n = len(keys)
    spatial = scaled_icar(keys, graph)
    covariance = [[((1.0 - phi) * (i == j) + phi * spatial[i][j]) / tau
                   for j in range(n)] for i in range(n)]
    _require(all(math.isfinite(x) for row in covariance for x in row), "non-finite covariance")
    events, sizes = zip(*(cells[k] for k in keys))

    def means(v):
        return [math.fsum(x * y for x, y in zip(row, v)) for row in covariance]

    def logistic(x):
        z = math.exp(-abs(x))
        return (1 if x >= 0 else z) / (1 + z)

    def objective(v):
        # Stable binomial log likelihood plus the intrinsic Gaussian penalty.
        values = means(v)
        total = []
        for i, effect in enumerate(values):
            eta = offset + effect
            failures = sizes[i] - events[i]
            total.append(-events[i] * max(-eta, 0.) - failures * max(eta, 0.)
                         - sizes[i] * math.log1p(math.exp(-abs(eta))) - .5 * v[i] * effect)
        return math.fsum(total)

    # Use f = C v and solve the score equation v = y - Np(f). This works
    # even when phi=1 and the connected intrinsic covariance has no inverse.
    v = [0.] * n
    for iteration in range(1, max_iter + 1):
        p = [logistic(offset + effect) for effect in means(v)]
        score = [events[i] - sizes[i] * p[i] - v[i] for i in range(n)]
        w = [sizes[i] * p[i] * (1.0 - p[i]) for i in range(n)]
        step = _solve_linear([[float(i == j) + w[i] * covariance[i][j] for j in range(n)]
                              for i in range(n)], score)
        change = means(step)
        _require(all(math.isfinite(x) for x in change), "non-finite score update")
        if max(map(abs, change)) <= tol:
            return dict(zip(keys, p)), iteration
        value = objective(v)
        for power in range(40):
            trial = [x + dx * 2.0**(-power) for x, dx in zip(v, step)]
            if objective(trial) >= value - 1e-13 * (1 + abs(value)):
                v = trial
                break
        else:
            raise ValueError("BYM2 line search failed")
    raise ValueError("BYM2 did not converge")


def _components(graph):
    remaining = set(graph)
    while remaining:
        stack = [min(remaining)]
        component = set()
        while stack:
            key = stack.pop()
            if key in remaining:
                remaining.remove(key)
                component.add(key)
                stack.extend(graph[key])
        yield sorted(component)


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
    """Fit available leaves separately by level. Aggregate only submitted children."""
    _require(isinstance(areas, list) and areas and all(isinstance(a, dict) for a in areas)
             and isinstance(adjacency, dict), "expected a nonempty area list and graph")
    _require(all(type(x) in (int, float) and abs(x) <= sys.float_info.max
                 for x in (tau, phi, tol))
             and 0 <= phi <= 1 and tau > 0 and math.isfinite(1.0 / tau) and 0 < tol < 1
             and type(max_iter) is int and max_iter > 0, "invalid BYM2 specification")
    by_id, levels, children, vintages = _hierarchy(areas, adjacency)
    held = _support(by_id, levels, children)
    cells = {}
    for key, area in by_id.items():
        if key in held or key in children:
            continue
        events, population = area.get("observed_count"), area.get("population")
        _require(type(events) is int and type(population) is int and 0 < population < 2**53
                 and 0 <= events <= population, "invalid binomial cell")
        cells[key] = (events, population)

    iterations, rates, centres = 0, {}, {}
    for level in HIERARCHY_LEVELS:
        keys = sorted(k for k in cells if levels[k] == level)
        if not keys:
            continue
        total = sum(cells[k][1] for k in keys)
        cases = sum(cells[k][0] for k in keys)
        centres[level] = cases / total
        offset = math.log((cases + .5) / (total - cases + .5))
        graph = {k: sorted(n for n in adjacency.get(k, []) if n in cells) for k in keys}
        for component in _components(graph):
            fitted, count = _component_mode(component, graph, cells, offset, phi, tau, tol, max_iter)
            rates.update(fitted)
            iterations = max(iterations, count)

    for key, weights, size in _parent_weights(children, levels, by_id, held, cells):
        rates[key] = math.fsum(rates[k] * w for k, w in weights.items()) / size
    masked = {k for k, reason in held.items() if reason in ("suppressed", "complementary_suppressed")}
    rollups = {k: dict(suppressed=k in masked, held=k in held, child_count=len(children[k]),
                       smoothed_rate=rates.get(k), geography_level=levels[k],
                       value_status=held.get(k, "submitted_children_only"))
               for k in sorted(children)}
    results = []
    for key, area in by_id.items():
        row = dict(area_id=key, geography_level=levels[key], parent_id=area.get("parent_id"),
                   geography_vintage=vintages[levels[key]],
                   suppressed=key in masked, held=key in held,
                   value_status=held.get(key, "submitted_children_only" if key in children else "observed"),
                   observed_rate=None, smoothed_rate=rates.get(key),
                   epistemic_class="suppressed_held" if key in held else EPISTEMIC_CLASS)
        if key in cells:
            events, size = cells[key]
            row.update(population=size, observed_rate=events / size)
        results.append(row)

    return {
        "slice_id": SLICE_ID, "epistemic_class": EPISTEMIC_CLASS, "geography": GEOGRAPHY,
        "estimator": "binomial_bym2_conditional_mode", "phi": phi, "tau": tau,
        "iterations": iterations, "observed_leaves": len(cells), "observed_rate_by_level": centres,
        "global_rate": next(iter(centres.values())) if len(centres) == 1 else None,
        "suppressed_count": sum(row["suppressed"] for row in results),
        "care_receipt_structurally_valid": validate_care_receipt(care_receipt),
        "public_promotion_hold": bool(held),
        "publication_authorised": False, "track_11_causal_status": TRACK_11_STATUS,
        "track_11_economic_status": TRACK_11_STATUS, "causal_effect": None, "emails_sent": 0,
        "areas": results, "parent_rollups": rollups,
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
        "public_promotion_hold": smoothed["public_promotion_hold"],
        "track_11_economic_status": TRACK_11_STATUS,
        "publication_authorised": False,
        "inequality": slope_relative_inequality(strata),
        "kakwani": kakwani_index(strata),
        "kitagawa": kitagawa,
    }
