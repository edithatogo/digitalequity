# SPDX-License-Identifier: Apache-2.0
"""Offline native Paignia bridge for the two bounded Track 19 games."""
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile

from frontier import paignia_credal_cofunding as pg
from frontier import paignia_exchange as wire

CORE = "ontologies/core/uogto-core.ttl"
CORE_SHA256 = "b1af473049fd51741bd0cd5e19f95d85a97c9d938c55236d8cd96eeedb8a782d"
NAMESPACE = "https://w3id.org/uogto/core#"
TOL = 1e-8


def _pinned(root, revision):
    if root is None or not (Path(root) / ".git").exists():
        raise ValueError("both pinned provider checkouts are required")
    root = Path(root).resolve()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()
    pg.require(head == revision, "provider revision differs from reviewed pin")
    return root


def _rational(pair):
    pg.require(isinstance(pair, list) and len(pair) == 2 and all(type(x) is int for x in pair)
               and pair[1] > 0, "invalid rational endpoint")
    return Fraction(*pair)


def _mixed_witnesses(vertices):
    """An interior 2x2 equilibrium equalizes both players' pure payoffs."""
    equilibria = set()
    for v in vertices:
        def indifference(key, row):
            (a, b), (c, d) = [[Fraction(str(x)) for x in pair] for pair in v[key]]
            denominator = a - b - c + d
            if denominator:
                return (d - (b if row else c)) / denominator
            return None
        p = indifference("column_payoffs", False)
        q = indifference("row_payoffs", True)
        if p is not None and q is not None and 0 < p < 1 and 0 < q < 1:
            equilibria.add((p, q))
    return equilibria


def _witness_payoffs(vertex, p, q):
    def actions(key, weights, transpose=False):
        game = vertex[key]
        return [sum(w * Fraction(str(game[j][i] if transpose else game[i][j]))
                    for j, w in enumerate(weights)) for i in range(2)]

    row = actions("row_payoffs", (q, 1-q))
    col = actions("column_payoffs", (p, 1-p), transpose=True)
    u = p*row[0] + (1-p)*row[1]
    v = q*col[0] + (1-q)*col[1]
    return u, v, max(max(row)-u, max(col)-v)


def _check_corners(data, vertices, gain):
    """Use pure and mixed equilibrium witnesses without repeating the grid search."""
    corners = {(i, j): [] for i in range(2) for j in range(2)}
    for vertex in vertices:
        def at(i, j, player):
            return Fraction(str(vertex[player + "_payoffs"][i][j]))
        for (i, j), points in corners.items():
            x, y = at(i, j, "row"), at(i, j, "column")
            deviation = max(0, at(1-i, j, "row") - x, at(i, 1-j, "column") - y)
            points.append((x, y, deviation))
    # A pure Nash equilibrium of any vertex forces that entire grid cell
    # to be retained, including its corner payoffs at all other vertices.
    witnesses = {k for k, pts in corners.items() if any(p[2] == 0 for p in pts)}
    if data["grid"] == 1:
        witnesses = set(corners)
    mixed = _mixed_witnesses(vertices)
    minimum = 1 if data["grid"] == 1 else max(1, len(witnesses))
    pg.require((witnesses or mixed) and data["retained"] >= minimum, "missing equilibrium witness cells")
    all_points = [p for pts in corners.values() for p in pts]
    required = [p for k in witnesses for p in corners[k]]
    required.extend(_witness_payoffs(v, p, q) for p, q in mixed for v in vertices)
    for axis in range(2):
        low, high = map(_rational, data["shares"][axis])
        pg.require(all(low <= 1-k[axis] <= high for k in witnesses), "missing pure equilibrium share")
        pg.require(all(low <= pair[axis] <= high for pair in mixed), "missing interior equilibrium share")
        lo, hi = map(_rational, data["payoffs"][axis])
        pg.require(min(p[axis] for p in all_points) <= lo <= min(p[axis] for p in required)
                   and max(p[axis] for p in required) <= hi <= max(p[axis] for p in all_points),
                   "payoff bounds inconsistent with hull corners")
    pg.require(max(p[2] for p in required) <= gain <= max(p[2] for p in all_points),
               "deviation inconsistent with hull corners")


