# SPDX-License-Identifier: Apache-2.0
"""Offline fixtures for comparisons of aggregate pharmacy approvals."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import pharmacy_approvals as pa


class PharmacyTests(unittest.TestCase):
    def test_missing_is_not_zero(self):
        row = (2, 2, 2, 2, 2, "..", 0, "..", 10)
        self.assertEqual(pa.counts(row, {"Tas", "NT"}), row)
        for index, value in [(5, 0), (6, ".."), (6, None), (1, -2), (1, True),
                             (1, 2.0), (1, "np"), (1, "–"), (1, "na")]:
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                pa.counts(row[:index] + (value,) + row[index+1:], {"Tas", "NT"})

    def test_national_mismatch_or_truncation(self):
        for row in ((2,) * 8, (2,) * 9, (2,) * 10):
            with self.assertRaises(ValueError):
                pa.counts(row, set())

    def test_combining_disjoint_bands_never_replaces_an_all_missing_column(self):
        a = (1, 1, 1, 1, 1, "..", 1, "..", 6)
        b = (1, 1, 1, 1, 1, 1, 0, 1, 7)
        self.assertEqual(pa.combine([a, b]), (2, 2, 2, 2, 2, 1, 1, 1, 13))
        with self.assertRaises(ValueError):
            pa.combine([a, a])

    def test_classification_break_and_historical_hold(self):
        self.assertEqual(pa.geography(2025), "MMM 2023")
        self.assertEqual(pa.geography(2024), "MMM 2019")
        self.assertEqual(pa.geography(2017), "held_classification_conflict")
        for year in (2016, 2026, 2025.0, "2025"):
            with self.assertRaises(ValueError):
                pa.geography(year)

    def test_current_labels_units_year_and_eligibility(self):
        cells = (2, 2, 2, 2, 2, "..", 1, "..", 11)

        def row(label=pa.GROUPS[0], unit="no.", values=cells):
            return (None, None, label, *([None] * 8), unit, *values)

        self.assertEqual(pa.current_line(row(), 2025, 0), cells)
        for invalid in (row(unit="rate"), row("MM 1"), row("2024"), row(pa.GROUPS[1])):
            with self.assertRaises(ValueError):
                pa.current_line(invalid, 2025, 0)
        with self.assertRaises(ValueError):
            pa.current_line(row(), 2017, 0)
        # A numeric zero in the ACT aggregate must not become a rate denominator.
        with self.assertRaises(ValueError):
            pa.current_line(row(pa.GROUPS[7], values=(1,) * 8 + (8,)), 2025, 7)

    def test_2017_geography_conflict_and_summary_year(self):
        line = (None, None, "2017", *([None] * 8), "no.", 2, 2, 2, 2, 2, 1, 1, "..", 12)
        self.assertEqual(pa.current_line(line, 2017, 0, series=True), line[12:])
        with self.assertRaisesRegex(ValueError, "2017 geographic contradiction changed"):
            pa.current_line(line[:17] + (0, 1, "..", 11), 2017, 0, series=True)
        with self.assertRaises(ValueError):
            pa.current_line(line, 2018, 0, series=True)
        with self.assertRaises(ValueError):
            pa.current_line(line[:2] + ("2018",) + line[3:], 2018, 0, series=True)

    def test_old_geographies_are_disjoint_and_totals_are_checked(self):
        book = openpyxl.Workbook()
        self.addCleanup(book.close)
        sheet = book.active
        sheet.title = "Table 10A.17"
        sheet["A1"] = sheet.title
        sheet["E1"] = "Approved providers of PBS medicines by PhARIA area at 30 June 2017"
        sheet["A23"], sheet["B77"] = "Number of pharmacies", "PhARIA 1 represents 'urban'"
        for i, place in enumerate(pa.PLACES, 6):
            sheet.cell(2, i, place)
        for j in range(24, 31):
            sheet.cell(j, 3, "PhARIA " + (str(j-23) if j < 30 else "2–6"))
            for k in range(6, 15):
                sheet.cell(j, k, (1 if j < 30 else 5) * (1 if k < 14 else 8))
        self.assertEqual(pa.historical(book), (6,) * 8 + (48,))
        for address, value in (("E1", "Approved providers by MMM area at 30 June 2017"),
                               ("A23", "Number of approved GPs"), ("C26", "PhARIA 1"),
                               ("F24", None), ("B77", "unavailable")):
            with self.subTest(address=address), self.assertRaises(ValueError):
                original = sheet[address].value
                try:
                    sheet[address] = value
                    pa.historical(book)
                finally:
                    sheet[address] = original
        # Alter the regional subtotal and the national cell consistently.
        sheet["F30"], sheet["N30"] = 4, 39
        with self.assertRaisesRegex(ValueError, "subtotal"):
            pa.historical(book)

    def test_reference_is_keyed_by_jurisdiction_and_supplier_class(self):
        book = openpyxl.Workbook()
        self.addCleanup(book.close)
        sheet = book.active
        sheet.title = "Table13-14(a)-(b)"
        sheet["A2"] = "Table 13: Number of PBS Approved Suppliers, 30 June 2025"
        sheet["A4"], sheet["B4"] = "Pharmacy State", "Number of Community Pharmacies"
        places = ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "Total")
        for i, (name, count) in enumerate(zip(places, (1, 2, 3, 5, 4, 6, 8, 7, 36)), 5):
            sheet.cell(i, 1, name)
            sheet.cell(i, 2, count)
        self.assertEqual(pa.reference(book), (1, 2, 3, 4, 5, 6, 7, 8, 36))
        for address, value in (("A2", "30 June 2024"), ("B4", "Number of Private Hospitals"),
                               ("A6", "QLD"), ("B6", "np"), ("B13", 34)):
            with self.subTest(address=address), self.assertRaises(ValueError):
                old = sheet[address].value
                try:
                    sheet[address] = value
                    pa.reference(book)
                finally:
                    sheet[address] = old

    def test_differences_cannot_cancel(self):
        a = (2, 3, 4, 5, 6, 7, 8, 9, 44)
        b = (3, 2, 4, 5, 6, 7, 8, 9, 44)
        self.assertEqual(pa.differences(a, b), ["NSW", "Vic"])
        self.assertEqual(pa.differences(a, a), [])

    def test_input_refusal_precedes_parsing_and_writing(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(pa, "load_workbook") as parser:
            root = Path(folder)
            out = root / "result.json"
            with self.assertRaises((OSError, ValueError)):
                pa.run(root, out)
            parser.assert_not_called()
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
