# SPDX-License-Identifier: Apache-2.0
"""Check award arithmetic and refusal of unobserved incremental costs."""

import copy
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import mbsp_funding_audit as audit


class DisplayPrecisionTests(unittest.TestCase):
    def test_printed_precision_and_touching_endpoints(self):
        whole = audit.millions("3")
        decimal = audit.millions("3.0")
        precise = audit.millions("3.00")
        self.assertEqual(whole, (2500000, 3500000))
        self.assertEqual(decimal, (2950000, 3050000))
        self.assertEqual(precise, (2995000, 3005000))
        self.assertTrue(audit.overlap(decimal, (3050000, 3100000)))
        self.assertFalse(audit.overlap(decimal, (3050001, 3100000)))
        self.assertEqual(audit.millions("0.00"), (0, 5000))

    def test_denominator_search_is_exact_for_fractional_boundaries(self):
        self.assertEqual(audit.denominators((100, 101), 10), (10, 10))
        self.assertEqual(audit.denominators((105, 105), 10), (10, 11))
        self.assertIsNone(audit.denominators((11, 18), 10))
        self.assertIsNone(audit.denominators((0, 1), 10))
        self.assertEqual(audit.denominators((9999999, 10000000), 1000000), (10, 10))
        self.assertEqual(audit.denominators((Fraction(19, 2), Fraction(19, 2)), 10), (1, 1))

    def test_malformed_value_never_implies_zero(self):
        for item in ("", "-1", "010", "1e3", "0.123", "1.0 ", "1.", "n/a", "1,2", 0, False, None):
            with self.subTest(item=item), self.assertRaises(ValueError):
                audit.millions(item)
        for count in (-1, True, 0, 2.0, "2"):
            with self.assertRaises(ValueError):
                audit.denominators((0, 1000000), count)
        for broken in ((11, 10), (-10, 12), (True, 11), (0, 1.0)):
            with self.assertRaises(ValueError):
                audit.denominators(broken, 10)

    def test_completed_denominator_and_full_unit_sensitivity_are_separate(self):
        row = audit.Funding("Round 2", 4, 3, "1.0", 270000, "0.30", "0.10")
        result = audit.compare(row, "0.9")
        self.assertFalse(result["funded"])
        self.assertTrue(result["wider_funded"])
        self.assertFalse(result["completed"])
        self.assertTrue(result["conditional_tax_factor"])
        self.assertFalse(result["any_integer"])
        pending = audit.Funding("Round 7", 4, None, "1.0", 250000, "0.30", "0.10")
        self.assertIsNone(audit.compare(pending, "0.9")["completed"])

    def test_wider_interval_can_admit_a_different_count_or_none(self):
        row = audit.Funding("Round 2", 5, 3, "1.0", 270000, "0.30", "0.10")
        result = audit.compare(row, "0.9")
        self.assertEqual(result["wider_integer_range"], [4, 4])
        self.assertFalse(result["wider_funded"])
        self.assertIsNone(audit.compare(row._replace(average=600000), "0.9")["wider_integer_range"])
        self.assertEqual(audit.compare(row._replace(average=50000), "0.9")["wider_integer_range"], [18, 22])

    def test_weighted_solutions_require_complete_matching_count(self):
        row = audit.Funding("Round 3", 4, None, "1.0", 250000, "0.30", "0.10")
        sequence = ["Macrocell", "Macrocell (4G upgrade)", "Macro cell", "Small cell"]
        self.assertTrue(audit.mixture(row, sequence))
        self.assertFalse(audit.mixture(row, ["Macrocell"] * 4))
        for kinds in (sequence[:3], sequence * 2, [None] * 4):
            self.assertIsNone(audit.mixture(row, kinds))
        for bad in ("macro", "Unspecified", None):
            with self.assertRaises(ValueError):
                audit.mixture(row, [*sequence[:3], bad])

    def test_count_changes_require_review(self):
        for funded, built in ((0, 0), (3, 4), (4, -1), (True, 1), (1, True), (3, 1.0)):
            with self.assertRaises(ValueError):
                audit.compare(audit.Funding("Round 1", funded, built, "1", 250000, "0.1", "0.2"), "0.9")

    def test_mixture_rejects_boolean_and_inconsistent_upgrade(self):
        base = audit.Funding("Round 2", 1, 1, "1", 123456, "0.1", "0.2")
        with self.assertRaises(ValueError):
            audit.mixture(base._replace(funded=True), ["Small cell"])
        with self.assertRaises(ValueError):
            audit.mixture(base, ["Macrocell (4G upgrade)"])
        with self.assertRaises(ValueError):
            audit.millions("2.4", wider=1)

    def test_exact_and_disjoint_intervals(self):
        low = (1000000, 1000000)
        self.assertEqual(audit.denominators(low, 1000000), (1, 1))
        coarser = audit.millions("1.2")
        self.assertFalse(audit.overlap(low, coarser))

    def test_no_gap_reclassification(self):
        observed = audit.status(10, 4, 3, 3, 1)
        self.assertEqual(observed["arithmetic_remainder"], 3)
        self.assertIsNone(observed["cancelled"])
        self.assertIsNone(observed["attributable_site_cost"])
        for bad in ((10, 6, 6, 5, 1), (10, 5, 2, 0, 4), (4, 1, 2, 1, False)):
            with self.assertRaises(ValueError):
                audit.status(*bad)


