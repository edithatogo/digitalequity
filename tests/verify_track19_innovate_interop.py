# SPDX-License-Identifier: Apache-2.0
"""Explicit dependency-backed innovate + Polars interoperability driver (TRACK-19-PR-1).

This separate reference driver requires ``polars`` and
the pinned sibling ``edithatogo/innovate`` package. Missing dependencies fail
explicitly with a non-zero exit code (per AGENTS.md: missing tools, failed
checks, and absent evidence must remain failures).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import uomo_paradox_diffusion as uomo


CONTROL_REVISION = "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"
CONTROL_SHA256 = "53a484307913130e7c36ed1dcdac4dec9e9ad8599ffd10fd7bce6346a0742244"


def reference_bundle():
    """Only the independent Python 3.15.1 control from the frozen source is admissible."""
    path = os.environ.get("DHE_INNOVATE_REFERENCE", "")
    if not Path(path).is_absolute() or not Path(path).is_file():
        raise RuntimeError("a frozen control is required for the Innovate comparison")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONTROL_SHA256:
        raise RuntimeError("unexpected Innovate control digest")
    return json.loads(raw)


def verify_innovate_interoperability(
    *, seed: int = uomo.DEFAULT_SEED, confidence: float = 0.8
) -> dict[str, Any]:
    """Replay exported TRACK-19-PR-1 requests directly in innovate + Polars."""
    try:
        import innovate
        import polars as pl
    except ImportError as exc:
        raise RuntimeError(
            "innovate interoperability check requires both 'polars' and "
            f"'innovate' (pinned edithatogo/innovate {uomo.INNOVATE_PINNED_REVISION}): {exc}"
        ) from exc

    bundle = reference_bundle()
    if seed != bundle["seed"] or confidence != bundle["confidence"]:
        raise ValueError("the Innovate control has a fixed seed and confidence")
    base = bundle["scenarios"]["baseline_uomo_outdoor_only"]
    reqs = base["innovate_requests"]

    # 1. Norton-Bass exact numerical parity.
    nb_req = reqs["norton_bass"]
    nb_frame = pl.DataFrame({"time": nb_req["time"]})
    nb_pred = innovate.predict(
        "norton_bass",
        nb_frame,
        nb_req["parameters"],
        model_options=nb_req["model_options"],
    )
    nb_max_err = 0.0
    for idx, expected_row in enumerate(base["norton_bass"]["rows"]):
        for g in range(4):
            err = abs(float(nb_pred[f"prediction_{g + 1}"][idx]) - expected_row[g])
            nb_max_err = max(nb_max_err, err)
    if nb_max_err > 1e-9:
        raise AssertionError(f"norton_bass parity mismatch: {nb_max_err} > 1e-9")

    # 2. Complementary goods ODE parity.
    cg_req = reqs["complementary_goods"]
    cg_pred = innovate.predict(
        "complementary_goods",
        pl.DataFrame({"time": cg_req["time"]}),
        cg_req["parameters"],
        model_options=cg_req["model_options"],
    )
    cg_max_err = 0.0
    for idx, expected_row in enumerate(base["complementary_goods"]["rows"]):
        for col in range(2):
            err = abs(float(cg_pred[f"prediction_{col + 1}"][idx]) - expected_row[col])
            cg_max_err = max(cg_max_err, err)
    if cg_max_err > 1e-5:
        raise AssertionError(
            f"complementary_goods parity mismatch: {cg_max_err} > 1e-5"
        )

    # 3. Launch-gated multi-product competitive ODE parity (2-phase handoff at launch).
    mp_req = reqs["multi_product"]
    phases = mp_req["phases"]
    mp_max_err = 0.0
    combined_rows: list[list[float]] = []
    handoff_state: list[float] | None = None
    for phase in phases:
        mp_pred = innovate.predict(
            phase["model"],
            pl.DataFrame({"time": phase["time"]}),
            phase["parameters"],
            model_options=phase["model_options"],
        )
        if phase["phase"] == "pre_uomo_launch":
            for idx in range(len(phase["time"]) - 1):
                combined_rows.append(
                    [
                        float(mp_pred["prediction_1"][idx]),
                        float(mp_pred["prediction_2"][idx]),
                        0.0,
                    ]
                )
            handoff_state = [
                float(mp_pred["prediction_1"][-1]),
                float(mp_pred["prediction_2"][-1]),
            ]
        else:
            if handoff_state is not None:
                init_vals = phase["model_options"]["initial_values"]
                for col in range(2):
                    err = abs(handoff_state[col] - float(init_vals[col]))
                    mp_max_err = max(mp_max_err, err)
            for idx in range(len(phase["time"])):
                combined_rows.append(
                    [
                        float(mp_pred["prediction_1"][idx]),
                        float(mp_pred["prediction_2"][idx]),
                        float(mp_pred["prediction_3"][idx]),
                    ]
                )
    for idx, expected_row in enumerate(base["multi_product"]["rows"]):
        for col in range(3):
            err = abs(combined_rows[idx][col] - expected_row[col])
            mp_max_err = max(mp_max_err, err)
    if mp_max_err > 1e-5:
        raise AssertionError(f"multi_product parity mismatch: {mp_max_err} > 1e-5")

    # 4. Split-conformal interval calibration parity (including temporal_block_holdout guard).
    cal_req = reqs["calibrate_prediction_intervals"]
    cal_res = innovate.execute(cal_req["operation"], **cal_req["payload"])
    if cal_res.get("error") is not None:
        raise AssertionError(f"split_conformal returned error: {cal_res['error']}")
    cal_meta = cal_res["result"]["metadata"]
    cal_width_err = abs(
        float(cal_meta["interval_half_width"])
        - float(base["split_conformal"]["metadata"]["interval_half_width"])
    )
    if cal_width_err > 1e-12:
        raise AssertionError(
            f"split_conformal half-width mismatch: {cal_width_err} > 1e-12"
        )
    tbh_payload = dict(cal_req["payload"], temporal_block_holdout=True)
    tbh_res = innovate.execute(cal_req["operation"], **tbh_payload)
    if tbh_res.get("error") is not None:
        raise AssertionError(
            f"split_conformal temporal_block_holdout returned error: {tbh_res['error']}"
        )
    tbh_meta = tbh_res["result"]["metadata"]
    if tbh_meta.get("temporal_block_holdout") is not True:
        raise AssertionError("split_conformal missing temporal_block_holdout=True")
    if float(tbh_meta["calibration_end_time"]) >= float(tbh_meta["holdout_start_time"]):
        raise AssertionError("split_conformal temporal holdout ordering violated")

    # 5. Polars DataFrame + Arrow IPC roundtrip.
    df = uomo.to_polars_dataframe(bundle)
    with tempfile.TemporaryDirectory() as tmp:
        ipc_path = Path(tmp) / "uomo_paradox.ipc"
        df.write_ipc(ipc_path)
        reloaded = pl.read_ipc(ipc_path)
        if reloaded.height != bundle["trajectory_row_count"]:
            raise AssertionError(
                f"Arrow IPC row count mismatch: {reloaded.height} != {bundle['trajectory_row_count']}"
            )
        for col in (
            "telehealth_interval_confidence",
            "telehealth_lower",
            "telehealth_upper",
        ):
            if col not in reloaded.columns:
                raise AssertionError(f"Arrow IPC missing required column: {col}")
        conf_vals = reloaded["telehealth_interval_confidence"].to_list()
        if any(abs(float(v) - confidence) > 1e-6 for v in conf_vals):
            raise AssertionError(
                f"Arrow IPC telehealth_interval_confidence mismatch for {confidence}"
            )

    return {
        "status": "passed",
        "innovate_pinned_revision": uomo.INNOVATE_PINNED_REVISION,
        "norton_bass_max_abs_error": nb_max_err,
        "complementary_goods_max_abs_error": cg_max_err,
        "multi_product_max_abs_error": mp_max_err,
        "split_conformal_width_error": cal_width_err,
        "temporal_block_holdout_verified": True,
        "calibration_end_time": float(tbh_meta["calibration_end_time"]),
        "holdout_start_time": float(tbh_meta["holdout_start_time"]),
        "arrow_ipc_rows_verified": bundle["trajectory_row_count"],
    }


def main() -> int:
    try:
        receipt = verify_innovate_interoperability()
    except (RuntimeError, AssertionError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
