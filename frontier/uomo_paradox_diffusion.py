# SPDX-License-Identifier: Apache-2.0
"""Offline Australian UOMO Paradox diffusion & complementarity pipeline (TRACK-19-PR-1).

Models Australia's overlapping connectivity transitions (3G shutdown Dec 2023 /
Oct 2024 -> 4G/5G terrestrial -> NBN Fixed Wireless / Sky Muster / LEO fixed ->
Dec 2027 Universal Outdoor Mobile Obligation Direct-to-Device) using exact
``edithatogo/innovate`` kernel contracts:

1. ``norton_bass`` (``variant="successive_generations"``): four-generation
   substitution trajectories and analytical signed derivatives.
2. ``multi_product``: competitive diffusion across terrestrial mobile,
   fixed wireless / LEO broadband, and outdoor-only D2D.
3. ``complementary_goods``: coupled diffusion of indoor-capable broadband,
   household affordability, and digital ability for video telehealth —
   quantifying Australia's 2026–2028 **UOMO Paradox** (outdoor D2D lifts
   outdoor emergency calling reach while leaving indoor video telehealth,
   affordability, and cyclone resilience gaps largely unresolved).
4. ``split_conformal``: calibration-only prediction intervals compatible with
   ``innovate`` (``calibrate_prediction_intervals``) and ``TRACK-13`` disjoint
   holdout conventions.

Pure Python 3.15.1 stdlib core with optional Polars / Arrow IPC export and
explicit ``innovate`` request envelope generation so live sibling parity can be
verified independently by ``tests/verify_track19_innovate_interop.py``.

Guardrails:
- Australia-only (``AU``), public/open data only, ``emails_sent = 0``.
- All outputs are tagged ``modelled_scenario`` with deterministic seeds and
  manifest replay; ``causal_estimate`` is refused while ``TRACK-11`` remains
  ``not_estimable`` with null ``causal_effect``, ``qaly_gain``, and ``icer``.
- Standalone ``mchs`` NWAU is deprecated (``standalone_mchs_dependency = None``).
- CARE principles: any ``ILOC``/``IARE`` stratum enforces a
  ``care_governance_receipt`` public-promotion hold; zero external outreach.
- Platinum remains conceptual only (``src/medallion.rs`` stays 3-tier).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.1"
SLICE_ID = "TRACK-19-PR-1"
COUNTRY_CODE = "AU"
INNOVATE_PINNED_REVISION = "963a06e89cea9347a4623d1fc70dd31ddb6d2872"
INNOVATE_CONTRACT_VERSION = "0.7.0a1"
Evaluator = Callable[[dict[str, Any]], dict[str, Any]]
DEFAULT_SEED = 20261222

# Policy timeline anchored to t = 0.0 at 2020-01-01 (years).
TIMELINE_ORIGIN_YEAR = 2020
TPG_3G_CLOSURE_YEAR = 3.92  # Dec 2023 (15 Dec 2023 gradual start)
TPG_3G_REMAINING_AVAILABILITY = 0.80  # Post-TPG, pre-Telstra/Optus 3G availability
TELSTRA_OPTUS_3G_SHUTDOWN_YEAR = 4.75  # Oct 2024
UOMO_D2D_LAUNCH_YEAR = 7.92  # Dec 2027 (Universal Outdoor Mobile Obligation)

ALLOWED_EPISTEMIC_CLASSES = frozenset({"modelled_scenario"})
ALLOWED_GEOGRAPHY_TYPES = frozenset({"SA3", "STE", "AUS", "ILOC", "IARE"})
CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
ALLOWED_SCENARIOS = frozenset(
    {
        "baseline_uomo_outdoor_only",
        "bundled_indoor_affordability_ability",
        "cyclone_resilience_stress",
    }
)

ARROW_TRAJECTORY_SCHEMA: tuple[dict[str, Any], ...] = (
    {"name": "scenario_id", "arrow_type": "utf8", "nullable": False},
    {"name": "country_code", "arrow_type": "utf8", "nullable": False},
    {"name": "epistemic_class", "arrow_type": "utf8", "nullable": False},
    {"name": "time_year", "arrow_type": "float64", "nullable": False},
    {"name": "calendar_quarter", "arrow_type": "utf8", "nullable": False},
    {"name": "gen1_3g_legacy", "arrow_type": "float64", "nullable": False},
    {"name": "gen2_4g_5g_terrestrial", "arrow_type": "float64", "nullable": False},
    {"name": "gen3_nbn_fw_leo_broadband", "arrow_type": "float64", "nullable": False},
    {"name": "gen4_uomo_d2d_outdoor", "arrow_type": "float64", "nullable": False},
    {"name": "rate_gen1_3g_legacy", "arrow_type": "float64", "nullable": False},
    {"name": "rate_gen2_4g_5g_terrestrial", "arrow_type": "float64", "nullable": False},
    {
        "name": "rate_gen3_nbn_fw_leo_broadband",
        "arrow_type": "float64",
        "nullable": False,
    },
    {"name": "rate_gen4_uomo_d2d_outdoor", "arrow_type": "float64", "nullable": False},
    {"name": "mp_terrestrial_4g_5g", "arrow_type": "float64", "nullable": False},
    {"name": "mp_nbn_fw_leo_broadband", "arrow_type": "float64", "nullable": False},
    {"name": "mp_uomo_d2d_outdoor", "arrow_type": "float64", "nullable": False},
    {"name": "indoor_capable_share", "arrow_type": "float64", "nullable": False},
    {"name": "affordability_ability_share", "arrow_type": "float64", "nullable": False},
    {
        "name": "emergency_outdoor_calling_share",
        "arrow_type": "float64",
        "nullable": False,
    },
    {
        "name": "indoor_video_telehealth_share",
        "arrow_type": "float64",
        "nullable": False,
    },
    {"name": "uomo_paradox_gap", "arrow_type": "float64", "nullable": False},
    {
        "name": "telehealth_interval_confidence",
        "arrow_type": "float64",
        "nullable": False,
    },
    {"name": "telehealth_lower", "arrow_type": "float64", "nullable": False},
    {"name": "telehealth_upper", "arrow_type": "float64", "nullable": False},
    {"name": "holdout_partition", "arrow_type": "utf8", "nullable": False},
)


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


def _validate_time_grid(time: list[float], *, allow_zero: bool = True) -> list[float]:
    require(isinstance(time, list) and len(time) > 0, "time must be a non-empty list")
    parsed: list[float] = []
    for idx, val in enumerate(time):
        t = _finite_float(val, f"time[{idx}]")
        if allow_zero:
            require(t >= 0.0, f"time[{idx}] must be nonnegative")
        if parsed:
            require(t > parsed[-1], "time must be strictly increasing")
        parsed.append(t)
    return parsed


def _strict_json_loads(raw: bytes) -> Any:
    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            require(k not in obj, f"duplicate JSON key: {k!r}")
            obj[k] = v
        return obj

    def _reject_const(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant not permitted: {token}")

    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_dups,
            parse_constant=_reject_const,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid UTF-8/JSON input: {exc}") from exc


def innovate_provider(root: Path) -> Evaluator:
    """Use an explicitly provisioned trusted checkout, never the consumer's Python."""
    root = root.resolve(strict=True)
    python = root / ".venv/bin/python"
    bridge = Path(__file__).with_name("innovate_provider.py").resolve(strict=True)
    require((root / ".git").exists() and python.is_file(), "missing Innovate environment")

    def run(*argv: str, data: bytes | None = None) -> bytes:
        try:
            return subprocess.run(argv, input=data, cwd=root, capture_output=True,
                                  timeout=90, check=True).stdout
        except subprocess.SubprocessError as exc:
            raise RuntimeError("pinned Innovate invocation failed") from exc

    require(run("git", "rev-parse", "HEAD").decode().strip() == INNOVATE_PINNED_REVISION
            and not run("git", "status", "--porcelain", "--untracked-files=no"),
            "Innovate must be at the clean reviewed revision")

    def evaluate(request: dict[str, Any]) -> dict[str, Any]:
        raw = run(str(python), "-I", "-B", str(bridge),
                  data=json.dumps(request, allow_nan=False).encode())
        return _strict_json_loads(raw)

    return evaluate


