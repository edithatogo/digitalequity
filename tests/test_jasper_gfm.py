# SPDX-License-Identifier: Apache-2.0
"""Synthetic polygon-free checks of the GFM native radar support protocol."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_gfm as g

EMPTY = (255, 255, 255, 255)
NO = (0, 0, 0, 19)
YES = (1, 0, 0, 87)


class RadarTests(unittest.TestCase):
    def test_overlap_consensus_ignores_only_unobserved_slices(self):
        for inputs, expected in (
            ([EMPTY, EMPTY], "unobserved"),
            ([NO, EMPTY], "no_detection"),
            ([YES, YES, EMPTY], "detected"),
            ([NO, YES], "overlap_conflict"),
            ([YES, (1, 1, 0, 92)], "excluded"),
            ([YES, (1, 0, 1, 91)], "advisory"),
            ([NO, (0, 0, 0, 255)], "incomplete"),
            ([(255, 1, 0, 255)], "unobserved"),
            ([(1, 255, 0, 99)], "incomplete"),
            ([(255, 0, 0, 91)], "incomplete"),
            ([(0, 1, 0, 49)], "excluded"),
            ([(1, 0, 0, 49)], "discordant"),
            ([(0, 0, 0, 50)], "discordant"),
            ([(1, 0, 0, 50)], "detected"),
        ):
            with self.subTest(inputs=inputs):
                self.assertEqual(g.classify(inputs, "primary"), expected)
                self.assertEqual(g.classify(inputs[::-1], "primary"), expected)

    def test_sensitivity_never_restores_excluded_cells(self):
        for mode in g.MODES:
            self.assertEqual(g.classify([(0, 1, 2, 49)], mode), "excluded")
            self.assertEqual(g.classify([(0, 0, 255, 0)], mode), "incomplete")
        self.assertEqual(g.classify([(1, 0, 2, 78)], "allow_advisory"), "detected")
        self.assertEqual(g.classify([(0, 0, 3, 33)], "allow_advisory"), "no_detection")
        for code, expected in ((25, "no_detection"), (26, "weak"), (74, "weak"), (75, "detected")):
            self.assertEqual(g.classify([(int(code >= 50), 0, 0, code)], "strong"), expected)

    def test_bad_layer_codes_and_absent_sequences(self):
        for cells in (
            [],
            [(0, 1, 0)],
            [(2, 0, 0, 100)],
            [(1, 2, 0, 99)],
            [(1, 0, 4, 90)],
            [(0, 0, 0, -1)],
            [(1, 0, 0, 101)],
            [(True, 0, 0, 99)],
            [(1.0, 0, 0, 99)],
        ):
            with self.subTest(cells=cells), self.assertRaises(ValueError):
                g.classify(cells, "primary")
        with self.assertRaises(ValueError):
            g.classify([NO], "unknown")

    def test_count_once_and_preserve_unknown_support(self):
        result = g.summarise(
            {
                ("no_detection", "detected"): 3,
                ("detected", "no_detection"): 5,
                ("detected", "detected"): 2,
                ("excluded", "detected"): 10,
            },
            20,
        )
        self.assertEqual(result["both_eligible"], 10)
        self.assertEqual(result["event"]["detected"], 15)
        self.assertEqual(result["new_detections"], 3)
        self.assertEqual(result["new_detection_fraction_of_common"], 0.3)
        self.assertIsNone(result["population_exposed"])
        self.assertIsNone(result["inundated_land_area"])
        empty = g.summarise({("unobserved", "detected"): 10}, 10)
        self.assertIsNone(empty["new_detection_fraction_of_common"])
        self.assertIsNone(empty["new_detections"])

    def test_refuse_invalid_denominators(self):
        for counts, n in (
            ({}, 0),
            ({("excluded", "detected"): True}, 1),
            ({("unobserved", "other"): 1}, 1),
            ({("excluded", "detected"): 2}, 1),
            ({("detected", "detected"): -1, ("excluded", "excluded"): 2}, 1),
        ):
            with self.assertRaises(ValueError):
                g.summarise(counts, n)

    def test_incomplete_search_or_wrong_observation_day(self):
        base = {
            "type": "FeatureCollection",
            "links": [],
            "numberMatched": 1,
            "numberReturned": 1,
            "features": [{"id": "X"}],
        }
        self.assertEqual(g.items(base), base["features"])
        for change in (
            {"numberMatched": 2},
            {"numberMatched": True},
            {"numberReturned": 0},
            {"links": [{"rel": "next"}]},
            {"numberReturned": 2, "numberMatched": 2, "features": base["features"] * 2},
        ):
            with self.assertRaises(ValueError):
                g.items(base | change)
        window = ["2023-12-13", "2023-12-18"]
        self.assertEqual(g.observed("2023-12-12T14:00:00Z", window).day, 13)
        for stamp in ("2023-12-12T13:59:59Z", "2023-12-18T14:00:00Z", "2023-12-15"):
            with self.assertRaises(ValueError):
                g.observed(stamp, window)


if __name__ == "__main__":
    unittest.main()