def _enclosure(data, cfg, grid):
    pg.require(all(type(data[k]) is int for k in ("grid", "total", "retained"))
               and data["grid"] == grid and data["total"] == grid**2 and 0 < data["retained"] <= grid**2,
               "changed credal grid")
    def bounds(pair, shares):
        lo, hi = map(_rational, pair)
        pg.require(lo <= hi and (not shares or (0 <= lo and hi <= 1 and (lo * grid).denominator == 1
                                               and (hi * grid).denominator == 1)), "invalid outer bounds")
        return pg._frac_bounds_dict(lo, hi)
    def matrix(key):
        return {side: bounds(pair, key == "shares")
                for side, pair in zip(("row", "column"), data[key], strict=True)}
    gain = _rational(data["gain"])
    pg.require(gain >= 0, "negative maximum deviation")
    shares, payoffs = matrix("shares"), matrix("payoffs")
    _check_corners(data, cfg["hull_vertices"], gain)
    return {"method": "paignia/credal-nash-2x2-outer-enclosure", "grid_divisions": grid,
            "total_cells": data["total"], "retained_cells": data["retained"],
            "vertex_count": len(cfg["hull_vertices"]), "first_action_shares": shares,
            "payoffs": payoffs, "max_deviation_gain": round(float(gain), 6),
            "max_deviation_gain_exact": f"{gain.numerator}/{gain.denominator}"}