def _predict_native(evaluate: Evaluator, model: str, times: list[float],
                    parameters: dict[str, float], options: dict[str, Any],
                    width: int) -> tuple[list[list[float]], list[list[float]]]:
    request = {"operation": "predict", "model": model, "time": times,
               "parameters": parameters, "model_options": options}
    result = evaluate(json.loads(json.dumps(request, allow_nan=False)))
    require(isinstance(result, dict) and set(result) == {"time", "rows", "rates"}
            and _validate_time_grid(result["time"]) == times, "changed native prediction support")

    def matrix(name: str) -> list[list[float]]:
        data = result[name]
        require(isinstance(data, list) and len(data) == len(times)
                and all(isinstance(row, list) and len(row) == width for row in data),
                f"invalid native {name} dimensions")
        return [[_finite_float(value, name) for value in row] for row in data]

    rows, rates = matrix("rows"), matrix("rates")
    require(all(x >= 0 for row in rows for x in row), "negative native level")
    if model == "norton_bass":
        for j, launch in enumerate(options["launch_times"]):
            require(all(r[j] == 0 for t, r in zip(times, rows, strict=True) if t <= launch),
                    "nonzero native generation at or before launch")
            # A right derivative can be nonzero at launch. Substitution can
            # produce a negative rate later in a generation's lifetime.
            require(all(r[j] == 0 for t, r in zip(times, rates, strict=True) if t < launch),
                    "nonzero pre-launch rate in native prediction")
    elif times[0] == options["initial_time"]:
        require(all(math.isclose(got, expected, rel_tol=1e-12, abs_tol=1e-14)
                    for got, expected in zip(rows[0], options["initial_values"], strict=True)),
                "native prediction changed the initial state")
    return rows, rates


def _no_symlink_destination(path: Path) -> Path:
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError(f"refusing symlink path component: {component}")
    return path


def _active_legacy_3g_factor(time_year: float) -> float:
    """Return active legacy 3G availability factor under Australia's shutdown schedule."""
    if time_year < TPG_3G_CLOSURE_YEAR:
        return 1.0
    if time_year < TELSTRA_OPTUS_3G_SHUTDOWN_YEAR:
        return TPG_3G_REMAINING_AVAILABILITY
    return 0.0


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


def _format_quarter(time_year: float) -> str:
    total_quarters = round(time_year * 4.0)
    year = TIMELINE_ORIGIN_YEAR + total_quarters // 4
    quarter = (total_quarters % 4) + 1
    return f"{year}-Q{quarter}"


def _bass_fraction(dt: float, p: float, q: float) -> tuple[float, float]:
    """Exact Bass cumulative fraction and right derivative matching innovate."""
    if dt < 0.0 or p == 0.0:
        return (0.0, 0.0)
    decay = math.exp(-(p + q) * dt)
    frac = p * (-math.expm1(-(p + q) * dt)) / (p + q * decay)
    rate = (p + q * frac) * (1.0 - frac)
    return (frac, rate)


