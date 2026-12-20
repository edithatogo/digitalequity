# SPDX-License-Identifier: Apache-2.0
"""Synthetic source contracts for the bounded national mortality supplement."""

import math
import copy
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import aihw_mortality as mortality
from tests import verify_aihw_mortality as independent


def workbook():
    """Made-up observations in the publisher's reviewed layout; no real rows."""
    book = openpyxl.Workbook()
    book.active.title = "Contents"
    book["Contents"]["B6"] = "Released 18 June 2026"
    sheet = book.create_sheet("Table S6.3")
    sheet["A1"] = ("Table S6.3: Potentially avoidable deaths (among people aged under 75), "
                   "numbers, per cent and rates, by sex, 1997–2024")
    sheet["A5"] = "Year"
    fields = ("Number", "Per cent", "Crude rate (deaths per 100,000)", "ASR (deaths per 100,000)")
    for column, label in ((2, "Males"), (7, "Females"), (12, "Persons")):
        sheet.cell(4, column, label)
        for offset, name in enumerate(fields):
            sheet.cell(5, column + offset, name)
    for row, year in enumerate(range(1997, 2025), 6):
        sheet.cell(row, 1, year)
        for col, values in ((2, (11, 42.1, 5.4, 6.7)),
                            (7, (8, 20.2, 7.6, 8.9)),
                            (12, (19, 31.3, 6.5, 7.8))):
            for offset, value in enumerate(values):
                sheet.cell(row, col + offset, value)
    sheet["A34"], sheet["B34"], sheet["A35"] = "ASR", "age-standardised rate", "Notes"
    # Synthetic method statements retain the reviewed distinctions.
    sheet["A36"] = (
        "Year refers to year of registration of death. "
        "2021 and earlier are based on the final version; "
        "2022 are based on the revised version; "
        "2023 and 2024 are based on the preliminary version. "
        "Revised and preliminary versions are subject to further revision."
    )
    sheet["A37"] = "Comparisons to 2022, 2023, 2024 should be interpreted with caution."
    sheet["A38"] = ("Prior to the 2022 data release, reference year was used. "
                     "Data may not equal previously published data.")
    sheet["A39"] = "Definitions for people aged less than 75: https://meteor.aihw.gov.au/content/740864"
    sheet["A40"] = "Per cent of all deaths of people aged under 75 years."
    sheet["A41"] = (
        "Crude rates are calculated using the estimated resident population at 30 June for each year. "
        "Age-standardised rates are directly standardised to the Australian estimated resident population "
        "at 30 June 2001."
    )
    sheet["A42"] = "Source: AIHW National Mortality Database."
    return book