class GateTests(unittest.TestCase):
    def test_refuse_promoted_study_and_missing_blocker(self):
        frozen = audit.prior_study()
        self.assertEqual(audit.review(frozen)["economic_blockers"], 8)
        for family in ("economic", "causal"):
            for change in ("omit", "pass", "repeat"):
                doc = copy.deepcopy(frozen)
                blockers = doc[family]["blockers"]
                if change == "omit":
                    blockers.pop()
                elif change == "pass":
                    blockers[0]["status"] = "passed"
                else:
                    blockers[1] = copy.deepcopy(blockers[0])
                with self.assertRaises(ValueError):
                    audit.review(doc)
        for outcome in ("causal_effect", "icer", "qaly_gain"):
            with self.assertRaises(ValueError):
                audit.review(dict(frozen, **{outcome: 0}))

    def test_failure_before_parser_if_file_missing(self):
        with patch.object(audit, "pages") as parser, self.assertRaises(ValueError):
            try:
                audit.replay(Path("/no/editions"), Path("/no/timing"))
            finally:
                parser.assert_not_called()


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    if len(sys.argv) != 5 or sys.argv[3] != "--timing":
        raise SystemExit("expected --sources DIR --timing DIR")
    base, timing = Path(sys.argv[2]), Path(sys.argv[4])
    del sys.argv[1:]

    class NativeTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.result = audit.replay(base, timing)

        def test_changed_tax_basis_or_status_cannot_reuse_unchanged_numbers(self):
            body = audit.pages((base / "mbsp-eval.pdf").read_bytes(), 28, 28)[28]
            for before, after in (
                ("inclusive", "exclusive"),
                ("31 round", "30 round"),
                ("In Progress", "0"),
                ("Macro Cell funded", "Macro Cell built"),
            ):
                self.assertIn(before, body)
                with self.subTest(before=before), self.assertRaises(ValueError):
                    audit.evaluation(body.replace(before, after))

        def test_status_decoder_refuses_missing_or_displaced_count(self):
            text = audit.pages((base / "mbsp-eval.pdf").read_bytes(), 20, 28)
            rows = audit.evaluation(text[28])
            paragraph = " ".join(text[20].split())
            for before, after in (("206", "207"), ("1,133", "1,,133"), ("October 2024", "October 2023")):
                self.assertIn(before, paragraph)
                with self.subTest(before=before), self.assertRaises(ValueError):
                    audit.programme_counts(paragraph.replace(before, after), rows)

        def test_funding_does_not_time_activations(self):
            assignments = self.result["counts"]
            self.assertEqual(assignments["funded"], 1400)
            self.assertEqual(assignments["on_air"], 1133)
            self.assertEqual(assignments["arithmetic_remainder"], 61)
            self.assertIsNone(assignments["cancelled"])
            self.assertEqual(self.result["workbook_disagreement"], ["Round 5A"])

        def test_consistency_masks_different_denominators(self):
            rounds = self.result["round_checks"]
            self.assertEqual(
                [g for g, v in rounds.items() if not v["funded"]],
                ["Round 3", "Round 5", "Round 6", "Round 7"],
            )
            self.assertEqual(
                [g for g, v in rounds.items() if not v["wider_funded"]], ["Round 3", "Round 5"]
            )
            self.assertEqual([g for g, v in rounds.items() if v["mix"] is False], ["Round 3"])
            self.assertIsNone(rounds["Round 5A"]["mix"])
            self.assertTrue(all(v["conditional_tax_factor"] for v in rounds.values()))
            self.assertEqual(sum(x["completed"] is False for x in rounds.values()), 6)
            self.assertEqual(sum(x["completed"] is None for x in rounds.values()), 2)

        def test_wider_alternatives_exclude_the_observed_denominators(self):
            for group, published, alternative in (("Round 3", 102, 103), ("Round 5", 182, 181)):
                with self.subTest(group=group):
                    result = self.result["round_checks"][group]
                    self.assertFalse(result["any_integer"])
                    self.assertFalse(result["wider_funded"])
                    low, high = result["wider_integer_range"]
                    self.assertEqual((low, high), (alternative, alternative))
                    self.assertFalse(low <= published <= high)

        def test_no_icer_from_awards(self):
            study = self.result["study"]
            self.assertEqual((study["economic_blockers"], study["causal_blockers"]), (8, 9))
            self.assertEqual(study["status"], "not_estimable")
            for code in ("causal_effect", "qaly_gain", "icer", "local_marginal_unit_cost"):
                self.assertIsNone(study[code])


if __name__ == "__main__":
    unittest.main()
