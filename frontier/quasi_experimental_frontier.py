# SPDX-License-Identifier: Apache-2.0
"""Offline quasi-experimental & non-linear frontier module for TRACK-17-PR-3.

Pure Python standard-library implementation providing:
1. ``assess_3g_shutdown_feasibility``: National Australian SA3 panel
   feasibility checker for the October 2024 3G shutdown (with the 15 December
   2023 TPG/Vodafone gradual closure start exclusion window, shared
   contemporaneous calendar support across exposure groups, suppression
   preservation, and CARE ILOC/IARE governance holds).
2. ``compute_honest_did_bounds``: HonestDiD-style sensitivity bounds under
   ``relative_magnitudes`` and ``smoothness`` restrictions, propagating
   pre-trend estimation uncertainty conservatively under arbitrary covariance
   and returning robust confidence intervals and exact breakdown ``M*``.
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
from decimal import Decimal, InvalidOperation
from fractions import Fraction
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

TPG_3G_SHUTDOWN_MONTH = "2023-12"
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

    def decimal_number(token: str) -> float:
        # A tiny contradiction must survive parsing as well as calculation.
        value = float(token)
        require(math.isfinite(value), "JSON number outside the numeric range")
        try:
            require(Decimal(str(value)) == Decimal(token), "JSON number loses decimal precision")
        except InvalidOperation as exc:
            raise ValueError("JSON number outside the decimal range") from exc
        return value

    return json.loads(
        raw.decode("utf-8"),
        parse_float=decimal_number,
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


def _parse_period_interval(period: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """Map YYYY-MM or Australian FY YYYY-YY to inclusive (start_ym, end_ym)."""
    m = MONTH_PERIOD_RE.fullmatch(period)
    if m:
        ym = (int(m.group(1)), int(m.group(2)))
        return ym, ym
    f = FY_PERIOD_RE.fullmatch(period)
    if f:
        start_year = int(f.group(1))
        end_two = int(f.group(2))
        require(
            end_two == (start_year + 1) % 100,
            f"invalid Australian financial year period: {period!r}",
        )
        return (start_year, 7), (start_year + 1, 6)
    raise ValueError(f"unsupported period format (use YYYY-MM or YYYY-YY): {period!r}")


def _classify_period(
    period: str,
    tpg_ym: tuple[int, int],
    anchor_ym: tuple[int, int],
) -> str:
    """Classify a period interval against the Dec 2023–Oct 2024 3G shutdown window."""
    p_start, p_end = _parse_period_interval(period)
    if p_end < tpg_ym:
        return "clean_pre"
    if p_start > anchor_ym:
        return "post"
    return "anticipation"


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

    tpg_ym, _ = _parse_period_interval(TPG_3G_SHUTDOWN_MONTH)
    _, anchor_ym = _parse_period_interval(SHUTDOWN_3G_ANCHOR_MONTH)

    seen_keys: set[tuple[str, str]] = set()
    sa3_intervals: dict[str, list[tuple[tuple[int, int], tuple[int, int], str]]] = {}
    sa3_exposure: dict[str, float] = {}
    sa3_observed_pre: dict[str, set[str]] = {}
    sa3_observed_post: dict[str, set[str]] = {}
    sa3_any_observed: set[str] = set()
    observed_clean_pre_periods: set[str] = set()
    observed_post_periods: set[str] = set()
    anticipation_periods_set: set[str] = set()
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
        p_start, p_end = _parse_period_interval(period)
        pclass = _classify_period(period, tpg_ym, anchor_ym)
        row_key = (sa3, period)
        require(row_key not in seen_keys, f"duplicate (sa3_code, period): {row_key}")
        for prev_start, prev_end, prev_period in sa3_intervals.get(sa3, ()):
            require(
                p_end < prev_start or p_start > prev_end,
                f"overlapping observation intervals for {sa3}: {period!r} overlaps {prev_period!r}",
            )
        seen_keys.add(row_key)
        sa3_intervals.setdefault(sa3, []).append((p_start, p_end, period))
        if pclass == "anticipation":
            anticipation_periods_set.add(period)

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
            sa3_any_observed.add(sa3)
            if pclass == "clean_pre":
                sa3_observed_pre.setdefault(sa3, set()).add(period)
                observed_clean_pre_periods.add(period)
            elif pclass == "post":
                sa3_observed_post.setdefault(sa3, set()).add(period)
                observed_post_periods.add(period)
        else:
            require(
                val is None,
                f"non-observed row {row_key} must keep outcome_value=None (never zero-coerced)",
            )
        status_counts[vstatus] += 1

        geo_type = row.get("geography_type", "SA3")
        if geo_type in CARE_GEOGRAPHY_TYPES:
            care_rows_present += 1

    qualifying_sa3s = sorted(
        sa3
        for sa3 in sa3_exposure
        if len(sa3_observed_pre.get(sa3, ())) >= min_pre_periods
        and len(sa3_observed_post.get(sa3, ())) >= min_post_periods
    )
    high_exp_sa3s = [s for s in qualifying_sa3s if sa3_exposure[s] >= thresh]
    low_exp_sa3s = [s for s in qualifying_sa3s if sa3_exposure[s] < thresh]
    all_exposures = [sa3_exposure[s] for s in qualifying_sa3s]
    exposure_spread = (
        round(max(all_exposures) - min(all_exposures), 6) if all_exposures else 0.0
    )

    clean_pre_periods = sorted(observed_clean_pre_periods)
    anticipation_periods = sorted(anticipation_periods_set)
    post_periods = sorted(observed_post_periods)

    shared_clean_pre_periods = sorted(
        p
        for p in clean_pre_periods
        if sum(1 for s in high_exp_sa3s if p in sa3_observed_pre.get(s, ()))
        >= min_treated
        and sum(1 for s in low_exp_sa3s if p in sa3_observed_pre.get(s, ()))
        >= min_control
    )
    shared_post_periods = sorted(
        p
        for p in post_periods
        if sum(1 for s in high_exp_sa3s if p in sa3_observed_post.get(s, ()))
        >= min_treated
        and sum(1 for s in low_exp_sa3s if p in sa3_observed_post.get(s, ()))
        >= min_control
    )

    checks = {
        "independent_clusters_ok": len(qualifying_sa3s) >= min_clusters,
        "high_exposure_support_ok": len(high_exp_sa3s) >= min_treated,
        "low_exposure_support_ok": len(low_exp_sa3s) >= min_control,
        "clean_pre_periods_ok": len(shared_clean_pre_periods) >= min_pre_periods,
        "post_periods_ok": len(shared_post_periods) >= min_post_periods,
        "shared_calendar_support_ok": (
            len(shared_clean_pre_periods) >= min_pre_periods
            and len(shared_post_periods) >= min_post_periods
        ),
        "exposure_variation_ok": exposure_spread > 0.0,
    }
    blockers: list[str] = []
    if not checks["independent_clusters_ok"]:
        blockers.append(
            f"only {len(qualifying_sa3s)} longitudinally supported unsuppressed SA3s "
            f"(< {min_clusters})"
        )
    if not checks["high_exposure_support_ok"]:
        blockers.append(
            f"only {len(high_exp_sa3s)} longitudinally supported high-exposure SA3s "
            f"(< {min_treated})"
        )
    if not checks["low_exposure_support_ok"]:
        blockers.append(
            f"only {len(low_exp_sa3s)} longitudinally supported low-exposure SA3s "
            f"(< {min_control})"
        )
    if not checks["clean_pre_periods_ok"]:
        blockers.append(
            f"only {len(shared_clean_pre_periods)} shared clean pre-periods wholly before "
            f"{TPG_3G_SHUTDOWN_MONTH} with contemporaneous high/low-exposure support "
            f"(< {min_pre_periods})"
        )
    if not checks["post_periods_ok"]:
        blockers.append(
            f"only {len(shared_post_periods)} shared post-periods wholly after "
            f"{SHUTDOWN_3G_ANCHOR_MONTH} with contemporaneous high/low-exposure support "
            f"(< {min_post_periods})"
        )
    if not checks["exposure_variation_ok"]:
        blockers.append("exposure_intensity has zero variation across qualifying SA3s")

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
        "any_observed_sa3s": len(sa3_any_observed),
        "unsuppressed_sa3s": len(qualifying_sa3s),
        "high_exposure_sa3s": len(high_exp_sa3s),
        "low_exposure_sa3s": len(low_exp_sa3s),
        "exposure_spread": exposure_spread,
        "clean_pre_periods": clean_pre_periods,
        "shared_clean_pre_periods": shared_clean_pre_periods,
        "anticipation_window_periods": anticipation_periods,
        "post_periods": post_periods,
        "shared_post_periods": shared_post_periods,
        "value_status_counts": status_counts,
        "suppressed_coerced_to_zero": False,
        "checks": checks,
        "blockers": blockers,
        "verdict": "candidate_for_design_review"
        if not blockers
        else "insufficient_support",
        "caveats": [
            "Carrier-staggered closures (15 Dec 2023 TPG/Vodafone start, Oct 2024 Telstra/Optus) create anticipation risk.",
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


def _bound_input(value: Any, name: str) -> float:
    """Keep the integer asserted in JSON through both the float and decimal conversion."""
    try:
        result = _finite_float(value, name)
    except OverflowError as exc:
        raise ValueError(f"{name} outside the numeric range") from exc
    if isinstance(value, int):
        require(result == value and Fraction(str(result)) == value, f"{name} loses integer precision")
    return result


def _bound_float(value: Fraction) -> float:
    """Convert only at the reporting boundary, retaining the sign of small effects."""
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError("unrepresentable sensitivity result") from exc
    require(number != 0.0 or not value, "sensitivity result underflow")
    return number


def _bound_interval(left: Fraction, right: Fraction) -> list[float]:
    interval = [_bound_float(left), _bound_float(right)]
    require(left == right or interval[0] < interval[1], "interval narrower than reporting precision")
    return interval


def compute_honest_did_bounds(
    pre_estimates: list[float],
    post_estimate: float,
    se_post: float,
    *,
    se_pre: float | None = None,
    m_grid: tuple[float, ...] | list[float] = (0.0, 0.5, 1.0, 2.0),
    method: str = "relative_magnitudes",
    post_horizon: int = 1,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Compute HonestDiD sensitivity bounds (Delta^RM and Delta^SD) and breakdown M*.

    ``pre_estimates`` are ordered chronologically up to the omitted reference
    period ``t = 0`` (where ``delta_0 = 0``).

    - ``relative_magnitudes`` (Delta^RM): bounds post-treatment first-difference
      trend violations by ``M * max_{s<0} |delta_{s+1} - delta_s|`` per period,
      giving plug-in identified-set half-width ``h * M * max_abs_pre_first_diff``.
      Robust CIs propagate pre-trend estimation uncertainty (using ``se_pre``,
      or conservatively assuming ``se_pre = se_post`` when omitted) via a
      Bonferroni simultaneous bound under arbitrary covariance: splitting
      ``alpha / 2`` for the post-estimate and ``alpha / (2 * K)`` across the
      ``K`` pre-period first differences (with worst-case Cauchy-Schwarz
      difference SE ``2 * se_pre`` for adjacent pre-periods and ``se_pre``
      against the omitted reference ``0``). Setting ``se_pre = 0.0`` recovers
      conditional known-pre-trend intervals.
    - ``smoothness`` (Delta^SD, Rambachan & Roth 2023): bounds second
      differences ``|(delta_{t+1} - delta_t) - (delta_t - delta_{t-1})| <= M``.
      At ``M = 0`` this extrapolates the terminal pre-treatment slope
      ``s_0 = 0 - pre_estimates[-1]`` linearly to ``h * s_0``, centring the
      identified set at ``post_estimate - h * s_0 = post_estimate + h * pre_estimates[-1]``
      with curvature half-width ``0.5 * h * (h + 1) * M``. Robust CIs propagate
      pre-trend estimation uncertainty conservatively via Cauchy-Schwarz
      (``se_effective = se_post + h * se_pre_used``), remaining valid under
      arbitrary covariance with the shared reference period. A smaller
      M than the observed pre-period curvature gives an empty plug-in set.
      The conservative interval still accounts for estimation error when
      pre-trends are noisy. With known pre-trends that interval is empty too.
    """
    require(
        method in ALLOWED_HONEST_METHODS, f"unsupported HonestDiD method: {method!r}"
    )
    require(
        isinstance(pre_estimates, (list, tuple)) and bool(pre_estimates),
        "pre_estimates must be non-empty",
    )
    pre_vals = [_bound_input(v, "pre_estimate") for v in pre_estimates]
    post_val = _bound_input(post_estimate, "post_estimate")
    se = _bound_input(se_post, "se_post")
    require(se > 0.0, "se_post must be > 0")
    se_pre_val: float | None = None
    if se_pre is not None:
        se_pre_val = _bound_input(se_pre, "se_pre")
        require(se_pre_val >= 0.0, "se_pre must be >= 0")
    h = _positive_int(post_horizon, "post_horizon", 1)
    a = _bound_input(alpha, "alpha")
    require(0.0 < a < 0.5, "alpha must lie in (0, 0.5)")
    require(
        isinstance(m_grid, (list, tuple)) and bool(m_grid), "m_grid must be non-empty"
    )
    ms = sorted({_bound_input(m, "m_grid item") for m in m_grid})
    require(ms[0] >= 0.0, "all m_grid values must be >= 0")

    # JSON numbers have already passed the finite-float input checks. Keep their
    # round-tripping decimal representations exact through all decisions. In
    # particular, adjacent user grid values can straddle a non-float curvature.
    def decimal(value: float) -> Fraction:
        return Fraction(str(value))

    def replay_limit(limit: Fraction) -> float:
        # Converting a lower bound to the nearest float can round *below* it.
        # Advance one place only if the decimal readback would fail the test.
        try:
            number = float(limit)
        except OverflowError as exc:
            raise ValueError("unrepresentable sensitivity threshold") from exc
        if decimal(number) < limit:
            number = math.nextafter(number, math.inf)
        require(math.isfinite(number), "unrepresentable sensitivity threshold")
        return number

    norm = statistics.NormalDist()
    z = decimal(norm.inv_cdf(1.0 - a / 2.0))
    pre_path = [decimal(v) for v in pre_vals] + [Fraction(0)]
    steps = [right - left for left, right in zip(pre_path, pre_path[1:])]
    max_step = max(map(abs, steps))
    curvature = max((abs(v - u) for u, v in zip(steps, steps[1:])), default=Fraction(0))
    terminal_pre_slope = steps[-1]
    se_pre_used = decimal(se if se_pre_val is None else se_pre_val)
    post_se = decimal(se)
    smooth = method == "smoothness"

    linear_extrapolated_bias = h * terminal_pre_slope if smooth else Fraction(0)
    center = decimal(post_val) - linear_extrapolated_bias
    bias_scale = Fraction(h * (h + 1), 2) if smooth else h * max_step
    se_effective = post_se + h * se_pre_used if smooth else post_se
    max_step_upper = max_step
    ci_bias_scale = bias_scale
    z_post_sim = z
    z_pre_bonf = Fraction(0)
    if smooth:
        inference_mode = "conservative_cauchy_schwarz_union_bound"
    elif se_pre_used:
        k = len(steps)
        z_post_sim = decimal(norm.inv_cdf(1.0 - a / 4.0))
        z_pre_bonf = decimal(norm.inv_cdf(1.0 - a / (4.0 * k)))
        max_step_upper = max(
            abs(step) + z_pre_bonf * se_pre_used * (1 if i == k - 1 else 2)
            for i, step in enumerate(steps)
        )
        ci_bias_scale = h * max_step_upper
        inference_mode = "conservative_bonferroni_simultaneous_bound"
    else:
        inference_mode = "conditional_known_pre_trend_bound"

    rows: list[dict[str, Any]] = []
    for m in ms:
        restriction = decimal(m)
        max_bias = restriction * bias_scale
        max_bias_ci = restriction * ci_bias_scale
        lb, ub = center - max_bias, center + max_bias
        # M=0 needs no simultaneous pre-trend bound.
        width = max_bias_ci + (z_post_sim if restriction else z) * se_effective
        ci_lb, ci_ub = center - width, center + width
        pre_compatible = not smooth or restriction >= curvature
        allow_interval = pre_compatible or bool(se_pre_used)
        bias, ci_bias = _bound_float(max_bias), _bound_float(max_bias_ci)
        left, right = _bound_interval(lb, ub) if pre_compatible else (None, None)
        ci_left, ci_right = _bound_interval(ci_lb, ci_ub) if allow_interval else (None, None)
        rows.append(
            {
                "m": m,
                "max_bias": bias,
                "max_bias_ci": ci_bias,
                "identified_set_lb": left,
                "identified_set_ub": right,
                "ci_lb": ci_left,
                "ci_ub": ci_right,
                "excludes_zero_id_set": not lb <= 0 <= ub if pre_compatible else None,
                "excludes_zero_ci": not ci_lb <= 0 <= ci_ub if allow_interval else None,
                "pre_trend_compatible_plug_in": pre_compatible,
            }
        )

    def zero_threshold(scale: Fraction, margin: Fraction, floor: Fraction) -> float | None:
        distance = abs(center) - margin
        if distance <= 0:
            return replay_limit(floor)
        if not scale:
            return None
        return replay_limit(max(floor, distance / scale))

    minimum = curvature if smooth else Fraction(0)
    breakdown_m_id = zero_threshold(bias_scale, Fraction(0), minimum)
    breakdown_m_ci = zero_threshold(ci_bias_scale, z_post_sim * se_effective,
                                    Fraction(0) if se_pre_used else minimum)

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "honest_did_sensitivity_bounds",
        "epistemic_class": "partial_id_bound",
        "method": method,
        "inference_mode": inference_mode,
        "post_estimate": post_val,
        "adjusted_point_estimate": _bound_float(center),
        "linear_extrapolated_bias": _bound_float(linear_extrapolated_bias),
        "terminal_pre_slope": _bound_float(terminal_pre_slope),
        "se_post": se,
        "se_pre_used": _bound_float(se_pre_used),
        "se_pre_assumed_equal_to_se_post": se_pre_val is None,
        "se_effective": _bound_float(se_effective),
        "alpha": a,
        "z_critical": _bound_float(z),
        "z_post_simultaneous": _bound_float(z_post_sim),
        "z_pre_bonferroni": _bound_float(z_pre_bonf),
        "post_horizon": h,
        "bias_scale": _bound_float(bias_scale),
        "ci_bias_scale": _bound_float(ci_bias_scale),
        "max_abs_pre_estimate": max(map(abs, pre_vals)),
        "max_abs_pre_first_diff": _bound_float(max_step),
        "max_abs_pre_first_diff_upper": _bound_float(max_step_upper),
        "max_abs_pre_second_diff": replay_limit(curvature),
        "breakdown_m_identified_set": breakdown_m_id,
        "breakdown_m_robust_ci": breakdown_m_ci,
        # Under relative magnitudes the critical value can jump just above
        # zero. Preserve the infimum and say explicitly when it is open.
        "breakdown_m_robust_ci_open_at_zero": (
            breakdown_m_ci == 0.0 and abs(center) > z * se_effective
        ),
        "max_m_summary": rows[-1],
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
    y1_obs = _bound_input(y_treated_obs, "y_treated_obs")
    y0_obs = _bound_input(y_control_obs, "y_control_obs")
    p = _bound_input(treated_share, "treated_share")
    lo = _bound_input(y_min, "y_min")
    hi = _bound_input(y_max, "y_max")
    miss1 = _bound_input(p_missing_treated, "p_missing_treated")
    miss0 = _bound_input(p_missing_control, "p_missing_control")

    require(lo < hi, "y_min must be < y_max")
    require(0.0 < p < 1.0, "treated_share must lie in (0, 1)")
    require(0.0 <= miss1 < 1.0, "p_missing_treated must lie in [0, 1)")
    require(0.0 <= miss0 < 1.0, "p_missing_control must lie in [0, 1)")
    require(lo <= y1_obs <= hi, "y_treated_obs must lie in [y_min, y_max]")
    require(lo <= y0_obs <= hi, "y_control_obs must lie in [y_min, y_max]")
    require(
        assume_mtr is None or (isinstance(assume_mtr, str) and assume_mtr in ALLOWED_MTR_DIRECTIONS),
        f"assume_mtr must be None or one of {sorted(ALLOWED_MTR_DIRECTIONS)}",
    )
    require(isinstance(assume_mts, bool), "assume_mts must be a bool")

    # Use the decimal input values throughout. Near an empty set, an
    # additive tolerance or a rounded mean can reverse feasibility.
    y1, y0, share, lower, upper, missing1, missing0 = (
        Fraction(str(v)) for v in (y1_obs, y0_obs, p, lo, hi, miss1, miss0)
    )
    a_min = (1 - missing1) * y1 + missing1 * lower
    a_max = (1 - missing1) * y1 + missing1 * upper
    b_min = (1 - missing0) * y0 + missing0 * lower
    b_max = (1 - missing0) * y0 + missing0 * upper

    # Within each arm, the counterfactual mean can reach either endpoint.
    worst_lb = share * (a_min - upper) + (1 - share) * (lower - b_max)
    worst_ub = share * (a_max - lower) + (1 - share) * (upper - b_min)
    lb, ub = worst_lb, worst_ub
    assumptions_applied = ["bounded_outcome"]
    if assume_mts:
        # E[Y(d)|D=1] >= E[Y(d)|D=0] for both treatments. The upper
        # bound is attained by equal conditional means across arms.
        ub = min(ub, a_max - b_min)
        assumptions_applied.append("monotone_treatment_selection")
    if assume_mtr == "nonnegative":
        lb = max(lb, Fraction(0))
        assumptions_applied.append("monotone_treatment_response_nonnegative")
    elif assume_mtr == "nonpositive":
        ub = min(ub, Fraction(0))
        assumptions_applied.append("monotone_treatment_response_nonpositive")
    require(lb <= ub, "assumptions are mutually incompatible (lb > ub)")

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "manski_partial_id_bounds",
        "epistemic_class": "partial_id_bound",
        "treated_share": p,
        "outcome_support": [lo, hi],
        "missingness_shares": {"treated": miss1, "control": miss0},
        "worst_case_bounds": _bound_interval(worst_lb, worst_ub),
        "worst_case_width": _bound_float(worst_ub - worst_lb),
        "tightened_bounds": _bound_interval(lb, ub),
        "tightened_width": _bound_float(ub - lb),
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


