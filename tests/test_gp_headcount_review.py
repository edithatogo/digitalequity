# SPDX-License-Identifier: Apache-2.0
"""Synthetic headcount checks. No external sources, provider records or network."""
import csv
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import gp_headcount_review as gp


def tables(end):
    book = Workbook()
    for number, length, heading, label, offset in (
        ("10A.8", 11, "Availability of GPs (number and rate)", "General practitioners", 5),
        ("10A.20", 10, "Availability of female GPs", "Number of GPs", 4),
        ("10A.21", 10, "Availability of male GPs", "Number of GPs", 4),
    ):
        sheet = book.create_sheet("Table " + number)
        sheet["A1"], sheet["K1"], sheet["L2"] = sheet.title, heading, "Unit"
        sheet["A3"] = label
        if offset == 5:
            sheet["B4"] = "Total"
        for col, name in enumerate("NSW Vic Qld WA SA Tas ACT NT Aust".split(), 13):
            suffix = (" (h)" if offset == 5 else " (i)") if name in ("NSW", "WA") else ""
            sheet.cell(2, col, name + suffix.replace(" ", "\u00a0" if end == 2024 else " "))
        for i in range(length):
            year = end - i
            sheet.cell(offset + i, 3, str(year))
            sheet.cell(offset + i, 12, "no.")
            for col in range(13, 21):
                sheet.cell(offset + i, col, 10)
            sheet.cell(offset + i, 21, 81 if year == 2024 and number != "10A.21" else 80)
    for i, phrase in gp.PC_NOTES.items():
        book["Table 10A.8"].cell(i, 3, phrase)
    return book


def records(book):
    rows = []
    for table, sex, start, extent in (("10A.8", "All people", 5, 11),
                                      ("10A.20", "Females", 4, 10), ("10A.21", "Males", 4, 10)):
        sheet = book["Table " + table]
        for i in range(start, start + extent):
            row = dict.fromkeys(gp.FIELDS, "")
            row.update(Table_Number=table, Year=sheet[f"C{i}"].value, Unit="no.", Age="All ages",
                       Sex=sex, Measure="Availability of GPs", Indigenous_Status="All people",
                       Remoteness="All areas", Description1=sheet["A3"].value,
                       Description2="Total" if start == 5 else "", Description6="" if start == 5 else "Sex",
                       Data_Source=("Australian Government Department of Health Disability and Ageing "
                                    "(unpublished) Medicare Benefits Schedule (MBS) statistics"))
            row.update({name: str(sheet.cell(i, c).value) for c, name in enumerate(gp.PLACES, 13)})
            rows.append(row)
    return rows


def calendar():
    book = Workbook()
    notes = book.create_sheet("Notes")
    notes["B74"], notes["B80"] = "Geography", "Population"
    for i, phrase in gp.HWD_NOTES.items():
        notes.cell(i, 3, phrase)
    for label in ("National - Providers", "NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"):
        sheet = book.create_sheet(label)
        national = label == "National - Providers"
        sheet["A7"] = ("National summary of Primary Care GP workforce" if national else
                       f"Primary Care GP statistics for {label} (based on service location)")
        sheet["A10"] = "NUMBER OF PRIMARY CARE GPs"
        sheet["A11"] = "Total" if national else "Multi-state"
        if not national:
            sheet["A12"] = " Single-state"
        for i in range(2, 8):
            sheet.cell(9, i, 2018 + i)
            sheet.cell(11, i, 81 if national else 11)
            if not national:
                sheet.cell(12, i, 9)
    return book


