# SPDX-License-Identifier: Apache-2.0
"""Contract and numerical tests for TRACK-23-PR-3 percolation and robust VOI."""

from __future__ import annotations

import unittest

from frontier import percolation_robust_voi as prv


class TestTimedAccess(unittest.TestCase):
    @staticmethod
    def expected(phase, failed, hours):
        """Direct Boolean circuit, independent of the production graph and route walk."""
        north, south = ("power:" + key not in failed for key in ("north", "south"))
        east = "road:east" not in failed and phase == "start"
        west = "road:west" not in failed
        # The shared and reserve towers have batteries, but their exchanges
        # lose power immediately when the respective grid is out.
        shared = north and "haul-shared" not in failed
        reserve = south and "haul-reserve" not in failed
        relay = (north and "haul-relay" not in failed and
                 (south or (hours < 4 and "battery:relay" not in failed)))

        def live(flag, label="+"):
            return label if flag else "x"

        return [
            live(east) + live(west) + live(shared) + live(reserve),
            live(east) + "-" + live(shared) + "-",
            "-" + live(west) + live(shared, "?") + "-",
            live(east, "?") + live(west, "s") + live(relay) + "-",
        ]

    def test_all_zero_single_and_pair_failures_at_three_times(self):
        from itertools import combinations, product
        from collections import Counter

        report = prv.timed_access()
        self.assertTrue(report["synthetic"] and report["public_promotion_hold"])
        self.assertFalse(report["publication_authorised"] or report["observed_outages"])
        self.assertEqual(report["track_11_causal_status"], "not_estimable")
        self.assertEqual(report["track_11_economic_status"], "not_estimable")
        self.assertIsNone(report["causal_effect"])
        self.assertEqual(report["checked_baseline_cells"], 64)
        cases = {(r["phase"], r["hours"], tuple(r["failed"])): r for r in report["cases"]}
        self.assertEqual(len(cases), len(report["cases"]))
        expected_keys = set()
        base = {"power:north", "power:south", "haul-shared", "haul-reserve", "haul-relay",
                "road:west", "battery:shared", "battery:reserve", "battery:relay"}
        for phase, hour, k in product(("start", "change"), (0, 3, 4), range(3)):
            universe = base | ({"road:east"} if phase == "start" else set())
            for cut in combinations(sorted(universe), k):
                key = (phase, hour, cut)
                expected_keys.add(key)
                row = cases[key]
                want = self.expected(phase, set(cut), hour)
                self.assertEqual(row["patterns"], want, key)
                counts = Counter("available" if "+" in group else "suppressed" if "s" in group
                                 else "unknown" if "?" in group else "blocked" for group in want)
                self.assertEqual(row["area_counts"], dict(counts), key)
                self.assertEqual(row["k"], k)
        self.assertEqual(expected_keys, set(cases))
        self.assertEqual(len(expected_keys), 306)
        all_areas = Counter()
        for row in cases.values():
            all_areas.update(row["area_counts"])
        self.assertEqual(all_areas, dict(available=983, unknown=52, suppressed=113, blocked=76))
        self.assertEqual(cases["change", 3, ("power:south",)]["patterns"][3], "xs+-")
        self.assertEqual(cases["change", 4, ("power:south",)]["patterns"][3], "xsx-")
        self.assertEqual(cases["change", 0, ("power:north",)]["patterns"][1], "x-x-")
        self.assertEqual(cases["start", 0, ("battery:relay", "power:south")]["patterns"][3], "?sx-")
        self.assertEqual(len(report["strata"]), 18)
        for group in report["strata"]:
            eligible = [r for r in cases.values()
                        if all(group[f] == r[f] for f in ("phase", "hours", "k"))]
            self.assertEqual(group["cases"], len(eligible))
            for label in ("available", "blocked", "suppressed", "unknown"):
                values = [r["area_counts"].get(label, 0) for r in eligible]
                self.assertEqual(group["range"][label], [min(values), max(values)])

    def test_unreviewed_topology_and_invalid_contingencies_are_refused(self):
        from unittest.mock import patch
        from tools import temporal_graph as graph
        import temporal_routes as routes

        with patch.object(routes, "walk", return_value=[]), self.assertRaises(ValueError):
            prv.timed_access()
        with patch.object(graph, "INVENTORY_SHA256", "a" * 64), self.assertRaises(ValueError):
            prv.timed_access()

    def test_refuse_bad_layers_keys_and_cycles(self):
        from unittest.mock import patch
        nodes = [{"node_id": "p", "layer": "power"}, {"node_id": "t", "layer": "backhaul"}]
        edge = ("p", "t", "power")
        for kwargs in ({"k_max": -1}, {"k_max": True}, {"k_max": 3}, {"k_max": .5},
                       {"failed_nodes": ("p", "p")}, {"failed_nodes": "p"}):
            with self.subTest(case=kwargs), self.assertRaises(ValueError):
                prv.nk_percolation(nodes, [edge], **kwargs)
        for edges in ([edge, edge], [("p", "p", "power")], [("t", "p", "backhaul"), edge]):
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                prv.nk_percolation(nodes, edges)
        for change in ({"node_id": True}, {"node_id": " "}, {"layer": "unknown"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                prv.nk_percolation([{**nodes[0], **change}], [])
        with patch.object(prv, "_cascade_failure", side_effect=AssertionError("enumeration started")), self.assertRaises(ValueError):
            prv.nk_percolation([{"node_id": str(i), "layer": "power"} for i in range(50)], [], k_max=30)

    def test_dependency_waves_by_failure_depth_and_all_pairs(self):
        from itertools import combinations
        import random

        rng = random.Random(2326)
        checks = 0
        for n in range(2, 11):
            ids = [str(i) for i in range(n)]
            for _ in range(8):
                nodes = [{"node_id": i, "layer": rng.choice(prv.INFRA_LAYERS)} for i in ids]
                edges = [(i, j, rng.choice(prv.INFRA_LAYERS))
                         for i, j in combinations(ids, 2) if rng.randrange(2)]
                worst = None
                for k in (0, 1, 2):
                    for cut in combinations(ids, k):
                        depth = dict.fromkeys(cut, 0)
                        for node in ids:
                            if node in depth:
                                continue
                            possible = []
                            for layer in prv.INFRA_LAYERS:
                                inputs = [src for src, dst, kind in edges if dst == node and kind == layer]
                                if inputs and all(src in depth for src in inputs):
                                    possible.append(max(depth[src] for src in inputs) + 1)
                            if possible:
                                depth[node] = min(possible)
                        if k and (worst is None or len(depth) > worst[0]):
                            worst = len(depth), list(cut)
                        expected = [[node for node in ids if depth.get(node) == i]
                                    for i in range(max(depth.values(), default=-1)+1)]
                        result = prv.nk_percolation(nodes[::-1], edges[::-1], failed_nodes=cut, k_max=0)
                        self.assertIsNone(result["worst_case_nk"])
                        self.assertEqual(result["cascade_waves"], expected)
                        self.assertEqual(result["surviving_nodes"], n-len(depth))
                        checks += 1
                found = prv.nk_percolation(nodes, edges, k_max=2)["worst_case_nk"]
                self.assertEqual((found["total_failed"], found["initial_failures"]), worst)
        self.assertEqual(checks, 1824)

    def test_reject_oversized_graph_work_before_starting_the_cascade(self):
        from unittest.mock import patch

        nodes = [{"node_id": str(i), "layer": "power"} for i in range(7100)]
        with patch.object(prv, "_cascade_failure", side_effect=AssertionError("unexpected evaluation")), \
                self.assertRaisesRegex(ValueError, "node and edge budget"):
            prv.nk_percolation(nodes, [], k_max=1)

    def test_timed_comparison_repeats_without_changing_the_circuit(self):
        self.assertEqual(prv.timed_access(), prv.timed_access())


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
