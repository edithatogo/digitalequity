# SPDX-License-Identifier: Apache-2.0
"""Study 02 arithmetic only, using invented areas."""
from fractions import Fraction as F
from itertools import product
import unittest
from unittest.mock import patch

from tools import study02_joint_barriers as access


def year(*row):
    return dict.fromkeys(range(1, 13), row)


class TravelTests(unittest.TestCase):
    def test_travel_bins_are_right_closed_and_unreachable_counts_as_distant(self):
        frame = year(100, 60, 20, 5, 8, 7)
        self.assertEqual(access.physical(frame, 20, 40), (True, 1200))
        self.assertEqual(access.physical(frame, 30, 20), (True, 1200))
        self.assertEqual(access.physical(frame, 45, 20), (False, 1200))
        self.assertEqual(access.physical(frame, 45, 15), (True, 1200))
        self.assertEqual(access.physical(year(40, 0, 0, 0, 0, 40), 30, 20), (True, 480))

    def test_brackets_agree_with_every_allocation_of_unknown_time(self):
        for near, far, unknown in product(range(6), repeat=3):
            total = near + far + unknown
            for share in (10, 20, 30):
                flags = {F(far + u, total) >= F(share, 100) for u in range(unknown + 1)} if total else set()
                expected = next(iter(flags)) if len(flags) == 1 else None
                actual, weight = access.physical(year(total, near, 0, 0, far, 0), 30, share)
                self.assertIs(actual, expected)
                self.assertEqual(weight, 12 * total)

    def test_missing_inconsistent_and_zero_months_are_distinct(self):
        frame = year(0, 0, 0, 0, 0, 0)
        self.assertEqual(access.physical(frame, 30, 20), (None, 0))
        frame[2] = (10, 8, 0, 0, 2, 0)
        self.assertEqual(access.physical(frame, 30, 20), (True, 10))
        frame[7] = (90, 90, 0, 0, 0, 0)
        self.assertEqual(access.physical(frame, 30, 20), (False, 100))
        for invalid in (None, False, -1, 9, 10.0):
            changed = {**frame, 2: (invalid, 8, 0, 0, 2, 0)}
            self.assertEqual(access.physical(changed, 30, 20), (None, None))
        for counts in ((0, False, 0, 0, 0, 0), (0, -1, 1, 0, 0, 0), (3, 1), (2, 1.5, 0, 0, 0, 0)):
            self.assertEqual(access.physical({**frame, 3: counts}, 30, 20), (None, None))
        del frame[5]
        self.assertEqual(access.physical(frame, 30, 20), (None, None))
        frame[13] = (0, 0, 0, 0, 0, 0)
        self.assertEqual(access.physical(frame, 30, 20), (None, None))


