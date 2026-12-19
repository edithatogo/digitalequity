# SPDX-License-Identifier: Apache-2.0
"""Fictional card tables. No real counts or item rates are part of CI."""
import csv
import io
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import mbs_enrolment_support as m


def sample():
    def row(label, n):
        return [label] + [str(n)] * 8 + [str(n * 8)]
    return [["Table 2.2: Medicare - Enrolment Data as at February 28, 2026"] + [""] * 9,
            [""] * 10, ["Number of cards with", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "ACT", "NT", "Australia"],
            row("1 person", 2), row("2 persons", 3),
            *(row(f"{k} persons", 0) for k in range(3, 13)),
            row("Total number of cards", 5), row("Total eligible persons", 6),
            row("Total persons on cards", 8), row("Persons on two or more cards", 1),
            ["Average persons per card"] + ["1.60"] * 9]


def render(rows):
    f = io.StringIO()
    csv.writer(f).writerows(rows)
    return f.getvalue().encode("utf-8-sig")


class EnrolmentSupportTests(unittest.TestCase):
    def test_eligible_is_separate_from_cards_entries_and_naive_subtraction(self):
        values = m.read_table(render(sample()), "2026-02")
        self.assertEqual(values, dict.fromkeys(m.STATES, 6))
        self.assertNotIn("Australia", values)

    def test_october_changed_header_and_counts(self):
        x = sample()
        x[0][0] = "Medicare - Enrolment Data as at 31OCT2026"
        self.assertEqual(m.read_table(render(x), "2026-10")["QLD"], 6)
        with self.assertRaises(ValueError):
            m.read_table(render(x), "2026-09")

    def test_period_order_labels_and_footnotes_are_not_interchangeable(self):
        for line, col, wrong in ((0, 0, "Table 2.2: Medicare - Enrolment Data as at February 27, 2026"),
                                 (2, 2, "NSW/ACT"), (2, 2, "NSW"), (2, 9, "AUS"),
                                 (10, 0, "8+ persons"), (16, 0, "Total persons on cards")):
            x = sample()
            x[line][col] = wrong
            with self.subTest(line=line, col=col, value=wrong), self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")
        for x in (sample()[:-1], sample() + [sample()[-1]]):
            with self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")

    def test_suppression_missing_and_noncanonical_counts_are_never_imputed(self):
        for token in ("..", "n.p.", "6.0", "-1", "06", "6,00", "", " 6", "６"):
            x = sample()
            x[16][1] = token
            with self.subTest(token=token), self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")
        x = sample()
        x[16][1], x[16][-1] = "0", "42"
        with self.assertRaises(ValueError):
            m.read_table(render(x), "2026-02")

    def test_national_margins_and_card_multiplicities_must_reconcile(self):
        for line in range(3, 19):
            x = sample()
            x[line][-1] = str(int(x[line][-1]) + 1)
            with self.subTest(line=line), self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")
        for line in (15, 17):
            x = sample()
            x[line][-1], x[line][2] = str(int(x[line][-1]) + 1), str(int(x[line][2]) + 1)
            with self.subTest(line=line), self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")

    def test_one_snapshot_per_state_month_for_two_items_no_rate(self):
        rows = [{"processing_month": p, "item": i, "state": s}
                for p in m.MONTHS for i in m.ITEMS for s in m.STATES]
        eligible = {p: dict.fromkeys(m.STATES, 6) for p in m.MONTHS}
        result = m.compare(rows, eligible)
        self.assertEqual(len(result["snapshots"]), 96)
        self.assertEqual(result["published_item_cells"], 192)
        self.assertIsNone(result["population_rate"])
        self.assertFalse(result["release_authorised"])
        self.assertEqual(set(result["holds"]), {"allocation_basis", "suppression", "denominator"})
        for bad in (rows[:-1], rows + [rows[0]], rows[1:] + [rows[-1]], rows[1:] + [dict(rows[0], state="NSW/ACT")]):
            with self.assertRaises(ValueError):
                m.compare(bad, eligible)
        for change in ("absent", "additional"):
            broken = deepcopy(eligible)
            if change == "absent":
                del broken["2026-02"]["QLD"]
            else:
                broken["2026-02"]["Australia"] = 48
            with self.assertRaises(ValueError):
                m.compare(rows, broken)

    def test_implausible_values_and_averages_do_not_pass(self):
        for record, field, token in ((19, 4, "1.61"), (19, 4, "nan"), (19, 4, "1.596"),
                                     (19, 9, "n.p."), (17, 3, "9")):
            x = sample()
            x[record][field] = token
            with self.subTest(record=record, field=field, token=token), self.assertRaises(ValueError):
                m.read_table(render(x), "2026-02")

    def test_aggregate_field_must_match_the_external_annual_comparison(self):
        from verify_mbs_enrolment import compare_totals
        observations = {"2024-06": (1011111, 1900000), "2025-06": (1234567, 2200000),
                        "2026-06": (1330000, 2340000)}
        page = ("Table 3: Medicare enrolments\nPeople enrolled at 30 June 1.9 million 2.2 million 2.3 million\n"
                "Active cards at 30 June 1.0 million 1.2 million 1.3 million\n")
        self.assertEqual(compare_totals(page, observations), 6)
        for wrong in (page + page, page.replace("2.2", "2.3"), page.replace("Active cards", "Total cards")):
            with self.assertRaises(ValueError):
                compare_totals(wrong, observations)

    def test_pinned_catalogue_and_external_claim_report_only(self):
        lock = m.load_lock()
        self.assertEqual(set(lock["resources"]), set(m.MONTHS))
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "catalogue.json").write_bytes(b"{}")
            altered = root / "altered.json"
            altered.write_bytes(b"{}")
            dest = root / "output.json"
            with self.assertRaises(ValueError):
                m.run(root, altered, dest)
            self.assertFalse(dest.exists())
