# SPDX-License-Identifier: Apache-2.0
"""Synthetic source defects; no real radio observations in routine tests."""

import csv
from io import StringIO
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.cci_measurements import inventory, rssi_sheet, uplink, downlink


def sheet():
    rows = []
    for radio in ("X310", "B210", "N310"):
        heading = [""] * 50
        heading[0] = "USRP " + radio
        rows.append(heading)
        scenarios = [""] * 50
        for j in range(4):
            scenarios[j * 13] = "Scenario " + str(j + 1)
        rows.append(scenarios)
        for distance in (20, 60, 100):
            context, labels, values = ([""] * 50 for _ in range(3))
            for j in range(4):
                start = j * 13
                context[start] = f"{distance} Feet"
                labels[start:start + 11] = ["DL/UL"] + [f"Trial {n}" for n in range(1, 6)] * 2
                values[start:start + 11] = ["RSSI"] + ["-80"] * 10
            rows.extend((context, labels, values))
        if radio != "N310":
            rows.extend([[""] * 50, [""] * 50])
    return rows


def encode(rows):
    output = StringIO(newline="")
    csv.writer(output).writerows(rows)
    return output.getvalue().encode()


def tree(paths):
    return {"truncated": False, "tree": [
        {"path": path, "type": "blob", "mode": "100644", "sha": digest, "size": 20}
        for path, digest in paths
    ]}


class SourceDefects(unittest.TestCase):
    def test_relabelled_identical_log_is_not_an_independent_trial(self):
        result = inventory(tree([
            ("B210/UL/S1/B210_1_2_20ft_UL.csv", "a" * 40),
            ("N310/UL/S4/n310_4_3_60ft_UL.csv", "a" * 40),
            ("X310/DL/S1/X310_1_1_20ft_DL.csv", "b" * 40),
        ]))
        self.assertEqual(result["trial_paths"], 3)
        self.assertEqual(result["distinct_blob_identities"], 2)
        self.assertEqual(result["duplicate_groups"], 1)
        self.assertEqual(result["conflicting_context_groups"], 1)
        self.assertIsNone(result["independent_trials"])

    def test_directory_direction_does_not_override_original_filename(self):
        result = inventory(tree([("B210/UL/S3/b210_3_3_20ft_DL.csv", "a" * 40)]))
        self.assertEqual(result["path_context_conflicts"], 1)

    def test_incomplete_inventory_and_repeated_paths_fail(self):
        data = tree([("B210/UL/S1/B210_1_1_20ft_UL.csv", "a" * 40)])
        data["truncated"] = True
        with self.assertRaises(ValueError):
            inventory(data)
        data["truncated"] = False
        data["tree"] *= 2
        with self.assertRaises(ValueError):
            inventory(data)

    def test_unlabelled_means_do_not_enlarge_measurement_denominator(self):
        rows = sheet()
        rows[7][11] = "-80"
        rows[10][11] = "-80"
        result = rssi_sheet(encode(rows))
        self.assertEqual(result["labelled_values"], 360)
        self.assertEqual(result["unlabelled_numeric_cells"], 2)
        self.assertEqual(result["unlabelled_cells_equal_neighbour_mean"], 2)
        self.assertEqual(result["labelled_numeric_total"], "-28800")

    def test_missing_trial_changed_unit_and_nonfinite_values_fail(self):
        for row, col, value in ((4, 1, ""), (2, 0, "20 Metres"), (4, 1, "NaN")):
            rows = sheet()
            rows[row][col] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                rssi_sheet(encode(rows))

    def test_one_run_summary_is_not_an_extra_interval(self):
        rows = [
            ["[", "5]", "0.00-1.00", "sec", "1.00", "MBytes", "8.00", "Mbits/sec"],
            ["[", "5]", "1.00-1.40", "sec", "400", "KBytes", "8.00", "Mbits/sec"],
            ["[", "5]", "0.00-1.40", "sec", "1.40", "MBytes", "8.00", "Mbits/sec", "receiver"],
        ]
        result = uplink(encode(rows))
        self.assertEqual(result["intervals"], 2)
        self.assertEqual(result["aggregate_rows"], 1)
        self.assertEqual(result["elapsed_span_seconds"], "1.40")
        self.assertFalse(result["exact_payload_counters"])
        for changed in (rows[:1] + rows[2:], rows + rows[-1:]):
            with self.assertRaises(ValueError):
                uplink(encode(changed))

    def test_column_shift_does_not_manufacture_timing(self):
        data = encode([
            ["Interval", "Transfer", "Bitrate", "Retr", "Cwnd"],
            ["123", "connected", "to", "fictional-host", "port"],
            ["MBytes", "24", "Mbits/sec", "0", "175"],
            ["MBytes", "23", "Mbits/sec", "0", "sender"],
            ["MBytes", "22", "Mbits/sec", "receiver", ""],
        ])
        result = downlink(data)
        self.assertEqual(result["rows_without_original_intervals"], 1)
        self.assertEqual(result["aggregate_rows"], 2)
        self.assertIsNone(result["elapsed_span_seconds"])


if __name__ == "__main__":
    unittest.main()
