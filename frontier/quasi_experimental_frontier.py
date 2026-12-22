# SPDX-License-Identifier: Apache-2.0
"""Offline quasi-experimental & non-linear frontier module for TRACK-17-PR-3.

Pure Python standard-library implementation providing:
1. ``assess_3g_shutdown_feasibility``: National Australian SA3 panel
   feasibility checker for the October 2024 3G shutdown (with the January 2024
   TPG shutdown anticipation window, suppression preservation, and CARE
   ILOC/IARE governance holds).
2. ``compute_honest_did_bounds``: HonestDiD-style sensitivity bounds under
   ``relative_magnitudes`` and ``smoothness`` restrictions, returning robust
   confidence intervals and exact breakdown ``M*``.
3. ``compute_manski_bounds``: Worst-case Manski ATE bounds incorporating
   missingness/suppression shares plus optional MTR and MTS tightening.
4. ``scope_reversible_did_extension``: Design contract scoping reversible and
   continuous-dose DiD alongside ``tools/outcomes_estimator.py`` (untouched).
5. ``fit_mars_digital_cliff``, ``export_mars_model_spec``, and
   ``predict_mars_model_spec``: Pure-Python forward/backward MARS hinge-basis
   and degree-2 interaction spline discovery with K-fold CV and portable JSON
   model spec compatible with ``edithatogo/mars`` ``pymars/_model_spec.py``.

Epistemic & governance guardrails:
- Australia-only, public/open data only, zero external outreach.
- ``TRACK-11`` empirical statuses stay ``not_estimable`` with null
  ``causal_effect``, ``qaly_gain``, and ``icer`` outputs.
- Feasibility checks emit ``exploratory_feasibility``; bounds emit
  ``partial_id_bound``; ``mars`` outputs emit ``modelled_scenario``.
- Default CLI synthetic inputs are stamped ``synthetic_demonstration = true``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.1"
MODEL_SPEC_VERSION = "1.0"
MARS_PINNED_REVISION = "dfc8a8c0139c00a55296e2994e97d1b1a029b202"
COUNTRY_CODE = "AU"

TPG_3G_SHUTDOWN_MONTH = "2024-01"
SHUTDOWN_3G_ANCHOR_MONTH = "2024-10"

CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
ALLOWED_VALUE_STATUSES = frozenset(
    {"observed", "suppressed", "missing", "not_applicable"}
)
ALLOWED_HONEST_METHODS = frozenset({"relative_magnitudes", "smoothness"})
ALLOWED_MTR_DIRECTIONS = frozenset({"nonnegative", "nonpositive"})

SA3_CODE_RE = re.compile(r"^[1-9]\d{4}\Z")
MONTH_PERIOD_RE = re.compile(r"^(20\d{2})-(0[1-9]|1[0-2])\Z")
FY_PERIOD_RE = re.compile(r"^(20\d{2})-(\d{2})\Z")
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")


def _base_holds() -> dict[str, Any]:
    return {
        "track_11_causal_status": "not_estimable",
        "track_11_economic_status": "not_estimable",
        "empirical_design_accepted": False,
        "economic_model_accepted": False,
        "causal_effect": None,
        "qaly_gain": None,
        "icer": None,
        "emails_sent": 0,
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


def _positive_int(value: Any, name: str, minimum: int = 1) -> int:
    require(
        isinstance(value, int) and not isinstance(value, bool) and value >= minimum,
        f"{name} must be an integer >= {minimum}",
    )
    return value


def _strict_json_loads(raw: bytes) -> Any:
    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            require(k not in obj, f"duplicate JSON key: {k!r}")
            obj[k] = v
        return obj

    def _no_nonfinite(token: str) -> None:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_no_dups,
        parse_constant=_no_nonfinite,
    )


def _no_symlink_destination(path: Path) -> Path:
    require(bool(path.parts), "output path must be non-empty")
    require(".." not in path.parts, "output path must not contain '..'")
    current = Path("/") if path.is_absolute() else Path(".")
    for part in path.parts:
        if part in ("/", "."):
            continue
        current = current / part
        require(not current.is_symlink(), f"refusing symlink path component: {current}")
    return path.resolve()


def _parse_period_key(period: str) -> tuple[int, int]:
    """Map YYYY-MM or YYYY-YY into an ordered (year, month) comparison key."""
    m = MONTH_PERIOD_RE.fullmatch(period)
    if m:
        return int(m.group(1)), int(m.group(2))
    f = FY_PERIOD_RE.fullmatch(period)
    if f:
        start_year = int(f.group(1))
        end_two = int(f.group(2))
        require(
            end_two == (start_year + 1) % 100,
            f"invalid Australian financial year period: {period!r}",
        )
        return start_year + 1, 6
    raise ValueError(f"unsupported period format (use YYYY-MM or YYYY-YY): {period!r}")


def _validate_care_receipt(receipt: dict[str, Any] | None) -> bool:
    if not isinstance(receipt, dict):
        return False
    receipt_id = receipt.get("receipt_id")
    signed_by = receipt.get("signed_by")
    return (
        isinstance(receipt_id, str)
        and bool(receipt_id.strip())
        and isinstance(signed_by, str)
        and bool(signed_by.strip())
    )


def assess_3g_shutdown_feasibility(
    panel_rows: list[dict[str, Any]],
    *,
    min_clusters: int = 20,
    min_treated: int = 5,
    min_control: int = 5,
    min_pre_periods: int = 3,
    min_post_periods: int = 2,
    high_exposure_threshold: float = 0.5,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check national SA3 feasibility for the October 2024 3G shutdown."""
    require(
        isinstance(panel_rows, list) and bool(panel_rows),
        "panel_rows must be a non-empty list",
    )
    _positive_int(min_clusters, "min_clusters", 1)
    _positive_int(min_treated, "min_treated", 1)
    _positive_int(min_control, "min_control", 1)
    _positive_int(min_pre_periods, "min_pre_periods", 1)
    _positive_int(min_post_periods, "min_post_periods", 1)
    thresh = _finite_float(high_exposure_threshold, "high_exposure_threshold")
    require(0.0 < thresh < 1.0, "high_exposure_threshold must lie in (0, 1)")

    tpg_key = _parse_period_key(TPG_3G_SHUTDOWN_MONTH)
    anchor_key = _parse_period_key(SHUTDOWN_3G_ANCHOR_MONTH)

    seen_keys: set[tuple[str, str]] = set()
    sa3_exposure: dict[str, float] = {}
    sa3_observed_periods: dict[str, set[tuple[int, int]]] = {}
    period_keys: dict[str, tuple[int, int]] = {}
    status_counts = {s: 0 for s in sorted(ALLOWED_VALUE_STATUSES)}
    care_rows_present = 0

    for row in panel_rows:
        require(isinstance(row, dict), "panel row must be a JSON object")
        sa3 = row.get("sa3_code")
        require(
            isinstance(sa3, str) and SA3_CODE_RE.fullmatch(sa3) is not None,
            f"invalid Australian 5-digit sa3_code: {sa3!r}",
        )
        period = row.get("period")
        require(isinstance(period, str), f"period must be a string: {period!r}")
        pkey = _parse_period_key(period)
        row_key = (sa3, period)
        require(row_key not in seen_keys, f"duplicate (sa3_code, period): {row_key}")
        seen_keys.add(row_key)
        period_keys[period] = pkey

        exposure = _finite_float(row.get("exposure_intensity"), "exposure_intensity")
        require(
            0.0 <= exposure <= 1.0,
            f"exposure_intensity out of [0, 1] for {sa3}: {exposure}",
        )
        if sa3 in sa3_exposure:
            require(
                abs(sa3_exposure[sa3] - exposure) <= 1e-9,
                f"inconsistent exposure_intensity for {sa3}",
            )
        else:
            sa3_exposure[sa3] = exposure

        vstatus = row.get("value_status")
        require(
            vstatus in ALLOWED_VALUE_STATUSES,
            f"invalid value_status for {row_key}: {vstatus!r}",
        )
        val = row.get("outcome_value")
        if vstatus == "observed":
            _finite_float(val, f"outcome_value[{sa3},{period}]")
            sa3_observed_periods.setdefault(sa3, set()).add(pkey)
        else:
            require(
                val is None,
                f"non-observed row {row_key} must keep outcome_value=None (never zero-coerced)",
            )
        status_counts[vstatus] += 1

        geo_type = row.get("geography_type", "SA3")
        if geo_type in CARE_GEOGRAPHY_TYPES:
            care_rows_present += 1

    unsuppressed_sa3s = sorted(sa3_observed_periods)
    high_exp_sa3s = [s for s in unsuppressed_sa3s if sa3_exposure[s] >= thresh]
    low_exp_sa3s = [s for s in unsuppressed_sa3s if sa3_exposure[s] < thresh]
    all_exposures = [sa3_exposure[s] for s in unsuppressed_sa3s]
    exposure_spread = (
        round(max(all_exposures) - min(all_exposures), 6) if all_exposures else 0.0
    )

    clean_pre_periods = sorted(p for p, k in period_keys.items() if k < tpg_key)
    anticipation_periods = sorted(
        p for p, k in period_keys.items() if tpg_key <= k <= anchor_key
    )
    post_periods = sorted(p for p, k in period_keys.items() if k > anchor_key)

    checks = {
        "independent_clusters_ok": len(unsuppressed_sa3s) >= min_clusters,
        "high_exposure_support_ok": len(high_exp_sa3s) >= min_treated,
        "low_exposure_support_ok": len(low_exp_sa3s) >= min_control,
        "clean_pre_periods_ok": len(clean_pre_periods) >= min_pre_periods,
        "post_periods_ok": len(post_periods) >= min_post_periods,
        "exposure_variation_ok": exposure_spread > 0.0,
    }
    blockers: list[str] = []
    if not checks["independent_clusters_ok"]:
        blockers.append(
            f"only {len(unsuppressed_sa3s)} unsuppressed SA3s (< {min_clusters})"
        )
    if not checks["high_exposure_support_ok"]:
        blockers.append(
            f"only {len(high_exp_sa3s)} high-exposure SA3s (< {min_treated})"
        )
    if not checks["low_exposure_support_ok"]:
        blockers.append(f"only {len(low_exp_sa3s)} low-exposure SA3s (< {min_control})")
    if not checks["clean_pre_periods_ok"]:
        blockers.append(
            f"only {len(clean_pre_periods)} clean pre-periods before "
            f"{TPG_3G_SHUTDOWN_MONTH} (< {min_pre_periods})"
        )
    if not checks["post_periods_ok"]:
        blockers.append(
            f"only {len(post_periods)} post-periods after "
            f"{SHUTDOWN_3G_ANCHOR_MONTH} (< {min_post_periods})"
        )
    if not checks["exposure_variation_ok"]:
        blockers.append("exposure_intensity has zero variation across SA3s")

    care_receipt_valid = _validate_care_receipt(care_governance_receipt)
    care_hold = care_rows_present > 0 and not care_receipt_valid

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "oct_2024_3g_shutdown_feasibility",
        "epistemic_class": "exploratory_feasibility",
        "country_code": COUNTRY_CODE,
        "tpg_anticipation_start": TPG_3G_SHUTDOWN_MONTH,
        "national_shutdown_anchor": SHUTDOWN_3G_ANCHOR_MONTH,
        "total_panel_rows": len(panel_rows),
        "total_sa3s": len(sa3_exposure),
        "unsuppressed_sa3s": len(unsuppressed_sa3s),
        "high_exposure_sa3s": len(high_exp_sa3s),
        "low_exposure_sa3s": len(low_exp_sa3s),
        "exposure_spread": exposure_spread,
        "clean_pre_periods": clean_pre_periods,
        "anticipation_window_periods": anticipation_periods,
        "post_periods": post_periods,
        "value_status_counts": status_counts,
        "suppressed_coerced_to_zero": False,
        "checks": checks,
        "blockers": blockers,
        "verdict": "candidate_for_design_review"
        if not blockers
        else "insufficient_support",
        "caveats": [
            "Carrier-staggered closures (Jan 2024 TPG, Oct 2024 Telstra/Optus) create anticipation risk.",
            "SA3 boundaries do not enclose radio footprints or patient travel (SUTVA/spillover risk).",
            "Aggregate SA3 outcomes do not identify individual handset/device 3G dependency.",
            "Feasibility check is not causal identification; TRACK-11 remains not_estimable.",
        ],
        "care_safeguards": {
            "first_nations_strata_present": care_rows_present > 0,
            "care_rows_count": care_rows_present,
            "care_governance_receipt_supplied": care_receipt_valid,
            "public_promotion_hold": care_hold,
        },
        **_base_holds(),
    }