def _equilibrium(data, game, objective_name="social_welfare", *, check_ceiling=True):
    """Check the raw primal and dual vectors on the exact submitted binary64 inputs."""
    expected = {"weights", "objective", "gains", "mass_error", "negative", "stationarity", "gap",
                "dual_nonnegative", "mass_multiplier", "nonnegativity", "incentives"}
    pg.require(type(data) is dict and set(data) == expected, "changed certificate fields")
    pg.require(objective_name in pg.ALLOWED_OBJECTIVES, "unknown objective")
    def vector(key, n):
        pg.require(isinstance(data[key], list) and len(data[key]) == n, "invalid " + key)
        return [pg._finite_float(x, key) for x in data[key]]
    weights = vector("weights", 4)
    lo, hi = vector("objective", 2)
    gains = vector("gains", 2)
    checks = {k: pg._finite_float(data[k], k) for k in ("mass_error", "negative", "stationarity", "gap")}
    pg.require(data["dual_nonnegative"] is True and all(0 <= v <= TOL for v in (*checks.values(), *gains)),
               "native certificate outside tolerance")
    # Paignia certifies real arithmetic on the actual binary64 inputs.
    exact = list(map(Fraction.from_float, weights))
    mass = sum(exact)
    pg.require(abs(mass - 1) <= checks["mass_error"]
               and min(exact) >= -checks["negative"], "uncertified native weights")
    row, col = game["row_payoffs"], game["column_payoffs"]
    cells = [(i, j) for i in range(2) for j in range(2)]
    def payoff(matrix):
        return float(sum(exact[i*2+j] * Fraction(matrix[i][j]) for i, j in cells))
    a, b = payoff(row), payoff(col)
    # Rust adds the two binary64 payoffs before solving for social welfare.
    def coefficient(i, j):
        if objective_name == "row_payoff":
            return row[i][j]
        if objective_name == "column_payoff":
            return col[i][j]
        return row[i][j] + col[i][j]
    target = [Fraction(coefficient(i, j)) for i, j in cells]
    objective = sum(w*x for w, x in zip(exact, target, strict=True))
    pg.require(lo <= objective <= hi and hi - lo <= 1e-12, "native objective mismatch")
    dual = Fraction.from_float(pg._finite_float(data["mass_multiplier"], "mass_multiplier"))
    prices = list(map(Fraction.from_float, vector("nonnegativity", 4)))
    incentives = list(map(Fraction.from_float, vector("incentives", 4)))
    pg.require(min(*prices, *incentives) >= 0, "negative dual multiplier")
    pg.require(abs(dual - objective) <= checks["gap"], "uncertified dual objective")
    # Each action has exactly one deviation. The order is row 0, row 1, column 0, column 1.
    for i, j in cells:
        k = 2*i + j
        residual = (dual - target[k] - prices[k]
                    + incentives[i] * (Fraction(row[1-i][j]) - Fraction(row[i][j]))
                    + incentives[2+j] * (Fraction(col[i][1-j]) - Fraction(col[i][j])))
        pg.require(abs(residual) <= checks["stationarity"], "uncertified dual stationarity")
    if check_ceiling:
        # For each of the two fixed games, the welfare ceiling is attained
        # by a feasible pure equilibrium. This is independent of the solver.
        ceiling = max(target)
        pg.require(any(target[2*i+j] == ceiling and row[i][j] >= row[1-i][j]
                       and col[i][j] >= col[i][1-j] for i, j in cells)
                   and abs(ceiling - objective) <= TOL, "uncertified welfare optimum")

    def gain(i, j, player):
        if player == 0:
            return exact[2*i+j] * (Fraction(row[1-i][j]) - Fraction(row[i][j]))
        return exact[2*i+j] * (Fraction(col[i][1-j]) - Fraction(col[i][j]))
    diagnostics = []
    for player, name in enumerate(("row", "column")):
        for action in range(2):
            support = [(i, j) for i, j in cells if (i, j)[player] == action]
            weight = sum(exact[2*i+j] for i, j in support)
            improvement = sum(gain(i, j, player) for i, j in support)
            pg.require(improvement <= gains[player], "uncertified native incentive gain")
            defined = weight > 0 and all(exact[2*i+j] >= 0 for i, j in support)
            diagnostics.append({"player": name, "recommendation": action, "deviation": 1-action,
                                "recommendation_mass": float(weight), "weighted_gain": float(improvement),
                                "conditional_gain": float(improvement / weight) if defined else None})
    return {"method": pg.CLARABEL_METHOD, "contract_version": pg.CLARABEL_VERSION,
            "backend_version": pg.CLARABEL_BACKEND_VERSION,
            "solver_note": "native_clarabel_raw_weights_with_certified_tolerance",
            "objective": objective_name, "status": "ApproximateOptimum",
            "joint_distribution": dict(zip(("00", "01", "10", "11"), weights, strict=True)),
            "joint_distribution_exact": None, "expected_payoffs": {"row": a, "column": b},
            "objective_value": float(objective), "objective_interval": [lo, hi],
            "primal_diagnostics": {"incentives": diagnostics,
                                   "mass": float(mass), "mass_error_upper": checks["mass_error"],
                                   "maximum_negative_weight": checks["negative"],
                                   "maximum_weighted_gain_upper": gains, "within_tolerance": True},
            "certificate": {"mass_multiplier": float(dual), "independently_checked": True,
                            "incentives": list(map(float, incentives)), "nonnegativity": list(map(float, prices)),
                            "stationarity_error_upper": checks["stationarity"],
                            "objective_gap_abs_upper": checks["gap"], "dual_nonnegative": True,
                            "within_tolerance": True, "tolerance": TOL}}


def _certificate_data(game, objective):
    row, col = game["row_payoffs"], game["column_payoffs"]
    a, b, gains = [], [], [[], [], [], []]
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        a.append(row[i][j])
        b.append(col[i][j])
        for rec in range(2):
            gains[rec].append(row[1-i][j] - row[i][j] if i == rec else 0)
            gains[2+rec].append(col[i][1-j] - col[i][j] if j == rec else 0)
    targets = {"row_payoff": a, "column_payoff": b, "social_welfare": [x+y for x, y in zip(a, b, strict=True)]}
    return a, b, gains, targets[objective]


