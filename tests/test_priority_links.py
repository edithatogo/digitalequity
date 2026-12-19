# SPDX-License-Identifier: Apache-2.0
"""Fictional interval means. No network access or device observations."""

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import priority_links as check

HEADER = b"INTERVAL_END,'1->2','2->1'\n"
PAIR = {(1, 2), (2, 1)}


class Checks(unittest.TestCase):
    def test_identity_rejects_aliases_and_changed_coordinates(self):
        first = "1->2,a,150,-20,b,151,-21\n"
        second = "2->1,b,151.00,-21,a,150.0,-20\n"
        data = ",".join(check.COLUMNS) + "\n" + first
        self.assertEqual(check.dictionary((data + second).encode()), PAIR)
        for bad in (first, second.replace("151.00", "152.00"), second.replace("2->1", "3->1"),
                    second.replace("150.0", "NaN"), second.replace("2->1", "2->2")):
            with self.assertRaises(ValueError):
                check.dictionary((data + bad).encode())

    def test_end_owns_previous_interval_and_zero_has_no_positive_support(self):
        data = HEADER + (
            b"1/05/2023 0:00,11,12\n1/05/2023 0:15,0,1.2\n"
            b"01/JUN/23 12:00:00.000000000 AM,0,4\n,,\n"
        )
        result, support = check.month(data, "2023-05", PAIR, {})
        self.assertEqual(support, {(2, 1)})
        self.assertEqual(result["missing_ends"], 31 * 96 - 2)
        self.assertEqual(result["outside_ends"], 1)
        self.assertEqual(result["padding_rows"], 1)
        self.assertEqual(result["positive_cells"], 2)
        self.assertEqual(result["zero_cells"], 2)

    def test_ambiguous_inputs_are_refused(self):
        row = b"1/05/2023 0:00,2,1\n"
        for bad in (HEADER.replace(b"2->1", b"1->2") + row, HEADER + row + row,
                    HEADER + b",1,2\n", HEADER + row.replace(b",2", b""),
                    HEADER + row.replace(b"0:00", b"0:07"), HEADER + row.replace(b",2", b",nan"),
                    HEADER + row.replace(b",2", b",-2"), HEADER + row.replace(b",2", b",2.001")):
            with self.assertRaises(ValueError):
                check.month(bad, "2023-05", PAIR, {})

    def test_duplicate_vectors_follow_headers_across_releases(self):
        seen = {}
        check.month(HEADER + b"1/01/2023 0:15,4.1,7\n", "2023-01", PAIR, seen)
        swapped = b"interval_end,'2->1','1->2'\n01/JAN/23 12:15:00.000000000 AM,7,4.10\n"
        check.month(swapped, "2023-02", PAIR, seen)
        self.assertEqual(check.reuse(seen), {"repeated_ends": 1, "matching_ends": 1, "conflicting_ends": 0})
        check.month(swapped.replace(b",7,", b",6,"), "2023-03", PAIR, seen)
        self.assertEqual(check.reuse(seen)["conflicting_ends"], 1)
        self.assertEqual(check.reuse(seen)["matching_ends"], 0)

    def test_recovery_by_labelled_calendar_does_not_pick_conflicts(self):
        seen = {}
        for label, t, seconds in (("2023-05", "1/06/2023 0:00", 1),
                                  ("2023-06", "1/06/2023 0:00", 2),
                                  ("2023-07", "1/05/2023 0:15", 3)):
            check.month(HEADER + f"{t},1,{seconds}\n".encode(), label, PAIR, seen)
        result = check.calendar_support({"2023-05", "2023-06"}, seen)
        self.assertEqual(result["2023-05"], {"observed_ends": 2, "unseen_ends": 31 * 96 - 2,
                                            "conflicting_ends": 1})
        self.assertEqual(result["2023-06"]["observed_ends"], 0)

    def test_calendar_keeps_open_start_and_conflicting_end_out_of_usable_counts(self):
        seen = {}
        check.month(HEADER + b"1/01/2023 0:00,0,2\n1/01/2023 0:15,0,3\n1/02/2023 0:00,0,2\n",
                    "2023-01", PAIR, seen)
        swapped = b"interval_end,'2->1','1->2'\n1/02/2023 0:00,3,2\n"
        check.month(swapped, "2023-02", PAIR, seen)
        check.month(swapped, "2023-03", PAIR, seen)
        calendar = check.calendar_support(["2023-01"], seen)
        result = check.balance(calendar, seen)
        self.assertEqual(result["expected_calendar_ends"], 31 * 96)
        self.assertEqual(result["inside_calendar_ends"], 2)
        self.assertEqual(result["outside_calendar_ends"], 1)
        self.assertEqual(result["unseen_calendar_ends"], 31 * 96 - 2)
        self.assertEqual(result["uncontested_calendar_ends"], 1)
        self.assertEqual(result["conflicting_calendar_ends"], 1)
        self.assertEqual(result["differing_cells"], 2)
        self.assertEqual(result["compared_cells_at_conflicts"], 2)
        self.assertEqual(result["zero_positive_disagreements"], 1)
        self.assertFalse(result["conflict_pooling_permitted"])

    def test_components_are_transitive_and_keep_both_directions(self):
        edges = PAIR | {(3, 2), (3, 5), (7, 8), (8, 7)}
        result = check.compare(edges, edges, edges - {(8, 7)})
        self.assertEqual(result["component_count"], 2)
        self.assertEqual(result["components"]["allocated"]["edges"], [4, 2])
        self.assertEqual(result["components"]["positive"]["edges"], [4, 1])
        self.assertEqual(result["components"]["allocated"]["shared_nodes"], 0)
        self.assertEqual(result["alternating"]["allocated"]["reversed_pairs"], 2)
        self.assertEqual(result["alternating"]["allocated"]["shared_nodes"], 5)

    def test_no_false_holdout_with_one_component(self):
        result = check.compare(PAIR, PAIR, PAIR)
        self.assertEqual(result["components"]["positive"]["edges"], [2, 0])

    def test_clock(self):
        self.assertEqual(check.end_time("28/FEB/23 12:15:00.000000000 PM"), datetime(2023, 2, 28, 12, 15))
        for value in ("29/02/2023 9:00", "1/01/2023 24:00", "01/JAN/23 00:00:00.000000000 PM"):
            with self.assertRaises(ValueError):
                check.end_time(value)

    def test_offline_command_refuses_missing_snapshot_without_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, "-IB", check.__file__, "--offline", "--source-root", folder],
                                    check=False, capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertIn(b"source file unavailable", result.stderr)


if __name__ == "__main__":
    unittest.main()
