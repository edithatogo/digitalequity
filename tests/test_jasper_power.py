# SPDX-License-Identifier: Apache-2.0
"""Only synthetic service areas and events run in the ordinary suite."""

import sys
import tempfile
import unittest
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import jasper_power as power

AREAS = [(1, "A", "Urban"), (2, "B", "Urban"), (3, "C", "Long Rural")]
PROTOCOL = {"windows": {"short": ["2023-12-13", "2023-12-18"],
                        "extended": ["2023-12-13", "2023-12-24"]},
            "labels": ["A", "B", "C"]}


def row(day=13, key=101, feeder=1, minutes=50, category=5):
    return (f"{day:02}/12/2023", key, feeder, "Urban", "Other", 10, 5, minutes, category)


def report(*rows):
    return power.screen(AREAS, rows, PROTOCOL)


class TestPower(unittest.TestCase):
    def test_one_event_can_cross_areas_and_two_inclusive_windows(self):
        out = report(row(), row(feeder=2), row(day=18, key=102), row(day=24, key=103))
        first, longer = out["windows"].values()
        self.assertEqual(first["all"]["event_ids"], 2)
        self.assertEqual(first["all"]["entries"], 3)
        self.assertEqual(first["all"]["category_entries"], {"5": 3})
        self.assertEqual(first["spanning_multiple_service_areas"], 1)
        self.assertEqual(first["labels"]["A"]["event_ids"], 2)
        self.assertEqual(first["labels"]["B"]["event_ids"], 1)
        self.assertEqual(longer["all"]["event_ids"], 3)
        self.assertEqual(longer["all"]["distinct_dates"], 3)

    def test_fractional_product_at_exact_threshold(self):
        event = row()[:5] + (3, 1.1, 1.8, 5)
        key = "product_gap_over_half_minute_per_interruption"
        self.assertEqual(report(event)["annual"][key], 0)
        self.assertEqual(report((*event[:7], 1.7999, 5))["annual"][key], 1)

    def test_an_empty_screen_does_not_prove_service(self):
        out = report(row(day=5))
        self.assertEqual(out["windows"]["short"]["all"]["entries"], 0)
        self.assertEqual(out["windows"]["extended"]["labels"]["C"]["entries"], 0)
        for name in ("person_hours", "outage_rate", "restored_by", "attributable_events"):
            self.assertIsNone(out[name])
        self.assertFalse(out["telecom_dependence_established"])

    def test_inconsistent_displayed_product_never_replaces_publisher_minutes(self):
        sample = report(row(minutes=55), row(key=102, minutes=56, category=None),
                        row(key=103, minutes=50.00000001), row(key=104, minutes=50))
        self.assertEqual(sample["annual"]["missing_category"], 1)
        self.assertEqual(sample["annual"]["category_entries"], {"5": 3})
        self.assertEqual(sample["annual"]["product_gap_over_half_minute_per_interruption"], 1)
        self.assertNotIn("customer_minutes", sample["annual"])

    def test_duplicate_identifier_for_multiple_feeders_is_not_a_unique_customer(self):
        result = report(row(), row(feeder=2))
        self.assertEqual(result["annual"]["event_ids"], 1)
        self.assertEqual(result["annual"]["entries"], 2)
        self.assertNotIn("customer_count", result)

    def test_ambiguous_feeder_missing_or_wrong_class_is_refused(self):
        for areas, source in [(AREAS + [AREAS[1]], row()), (AREAS, row(feeder=4)),
                              (AREAS, row(feeder=3)), (AREAS[:2], row())]:
            with self.subTest(areas=areas), self.assertRaises(ValueError):
                power.screen(areas, [source], PROTOCOL)

    def test_duplicate_entry_date_drift_and_padding_rejected(self):
        for records in [(row(), row()), (row(), row(day=14, feeder=2)), (row(key=True),),
                        (row(day=32),), (row(minutes=float("nan")),), (row(minutes=-1),),
                        (row(category="explanation"),),
                        (("12/03/2024 extra", *row()[1:]),), (("13/12/2022", *row()[1:]),)]:
            with self.subTest(records=records), self.assertRaises(ValueError):
                report(*records)

    def test_reversed_window_duplicate_label_fails(self):
        for protocol in [dict(PROTOCOL, windows={"bad": ["2023-12-14", "2023-12-13"]}),
                         dict(PROTOCOL, labels=["A", "A"])]:
            with self.assertRaises(ValueError):
                power.screen(AREAS, [row()], protocol)

    def test_serial_and_date_conventions_cannot_hide_duplicates(self):
        self.assertEqual(power.day(45108).isoformat(), "2023-07-01")
        self.assertEqual(power.day("28-Feb-2024").isoformat(), "2024-02-28")
        for value in [True, 45108.25, None, "28-Feb-2024 ", "28-Feb-2023"]:
            with self.assertRaises(ValueError):
                power.day(value)

    def test_source_bundle_is_required(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises((ValueError, OSError)):
            power.replay(Path(tmp))


if __name__ == "__main__":
    unittest.main()