def _constant_term() -> dict[str, Any]:
    return {
        "kind": "constant",
        "variable_idx": None,
        "variable_name": None,
        "knot_val": None,
        "is_right_hinge": None,
        "category": None,
        "gcv_score": 0.0,
        "rss_score": 0.0,
        "parent1": None,
        "parent2": None,
    }


def _hinge_term(
    variable_idx: int,
    variable_name: str,
    knot_val: float,
    is_right_hinge: bool,
) -> dict[str, Any]:
    return {
        "kind": "hinge",
        "variable_idx": variable_idx,
        "variable_name": variable_name,
        "knot_val": float(knot_val),
        "is_right_hinge": is_right_hinge,
        "category": None,
        "gcv_score": 0.0,
        "rss_score": 0.0,
        "parent1": None,
        "parent2": None,
    }


def _interaction_term(
    parent1: dict[str, Any], parent2: dict[str, Any]
) -> dict[str, Any]:
    return {
        "kind": "interaction",
        "variable_idx": None,
        "variable_name": None,
        "knot_val": None,
        "is_right_hinge": None,
        "category": None,
        "gcv_score": 0.0,
        "rss_score": 0.0,
        "parent1": parent1,
        "parent2": parent2,
    }


def _resolve_term_feature(
    term: dict[str, Any],
    x: dict[str, float],
    feature_names: list[str] | tuple[str, ...] | None = None,
) -> float:
    vname = term.get("variable_name")
    if isinstance(vname, str) and vname in x:
        return x[vname]
    vidx = term.get("variable_idx")
    if (
        isinstance(vidx, int)
        and not isinstance(vidx, bool)
        and feature_names is not None
        and 0 <= vidx < len(feature_names)
    ):
        return x[feature_names[vidx]]
    raise ValueError(
        f"basis term references unknown feature: variable_name={vname!r}, "
        f"variable_idx={vidx!r}"
    )