def exact_witness(raw, game):
    """Accept a rational reconstruction only with exact primal and dual proofs.

    No search over vertices or fallback solver. Retain the original unrounded
    certificate separately, even when the standalone result has an exact proof.
    """
    row, col, gains, target = _certificate_data(game, raw["objective"])
    keys = ("00", "01", "10", "11")
    source = [Fraction(raw["joint_distribution"][key]) for key in keys]
    multipliers = list(map(Fraction, raw["certificate"]["incentives"]))

    def close(x, y):
        return abs(x-y) <= Fraction(TOL) * max(1, abs(x), abs(y))

    def encode(x):
        return f"{x.numerator}/{x.denominator}"

    for limit in (16, 256, 4096, 65536):
        weights = [w.limit_denominator(limit) for w in source]
        if min(weights) < 0 or sum(weights) != 1 or any(
                not close(x, y) for x, y in zip(weights, source, strict=True)):
            continue
        def mean(values):
            return sum(w*x for w, x in zip(weights, values, strict=True))
        residuals = [mean(v) for v in gains]
        value = mean(target)
        if max(residuals) > 0 or not close(value, Fraction(raw["objective_value"])):
            continue
        # A feasible pure maximum already supplies the elementary dual bound.
        dual = [Fraction(0)]*4 if value == max(target) else [
            x.limit_denominator(limit) for x in multipliers]
        slack = [value - target[k] + sum(dual[m]*gains[m][k] for m in range(4)) for k in range(4)]
        if min(*dual, *slack) < 0:
            continue
        # A dual-feasible upper bound equal to the objective proves optimality.
        details = []
        for m, gain in enumerate(residuals):
            player, action = divmod(m, 2)
            mass = sum(w for k, w in enumerate(weights) if divmod(k, 2)[player] == action)
            details.append({"player": ("row", "column")[player], "recommendation": action,
                            "deviation": 1-action, "recommendation_mass": float(mass),
                            "weighted_gain": float(gain), "conditional_gain": float(gain/mass) if mass else None})
        return {
            **{k: raw[k] for k in ("method", "contract_version", "backend_version", "objective", "status")},
            "solver_note": "rational_witness_verified_on_original_payoffs_after_native_optimization",
            "joint_distribution": dict(zip(keys, map(float, weights), strict=True)),
            "joint_distribution_exact": list(map(encode, weights)),
            "expected_payoffs": {"row": float(mean(row)), "column": float(mean(col))},
            "objective_value": float(value),
            "primal_diagnostics": {"incentives": details, "mass": 1., "mass_error_upper": 0.,
                                   "maximum_negative_weight": 0., "maximum_weighted_gain_upper": [0., 0.],
                                   "within_tolerance": True},
            "certificate": {"independently_checked": True, "within_tolerance": True,
                            "mass_multiplier_exact": encode(value), "incentives_exact": list(map(encode, dual)),
                            "nonnegativity_exact": list(map(encode, slack))},
            "native": raw,
        }
    raise ValueError("the native solution has no verified rational witness within the supported limits")


