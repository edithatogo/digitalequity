# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-19-PR-1 innovate UOMO Paradox diffusion."""

from __future__ import annotations

import json
import math
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import uomo_paradox_diffusion as uomo


class Track19UomoParadoxTests(unittest.TestCase):
    def test_provider_path_never_falls_back_or_admits_invalid_rows(self) -> None:
        config = uomo.default_uomo_scenario_configs()["baseline_uomo_outdoor_only"]["norton_bass"]
        args = ([0.0, 1.0], config["parameters"])
        options = {"launch_times": config["launch_times"], "n_generations": 4}
        sample = {"time": [0.0, 1.0], "rows": [[0.0]*4, [0.3, 0.0, 0.0, 0.0]],
                  "rates": [[0.0]*4, [-0.1, 0.0, 0.0, 0.0]]}
        with mock.patch.object(uomo, "_bass_fraction", side_effect=AssertionError("fallback")):
            got = uomo.predict_norton_bass(*args, **options, innovate_evaluator=lambda _: sample)
            self.assertEqual(got["rates"][1][0], -0.1)
            for wrong in (None, {}, dict(sample, time=[0.0, True]), dict(sample, rates=[]),
                          dict(sample, rows=[[0.0]*3]*2), dict(sample, rows=[[0.0]*4, [1]*4]),
                          dict(sample, rows=[[-1.0]*4]*2), dict(sample, rates=[[None]*4]*2),
                          dict(sample, rows=[[float("nan")]*4]*2), dict(sample, icer=0)):
                with self.assertRaises(ValueError):
                    uomo.predict_norton_bass(*args, **options, innovate_evaluator=lambda _: wrong)
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            uomo.innovate_provider(Path(directory))

    def test_native_norton_bass_enforces_launch_support(self) -> None:
        config = uomo.default_uomo_scenario_configs()["baseline_uomo_outdoor_only"]["norton_bass"]
        times = [0.0, 1.0, 2.0]
        def predict(reply):
            return uomo.predict_norton_bass(times, config["parameters"], n_generations=4,
                launch_times=config["launch_times"], innovate_evaluator=lambda _: reply)
        sample = {"time": times, "rows": [[0.0]*4, [1.0, 0, 0, 0], [0.9, 0.1, 0, 0]],
                  "rates": [[0.1, 0, 0, 0], [0.2, 0.1, 0, 0], [-0.1, 0.1, 0, 0]]}
        self.assertEqual(predict(sample)["rates"], sample["rates"])
        for field, i, j in (("rows", 0, 0), ("rows", 1, 1), ("rates", 0, 1),
                            ("rates", 2, 2)):
            wrong = json.loads(json.dumps(sample))
            wrong[field][i][j] = 0.1
            with self.subTest(field=field, i=i, j=j), self.assertRaises(ValueError):
                predict(wrong)

    def test_native_conformal_rejects_boundary_and_coverage_changes(self) -> None:
        for width in (0.0, 0.5):
            kwargs = dict(time=[0, 1, 2], predicted=[1, 1, 1],
                          observed=[1, 1 + width, 1 + width], holdout=[0, 0, 1], confidence=0.5)
            reply = uomo.calibrate_split_conformal(**kwargs)
            reply["metadata"].update(temporal_block_holdout=True, calibration_end_time=1,
                                     holdout_start_time=2)
            def check(change):
                return uomo.calibrate_split_conformal(**kwargs, innovate_evaluator=lambda _: {**reply, **change})
            self.assertEqual(check({})["diagnostics"]["holdout_coverage"], 1.0)
            cases = [{"metadata": {**reply["metadata"], "calibration_end_time": True}},
                     {"upper": [1 + width, 1 + width, 1 + width - 1e-13]}]
            if width == 0.0:
                cases.extend([{"lower": [1 + 1e-13]*3, "upper": [1 - 1e-13]*3},
                              {"lower": [1 - 1e-13]*3, "upper": [1 + 1e-13]*3},
                              {"metadata": {**reply["metadata"], "interval_half_width": 1e-15}}])
            for change in cases:
                with self.subTest(width=width, change=change), self.assertRaises(ValueError):
                    check(change)

    def test_native_conformal_requires_exact_temporal_block_and_width(self) -> None:
        kwargs = dict(time=[0, 1, 2, 3], observed=[1, 1.5, 2, 9],
                      predicted=[1, 1, 1, 1], holdout=[0, 0, 0, 1], confidence=0.5)
        reply = uomo.calibrate_split_conformal(**kwargs)
        reply["metadata"].update(temporal_block_holdout=True, calibration_end_time=2, holdout_start_time=3)
        result = uomo.calibrate_split_conformal(**kwargs, innovate_evaluator=lambda _: reply)
        self.assertEqual(result["metadata"]["interval_half_width"], 0.5)
        for changed in ({"temporal_block_holdout": 1}, {"confidence": 0.8},
                        {"calibration_end_time": 3}, {"holdout_start_time": 2},
                        {"interval_half_width": 0}, {"interval_half_width": float("inf")}):
            invalid = dict(reply, metadata={**reply["metadata"], **changed})
            with self.assertRaises(ValueError):
                uomo.calibrate_split_conformal(**kwargs, innovate_evaluator=lambda _: invalid)
        for changed in ({"lower": [0]*4}, {"upper": [1]*4}, {"mean": [True]*4}, {"time": [1,2,3,4]}):
            with self.assertRaises(ValueError):
                uomo.calibrate_split_conformal(**kwargs, innovate_evaluator=lambda _: {**reply, **changed})
        with self.assertRaisesRegex(ValueError, "overlapping temporal holdout"):
            uomo.calibrate_split_conformal(**dict(kwargs, holdout=[0, 1, 0, 1]),
                                          innovate_evaluator=lambda _: reply)

    def test_norton_bass_exact_oracle_and_signed_derivatives(self) -> None:
        # Exact 2-generation oracle from edithatogo/innovate tests/native/test_multi_generation.py.
        params = {
            "p1": 0.03,
            "q1": 0.2,
            "m1": 1000.0,
            "p2": 0.02,
            "q2": 0.3,
            "m2": 1500.0,
        }
        times = [0.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0]
        res = uomo.predict_norton_bass(
            times,
            params,
            n_generations=2,
            launch_times=[0.0, 4.0],
            variant="successive_generations",
        )

        def oracle(t: float) -> tuple[float, float]:
            def frac(dt: float, p: float, q: float) -> float:
                if dt <= 0.0:
                    return 0.0
                return (1.0 - math.exp(-(p + q) * dt)) / (
                    1.0 + (q / p) * math.exp(-(p + q) * dt)
                )

            f1 = frac(t, 0.03, 0.2)
            f2 = frac(t - 4.0, 0.02, 0.3)
            return 1000.0 * f1 * (1.0 - f2), (1500.0 + 1000.0 * f1) * f2

        for idx, t in enumerate(times):
            exp1, exp2 = oracle(t)
            self.assertAlmostEqual(res["rows"][idx][0], exp1, places=9)
            self.assertAlmostEqual(res["rows"][idx][1], exp2, places=9)

        # Signed derivatives match central finite differences and turn negative
        # for generation 1 during cannibalization (never labelled gross incidence).
        self.assertEqual(res["rate_semantics"], "signed_derivative_not_gross_incidence")
        eps = 1e-5
        for idx, t in enumerate(times):
            if t in (7.0, 15.0, 20.0):
                for gen in (0, 1):
                    fd = (oracle(t + eps)[gen] - oracle(t - eps)[gen]) / (2.0 * eps)
                    self.assertAlmostEqual(res["rates"][idx][gen], fd, places=6)
        self.assertLess(res["rates"][-1][0], 0.0)

        # Invalid Norton-Bass inputs are refused.
        with self.assertRaisesRegex(ValueError, "non-decreasing"):
            uomo.predict_norton_bass(
                [0.0, 1.0], params, n_generations=2, launch_times=[4.0, 2.0]
            )
        with self.assertRaisesRegex(ValueError, "must be positive"):
            uomo.predict_norton_bass(
                [0.0, 1.0],
                {**params, "m1": 0.0},
                n_generations=2,
                launch_times=[0.0, 4.0],
            )

    def test_complementary_goods_and_multi_product_odes(self) -> None:
        times = [0.0, 1.0, 2.0, 4.0, 8.0]
        cg_indep = uomo.predict_complementary_goods(
            times,
            {"k1": 0.15, "k2": 0.12, "c1": 0.0, "c2": 0.0},
            initial_values=[0.3, 0.25],
        )
        cg_coupled = uomo.predict_complementary_goods(
            times,
            {"k1": 0.15, "k2": 0.12, "c1": 0.08, "c2": 0.09},
            initial_values=[0.3, 0.25],
        )
        # Positive complementarity lifts both series strictly above independent logistic growth.
        for idx in range(1, len(times)):
            self.assertGreater(cg_coupled["rows"][idx][0], cg_indep["rows"][idx][0])
            self.assertGreater(cg_coupled["rows"][idx][1], cg_indep["rows"][idx][1])

        # Independent logistic ODE matches exact closed-form logistic solution.
        for idx, t in enumerate(times):
            exact_y1 = 1.0 / (1.0 + ((1.0 - 0.3) / 0.3) * math.exp(-0.15 * t))
            self.assertAlmostEqual(cg_indep["rows"][idx][0], exact_y1, places=7)

        # Multi-product competitive diffusion preserves finite bounded outputs and positive rates early.
        mp = uomo.predict_multi_product(
            times,
            {
                "p1": 0.04,
                "p2": 0.03,
                "q1": 0.22,
                "q2": 0.18,
                "m1": 0.8,
                "m2": 0.6,
                "alpha_1_2": 0.15,
                "alpha_2_1": 0.12,
            },
            n_products=2,
            initial_values=[0.2, 0.1],
        )
        self.assertEqual(len(mp["rows"]), len(times))
        self.assertGreater(mp["rows"][-1][0], mp["rows"][0][0])
        self.assertGreater(mp["rows"][-1][1], mp["rows"][0][1])

    def test_split_conformal_exact_calibration_and_track13_holdout_invariance(
        self,
    ) -> None:
        times = [float(i) for i in range(10)]
        predicted = [0.5] * 10
        # 6 calibration rows (abs residuals: 0.01..0.06) + 4 evaluation rows.
        observed = [0.51, 0.48, 0.53, 0.46, 0.55, 0.44, 0.52, 0.49, 0.51, 0.50]
        holdout = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0]
        blocks = ["cal_A"] * 6 + ["eval_B"] * 4

        res = uomo.calibrate_split_conformal(
            time=times,
            observed=observed,
            predicted=predicted,
            holdout=holdout,
            confidence=0.8,
            block_ids=blocks,
        )
        # ceil((6 + 1) * 0.8) = ceil(5.6) = 6 -> 6th sorted cal residual = 0.06.
        self.assertEqual(res["metadata"]["method"], "split_conformal")
        self.assertEqual(res["metadata"]["conformal_rank"], 6)
        self.assertAlmostEqual(res["metadata"]["interval_half_width"], 0.06, places=9)
        self.assertAlmostEqual(res["diagnostics"]["holdout_coverage"], 1.0, places=9)

        # Perturbing evaluation rows wildly MUST NOT change interval half-width.
        perturbed = list(observed)
        perturbed[9] = 99.0
        res_pert = uomo.calibrate_split_conformal(
            time=times,
            observed=perturbed,
            predicted=predicted,
            holdout=holdout,
            confidence=0.8,
            block_ids=blocks,
        )
        self.assertAlmostEqual(
            res_pert["metadata"]["interval_half_width"], 0.06, places=9
        )
        self.assertAlmostEqual(
            res_pert["diagnostics"]["holdout_coverage"], 0.75, places=9
        )

        # Too few calibration rows for requested confidence fails explicitly.
        with self.assertRaisesRegex(ValueError, "too few calibration rows"):
            uomo.calibrate_split_conformal(
                time=times,
                observed=observed,
                predicted=predicted,
                holdout=holdout,
                confidence=0.95,
            )

        # Shared block between calibration and evaluation violates TRACK-13 holdout.
        bad_blocks = ["cal_A"] * 5 + ["shared"] + ["shared"] + ["eval_B"] * 3
        with self.assertRaisesRegex(ValueError, "TRACK-13 holdout violation"):
            uomo.calibrate_split_conformal(
                time=times,
                observed=observed,
                predicted=predicted,
                holdout=holdout,
                confidence=0.8,
                block_ids=bad_blocks,
            )

    def test_uomo_paradox_scenarios_deterministic_replay_and_guardrails(self) -> None:
        run1 = uomo.run_uomo_paradox_pipeline(seed=20261222, confidence=0.8)
        run2 = uomo.run_uomo_paradox_pipeline(seed=20261222, confidence=0.8)
        self.assertEqual(
            run1["deterministic_replay_sha256"], run2["deterministic_replay_sha256"]
        )
        self.assertEqual(run1["trajectory_rows"], run2["trajectory_rows"])

        # Epistemic & scope guardrails preserved.
        self.assertEqual(run1["country_code"], "AU")
        self.assertEqual(run1["epistemic_class"], "modelled_scenario")
        self.assertTrue(run1["synthetic_demonstration"])
        self.assertEqual(
            run1["data_origin"], "synthetic_benchmark_not_empirical_au_data"
        )
        self.assertEqual(run1["emails_sent"], 0)
        self.assertIsNone(run1["standalone_mchs_dependency"])
        self.assertFalse(run1["platinum_storage_tier_in_rust"])
        self.assertEqual(run1["track_11_causal_status"], "not_estimable")
        self.assertEqual(run1["track_11_economic_status"], "not_estimable")
        self.assertIsNone(run1["causal_effect"])
        self.assertIsNone(run1["qaly_gain"])
        self.assertIsNone(run1["icer"])

        # Core UOMO Paradox result verified across scenarios without saturation clipping.
        comp = run1["scenario_comparison"]
        self.assertTrue(comp["paradox_demonstrated"])
        self.assertGreater(comp["baseline_horizon_gap"], 0.15)
        self.assertGreaterEqual(comp["bundled_horizon_gap"], 0.0)
        self.assertLess(comp["bundled_horizon_gap"], comp["baseline_horizon_gap"])
        self.assertGreater(
            comp["cyclone_stress_horizon_gap"], comp["baseline_horizon_gap"]
        )
        for sc in run1["scenarios"].values():
            for row in sc["complementary_goods"]["rows"]:
                self.assertLess(row[0], 1.0)
                self.assertLess(row[1], 1.0)

        # Baseline outdoor emergency calling increases post-Dec 2027 UOMO launch.
        base_sum = run1["scenario_summaries"]["baseline_uomo_outdoor_only"]
        self.assertGreater(base_sum["emergency_outdoor_gain"], 0.05)

        # Arrow schema aligns 1-to-1 with trajectory row columns.
        expected_cols = [c["name"] for c in run1["arrow_schema"]]
        self.assertEqual(list(run1["trajectory_rows"][0].keys()), expected_cols)
        self.assertEqual(run1["trajectory_row_count"], 3 * 49)

        # Refusals: non-AU country code, causal_estimate, CARE ILOC hold.
        with self.assertRaisesRegex(ValueError, "Australia"):
            uomo.run_uomo_paradox_pipeline(country_code="NZ")
        with self.assertRaisesRegex(ValueError, "causal_estimate is refused"):
            uomo.run_uomo_paradox_pipeline(epistemic_class="causal_estimate")

        care_held = uomo.run_uomo_paradox_pipeline(
            strata=[{"sa3_code": "31501", "geography_type": "ILOC"}]
        )
        self.assertTrue(care_held["governance"]["public_promotion_hold"])
        self.assertEqual(care_held["governance"]["care_strata_count"], 1)

        care_cleared = uomo.run_uomo_paradox_pipeline(
            strata=[{"sa3_code": "31501", "geography_type": "ILOC"}],
            care_governance_receipt={
                "receipt_id": "care-syn-19-001",
                "signed_by": "synthetic-governance-panel",
            },
        )
        self.assertFalse(care_cleared["governance"]["public_promotion_hold"])

    def test_offline_cli_zero_network_symlink_and_collision_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_a = base / "uomo_a.json"
            out_b = base / "uomo_b.json"
            req_a = base / "innovate_requests.json"

            with mock.patch.object(
                socket,
                "create_connection",
                side_effect=AssertionError("network call forbidden"),
            ):
                rc_a = uomo.main(
                    [
                        "--offline",
                        "--output",
                        str(out_a),
                        "--innovate-requests",
                        str(req_a),
                    ]
                )
                rc_b = uomo.main(["--offline", "--output", str(out_b)])

            self.assertEqual(rc_a, 0)
            self.assertEqual(rc_b, 0)
            self.assertEqual(out_a.read_bytes(), out_b.read_bytes())

            reqs = json.loads(req_a.read_text(encoding="utf-8"))
            self.assertEqual(
                reqs["provider_pins"]["innovate_revision"],
                uomo.INNOVATE_PINNED_REVISION,
            )
            self.assertIn("baseline_uomo_outdoor_only", reqs["scenarios"])
            self.assertEqual(
                reqs["scenarios"]["baseline_uomo_outdoor_only"][
                    "calibrate_prediction_intervals"
                ]["operation"],
                "calibrate_prediction_intervals",
            )

            # Colliding --output and --innovate-requests paths refused.
            rc_collide = uomo.main(
                [
                    "--offline",
                    "--output",
                    str(out_a),
                    "--innovate-requests",
                    str(out_a),
                ]
            )
            self.assertEqual(rc_collide, 2)

            # Symlink output destination refused.
            link = base / "symlink.json"
            link.symlink_to(out_a)
            rc_sym = uomo.main(["--offline", "--output", str(link)])
            self.assertEqual(rc_sym, 2)

            # Immediate parent directory symlink destination refused.
            real_dir = base / "real_dir"
            real_dir.mkdir()
            parent_link = base / "symlink_dir"
            parent_link.symlink_to(real_dir)
            escaped = parent_link / "escaped.json"
            rc_parent_sym = uomo.main(["--offline", "--output", str(escaped)])
            self.assertEqual(rc_parent_sym, 2)
            self.assertFalse((real_dir / "escaped.json").exists())

            # Non-default confidence propagates consistently into CLI output.
            out_90 = base / "uomo_90.json"
            rc_90 = uomo.main(
                ["--offline", "--output", str(out_90), "--confidence", "0.9"]
            )
            self.assertEqual(rc_90, 0)
            bundle_90 = json.loads(out_90.read_text(encoding="utf-8"))
            self.assertEqual(bundle_90["confidence"], 0.9)
            self.assertEqual(
                bundle_90["trajectory_rows"][0]["telehealth_interval_confidence"], 0.9
            )
            self.assertIn("telehealth_lower", bundle_90["trajectory_rows"][0])
            self.assertIn("telehealth_upper", bundle_90["trajectory_rows"][0])
            self.assertNotIn("telehealth_lower_80", bundle_90["trajectory_rows"][0])
            self.assertNotIn("telehealth_upper_80", bundle_90["trajectory_rows"][0])

        # Explicit interop driver fails non-zero when innovate/polars are absent
        # under isolated python -I -S (no silent skip).
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                str(ROOT / "tests" / "verify_track19_innovate_interop.py"),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("innovate", proc.stderr)

    def test_3g_shutdown_schedule_enforced_in_emergency_share(self) -> None:
        run = uomo.run_uomo_paradox_pipeline(seed=20261222, confidence=0.8)
        base = run["scenarios"]["baseline_uomo_outdoor_only"]
        rows = base["trajectory_rows"]
        nb_rows = base["norton_bass"]["rows"]

        saw_interim = False
        saw_post_shutdown = False
        for idx, row in enumerate(rows):
            t = row["time_year"]
            g1, g2 = nb_rows[idx][0], nb_rows[idx][1]
            if uomo.TPG_3G_CLOSURE_YEAR <= t < uomo.TELSTRA_OPTUS_3G_SHUTDOWN_YEAR:
                saw_interim = True
                expected = round(
                    uomo._clamp01(
                        0.55 + 0.35 * (g1 * uomo.TPG_3G_REMAINING_AVAILABILITY + g2)
                    ),
                    6,
                )
                self.assertEqual(row["emergency_outdoor_calling_share"], expected)
            elif uomo.TELSTRA_OPTUS_3G_SHUTDOWN_YEAR <= t < uomo.UOMO_D2D_LAUNCH_YEAR:
                saw_post_shutdown = True
                if row["calendar_quarter"] == "2025-Q1":
                    self.assertGreater(g1, 0.0)
                expected = round(uomo._clamp01(0.55 + 0.35 * g2), 6)
                self.assertEqual(row["emergency_outdoor_calling_share"], expected)

        self.assertTrue(saw_interim)
        self.assertTrue(saw_post_shutdown)

    def test_multi_product_d2d_launch_gating_and_prelaunch_isolation(self) -> None:
        base_cfg = uomo.default_uomo_scenario_configs()["baseline_uomo_outdoor_only"]
        alt_cfg = json.loads(json.dumps(base_cfg))
        alt_mp = alt_cfg["multi_product"]["parameters"]
        alt_mp["p3"] = 0.09
        alt_mp["q3"] = 0.65
        alt_mp["m3"] = 0.60
        alt_mp["alpha_1_3"] = 0.45
        alt_mp["alpha_2_3"] = 0.35
        alt_mp["alpha_3_1"] = 0.05
        alt_mp["alpha_3_2"] = 0.02

        base_res = uomo.run_uomo_paradox_scenario(base_cfg)
        alt_res = uomo.run_uomo_paradox_scenario(alt_cfg)

        prev_d2d = 0.0
        saw_post_launch = False
        for b_row, a_row in zip(
            base_res["trajectory_rows"], alt_res["trajectory_rows"], strict=True
        ):
            t = b_row["time_year"]
            if t < uomo.UOMO_D2D_LAUNCH_YEAR:
                self.assertEqual(b_row["mp_uomo_d2d_outdoor"], 0.0)
                self.assertEqual(a_row["mp_uomo_d2d_outdoor"], 0.0)
                self.assertEqual(
                    b_row["mp_terrestrial_4g_5g"], a_row["mp_terrestrial_4g_5g"]
                )
                self.assertEqual(
                    b_row["mp_nbn_fw_leo_broadband"], a_row["mp_nbn_fw_leo_broadband"]
                )
            else:
                saw_post_launch = True
                self.assertGreater(b_row["mp_uomo_d2d_outdoor"], 0.0)
                self.assertGreaterEqual(b_row["mp_uomo_d2d_outdoor"], prev_d2d)
                prev_d2d = b_row["mp_uomo_d2d_outdoor"]

        self.assertTrue(saw_post_launch)
        mp_req = base_res["innovate_requests"]["multi_product"]
        self.assertTrue(mp_req["launch_gated"])
        self.assertEqual(
            [p["phase"] for p in mp_req["phases"]],
            ["pre_uomo_launch", "post_uomo_launch"],
        )

    def test_confidence_neutral_interval_labels_across_confidences(self) -> None:
        run_80 = uomo.run_uomo_paradox_pipeline(seed=20261222, confidence=0.8)
        run_90 = uomo.run_uomo_paradox_pipeline(seed=20261222, confidence=0.9)

        schema_names = [col["name"] for col in run_90["arrow_schema"]]
        self.assertIn("telehealth_interval_confidence", schema_names)
        self.assertIn("telehealth_lower", schema_names)
        self.assertIn("telehealth_upper", schema_names)
        self.assertNotIn("telehealth_lower_80", schema_names)
        self.assertNotIn("telehealth_upper_80", schema_names)

        s80 = run_80["scenario_summaries"]["baseline_uomo_outdoor_only"]
        s90 = run_90["scenario_summaries"]["baseline_uomo_outdoor_only"]
        self.assertEqual(s80["split_conformal_confidence"], 0.8)
        self.assertEqual(s90["split_conformal_confidence"], 0.9)
        self.assertNotIn("split_conformal_half_width_80", s90)
        self.assertGreaterEqual(
            s90["split_conformal_half_width"], s80["split_conformal_half_width"]
        )


if __name__ == "__main__":
    unittest.main()
