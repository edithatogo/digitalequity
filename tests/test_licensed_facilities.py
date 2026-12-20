# SPDX-License-Identifier: Apache-2.0
"""Synthetic institutions. Neither native PDF tools nor publisher files are needed."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import licensed_facilities as lf


def declaration(name="Example", street="1 Sample St", code=4000, number="1111111X", category="G"):
    return ("PRIVATE", "QLD", name, number, street, "Testville", code, "YES", None,
            category + " - category for testing", None, None)


def office(name="Example", street="1 Sample St", code="4000"):
    return lf.record(name, f"{street} Testville QLD {code}")


class LicenceTests(unittest.TestCase):
    def test_only_exact_text_after_case_whitespace_and_unicode_normalisation(self):
        state = [office("Exa\u0301mple", "1   sample St")]
        fed = [lf.private(declaration(" EXÁMPLE  "))]
        result = lf.compare(state, fed)
        self.assertEqual(result["exact_name_and_address_candidates"], 1)
        self.assertEqual(result["candidate_categories"], {"G": 1})
        for value in ("example", "1111111X", "testville", "4000", "sample st"):
            self.assertNotIn(value, json.dumps(result).lower())
        self.assertIsNone(result["operating_count"])
        self.assertIsNone(result["service_capacity"])
        self.assertFalse(result["source_admitted"])
        self.assertFalse(result["release_authorised"])

    def test_same_name_different_office_stays_unlinked(self):
        for state, reason in ((office(street="1 Sample Street"), "same_postcode_different_address"),
                              (office(code="4001"), "postcode_conflict"),
                              (office(code=""), "absent_postcode")):
            with self.subTest(reason=reason):
                decision = lf.compare([state], [lf.private(declaration())])
                self.assertEqual(decision[reason], 1)
                self.assertEqual(decision["exact_name_and_address_candidates"], 0)
                self.assertEqual(decision["candidate_categories"], {})

    def test_address_only_overlap_never_resolves_names_or_conflicts(self):
        fed = [lf.private(declaration(name="Example.")),
               lf.private(declaration(street="2 Sample St", code=4002, number="2222222X"))]
        decision = lf.compare([office()], fed)
        self.assertEqual(decision["different_name_same_address"], 1)
        self.assertEqual(decision["competing_address_for_name_match"], 1)
        self.assertEqual(decision["postcode_conflict"], 1)
        self.assertEqual(decision["exact_name_and_address_candidates"], 0)

    def test_competing_address_can_cross_either_end_of_a_name_match(self):
        state = [office(name="Example."), office(street="2 Sample St", code="4002")]
        decision = lf.compare(state, [lf.private(declaration())])
        self.assertEqual(decision["different_name_same_address"], 1)
        self.assertEqual(decision["competing_address_for_name_match"], 1)
        self.assertEqual(decision["postcode_conflict"], 1)

    def test_reject_contact_column_spill_and_wrong_record_role(self):
        for value in ("https://example.invalid office QLD 4000", "help@example.invalid QLD 4000"):
            with self.assertRaises(ValueError):
                lf.record("Example", value)
        fed = lf.private(declaration())
        with self.assertRaises(ValueError):
            lf.compare([fed], [fed])

    def test_identity_collisions_block_instead_of_deduplicating(self):
        single = lf.private(declaration())
        for collision in (declaration(street="2 Sample St", number="2222222X"),
                          declaration(name="Other", number="2222222X"),
                          declaration(name="Other", street="2 Sample St")):
            with self.assertRaises(ValueError):
                lf.compare([office()], [single, lf.private(collision)])
        with self.assertRaises(ValueError):
            lf.compare([office(), office()], [single])

    def test_declaration_cannot_be_substituted(self):
        for index, value in ((0, "PUBLIC"), (1, "NSW"), (2, " "), (3, "12345678"),
                             (4, None), (5, False), (6, 4000.0), (6, "4000"), (6, 3000),
                             (9, "H - new"), (9, None)):
            row = list(declaration())
            row[index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                lf.private(row)

    def test_only_terminal_qld_code_in_office_column_is_usable(self):
        self.assertIsNone(office(street="4000 Example Street", code="").postcode)
        for value in ("4123", "4012 Example Street", "Example QLD 1234",
                      "Example QLD 4400 https://example.invalid", "Example QLD 4400 extra"):
            with self.assertRaises(ValueError):
                lf.record("Example", value)

    def test_physical_rows_allow_wrapping_and_ignore_other_columns(self):
        words = [(37.5, 60, "First"), (47.2, 60, "Service"),
                 (37.5, 206, "Example"), (37.5, 252, "QLD"), (47.2, 206, "4000"),
                 (37.5, 420, "excluded.example"), (37.5, 664, "omitted"),
                 (60.8, 60, "Second"), (60.8, 206, "Office"), (60.8, 256, "QLD")]
        rows = lf.page_rows(2, words)
        self.assertEqual(rows, [lf.record("First Service", "Example QLD 4000"),
                                lf.record("Second", "Office QLD")])
        for item in ((49, 60, "ambiguous"), (61, 206, "unexpected")):
            with self.assertRaises(ValueError):
                lf.page_rows(2, [*words, item])

    def test_no_replay_from_repository_or_incomplete_capture(self):
        with self.assertRaisesRegex(ValueError, "source file unavailable"):
            lf.extract(lf.EVIDENCE)


if __name__ == "__main__":
    unittest.main()