class TableTests(unittest.TestCase):
    def setUp(self):
        self.book = workbook()
        self.addCleanup(self.book.close)

    def test_preserves_published_units_source_locations_and_distinct_rates(self):
        records = mortality.read_table(self.book)
        self.assertEqual(len(records), 84)
        self.assertEqual(records[0], {
            "registration_year": 1997, "sex": "Males", "revision_status": "final",
            "status": "published", "death_count": 11, "percent_of_under75_deaths": 42.1,
            "crude_rate_per_100000": 5.4, "direct_asr_per_100000": 6.7,
            "year_cell": "A6", "source_cells": {
                "death_count": "B6", "percent_of_under75_deaths": "C6",
                "crude_rate_per_100000": "D6", "direct_asr_per_100000": "E6",
            },
        })
        self.assertEqual(records[1]["sex"], "Females")
        self.assertEqual(records[-1]["source_cells"]["direct_asr_per_100000"], "O33")

    def test_revisions_are_bound_to_this_edition(self):
        records = mortality.read_table(self.book)
        self.assertEqual([(r["registration_year"], r["revision_status"]) for r in records[-12::3]],
                         [(2021, "final"), (2022, "revised"), (2023, "preliminary"),
                          (2024, "preliminary")])

    def test_zero_remains_a_published_observation(self):
        for cell in ("B6", "C6", "D6", "E6"):
            self.book["Table S6.3"][cell] = 0
        record = mortality.read_table(self.book)[0]
        self.assertEqual(record["status"], "published")
        self.assertEqual(record["death_count"], 0)
        self.assertEqual(record["percent_of_under75_deaths"], 0)

    def test_missing_suppressed_text_formula_and_boolean_fail_closed(self):
        sheet = self.book["Table S6.3"]
        for cell in ("B6", "C6", "D6", "E6"):
            original = sheet[cell].value
            for value in (None, "", "n.p.", "..", "#", "12", "=1+2", True, math.nan, math.inf, -1):
                with self.subTest(cell=cell, value=value):
                    sheet[cell] = value
                    with self.assertRaises(ValueError):
                        mortality.read_table(self.book)
            sheet[cell] = original

    def test_count_is_not_fractional_and_percent_is_not_a_fraction_contract(self):
        sheet = self.book["Table S6.3"]
        for cell, value in (("B6", 1.5), ("B6", 11.0), ("C6", 100.1)):
            original = sheet[cell].value
            sheet[cell] = value
            with self.subTest(cell=cell, value=value), self.assertRaises(ValueError):
                mortality.read_table(self.book)
            sheet[cell] = original

    def test_year_axis_and_sex_labels_cannot_be_reassigned(self):
        sheet = self.book["Table S6.3"]
        for cell, value in (("A6", 1998), ("A33", 2025), ("A12", "2003"),
                            ("B4", "Persons"), ("G4", "Women"), ("L4", "Males")):
            original = sheet[cell].value
            sheet[cell] = value
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                mortality.read_table(self.book)
            sheet[cell] = original

    def test_table_population_units_and_separators_are_exact(self):
        sheet = self.book["Table S6.3"]
        for cell, value in (("A1", "Local annual mortality"), ("C5", "Proportion"),
                            ("D5", "Crude rate per 1,000"), ("F6", 1), ("K8", "n.p."), ("P6", 1)):
            original = sheet[cell].value
            sheet[cell] = value
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                mortality.read_table(self.book)
            sheet[cell] = original
        self.book["Contents"]["B6"] = "Released 18 June 2025"
        with self.assertRaises(ValueError):
            mortality.read_table(self.book)

    def test_changed_time_revisions_denominator_or_standardisation_is_refused(self):
        sheet = self.book["Table S6.3"]
        for cell, before, after in (
            ("A36", "registration", "occurrence"),
            ("A36", "2022 are based on the revised version", "2022 are based on the preliminary version"),
            ("A38", "reference year", "calendar year"),
            ("A39", "less than 75", "less than 85"),
            ("A40", "all deaths", "avoidable deaths"),
            ("A41", "directly standardised", "indirectly standardised"),
            ("A41", "2001", "2021"),
        ):
            original = sheet[cell].value
            sheet[cell] = original.replace(before, after)
            with self.subTest(cell=cell, after=after), self.assertRaises(ValueError):
                mortality.read_table(self.book)
            sheet[cell] = original


