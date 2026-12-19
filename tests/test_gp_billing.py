# SPDX-License-Identifier: Apache-2.0
"""The HWE 97 reader needs no publisher files for these contract tests."""

import datetime as dt
import math
import sys
import unittest
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests import verify_gp_billing as independent
from tools import gp_billing as gp


def group():
    prefix = ("Qld", "30000", "Example", "Age group", "0-15")
    return [
        prefix + (metric,) + (None,) * 501 + (0, "n.p.", 1) + (value,) * 9
        for metric, value in zip(
            ("Bulk-billing rate", "Bulk billing incentive benefits",
             "Bulk-billed GP attendance benefits", "Bulk-billed services",
             "Total bulk-billed benefits"), (0.55, 5, 10.5, 29.4, 15.5), strict=True
        )
    ]


def altered(rows, index, col, value):
    changed = list(rows)
    cells = list(rows[index])
    cells[col] = value
    changed[index] = tuple(cells)
    return changed


class RateTests(unittest.TestCase):
    def test_fraction_units_status_and_physical_locator(self):
        profile = gp.rate_block("Table 3", 8, group())
        self.assertEqual(profile["source_cells"], "SN8:SY8")
        self.assertEqual(profile["labels"], ("Qld", "30000", "Example", "Age group", "0-15"))
        self.assertEqual(profile["monthly"], [
            {"status": "published", "fraction": 0},
            {"status": "n.p.", "fraction": None},
            {"status": "published", "fraction": 1},
        ] + [{"status": "published", "fraction": 0.55}] * 9)
        self.assertEqual(set(profile), {"source_cells", "labels", "monthly"})

    def test_bad_rate_including_percent_and_ambiguous_absence(self):
        for value in (None, math.nan, math.inf, True, -0.01, 1.01, 88, "0.4", "=B7", "..", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                gp.rate_block("Table 3", 3, altered(group(), 0, -1, value))

    def test_inconsistent_linked_suppression_both_directions(self):
        for i in range(5):
            for col, value in ((-11, 0), (-12, "n.p.")):
                with self.subTest(i=i, col=col), self.assertRaises(ValueError):
                    gp.rate_block("Table 3", 3, altered(group(), i, col, value))

    def test_linked_fields_must_be_present_nonnegative_and_numeric(self):
        for data in (None, True, "#", -1, math.nan, math.inf):
            with self.subTest(data=data), self.assertRaises(ValueError):
                gp.rate_block("Table 3", 3, altered(group(), 3, -1, data))

    def test_group_requires_all_five_rows_same_scope_in_correct_order(self):
        rows = group()
        for variant in (
            rows[:-1], rows[::-1], [rows[0][:-1], *rows[1:]],
            altered(rows, 1, 3, "SEIFA"), altered(rows, 0, 5, "Rate"),
            altered(rows, 4, 2, "Other"), altered(rows, 3, 0, "Vic"),
        ):
            with self.assertRaises(ValueError):
                gp.rate_block("Table 3", 3, variant)

    def test_scope_and_months_are_not_rolling_or_processing_months(self):
        title = ("Table 1: Medicare bulk-billing rates and bulk billed benefits for GP attendances for Australia",)
        header = ("Demography", "Demography value", "Metric") + tuple(
            dt.datetime(y, m, 1) for y in range(1984, 2027) for m in range(1, 13)
            if (1984, 2) <= (y, m) <= (2026, 10)
        )
        gp.check_header("Table 1", title, header)
        for pair in ((title, header[1:]), (title, header[:-1] + (header[-2],)),
                     (title, header[:3] + (header[4],) + header[4:]),
                     (("National rolling average",), header)):
            with self.assertRaises(ValueError):
                gp.check_header("Table 1", *pair)
        self.assertEqual(gp.MONTHS[0]["service_month"], "2025-11")
        self.assertEqual([m["service_month"] for m in gp.MONTHS if m["preliminary"]],
                         ["2026-08", "2026-09", "2026-10"])

    def test_failure_for_absent_table_and_duplicate_stratum(self):
        title = ("Table 3: Medicare bulk-billing rates and bulk billed benefits for GP attendances by LGA",)
        fields = ("State", "LGA", "LGA name", "Demography", "Demography value", "Metric") + gp.AXIS
        for rows in ((), ((), fields), (title,), (title, fields, *group()[:-1])):
            with self.assertRaises(ValueError):
                gp.read_table("Table 3", iter(rows))
        with self.assertRaisesRegex(ValueError, "duplicate stratum"):
            gp.read_table("Table 3", iter((title, fields, *group(), *group())))

    def test_absent_act_quintiles_are_never_created(self):
        state_keys = {(s, *group) for s in gp.STATES for group in gp.STRATA
                      if s != "ACT" or group[1] not in ("quintile 2", "quintile 3")}
        self.assertEqual(len(state_keys), 70)
        gp.check_coverage("Table 2", state_keys)
        for changed in (state_keys - {("Qld", "Total", "Total")},
                        state_keys | {("ACT", "SEIFA", "quintile 3")}):
            with self.assertRaises(ValueError):
                gp.check_coverage("Table 2", changed)

    def test_lga_inventory_does_not_inherit_missing_areas_or_crossed_strata(self):
        for keys in ({("Qld", "30000", "Example", "Total", "Total")},
                     {("Qld", "30000", "Example", *group) for group in gp.STRATA}):
            with self.assertRaises(ValueError):
                gp.check_coverage("Table 3", keys)

    def test_local_review_cannot_be_extended_silently(self):
        with self.assertRaises(ValueError):
            gp.check_gates({**gp.review()["gates"], "item_definition": ["review"]})
        with self.assertRaises(ValueError):
            gp.check_gates({"denominator": ["review"]})

    def test_replay_requires_all_locked_files(self):
        with self.assertRaisesRegex(ValueError, "source file unavailable"):
            gp.extract(gp.EVIDENCE)


class IndependentSupportTests(unittest.TestCase):
    def setUp(self):
        # One partially withheld total, one fully withheld total, one observed
        # total. The fourth Queensland and interstate sites are outside FNQ.
        self.inventory = {"3000" + str(i): (f"Example {i}", "3") for i in range(1, 5)}
        self.inventory["10001"] = ("Other", "1")
        self.selected = {"30001", "30002", "30003"}
        self.tables = {
            1: {("Total", "Total"): 0},
            2: {("NSW", "Total", "Total"): 0, ("Qld", "Total", "Total"): 0},
            3: {("Qld", "30001", "Example 1", "Total", "Total"): 2,
                ("Qld", "30002", "Example 2", "Total", "Total"): 12,
                ("Qld", "30003", "Example 3", "Total", "Total"): 0,
                ("Qld", "30003", "Example 3", "Age group", "65+"): 1,
                ("Qld", "30004", "Example 4", "Total", "Total"): 11,
                ("NSW", "10001", "Other", "Total", "Total"): 12},
        }

    def test_nested_geographies_count_months_and_series_separately(self):
        totals = independent.derive_support(self.tables, self.inventory, self.selected)
        for label, count in {
            "qld_month_cells": 60, "qld_published_month_cells": 34, "qld_unavailable_month_cells": 26,
            "fnq_month_cells": 48, "fnq_published_month_cells": 33, "fnq_unavailable_month_cells": 15,
            "fnq_total_month_cells": 36, "fnq_published_total_month_cells": 22,
            "fnq_unavailable_total_month_cells": 14, "fnq_complete_series_of_4": 1,
            "fnq_partial_series_of_4": 2, "fnq_fully_withheld_series_of_4": 1,
            "fnq_complete_total_series_of_3": 1, "fnq_partial_total_series_of_3": 1,
            "fnq_fully_withheld_total_series_of_3": 1,
        }.items():
            with self.subTest(label=label):
                self.assertEqual(totals[label], count)

    def test_physical_zero_and_absent_marker_and_duplicate_stratum(self):
        labels = ["Qld", "30001", "Example 1", "Total", "Total"]
        fields = "".join(f'<c r="{column}3" t="inlineStr"><is><t>{value}</t></is></c>'
                         for column, value in zip("ABCDEF", [*labels, "Bulk-billing rate"], strict=True))
        absent = '<c r="SN3" t="inlineStr"><is><t>n.p.</t></is></c>'
        zeros = "".join(f'<c r="S{c}3" t="n"><v>0</v></c>' for c in "OPQRSTUVWXY")
        row = f'<row r="3">{fields}{absent}{zeros}</row>'
        profile = {"labels": labels, "source_cells": "SN3:SY3",
                   "monthly": [{"status": "n.p.", "fraction": None}]
                   + [{"status": "published", "fraction": 0}] * 11}

        def parse(body):
            stream = BytesIO(f'<sheetData xmlns="{independent.TAG[1:-1]}">{body}</sheetData>'.encode())
            return independent.compare_table(stream, 3, {"profiles": [profile]})

        count, series = parse(row)
        self.assertEqual(count, {"published": 11, "n.p.": 1})
        self.assertEqual(series, {tuple(labels): 1})
        with self.assertRaisesRegex(ValueError, "duplicate source stratum"):
            parse(row + row)
        with self.assertRaisesRegex(ValueError, "unexpected absence marker"):
            parse(row.replace("n.p.", "unknown"))

    def test_missing_or_inconsistent_evidence_does_not_pass(self):
        expected = independent.derive_support(self.tables, self.inventory, self.selected)
        independent.check_support(expected, expected.copy())
        for key, value in expected.items():
            changed = {**expected, key: value + 1 if type(value) is int else "changed"}
            with self.subTest(key=key), self.assertRaises(ValueError):
                independent.check_support(expected, changed)
        for wrong in ({}, {**expected, "extra": 0}, {**expected, "fnq_partial_total_series_of_3": True},
                      {**expected, "fnq_complete_series_of_4": 1.0}):
            with self.assertRaises(ValueError):
                independent.check_support(expected, wrong)

    def test_impossible_status_count_or_state_disagreement_fails(self):
        for count in (-1, 13, True):
            self.tables[3][("Qld", "30001", "Example 1", "Total", "Total")] = count
            with self.assertRaises(ValueError):
                independent.derive_support(self.tables, self.inventory, self.selected)
        self.tables[3][("Qld", "30001", "Example 1", "Total", "Total")] = 0
        self.inventory["30001"] = ("Example 1", "1")
        with self.assertRaises(ValueError):
            independent.derive_support(self.tables, self.inventory, self.selected)


if __name__ == "__main__":
    unittest.main()
