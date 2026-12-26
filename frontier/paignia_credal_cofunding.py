# SPDX-License-Identifier: Apache-2.0
"""Offline Australian strategic co-funding & credal Nash pipeline (TRACK-19-PR-2).

Mirrors exact ``edithatogo/paignia`` solver contracts and ``edithatogo/UOGTO``
JSON-LD game semantics to model:

1. **MBSP / UOMO co-investment & coverage-disclosure game** (Government vs MNO)
   with interval-bounded carrier backhaul/opex economics (refusing invented
   point ARPU/opex estimates).
2. **Commonwealth–State health/telecom cost-shifting game** (Commonwealth vs
   State Health) over bundled virtual-care/broadband co-funding vs deferring
   costs onto rural ED presentations and aeromedical retrieval.

Core solvers (pure Python 3.15 stdlib, exact ``fractions.Fraction`` math):
- ``enclose_credal_nash_2x2``: outer grid enclosure over a convex hull of 2x2
  bimatrix games matching ``paignia-solve/src/credal_nash.rs``.
- ``solve_correlated_equilibrium_2x2``: exact vertex enumeration over the 4D
  correlated-equilibrium polytope returning ``paignia``-shaped
  ``PrimalDiagnostics`` (``method = "paignia/clarabel-correlated-equilibrium"``).
- ``build_uogto_game_annotation``: deterministic UOGTO JSON-LD ontology annotation.

Guardrails:
- Australia-only (``AU``), public/open data only, ``emails_sent = 0``.
- ``modelled_scenario`` only; ``causal_estimate`` refused while ``TRACK-11``
  remains ``not_estimable`` (null ``causal_effect``, ``qaly_gain``, ``icer``).
- CARE principles: any ``ILOC``/``IARE`` stratum enforces a
  ``care_governance_receipt`` public-promotion hold.
- Standalone ``mchs`` deprecated (``standalone_mchs_dependency = None``).
- Platinum remains conceptual only (``src/medallion.rs`` stays 3-tier).
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.1"
SLICE_ID = "TRACK-19-PR-2"
COUNTRY_CODE = "AU"

PAIGNIA_PINNED_REVISION = "f3170c59563fcb92e44c4daa74601c6e100aa62b"
PAIGNIA_VERSION = "0.1.0"
UOGTO_PINNED_REVISION = "846d6c3fd31d4630a4da2a0295b9bcba8b345e49"
UOGTO_VERSION = "1.1.0"
CLARABEL_METHOD = "paignia/clarabel-correlated-equilibrium"
CLARABEL_VERSION = "1.0.0"
CLARABEL_BACKEND_VERSION = "0.11.1"

MAX_GRID_DIVISIONS = 128

ALLOWED_EPISTEMIC_CLASSES = frozenset({"modelled_scenario"})
ALLOWED_GEOGRAPHY_TYPES = frozenset({"SA3", "STE", "AUS", "ILOC", "IARE"})
CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
ALLOWED_OBJECTIVES = frozenset({"social_welfare", "row_payoff", "column_payoff"})


def _base_holds() -> dict[str, Any]:
    return {
        "country_code": COUNTRY_CODE,
        "epistemic_class": "modelled_scenario",
        "data_policy": "public_open_data_only",
        "external_outreach": "deferred_to_roadmap",
        "emails_sent": 0,
        "raw_snapshots_in_git": False,
        "standalone_mchs_deprecated": True,
        "standalone_mchs_dependency": None,
        "platinum_storage_tier_in_rust": False,
        "analytical_admission": False,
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


def _finite_float(value: Any, name: str) -> float:
    require(
        isinstance(value, (int, float)) and not isinstance(value, bool),
        f"{name} must be a real number",
    )
    out = float(value)
    require(math.isfinite(out), f"{name} must be finite")
    return out


def _to_fraction(value: Any, name: str) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    if isinstance(value, str):
        try:
            frac = Fraction(value)
        except ValueError as exc:
            raise ValueError(f"{name} must be a valid rational string") from exc
        return frac
    fval = _finite_float(value, name)
    return Fraction(str(fval))


def _no_symlink_destination(path: Path) -> Path:
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError(f"refusing symlink path component: {component}")
    return path


def validate_care_receipt(receipt: Any) -> bool:
    if not isinstance(receipt, dict):
        return False
    rid = receipt.get("receipt_id")
    signer = receipt.get("signed_by")
    return (
        isinstance(rid, str)
        and bool(rid.strip())
        and isinstance(signer, str)
        and bool(signer.strip())
    )


def _parse_bimatrix2(
    row_payoffs: list[list[Any]], col_payoffs: list[list[Any]], label: str
) -> tuple[
    tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
]:
    require(
        isinstance(row_payoffs, list)
        and len(row_payoffs) == 2
        and all(isinstance(r, list) and len(r) == 2 for r in row_payoffs),
        f"{label}.row_payoffs must be a 2x2 matrix",
    )
    require(
        isinstance(col_payoffs, list)
        and len(col_payoffs) == 2
        and all(isinstance(r, list) and len(r) == 2 for r in col_payoffs),
        f"{label}.column_payoffs must be a 2x2 matrix",
    )
    r_mat = (
        (
            _to_fraction(row_payoffs[0][0], f"{label}.row[0][0]"),
            _to_fraction(row_payoffs[0][1], f"{label}.row[0][1]"),
        ),
        (
            _to_fraction(row_payoffs[1][0], f"{label}.row[1][0]"),
            _to_fraction(row_payoffs[1][1], f"{label}.row[1][1]"),
        ),
    )
    c_mat = (
        (
            _to_fraction(col_payoffs[0][0], f"{label}.col[0][0]"),
            _to_fraction(col_payoffs[0][1], f"{label}.col[0][1]"),
        ),
        (
            _to_fraction(col_payoffs[1][0], f"{label}.col[1][0]"),
            _to_fraction(col_payoffs[1][1], f"{label}.col[1][1]"),
        ),
    )
    return r_mat, c_mat


def _extrema_at(
    r_mat: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    c_mat: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    p: Fraction,
    q: Fraction,
) -> tuple[list[Fraction], Fraction, tuple[Fraction, Fraction]]:
    p2 = Fraction(1) - p
    q2 = Fraction(1) - q
    row0 = q * r_mat[0][0] + q2 * r_mat[0][1]
    row1 = q * r_mat[1][0] + q2 * r_mat[1][1]
    col0 = p * c_mat[0][0] + p2 * c_mat[1][0]
    col1 = p * c_mat[0][1] + p2 * c_mat[1][1]
    u = p * row0 + p2 * row1
    v = q * col0 + q2 * col1
    gains = [row0 - u, row1 - u, col0 - v, col1 - v]
    return gains, max(gains), (u, v)


def _frac_bounds_dict(lo: Fraction, hi: Fraction) -> dict[str, Any]:
    return {
        "lower": round(float(lo), 6),
        "upper": round(float(hi), 6),
        "lower_exact": f"{lo.numerator}/{lo.denominator}",
        "upper_exact": f"{hi.numerator}/{hi.denominator}",
    }


def enclose_credal_nash_2x2(
    vertices: list[dict[str, Any]], *, grid_divisions: int = 32
) -> dict[str, Any]:
    """Exact outer enclosure of Nash equilibria over a convex hull of 2x2 games.

    Mirrors ``paignia-solve/src/credal_nash.rs``: on each closed grid cell
    ``[p_lo, p_hi] x [q_lo, q_hi]``, evaluates the four corners across every
    hull vertex. A cell is pruned iff some pure unilateral deviation has
    strictly positive minimum gain across the entire cell and payoff hull.
    """
    require(
        isinstance(vertices, list) and len(vertices) > 0,
        "the payoff hull needs at least one vertex",
    )
    require(
        isinstance(grid_divisions, int)
        and not isinstance(grid_divisions, bool)
        and 1 <= grid_divisions <= MAX_GRID_DIVISIONS,
        f"grid_divisions {grid_divisions} must be in 1..={MAX_GRID_DIVISIONS}",
    )

    games = [
        _parse_bimatrix2(v["row_payoffs"], v["column_payoffs"], f"vertex[{idx}]")
        for idx, v in enumerate(vertices)
    ]

    ticks = [Fraction(k, grid_divisions) for k in range(grid_divisions + 1)]
    p_min: Fraction | None = None
    p_max: Fraction | None = None
    q_min: Fraction | None = None
    q_max: Fraction | None = None
    u_min: Fraction | None = None
    u_max: Fraction | None = None
    v_min: Fraction | None = None
    v_max: Fraction | None = None
    max_dev_gain: Fraction | None = None
    retained = 0
    total = grid_divisions * grid_divisions

    for i in range(grid_divisions):
        p0, p1 = ticks[i], ticks[i + 1]
        for j in range(grid_divisions):
            q0, q1 = ticks[j], ticks[j + 1]
            min_gains: list[Fraction] | None = None
            cell_max_gain: Fraction | None = None
            cell_u_lo: Fraction | None = None
            cell_u_hi: Fraction | None = None
            cell_v_lo: Fraction | None = None
            cell_v_hi: Fraction | None = None

            for r_mat, c_mat in games:
                for pc, qc in ((p0, q0), (p0, q1), (p1, q0), (p1, q1)):
                    gains, g_max, (u, v) = _extrema_at(r_mat, c_mat, pc, qc)
                    if min_gains is None:
                        min_gains = list(gains)
                        cell_max_gain = g_max
                        cell_u_lo = cell_u_hi = u
                        cell_v_lo = cell_v_hi = v
                    else:
                        for idx in range(4):
                            min_gains[idx] = min(min_gains[idx], gains[idx])
                        assert cell_max_gain is not None
                        assert cell_u_lo is not None and cell_u_hi is not None
                        assert cell_v_lo is not None and cell_v_hi is not None
                        cell_max_gain = max(cell_max_gain, g_max)
                        cell_u_lo = min(cell_u_lo, u)
                        cell_u_hi = max(cell_u_hi, u)
                        cell_v_lo = min(cell_v_lo, v)
                        cell_v_hi = max(cell_v_hi, v)

            assert min_gains is not None and cell_max_gain is not None
            assert cell_u_lo is not None and cell_u_hi is not None
            assert cell_v_lo is not None and cell_v_hi is not None
            # Retain iff no pure deviation is strictly profitable everywhere in cell+hull.
            if all(g <= 0 for g in min_gains):
                retained += 1
                p_min = p0 if p_min is None else min(p_min, p0)
                p_max = p1 if p_max is None else max(p_max, p1)
                q_min = q0 if q_min is None else min(q_min, q0)
                q_max = q1 if q_max is None else max(q_max, q1)
                u_min = cell_u_lo if u_min is None else min(u_min, cell_u_lo)
                u_max = cell_u_hi if u_max is None else max(u_max, cell_u_hi)
                v_min = cell_v_lo if v_min is None else min(v_min, cell_v_lo)
                v_max = cell_v_hi if v_max is None else max(v_max, cell_v_hi)
                max_dev_gain = (
                    cell_max_gain
                    if max_dev_gain is None
                    else max(max_dev_gain, cell_max_gain)
                )

    require(retained > 0, "all cells were excluded from a nonempty finite game hull")
    assert p_min is not None and p_max is not None
    assert q_min is not None and q_max is not None
    assert u_min is not None and u_max is not None
    assert v_min is not None and v_max is not None
    assert max_dev_gain is not None

    return {
        "method": "paignia/credal-nash-2x2-outer-enclosure",
        "grid_divisions": grid_divisions,
        "total_cells": total,
        "retained_cells": retained,
        "vertex_count": len(games),
        "first_action_shares": {
            "row": _frac_bounds_dict(p_min, p_max),
            "column": _frac_bounds_dict(q_min, q_max),
        },
        "payoffs": {
            "row": _frac_bounds_dict(u_min, u_max),
            "column": _frac_bounds_dict(v_min, v_max),
        },
        "max_deviation_gain": round(float(max_dev_gain), 6),
        "max_deviation_gain_exact": f"{max_dev_gain.numerator}/{max_dev_gain.denominator}",
    }


def _solve_linear_4x4(
    mat: list[list[Fraction]], rhs: list[Fraction]
) -> list[Fraction] | None:
    """Exact Gaussian elimination with partial pivoting for a 4x4 rational system."""
    n = 4
    aug = [list(mat[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if aug[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            return None
        if pivot != col:
            aug[col], aug[pivot] = aug[pivot], aug[col]
        piv_val = aug[col][col]
        for c in range(col, n + 1):
            aug[col][c] /= piv_val
        for r in range(n):
            if r != col and aug[r][col] != 0:
                factor = aug[r][col]
                for c in range(col, n + 1):
                    aug[r][c] -= factor * aug[col][c]
    return [aug[i][n] for i in range(n)]


def solve_correlated_equilibrium_2x2(
    row_payoffs: list[list[Any]],
    col_payoffs: list[list[Any]],
    *,
    objective: str = "social_welfare",
    probability_tolerance: float = 1e-8,
    incentive_tolerance: tuple[float, float] = (1e-8, 1e-8),
) -> dict[str, Any]:
    """Exact vertex-enumeration CE solver for 2x2 games matching ``paignia`` contract.

    Variables are ordered ``z = [z_00, z_01, z_10, z_11]``. Solves:
    - ``sum(z) = 1``, ``z_k >= 0``
    - 4 linear incentive-compatibility constraints ``a_m . z <= 0``.
    Returns diagnostics compatible with ``paignia/clarabel-correlated-equilibrium``.
    """
    require(objective in ALLOWED_OBJECTIVES, f"unsupported objective: {objective!r}")
    prob_tol = _finite_float(probability_tolerance, "probability_tolerance")
    require(0.0 <= prob_tol < 1.0, "probability_tolerance must lie in [0, 1)")
    inc_tol = (
        _finite_float(incentive_tolerance[0], "incentive_tolerance[0]"),
        _finite_float(incentive_tolerance[1], "incentive_tolerance[1]"),
    )
    require(inc_tol[0] >= 0.0 and inc_tol[1] >= 0.0, "incentive_tolerance must be >= 0")

    r_mat, c_mat = _parse_bimatrix2(row_payoffs, col_payoffs, "ce_game")

    # Incentive constraints in form coeff . z <= 0 (deviation gain <= 0):
    # Row recommended 0 -> deviate to 1: (r10 - r00)*z00 + (r11 - r01)*z01 <= 0
    # Row recommended 1 -> deviate to 0: (r00 - r10)*z10 + (r01 - r11)*z11 <= 0
    # Col recommended 0 -> deviate to 1: (c01 - c00)*z00 + (c11 - c10)*z10 <= 0
    # Col recommended 1 -> deviate to 0: (c00 - c01)*z01 + (c10 - c11)*z11 <= 0
    zero = Fraction(0)
    one = Fraction(1)
    ic_rows: list[tuple[str, int, int, list[Fraction]]] = [
        (
            "row",
            0,
            1,
            [r_mat[1][0] - r_mat[0][0], r_mat[1][1] - r_mat[0][1], zero, zero],
        ),
        (
            "row",
            1,
            0,
            [zero, zero, r_mat[0][0] - r_mat[1][0], r_mat[0][1] - r_mat[1][1]],
        ),
        (
            "column",
            0,
            1,
            [c_mat[0][1] - c_mat[0][0], zero, c_mat[1][1] - c_mat[1][0], zero],
        ),
        (
            "column",
            1,
            0,
            [zero, c_mat[0][0] - c_mat[0][1], zero, c_mat[1][0] - c_mat[1][1]],
        ),
    ]

    # Inequality pool: 4 nonnegativity (-z_k <= 0) + 4 incentive rows (a . z <= 0).
    ineqs: list[list[Fraction]] = [
        [-one, zero, zero, zero],
        [zero, -one, zero, zero],
        [zero, zero, -one, zero],
        [zero, zero, zero, -one],
        *(row[3] for row in ic_rows),
    ]
    eq_row = [one, one, one, one]

    if objective == "social_welfare":
        obj_vec = [
            r_mat[0][0] + c_mat[0][0],
            r_mat[0][1] + c_mat[0][1],
            r_mat[1][0] + c_mat[1][0],
            r_mat[1][1] + c_mat[1][1],
        ]
    elif objective == "row_payoff":
        obj_vec = [r_mat[0][0], r_mat[0][1], r_mat[1][0], r_mat[1][1]]
    else:
        obj_vec = [c_mat[0][0], c_mat[0][1], c_mat[1][0], c_mat[1][1]]

    best_z: list[Fraction] | None = None
    best_obj: Fraction | None = None

    for idx_tuple in itertools.combinations(range(len(ineqs)), 3):
        mat = [eq_row, ineqs[idx_tuple[0]], ineqs[idx_tuple[1]], ineqs[idx_tuple[2]]]
        rhs = [one, zero, zero, zero]
        cand = _solve_linear_4x4(mat, rhs)
        if cand is None:
            continue
        if any(sum(a * z for a, z in zip(inq, cand, strict=True)) > 0 for inq in ineqs):
            continue
        val = sum(c * z for c, z in zip(obj_vec, cand, strict=True))
        if best_obj is None or val > best_obj:
            best_obj = val
            best_z = cand

    require(best_z is not None and best_obj is not None, "no feasible CE vertex found")
    assert best_z is not None and best_obj is not None

    row_ev = (
        best_z[0] * r_mat[0][0]
        + best_z[1] * r_mat[0][1]
        + best_z[2] * r_mat[1][0]
        + best_z[3] * r_mat[1][1]
    )
    col_ev = (
        best_z[0] * c_mat[0][0]
        + best_z[1] * c_mat[0][1]
        + best_z[2] * c_mat[1][0]
        + best_z[3] * c_mat[1][1]
    )
    mass = sum(best_z, zero)
    mass_err = abs(float(mass - one))
    max_neg = max(0.0, max(-float(z) for z in best_z))

    incentives: list[dict[str, Any]] = []
    max_gain_row = 0.0
    max_gain_col = 0.0
    for player, rec, dev, vec in ic_rows:
        weighted_gain = sum(a * z for a, z in zip(vec, best_z, strict=True))
        if player == "row":
            rec_mass = best_z[0] + best_z[1] if rec == 0 else best_z[2] + best_z[3]
            max_gain_row = max(max_gain_row, float(weighted_gain))
        else:
            rec_mass = best_z[0] + best_z[2] if rec == 0 else best_z[1] + best_z[3]
            max_gain_col = max(max_gain_col, float(weighted_gain))
        incentives.append(
            {
                "player": player,
                "recommendation": rec,
                "deviation": dev,
                "recommendation_mass": round(float(rec_mass), 8),
                "weighted_gain": round(float(weighted_gain), 12),
                "conditional_gain": (
                    round(float(weighted_gain / rec_mass), 12) if rec_mass > 0 else None
                ),
            }
        )

    within_tol = (
        mass_err <= prob_tol
        and max_neg <= prob_tol
        and max_gain_row <= inc_tol[0]
        and max_gain_col <= inc_tol[1]
    )
    return {
        "method": CLARABEL_METHOD,
        "contract_version": CLARABEL_VERSION,
        "backend_version": CLARABEL_BACKEND_VERSION,
        "solver_note": "exact_2x2_vertex_enumeration_reference_not_clarabel_native_runtime",
        "objective": objective,
        "status": "ApproximateOptimum" if within_tol else "ResidualRejected",
        "joint_distribution": {
            "00": round(float(best_z[0]), 8),
            "01": round(float(best_z[1]), 8),
            "10": round(float(best_z[2]), 8),
            "11": round(float(best_z[3]), 8),
        },
        "joint_distribution_exact": [f"{z.numerator}/{z.denominator}" for z in best_z],
        "expected_payoffs": {
            "row": round(float(row_ev), 6),
            "column": round(float(col_ev), 6),
        },
        "objective_value": round(float(best_obj), 6),
        "primal_diagnostics": {
            "mass": round(float(mass), 12),
            "mass_error_upper": mass_err,
            "maximum_negative_weight": max_neg,
            "maximum_weighted_gain_upper": [max_gain_row, max_gain_col],
            "incentives": incentives,
            "within_tolerance": within_tol,
        },
    }


def build_uogto_game_annotation(
    *,
    game_id: str,
    title: str,
    row_player: str,
    row_actions: tuple[str, str],
    col_player: str,
    col_actions: tuple[str, str],
) -> dict[str, Any]:
    """Emit deterministic UOGTO JSON-LD semantic annotation for a 2x2 strategic game."""
    return {
        "@context": {
            "uogto": "https://edithatogo.github.io/UOGTO/ontologies/core#",
            "dcterms": "http://purl.org/dc/terms/",
        },
        "@id": f"urn:digitalequity:track19:{game_id}",
        "@type": "uogto:NormalFormGame",
        "dcterms:title": title,
        "uogto:version": UOGTO_VERSION,
        "uogto:pinnedRevision": UOGTO_PINNED_REVISION,
        "uogto:epistemicClass": "modelled_scenario",
        "uogto:payoffSemantics": "interval_bounded_credal_hull_not_point_arpu",
        "uogto:players": [
            {
                "@id": f"urn:digitalequity:track19:{game_id}:player:row",
                "uogto:label": row_player,
                "uogto:actions": [
                    {
                        "@id": f"urn:digitalequity:track19:{game_id}:row:{row_actions[0]}",
                        "uogto:label": row_actions[0],
                    },
                    {
                        "@id": f"urn:digitalequity:track19:{game_id}:row:{row_actions[1]}",
                        "uogto:label": row_actions[1],
                    },
                ],
            },
            {
                "@id": f"urn:digitalequity:track19:{game_id}:player:column",
                "uogto:label": col_player,
                "uogto:actions": [
                    {
                        "@id": f"urn:digitalequity:track19:{game_id}:col:{col_actions[0]}",
                        "uogto:label": col_actions[0],
                    },
                    {
                        "@id": f"urn:digitalequity:track19:{game_id}:col:{col_actions[1]}",
                        "uogto:label": col_actions[1],
                    },
                ],
            },
        ],
    }


def default_australian_games() -> dict[str, dict[str, Any]]:
    """Canonical Australia 2x2 interval-bounded strategic co-funding games."""
    return {
        "mbsp_uomo_coinvestment_disclosure": {
            "game_id": "mbsp_uomo_coinvestment_disclosure",
            "title": "MBSP/UOMO Co-Investment & Coverage-Disclosure Game (AU)",
            "row_player": "Australian Government (DoITRDCA)",
            "row_actions": ("targeted_bundled_subsidy", "outdoor_only_mandate"),
            "col_player": "Mobile Network Operator (MNO)",
            "col_actions": ("co_invest_and_disclose", "minimal_compliance"),
            # 4-vertex payoff hull reflecting uncertain commercial backhaul/opex ranges
            # (normalised utility units; never point ARPU/opex claims).
            "hull_vertices": [
                {
                    "label": "low_backhaul_cost_high_disclosure_value",
                    "row_payoffs": [[8.0, 2.0], [5.0, 4.0]],
                    "column_payoffs": [[7.0, 5.0], [4.0, 3.0]],
                },
                {
                    "label": "high_backhaul_cost_high_disclosure_value",
                    "row_payoffs": [[7.0, 1.0], [4.0, 3.0]],
                    "column_payoffs": [[5.0, 4.0], [2.0, 3.5]],
                },
                {
                    "label": "low_backhaul_cost_low_disclosure_value",
                    "row_payoffs": [[7.5, 1.5], [4.5, 3.5]],
                    "column_payoffs": [[6.0, 5.5], [3.5, 4.0]],
                },
                {
                    "label": "high_backhaul_cost_low_disclosure_value",
                    "row_payoffs": [[6.5, 1.0], [3.5, 3.0]],
                    "column_payoffs": [[4.5, 4.2], [1.5, 4.0]],
                },
            ],
            "representative_ce_game": {
                "row_payoffs": [[7.25, 1.375], [4.25, 3.375]],
                "column_payoffs": [[5.625, 4.675], [2.75, 3.625]],
            },
        },
        "commonwealth_state_cost_shifting": {
            "game_id": "commonwealth_state_cost_shifting",
            "title": "Commonwealth–State Health/Telecom Cost-Shifting Game (AU)",
            "row_player": "Commonwealth (MBS/NBN/UOMO)",
            "row_actions": ("bundled_cofunding", "status_quo_mbs_only"),
            "col_player": "State Health (Qld/NSW/NT HHS)",
            "col_actions": ("virtual_care_and_resilience", "defer_to_ed_retrieval"),
            "hull_vertices": [
                {
                    "label": "lower_retrieval_surge_pressure",
                    "row_payoffs": [[6.0, 2.0], [7.0, 3.0]],
                    "column_payoffs": [[6.0, 7.0], [2.0, 3.0]],
                },
                {
                    "label": "higher_retrieval_surge_pressure",
                    "row_payoffs": [[7.0, 1.5], [6.5, 2.5]],
                    "column_payoffs": [[7.0, 6.0], [2.5, 2.0]],
                },
                {
                    "label": "high_co_funding_transaction_cost",
                    "row_payoffs": [[5.5, 1.0], [6.0, 2.5]],
                    "column_payoffs": [[5.5, 6.5], [1.5, 2.5]],
                },
                {
                    "label": "cyclone_resilience_dividend",
                    "row_payoffs": [[8.0, 2.0], [6.5, 2.0]],
                    "column_payoffs": [[8.0, 5.5], [2.5, 1.5]],
                },
            ],
            "representative_ce_game": {
                "row_payoffs": [[6.625, 1.625], [6.5, 2.5]],
                "column_payoffs": [[6.625, 6.25], [2.125, 2.25]],
            },
        },
    }


def evaluate_strata_governance(
    strata: list[dict[str, Any]] | None = None,
    *,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    records = list(strata or [])
    care_count = 0
    for idx, rec in enumerate(records):
        require(isinstance(rec, dict), f"strata[{idx}] must be an object")
        require(
            rec.get("country_code", COUNTRY_CODE) == COUNTRY_CODE,
            f"Only Australia (AU) strata are permitted; got {rec.get('country_code')!r}",
        )
        geo = rec.get("geography_type", "SA3")
        require(
            isinstance(geo, str) and geo in ALLOWED_GEOGRAPHY_TYPES,
            f"Unsupported geography_type: {geo!r}",
        )
        eclass = rec.get("epistemic_class", "modelled_scenario")
        if eclass == "causal_estimate":
            raise ValueError(
                "causal_estimate is refused while TRACK-11 remains not_estimable."
            )
        require(
            eclass in ALLOWED_EPISTEMIC_CLASSES,
            f"TRACK-19-PR-2 strata must carry epistemic_class='modelled_scenario'; got {eclass!r}",
        )
        if geo in CARE_GEOGRAPHY_TYPES:
            care_count += 1
    receipt_valid = validate_care_receipt(care_governance_receipt)
    return {
        "strata_count": len(records),
        "care_strata_count": care_count,
        "care_governance_receipt_supplied": receipt_valid,
        "public_promotion_hold": care_count > 0 and not receipt_valid,
        "emails_sent": 0,
    }


def run_cofunding_pipeline(
    *,
    grid_divisions: int = 32,
    country_code: str = COUNTRY_CODE,
    epistemic_class: str = "modelled_scenario",
    strata: list[dict[str, Any]] | None = None,
    care_governance_receipt: dict[str, Any] | None = None,
    paignia_root: Path | None = None,
    uogto_root: Path | None = None,
) -> dict[str, Any]:
    require(
        country_code == COUNTRY_CODE,
        f"Only Australia (AU) is permitted; got {country_code!r}.",
    )
    if epistemic_class == "causal_estimate":
        raise ValueError(
            "causal_estimate is refused while TRACK-11 remains not_estimable."
        )
    require(
        epistemic_class in ALLOWED_EPISTEMIC_CLASSES,
        f"Unsupported epistemic_class: {epistemic_class!r}.",
    )

    governance = evaluate_strata_governance(
        strata, care_governance_receipt=care_governance_receipt
    )
    presets = default_australian_games()
    native = None
    if paignia_root is not None or uogto_root is not None:
        if not __package__:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from frontier.paignia_provider import CORE_SHA256, native_games
        native = native_games(paignia_root, uogto_root, presets, grid_divisions)
    games_out: dict[str, dict[str, Any]] = {}
    for gid in sorted(presets):
        cfg = presets[gid]
        if native is not None:
            credal, ce, uogto_doc = native[gid]
        else:
            credal = enclose_credal_nash_2x2(
                cfg["hull_vertices"], grid_divisions=grid_divisions
            )
            ce = solve_correlated_equilibrium_2x2(
                cfg["representative_ce_game"]["row_payoffs"],
                cfg["representative_ce_game"]["column_payoffs"],
                objective="social_welfare",
            )
            uogto_doc = build_uogto_game_annotation(
                game_id=gid,
                title=cfg["title"],
                row_player=cfg["row_player"],
                row_actions=cfg["row_actions"],
                col_player=cfg["col_player"],
                col_actions=cfg["col_actions"],
            )
        games_out[gid] = {
            "game_id": gid,
            "title": cfg["title"],
            "point_arpu_opex_claimed": False,
            "credal_nash_enclosure": credal,
            "correlated_equilibrium": ce,
            "uogto_annotation": uogto_doc,
            "paignia_requests": {
                "credal_nash": {
                    "operation": "enclose_credal_nash_2x2",
                    "grid_divisions": grid_divisions,
                    "vertices": cfg["hull_vertices"],
                },
                "correlated_equilibrium": {
                    "operation": "solve_correlated_equilibrium_2x2",
                    "method": CLARABEL_METHOD,
                    "row_payoffs": cfg["representative_ce_game"]["row_payoffs"],
                    "column_payoffs": cfg["representative_ce_game"]["column_payoffs"],
                    "objective": "social_welfare",
                },
            },
        }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "offline": True,
        "synthetic_demonstration": True,
        "data_origin": "synthetic_benchmark_not_empirical_au_data",
        "grid_divisions": grid_divisions,
        "provider_pins": {
            "paignia_revision": PAIGNIA_PINNED_REVISION,
            "paignia_version": PAIGNIA_VERSION,
            "uogto_revision": UOGTO_PINNED_REVISION,
            "uogto_version": UOGTO_VERSION,
            "clarabel_method": CLARABEL_METHOD,
            "clarabel_version": CLARABEL_VERSION,
            "clarabel_backend_version": CLARABEL_BACKEND_VERSION,
        },
        "governance": governance,
        "games": games_out,
        **_base_holds(),
    }
    if native is not None:
        payload["provider_execution"] = {
            "mode": "paignia_solve_and_io", "uogto_core_sha256": CORE_SHA256,
            "annotation_schema": "paignia_export_v1", "normal_form_class_declared_in_core": False,
            "ontology_entailment_claimed": False,
        }
    manifest_bytes = json.dumps(
        {"grid_divisions": grid_divisions, "games": games_out},
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")
    payload["deterministic_replay_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--paignia-requests", type=Path, default=None)
    parser.add_argument("--grid-divisions", type=int, default=32)
    parser.add_argument("--paignia-root", type=Path)
    parser.add_argument("--uogto-root", type=Path)
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        req_path = (
            _no_symlink_destination(args.paignia_requests)
            if args.paignia_requests is not None
            else None
        )
        destinations = [p.resolve() for p in (out_path, req_path) if p is not None]
        require(
            len(set(destinations)) == len(destinations),
            "output paths must be distinct resolved destinations",
        )

        bundle = run_cofunding_pipeline(grid_divisions=args.grid_divisions,
                                        paignia_root=args.paignia_root, uogto_root=args.uogto_root)
        out_bytes = (
            json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)

        if req_path is not None:
            reqs = {
                "schema_version": SCHEMA_VERSION,
                "slice_id": SLICE_ID,
                "provider_pins": bundle["provider_pins"],
                "games": {
                    k: bundle["games"][k]["paignia_requests"]
                    for k in sorted(bundle["games"])
                },
            }
            req_bytes = (
                json.dumps(reqs, indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode("utf-8")
            req_path.parent.mkdir(parents=True, exist_ok=True)
            req_path.write_bytes(req_bytes)

        print(
            json.dumps(
                {
                    "status": "ok",
                    "slice_id": SLICE_ID,
                    "epistemic_class": bundle["epistemic_class"],
                    "game_count": len(bundle["games"]),
                    "deterministic_replay_sha256": bundle[
                        "deterministic_replay_sha256"
                    ],
                    "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
                }
            )
        )
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
