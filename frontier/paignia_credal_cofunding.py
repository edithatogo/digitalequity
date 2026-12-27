# SPDX-License-Identifier: Apache-2.0
"""Offline Australian strategic co-funding & credal Nash pipeline (TRACK-19-PR-2).

Uses pinned ``edithatogo/paignia`` solver contracts and ``edithatogo/UOGTO``
JSON-LD game semantics to model:

1. **MBSP / UOMO co-investment & coverage-disclosure game** (Government vs MNO)
   with interval-bounded carrier backhaul/opex economics (refusing invented
   point ARPU/opex estimates).
2. **Commonwealth–State health/telecom cost-shifting game** (Commonwealth vs
   State Health) over bundled virtual-care/broadband co-funding vs deferring
   costs onto rural ED presentations and aeromedical retrieval.

The runtime requires both reviewed providers, Rust 1.100.1, PyArrow and
jsonschema. See docs/paignia-runtime.md. The standalone equilibrium API
requires a verified rational witness. The pipeline exposes the unrounded
provider decision and diagnostics.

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
import json
import math
import os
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
        except (ValueError, ZeroDivisionError) as exc:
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


def _frac_bounds_dict(lo: Fraction, hi: Fraction) -> dict[str, Any]:
    return {
        "lower": round(float(lo), 6),
        "upper": round(float(hi), 6),
        "lower_exact": f"{lo.numerator}/{lo.denominator}",
        "upper_exact": f"{hi.numerator}/{hi.denominator}",
    }


def _provider():
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from frontier import paignia_provider
    return paignia_provider


def _roots(paignia=None, uogto=None):
    if paignia is None and uogto is None:
        paignia = os.environ.get("DHE_PAIGNIA_ROOT")
        uogto = os.environ.get("DHE_UOGTO_ROOT")
        require(paignia and uogto and Path(paignia).is_absolute() and Path(uogto).is_absolute(),
                "set both pinned provider paths DHE_PAIGNIA_ROOT and DHE_UOGTO_ROOT to absolute paths")
    require(paignia is not None and uogto is not None, "both pinned provider checkouts are required")
    return Path(paignia), Path(uogto)


def enclose_credal_nash_2x2(
    vertices: list[dict[str, Any]], *, grid_divisions: int = 32,
    paignia_root: Path | None = None, uogto_root: Path | None = None,
) -> dict[str, Any]:
    """Use Paignia's exact outer grid enclosure for a 2x2 payoff hull."""
    require(isinstance(vertices, list) and vertices, "the payoff hull needs at least one vertex")
    require(type(grid_divisions) is int and 1 <= grid_divisions <= MAX_GRID_DIVISIONS,
            f"grid_divisions must be in 1..={MAX_GRID_DIVISIONS}")
    games = []
    for index, entry in enumerate(vertices):
        require(isinstance(entry, dict), "expected a vertex object")
        row, col = _parse_bimatrix2(entry.get("row_payoffs"), entry.get("column_payoffs"), f"vertex[{index}]")
        require(all(-(2**63) <= x.numerator < 2**63 and x.denominator < 2**63
                    for matrix in (row, col) for pair in matrix for x in pair),
                "payoff fraction exceeds the signed 64-bit exchange")
        games.append({"row_payoffs": row, "column_payoffs": col})
    provider = _provider()
    with provider.workspace(*_roots(paignia_root, uogto_root)) as work:
        return provider.enclose(work, games, grid_divisions)


def solve_correlated_equilibrium_2x2(
    row_payoffs: list[list[Any]], col_payoffs: list[list[Any]], *,
    objective: str = "social_welfare", probability_tolerance: float = 1e-8,
    incentive_tolerance: tuple[float, float] = (1e-8, 1e-8),
    paignia_root: Path | None = None, uogto_root: Path | None = None,
) -> dict[str, Any]:
    """Require an exact rational certificate in addition to the raw provider answer."""
    require(isinstance(objective, str) and objective in ALLOWED_OBJECTIVES, f"unsupported objective: {objective!r}")
    require(0 <= _finite_float(probability_tolerance, "probability_tolerance") < 1,
            "probability_tolerance must lie in [0, 1)")
    require(isinstance(incentive_tolerance, (tuple, list)) and len(incentive_tolerance) == 2
            and all(_finite_float(t, "incentive_tolerance") >= 0 for t in incentive_tolerance),
            "incentive_tolerance must contain two nonnegative numbers")
    row, column = _parse_bimatrix2(row_payoffs, col_payoffs, "ce_game")
    exact = {"row_payoffs": row, "column_payoffs": column}
    try:
        raw = {name: [list(map(float, pair)) for pair in matrix] for name, matrix in exact.items()}
    except OverflowError as exc:
        raise ValueError("payoff exceeds native binary64 support") from exc
    provider = _provider()
    with provider.workspace(*_roots(paignia_root, uogto_root)) as work:
        result = provider.optimize(work, raw, objective, check_ceiling=False)
    # The returned rational witness must have zero residuals for every allowed tolerance.
    return provider.exact_witness(result, exact)


def build_uogto_game_annotation(
    *, game_id: str, title: str, row_player: str, row_actions: tuple[str, str],
    col_player: str, col_actions: tuple[str, str],
    paignia_root: Path | None = None, uogto_root: Path | None = None,
) -> dict[str, Any]:
    """Export a 2x2 annotation through Paignia against the pinned UOGTO core."""
    require(all(isinstance(actions, (list, tuple)) and len(actions) == 2 for actions in (row_actions, col_actions)),
            "each player needs two actions")
    require(all(isinstance(s, str) and s.strip() for s in
                (game_id, title, row_player, col_player, *row_actions, *col_actions))
            and len(set(row_actions)) == len(set(col_actions)) == 2, "missing or repeated game labels")
    provider = _provider()
    with provider.workspace(*_roots(paignia_root, uogto_root)) as work:
        return provider._annotation(work, dict(game_id=game_id, title=title, row_player=row_player,
                                                row_actions=row_actions, col_player=col_player,
                                                col_actions=col_actions))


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
    provider = _provider()
    native = provider.native_games(*_roots(paignia_root, uogto_root), presets, grid_divisions)
    games_out: dict[str, dict[str, Any]] = {}
    for gid in sorted(presets):
        cfg = presets[gid]
        credal, ce, uogto_doc = native[gid]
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
    payload["provider_execution"] = {
        "mode": "paignia_solve_and_io", "uogto_core_sha256": provider.CORE_SHA256,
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