class PairingTests(unittest.TestCase):
    def test_type_seven_skips_missing_requires_variation_and_keeps_ties_low_risk(self):
        self.assertEqual(access.cut([10, 20, 30, 40, None], 25), F(35, 2))
        self.assertEqual(access.cut([90, 10, None], 33), F(182, 5))
        for scores in ([], [None], [5], [5, 5, None]):
            self.assertIsNone(access.cut(scores, 25))
        for value in (False, -1, 101, "40", float("nan"), 9.9):
            with self.subTest(value=value), self.assertRaises(ValueError):
                access.cut([value, 5, 7], 20)
        self.assertIs(access.digital(30, F(30)), False)
        self.assertIs(access.digital(0, F(1)), True)
        self.assertIsNone(access.digital(None, F(1)))
        self.assertIsNone(access.digital(0, None))

    def test_seven_definitions_use_separate_available_and_common_base_populations(self):
        report = access.illustration()
        for area in ("region", "national"):
            for measure in ("access", "affordability", "ability"):
                rows = report[area][measure]
                self.assertEqual(len(rows), 7)
                self.assertEqual(len({r["common"]["areas"]["denominator"] for r in rows}), 1)
                for row in rows:
                    self.assertLessEqual(row["common"]["areas"]["denominator"],
                                         row["available"]["areas"]["denominator"])
                    for mode, unit in product(("common", "available"), ("areas", "resident_months")):
                        cell = row[mode][unit]
                        if cell["shares"] is not None:
                            self.assertEqual(sum(cell["shares"].values()), 1)
                            for group, count in cell["counts"].items():
                                self.assertEqual(cell["shares"][group], F(count, cell["denominator"]))

        base = report["region"]["access"][0]
        self.assertEqual(base["available"]["areas"]["counts"],
                         dict(dual=1, physical_only=1, digital_only=1, neither=0))
        self.assertEqual(base["available"]["resident_months"]["denominator"], 4200)
        self.assertEqual(base["common"]["areas"]["denominator"], 2)
        self.assertEqual(base["bounds"]["areas"], (F(1, 4), F(1, 2)))
        self.assertEqual(base["bounds"]["resident_months"], (F(2, 9), F(4, 9)))
        national = report["national"]["access"][0]
        self.assertEqual(national["available"]["areas"]["denominator"], 6)
        self.assertEqual(national["common"]["areas"]["denominator"], 5)
        self.assertEqual(national["bounds"]["areas"], (F(1, 10), F(1, 2)))
        self.assertIsNone(national["bounds"]["resident_months"])
        self.assertEqual([report["national"][key][0]["cut"] for key in ("access", "affordability", "ability")],
                         [30, 15, 40])

    def test_full_frame_keeps_the_unreduced_resident_month_denominator(self):
        report = access.illustration()
        for dimension in ("access", "affordability", "ability"):
            for row in report["region"][dimension]:
                den = 12 * (100 + 50 + 100 + 200)
                self.assertEqual(row["eligible_resident_months"], den)
                avail = row["available"]["resident_months"]
                missing = den - avail["denominator"]
                self.assertEqual(row["unresolved_resident_months"], missing)
                lo, hi = row["bounds"]["resident_months"]
                self.assertEqual(lo * den, avail["counts"]["dual"])
                self.assertEqual((hi - lo) * den, missing)
            for row in report["national"][dimension]:
                self.assertIsNone(row["eligible_resident_months"])
                self.assertIsNone(row["unresolved_resident_months"])
                self.assertIsNone(row["bounds"]["resident_months"])
                self.assertGreater(row["available"]["resident_months"]["denominator"], 0)
        main = report["region"]["access"][0]
        self.assertEqual(main["unresolved_resident_months"], 1_200)
        self.assertEqual(main["available"]["resident_months"]["denominator"], 4_200)
        self.assertEqual(main["common"]["resident_months"]["denominator"], 3_600)

    def test_bounds_keep_all_unresolved_even_if_one_barrier_is_known_low(self):
        labels = [(False, None, 2), (None, False, 3), (True, True, 5)]
        self.assertEqual(access.bounds(labels), {"areas": (F(1, 3), F(1)), "resident_months": (F(1, 2), F(1))})
        self.assertEqual(access.bounds([]), {"areas": None, "resident_months": None})
        self.assertIsNone(access.bounds([(False, False, 0)])["resident_months"])
        self.assertIsNone(access.paired([])["areas"]["shares"])
        self.assertIsNone(access.paired([(True, False, 0)])["resident_months"]["shares"])
        self.assertIsNone(access.paired([(True, True, None)])["resident_months"]["shares"])

    def test_views_require_exact_indicator_types_and_finite_resident_weights(self):
        for fun in (access.paired, access.bounds):
            for label in ((1, True, 3), (False, "unknown", 1), (False, None, -1),
                          (True, True, 1.5), (True, False, False)):
                with self.subTest(label=label, function=fun.__name__), self.assertRaises(ValueError):
                    fun([label])
            self.assertEqual(fun(iter([(True, True, 1)])), fun([(True, True, 1)]))
        with self.assertRaises(ValueError):
            access.digital(False, F(1))

    def test_sensitivity_is_one_change_at_a_time_with_a_fixed_reference(self):
        expected = [(30, 20, 25), (20, 20, 25), (45, 20, 25), (30, 10, 25),
                    (30, 30, 25), (30, 20, 20), (30, 20, 33)]
        report = access.illustration()
        self.assertIs(report["public_promotion_hold"], True)
        self.assertIs(report["real_data_executed"], False)
        self.assertEqual(report["track_11_causal_status"], "not_estimable")
        self.assertEqual(report["track_11_economic_status"], "not_estimable")
        for key in ("access", "affordability", "ability"):
            regional = report["region"][key]
            full = report["national"][key]
            self.assertEqual([r["cut"] for r in regional], [r["cut"] for r in full])
            self.assertEqual([(r["minutes"], r["percent"], r["percentile"]) for r in full], expected)
            for rows, n in ((regional, 4), (full, 10)):
                for row in rows:
                    self.assertEqual(row["eligible"], n)
                    self.assertEqual(row["unresolved"] + row["available"]["areas"]["denominator"], n)

    def test_reference_disagreement_withdraws_the_whole_comparison_and_keeps_the_holds(self):
        report = access.illustration()
        self.assertEqual(report["epistemic_class"], "modelled_scenario")
        for k in ("real_data_executed", "source_admission", "care_approval", "publication_authorised"):
            self.assertIs(report[k], False)
        for k in ("connectivity", "appointment_availability", "empirical_estimate"):
            self.assertIsNone(report[k])
        with patch.object(access, "cut", return_value=F(31)), self.assertRaises(ValueError):
            access.illustration()


if __name__ == "__main__":
    unittest.main()
