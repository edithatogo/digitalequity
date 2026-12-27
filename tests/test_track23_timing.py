# SPDX-License-Identifier: Apache-2.0
"""Tests for the closed two-study timing calculation."""
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import verify_track23_timing as timing
from frontier import percolation_robust_voi as decision


def example(scores=(160, 576, 608, 1024), gains=("0", "16", "64")):
    study = dict(prior=[1]*4, payoffs=[[512, n] for n in scores],
                 signals=[[[3, 1], [3, 1], [1, 3], [1, 3]], [[1, 0], [0, 1], [1, 0], [0, 1]]],
                 costs=[8, 16], rate_bps=500)
    return dict(study=study, reference=decision.sequential_evsi(**study),
                voiage_gross=[dict(evsi=str(n)) for n in gains])


PV = {(0, 0): F(0), (8, 0): F(8), (8, 8): F(328, 21), (8, 16): F(488, 21), (0, 0, 1): F(400, 441)}


class TestTiming(unittest.TestCase):
    def test_choice_is_best_over_all_possible_trees(self):
        record = timing.compare_case(example(), PV)
        self.assertEqual(record["policies"], 38)
        self.assertEqual(record["cost_counts"], [2, 4, 16, 16])
        self.assertEqual(record["best_net"], "5704/147")
        self.assertEqual(record["best_fixed"], "15352/441")
        self.assertEqual(record["chosen_charges"], [8, 8])
        self.assertEqual(record["gain_over_fixed"], "1760/441")

    def test_no_purchase_beats_every_charged_policy_in_the_second_game(self):
        case = example((373, 636, 697, 960), ("0", "0", "29/2"))
        record = timing.compare_case(case, PV)
        self.assertEqual(record["policies"], 38)
        for key in ("best_net", "best_fixed", "gain_over_fixed"):
            self.assertEqual(record[key], "0")
        self.assertEqual(record["chosen_charges"], [0, 0])
        self.assertEqual(record["best_paid"], "-1088/441")
        self.assertEqual(record["cost_counts"], [2, 4, 16, 16])

    def test_preserve_time_and_provider_agreement(self):
        for schedule in PV:
            with self.subTest(schedule=schedule), self.assertRaises(ValueError):
                timing.compare_case(example(), PV | {schedule: PV[schedule] + F(1, 10**10)})
        for path, bad in ((("reference", "adaptive", "tree", "children", 1, "action"), 0),
                          (("reference", "adaptive", "tree", "mass"), "0"),
                          (("reference", "adaptive", "evsi"), "61"),
                          (("reference", "fixed", 2, "net_pv"), "0"),
                          (("voiage_gross", 1, "evsi"), "17"),
                          (("study", "rate_bps"), 499),
                          (("study", "costs", 1), 15),
                          (("study", "prior", 0), True),
                          (("study", "signals", 0, 0, 0), 4),
                          (("study", "payoffs", 2, 1), 607),
                          (("reference", "adaptive", "tree", "children", 1, "action"), True),
                          (("reference", "fixed", 1, "studies"), True),
                          (("reference", "adaptive", "tree", "children", 1, "mass"), "1"),
                          (("reference", "evpi"), "66")):
            obj = deepcopy(example())
            current = obj
            for key in path[:-1]:
                current = current[key]
            current[path[-1]] = bad
            with self.subTest(path=path), self.assertRaises(ValueError):
                timing.compare_case(obj, PV)

    def test_charge_and_horizon_prices_must_be_exact_and_complete(self):
        for stream in PV:
            missing = {k: v for k, v in PV.items() if k != stream}
            for bad in (missing, PV | {stream: float(PV[stream])}, PV | {(0,): F(0)}):
                with self.assertRaises(ValueError):
                    timing.compare_case(example(), bad)

    def test_read_the_rational_pair_even_when_the_display_is_a_fraction(self):
        reports = [
            dict(present_value_rational=dict(numerator=str(v.numerator), denominator=str(v.denominator)),
                 present_value_exact=str(v)) for v in PV.values()]
        self.assertEqual(reports[2]["present_value_exact"], "328/21")
        with patch.object(timing.dapane, "discount_cash_flows", side_effect=reports):
            self.assertEqual(timing.prices(), PV)
        for key, value in (("present_value_exact", "15.61904762"),
                           ("present_value_exact", "656/42"),
                           ("present_value_rational", "328/21"),
                           ("present_value_rational", dict(numerator="656", denominator="42")),
                           ("present_value_rational", dict(numerator="328", denominator="0")),
                           ("present_value_rational", dict(numerator="329", denominator="21"))):
            changed = deepcopy(reports)
            changed[2][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError), \
                    patch.object(timing.dapane, "discount_cash_flows", side_effect=changed):
                timing.prices()

    def test_inputs_must_be_the_recorded_games(self):
        for raw in (b"", b"{}", b'{"synthetic":true}', b"0"*timing.SIZE, b"0"*(timing.SIZE+1)):
            with self.assertRaises(ValueError):
                timing.inputs(raw)


if __name__ == "__main__":
    unittest.main()