def _eval_term(
    term: dict[str, Any],
    x: dict[str, float],
    feature_names: list[str] | tuple[str, ...] | None = None,
) -> float:
    require(isinstance(term, dict), "basis term must be an object")
    kind = term.get("kind")
    require(
        isinstance(kind, str) and bool(kind),
        "basis term is missing a valid 'kind' field",
    )
    if kind == "constant":
        return 1.0
    if kind == "hinge":
        val = _resolve_term_feature(term, x, feature_names)
        knot = _finite_float(term.get("knot_val"), "knot_val")
        is_right = term.get("is_right_hinge")
        require(
            isinstance(is_right, bool), "hinge term requires boolean is_right_hinge"
        )
        out = max(0.0, val - knot) if is_right else max(0.0, knot - val)
        if term.get("parent1") is not None:
            out *= _eval_term(term["parent1"], x, feature_names)
        return out
    if kind == "linear":
        out = _resolve_term_feature(term, x, feature_names)
        if term.get("parent1") is not None:
            out *= _eval_term(term["parent1"], x, feature_names)
        return out
    if kind == "interaction":
        parent1 = term.get("parent1")
        parent2 = term.get("parent2")
        require(
            isinstance(parent1, dict) and isinstance(parent2, dict),
            "interaction basis term requires parent1 and parent2 objects",
        )
        return _eval_term(parent1, x, feature_names) * _eval_term(
            parent2, x, feature_names
        )
    raise ValueError(f"unsupported basis term kind: {kind!r}")