def _annotation(work, cfg):
    game_id = "urn:digitalequity:track19:" + cfg["game_id"]
    players = []
    for side, label in (("row", "row"), ("col", "column")):
        players.append({"id": f"{game_id}:player:{label}", "label": cfg[side+"_player"],
                        "actions": [{"id": f"{game_id}:{side}:{action}", "label": action}
                                    for action in cfg[side+"_actions"]]})
    request = {"game_id": game_id, "title": cfg["title"], "uogto_version": pg.UOGTO_VERSION,
               "uogto_revision": pg.UOGTO_PINNED_REVISION, "epistemic_class": "modelled_scenario",
               "payoff_semantics": "interval_bounded_credal_hull_not_point_arpu", "players": players}
    doc = wire.exchange(work, "annotate", request)
    pg.require(doc["@context"] == {"uogto": NAMESPACE, "paignia": "https://github.com/edithatogo/paignia#",
                                    "dcterms": "http://purl.org/dc/terms/"}
               and doc["@id"] == game_id and doc["dcterms:title"] == request["title"]
               and doc["@type"] == "uogto:NormalFormGame"
               and doc["paignia:version"] == pg.UOGTO_VERSION
               and doc["paignia:pinnedRevision"] == pg.UOGTO_PINNED_REVISION
               and doc["paignia:epistemicClass"] == request["epistemic_class"]
               and doc["paignia:payoffSemantics"] == request["payoff_semantics"], "annotation identity mismatch")
    for expected, node in zip(players, doc["uogto:hasPlayer"], strict=True):
        pg.require(node["@id"] == expected["id"] and node["paignia:label"] == expected["label"]
                   and node["@type"] == "uogto:Player", "changed player")
        for action, item in zip(expected["actions"], node["paignia:actions"], strict=True):
            pg.require(item["@id"] == action["id"] and item["paignia:label"] == action["label"]
                       and item["@type"] == "uogto:Action", "changed action")
    return doc


@contextmanager
def workspace(paignia, uogto):
    """Use pinned Git objects and a private Cargo workspace. Leave both providers unchanged."""
    root = _pinned(paignia, pg.PAIGNIA_PINNED_REVISION)
    ontology = _pinned(uogto, pg.UOGTO_PINNED_REVISION)
    core = subprocess.check_output(["git", "show", f"{pg.UOGTO_PINNED_REVISION}:{CORE}"], cwd=ontology)
    pg.require(hashlib.sha256(core).hexdigest() == CORE_SHA256, "UOGTO release mismatch")
    archive = subprocess.check_output(["git", "archive", "--format=tar", pg.PAIGNIA_PINNED_REVISION,
                                       "Cargo.toml", "Cargo.lock", "crates/paignia-core",
                                       "crates/paignia-solve", "crates/paignia-io"], cwd=root)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
            tree.extractall(work, filter="data")
        for name, expected in (("Cargo.lock", "9a1b93c9ff3bf531f3a80d5f4d6604a451268f883ab0201f9f1d034b1b75bf47"),
                               ("crates/paignia-io/Cargo.lock",
                                "f08fee50cbe39f6198ec04b582dc3e08fc1514c5d6e609f6c15c12b6c74dfaa4")):
            pg.require(hashlib.sha256((work / name).read_bytes()).hexdigest() == expected,
                       "Paignia dependency lock changed")
        for crate in ("solve", "io"):
            directory = work / f"crates/paignia-{crate}/examples"
            directory.mkdir(exist_ok=True)
            with (directory / f"dhe_{crate}.rs").open("xb") as dest:
                dest.write(Path(__file__).with_name(f"paignia_{crate}.rs").read_bytes())
        yield work


def enclose(work, vertices, grid):
    def ratios(matrix):
        return [[list(Fraction(str(x)).as_integer_ratio()) for x in row] for row in matrix]

    hull = [{key: ratios(v[key]) for key in ("row_payoffs", "column_payoffs")} for v in vertices]
    request = dict(operation="enclose", grid=grid, vertices=hull)
    return _enclosure(wire.exchange(work, "enclose", request), {"hull_vertices": vertices}, grid)


def optimize(work, game, objective, *, check_ceiling=True):
    request = dict(operation="optimize", game=game, objective=objective)
    data = wire.exchange(work, "optimize", request)
    return _equilibrium(data, game, objective, check_ceiling=check_ceiling)


def native_games(paignia, uogto, presets, grid):
    pg.require(type(grid) is int and 1 <= grid <= pg.MAX_GRID_DIVISIONS, "invalid grid_divisions")
    result = {}
    with workspace(paignia, uogto) as work:
        for gid, cfg in sorted(presets.items()):
            bounds = enclose(work, cfg["hull_vertices"], grid)
            decision = optimize(work, cfg["representative_ce_game"], "social_welfare")
            result[gid] = bounds, decision, _annotation(work, cfg)
    return result
