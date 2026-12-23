# SPDX-License-Identifier: Apache-2.0
"""Contract and numerical tests for TRACK-23-PR-1 spatial equity decompositions."""

from __future__ import annotations

import unittest

from frontier import spatial_equity_decomposition as sed


class TestSpatialEquityDecomposition(unittest.TestCase):
    def test_bym2_preserves_suppression_and_parent_rollup(self) -> None:
        areas = [
            {
                "area_id": "A",
                "geography_level": "SA2",
                "parent_id": "P1",
                "population": 1000,
                "observed_count": 400,
            },
            {
                "area_id": "B",
                "geography_level": "SA2",
                "parent_id": "P1",
                "population": 10,
                "observed_count": None,
                "suppressed": True,
            },
            {
                "area_id": "C",
                "geography_level": "SA2",
                "parent_id": "P2",
                "population": 50,
                "observed_count": 5,
            },
        ]
        adj = {"A": ["B", "C"], "B": ["A"], "C": ["A"]}
        res = sed.bym2_smooth(areas, adj, phi=0.7, tau=50.0)
        by_id = {r["area_id"]: r for r in res["areas"]}
        self.assertTrue(by_id["B"]["suppressed"])
        self.assertIsNone(by_id["B"]["smoothed_rate"])
        # Small area C (raw 0.10) is shrunk upward toward global/neighbour rate (~0.386).
        self.assertGreater(by_id["C"]["smoothed_rate"], 0.10)
        self.assertLess(by_id["C"]["smoothed_rate"], 0.40)
        # Parent P1 contains suppressed child B, so rollup must remain suppressed.
        self.assertTrue(res["parent_rollups"]["P1"]["suppressed"])
        self.assertIsNone(res["parent_rollups"]["P1"]["smoothed_rate"])
        self.assertFalse(res["parent_rollups"]["P2"]["suppressed"])

    def test_bym2_care_hold_for_iloc_iare(self) -> None:
        areas = [
            {
                "area_id": "IL1",
                "geography_level": "ILOC",
                "population": 500,
                "observed_count": 100,
            }
        ]
        self.assertTrue(sed.bym2_smooth(areas, {})["public_promotion_hold"])
        # Unsigned receipt must NOT lift the hold.
        self.assertTrue(
            sed.bym2_smooth(areas, {}, care_receipt={"receipt_id": "care-track23-1"})[
                "public_promotion_hold"
            ]
        )
        # Signed receipt lifts the hold.
        self.assertFalse(
            sed.bym2_smooth(
                areas,
                {},
                care_receipt={"receipt_id": "care-track23-1", "signed_by": "panel"},
            )["public_promotion_hold"]
        )

    def test_bym2_parent_rollup_is_population_weighted(self) -> None:
        areas = [
            {
                "area_id": "BIG",
                "geography_level": "SA2",
                "parent_id": "P",
                "population": 1000,
                "observed_count": 400,
            },
            {
                "area_id": "TINY",
                "geography_level": "SA2",
                "parent_id": "P",
                "population": 10,
                "observed_count": 1,
            },
        ]
        res = sed.bym2_smooth(areas, {}, phi=0.0, tau=1e-6)
        self.assertGreater(res["parent_rollups"]["P"]["smoothed_rate"], 0.39)

    def test_bym2_suppression_propagates_to_grandparent(self) -> None:
        areas = [
            {
                "area_id": "SA1-1",
                "geography_level": "SA1",
                "parent_id": "SA2-1",
                "population": 10,
                "observed_count": None,
                "suppressed": True,
            },
            {
                "area_id": "SA2-1",
                "geography_level": "SA2",
                "parent_id": "SA3-1",
                "population": 500,
                "observed_count": 100,
            },
            {
                "area_id": "SA2-2",
                "geography_level": "SA2",
                "parent_id": "SA3-1",
                "population": 500,
                "observed_count": 200,
            },
        ]
        res = sed.bym2_smooth(areas, {}, phi=0.0, tau=1e-6)
        self.assertTrue(res["parent_rollups"]["SA2-1"]["suppressed"])
        self.assertTrue(res["parent_rollups"]["SA3-1"]["suppressed"])
        self.assertIsNone(res["parent_rollups"]["SA3-1"]["smoothed_rate"])

    def test_sii_rii_exact_linear_gradient(self) -> None:
        # Midpoint ridits: 0.125, 0.375, 0.625, 0.875; y = 0.4 + 0.5 * r
        strata = [
            {"population": 100, "outcome": 0.4 + 0.5 * r}
            for r in (0.125, 0.375, 0.625, 0.875)
        ]
        res = sed.slope_relative_inequality(strata)
        self.assertAlmostEqual(res["sii"], 0.5, places=12)
        self.assertAlmostEqual(res["rii"], 0.9 / 0.4, places=12)

    def test_kakwani_sign_regressive_vs_progressive(self) -> None:
        regressive = [
            {"population": 100, "ability": 10.0, "payment": 3.0},
            {"population": 100, "ability": 50.0, "payment": 3.0},
        ]
        progressive = [
            {"population": 100, "ability": 10.0, "payment": 1.0},
            {"population": 100, "ability": 50.0, "payment": 9.0},
        ]
        self.assertLess(sed.kakwani_index(regressive)["kakwani"], 0.0)
        self.assertGreater(sed.kakwani_index(progressive)["kakwani"], 0.0)

    def test_kitagawa_exact_identity(self) -> None:
        ga = [
            {"category": "metro", "population": 800, "rate": 0.8},
            {"category": "remote", "population": 200, "rate": 0.5},
        ]
        gb = [
            {"category": "metro", "population": 500, "rate": 0.7},
            {"category": "remote", "population": 500, "rate": 0.4},
        ]
        res = sed.kitagawa_decomposition(ga, gb)
        self.assertAlmostEqual(
            res["composition_effect"] + res["rate_effect"], res["total_gap"], places=12
        )

    def test_kitagawa_rejects_unmatched_categories(self) -> None:
        ga = [
            {"category": "metro", "population": 100, "rate": 0.8},
            {"category": "remote", "population": 100, "rate": 0.2},
        ]
        gb = [{"category": "metro", "population": 100, "rate": 0.8}]
        with self.assertRaises(ValueError):
            sed.kitagawa_decomposition(ga, gb)

    def test_oaxaca_blinder_twofold_identity(self) -> None:
        x_a = [[1.0, 2.0], [2.0, 1.0], [3.0, 4.0], [4.0, 2.0]]
        y_a = [2.0 + 0.5 * x[0] + 1.5 * x[1] for x in x_a]
        x_b = [[0.5, 1.0], [1.0, 2.0], [2.0, 1.5], [2.5, 3.0]]
        y_b = [1.0 + 0.3 * x[0] + 1.2 * x[1] for x in x_b]
        res = sed.oaxaca_blinder_twofold(
            x_a, y_a, x_b, y_b, feature_names=["infrastructure", "affordability"]
        )
        self.assertAlmostEqual(
            res["endowment_effect"] + res["coefficient_effect"],
            res["total_gap"],
            places=10,
        )
        with self.assertRaises(ValueError):
            sed.oaxaca_blinder_twofold(
                [[0.0], [1.0]],
                [0.0, 1.0],
                [[0.0, 0.0], [1.0, 1.0]],
                [0.0, 1.0],
                feature_names=["x"],
            )
        with self.assertRaises(ValueError):
            sed.oaxaca_blinder_twofold(
                [[0.0, 1.0], [1.0, 2.0]],
                [1.0, 3.0],
                [[0.0, 2.0], [1.0, 1.0]],
                [2.0, 2.0],
                feature_names=["x", "x"],
            )

    def test_pipeline_guardrails(self) -> None:
        out = sed.run_spatial_equity_pipeline()
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["geography"], "Australia")
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(out["emails_sent"], 0)
        self.assertIsNone(out["standalone_mchs_dependency"])


if __name__ == "__main__":
    unittest.main()