def _fit_ols_ridge(
    x_rows: list[dict[str, float]],
    y: list[float],
    terms: list[dict[str, Any]],
    ridge: float,
    feature_names: tuple[str, ...],
) -> tuple[list[float], float]:
    n = len(y)
    p = len(terms)
    design = [[_eval_term(t, row, feature_names) for t in terms] for row in x_rows]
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
) -> tuple[list[dict[str, Any]], list[float], float, float]:
    n = len(y)
    terms: list[dict[str, Any]] = [_constant_term()]
    best_coeffs, best_rss = _fit_ols_ridge(x_rows, y, terms, ridge, feature_names)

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
        for fidx, fname in enumerate(feature_names):
            for knot in knots_by_feature[fname]:
                right_h = _hinge_term(fidx, fname, knot, True)
                left_h = _hinge_term(fidx, fname, knot, False)
                candidates: list[list[dict[str, Any]]] = [[right_h, left_h]]
                if max_degree >= 2 and len(terms) > 1:
                    for parent in terms[1:]:
                        if (
                            parent["kind"] == "hinge"
                            and parent["variable_name"] != fname
                        ):
                            candidates.append(
                                [
                                    _interaction_term(parent, right_h),
                                    _interaction_term(parent, left_h),
                                ]
                            )
                for pair in candidates:
                    trial_terms = terms + pair
                    if len(trial_terms) > max_terms + 1:
                        continue
                    coeffs, rss = _fit_ols_ridge(
                        x_rows, y, trial_terms, ridge, feature_names
                    )
                    if best_candidate is None or rss < best_candidate[0]:
                        best_candidate = (rss, trial_terms, coeffs, rss)
        if best_candidate is None or best_candidate[0] >= best_rss - 1e-9:
            break
        _, terms, best_coeffs, best_rss = best_candidate

    # Backward GCV pruning pass.
    best_model = (
        terms,
        best_coeffs,
        _gcv_score(best_rss, n, len(terms), penalty),
        best_rss,
    )
    current_terms = terms[:]
    while len(current_terms) > 1:
        best_drop: tuple[float, list[dict[str, Any]], list[float], float] | None = None
        for idx in range(1, len(current_terms)):
            reduced = current_terms[:idx] + current_terms[idx + 1 :]
            coeffs, rss = _fit_ols_ridge(x_rows, y, reduced, ridge, feature_names)
            gcv = _gcv_score(rss, n, len(reduced), penalty)
            if best_drop is None or gcv < best_drop[0]:
                best_drop = (gcv, reduced, coeffs, rss)
        if best_drop is None:
            break
        gcv, current_terms, coeffs, rss = best_drop
        if gcv <= best_model[2]:
            best_model = (current_terms, coeffs, gcv, rss)
    return best_model


