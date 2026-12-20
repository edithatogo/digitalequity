# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for the RoGS GP supply reconciliation."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import rogs_gp as gp


class WorkforceChecks(unittest.TestCase):
    def test_preserve_different_rounding_precisions(self):
        # A regional rate may be based on an unrounded FTE that was then displayed
        # as a whole number. A tolerance on the displayed rate alone would fail.
        self.assertEqual(gp.check_rate(2, 74.1, 3240), "compatible")
        self.assertEqual(gp.check_rate(2, 74.1, 3240, 2.4), "compatible")
        self.assertEqual(gp.check_rate(2, 74.1, 3240, 2.2), "inconsistent")
        self.assertEqual(gp.check_rate(2, 93.0, 3240), "inconsistent")
        self.assertEqual(gp.check_rate(0, 0, 800), "compatible")

    def test_refuse_rounded_counts_with_wrong_units_or_markers(self):
        for triple in ((1.5, 75, 2000), (1, 50, 0), (1, 50.01, 2000), (1, 50, 2000.5),
                       (False, 0, 1000), (0, False, 1000), (0, 0, True), (1, math.inf, 1000),
                       (1, math.nan, 1000), (None, 50, 1000), ("..", "..", ".."),
                       (-1, 20, 1000), (1, -20, 1000), (1, 50, 2000, False), (1, 50, 2000, 1.05)):
            with self.subTest(triple=triple), self.assertRaises(ValueError):
                gp.check_rate(*triple)

    def test_structural_absence_and_zero_are_distinct(self):
        self.assertEqual(gp.region("Vic", "Very remote", "..", "..", ".."), "not_applicable")
        self.assertEqual(gp.region("ACT", "Inner regional", 0, 0, 800), "compatible")
        self.assertEqual(gp.region("Qld", "Very remote", 20, 10, 10000), "inconsistent")
        for values in (("Vic", "Very remote", 0, 0, 800), ("Vic", "Remote", "..", "..", ".."),
                       ("NT", "Inner regional", "..", "..", 0), ("Qld", "Remote", "..", 100, 800),
                       ("Qld", "All areas", 0, 0, 800), ("Unknown", "Remote", 0, 0, 800)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                gp.region(*values)

    def test_do_not_repair_unreconciled_headcounts(self):
        self.assertEqual(gp.headcounts([10] * 8 + [80]), "reconciled")
        self.assertEqual(gp.headcounts([10] * 8 + [81]), "hold_unreconciled")
        for row in ([10] * 7 + [70], [10] * 7 + [True, 71], [None] * 8 + [80],
                    [10] * 7 + [0.5, 70.5], [10] * 7 + [-1, 69]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                gp.headcounts(row)

    def test_nested_rate_labels_use_column_d(self):
        row = [None] * 12
        row[3], row[11] = "Remote", "rate"
        gp.labelled(row, "Remote", "rate", column=3)
        with self.assertRaises(ValueError):
            gp.labelled(row, "Remote", "rate")
        with self.assertRaises(ValueError):
            gp.labelled(row, "Remote", "no.", column=3)

    def test_no_interchange_of_erp_bases(self):
        plan = gp.addresses(2023)
        self.assertEqual(plan["headcount"], 6)
        self.assertEqual(plan["fte"], 18)
        self.assertEqual(plan["fte_tenth"], 56)
        self.assertEqual(plan["rate"], 30)
        self.assertEqual(plan["state_erp"], 136)
        self.assertEqual(plan["region"], 19)
        self.assertEqual(plan["region_erp"], 23)
        for year in (2025, 2019, "2024", 2024.0):
            with self.assertRaises(ValueError):
                gp.addresses(year)


if __name__ == "__main__":
    unittest.main()
