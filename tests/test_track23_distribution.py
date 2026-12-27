# SPDX-License-Identifier: Apache-2.0
"""Independent hand calculations on invented paired draws only."""
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track23_distribution as study


class Distribution(unittest.TestCase):
    def test_health_displacement_and_money_have_different_bases(self):
        cases = study.cases(study.CELLS, study.Cost(20000, 25000))
        self.assertEqual(len(cases), 16)
        x = cases["context", "fixture", 0]
        self.assertEqual(x.sizes, (60, 40))
        self.assertEqual(x.base, (F(2, 5), F(4, 5)))
        self.assertEqual(x.gross, (F(-2, 5), F(22, 5)))
        self.assertEqual(x.net, (-2, 4))
        self.assertEqual(x.after, (F(11, 30), F(9, 10)))
        self.assertEqual(x.value, 15000)
        self.assertEqual(cases["context", "population", 0].net, (F(-8, 5), F(18, 5)))
        for partition in ("context", "remoteness"):
            for scheme in ("fixture", "population"):
                rows = [cases[partition, scheme, i] for i in range(4)]
                self.assertEqual([sum(r.net) for r in rows], [2, 2, -1, 0])
                self.assertEqual([r.value for r in rows], [15000, 15000, -30000, -15000])
        changed = study.cases(study.CELLS, study.Cost(20000, 26000))
        self.assertEqual(changed["context", "fixture", 0], x._replace(value=14000))

    def test_hold_one_cell_withholds_all_overlapping_margins(self):
        cells = study.CELLS
        for i in range(4):
            for field in ("protected", "suppressed"):
                held = list(cells)
                held[i] = held[i]._replace(**{field: True})
                self.assertIsNone(study.cases(tuple(held), study.Cost(20000, 25000)))

    def test_invalid_support_or_nonpositive_health_stops_both_comparisons(self):
        a, *rest = study.CELLS
        for altered in (a._replace(size=0), a._replace(size=True), a._replace(health=0),
                        a._replace(suppressed=0), a._replace(share=1),
                        a._replace(tenths=(1, 2, 3)), a._replace(tenths=(-500, 0, 0, 0)),
                        a._replace(tenths=(0, 0, True, 0)), rest[0]):
            with self.subTest(changed=altered), self.assertRaises(ValueError):
                study.cases((altered, *rest), study.Cost(20000, 25000))
        for costs in (study.Cost(-1, 3), study.Cost(20000., 25000), study.Cost(0, False)):
            with self.assertRaises(ValueError):
                study.cases(study.CELLS, costs)

    def test_displaced_group_health_cannot_be_hidden_by_aggregation(self):
        cell, *rest = study.CELLS
        bad = cell._replace(tenths=(-118, 0, 0, 0))
        with self.assertRaises(ValueError):
            study.cases((bad, *rest), study.Cost(20000, 25000))

    def test_zero_geometric_and_harmonic_anchors_and_reversal(self):
        cases = study.cases(study.CELLS, study.Cost(20000, 25000))
        x = cases["context", "fixture", 0]
        self.assertEqual(study.equivalent(x.sizes, x.base, 0), study.Decimal("0.56"))
        h = study.equivalent(x.sizes, x.base, 2)
        self.assertEqual(h, study.Decimal("0.5"))
        g = study.equivalent(x.sizes, x.base, 1)
        self.assertAlmostEqual(float(g), (0.4**3 * 0.8**2)**0.2, places=14)
        self.assertGreater(study.equivalent(x.sizes, x.after, 0), study.Decimal("0.56"))
        self.assertLess(study.equivalent(x.sizes, x.after, 1), g)
        self.assertLess(study.equivalent(x.sizes, x.after, 2), h)
        for aversion in (0, 1, 2):
            y = cases["remoteness", "population", 0]
            self.assertEqual(study.equivalent(y.sizes, y.base, aversion), study.Decimal("0.56"))
        with self.assertRaises(ValueError):
            study.equivalent(x.sizes, x.after, True)

    def test_provider_replies_must_preserve_both_arms_and_the_paired_delta(self):
        x = study.cases(study.CELLS, study.Cost(20000, 25000))["context", "fixture", 0]
        response = dict(analysis_type="dcea_atkinson_kolm", group_labels=["a", "b"],
                        group_weights=[0.6, 0.4], atkinson_epsilon=0., kolm_alpha=0.1,
                        baseline=dict(mean_health=.56, atkinson_edeh=.56, atkinson_inequality_index=0.),
                        intervention=dict(mean_health=.58, atkinson_edeh=.58, atkinson_inequality_index=0.),
                        delta_mean_health=.58-.56, delta_atkinson_edeh=.58-.56, delta_atkinson_equity=0.)
        self.assertEqual(study.check(response, "context", x, 0), study.Decimal("0.02"))
        # The published decimal 0.02 and the actual subtraction differ by
        # a few floating-point steps. Verify the subtraction before rounding.
        self.assertNotEqual(.58-.56, .02)
        for key, value in (("delta_atkinson_edeh", .02), ("delta_mean_health", .02),
                           ("delta_atkinson_equity", 1e-16),
                           ("group_weights", [.4,.6]), ("group_labels", ["b","a"]),
                           ("atkinson_epsilon", False), ("delta_atkinson_edeh", 0.),
                           ("delta_atkinson_equity", float("nan")), ("baseline", response["intervention"])):
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.check({**response, key: value}, "context", x, 0)

    def test_held_cells_stop_before_any_native_processing(self):
        for i in range(4):
            for field in ("protected", "suppressed"):
                cells = list(study.CELLS)
                cells[i] = cells[i]._replace(**{field: True})
                with patch.object(study, "CELLS", tuple(cells)), patch.object(study, "costs") as costs:
                    with self.assertRaisesRegex(ValueError, "held synthetic frame"):
                        study.replay(self.fail)
                    costs.assert_not_called()

    def test_relabelled_result_cannot_change_the_paired_draw(self):
        a = study.cases(study.CELLS, study.Cost(20000, 25000))
        # Draws 0 and 1 have the same total increment and different distributions.
        first, other = (a["context", "fixture", draw] for draw in (0, 1))
        self.assertEqual(sum(first.net), sum(other.net))
        self.assertNotEqual(first.after, other.after)
        with self.assertRaisesRegex(ValueError, "different paired metric"):
            study.check(dict(analysis_type="dcea_atkinson_kolm", group_labels=["a", "b"],
                             group_weights=[.6, .4], atkinson_epsilon=2., kolm_alpha=.1,
                             baseline={"mean_health": .56, "atkinson_edeh": .5,
                                       "atkinson_inequality_index": 1 - .5 / .56},
                             intervention={"mean_health": .58,
                                           "atkinson_edeh": float(study.equivalent(other.sizes, other.after, 2))}),
                        "context", first, 2)

    def test_preference_requires_the_entire_finite_paired_grid(self):
        d = study.Decimal
        for bad in ([], [d(1)], [d(0)] * 4, [d(1), d(0), d("Infinity")], [d(1), True, d(0)]):
            with self.subTest(draw=bad), self.assertRaises(ValueError):
                study.preference(bad)


    def test_all_cell_orders_and_all_protected_permutations(self):
        from itertools import permutations

        cost = study.Cost(20000, 25000)
        control = study.cases(study.CELLS, cost)
        refused = 0
        for cells in permutations(study.CELLS):
            self.assertEqual(study.cases(cells, cost), control)
            for i in range(4):
                for tag in ("protected", "suppressed"):
                    held = list(cells)
                    held[i] = held[i]._replace(**{tag: True})
                    self.assertIsNone(study.cases(tuple(held), cost))
                    refused += 1
        self.assertEqual(refused, 192)

    def test_committed_grid_and_net_losses(self):
        rows = study.cases(study.CELLS, study.Cost(20000, 25000))
        grid = study.queries(rows)
        self.assertEqual(len(grid), 48)
        self.assertEqual(study.provider.digest(grid),
                         "9bf2e390d1fdaa448a2dbd25f45f321c8d5646c0abd9022900ec78f4d1c01b1a")
        self.assertEqual(grid[0]["group_weights"], [60, 40])
        self.assertEqual(grid[-1]["group_weights"], [50, 50])
        self.assertEqual(grid[1]["atkinson_epsilon"], 1.0)
        self.assertEqual(grid[-1]["atkinson_epsilon"], 2.0)

    def test_failed_intervention_is_not_rescued_by_the_other_partition(self):
        # Positive before any displacement. The assigned 0.6 loss
        # makes health zero in cell a,x, hidden by either aggregation.
        first, *rest = study.CELLS
        altered = first._replace(tenths=(-114, 0, 0, 0))
        with self.assertRaisesRegex(ValueError, "nonpositive cell"):
            study.cases((altered, *rest), study.Cost(20000, 25000))

    def test_resources_exclude_both_transfers(self):
        payload = study.request()
        self.assertEqual(len(payload["quotes"]), 2)
        self.assertEqual({r["kind"] for r in payload["usage"]}, {"resource_use"})
        self.assertEqual([r["attribution_object_id"] for r in payload["usage"]], ["health", "project"])
        prices = {q["id"]: F(q["amount"]) / F(q["per_quantity"]) for q in payload["quotes"]}
        self.assertEqual([prices[r["quote_id"]] * F(r["quantity"]) for r in payload["usage"]],
                         [20000, 25000])

    def test_aggregate_reversal_uses_the_paired_differences(self):
        changes = [(study.Decimal("0.02"), study.Decimal("-0.01"), study.Decimal("-0.02")),
                   (study.Decimal("-0.01"), study.Decimal("0.01"), study.Decimal("0.01"))]
        result = study.preference([sum(col)/2 for col in zip(*changes, strict=True)])
        self.assertEqual(result["direction"], [1, 0, -1])
        self.assertEqual(result["reversals"], [2])
        self.assertEqual(study.preference([study.Decimal(0), *changes[0][1:]])["reversals"], [])


if __name__ == "__main__":
    unittest.main()
