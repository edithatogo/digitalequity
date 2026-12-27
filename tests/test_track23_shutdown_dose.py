# SPDX-License-Identifier: Apache-2.0
"""Synthetic numerical qualification for the Track 23 dose exercise."""
from __future__ import annotations

from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit("use Python 3.15.1")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import shutdown_dose as dose


class ShutdownDoseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = dose.run()

    def test_two_cohorts_clean_support_and_exclusion_period(self):
        out = self.result
        self.assertEqual(out["rows"], 1400)
        self.assertEqual(out["removed_neighbours"], 56)
        self.assertEqual(out["retained_units"], 84)
        self.assertEqual(out["cohorts"], [6, 8])
        self.assertEqual(out["months"], ["2023-07", "2023-08", "2023-09", "2023-10", "2023-11",
                                         "2024-11", "2024-12", "2025-01", "2025-02", "2025-03"])
        self.assertIs(out["synthetic"], True)
        self.assertIs(out["public_promotion_hold"], True)
        self.assertIs(out["empirical_admission"], False)
        self.assertIs(out["care_approval"], False)
        self.assertIs(out["economic_model_accepted"], False)
        self.assertEqual(out["emails_sent"], 0)
        self.assertEqual(out["warnings"], [])
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(out["track_11_economic_status"], "not_estimable")
        self.assertFalse(out["publication_authorised"] or out["empirical_design_accepted"])
        for name in ("causal_effect", "qaly_gain", "icer"):
            self.assertIsNone(out[name])
        self.assertEqual(out["provider"], "moderndid==0.4.1")

    def test_levels_derivatives_and_contamination_against_fractional_oracle(self):
        # Equally weighted cohorts. Five and three post-periods respectively.
        bias = (F(1+2+3+4+5, 5) + F(1+2+3, 3)) / (2*512)
        # Untreated-only comparison has three groups of equal size. Early neighbours
        # are exposed at the late cohort's baseline and so cancel for that cohort.
        leakage = F(1, 2) * (F(1+1+2+2+2, 5) + 1) * F(1, 3) * F(1, 2) * F(1, 16)
        for name, penalty in (("screened", 0), ("all_controls", leakage)):
            fit = self.result[name]
            self.assertEqual(fit["dose"], [i/8 for i in range(1, 8)])
            self.assertAlmostEqual(fit["overall"], float(F(1, 16) + bias - penalty), places=10)
            for i, (level, slope) in enumerate(zip(fit["levels"], fit["slopes"], strict=True), 1):
                self.assertAlmostEqual(level, float(F(i, 64) + bias - penalty), places=10)
                self.assertAlmostEqual(slope, .125, places=10)
            self.assertEqual(len(fit["levels"]), 7)

    def test_dynamic_comparison_honest_and_manski_sets(self):
        shared = self.result["shared_events"]
        self.assertEqual([r["event"] for r in shared], list(range(-4, 3)))
        for r in shared:
            k = r["event"]
            self.assertAlmostEqual(r["contrast"], (1/16 if k >= 0 else 0) + (k+1)/512, places=11)
        sensitivity = self.result["relative_magnitudes"]
        self.assertEqual([r["m"] for r in sensitivity], [0, 1, 2, 17])
        for r in sensitivity:
            for endpoint, sign in (("lower", -1), ("upper", 1)):
                self.assertAlmostEqual(r[endpoint], float((17 + sign*F(r["m"])) / 256), delta=1e-11)
        for r in shared:
            expected = "normalized_reference" if r["event"] == -1 else "estimated"
            self.assertEqual(r["estimate_status"], expected)
        for r in sensitivity:
            self.assertEqual(r["epistemic_class"], "partial_id_bound")
        partial = self.result["worst_case"]
        self.assertEqual(partial["epistemic_class"], "partial_id_bound")
        self.assertAlmostEqual(partial["treated_share"], .5)
        self.assertAlmostEqual(partial["worst_case_width"], 1.25)
        self.assertEqual(partial["missingness_shares"], {"treated": .25, "control": .25})
        # The observed treated sum minus the observed control sum is
        # 27,040 / 16,384. Give the other 35 outcomes each extreme.
        for sign, endpoint in zip((-1, 1), partial["worst_case_bounds"], strict=True):
            expected = (F(27040, 16384) + sign * 35) / 56
            self.assertAlmostEqual(endpoint, float(expected), places=12)

    def test_no_caller_data_or_mislabelling(self):
        with self.assertRaises(TypeError):
            dose.run([{"source": "unverified"}])
        original = dose.fixture()
        changes = [original[:-1], original + original[:1], original[::-1]]
        for field, value in (("cohort", 3), ("value", -1.), ("value", False),
                             ("only_3g", 0), ("neighbour", None), ("status", "suppressed"),
                             ("month", "2024-10"), ("synthetic", 1), ("care_approval", True),
                             ("source", "unverified"), ("geography_type", "IARE")):
            changes.append([{**original[0], field: value}, *original[1:]])
        with patch.object(dose, "_curves") as call:
            for number, rows in enumerate(changes):
                with self.subTest(number=number), patch.object(dose, "fixture", return_value=rows):
                    with self.assertRaises(ValueError):
                        dose.run()
            call.assert_not_called()

    def test_provider_cannot_change_dose_or_event_support(self):
        from types import SimpleNamespace
        rows = dose.fixture()
        base = dict(dose=[i / 8 for i in range(1, 8)], overall_att=.2, att_d=[.2] * 7, acrt_d=[.1] * 7)
        for field, value in (("overall_att", float("inf")), ("att_d", [.2] * 6), ("dose", [0] * 7),
                             ("att_d", [True] * 7), ("overall_att", ".2"),
                             ("acrt_d", [float("nan")] * 7)):
            bad = SimpleNamespace(**{**base, field: value})
            with self.subTest(field=field), patch("moderndid.cont_did", return_value=bad), self.assertRaises(ValueError):
                dose._curves(rows)
        with patch.object(dose.binary, "estimate", return_value={"dynamic": []}), self.assertRaises(ValueError):
            dose.run()

    def test_design_and_subsets_are_pinned_before_any_estimation(self):
        original = dose.fixture()
        clean = [r for r in original if not 57 <= r["unit_id"] <= 112]
        self.assertEqual(dose.fingerprint(original), dose.DESIGN)
        self.assertEqual(dose.fingerprint(clean), dose.SCREENED)
        self.assertEqual(self.result["design_sha256"], dose.DESIGN)
        self.assertEqual(self.result["screened_sha256"], dose.SCREENED)
        with patch.object(dose.binary, "estimate") as binary, patch("moderndid.cont_did") as continuous:
            for fit in (dose._curves, dose._events, dose._worst_case):
                for changed in (clean[:-1], clean[::-1], clean * 2, [], [dict(clean[0], sites=9), *clean[1:]]):
                    with self.subTest(fit=fit.__name__, n=len(changed)), self.assertRaises(ValueError):
                        fit(changed)
            for fit in (dose._events, dose._worst_case):
                with self.assertRaises(ValueError):
                    fit(original)
            binary.assert_not_called()
            continuous.assert_not_called()

    def test_reciprocal_links_and_shocks_cancel_within_each_dose_and_period(self):
        rows = dose.fixture()
        index = {(r["unit_id"], r["time"]): r for r in rows}
        self.assertEqual(len(index), 1400)
        for (i, time), row in index.items():
            self.assertIs(row["synthetic"], True)
            self.assertTrue(0 <= row["value"] <= 1)
            self.assertEqual(row["neighbour"], i+56 if i <= 56 else i-56 if i <= 112 else None)
            if i % 2 == 0:
                continue
            start = 6 if (i-1) % 56 < 28 else 8
            share = F(1 + ((i-1) % 28)//4, 8)
            mean = F(1, 4) + F(i%5 + (i+1)%5 + 2*time, 256)
            if i <= 56:
                mean += F(time, 512) + (share/8 if time >= start else 0)
            elif i <= 112 and time >= start:
                mean += share/16
            self.assertEqual((F(row["value"]) + F(index[i+1, time]["value"])) / 2, mean)

    def test_upstream_reference_and_bound_labels_are_required(self):
        from copy import deepcopy
        rows = [r for r in dose.fixture() if not 57 <= r["unit_id"] <= 112]
        source = dose.binary.estimate
        calls = []

        def capture(payload):
            result = source(payload)
            calls.append(deepcopy(result))
            return result

        with patch.object(dose.binary, "estimate", side_effect=capture):
            dose._events(rows)
        fitted, = calls
        for k, label in ((-1, "estimated"), (0, "normalized_reference"), (1, None)):
            altered = deepcopy(fitted)
            row, = [r for r in altered["dynamic"] if r["event_time"] == k]
            if label is None:
                del row["estimate_status"]
            else:
                row["estimate_status"] = label
            with patch.object(dose.binary, "estimate", return_value=altered), self.assertRaisesRegex(
                    ValueError, "event status"):
                dose._events(rows)
        with patch.object(dose.binary, "estimate", return_value=fitted):
            for changed in ({}, {"epistemic_class": "modelled_scenario"}):
                with patch.object(dose.bounds, "compute_honest_did_bounds", return_value=changed):
                    with self.assertRaisesRegex(ValueError, "sensitivity classification"):
                        dose._events(rows)

    def test_replay_is_exact(self):
        import json
        first = json.dumps(self.result, sort_keys=True, allow_nan=False)
        self.assertEqual(json.dumps(dose.run(), sort_keys=True, allow_nan=False), first)


if __name__ == "__main__":
    unittest.main()
