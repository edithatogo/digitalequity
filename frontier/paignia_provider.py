# SPDX-License-Identifier: Apache-2.0
"""Offline native Paignia bridge for the two bounded Track 19 games."""
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

from frontier import paignia_credal_cofunding as pg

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


def _rust(work, crate, request):
    cmd = ["cargo", "run", "--offline", "--locked", "--quiet",
           "--manifest-path", f"crates/paignia-{crate}/Cargo.toml", "--example", "dhe_" + crate]
    if crate == "solve":
        cmd += ["--features", "correlated-equilibrium"]
    raw = subprocess.check_output(cmd, cwd=work, timeout=480,
                                  env={**os.environ, "CARGO_NET_OFFLINE": "true", "RUSTUP_TOOLCHAIN": "1.100.1"},
                                  input=json.dumps(request, allow_nan=False).encode())

    def unique(items):
        result = dict(items)
        pg.require(len(items) == len(result), "duplicate provider field")
        return result

    return json.loads(raw, object_pairs_hook=unique)


def _rational(pair):
    pg.require(isinstance(pair, list) and len(pair) == 2 and all(type(x) is int for x in pair)
               and pair[1] > 0, "invalid rational endpoint")
    return Fraction(*pair)


def _check_corners(data, vertices, gain):
    """Bound the enclosure using pure equilibria, without repeating the grid search."""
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
    minimum = 1 if data["grid"] == 1 else len(witnesses)
    pg.require(witnesses and data["retained"] >= minimum,
               "missing pure-strategy witness cells")
    all_points = [p for pts in corners.values() for p in pts]
    required = [p for k in witnesses for p in corners[k]]
    for axis in range(2):
        low, high = map(_rational, data["shares"][axis])
        pg.require(all(low <= 1-k[axis] <= high for k in witnesses), "missing pure equilibrium share")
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


def _equilibrium(data, game):
    """Recompute mass, payoffs and all four incentive inequalities on the raw weights."""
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
    welfare = [Fraction(row[i][j] + col[i][j]) for i, j in cells]
    objective = sum(w*x for w, x in zip(exact, welfare, strict=True))
    pg.require(lo <= objective <= hi and hi - lo <= 1e-12, "native objective mismatch")
    # For each of the two fixed games, the welfare ceiling is attained
    # by a feasible pure equilibrium. This is independent of the solver.
    ceiling = max(welfare)
    pg.require(any(welfare[2*i+j] == ceiling and row[i][j] >= row[1-i][j]
                   and col[i][j] >= col[i][1-j] for i, j in cells)
               and abs(ceiling - objective) <= TOL, "uncertified welfare optimum")
    def gain(i, j, player):
        if player == 0:
            return exact[2*i+j] * (Fraction(row[1-i][j]) - Fraction(row[i][j]))
        return exact[2*i+j] * (Fraction(col[i][1-j]) - Fraction(col[i][j]))
    deviations = [
        max(sum(gain(i, j, 0) for j in range(2)) for i in range(2)),
        max(sum(gain(i, j, 1) for i in range(2)) for j in range(2)),
    ]
    pg.require(all(x <= bound for x, bound in zip(deviations, gains, strict=True)),
               "uncertified native incentive gain")
    return {"method": pg.CLARABEL_METHOD, "contract_version": pg.CLARABEL_VERSION,
            "backend_version": pg.CLARABEL_BACKEND_VERSION,
            "solver_note": "native_clarabel_raw_weights_with_certified_tolerance",
            "objective": "social_welfare", "status": "ApproximateOptimum",
            "joint_distribution": dict(zip(("00", "01", "10", "11"), weights, strict=True)),
            "joint_distribution_exact": None, "expected_payoffs": {"row": a, "column": b},
            "objective_value": float(objective), "objective_interval": [lo, hi],
            "primal_diagnostics": {"mass": float(mass), "mass_error_upper": checks["mass_error"],
                                   "maximum_negative_weight": checks["negative"],
                                   "maximum_weighted_gain_upper": gains, "within_tolerance": True},
            "certificate": {"stationarity_error_upper": checks["stationarity"],
                            "objective_gap_abs_upper": checks["gap"], "dual_nonnegative": True,
                            "within_tolerance": True, "tolerance": TOL}}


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
    doc = _rust(work, "io", request)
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


def native_games(paignia, uogto, presets, grid):
    """Use exact commit objects in a temporary Cargo workspace. Never modify the providers."""
    pg.require(type(grid) is int and 1 <= grid <= pg.MAX_GRID_DIVISIONS, "invalid grid_divisions")
    root = _pinned(paignia, pg.PAIGNIA_PINNED_REVISION)
    ontology = _pinned(uogto, pg.UOGTO_PINNED_REVISION)
    core = subprocess.check_output(["git", "show", f"{pg.UOGTO_PINNED_REVISION}:{CORE}"], cwd=ontology)
    pg.require(hashlib.sha256(core).hexdigest() == CORE_SHA256, "UOGTO release mismatch")
    archive = subprocess.check_output(["git", "archive", "--format=tar", pg.PAIGNIA_PINNED_REVISION,
                                       "Cargo.toml", "Cargo.lock", "crates/paignia-core",
                                       "crates/paignia-solve", "crates/paignia-io"], cwd=root)
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
            tree.extractall(work, filter="data")
        for crate in ("solve", "io"):
            directory = work / f"crates/paignia-{crate}/examples"
            directory.mkdir(exist_ok=True)
            with (directory / f"dhe_{crate}.rs").open("xb") as dest:
                dest.write(Path(__file__).with_name(f"paignia_{crate}.rs").read_bytes())
        for gid, cfg in sorted(presets.items()):
            def ratios(matrix):
                return [[Fraction(str(x)).as_integer_ratio() for x in row] for row in matrix]
            vertices = [{side: ratios(v[side]) for side in ("row_payoffs", "column_payoffs")}
                        for v in cfg["hull_vertices"]]
            game = cfg["representative_ce_game"]
            data = _rust(work, "solve", {"grid": grid, "vertices": vertices, "representative": game})
            result[gid] = _enclosure(data, cfg, grid), _equilibrium(data, game), _annotation(work, cfg)
    return result
