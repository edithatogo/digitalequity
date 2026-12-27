# SPDX-License-Identifier: Apache-2.0
"""Known values for the locked, invented one-project decision."""

from fractions import Fraction
import itertools
import math
import sys
import unittest

sys.path.insert(0, ".")
from tools import study03_thresholds as project


class InvestmentTests(unittest.TestCase):
    def test_folds_separate_states_and_retain_each_conditional_mean(self):
        full = list(itertools.product((2, 4, 8, 10), (1, 3), (180000, 300000, 500000, 620000)))
        self.assertCountEqual(project.STATES, full)
        for fold in (project.STATES[::2], project.STATES[1::2]):
            self.assertEqual(len(fold), 16)
            for axis in range(3):
                for level in {s[axis] for s in full}:
                    for frame in (fold, full):
                        group = [s for s in frame if s[axis] == level]
                        # Both terms are balanced even conditional on a price.
                        self.assertEqual(sum(u * e for u, e, _ in group),
                                         len(group) * (level * 2, level * 6, 12)[axis])
                        self.assertEqual(sum(c for _, _, c in group),
                                         len(group) * (level if axis == 2 else 400000))

    def test_thresholds_regret_and_exact_partial_values(self):
        expected = (
            (-408000, -8000, 0, 0, 0, 0),
            (-208000, -16000, 0, 0, 0, 0),
            (-210000, 190000, 27031.25, 0, 0, 2500),
            (-10000, 380000, 70625, 47500, 47500, 35000),
            (0, 400000, 149687.5, 105000, 105000, 80000),
            (200000, 800000, 36875, 20000, 5000, 0),
            (420000, 820000, 67500, 35000, 0, 0),
            (620000, 1640000, 12500, 0, 0, 0),
            (3780000, 4180000, 0, 0, 0, 0),
            (3980000, 8360000, 0, 0, 0, 0),
        )
        rows = list(itertools.product((1000, 17500, 35000, 70000, 350000), (0, 50)))
        self.assertEqual(tuple(rows), project.CASES)
        for (value, recovery), target in zip(rows, expected, strict=True):
            result = project.evaluate(value, recovery)
            self.assertEqual((result["net_benefit"], result["break_even_price"], result["evpi"],
                              *(result["evppi"][k] for k in ("uptake", "effect", "cost"))), target)
            self.assertEqual(result["mean_regret"], target[2])
            self.assertEqual(result["action"], "build" if target[0] > 0 else "trajectory")
            self.assertIsNone(result["evsi"])
            self.assertIsNone(result["net_benefit_of_sampling"])
            self.assertFalse(result["empirical_estimate"])
            self.assertFalse(result["publication_authorised"])

    def test_cost_cash_and_terminal_value_do_not_overlap(self):
        for price in (180000, 300000, 500000, 620000):
            money = project.costs(price)
            self.assertEqual(money["resource_cost"], price + 20000)
            self.assertEqual(money["commonwealth"], price // 2)
            self.assertEqual(money["state"], price // 4)
            self.assertEqual(money["operator"], price // 4 + 20000)
            self.assertEqual(sum(money[k] for k in ("commonwealth", "state", "operator")),
                             money["resource_cost"])
            self.assertEqual(project.evaluate(35000, 50)["net_benefit"], 200000)

    def test_equal_information_value_can_hide_a_different_tie_choice(self):
        import verify_study03_investment as check

        self.assertEqual(check.RIDGE, 1e-6)
        # Symmetric standardised levels. The exact conditional mean is linear
        # in each input. Ridge leaves the intercept alone, shrinks the slope,
        # and gives zero to the square. Each training fold has 16 rows.
        shrinkage = Fraction(16, 1) / (16 + Fraction(str(check.RIDGE)))
        departures = []
        for value, recovery in project.CASES:
            gains = project.increments(value, recovery)
            average = Fraction(sum(gains), 32)
            for axis in range(3):
                actions = check.group_actions(gains, axis)
                self.assertEqual(len(actions), 32)
                for state, actual, delta in zip(project.STATES, actions, gains, strict=True):
                    u, e, price = state
                    points = (2 * u, 6 * e, 12)[axis]
                    capital = price if axis == 2 else 400000
                    conditional = points * value - 20000 - capital * (100 - recovery) // 100
                    self.assertIs(actual, conditional > 0)
                    fitted = average + (conditional - average) * shrinkage
                    if (fitted > 0) != actual:
                        self.assertEqual((value, recovery, axis, e), (70000, 0, 1, 1))
                        self.assertEqual(conditional, 0)
                        self.assertEqual(fitted, Fraction(420000, 16000001))
                        departures.append(delta)
        self.assertEqual(len(departures), 16)
        self.assertEqual(sum(departures), 0)

    def test_raw_holdout_and_provider_checks(self):
        import verify_study03_investment as check

        target = project.evaluate(35000, 0)
        response = {
            "analysis_type": "blocker_bounty_voi", "value_estimation_method": check.METHOD,
            "n_folds": 2, "n_samples": 32, "strategy_names": ["trajectory", "build"],
            "expected_net_benefit_by_strategy": {"trajectory": 0., "build": 0.},
            "current_optimal_strategy": "trajectory", "evpi_per_decision": 149687.5,
            "evpi_population": 149687.5, "population": 1., "discount_rate": 0.,
            "time_horizon_years": 1., "annuity_factor": 1.,
            "top_blocker_gate_id": "effect",
            "blocker_bounty_table": [
                dict(gate_id=k, parameters=[k], evppi_per_decision=v, evppi_population=v,
                     expected_evppi_capture_fraction=0., study_cost=0., bounty_rank=rank,
                     heuristic_benefit_cost_ratio=None, heuristic_enbs=0.,
                     heuristic_study_value_population=0., positive_heuristic_enbs=False, metadata={})
                for rank, (k, v) in enumerate((("effect", 105000.), ("uptake", 105000.), ("cost", 80000.)), 1)],
        }
        for value, recovery in project.CASES:
            gains = project.increments(value, recovery)
            self.assertEqual(check.holdout(gains), project.evaluate(value, recovery)["evppi"])
        check.compare(response, target)
        for key, bad in (("evpi_population", math.nan), ("evpi_per_decision", math.inf),
                         ("current_optimal_strategy", "build"), ("discount_rate", False),
                         ("n_samples", 16), ("n_folds", 3), ("strategy_names", ["build", "trajectory"]),
                         ("expected_net_benefit_by_strategy", {"trajectory": 0., "build": -0.1})):
            with self.assertRaises(ValueError):
                check.compare({**response, key: bad}, target)
        rows = response["blocker_bounty_table"]
        for key, bad in (("top_blocker_gate_id", "uptake"), ("evsi_population", 0.),
                         ("scientific_admission", True), ("enbs", 1.)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                check.compare({**response, key: bad}, target)
        for key, bad in (("evppi_per_decision", math.nan), ("evppi_population", -1),
                         ("gate_id", "uptake"), ("parameters", ["uptake"]),
                         ("expected_evppi_capture_fraction", 0.1), ("study_cost", False),
                         ("heuristic_benefit_cost_ratio", 0.), ("heuristic_enbs", 0.01),
                         ("heuristic_study_value_population", 1.), ("positive_heuristic_enbs", 0),
                         ("bounty_rank", True), ("metadata", {"unreviewed": True}),
                         ("evsi_per_decision", 0.0)):
            changed = [{**rows[0], key: bad}, *rows[1:]]
            with self.subTest(row=key), self.assertRaises(ValueError):
                check.compare({**response, "blocker_bounty_table": changed}, target)
        for changed in ([rows[1], rows[0], rows[2]], [rows[0], rows[0], rows[2]],
                        [{k: v for k, v in rows[0].items() if k != "heuristic_benefit_cost_ratio"}, *rows[1:]]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                check.compare({**response, "blocker_bounty_table": changed}, target)
        with self.assertRaises(ValueError):
            check.compare({**response, "blocker_bounty_table": rows + rows[:1]}, target)

    def test_refuse_other_inputs_and_missing_or_nonfinite_values(self):
        for bad in (None, 0, True, -1, 35000.0, "35000", math.inf, math.nan, Fraction(35000)):
            with self.assertRaises(ValueError):
                project.evaluate(bad, 0)
        for bad in (None, 1, False, 100, 50.0, -50, "50", math.inf, math.nan):
            with self.assertRaises(ValueError):
                project.evaluate(35000, bad)
        for bad in (None, 0, True, -1, 180000.0, math.inf, math.nan, 400000):
            with self.assertRaises(ValueError):
                project.costs(bad)
