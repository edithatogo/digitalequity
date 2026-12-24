# SPDX-License-Identifier: Apache-2.0
"""Contract and numerical tests for TRACK-23-PR-3 percolation and robust VOI."""

from __future__ import annotations

import unittest

from frontier import percolation_robust_voi as prv


class TestPercolationRobustVOI(unittest.TestCase):
    def test_nk_percolation_cascade_and_worst_case(self) -> None:
        nodes = [
            {"node_id": "sub", "layer": "power"},
            {"node_id": "bat", "layer": "mnhp_battery"},
            {"node_id": "tow", "layer": "backhaul"},
            {"node_id": "cli", "layer": "road"},
        ]
        edges = [
            ("sub", "tow", "power"),
            ("bat", "tow", "power"),
            ("tow", "cli", "backhaul"),
        ]
        # Single failure on sub does NOT take out tow (redundant power via bat).
        single = prv.nk_percolation(nodes, edges, failed_nodes=("sub",), k_max=2)
        self.assertEqual(single["surviving_nodes"], 3)
        # Worst-case N-2 fails {sub, bat} -> cascades to tow -> cli (0 surviving).
        self.assertEqual(single["worst_case_nk"]["k"], 2)
        self.assertEqual(single["worst_case_nk"]["total_failed"], 4)
        self.assertEqual(single["worst_case_nk"]["survival_fraction"], 0.0)

    def test_minimax_regret_selects_robust_option(self) -> None:
        res = prv.minimax_regret_decision(
            {
                "fragile": {"calm": (10.0, 12.0), "shock": (0.0, 2.0)},
                "robust": {"calm": (9.0, 11.0), "shock": (8.0, 10.0)},
            }
        )
        self.assertEqual(res["recommended_strategy"], "robust")
        self.assertAlmostEqual(res["max_regret_by_strategy"]["fragile"], 10.0)
        self.assertAlmostEqual(res["max_regret_by_strategy"]["robust"], 3.0)

    def test_staged_evsi_discounting_and_naming(self) -> None:
        res = prv.staged_evsi([10.0, 10.5], [4.0, 4.2], discount_rate=0.05)
        self.assertEqual(res["metric"], "heuristic_staged_value")
        self.assertAlmostEqual(res["pv_value"], 20.0, places=12)
        self.assertAlmostEqual(res["pv_cost"], 8.0, places=12)
        self.assertAlmostEqual(res["pv_net"], 12.0, places=12)
        self.assertTrue(res["proceed"])

    def test_pipeline_guardrails(self) -> None:
        out = prv.run_percolation_robust_voi_pipeline()
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["geography"], "Australia")
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(out["emails_sent"], 0)
        self.assertIsNone(out["standalone_mchs_dependency"])


if __name__ == "__main__":
    unittest.main()
