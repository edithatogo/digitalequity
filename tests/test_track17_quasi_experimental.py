# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for TRACK-17-PR-3 quasi-experimental & mars frontier."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import quasi_experimental_frontier as qef


class Track17QuasiExperimentalTests(unittest.TestCase):
    def test_3g_shutdown_feasibility_pass_and_insufficient(self) -> None:
        bundle = qef.build_default_synthetic_bundle(seed=101)
        res = qef.assess_3g_shutdown_feasibility(bundle["panel_rows"])
        self.assertEqual(res["epistemic_class"], "exploratory_feasibility")
        self.assertEqual(res["verdict"], "candidate_for_design_review")
        self.assertEqual(res["blockers"], [])
        self.assertEqual(res["value_status_counts"]["suppressed"], 1)
        self.assertFalse(res["suppressed_coerced_to_zero"])
        self.assertEqual(res["track_11_causal_status"], "not_estimable")
        self.assertIsNone(res["causal_effect"])

        small_rows = [r for r in bundle["panel_rows"] if r["sa3_code"] < "30106"]
        fail_res = qef.assess_3g_shutdown_feasibility(small_rows)
        self.assertEqual(fail_res["verdict"], "insufficient_support")
        self.assertTrue(any("unsuppressed SA3s" in b for b in fail_res["blockers"]))

    def test_3g_shutdown_rejects_zero_coerced_suppression_and_care_null_receipt(
        self,
    ) -> None:
        bad_row = [
            {
                "sa3_code": "30101",
                "period": "2023-07",
                "exposure_intensity": 0.5,
                "outcome_value": 0.0,
                "value_status": "suppressed",
            }
        ]
        with self.assertRaisesRegex(ValueError, "never zero-coerced"):
            qef.assess_3g_shutdown_feasibility(bad_row)

        care_rows = [
            {
                "sa3_code": "30101",
                "period": "2023-07",
                "exposure_intensity": 0.8,
                "outcome_value": 10.0,
                "value_status": "observed",
                "geography_type": "ILOC",
            }
        ]
        held = qef.assess_3g_shutdown_feasibility(
            care_rows, care_governance_receipt={"receipt_id": None, "signed_by": None}
        )
        self.assertTrue(held["care_safeguards"]["first_nations_strata_present"])
        self.assertFalse(held["care_safeguards"]["care_governance_receipt_supplied"])
        self.assertTrue(held["care_safeguards"]["public_promotion_hold"])

        cleared = qef.assess_3g_shutdown_feasibility(
            care_rows,
            care_governance_receipt={
                "receipt_id": "care-syn-001",
                "signed_by": "synthetic-committee",
            },
        )
        self.assertFalse(cleared["care_safeguards"]["public_promotion_hold"])

    def test_honest_did_relative_magnitudes_and_smoothness(self) -> None:
        rm = qef.compute_honest_did_bounds(
            pre_estimates=[-0.2, 0.1, -0.05],
            post_estimate=0.8,
            se_post=0.15,
            m_grid=[2.0, 0.0, 1.0, 0.5],
            method="relative_magnitudes",
        )
        self.assertEqual(rm["epistemic_class"], "partial_id_bound")
        self.assertEqual([r["m"] for r in rm["grid"]], [0.0, 0.5, 1.0, 2.0])
        self.assertEqual(rm["max_m_summary"]["m"], 2.0)
        self.assertAlmostEqual(rm["breakdown_m_identified_set"], 4.0, places=5)
        widths = [r["identified_set_ub"] - r["identified_set_lb"] for r in rm["grid"]]
        self.assertEqual(widths, sorted(widths))

        sd = qef.compute_honest_did_bounds(
            pre_estimates=[0.1, -0.1],
            post_estimate=1.0,
            se_post=0.2,
            m_grid=(0.0, 0.5, 1.0),
            method="smoothness",
            post_horizon=2,
        )
        self.assertEqual(sd["bias_scale"], 2.0)
        self.assertAlmostEqual(sd["breakdown_m_identified_set"], 0.5, places=5)

    def test_manski_bounds_suppression_widening_and_mtr_mts(self) -> None:
        clean = qef.compute_manski_bounds(
            12.0, 10.0, treated_share=0.5, y_min=0.0, y_max=20.0
        )
        noisy = qef.compute_manski_bounds(
            12.0,
            10.0,
            treated_share=0.5,
            y_min=0.0,
            y_max=20.0,
            p_missing_treated=0.2,
            p_missing_control=0.1,
        )
        self.assertEqual(clean["epistemic_class"], "partial_id_bound")
        self.assertGreater(noisy["worst_case_width"], clean["worst_case_width"])

        mtr = qef.compute_manski_bounds(
            12.0,
            10.0,
            treated_share=0.5,
            y_min=0.0,
            y_max=20.0,
            assume_mtr="nonnegative",
            assume_mts=True,
        )
        self.assertGreaterEqual(mtr["tightened_bounds"][0], 0.0)
        self.assertLessEqual(mtr["tightened_bounds"][0], mtr["tightened_bounds"][1])
        self.assertLess(mtr["tightened_width"], clean["worst_case_width"])

        with self.assertRaisesRegex(ValueError, "y_min must be < y_max"):
            qef.compute_manski_bounds(1.0, 1.0, treated_share=0.5, y_min=5.0, y_max=5.0)

    def test_reversible_did_scoping_contract(self) -> None:
        scope = qef.scope_reversible_did_extension()
        self.assertEqual(scope["existing_bridge"], "tools/outcomes_estimator.py")
        self.assertFalse(scope["existing_bridge_modified"])
        self.assertEqual(scope["track_11_causal_status"], "not_estimable")
        names = {e["name"] for e in scope["proposed_estimators"]}
        self.assertIn("de_chaisemartin_dhaultfoeuille_did_m", names)
        self.assertIn("de_chaisemartin_dhaultfoeuille_did_l", names)

    def test_mars_cv_knot_discovery_and_portable_spec_roundtrip(self) -> None:
        bundle = qef.build_default_synthetic_bundle(seed=7)
        fit = qef.fit_mars_digital_cliff(bundle["mars_rows"], k_folds=5, seed=7)
        self.assertEqual(fit["epistemic_class"], "modelled_scenario")
        self.assertTrue(fit["ecological_inference_caveat"])
        self.assertIn("drive_time", fit["discovered_knots"])
        self.assertLess(
            fit["cv_metrics"]["mars_cv_rmse"], fit["cv_metrics"]["linear_cv_rmse"]
        )

        spec = qef.export_mars_model_spec(fit)
        self.assertEqual(spec["spec_version"], "1.0")
        self.assertEqual(spec["mars_pinned_revision"], qef.MARS_PINNED_REVISION)
        loaded = json.loads(json.dumps(spec))
        sample_rows = bundle["mars_rows"][:5]
        preds_a = qef.predict_mars_model_spec(spec, sample_rows)
        preds_b = qef.predict_mars_model_spec(loaded, sample_rows)
        self.assertEqual(preds_a, preds_b)

        with self.assertRaisesRegex(ValueError, "unsupported model spec version"):
            qef.predict_mars_model_spec({**spec, "spec_version": "2.0"}, sample_rows)

    def test_offline_cli_synthetic_labels_and_symlink_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_path = base / "out.json"
            model_path = base / "model.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/quasi_experimental_frontier.py"),
                    "--offline",
                    "--output",
                    str(out_path),
                    "--model-export",
                    str(model_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["synthetic_demonstration"])
            self.assertEqual(
                payload["data_origin"], "synthetic_benchmark_not_empirical_au_data"
            )
            self.assertEqual(payload["track_11_causal_status"], "not_estimable")
            self.assertIsNone(payload["causal_effect"])
            self.assertIsNone(payload["qaly_gain"])
            self.assertIsNone(payload["icer"])
            spec = json.loads(model_path.read_text(encoding="utf-8"))
            self.assertEqual(spec["spec_version"], "1.0")

            # Refuse symlink output destination.
            target = base / "real.json"
            link = base / "link.json"
            target.write_text("{}", encoding="utf-8")
            link.symlink_to(target)
            bad = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/quasi_experimental_frontier.py"),
                    "--offline",
                    "--output",
                    str(link),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("symlink", bad.stderr)


if __name__ == "__main__":
    unittest.main()
