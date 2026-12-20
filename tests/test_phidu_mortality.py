# SPDX-License-Identifier: Apache-2.0
"""Synthetic mortality contracts; publisher data remain outside routine CI."""

import copy
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import phidu_mortality as mortality


class MortalityTests(unittest.TestCase):
    def test_published_zero_and_five_are_not_ed_suppression(self):
        zero = mortality.measures((0, 0, 0, 0, 0, 0, 0, None))
        five = mortality.measures((5, 12, 2, 22, 90, 15, 165, ""))
        self.assertEqual(zero["number"], 0)
        self.assertEqual(five["number"], 5)
        self.assertEqual(five["status"], "published_whole_number")
        self.assertEqual(five["average_annual_indirect_asr_per_100000"], 12)
        self.assertEqual(five["asr_95_ci"], [2, 22])
        self.assertIsNone(zero["significance"])
        self.assertEqual(five["significance"], "")

    def test_fractional_published_number_is_preserved_without_rounding(self):
        row = mortality.measures((8.125, 12, 2, 22, 90, 15, 165, "*"))
        self.assertEqual(row["number"], 8.125)
        self.assertEqual(row["status"], "fractional_number_unresolved")
        self.assertFalse(row["number_is_whole"])

    def test_suppression_propagates_to_every_linked_measure(self):
        row = mortality.measures(("#",) + ("..",) * 7)
        self.assertEqual(row["status"], "source_suppressed")
        for key in ("number", "average_annual_indirect_asr_per_100000", "asr_95_ci",
                    "sdr", "sdr_95_ci", "significance"):
            self.assertIsNone(row[key])
        for index in range(1, 8):
            changed = ["#"] + [".."] * 7
            changed[index] = 0
            with self.subTest(index=index), self.assertRaises(ValueError):
                mortality.measures(changed)

    def test_invalid_numbers_and_small_unsuppressed_whole_counts_fail(self):
        valid = [5, 12, 2, 22, 90, 15, 165, ""]
        for value in (True, -1, math.inf, math.nan, None, "5", 1, 2, 3, 4):
            with self.subTest(count=value), self.assertRaises(ValueError):
                mortality.measures([value] + valid[1:])
        for index in range(1, 7):
            for value in (True, -1, math.inf, math.nan, "..", None):
                changed = valid.copy()
                changed[index] = value
                with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                    mortality.measures(changed)

    def test_suppressed_blank_significance_keeps_every_numeric_field_withheld(self):
        for marker in ("", ".."):
            row = mortality.measures(("#",) + ("..",) * 6 + (marker,))
            self.assertEqual(row["status"], "source_suppressed")
            self.assertEqual(row["source_disclosure"]["significance"], marker)
            self.assertIsNone(row["number"])
            self.assertIsNone(row["sdr"])
            self.assertIsNone(row["asr_95_ci"])
            self.assertFalse(row["number_is_whole"])

    def test_uncertainty_bounds_and_significance_are_checked(self):
        for cells in ((5, 12, 13, 22, 90, 15, 165, ""),
                      (5, 12, 2, 11, 90, 15, 165, ""),
                      (5, 12, 2, 22, 90, 91, 165, ""),
                      (5, 12, 2, 22, 90, 15, 89, ""),
                      (5, 12, 2, 22, 90, 15, 165, ".."),
                      (5, 12, 2, 22, 90, 15, 165, "***"),
                      (0, 1, 0, 2, 0, 0, 0, "")):
            with self.subTest(cells=cells), self.assertRaises(ValueError):
                mortality.measures(cells)

    def headers(self):
        rows = [[None] * 28 for _ in range(5)]
        rows[0][1] = mortality.LICENCE
        rows[4][:2] = mortality.AREA_HEADER
        for start, label in zip((2, 11, 20), mortality.GROUPS, strict=True):
            rows[0][start] = label
            rows[3][start] = "2019 to 2023"
            rows[4][start:start + 8] = mortality.HEADINGS
        return rows

    def test_header_refuses_other_window_measure_age_or_licence(self):
        rows = self.headers()
        mortality.check_header(rows)
        for i, j, value in ((3, 2, "2018 to 2022"), (3, 20, 2023),
                            (4, 3, "Crude rate"), (4, 1, "Provider location"),
                            (0, 2, "Deaths, males, all ages"), (0, 1, "unreviewed")):
            changed = copy.deepcopy(rows)
            changed[i][j] = value
            with self.subTest(i=i, j=j), self.assertRaises(ValueError):
                mortality.check_header(changed)

    def test_row_keeps_sex_blocks_separate_and_records_source_cells(self):
        row = [32080, "Example LGA"]
        row += [5, 12, 2, 22, 90, 15, 165, "", None]
        row += ["#"] + [".."] * 7 + [None]
        row += [8.125, 13, 3, 23, 100, 20, 180, "*"]
        result = mortality.row_measures(row, 14)
        self.assertEqual([r["sex"] for r in result], ["males", "females", "persons"])
        self.assertEqual([r["source_cell"] for r in result], ["C14", "L14", "U14"])
        self.assertIsNone(result[1]["number"])
        self.assertEqual(result[2]["number"], 8.125)
        row[10] = 123
        with self.assertRaisesRegex(ValueError, "separator"):
            mortality.row_measures(row, 14)

    def test_cross_release_comparison_ignores_only_source_addresses(self):
        left = {"32080": {"name": "Example", "mortality": [
            {"sex": "males", "source_cell": "C14", "number": 8.125,
             "status": "fractional_number_unresolved"}]}}
        right = copy.deepcopy(left)
        right["32080"]["mortality"][0]["source_cell"] = "C250"
        mortality.same_region(left, right)
        for field, value in (("number", 8), ("status", "published_whole_number"), ("sex", "persons")):
            changed = copy.deepcopy(right)
            changed["32080"]["mortality"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                mortality.same_region(left, changed)
        with self.assertRaises(ValueError):
            mortality.same_region(left, {})

    def test_national_cannot_run_without_exact_regional_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            args = SimpleNamespace(scope="aust", regional=None, source_root=root,
                                   output=root / "national.json")
            with self.assertRaisesRegex(ValueError, "regional"):
                mortality.run(args)
            self.assertFalse(args.output.exists())
            args.regional = root / "regional.json"
            args.regional.write_text('{"forged":true}')
            with patch.object(mortality, "extract", return_value={"profiles": {}}):
                with self.assertRaisesRegex(ValueError, "regional"):
                    mortality.run(args)
            self.assertFalse(args.output.exists())

    def test_output_refuses_overwrite_and_repository_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.json"
            path.write_text("retained")
            for destination in (path, mortality.ROOT / "data" / "mortality.json"):
                args = SimpleNamespace(scope="qld", regional=None, source_root=Path(folder),
                                       output=destination)
                with self.subTest(destination=destination), self.assertRaises(ValueError):
                    mortality.run(args)
            self.assertEqual(path.read_text(), "retained")


if __name__ == "__main__":
    unittest.main()