def predict_norton_bass(
    time: list[float],
    parameters: dict[str, float],
    *,
    n_generations: int,
    launch_times: list[float],
    variant: str = "successive_generations",
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Exact mirror of ``innovate`` ``norton_bass`` (``successive_generations``)."""
    times = _validate_time_grid(time)
    require(
        isinstance(n_generations, int) and 1 <= n_generations <= 32,
        "n_generations must be an integer in 1..=32",
    )
    require(
        variant == "successive_generations",
        f"unsupported Norton-Bass variant: {variant!r}",
    )
    require(
        isinstance(launch_times, list) and len(launch_times) == n_generations,
        "launch_times must match n_generations",
    )
    launches: list[float] = []
    for idx, lt in enumerate(launch_times):
        v = _finite_float(lt, f"launch_times[{idx}]")
        require(v >= 0.0, "launch_times must be nonnegative")
        if launches:
            require(v >= launches[-1], "launch_times must be non-decreasing")
        launches.append(v)

    require(isinstance(parameters, dict), "parameters must be a dict")
    expected_keys = {
        f"{prefix}{i}"
        for i in range(1, n_generations + 1)
        for prefix in ("p", "q", "m")
    }
    require(
        set(parameters.keys()) == expected_keys,
        "parameters must contain exactly p_i, q_i, m_i for 1..=n_generations",
    )
    triples: list[tuple[float, float, float]] = []
    for i in range(1, n_generations + 1):
        p_i = _finite_float(parameters[f"p{i}"], f"p{i}")
        q_i = _finite_float(parameters[f"q{i}"], f"q{i}")
        m_i = _finite_float(parameters[f"m{i}"], f"m{i}")
        require(p_i >= 0.0 and q_i >= 0.0, f"p{i}/q{i} must be nonnegative")
        require(m_i > 0.0, f"m{i} must be positive")
        triples.append((p_i, q_i, m_i))

    if innovate_evaluator is not None:
        rows, rates = _predict_native(
            innovate_evaluator, "norton_bass", times, parameters,
            {"n_generations": n_generations, "variant": variant, "launch_times": launches}, n_generations,
        )
    else:
        rows: list[list[float]] = []
        rates: list[list[float]] = []
        for t in times:
            quantities: list[tuple[float, float, float]] = []
            for (p_i, q_i, m_i), launch in zip(triples, launches, strict=True):
                frac, frac_rate = _bass_fraction(t - launch, p_i, q_i)
                quantities.append((frac, frac_rate, m_i))

            levels: list[float] = []
            derivs: list[float] = []
            inherited = 0.0
            inherited_rate = 0.0
            for g, (frac, frac_rate, m_i) in enumerate(quantities):
                level = frac * (m_i + inherited)
                rate = frac_rate * (m_i + inherited) + frac * inherited_rate
                next_frac, next_rate = (
                    (quantities[g + 1][0], quantities[g + 1][1])
                    if g + 1 < n_generations
                    else (0.0, 0.0)
                )
                levels.append(level * (1.0 - next_frac))
                derivs.append(rate * (1.0 - next_frac) - level * next_rate)
                inherited = level
                inherited_rate = rate
            rows.append(levels)
            rates.append(derivs)

    return {
        "model_key": "norton_bass",
        "model_name": "NortonBassModel",
        "variant": variant,
        "n_generations": n_generations,
        "launch_times": launches,
        "parameters": {k: float(parameters[k]) for k in sorted(parameters)},
        "time": times,
        "columns": [f"prediction_{i}" for i in range(1, n_generations + 1)],
        "rate_columns": [f"rate_{i}" for i in range(1, n_generations + 1)],
        "rows": rows,
        "rates": rates,
        "rate_semantics": "signed_derivative_not_gross_incidence",
    }


def _rk4_integrate(
    grid: list[float],
    origin: float,
    initial: list[float],
    rhs: Any,
    *,
    max_step: float = 0.01,
) -> list[list[float]]:
    """Deterministic RK4 ODE integrator matching innovate competitive models."""
    require(origin <= grid[0], "time precedes initial_time")
    state = list(initial)
    cur_t = origin
    out: list[list[float]] = []

    for target_t in grid:
        if target_t > cur_t:
            span = target_t - cur_t
            n_steps = max(1, math.ceil(span / max_step))
            h = span / n_steps
            for step in range(n_steps):
                t_i = cur_t + step * h
                k1 = rhs(t_i, state)
                s2 = [y + 0.5 * h * d for y, d in zip(state, k1, strict=True)]
                k2 = rhs(t_i + 0.5 * h, s2)
                s3 = [y + 0.5 * h * d for y, d in zip(state, k2, strict=True)]
                k3 = rhs(t_i + 0.5 * h, s3)
                s4 = [y + h * d for y, d in zip(state, k3, strict=True)]
                k4 = rhs(t_i + h, s4)
                state = [
                    y + (h / 6.0) * (a + 2.0 * b + 2.0 * c + d)
                    for y, a, b, c, d in zip(state, k1, k2, k3, k4, strict=True)
                ]
                require(
                    all(math.isfinite(v) for v in state),
                    "ODE state exceeded finite numerical domain",
                )
            cur_t = target_t
        out.append(list(state))
    return out


def predict_complementary_goods(
    time: list[float],
    parameters: dict[str, float],
    *,
    initial_values: list[float],
    initial_time: float = 0.0,
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Exact mirror of ``innovate`` ``complementary_goods`` ODE."""
    times = _validate_time_grid(time)
    origin = _finite_float(initial_time, "initial_time")
    require(0.0 <= origin <= times[0], "initial_time must be nonnegative and precede the time grid")
    require(
        isinstance(initial_values, list) and len(initial_values) == 2,
        "initial_values must have length 2 for complementary_goods",
    )
    init = [
        _finite_float(v, f"initial_values[{i}]") for i, v in enumerate(initial_values)
    ]
    require(all(v >= 0.0 for v in init), "initial_values must be nonnegative")

    expected = {"k1", "k2", "c1", "c2"}
    require(
        isinstance(parameters, dict) and set(parameters.keys()) == expected,
        "complementary_goods parameters must be exactly k1, k2, c1, c2",
    )
    k1 = _finite_float(parameters["k1"], "k1")
    k2 = _finite_float(parameters["k2"], "k2")
    c1 = _finite_float(parameters["c1"], "c1")
    c2 = _finite_float(parameters["c2"], "c2")
    require(
        min(k1, k2, c1, c2) >= 0.0,
        "complementary_goods parameters must be nonnegative",
    )

    def rhs(_t: float, y: list[float]) -> list[float]:
        return [
            k1 * y[0] * (1.0 - y[0]) + c1 * y[0] * y[1],
            k2 * y[1] * (1.0 - y[1]) + c2 * y[0] * y[1],
        ]

    if innovate_evaluator is not None:
        rows, rates = _predict_native(
            innovate_evaluator, "complementary_goods", times, parameters,
            {"initial_time": origin, "initial_values": init}, 2,
        )
    else:
        rows = _rk4_integrate(times, origin, init, rhs)
        rates = [rhs(t, row) for t, row in zip(times, rows, strict=True)]
    return {
        "model_key": "complementary_goods",
        "model_name": "ComplementaryGoodsModel",
        "initial_time": origin,
        "initial_values": init,
        "parameters": {"c1": c1, "c2": c2, "k1": k1, "k2": k2},
        "time": times,
        "columns": ["prediction_1", "prediction_2"],
        "rate_columns": ["rate_1", "rate_2"],
        "rows": rows,
        "rates": rates,
        "rate_semantics": "signed_derivative_not_gross_incidence",
    }


def predict_multi_product(
    time: list[float],
    parameters: dict[str, float],
    *,
    n_products: int,
    initial_values: list[float],
    initial_time: float = 0.0,
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Exact mirror of ``innovate`` ``multi_product`` competitive diffusion ODE."""
    times = _validate_time_grid(time)
    origin = _finite_float(initial_time, "initial_time")
    require(0.0 <= origin <= times[0], "initial_time must be nonnegative and precede the time grid")
    require(
        isinstance(n_products, int) and 2 <= n_products <= 16,
        "n_products must be an integer in 2..=16",
    )
    require(
        isinstance(initial_values, list) and len(initial_values) == n_products,
        "initial_values length must match n_products",
    )
    init = [
        _finite_float(v, f"initial_values[{i}]") for i, v in enumerate(initial_values)
    ]
    require(all(v >= 0.0 for v in init), "initial_values must be nonnegative")

    expected: set[str] = set()
    for prefix in ("p", "q", "m"):
        for i in range(1, n_products + 1):
            expected.add(f"{prefix}{i}")
    for i in range(1, n_products + 1):
        for j in range(1, n_products + 1):
            if i != j:
                expected.add(f"alpha_{i}_{j}")
    require(
        isinstance(parameters, dict) and set(parameters.keys()) == expected,
        "multi_product parameters must match complete p_i, q_i, m_i, alpha_i_j set",
    )

    p_vec = [
        _finite_float(parameters[f"p{i}"], f"p{i}") for i in range(1, n_products + 1)
    ]
    q_vec = [
        _finite_float(parameters[f"q{i}"], f"q{i}") for i in range(1, n_products + 1)
    ]
    m_vec = [
        _finite_float(parameters[f"m{i}"], f"m{i}") for i in range(1, n_products + 1)
    ]
    require(all(v >= 0.0 for v in p_vec + q_vec), "p_i and q_i must be nonnegative")
    require(all(v > 0.0 for v in m_vec), "m_i must be positive")
    alphas: list[list[float]] = []
    for i in range(1, n_products + 1):
        row_a: list[float] = []
        for j in range(1, n_products + 1):
            if i == j:
                row_a.append(0.0)
            else:
                a_ij = _finite_float(parameters[f"alpha_{i}_{j}"], f"alpha_{i}_{j}")
                require(a_ij >= 0.0, f"alpha_{i}_{j} must be nonnegative")
                row_a.append(a_ij)
        alphas.append(row_a)

    def rhs(_t: float, y: list[float]) -> list[float]:
        derivs: list[float] = []
        for i in range(n_products):
            inter = sum(alphas[i][j] * y[j] for j in range(n_products) if j != i)
            derivs.append(
                (p_vec[i] + q_vec[i] * y[i] / m_vec[i]) * (m_vec[i] - y[i] - inter)
            )
        return derivs

    if innovate_evaluator is not None:
        rows, rates = _predict_native(
            innovate_evaluator, "multi_product", times, parameters,
            {"n_products": n_products, "initial_time": origin, "initial_values": init}, n_products,
        )
    else:
        rows = _rk4_integrate(times, origin, init, rhs)
        rates = [rhs(t, row) for t, row in zip(times, rows, strict=True)]
    return {
        "model_key": "multi_product",
        "model_name": "MultiProductDiffusionModel",
        "n_products": n_products,
        "initial_time": origin,
        "initial_values": init,
        "parameters": {k: float(parameters[k]) for k in sorted(parameters)},
        "time": times,
        "columns": [f"prediction_{i}" for i in range(1, n_products + 1)],
        "rate_columns": [f"rate_{i}" for i in range(1, n_products + 1)],
        "rows": rows,
        "rates": rates,
        "rate_semantics": "signed_derivative_not_gross_incidence",
    }


def calibrate_split_conformal(
    *,
    time: list[float],
    observed: list[float],
    predicted: list[float],
    holdout: list[float],
    confidence: float = 0.8,
    assumptions: list[str] | None = None,
    block_ids: list[str] | None = None,
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Exact mirror of ``innovate`` ``calibrate_prediction_intervals`` (``split_conformal``).

    Also enforces ``TRACK-13`` disjoint block holdout conventions when
    ``block_ids`` are supplied so no calibration block leaks into evaluation.
    """
    conf = _finite_float(confidence, "confidence")
    require(0.0 < conf < 1.0, "confidence must be between 0 and 1")
    times = _validate_time_grid(time)
    n = len(times)
    require(
        isinstance(observed, list)
        and isinstance(predicted, list)
        and isinstance(holdout, list)
        and len(observed) == n
        and len(predicted) == n
        and len(holdout) == n,
        "calibration arrays must have matching nonzero lengths",
    )
    obs = [_finite_float(v, f"observed[{i}]") for i, v in enumerate(observed)]
    pred = [_finite_float(v, f"predicted[{i}]") for i, v in enumerate(predicted)]
    mask = [_finite_float(v, f"holdout[{i}]") for i, v in enumerate(holdout)]
    require(
        all(m in (0.0, 1.0) for m in mask),
        "holdout mask entries must be 0.0 (calibration) or 1.0 (evaluation)",
    )

    cal_indices = [i for i, m in enumerate(mask) if m == 0.0]
    eval_indices = [i for i, m in enumerate(mask) if m != 0.0]
    require(
        bool(cal_indices) and bool(eval_indices),
        "split conformal requires calibration and evaluation rows",
    )

    if block_ids is not None:
        require(
            isinstance(block_ids, list) and len(block_ids) == n,
            "block_ids must match calibration array length",
        )
        cal_blocks = {block_ids[i] for i in cal_indices}
        eval_blocks = {block_ids[i] for i in eval_indices}
        overlap = sorted(cal_blocks & eval_blocks)
        require(
            not overlap,
            f"TRACK-13 holdout violation: calibration and evaluation share blocks {overlap}",
        )

    residuals = [a - f for a, f in zip(obs, pred, strict=True)]
    require(
        all(math.isfinite(r) for r in residuals),
        "calibration residual exceeds finite numerical domain",
    )
    cal_scores = sorted(abs(residuals[i]) for i in cal_indices)
    rank = math.ceil((len(cal_scores) + 1) * conf)
    require(
        rank <= len(cal_scores),
        "too few calibration rows for a finite interval at this confidence",
    )
    block_metadata = {}
    if innovate_evaluator is None:
        width = cal_scores[rank - 1]
        lower = [p - width for p in pred]
        upper = [p + width for p in pred]
    else:
        require(times[cal_indices[-1]] < times[eval_indices[0]], "overlapping temporal holdout")
        block_metadata = {"temporal_block_holdout": True,
                          "calibration_end_time": times[cal_indices[-1]],
                          "holdout_start_time": times[eval_indices[0]]}
        payload = {"method": "split_conformal", "confidence": conf, "time": times,
                   "observed": obs, "predicted": pred, "holdout": mask,
                   "assumptions": list(assumptions or []), "temporal_block_holdout": True}
        answer = innovate_evaluator({"operation": "calibrate_prediction_intervals",
                                     "payload": json.loads(json.dumps(payload, allow_nan=False))})
        require(isinstance(answer, dict) and answer.get("workflow") == "uncertainty_calibration"
                and answer.get("backend") == "cpu" and _validate_time_grid(answer.get("time")) == times
                and isinstance(answer.get("mean"), list)
                and [_finite_float(x, "native mean") for x in answer["mean"]] == pred,
                "invalid native calibration support")
        metadata = answer.get("metadata")
        require(isinstance(metadata, dict) and metadata.get("method") == "split_conformal"
                and metadata.get("confidence") == conf
                and metadata.get("assumptions") == payload["assumptions"]
                and metadata.get("temporal_block_holdout") is True
                and all(_finite_float(metadata.get(key), key) == block_metadata[key]
                        for key in ("calibration_end_time", "holdout_start_time")),
                "native calibration changed the holdout boundary")
        width = _finite_float(metadata.get("interval_half_width"), "native half-width")
        require(width == cal_scores[rank - 1],
                "native half-width differs from calibration-only residual rank")
        lower, upper = answer.get("lower"), answer.get("upper")
        require(all(isinstance(values, list) and len(values) == n for values in (lower, upper)),
                "invalid native interval support")
        # Both endpoints are single binary64 operations. Even one ULP can
        # change inclusion at a closed endpoint, including a singleton.
        for lo, p, hi in zip(lower, pred, upper, strict=True):
            require(_finite_float(lo, "lower") == p - width
                    and _finite_float(hi, "upper") == p + width and lo <= p <= hi,
                    "invalid native interval")
    covered = [lo <= a <= hi for lo, a, hi in zip(lower, obs, upper, strict=True)]
    coverage = sum(covered) / n
    holdout_coverage = sum(covered[i] for i in eval_indices) / len(eval_indices)

    scale = max(max(abs(r) for r in residuals), sys.float_info.min)
    residual_mean = (sum(r / scale for r in residuals) / n) * scale
    residual_rmse = math.sqrt(sum((r / scale) ** 2 for r in residuals) / n) * scale

    return {
        "workflow": "uncertainty_calibration",
        "backend": "cpu",
        "time": times,
        "mean": pred,
        "lower": lower,
        "upper": upper,
        "metadata": {
            "confidence": conf,
            "interval_half_width": width,
            "assumptions": list(assumptions or []),
            "method": "split_conformal",
            "scope": (
                "evaluation rows do not determine width; marginal coverage "
                "requires exchangeability and an independently fitted predictor"
            ),
            "calibration_rows": len(cal_indices),
            "evaluation_rows": len(eval_indices),
            "conformal_rank": rank,
            **block_metadata,
        },
        "diagnostics": {
            "coverage": coverage,
            "holdout_coverage": holdout_coverage,
            "residual_mean": residual_mean,
            "residual_rmse": residual_rmse,
        },
    }


def default_uomo_scenario_configs() -> dict[str, dict[str, Any]]:
    """Return canonical Australia 2020–2032 UOMO Paradox scenario presets."""
    time_grid = [round(i * 0.25, 4) for i in range(49)]  # 2020-Q1..2032-Q1
    base_norton_params = {
        "p1": 0.14,
        "q1": 0.28,
        "m1": 0.42,  # Legacy 3G baseline share
        "p2": 0.08,
        "q2": 0.44,
        "m2": 0.38,  # 4G/5G terrestrial macro expansion
        "p3": 0.045,
        "q3": 0.34,
        "m3": 0.14,  # NBN Fixed Wireless / Sky Muster / LEO fixed broadband
        "p4": 0.09,
        "q4": 0.52,
        "m4": 0.06,  # Dec 2027 UOMO outdoor-only D2D
    }
    launch_times = [0.0, 1.0, 3.0, UOMO_D2D_LAUNCH_YEAR]
    base_multi_product = {
        "n_products": 3,
        "initial_time": 0.0,
        "initial_values": [0.46, 0.24, 0.0],
        "d2d_launch_time": UOMO_D2D_LAUNCH_YEAR,
        "d2d_launch_initial_value": 0.0,
        "parameters": {
            "p1": 0.04,
            "p2": 0.03,
            "p3": 0.015,
            "q1": 0.24,
            "q2": 0.20,
            "q3": 0.16,
            "m1": 0.78,  # Terrestrial 4G/5G
            "m2": 0.54,  # NBN FW / Sky Muster / LEO fixed
            "m3": 0.35,  # UOMO outdoor D2D
            "alpha_1_2": 0.12,
            "alpha_1_3": 0.04,
            "alpha_2_1": 0.15,
            "alpha_2_3": 0.03,
            "alpha_3_1": 0.20,
            "alpha_3_2": 0.10,
        },
    }

    return {
        "baseline_uomo_outdoor_only": {
            "scenario_id": "baseline_uomo_outdoor_only",
            "label": "Baseline Dec 2027 UOMO outdoor-only D2D (status quo indoor/affordability)",
            "time": time_grid,
            "norton_bass": {
                "n_generations": 4,
                "variant": "successive_generations",
                "launch_times": launch_times,
                "parameters": dict(base_norton_params),
            },
            "multi_product": base_multi_product,
            "complementary_goods": {
                "initial_time": 0.0,
                # [indoor_capable_broadband, affordability_and_digital_ability]
                "initial_values": [0.46, 0.38],
                "parameters": {"k1": 0.10, "k2": 0.08, "c1": 0.03, "c2": 0.025},
            },
            "uomo_outdoor_lift_weight": 0.88,
            "uomo_indoor_passthrough": 0.04,  # Outdoor-only D2D barely penetrates indoors
            "cyclone_indoor_degradation": 0.0,
            "noise_sd": 0.014,
        },
        "bundled_indoor_affordability_ability": {
            "scenario_id": "bundled_indoor_affordability_ability",
            "label": "UOMO + bundled indoor broadband, affordability subsidy & digital ability",
            "time": time_grid,
            "norton_bass": {
                "n_generations": 4,
                "variant": "successive_generations",
                "launch_times": launch_times,
                "parameters": {
                    **base_norton_params,
                    "p3": 0.075,
                    "q3": 0.42,
                    "m3": 0.20,
                },
            },
            "multi_product": base_multi_product,
            "complementary_goods": {
                "initial_time": 0.0,
                "initial_values": [0.46, 0.38],
                "parameters": {"k1": 0.14, "k2": 0.15, "c1": 0.025, "c2": 0.025},
            },
            "uomo_outdoor_lift_weight": 0.88,
            "uomo_indoor_passthrough": 0.06,
            "cyclone_indoor_degradation": 0.0,
            "noise_sd": 0.014,
        },
        "cyclone_resilience_stress": {
            "scenario_id": "cyclone_resilience_stress",
            "label": "FNQ Cyclone resilience stress sensitivity (outdoor D2D vs indoor/backhaul loss)",
            "time": time_grid,
            "norton_bass": {
                "n_generations": 4,
                "variant": "successive_generations",
                "launch_times": launch_times,
                "parameters": dict(base_norton_params),
            },
            "multi_product": base_multi_product,
            "complementary_goods": {
                "initial_time": 0.0,
                "initial_values": [0.46, 0.38],
                "parameters": {"k1": 0.07, "k2": 0.07, "c1": 0.02, "c2": 0.02},
            },
            "uomo_outdoor_lift_weight": 0.84,
            "uomo_indoor_passthrough": 0.02,
            "cyclone_indoor_degradation": 0.14,  # Severe-weather power/backhaul sensitivity
            "noise_sd": 0.018,
        },
    }


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _run_launch_gated_multi_product(
    time_grid: list[float], mp_cfg: dict[str, Any], *, innovate_evaluator: Evaluator | None = None
) -> dict[str, Any]:
    """Run ``multi_product`` with D2D adoption and competition gated on launch date."""
    n_products = mp_cfg["n_products"]
    require(n_products == 3, "UOMO launch-gated multi_product requires n_products == 3")
    initial_time = _finite_float(mp_cfg.get("initial_time", 0.0), "initial_time")
    d2d_launch_time = _finite_float(
        mp_cfg.get("d2d_launch_time", UOMO_D2D_LAUNCH_YEAR), "d2d_launch_time"
    )
    d2d_launch_initial_value = _finite_float(
        mp_cfg.get("d2d_launch_initial_value", 0.0), "d2d_launch_initial_value"
    )
    require(d2d_launch_time >= initial_time, "d2d_launch_time must be >= initial_time")
    require(
        d2d_launch_initial_value >= 0.0,
        "d2d_launch_initial_value must be nonnegative",
    )

    init = mp_cfg["initial_values"]
    require(
        isinstance(init, list) and len(init) == 3,
        "initial_values must have length 3 for launch-gated multi_product",
    )
    params = mp_cfg["parameters"]

    if d2d_launch_time <= initial_time:
        res = predict_multi_product(
            time_grid,
            params,
            n_products=3,
            initial_values=init,
            initial_time=initial_time,
            innovate_evaluator=innovate_evaluator,
        )
        phase_req = {
            "phase": "post_uomo_launch",
            "model": "multi_product",
            "parameters": res["parameters"],
            "model_options": {
                "n_products": 3,
                "initial_time": res["initial_time"],
                "initial_values": res["initial_values"],
            },
            "time": time_grid,
        }
        return {
            **res,
            "d2d_launch_time": d2d_launch_time,
            "phases": [phase_req],
        }

    require(
        _finite_float(init[2], "initial_values[2]") == 0.0,
        "pre-launch D2D initial_values[2] must be 0.0 when d2d_launch_time > initial_time",
    )
    pre_times = [t for t in time_grid if t < d2d_launch_time]
    post_times = [t for t in time_grid if t >= d2d_launch_time]

    pre_param_keys = ("p1", "p2", "q1", "q2", "m1", "m2", "alpha_1_2", "alpha_2_1")
    pre_params = {k: params[k] for k in pre_param_keys}
    pre_grid = [*pre_times, d2d_launch_time]
    pre_res = predict_multi_product(
        pre_grid,
        pre_params,
        n_products=2,
        initial_values=init[:2],
        initial_time=initial_time,
        innovate_evaluator=innovate_evaluator,
    )
    phase_1_req = {
        "phase": "pre_uomo_launch",
        "model": "multi_product",
        "parameters": pre_res["parameters"],
        "model_options": {
            "n_products": 2,
            "initial_time": pre_res["initial_time"],
            "initial_values": pre_res["initial_values"],
        },
        "time": pre_grid,
    }
    rows: list[list[float]] = [
        [r[0], r[1], 0.0] for r in pre_res["rows"][: len(pre_times)]
    ]
    rates: list[list[float]] = [
        [d[0], d[1], 0.0] for d in pre_res["rates"][: len(pre_times)]
    ]
    phases: list[dict[str, Any]] = [phase_1_req]

    y1_launch, y2_launch = pre_res["rows"][-1]
    if post_times:
        post_init = [y1_launch, y2_launch, d2d_launch_initial_value]
        post_res = predict_multi_product(
            post_times,
            params,
            n_products=3,
            initial_values=post_init,
            initial_time=d2d_launch_time,
            innovate_evaluator=innovate_evaluator,
        )
        phases.append(
            {
                "phase": "post_uomo_launch",
                "model": "multi_product",
                "parameters": post_res["parameters"],
                "model_options": {
                    "n_products": 3,
                    "initial_time": post_res["initial_time"],
                    "initial_values": post_res["initial_values"],
                },
                "time": post_times,
            }
        )
        rows.extend(post_res["rows"])
        rates.extend(post_res["rates"])

    return {
        "model_key": "multi_product",
        "model_name": "MultiProductDiffusionModel",
        "n_products": 3,
        "initial_time": initial_time,
        "initial_values": [float(v) for v in init],
        "d2d_launch_time": d2d_launch_time,
        "parameters": {k: float(params[k]) for k in sorted(params)},
        "time": time_grid,
        "columns": ["prediction_1", "prediction_2", "prediction_3"],
        "rate_columns": ["rate_1", "rate_2", "rate_3"],
        "rows": rows,
        "rates": rates,
        "rate_semantics": "signed_derivative_not_gross_incidence",
        "phases": phases,
    }


def run_uomo_paradox_scenario(
    config: dict[str, Any],
    *,
    seed: int = DEFAULT_SEED,
    confidence: float = 0.8,
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Run one deterministic UOMO Paradox scenario with split-conformal intervals."""
    require(isinstance(config, dict), "scenario config must be a dict")
    scenario_id = str(config.get("scenario_id") or "")
    require(bool(scenario_id), "scenario_id is required")
    time_grid = _validate_time_grid(config["time"])

    nb_cfg = config["norton_bass"]
    nb = predict_norton_bass(
        time_grid,
        nb_cfg["parameters"],
        n_generations=nb_cfg["n_generations"],
        launch_times=nb_cfg["launch_times"],
        variant=nb_cfg.get("variant", "successive_generations"),
        innovate_evaluator=innovate_evaluator,
    )
    require(
        nb["n_generations"] == 4, "UOMO scenario requires 4 connectivity generations"
    )

    mp_cfg = config["multi_product"]
    mp = _run_launch_gated_multi_product(time_grid, mp_cfg, innovate_evaluator=innovate_evaluator)

    cg_cfg = config["complementary_goods"]
    cg = predict_complementary_goods(
        time_grid,
        cg_cfg["parameters"],
        initial_values=cg_cfg["initial_values"],
        initial_time=cg_cfg.get("initial_time", 0.0),
        innovate_evaluator=innovate_evaluator,
    )

    outdoor_lift_w = _finite_float(
        config.get("uomo_outdoor_lift_weight", 0.88), "uomo_outdoor_lift_weight"
    )
    indoor_pass_w = _finite_float(
        config.get("uomo_indoor_passthrough", 0.04), "uomo_indoor_passthrough"
    )
    cyclone_deg = _finite_float(
        config.get("cyclone_indoor_degradation", 0.0), "cyclone_indoor_degradation"
    )
    noise_sd = _finite_float(config.get("noise_sd", 0.014), "noise_sd")
    require(0.0 <= cyclone_deg < 1.0, "cyclone_indoor_degradation must lie in [0, 1)")
    require(noise_sd >= 0.0, "noise_sd must be nonnegative")

    # Deterministic synthetic calibration observations for split-conformal bands.
    # TRACK-13 holdout discipline: pre-UOMO blocks (t < UOMO_D2D_LAUNCH_YEAR) form
    # calibration (holdout=0.0); post-UOMO evaluation blocks (t >= UOMO_D2D_LAUNCH_YEAR)
    # are strictly excluded from quantile calibration (holdout=1.0).
    rng = random.Random(f"{seed}:{scenario_id}")
    emergency_series: list[float] = []
    telehealth_pred: list[float] = []
    telehealth_obs_synth: list[float] = []
    holdout_mask: list[float] = []
    block_ids: list[str] = []

    for idx, t in enumerate(time_grid):
        g1, g2, g3, g4 = nb["rows"][idx]
        indoor_cap = _clamp01(cg["rows"][idx][0])
        afford_ability = _clamp01(cg["rows"][idx][1])
        # Outdoor emergency calling benefits from active terrestrial (4G/5G +
        # shutdown-adjusted legacy 3G) AND strongly from post-Dec 2027 UOMO D2D.
        active_g1 = g1 * _active_legacy_3g_factor(t)
        terrestrial_outdoor = _clamp01(0.55 + 0.35 * (active_g1 + g2))
        uomo_post = 1.0 if t >= UOMO_D2D_LAUNCH_YEAR else 0.0
        d2d_boost = (
            uomo_post
            * outdoor_lift_w
            * (1.0 - terrestrial_outdoor)
            * (0.55 + 0.45 * min(1.0, g4 / 0.25))
        )
        emergency_share = _clamp01(terrestrial_outdoor + d2d_boost)

        # Indoor video telehealth requires simultaneous indoor-capable broadband
        # AND affordability + digital ability, degraded under cyclone stress;
        # outdoor-only D2D adds negligible indoor video passthrough.
        base_telehealth = (
            (indoor_cap * afford_ability) * (1.0 - cyclone_deg)
            + 0.08 * min(1.0, g3)
            + uomo_post * indoor_pass_w * min(1.0, g4)
        )
        telehealth_share = _clamp01(base_telehealth)

        emergency_series.append(round(emergency_share, 6))
        telehealth_pred.append(round(telehealth_share, 6))
        telehealth_obs_synth.append(
            round(_clamp01(telehealth_share + rng.gauss(0.0, noise_sd)), 6)
        )
        is_eval = 1.0 if t >= UOMO_D2D_LAUNCH_YEAR else 0.0
        holdout_mask.append(is_eval)
        block_ids.append("eval_post_uomo" if is_eval else "cal_pre_uomo")

    conformal = calibrate_split_conformal(
        time=time_grid,
        observed=telehealth_obs_synth,
        predicted=telehealth_pred,
        holdout=holdout_mask,
        confidence=confidence,
        assumptions=[
            "synthetic_benchmark_not_empirical_au_data",
            "TRACK-13 disjoint temporal/block holdout (pre-Dec 2027 calibration vs post-Dec 2027 evaluation)",
        ],
        block_ids=block_ids,
        innovate_evaluator=innovate_evaluator,
    )

    trajectory_rows: list[dict[str, Any]] = []
    for idx, t in enumerate(time_grid):
        g1, g2, g3, g4 = nb["rows"][idx]
        r1, r2, r3, r4 = nb["rates"][idx]
        mp1, mp2, mp3 = mp["rows"][idx]
        indoor_cap = _clamp01(cg["rows"][idx][0])
        afford_ability = _clamp01(cg["rows"][idx][1])
        emerg = emergency_series[idx]
        tele = telehealth_pred[idx]
        lo = round(_clamp01(conformal["lower"][idx]), 6)
        hi = round(_clamp01(conformal["upper"][idx]), 6)
        trajectory_rows.append(
            {
                "scenario_id": scenario_id,
                "country_code": COUNTRY_CODE,
                "epistemic_class": "modelled_scenario",
                "time_year": t,
                "calendar_quarter": _format_quarter(t),
                "gen1_3g_legacy": round(g1, 6),
                "gen2_4g_5g_terrestrial": round(g2, 6),
                "gen3_nbn_fw_leo_broadband": round(g3, 6),
                "gen4_uomo_d2d_outdoor": round(g4, 6),
                "rate_gen1_3g_legacy": round(r1, 6),
                "rate_gen2_4g_5g_terrestrial": round(r2, 6),
                "rate_gen3_nbn_fw_leo_broadband": round(r3, 6),
                "rate_gen4_uomo_d2d_outdoor": round(r4, 6),
                "mp_terrestrial_4g_5g": round(mp1, 6),
                "mp_nbn_fw_leo_broadband": round(mp2, 6),
                "mp_uomo_d2d_outdoor": round(mp3, 6),
                "indoor_capable_share": round(indoor_cap, 6),
                "affordability_ability_share": round(afford_ability, 6),
                "emergency_outdoor_calling_share": emerg,
                "indoor_video_telehealth_share": tele,
                "uomo_paradox_gap": round(emerg - tele, 6),
                "telehealth_interval_confidence": round(
                    conformal["metadata"]["confidence"], 6
                ),
                "telehealth_lower": lo,
                "telehealth_upper": hi,
                "holdout_partition": "evaluation"
                if holdout_mask[idx]
                else "calibration",
            }
        )

    pre_idx = max(i for i, t in enumerate(time_grid) if t < UOMO_D2D_LAUNCH_YEAR)
    end_idx = len(time_grid) - 1
    pre_row = trajectory_rows[pre_idx]
    end_row = trajectory_rows[end_idx]

    return {
        **({"innovate_execution": {"mode": "explicit_innovate_evaluator",
                                    "formal_empirical_calibration": False}}
           if innovate_evaluator is not None else {}),
        "scenario_id": scenario_id,
        "label": str(config.get("label") or scenario_id),
        "seed": seed,
        "norton_bass": nb,
        "multi_product": mp,
        "complementary_goods": cg,
        "split_conformal": conformal,
        "uomo_paradox_summary": {
            "pre_uomo_quarter": pre_row["calendar_quarter"],
            "horizon_quarter": end_row["calendar_quarter"],
            "pre_uomo_emergency_outdoor_share": pre_row[
                "emergency_outdoor_calling_share"
            ],
            "horizon_emergency_outdoor_share": end_row[
                "emergency_outdoor_calling_share"
            ],
            "emergency_outdoor_gain": round(
                end_row["emergency_outdoor_calling_share"]
                - pre_row["emergency_outdoor_calling_share"],
                6,
            ),
            "pre_uomo_indoor_telehealth_share": pre_row[
                "indoor_video_telehealth_share"
            ],
            "horizon_indoor_telehealth_share": end_row["indoor_video_telehealth_share"],
            "indoor_telehealth_gain": round(
                end_row["indoor_video_telehealth_share"]
                - pre_row["indoor_video_telehealth_share"],
                6,
            ),
            "pre_uomo_paradox_gap": pre_row["uomo_paradox_gap"],
            "horizon_uomo_paradox_gap": end_row["uomo_paradox_gap"],
            "split_conformal_confidence": round(conformal["metadata"]["confidence"], 6),
            "split_conformal_half_width": round(
                conformal["metadata"]["interval_half_width"], 6
            ),
            "split_conformal_holdout_coverage": round(
                conformal["diagnostics"]["holdout_coverage"], 6
            ),
        },
        "trajectory_rows": trajectory_rows,
        "innovate_requests": {
            "norton_bass": {
                "model": "norton_bass",
                "parameters": nb["parameters"],
                "model_options": {
                    "n_generations": nb["n_generations"],
                    "variant": nb["variant"],
                    "launch_times": nb["launch_times"],
                },
                "time": time_grid,
            },
            "multi_product": {
                "model": "multi_product",
                "launch_gated": True,
                "d2d_launch_time": mp["d2d_launch_time"],
                "phases": mp["phases"],
            },
            "complementary_goods": {
                "model": "complementary_goods",
                "parameters": cg["parameters"],
                "model_options": {
                    "initial_time": cg["initial_time"],
                    "initial_values": cg["initial_values"],
                },
                "time": time_grid,
            },
            "calibrate_prediction_intervals": {
                "operation": "calibrate_prediction_intervals",
                "payload": {
                    "time": time_grid,
                    "observed": telehealth_obs_synth,
                    "predicted": telehealth_pred,
                    "holdout": holdout_mask,
                    "confidence": confidence,
                    "method": "split_conformal",
                    "assumptions": conformal["metadata"]["assumptions"],
                    **({"temporal_block_holdout": True} if innovate_evaluator is not None else {}),
                },
            },
        },
    }


def evaluate_strata_governance(
    strata: list[dict[str, Any]] | None = None,
    *,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Enforce Australia-only and structural CARE governance holds on strata."""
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
            f"TRACK-19-PR-1 strata must carry epistemic_class='modelled_scenario'; got {eclass!r}",
        )
        if geo in CARE_GEOGRAPHY_TYPES:
            care_count += 1

    receipt_valid = validate_care_receipt(care_governance_receipt)
    hold_active = care_count > 0 and not receipt_valid
    return {
        "strata_count": len(records),
        "care_strata_count": care_count,
        "care_governance_receipt_supplied": receipt_valid,
        "public_promotion_hold": hold_active,
        "emails_sent": 0,
    }


def run_uomo_paradox_pipeline(
    *,
    seed: int = DEFAULT_SEED,
    confidence: float = 0.8,
    country_code: str = COUNTRY_CODE,
    epistemic_class: str = "modelled_scenario",
    strata: list[dict[str, Any]] | None = None,
    care_governance_receipt: dict[str, Any] | None = None,
    innovate_evaluator: Evaluator | None = None,
) -> dict[str, Any]:
    """Execute all three canonical Australian UOMO Paradox scenarios deterministically."""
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
    configs = default_uomo_scenario_configs()
    scenarios: dict[str, dict[str, Any]] = {}
    all_rows: list[dict[str, Any]] = []
    for key in sorted(configs):
        res = run_uomo_paradox_scenario(configs[key], seed=seed, confidence=confidence,
                                        innovate_evaluator=innovate_evaluator)
        scenarios[key] = res
        all_rows.extend(res["trajectory_rows"])

    base_gap = scenarios["baseline_uomo_outdoor_only"]["uomo_paradox_summary"][
        "horizon_uomo_paradox_gap"
    ]
    bundled_gap = scenarios["bundled_indoor_affordability_ability"][
        "uomo_paradox_summary"
    ]["horizon_uomo_paradox_gap"]
    stress_gap = scenarios["cyclone_resilience_stress"]["uomo_paradox_summary"][
        "horizon_uomo_paradox_gap"
    ]

    comparison = {
        "baseline_horizon_gap": base_gap,
        "bundled_horizon_gap": bundled_gap,
        "cyclone_stress_horizon_gap": stress_gap,
        "bundled_gap_reduction_vs_baseline": round(base_gap - bundled_gap, 6),
        "cyclone_stress_gap_widening_vs_baseline": round(stress_gap - base_gap, 6),
        "paradox_demonstrated": bool(
            base_gap > 0.15 and bundled_gap < base_gap and stress_gap > base_gap
        ),
    }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "offline": True,
        "synthetic_demonstration": True,
        "data_origin": "synthetic_benchmark_not_empirical_au_data",
        "seed": seed,
        "confidence": confidence,
        "provider_pins": {
            "innovate_revision": INNOVATE_PINNED_REVISION,
            "innovate_contract_version": INNOVATE_CONTRACT_VERSION,
        },
        "timeline_anchors": {
            "origin_year": TIMELINE_ORIGIN_YEAR,
            "tpg_3g_closure_year": TPG_3G_CLOSURE_YEAR,
            "telstra_optus_3g_shutdown_year": TELSTRA_OPTUS_3G_SHUTDOWN_YEAR,
            "uomo_d2d_launch_year": UOMO_D2D_LAUNCH_YEAR,
        },
        "arrow_schema": list(ARROW_TRAJECTORY_SCHEMA),
        "trajectory_row_count": len(all_rows),
        "governance": governance,
        "scenario_comparison": comparison,
        "scenario_summaries": {
            k: scenarios[k]["uomo_paradox_summary"] for k in sorted(scenarios)
        },
        "scenarios": scenarios,
        "trajectory_rows": all_rows,
        **_base_holds(),
    }
    manifest_bytes = json.dumps(
        {
            "seed": seed,
            "confidence": confidence,
            "scenario_summaries": payload["scenario_summaries"],
            "trajectory_rows": all_rows,
        },
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")
    payload["deterministic_replay_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    return payload


def to_polars_dataframe(bundle: dict[str, Any]) -> Any:
    """Materialize trajectory rows as a Polars DataFrame (requires ``polars``)."""
    try:
        import polars as pl
    except ImportError as exc:
        raise RuntimeError(
            "Polars DataFrame materialization requires 'polars' to be installed."
        ) from exc

    type_map = {
        "utf8": pl.Utf8,
        "float64": pl.Float64,
        "int64": pl.Int64,
        "bool": pl.Boolean,
    }
    schema = {
        col["name"]: type_map[col["arrow_type"]] for col in bundle["arrow_schema"]
    }
    return pl.DataFrame(bundle["trajectory_rows"], schema=schema)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--innovate-requests", type=Path, default=None)
    parser.add_argument("--innovate-root", type=Path, help="Use a trusted pinned checkout with its own locked environment")
    parser.add_argument("--arrow-ipc", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--confidence", type=float, default=0.8)
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        req_path = (
            _no_symlink_destination(args.innovate_requests)
            if args.innovate_requests is not None
            else None
        )
        ipc_path = (
            _no_symlink_destination(args.arrow_ipc)
            if args.arrow_ipc is not None
            else None
        )
        destinations = [
            p.resolve() for p in (out_path, req_path, ipc_path) if p is not None
        ]
        require(
            len(set(destinations)) == len(destinations),
            "output paths must be distinct resolved destinations",
        )

        bundle = run_uomo_paradox_pipeline(
            seed=args.seed, confidence=args.confidence,
            innovate_evaluator=innovate_provider(args.innovate_root) if args.innovate_root else None,
        )
        out_bytes = (
            json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)

        if req_path is not None:
            requests_payload = {
                "schema_version": SCHEMA_VERSION,
                "slice_id": SLICE_ID,
                "provider_pins": bundle["provider_pins"],
                "seed": args.seed,
                "confidence": args.confidence,
                "scenarios": {
                    k: bundle["scenarios"][k]["innovate_requests"]
                    for k in sorted(bundle["scenarios"])
                },
            }
            req_bytes = (
                json.dumps(requests_payload, indent=2, sort_keys=True, allow_nan=False)
                + "\n"
            ).encode("utf-8")
            req_path.parent.mkdir(parents=True, exist_ok=True)
            req_path.write_bytes(req_bytes)

        if ipc_path is not None:
            frame = to_polars_dataframe(bundle)
            ipc_path.parent.mkdir(parents=True, exist_ok=True)
            frame.write_ipc(ipc_path)

        print(
            json.dumps(
                {
                    "status": "ok",
                    "slice_id": SLICE_ID,
                    "epistemic_class": bundle["epistemic_class"],
                    "trajectory_row_count": bundle["trajectory_row_count"],
                    "paradox_demonstrated": bundle["scenario_comparison"][
                        "paradox_demonstrated"
                    ],
                    "deterministic_replay_sha256": bundle[
                        "deterministic_replay_sha256"
                    ],
                    "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
                }
            )
        )
    except (ValueError, RuntimeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