def _extract_knots(terms: list[dict[str, Any]]) -> dict[str, list[float]]:
    knots: dict[str, set[float]] = {}

    def _visit(t: dict[str, Any]) -> None:
        if t.get("kind") == "hinge":
            vname = str(t["variable_name"])
            knots.setdefault(vname, set()).add(round(float(t["knot_val"]), 6))
            if t.get("parent1") is not None:
                _visit(t["parent1"])
        elif t.get("kind") == "interaction":
            if t.get("parent1") is not None:
                _visit(t["parent1"])
            if t.get("parent2") is not None:
                _visit(t["parent2"])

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
    penalty: float = 2.0,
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
    pen_val = _finite_float(penalty, "penalty")
    require(pen_val >= 0.0, "penalty must be >= 0")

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
        f_terms, f_coeffs, _, _ = _fit_mars_once(
            tr_x,
            tr_y,
            fnames,
            max_terms=max_terms,
            max_degree=max_degree,
            ridge=r_val,
            penalty=pen_val,
        )
        sq_err = 0.0
        for row, yi in zip(va_x, va_y, strict=True):
            pred = sum(
                f_coeffs[j] * _eval_term(f_terms[j], row, fnames)
                for j in range(len(f_terms))
            )
            sq_err += (yi - pred) ** 2
        mars_rmses.append(math.sqrt(sq_err / max(1, len(va_y))))
        linear_rmses.append(
            _linear_baseline_rmse(tr_x, tr_y, va_x, va_y, fnames, r_val)
        )

    terms, coeffs, gcv, full_rss = _fit_mars_once(
        x_rows,
        y_vals,
        fnames,
        max_terms=max_terms,
        max_degree=max_degree,
        ridge=r_val,
        penalty=pen_val,
    )
    knots = _extract_knots(terms)
    mean_mars_rmse = sum(mars_rmses) / len(mars_rmses)
    mean_lin_rmse = sum(linear_rmses) / len(linear_rmses)
    full_mse = full_rss / max(1, len(rows))

    return {
        "schema_version": SCHEMA_VERSION,
        "analysis_type": "mars_digital_cliff_discovery",
        "epistemic_class": "modelled_scenario",
        "mars_pinned_revision": MARS_PINNED_REVISION,
        "params": {
            "max_degree": max_degree,
            "penalty": pen_val,
            "max_terms": max_terms,
            "minspan_alpha": 0.0,
            "endspan_alpha": 0.0,
            "minspan": -1,
            "endspan": -1,
            "allow_linear": True,
            "allow_missing": False,
            "feature_importance_type": None,
            "categorical_features": [],
        },
        "cv_config": {
            "k_folds": k,
            "seed": seed,
            "ridge": r_val,
            "target_name": target_name,
        },
        "feature_names": list(fnames),
        "basis_terms": terms,
        "coefficients": [round(c, 10) for c in coeffs],
        "metrics": {
            "rss": round(full_rss, 6),
            "mse": round(full_mse, 6),
            "gcv": round(gcv, 6),
        },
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
        "model_type": "Earth",
        "module_version": None,
        "mars_pinned_revision": MARS_PINNED_REVISION,
        "epistemic_class": "modelled_scenario",
        "ecological_inference_caveat": True,
        "params": dict(fit_result["params"]),
        "cv_config": dict(fit_result["cv_config"]),
        "feature_schema": {
            "n_features": len(fnames),
            "feature_names": fnames,
        },
        "basis_terms": fit_result["basis_terms"],
        "coefficients": fit_result["coefficients"],
        "metrics": dict(fit_result["metrics"]),
        "categorical_imputer": None,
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
    require(isinstance(spec["params"], dict), "model spec 'params' must be an object")
    require(
        isinstance(spec["feature_schema"], dict),
        "model spec 'feature_schema' must be an object",
    )
    terms = spec["basis_terms"]
    coeffs = spec["coefficients"]
    require(
        isinstance(terms, list)
        and isinstance(coeffs, list)
        and len(terms) == len(coeffs),
        "basis_terms and coefficients must be equal-length lists",
    )
    for idx, term in enumerate(terms):
        require(isinstance(term, dict), f"basis term at index {idx} must be an object")
        kind = term.get("kind")
        require(
            isinstance(kind, str) and bool(kind),
            f"basis term at index {idx} is missing a valid 'kind' field",
        )
    fnames = spec["feature_schema"].get("feature_names")
    require(
        isinstance(fnames, list) and bool(fnames),
        "feature_schema.feature_names required",
    )
    n_features = spec["feature_schema"].get("n_features")
    if n_features is not None:
        require(
            isinstance(n_features, int)
            and not isinstance(n_features, bool)
            and n_features == len(fnames),
            "feature_schema.n_features must equal len(feature_names)",
        )
    preds: list[float] = []
    for row in rows:
        require(isinstance(row, dict), "prediction row must be an object")
        x = {f: _finite_float(row.get(f), f) for f in fnames}
        val = sum(
            _finite_float(coeffs[j], "coefficient") * _eval_term(terms[j], x, fnames)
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
        se_pre=hd.get("se_pre"),
        m_grid=hd.get("m_grid", (0.0, 0.5, 1.0, 2.0)),
        method=hd.get("method", "relative_magnitudes"),
        post_horizon=hd.get("post_horizon", 1),
        alpha=hd.get("alpha", 0.05),
    )
    mk = bundle.get("manski")
    required = {"y_treated_obs", "y_control_obs", "treated_share", "y_min", "y_max"}
    optional = {"p_missing_treated", "p_missing_control", "assume_mtr", "assume_mts"}
    require(isinstance(mk, dict) and required <= mk.keys() <= required | optional,
            "missing or unexpected Manski parameters")
    manski = compute_manski_bounds(**mk)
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
        if model_path is not None:
            require(
                model_path != out_path,
                "--output and --model-export must resolve to distinct paths",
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
