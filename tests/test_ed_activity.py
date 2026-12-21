# SPDX-License-Identifier: Apache-2.0
"""Fictional quarterly attendance totals, with no data dependencies."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import ed_activity as ed
from tools import ed_feed_coverage as feed


def table():
    return [["123", "Example", "Mar-26", triage, "hidden", *([""] * 10)]
            for triage in ("1", "2", "3", "4", "5")] + [
        ["123", "Example", "Mar-26", "ALL", "76", *([""] * 10)]
    ]


def read(rows, selection=None):
    return ed.selected(rows, "Mar-26", selection or {"123": "Example"})


class ActivityTests(unittest.TestCase):
    def test_reads_published_all_only_with_locator(self):
        self.assertEqual(read(table()), {"123": {"line": 7, "attendances": 76}})
        rows = table()
        rows[-1][4] = "0"
        self.assertEqual(read(rows)["123"]["attendances"], 0)
        rows.reverse()
        self.assertEqual(read(rows)["123"]["line"], 2)

    def test_no_inversion_or_recovery_of_withheld_totals(self):
        for value in ("-", "n.p.", "", "1.0", "-1", "01", " 1", "１", "10%"):
            rows = table()
            rows[-1][4] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                read(rows)

    def test_both_sides_of_identity_and_period_must_agree(self):
        for i, value in ((0, "0123"), (1, "Other"), (2, "Jun-26"), (3, "5")):
            rows = table()
            rows[1][i] = value
            with self.subTest(field=i), self.assertRaises(ValueError):
                read(rows)

    def test_alternate_code_or_new_absent_unit_needs_review(self):
        for code, label in (("0123", "Elsewhere"), ("0220", "Elsewhere"),
                            ("220", "Elsewhere"), ("900", "Gordonvale")):
            extra = [[code, label, *row[2:]] for row in table()]
            with self.subTest(code=code), self.assertRaises(ValueError):
                read(table() + extra)

    def test_no_duplicate_missing_or_ragged_group(self):
        rows = table()
        for incomplete in (rows[:-1], rows[1:], rows + rows, rows[:-1] + [rows[-1][:-1]]):
            with self.assertRaises(ValueError):
                read(incomplete)
        with self.assertRaises(ValueError):
            read(rows, {"123": "Example", "124": "Elsewhere"})

    def test_reference_uses_both_code_and_name_and_rejects_duplicates(self):
        ed.check_code("00123  EXAMPLE HOSPITAL", "123", "Example")
        for text in ("00124 EXAMPLE HOSPITAL", "00123 NOT EXAMPLE HOSPITAL",
                     "00123 EXAMPLE HOSPITAL\n00123 EXAMPLE HOSPITAL", "00123 EXAMPLE HOSPITAL ANNEX"):
            with self.assertRaises(ValueError):
                ed.check_code(text, "123", "Example")

    def test_qld_remains_a_separate_published_row(self):
        rows = table()
        state = [["99999", "Queensland", *row[2:]] for row in rows]
        state[-1][4] = "1000"
        values = read(rows + state, {"123": "Example", "99999": "Queensland"})
        self.assertEqual(values["99999"]["attendances"], 1000)
        self.assertEqual(values["123"]["attendances"], 76)

    def test_missing_source_blocks_replay(self):
        with self.assertRaisesRegex(ValueError, "source file unavailable"):
            ed.extract(ed.EVIDENCE)


class FeedCoverageTests(unittest.TestCase):
    def test_missing_feed_row_is_not_missing_emergency_service(self):
        report = feed.compare(["00001", "00002"], [{"FacilityCode": "00001"}])
        self.assertEqual(report["facilities"]["00002"], {
            "service_directory_listed": True,
            "wait_feed_row_present": False,
            "reported_wait_minutes": None,
            "current_operation": None,
            "staffed_capacity": None,
            "reported_treatment_spaces": None,
            "treatment_spaces_updated_date": None,
            "data_uploaded_timestamp": None,
        })
        self.assertFalse(report["source_admitted"])
        self.assertFalse(report["release_authorised"])
        self.assertIsNone(report["hhs_capacity"])

    def test_present_row_does_not_establish_wait_or_current_operation(self):
        report = feed.compare(["00001"], [{
            "FacilityCode": "00001", "NumberOfTreatmentSpaces": 9,
            "TreatmentSpacesUpdatedDate": "2024-08-15T00:00:00",
            "DataUploadedTimestamp": "2025-01-09T14:00:00",
        }])
        item = report["facilities"]["00001"]
        self.assertTrue(item["wait_feed_row_present"])
        self.assertEqual(item["reported_treatment_spaces"], 9)
        self.assertEqual(item["treatment_spaces_updated_date"], "2024-08-15T00:00:00")
        self.assertEqual(item["data_uploaded_timestamp"], "2025-01-09T14:00:00")
        self.assertIsNone(item["reported_wait_minutes"])
        self.assertIsNone(item["current_operation"])
        self.assertIsNone(item["staffed_capacity"])

    def test_codes_remain_exact_text_with_leading_zeroes(self):
        report = feed.compare(["00001", "00010"], [{"FacilityCode": "00010"}])
        self.assertFalse(report["facilities"]["00001"]["wait_feed_row_present"])
        self.assertTrue(report["facilities"]["00010"]["wait_feed_row_present"])
        for bad in (1, "1", "0001", "００００１", "00001 "):
            with self.subTest(code=bad), self.assertRaises(ValueError):
                feed.compare([bad], [])
            with self.subTest(feed_code=bad), self.assertRaises(ValueError):
                feed.compare(["00001"], [{"FacilityCode": bad}])

    def test_duplicate_rows_and_unqualified_space_values_refused(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            feed.compare(["00001"], [{"FacilityCode": "00001"}] * 2)
        for spaces in (True, -1, "9", 9.5):
            with self.subTest(spaces=spaces), self.assertRaises(ValueError):
                feed.compare(["00001"], [{"FacilityCode": "00001", "NumberOfTreatmentSpaces": spaces}])
        with self.assertRaises(ValueError):
            feed.compare(["00001"], [{"FacilityCode": "00001", "TreatmentSpacesUpdatedDate": 20240815}])


if __name__ == "__main__":
    unittest.main()