class HeadcountTest(unittest.TestCase):
    def setUp(self):
        self.current, self.prior, self.hwd = tables(2024), tables(2023), calendar()
        self.data = records(self.current)

    def run_review(self):
        f = StringIO()
        writer = csv.DictWriter(f, fieldnames=gp.FIELDS)
        writer.writeheader()
        writer.writerows(self.data)
        return gp.review(self.current, self.prior, f.getvalue().encode(), self.hwd)

    def test_shared_lineage_agreement_cannot_release_any_estimate(self):
        result = self.run_review()
        self.assertEqual(result["cross_format_cells"], 279)
        self.assertEqual(result["matching_cells_2019_2023"], 135)
        self.assertTrue(result["national_2024_agrees"])
        self.assertEqual(result["reconciliation"], "hold_unreconciled")
        self.assertEqual({k for k, v in result.items() if v is False},
                         {"independent_evidence", "geographic_partition_explained", "numeric_export",
                          "release_authorised", "source_admitted"})
        self.assertEqual({k for k, v in result.items() if type(v) is not bool},
                         {"cross_format_cells", "matching_cells_2019_2023", "reconciliation"})

    def test_refuse_csv_ambiguity_missingness_or_wrong_statistic(self):
        for key, value in (("Other", "0"), ("Total", "81"), ("Aus Gov", "1"), ("Sex", "Males"),
                           ("Unit", "rate"), ("Age", "Adults"), ("Description2", "FTE"),
                           ("Data_Source", "Other"), ("NSW", "np"), ("Vic", "10.0"),
                           ("Qld", ""), ("Aust", "80"), ("WA", "+10")):
            with self.subTest(key=key), patch.dict(self.data[0], {key: value}), self.assertRaises(ValueError):
                self.run_review()
        self.data.append(self.data[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_review()

    def test_refuse_source_substitution_even_with_same_csv_measure_suffix(self):
        self.data[0]["Data_Source"] = "Other data, Medicare Benefits Schedule (MBS) statistics"
        with self.assertRaisesRegex(ValueError, "source"):
            self.run_review()

    def test_reject_changed_literal_cells_prior_edition_units_and_notes(self):
        for book, sheet, key, value in (
            (self.current, "Table 10A.8", "M5", True), (self.current, "Table 10A.21", "U4", "=SUM(M4:T4)"),
            (self.current, "Table 10A.20", "M4", 10.0), (self.prior, "Table 10A.8", "M5", 12),
            (self.prior, "Table 10A.20", "C4", "2024"), (self.current, "Table 10A.8", "C48", ""),
            (self.prior, "Table 10A.21", "L4", "rate"), (self.current, "Table 10A.8", "M2", "ACT"),
            (self.current, "Table 10A.8", "B4", "Full-time equivalent"),
            (self.hwd, "National - Providers", "F11", 82), (self.hwd, "NSW", "F9", 2025),
            (self.hwd, "QLD", "A12", "Multi-state"), (self.hwd, "TAS", "A10", "FTE"),
            (self.hwd, "QLD", "A7", "Primary Care GP statistics for QLD (based on residence)"),
            (self.hwd, "Notes", "B74", "Population"), (self.hwd, "Notes", "B80", "Geography"),
            (self.hwd, "WA", "F12", None), (self.hwd, "Notes", "C78", "No exclusions"),
        ):
            with self.subTest(sheet=sheet, key=key):
                cell = book[sheet][key]
                original = cell.value
                try:
                    cell.value = value
                    with self.assertRaises(ValueError):
                        self.run_review()
                finally:
                    cell.value = original

    def test_reject_silent_repair_even_when_both_formats_are_changed_together(self):
        for value in (80, 79, 82):
            self.current["Table 10A.8"]["U5"] = value
            self.data = records(self.current)
            with self.assertRaisesRegex(ValueError, "partition"):
                self.run_review()

    def test_prohibit_exchange_of_different_geographies(self):
        for state in gp.PLACES[:-1]:
            self.hwd[state.upper()]["F12"] = 10
        with self.assertRaisesRegex(ValueError, "single-state"):
            self.run_review()

    def test_no_subgroup_backfill_when_margins_change(self):
        # A synthetically exhaustive split must invalidate the reviewed pattern.
        total = self.current["Table 10A.8"]
        total["M5"], total["U5"] = 90, 161
        self.data = records(self.current)
        with self.assertRaisesRegex(ValueError, "national subgroup"):
            self.run_review()

    def test_terms_and_all_inputs_verified_before_reading_workbooks(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            raw = b"fixture"
            identity = {"bytes": len(raw), "sha256": gp.digest(raw)}
            spec = {key: dict(identity, path=f"inputs/{key}") for key in ("workbook", "terms")}
            (root / "inputs").mkdir()
            (root / "inputs/workbook").write_bytes(raw)
            terms = root / "inputs/terms"
            terms.write_bytes(b"changed")
            with patch.object(gp, "load_lock", return_value={"sources": spec}), \
                    patch.object(gp.openpyxl, "load_workbook") as parser:
                with self.assertRaisesRegex(ValueError, "terms.*SHA-256"):
                    gp.run(root, root / "out.json")
                parser.assert_not_called()
                self.assertFalse((root / "out.json").exists())
            terms.unlink()
            terms.symlink_to(root / "inputs/workbook")
            with self.assertRaisesRegex(ValueError, "symlink"):
                gp.verified_sources(root, spec)
            terms.unlink()
            terms.write_bytes(raw)
            self.assertEqual(gp.verified_sources(root, spec), {"workbook": raw, "terms": raw})
            (root / "inputs").rename(root / "elsewhere")
            (root / "inputs").symlink_to(root / "elsewhere", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                gp.verified_sources(root, spec)

    def test_source_lock_is_pinned_and_read_only(self):
        lock = gp.load_lock()
        self.assertEqual(lock["schema_version"], "1.0.0")
        for entry in lock["sources"].values():
            terms = lock["rights"][entry["rights_id"]]["terms_source_id"]
            self.assertIn(terms, lock["sources"])
        with patch.object(gp, "LOCK_SHA256", "0" * 64), self.assertRaisesRegex(ValueError, "SHA-256"):
            gp.load_lock()


if __name__ == "__main__":
    unittest.main()
