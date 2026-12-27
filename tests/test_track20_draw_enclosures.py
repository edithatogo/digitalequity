# SPDX-License-Identifier: Apache-2.0
"""Test the paired game and distribution comparison on invented inputs only."""
import math
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_draw_enclosures as example


class DrawGameChecks(unittest.TestCase):
    def test_known_bounds_from_both_dominant_action_profiles(self):
        for k, row, col, pay in ((333, 0, 3, [2289, 2357, 2633, 2691]),
                                 (529, 3, 0, [2485, 2553, 2437, 2495])):
            with self.subTest(k=k):
                bound = example.control(k)
                self.assertEqual(bound["total_cells"], 16)
                self.assertEqual(bound["retained_cells"], 1)
                self.assertEqual(bound["max_deviation_gain_exact"], "20/1")
                for side, start in zip(("row", "column"), (row, col), strict=True):
                    self.assertEqual(bound["first_action_shares"][side]["lower"], start/4)
                    self.assertEqual(bound["first_action_shares"][side]["upper"], (start+1)/4)
                self.assertEqual([bound["payoffs"][s][lim] for s in ("row", "column")
                                  for lim in ("lower", "upper")], pay)

    def test_both_vertices_and_every_pure_deviation(self):
        for k in (111, 333, 499, 501, 529, 818):
            with self.subTest(k=k):
                row, col = (0, 1) if k > 500 else (1, 0)
                games = example.vertices(k)
                self.assertEqual(len(games), 2)
                for game, step in zip(games, (24, -24), strict=True):
                    u = game["row_payoffs"]
                    v = game["column_payoffs"]
                    self.assertEqual(u[row][col], 2000+k+step)
                    self.assertEqual(u[row][col] + v[row][col], 5000)
                    for index in range(2):
                        self.assertEqual(u[row][index] - u[1-row][index], 80)
                        self.assertEqual(v[index][col] - v[index][1-col], 40)

    def test_invalid_and_tied_shares_stop_before_native_work(self):
        for k in (False, "333", 333., 110, 819, 500):
            with self.subTest(k=k), self.assertRaises(ValueError):
                example.vertices(k)

    def test_corners_cannot_stand_in_for_the_shared_vertex_law(self):
        points = example.checked(333, example.control(333))
        self.assertEqual(points, [(2357, 2643), (2309, 2691), (2289, 2633), (2289, 2691),
                                  (2357, 2633), (2357, 2691)])
        self.assertEqual([sum(p) for p in points], [5000, 5000, 4922, 4980, 4990, 5048])
        for value in (True, 1., 2):
            altered = dict(example.control(333), retained_cells=value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                example.checked(333, altered)
        for key in ("lower", "upper", "lower_exact", "upper_exact"):
            altered = example.control(333)
            altered["payoffs"]["column"][key] = "0/1"
            with self.assertRaises(ValueError):
                example.checked(333, altered)
        with self.assertRaises(ValueError):
            example.checked(333, example.control(334))

    def test_grid_has_exact_directions_even_at_two_ties(self):
        self.assertEqual(example.census(), dict(cases=4242, gains=3637, losses=572, reversals=31, ties=2))
        for k, pos in ((476, 0), (524, 1)):
            points = example.checked(k, example.control(k))
            self.assertEqual(example.direction(k, points[pos]), (0, 0))
            self.assertEqual(points[pos], (2500, 2500))

    def test_held_comparison_stops_before_preparing_games(self):
        engine, callback = Mock(), Mock()
        with patch.object(example.draws, "unpack", return_value=None) as unpack, \
                patch.object(example.draws, "exchange") as exchange:
            self.assertIsNone(example.consume(engine, True, callback))
            unpack.assert_called_once_with(engine, True)
            callback.assert_not_called()
            exchange.assert_not_called()

    def test_pairing_preserves_identities_across_the_same_share(self):
        request = example.query(0, 333, (2357, 2643))
        other = example.query(1, 333, (2357, 2643))
        self.assertNotEqual(example.stamp(request), example.stamp(other))
        self.assertEqual(request["group_weights"], [333, 667])
        self.assertEqual(request["intervention_health"], [2.357, 2.643])
        self.assertEqual(request["baseline_health"], [2.5, 2.5])

    def test_one_step_changes_and_a_different_matched_utility_are_refused(self):
        k, pair = 333, (2357, 2643)
        req = example.query(5, k, pair)
        x, y = req["intervention_health"]
        mean = (333*x + 667*y)/1000
        ede = (x/2.5)**.333 * (y/2.5)**.667 * 2.5
        result = dict(analysis_type="dcea_atkinson_kolm", group_labels=req["group_labels"],
                      group_weights=[.333, .667], atkinson_epsilon=1., kolm_alpha=.1,
                      baseline=dict(mean_health=2.5, atkinson_edeh=2.5, atkinson_inequality_index=0.),
                      intervention=dict(mean_health=mean, atkinson_edeh=ede, atkinson_inequality_index=1-ede/mean),
                      delta_mean_health=mean-2.5, delta_atkinson_edeh=ede-2.5,
                      delta_atkinson_equity=(ede-2.5) - (mean-2.5))
        self.assertEqual(example.compare(req, result, k, pair), (1, 1))
        for field in ("delta_mean_health", "delta_atkinson_edeh", "delta_atkinson_equity"):
            new = math.nextafter(result[field], math.inf)
            with self.subTest(field=field), self.assertRaises(ValueError):
                example.compare(req, result | {field: new}, k, pair)
        other = example.query(5, k, (2309, 2691))
        with self.assertRaises(ValueError):
            example.compare(other, result, k, (2309, 2691))
        changed = deepcopy(result)
        changed["group_labels"].reverse()
        with self.assertRaises(ValueError):
            example.compare(req, changed, k, pair)


if __name__ == "__main__":
    unittest.main()