def compute_honest_did_bounds(
    pre_estimates: list[float],
    post_estimate: float,
    se_post: float,
    *,
    m_grid: tuple[float, ...] | list[float] = (0.0, 0.5, 1.0, 2.0),
    method: str = "relative_magnitudes",
    post_horizon: int = 1,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Compute HonestDiD-style sensitivity bounds and exact breakdown M*."""
    require(
        method in ALLOWED_HONEST_METHODS, f"unsupported HonestDiD method: {method!r}"
    )
    require(
        isinstance(pre_estimates, (list, tuple)) and bool(pre_estimates),
        "pre_estimates must be non-empty",
    )
    pre_vals = [_finite_float(v, "pre_estimate") for v in pre_estimates]
    post_val = _finite_float(post_estimate, "post_estimate")
    se = _finite_float(se_post, "se_post")
    require(se > 0.0, "se_post must be > 0")
    h = _positive_int(post_horizon, "post_horizon", 1)
    a = _finite_float(alpha, "alpha")
    require(0.0 < a < 0.5, "alpha must lie in (0, 0.5)")
    require(
        isinstance(m_grid, (list, tuple)) and bool(m_grid), "m_grid must be non-empty"
    )
    ms = sorted({_finite_float(m, "m_grid item") for m in m_grid})
    require(ms[0] >= 0.0, "all m_grid values must be >= 0")

    z = statistics.NormalDist().inv_cdf(1.0 - a / 2.0)
    max_abs_pre = max(abs(v) for v in pre_vals)
    bias_scale = max_abs_pre if method == "relative_magnitudes" else float(h)

    rows: list[dict[str, Any]] = []
    for m in ms:
        max_bias = m * bias_scale
        lb = post_val - max_bias
        ub = post_val + max_bias
        ci_lb = lb - z * se
        ci_ub = ub + z * se
        rows.append(
            {
                "m": round(m, 6),
                "max_bias": round(max_bias, 6),
                "identified_set_lb": round(lb, 6),
                "identified_set_ub": round(ub, 6),
                "ci_lb": round(ci_lb, 6),
                "ci_ub": round(ci_ub, 6),
                "excludes_zero_id_set": lb > 0.0 or ub < 0.0,
                "excludes_zero_ci": ci_lb > 0.0 or ci_ub < 0.0,
            }
        )

    if bias_scale == 0.0:
        breakdown_m_id = None if post_val != 0.0 else 0.0
        breakdown_m_ci = None if abs(post_val) > z * se else 0.0
    else:
        breakdown_m_id = round(abs(post_val) / bias_scale, 6)
        breakdown_m_ci = round(max(0.0, (abs(post_val) - z * se) / bias_scale), 6)

    max_row = max(rows, key=lambda r: r["m"])
    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "honest_did_sensitivity_bounds",
        "epistemic_class": "partial_id_bound",
        "method": method,
        "post_estimate": round(post_val, 6),
        "se_post": round(se, 6),
        "alpha": a,
        "z_critical": round(z, 6),
        "post_horizon": h,
        "bias_scale": round(bias_scale, 6),
        "max_abs_pre_estimate": round(max_abs_pre, 6),
        "breakdown_m_identified_set": breakdown_m_id,
        "breakdown_m_robust_ci": breakdown_m_ci,
        "max_m_summary": max_row,
        "grid": rows,
        **_base_holds(),
    }


def compute_manski_bounds(
    y_treated_obs: float,
    y_control_obs: float,
    *,
    treated_share: float,
    y_min: float,
    y_max: float,
    p_missing_treated: float = 0.0,
    p_missing_control: float = 0.0,
    assume_mtr: str | None = None,
    assume_mts: bool = False,
) -> dict[str, Any]:
    """Compute worst-case Manski ATE bounds with suppression widening and MTR/MTS."""
    y1_obs = _finite_float(y_treated_obs, "y_treated_obs")
    y0_obs = _finite_float(y_control_obs, "y_control_obs")
    p = _finite_float(treated_share, "treated_share")
    lo = _finite_float(y_min, "y_min")
    hi = _finite_float(y_max, "y_max")
    miss1 = _finite_float(p_missing_treated, "p_missing_treated")
    miss0 = _finite_float(p_missing_control, "p_missing_control")

    require(lo < hi, "y_min must be < y_max")
    require(0.0 < p < 1.0, "treated_share must lie in (0, 1)")
    require(0.0 <= miss1 < 1.0, "p_missing_treated must lie in [0, 1)")
    require(0.0 <= miss0 < 1.0, "p_missing_control must lie in [0, 1)")
    require(lo <= y1_obs <= hi, "y_treated_obs must lie in [y_min, y_max]")
    require(lo <= y0_obs <= hi, "y_control_obs must lie in [y_min, y_max]")
    require(
        assume_mtr is None or assume_mtr in ALLOWED_MTR_DIRECTIONS,
        f"assume_mtr must be None or one of {sorted(ALLOWED_MTR_DIRECTIONS)}",
    )
    require(isinstance(assume_mts, bool), "assume_mts must be a bool")

    # Observed-arm bounds accounting for missingness/suppression shares.
    e_y1_d1_lb = (1.0 - miss1) * y1_obs + miss1 * lo
    e_y1_d1_ub = (1.0 - miss1) * y1_obs + miss1 * hi
    e_y0_d0_lb = (1.0 - miss0) * y0_obs + miss0 * lo
    e_y0_d0_ub = (1.0 - miss0) * y0_obs + miss0 * hi

    # No-assumption Manski bounds for E[Y(1)] - E[Y(0)].
    e_y1_lb = p * e_y1_d1_lb + (1.0 - p) * lo
    e_y1_ub = p * e_y1_d1_ub + (1.0 - p) * hi
    e_y0_lb = (1.0 - p) * e_y0_d0_lb + p * lo
    e_y0_ub = (1.0 - p) * e_y0_d0_ub + p * hi

    worst_lb = e_y1_lb - e_y0_ub
    worst_ub = e_y1_ub - e_y0_lb
    lb, ub = worst_lb, worst_ub
    assumptions_applied: list[str] = ["bounded_outcome"]

    if assume_mts:
        # Monotone Treatment Selection: E[Y(d)|D=1] >= E[Y(d)|D=0].
        e_y1_ub = p * e_y1_d1_ub + (1.0 - p) * e_y1_d1_ub
        e_y0_lb = (1.0 - p) * e_y0_d0_lb + p * e_y0_d0_lb
        lb = max(lb, e_y1_lb - e_y0_ub)
        ub = min(ub, e_y1_ub - e_y0_lb)
        assumptions_applied.append("monotone_treatment_selection")

    if assume_mtr == "nonnegative":
        lb = max(lb, 0.0)
        assumptions_applied.append("monotone_treatment_response_nonnegative")
    elif assume_mtr == "nonpositive":
        ub = min(ub, 0.0)
        assumptions_applied.append("monotone_treatment_response_nonpositive")

    require(lb <= ub + 1e-12, "assumptions are mutually incompatible (lb > ub)")
    lb = min(lb, ub)

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "manski_partial_id_bounds",
        "epistemic_class": "partial_id_bound",
        "treated_share": round(p, 6),
        "outcome_support": [round(lo, 6), round(hi, 6)],
        "missingness_shares": {
            "treated": round(miss1, 6),
            "control": round(miss0, 6),
        },
        "worst_case_bounds": [round(worst_lb, 6), round(worst_ub, 6)],
        "worst_case_width": round(worst_ub - worst_lb, 6),
        "tightened_bounds": [round(lb, 6), round(ub, 6)],
        "tightened_width": round(ub - lb, 6),
        "assumptions_applied": assumptions_applied,
        "suppressed_coerced_to_zero": False,
        **_base_holds(),
    }


def scope_reversible_did_extension() -> dict[str, Any]:
    """Return scoping contract for reversible/continuous-dose DiD alongside ModernDiD."""
    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "reversible_continuous_did_scoping_contract",
        "epistemic_class": "exploratory_feasibility",
        "existing_bridge": "tools/outcomes_estimator.py",
        "existing_bridge_modified": False,
        "proposed_estimators": [
            {
                "name": "de_chaisemartin_dhaultfoeuille_did_m",
                "target": "Instantaneous switcher-in and switcher-out average effect",
                "handles_reversals": True,
                "handles_continuous_dose": True,
            },
            {
                "name": "de_chaisemartin_dhaultfoeuille_did_l",
                "target": "Dynamic path over l post-switch periods without forbidden comparisons",
                "handles_reversals": True,
                "handles_continuous_dose": True,
            },
        ],
        "required_input_schema": {
            "unit_id": "native SA3 code (5-digit string)",
            "period": "ordered YYYY-MM or YYYY-YY",
            "treatment_dose": "finite float in [0, 1] (no imputation of unknown)",
            "outcome": "finite float or null with explicit value_status",
            "cluster_id": "independent cluster identifier (>=20 required)",
        },
        "refusal_rules": [
            "Reject missing/suppressed outcomes coerced to zero.",
            "Reject unknown exposure coerced to untreated control (0.0).",
            "Reject panels with fewer than 20 independent clusters or no clean switchers.",
            "Do not replace Callaway-Sant'Anna for verified absorbing treatments.",
        ],
        **_base_holds(),
    }


# ---------------------------------------------------------------------------
# Pure-Python MARS hinge-basis & interaction spline discovery (pymars spec 1.0)
# ---------------------------------------------------------------------------


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-14:
            return [0.0] * n
        aug[col], aug[pivot] = aug[pivot], aug[col]
        piv_val = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= piv_val
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def _eval_term(term: dict[str, Any], x: dict[str, float]) -> float:
    kind = term["type"]
    if kind == "constant":
        return 1.0
    if kind == "hinge":
        val = x[term["feature"]]
        knot = term["knot"]
        if term["direction"] == "right":
            return max(0.0, val - knot)
        return max(0.0, knot - val)
    if kind == "interaction":
        left = _eval_term(term["left"], x)
        right = _eval_term(term["right"], x)
        return left * right
    raise ValueError(f"unsupported basis term type: {kind!r}")


def _fit_ols_ridge(
    x_rows: list[dict[str, float]],
    y: list[float],
    terms: list[dict[str, Any]],
    ridge: float,
) -> tuple[list[float], float]:
    n = len(y)
    p = len(terms)
    design = [[_eval_term(t, row) for t in terms] for row in x_rows]
    xtx = [[0.0] * p for _ in range(p)]
    xty = [0.0] * p
    for i in range(n):
        di = design[i]
        yi = y[i]
        for j in range(p):
            dij = di[j]
            xty[j] += dij * yi
            for k in range(j, p):
                xtx[j][k] += dij * di[k]
    for j in range(p):
        for k in range(j):
            xtx[j][k] = xtx[k][j]
        if j > 0:
            xtx[j][j] += ridge
    coeffs = _solve_linear_system(xtx, xty)
    rss = 0.0
    for i in range(n):
        pred = sum(coeffs[j] * design[i][j] for j in range(p))
        err = y[i] - pred
        rss += err * err
    return coeffs, rss


def _gcv_score(rss: float, n: int, n_terms: int, penalty: float = 2.0) -> float:
    eff_params = n_terms + penalty * max(0, n_terms - 1)
    denom = max(1e-6, 1.0 - eff_params / max(1, n))
    return (rss / max(1, n)) / (denom * denom)


def _fit_mars_once(
    x_rows: list[dict[str, float]],
    y: list[float],
    feature_names: tuple[str, ...],
    *,
    max_terms: int,
    max_degree: int,
    ridge: float,
    penalty: float = 2.0,
) -> tuple[list[dict[str, Any]], list[float], float]:
    n = len(y)
    terms: list[dict[str, Any]] = [{"type": "constant"}]
    best_coeffs, best_rss = _fit_ols_ridge(x_rows, y, terms, ridge)

    # Candidate interior quantile knots per feature.
    knots_by_feature: dict[str, list[float]] = {}
    for fname in feature_names:
        vals = sorted({row[fname] for row in x_rows})
        if len(vals) <= 2:
            knots_by_feature[fname] = vals[:]
        else:
            step_idxs = sorted(
                {
                    max(1, min(len(vals) - 2, int(len(vals) * q)))
                    for q in (0.2, 0.35, 0.5, 0.65, 0.8)
                }
            )
            knots_by_feature[fname] = [vals[idx] for idx in step_idxs]

    # Forward pass.
    while len(terms) < max_terms:
        best_candidate: (
            tuple[float, list[dict[str, Any]], list[float], float] | None
        ) = None
        for fname in feature_names:
            for knot in knots_by_feature[fname]:
                right_h = {
                    "type": "hinge",
                    "feature": fname,
                    "knot": knot,
                    "direction": "right",
                }
                left_h = {
                    "type": "hinge",
                    "feature": fname,
                    "knot": knot,
                    "direction": "left",
                }
                candidates: list[list[dict[str, Any]]] = [[right_h, left_h]]
                if max_degree >= 2 and len(terms) > 1:
                    for parent in terms[1:]:
                        if parent["type"] == "hinge" and parent["feature"] != fname:
                            candidates.append(
                                [
                                    {
                                        "type": "interaction",
                                        "left": parent,
                                        "right": right_h,
                                    },
                                    {
                                        "type": "interaction",
                                        "left": parent,
                                        "right": left_h,
                                    },
                                ]
                            )
                for pair in candidates:
                    trial_terms = terms + pair
                    if len(trial_terms) > max_terms + 1:
                        continue
                    coeffs, rss = _fit_ols_ridge(x_rows, y, trial_terms, ridge)
                    if best_candidate is None or rss < best_candidate[0]:
                        best_candidate = (rss, trial_terms, coeffs, rss)
        if best_candidate is None or best_candidate[0] >= best_rss - 1e-9:
            break
        _, terms, best_coeffs, best_rss = best_candidate

    # Backward GCV pruning pass.
    best_model = (terms, best_coeffs, _gcv_score(best_rss, n, len(terms), penalty))
    current_terms = terms[:]
    while len(current_terms) > 1:
        best_drop: tuple[float, list[dict[str, Any]], list[float]] | None = None
        for idx in range(1, len(current_terms)):
            reduced = current_terms[:idx] + current_terms[idx + 1 :]
            coeffs, rss = _fit_ols_ridge(x_rows, y, reduced, ridge)
            gcv = _gcv_score(rss, n, len(reduced), penalty)
            if best_drop is None or gcv < best_drop[0]:
                best_drop = (gcv, reduced, coeffs)
        if best_drop is None:
            break
        gcv, current_terms, coeffs = best_drop
        if gcv <= best_model[2]:
            best_model = (current_terms, coeffs, gcv)
    return best_model


def _extract_knots(terms: list[dict[str, Any]]) -> dict[str, list[float]]:
    knots: dict[str, set[float]] = {}

    def _visit(t: dict[str, Any]) -> None:
        if t["type"] == "hinge":
            knots.setdefault(t["feature"], set()).add(round(t["knot"], 6))
        elif t["type"] == "interaction":
            _visit(t["left"])
            _visit(t["right"])

    for term in terms:
        _visit(term)
    return {k: sorted(v) for k, v in sorted(knots.items())}


def _linear_baseline_rmse(
    train_x: list[dict[str, float]],
    train_y: list[float],
    val_x: list[dict[str, float]],
    val_y: list[float],
    feature_names: tuple[str, ...],
    ridge: float,
) -> float:
    p = len(feature_names) + 1
    xtx = [[0.0] * p for _ in range(p)]
    xty = [0.0] * p
    for row, yi in zip(train_x, train_y, strict=True):
        vec = [1.0] + [row[f] for f in feature_names]
        for j in range(p):
            xty[j] += vec[j] * yi
            for k in range(j, p):
                xtx[j][k] += vec[j] * vec[k]
    for j in range(p):
        for k in range(j):
            xtx[j][k] = xtx[k][j]
        if j > 0:
            xtx[j][j] += ridge
    coeffs = _solve_linear_system(xtx, xty)
    sq_err = 0.0
    for row, yi in zip(val_x, val_y, strict=True):
        pred = coeffs[0] + sum(
            coeffs[j + 1] * row[f] for j, f in enumerate(feature_names)
        )
        sq_err += (yi - pred) ** 2
    return math.sqrt(sq_err / max(1, len(val_y)))


def fit_mars_digital_cliff(
    rows: list[dict[str, Any]],
    *,
    feature_names: tuple[str, ...] = (
        "drive_time",
        "irsd",
        "adii",
        "coverage_bandwidth",
    ),
    target_name: str = "outcome",
    max_terms: int = 7,
    max_degree: int = 2,
    k_folds: int = 5,
    seed: int = 42,
    ridge: float = 1e-6,
) -> dict[str, Any]:
    """Fit a pure-Python MARS spline with K-fold CV to discover digital-cliff knots."""
    require(
        isinstance(rows, list) and len(rows) >= 10,
        "at least 10 rows required for MARS CV",
    )
    require(bool(feature_names), "feature_names must be non-empty")
    fnames = tuple(feature_names)
    _positive_int(max_terms, "max_terms", 2)
    _positive_int(max_degree, "max_degree", 1)
    k = _positive_int(k_folds, "k_folds", 2)
    require(k <= len(rows), "k_folds cannot exceed number of rows")
    r_val = _finite_float(ridge, "ridge")
    require(r_val > 0.0, "ridge must be > 0")

    x_rows: list[dict[str, float]] = []
    y_vals: list[float] = []
    for row in rows:
        require(isinstance(row, dict), "training row must be an object")
        x_rows.append({f: _finite_float(row.get(f), f) for f in fnames})
        y_vals.append(_finite_float(row.get(target_name), target_name))

    idxs = list(range(len(rows)))
    random.Random(seed).shuffle(idxs)
    folds: list[list[int]] = [[] for _ in range(k)]
    for pos, idx in enumerate(idxs):
        folds[pos % k].append(idx)

    mars_rmses: list[float] = []
    linear_rmses: list[float] = []
    for fold_idx in range(k):
        val_idx = set(folds[fold_idx])
        tr_x = [x_rows[i] for i in range(len(rows)) if i not in val_idx]
        tr_y = [y_vals[i] for i in range(len(rows)) if i not in val_idx]
        va_x = [x_rows[i] for i in range(len(rows)) if i in val_idx]
        va_y = [y_vals[i] for i in range(len(rows)) if i in val_idx]
        f_terms, f_coeffs, _ = _fit_mars_once(
            tr_x, tr_y, fnames, max_terms=max_terms, max_degree=max_degree, ridge=r_val
        )
        sq_err = 0.0
        for row, yi in zip(va_x, va_y, strict=True):
            pred = sum(
                f_coeffs[j] * _eval_term(f_terms[j], row) for j in range(len(f_terms))
            )
            sq_err += (yi - pred) ** 2
        mars_rmses.append(math.sqrt(sq_err / max(1, len(va_y))))
        linear_rmses.append(
            _linear_baseline_rmse(tr_x, tr_y, va_x, va_y, fnames, r_val)
        )

    terms, coeffs, gcv = _fit_mars_once(
        x_rows, y_vals, fnames, max_terms=max_terms, max_degree=max_degree, ridge=r_val
    )
    knots = _extract_knots(terms)
    mean_mars_rmse = sum(mars_rmses) / len(mars_rmses)
    mean_lin_rmse = sum(linear_rmses) / len(linear_rmses)

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "mars_digital_cliff_discovery",
        "epistemic_class": "modelled_scenario",
        "mars_pinned_revision": MARS_PINNED_REVISION,
        "params": {
            "max_terms": max_terms,
            "max_degree": max_degree,
            "k_folds": k,
            "seed": seed,
            "ridge": r_val,
            "target_name": target_name,
        },
        "feature_names": list(fnames),
        "basis_terms": terms,
        "coefficients": [round(c, 10) for c in coeffs],
        "discovered_knots": knots,
        "cv_metrics": {
            "mars_cv_rmse": round(mean_mars_rmse, 6),
            "linear_cv_rmse": round(mean_lin_rmse, 6),
            "rmse_improvement": round(mean_lin_rmse - mean_mars_rmse, 6),
            "gcv_full_fit": round(gcv, 6),
            "n_rows": len(rows),
            "n_terms": len(terms),
        },
        "ecological_inference_caveat": True,
        **_base_holds(),
    }


def export_mars_model_spec(fit_result: dict[str, Any]) -> dict[str, Any]:
    """Export a portable JSON model spec matching edithatogo/mars pymars spec 1.0."""
    fnames = list(fit_result["feature_names"])
    return {
        "spec_version": MODEL_SPEC_VERSION,
        "mars_pinned_revision": MARS_PINNED_REVISION,
        "epistemic_class": "modelled_scenario",
        "ecological_inference_caveat": True,
        "params": dict(fit_result["params"]),
        "feature_schema": {
            "n_features": len(fnames),
            "feature_names": fnames,
        },
        "basis_terms": fit_result["basis_terms"],
        "coefficients": fit_result["coefficients"],
        "discovered_knots": fit_result["discovered_knots"],
        "cv_metrics": fit_result["cv_metrics"],
        **_base_holds(),
    }


def predict_mars_model_spec(
    spec: dict[str, Any], rows: list[dict[str, Any]]
) -> list[float]:
    """Validate a portable mars 1.0 model spec and evaluate predictions."""
    require(isinstance(spec, dict), "model spec must be a JSON object")
    require(
        spec.get("spec_version") == MODEL_SPEC_VERSION,
        f"unsupported model spec version: {spec.get('spec_version')!r}",
    )
    for field in ("params", "feature_schema", "basis_terms", "coefficients"):
        require(field in spec, f"model spec missing required field: {field!r}")
    terms = spec["basis_terms"]
    coeffs = spec["coefficients"]
    require(
        isinstance(terms, list)
        and isinstance(coeffs, list)
        and len(terms) == len(coeffs),
        "basis_terms and coefficients must be equal-length lists",
    )
    fnames = spec["feature_schema"].get("feature_names")
    require(
        isinstance(fnames, list) and bool(fnames),
        "feature_schema.feature_names required",
    )
    preds: list[float] = []
    for row in rows:
        require(isinstance(row, dict), "prediction row must be an object")
        x = {f: _finite_float(row.get(f), f) for f in fnames}
        val = sum(
            _finite_float(coeffs[j], "coefficient") * _eval_term(terms[j], x)
            for j in range(len(terms))
        )
        preds.append(val)
    return preds


def build_default_synthetic_bundle(seed: int = 20261222) -> dict[str, Any]:
    """Build a clearly labelled synthetic demonstration bundle (no real AU records)."""
    rng = random.Random(seed)
    periods = [
        "2023-07",
        "2023-08",
        "2023-09",
        "2023-10",
        "2023-11",
        "2023-12",
        "2024-01",
        "2024-06",
        "2024-10",
        "2024-11",
        "2024-12",
    ]
    panel_rows: list[dict[str, Any]] = []
    for i in range(24):
        sa3 = f"{30100 + i}"
        exposure = 0.75 if i < 12 else 0.15
        for p in periods:
            if i == 23 and p == "2024-12":
                panel_rows.append(
                    {
                        "sa3_code": sa3,
                        "period": p,
                        "exposure_intensity": exposure,
                        "outcome_value": None,
                        "value_status": "suppressed",
                    }
                )
            else:
                panel_rows.append(
                    {
                        "sa3_code": sa3,
                        "period": p,
                        "exposure_intensity": exposure,
                        "outcome_value": round(
                            10.0 + exposure * 2.0 + rng.uniform(-0.3, 0.3), 4
                        ),
                        "value_status": "observed",
                    }
                )

    mars_rows: list[dict[str, float]] = []
    for _ in range(90):
        drive_time = rng.uniform(5.0, 120.0)
        irsd = rng.uniform(750.0, 1150.0)
        adii = rng.uniform(45.0, 85.0)
        bw = rng.uniform(2.0, 100.0)
        # Piecewise-linear digital cliff at drive_time = 60 min.
        outcome = (
            12.0
            + 0.28 * max(0.0, drive_time - 60.0)
            - 0.015 * (irsd - 950.0)
            + rng.gauss(0.0, 0.4)
        )
        mars_rows.append(
            {
                "drive_time": round(drive_time, 3),
                "irsd": round(irsd, 3),
                "adii": round(adii, 3),
                "coverage_bandwidth": round(bw, 3),
                "outcome": round(outcome, 4),
            }
        )

    return {
        "synthetic_demonstration": True,
        "seed": seed,
        "data_origin": "synthetic_benchmark_not_empirical_au_data",
        "panel_rows": panel_rows,
        "honest_did": {
            "pre_estimates": [-0.15, 0.10, -0.05],
            "post_estimate": 0.85,
            "se_post": 0.20,
            "method": "relative_magnitudes",
        },
        "manski": {
            "y_treated_obs": 11.4,
            "y_control_obs": 10.2,
            "treated_share": 0.5,
            "y_min": 0.0,
            "y_max": 25.0,
            "p_missing_treated": 0.04,
            "p_missing_control": 0.02,
        },
        "mars_rows": mars_rows,
    }


def run_frontier_bundle(
    bundle: dict[str, Any],
    *,
    synthetic_demonstration: bool,
    data_origin: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    feasibility = assess_3g_shutdown_feasibility(bundle["panel_rows"])
    hd = bundle["honest_did"]
    honest = compute_honest_did_bounds(
        hd["pre_estimates"],
        hd["post_estimate"],
        hd["se_post"],
        method=hd.get("method", "relative_magnitudes"),
    )
    mk = bundle["manski"]
    manski = compute_manski_bounds(
        mk["y_treated_obs"],
        mk["y_control_obs"],
        treated_share=mk["treated_share"],
        y_min=mk["y_min"],
        y_max=mk["y_max"],
        p_missing_treated=mk.get("p_missing_treated", 0.0),
        p_missing_control=mk.get("p_missing_control", 0.0),
    )
    mars_fit = fit_mars_digital_cliff(bundle["mars_rows"])
    model_spec = export_mars_model_spec(mars_fit)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-17-PR-3",
        "offline": True,
        "country_code": COUNTRY_CODE,
        "synthetic_demonstration": synthetic_demonstration,
        "data_origin": data_origin,
        "seed": bundle.get("seed"),
        "shutdown_3g_feasibility": feasibility,
        "honest_did_bounds": honest,
        "manski_bounds": manski,
        "reversible_did_scope": scope_reversible_did_extension(),
        "mars_digital_cliff": mars_fit,
        **_base_holds(),
    }
    return payload, model_spec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-export", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        model_path = (
            _no_symlink_destination(args.model_export)
            if args.model_export is not None
            else None
        )
        if args.input is not None:
            in_path = _no_symlink_destination(args.input)
            bundle = _strict_json_loads(in_path.read_bytes())
            require(isinstance(bundle, dict), "input bundle must be a JSON object")
            synthetic = bool(bundle.get("synthetic_demonstration", False))
            origin = str(bundle.get("data_origin", "user_supplied_offline_bundle"))
        else:
            bundle = build_default_synthetic_bundle()
            synthetic = True
            origin = bundle["data_origin"]

        payload, model_spec = run_frontier_bundle(
            bundle,
            synthetic_demonstration=synthetic,
            data_origin=origin,
        )
        out_bytes = (json.dumps(payload, indent=2, allow_nan=False) + "\n").encode(
            "utf-8"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)
        if model_path is not None:
            spec_bytes = (
                json.dumps(model_spec, indent=2, allow_nan=False) + "\n"
            ).encode("utf-8")
            model_path.parent.mkdir(parents=True, exist_ok=True)
            model_path.write_bytes(spec_bytes)
        print(
            json.dumps(
                {
                    "status": "ok",
                    "slice_id": "TRACK-17-PR-3",
                    "synthetic_demonstration": synthetic,
                    "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
                }
            )
        )
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