class BoundaryTests(unittest.TestCase):
    def test_missing_bound_sources_leave_no_output(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "result.json"
            with self.assertRaises(ValueError):
                mortality.run(Path(d), path)
            self.assertFalse(path.exists())

    def test_output_is_external_and_immutable(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mortality, "extract", return_value={"observations": []}):
            path = Path(d) / "result.json"
            mortality.run(Path(d), path)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                mortality.run(Path(d), path)
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                mortality.run(Path(d), Path(__file__).resolve().parents[1] / "forbidden-mortality-output.json")

    def test_review_hold_is_not_changed_into_permission(self):
        held = {"schema_version": "1.0.0", "candidate_id": "synthetic", "family": "further_outcomes",
                "scope": "synthetic", "gates": {}}
        with self.assertRaisesRegex(ValueError, "incomplete"):
            mortality.assess(held, Path("."))


class IndependentTests(unittest.TestCase):
    def setUp(self):
        self.book = workbook()
        self.addCleanup(self.book.close)
        buffer = BytesIO()
        self.book.save(buffer)
        self.cells = independent.sheet_cells(buffer.getvalue(), "Table S6.3")
        # This list is constructed independently of the production extractor.
        fields = ("death_count", "percent_of_under75_deaths", "crude_rate_per_100000", "direct_asr_per_100000")
        self.records = []
        for year in range(1997, 2025):
            row = str(year - 1991)
            for sex, cols, values in (("Males", "BCDE", (11, 42.1, 5.4, 6.7)),
                                      ("Females", "GHIJ", (8, 20.2, 7.6, 8.9)),
                                      ("Persons", "LMNO", (19, 31.3, 6.5, 7.8))):
                self.records.append({
                    "registration_year": year, "sex": sex, "status": "published",
                    "revision_status": "final" if year < 2022 else {2022: "revised", 2023: "preliminary", 2024: "preliminary"}[year],
                    **dict(zip(fields, values, strict=True)), "year_cell": "A" + row,
                    "source_cells": {field: col + row for field, col in zip(fields, cols, strict=True)},
                })

    def test_independent_xml_reader_follows_sheet_relationship_and_checks_all_measures(self):
        summary = independent.compare_observations(self.cells, self.records)
        self.assertEqual(summary, {"observations": 84, "measure_cells": 336,
                                  "revision_statuses": {"final": 75, "revised": 3, "preliminary": 6}})

    def test_independent_check_rejects_wrong_value_scope_revision_or_source_location(self):
        for key, value in (("death_count", 11.0), ("percent_of_under75_deaths", 0.421),
                           ("crude_rate_per_100000", 6.7), ("direct_asr_per_100000", 5.4),
                           ("registration_year", 1998), ("sex", "Persons"),
                           ("revision_status", "preliminary"), ("year_cell", "A7"),
                           ("local_estimate", 1)):
            records = copy.deepcopy(self.records)
            records[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                independent.compare_observations(self.cells, records)
        for records in (self.records[:-1], self.records[::-1], self.records + [self.records[0]]):
            with self.assertRaises(ValueError):
                independent.compare_observations(self.cells, records)

    def test_independent_reader_refuses_formula_and_boolean_source_cells(self):
        for value in ("=1+2", True):
            self.book["Table S6.3"]["B6"] = value
            buffer = BytesIO()
            self.book.save(buffer)
            with self.subTest(value=value), self.assertRaises(ValueError):
                independent.sheet_cells(buffer.getvalue(), "Table S6.3")

    def test_independent_scope_rejects_local_causal_and_acceptance_claims(self):
        report = {
            "schema": "digitalequity.aihw-mortality.v1", "source_lock_sha256": independent.LOCK,
            "workbook": {"bytes": independent.BOOK[0], "sha256": independent.BOOK[1]},
            "source_review": {}, "decision": {"status": "eligible_for_adapter_review",
                "source_admitted": False, "native_qualification": False},
            "table": "Table S6.3", "geography": {"type": "national", "name": "Australia"},
            "time_basis": "year_of_registration",
            "measure_units": {"death_count": "deaths", "percent_of_under75_deaths": "percent",
                "crude_rate_per_100000": "deaths per 100000 population",
                "direct_asr_per_100000": "deaths per 100000 population; direct standardisation"},
            "age_standard_population": "Australian estimated resident population at 30 June 2001",
            "observations": self.records, "denominator_counts": None, "confidence_intervals": None,
            "local_panel": None, "causal_effect": None, "scientific_acceptance": False, "release_authorised": False,
        }
        independent.check_scope(report)
        for key, value in (("local_panel", []), ("causal_effect", 0), ("denominator_counts", 1000),
                           ("confidence_intervals", [0, 0]), ("scientific_acceptance", True),
                           ("release_authorised", 0), ("time_basis", "year_of_occurrence"),
                           ("geography", {"type": "LGA", "name": "Synthetic area"}),
                           ("unreviewed_result", None)):
            altered = {**report, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                independent.check_scope(altered)


if __name__ == "__main__":
    unittest.main()
