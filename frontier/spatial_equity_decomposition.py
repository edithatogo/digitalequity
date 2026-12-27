# SPDX-License-Identifier: Apache-2.0
"""TRACK-23-PR-1: BYM2 spatial smoothing and equity decompositions.

Pure-stdlib, deterministic, Australia-only (AU) module tagged
``modelled_scenario``. Preserves complementary suppression without
reconstruction and enforces CARE / TRACK-11 holds.
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from itertools import groupby, product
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


_STRATUM_FIELDS = _SUPPORT_FIELDS | {"outcome", "ability", "payment", "category", "rate"}


def _usable(row):
    level, _ = _support_keys(row)
    _require(level not in ("ILOC", "IARE") and not any(row.get(key) for key in _HOLDS),
             "protected strata are not eligible for ordinary decomposition")
    status = row.get("value_status", "observed")
    _require(status in ("observed", "suppressed", "complementary_suppressed",
                        "missing", "not_applicable", "not_licensed"), "unknown support status")
    return not row.get("suppressed") and status == "observed"


def _quantity(value):
    """Capture the supplied finite count or binary64 value without rounding ranks."""
    _require(type(value) in (int, float) and abs(value) <= sys.float_info.max,
             "expected a finite number")
    return Fraction(value)


def _finite(value):
    _require(abs(value) <= sys.float_info.max, "result exceeds the finite numeric range")
    return float(value)


def _support_of(rows):
    _require(isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows),
             "expected nonempty strata")
    _require(all(row.keys() <= _STRATUM_FIELDS for row in rows),
             "unknown stratum field or conflicting status metadata")
    supports = {_support_keys(s) for s in rows}
    _require(len(supports) == 1, "all strata must share geography and vintage")
    return next(iter(supports))


def _strata(rows):
    _support_of(rows)
    active = [s for s in rows if _usable(s)]
    _require(len(active) >= 2, "at least two observed strata are required")
    weights = [_quantity(row.get("population")) for row in active]
    _require(min(weights) > 0, "positive populations required")
    suppressed = sum(bool(row.get("suppressed")) or
                     row.get("value_status") in ("suppressed", "complementary_suppressed")
                     for row in rows)
    counts = dict(n_strata=len(active), n_suppressed_excluded=suppressed,
                  n_other_excluded=len(rows)-len(active)-suppressed,
                  public_promotion_hold=len(rows) != len(active), publication_authorised=False,
                  epistemic_class=EPISTEMIC_CLASS)
    return active, weights, counts


def slope_relative_inequality(strata: list[dict[str, Any]]) -> dict[str, Any]:
    """Population-weighted gradient from most to least disadvantaged."""
    active, weights, counts = _strata(strata)
    outcomes = [_quantity(row.get("outcome")) for row in active]
    total = sum(weights)
    cumulative = 0
    positions = []
    for w in weights:
        positions.append((cumulative + w/2)/total - Fraction(1, 2))
        cumulative += w
    # Weighted midpoint ranks have mean 1/2 for every positive weight vector.
    mean = sum(w*y for w, y in zip(weights, outcomes, strict=True)) / total
    slope = (sum(w*r*(y-mean) for w, r, y in zip(weights, positions, outcomes, strict=True))
             / sum(w*r*r for w, r in zip(weights, positions, strict=True)))
    start, end = mean - slope/2, mean + slope/2
    return dict(**counts, sii=_finite(slope), mean_outcome=_finite(mean), intercept=_finite(start),
                rii=_finite(end/start) if min(start, end) > 0 else None)


def _concentration(segments):
    """One minus twice the exact area under a ranked concentration curve."""
    population = sum(w for w, _ in segments)
    total = sum(v for _, v in segments)
    _require(total > 0, "aggregate ability and payment must be positive")
    previous = area = 0
    for w, v in segments:
        area += w * (2*previous + v)
        previous += v
    return 1 - area/(population*total)


def kakwani_index(strata: list[dict[str, Any]]) -> dict[str, Any]:
    """Payment concentration less the ability Gini, with a common rank for ties."""
    active, weights, counts = _strata(strata)
    abilities = [_quantity(row.get("ability")) for row in active]
    payments = [_quantity(row.get("payment")) for row in active]
    _require(min(abilities) >= 0 and min(payments) >= 0, "negative ability or payment")
    _require(abilities == sorted(abilities), "ability must be ordered from lowest to highest")
    incomes, paid = [], []
    for ability, rows in groupby(zip(abilities, weights, payments, strict=True), key=lambda r: r[0]):
        group = list(rows)
        mass = sum(row[1] for row in group)
        incomes.append((mass, mass * ability))
        paid.append((mass, sum(w*pay for _, w, pay in group)))
    gini, concentration = _concentration(incomes), _concentration(paid)
    return dict(**counts, gini_ability=_finite(gini), concentration_payment=_finite(concentration),
                kakwani=_finite(concentration - gini))


def kitagawa_decomposition(
    group_a: list[dict[str, Any]], group_b: list[dict[str, Any]]
) -> dict[str, Any]:
    """Separate composition and rate differences for complete, matched categories."""
    _require(_support_of(group_a) == _support_of(group_b), "different group support")

    def rows_by_category(group):
        rows = {}
        for row in group:
            key = row.get("category")
            _require(type(key) is str and key and key.strip() == key and key not in rows,
                     "expected unique, nonblank category names")
            _require(_usable(row), "incomplete or protected group")
            weight = _quantity(row.get("population"))
            _require(weight > 0, "positive populations required")
            rows[key] = (weight, _quantity(row.get("rate")))
        total = sum(w for w, _ in rows.values())
        return {key: (w/total, rate) for key, (w, rate) in rows.items()}

    a, b = rows_by_category(group_a), rows_by_category(group_b)
    _require(a.keys() == b.keys(), "groups must share matching categories")
    composition = rates = mean_a = mean_b = 0
    for key, (wa, ra) in a.items():
        wb, rb = b[key]
        mean_a += wa*ra
        mean_b += wb*rb
        composition += (wa-wb) * (ra+rb)/2
        rates += (ra-rb) * (wa+wb)/2
    return dict(epistemic_class=EPISTEMIC_CLASS, mean_a=_finite(mean_a), mean_b=_finite(mean_b),
                total_gap=_finite(mean_a-mean_b), composition_effect=_finite(composition),
                rate_effect=_finite(rates), publication_authorised=False)


def _centred(values):
    # Use the exact mean of the submitted values before converting deviations.
    # A very large offset can otherwise erase the variation in a column.
    values = list(map(_quantity, values))
    mean = sum(values) / len(values)
    return mean, [_finite(v-mean) for v in values]


def _group_fit(rows, outcomes):
    mean_y, centred_y = _centred(outcomes)
    means, columns = zip(*(_centred(col) for col in zip(*rows, strict=True)), strict=True)
    k = len(columns)
    basis, scales = [], []
    upper = [[0.] * k for _ in range(k)]

    def dot(a, b):
        try:
            return _finite(math.fsum(u*v for u, v in zip(a, b, strict=True)))
        except OverflowError as exc:
            raise ValueError("non-finite regression sum") from exc

    # Reorthogonalised QR on centred and scaled columns.
    for j, column in enumerate(columns):
        scale = _finite(math.hypot(*column))
        _require(scale > 0, "constant regressor")
        scales.append(scale)
        residual = [v / scale for v in column]
        for _ in range(2):
            for i, q in enumerate(basis):
                factor = dot(q, residual)
                upper[i][j] += factor
                residual = [v - factor*u for v, u in zip(residual, q, strict=True)]
        norm = _finite(math.hypot(*residual))
        _require(norm > 1e-10, "singular or poorly conditioned design matrix")
        upper[j][j] = norm
        basis.append([v / norm for v in residual])
    scaled = [0.] * k
    for j in reversed(range(k)):
        scaled[j] = _finite((dot(basis[j], centred_y) - dot(upper[j], scaled)) / upper[j][j])
    # A representable contribution can involve a slope that would
    # underflow if divided in binary64 before multiplying by a mean gap.
    slopes = [Fraction(b)/Fraction(scale) for b, scale in zip(scaled, scales, strict=True)]
    return slopes, means, mean_y


def oaxaca_blinder_twofold(
    x_a: list[list[float]],
    y_a: list[float],
    x_b: list[list[float]],
    y_b: list[float],
    *,
    feature_names: list[str],
) -> dict[str, Any]:
    """Twofold Oaxaca–Blinder decomposition using group A as reference."""
    _require(isinstance(feature_names, list) and feature_names
             and all(type(k) is str and k and k.strip() == k for k in feature_names)
             and len(set(feature_names)) == len(feature_names), "invalid feature names")
    k = len(feature_names)
    for rows, outcomes in ((x_a, y_a), (x_b, y_b)):
        _require(isinstance(rows, list) and isinstance(outcomes, list)
                 and len(rows) == len(outcomes) > k
                 and all(isinstance(row, list) and len(row) == k for row in rows),
                 "invalid design dimensions")
    slopes, a, ya = _group_fit(x_a, y_a)
    _, b, yb = _group_fit(x_b, y_b)
    effects = {name: (ma-mb) * beta
               for name, ma, mb, beta in zip(feature_names, a, b, slopes, strict=True)}
    endowment = sum(effects.values())
    # With intercepts, each fitted group mean is its own outcome mean.
    # Evaluating the A fit at B means gives ya - endowment.
    return dict(epistemic_class=EPISTEMIC_CLASS, reference_group="A",
                mean_y_a=_finite(ya), mean_y_b=_finite(yb), total_gap=_finite(ya-yb),
                endowment_effect=_finite(endowment), coefficient_effect=_finite(ya-endowment-yb),
                endowment_by_feature={k: _finite(v) for k, v in effects.items()},
                publication_authorised=False)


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
    x_b = [list(row) for row in product((.25, .75), repeat=3)]
    x_a = [[i + .125, a + .25, d - .125] for i, a, d in x_b]
    y_a = [.125 + .25*i + .25*a + .125*d for i, a, d in x_a]
    y_b = [.125 + .125*i + .25*a + .125*d for i, a, d in x_b]
    decomposition = oaxaca_blinder_twofold(
        x_a, y_a, x_b, y_b, feature_names=["infrastructure", "affordability", "digital_ability"])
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
        "oaxaca_blinder": decomposition,
    }
