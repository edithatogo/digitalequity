# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for the Queensland traffic census exposure supplement."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fnq_traffic as ft


def segment(start=0, end=1.25, site=9, positive=10, negative=5, **options):
    values = {
        "TRAFFIC_YEAR": 2023,
        "COLLECTION_YEAR": 2023,
        "ROAD_SECTION_ID": "20A",
        "ROAD_NAME": "FICTIONAL",
        "SITE_ID": site,
        "SITE_TYPE": "P",
        "SITE_THROUGH_DISTANCE": start,
        "SEG_START_THROUGH_DISTANCE": start,
        "SEG_END_THROUGH_DISTANCE": end,
        "DISTRICT_ID": 403,
        "DISTRICT_NAME": "Far North",
    }
    values.update(options)
    return [
        values | {"TRAVEL_DIRECTION": d, "AADT": n}
        for d, n in zip(
            ("WITH GAZETTAL", "AGAINST GAZETTAL", "BOTH DIRECTIONS"),
            (positive, negative, positive + negative),
        )
    ]


class TrafficTests(unittest.TestCase):
    def test_directional_subtotals_are_not_added_twice(self):
        rows = segment() + segment(1.25, 2, site=10, positive=5)
        result = ft.inspect_year(rows[::-1], 2023, set())
        self.assertEqual(result["direction_rows"], 6)
        self.assertEqual(
            result["all_published"],
            {
                "segments": 2,
                "represented_metres": 2000,
                "estimated_vehicle_metres_per_day": 26250,
                "estimated_vehicle_metres_in_year": 9581250,
            },
        )
        self.assertEqual(result["all_published"], result["same_year_screened"])
        self.assertEqual(result["section_20A"], result["all_published"])
        self.assertIsNone(result["observed_event_vehicle_km"])
        self.assertIsNone(result["crash_rate"])

    def test_no_gap_fill_or_distinct_site_assumption(self):
        rows = segment(1, 2) + segment(2.25, 4, SITE_THROUGH_DISTANCE=1)
        out = ft.inspect_year(rows, 2023, set())
        self.assertEqual(out["internal_gap_metres"], 250)
        self.assertEqual(out["nonzero_section_starts"], 1)
        self.assertEqual(out["all_published"]["represented_metres"], 2750)
        self.assertEqual(out["distinct_sites"], 1)
        self.assertEqual(out["outside_segment"], 1)
        self.assertEqual(out["same_year_screened"]["segments"], 1)

    def test_uncertain_coverage_is_explicit(self):
        rows = (
            segment(COLLECTION_YEAR=2018)
            + segment(1.25, 4, site=12)
            + segment(4, 5, site=13, positive=0, negative=0)
        )
        out = ft.inspect_year(rows, 2023, {("20A", 12)})
        self.assertEqual(out["older_collection"], 1)
        self.assertEqual(out["publication_caution"], 1)
        self.assertEqual(out["reported_zero"], 1)
        self.assertEqual(out["same_year"]["segments"], 2)
        self.assertEqual(out["same_year_screened"]["segments"], 0)
        self.assertIsNone(out["same_year_screened"]["estimated_vehicle_metres_per_day"])
        self.assertEqual(out["all_published"]["segments"], 3)

    def test_no_substitution_for_missing_or_zero(self):
        out = ft.inspect_year(segment(positive=0, negative=0), 2023, set())
        self.assertEqual(out["all_published"]["estimated_vehicle_metres_per_day"], 0)
        with self.assertRaises(ValueError):
            ft.inspect_year([], 2023, set())

    def test_calendar_days_match_traffic_year(self):
        rows = segment(end=1, TRAFFIC_YEAR=2024, COLLECTION_YEAR=2024)
        out = ft.inspect_year(rows, 2024, set())
        self.assertEqual(out["all_published"]["estimated_vehicle_metres_in_year"], 15000 * 366)
        self.assertEqual(out, ft.inspect_year(list(reversed(rows)), 2024, set()))

    def test_refuse_duplicate_partial_conflicting_and_overlap(self):
        rows = segment()
        for invalid in (
            rows * 2,
            rows[:2],
            rows[1:],
            rows + segment(0.5, 1.5, site=11),
            [rows[0] | {"AADT": 1}] + rows[1:],
            [rows[0] | {"COLLECTION_YEAR": 2018}] + rows[1:],
            [rows[0] | {"TRAVEL_DIRECTION": "UNKNOWN"}] + rows[1:],
        ):
            with self.subTest(rows=invalid), self.assertRaises(ValueError):
                ft.inspect_year(invalid, 2023, set())
        with self.assertRaises(ValueError):
            ft.inspect_year(rows, 2023, {("20A", 8)})

    def test_secondary_release_is_checked_without_pooling_or_silent_deduplication(self):
        primary = segment() + segment(2, 3) + segment(4, 5) + segment(5, 6)
        separate = segment() + segment(2, 3) * 2 + segment(4, 5, positive=12) + segment(5, 6.1)
        report = ft.compare_editions(primary, separate, 2023)
        self.assertEqual(report["extra_secondary_direction_rows"], 3)
        self.assertEqual(report["conflicting_direction_rows"], 2)
        self.assertEqual(report["changed_fields"], {"AADT": 2})
        self.assertEqual(report["primary_only_direction_rows"], 3)
        self.assertEqual(report["secondary_only_direction_rows"], 3)
        self.assertEqual(report["agreed_unique_segments"]["segments"], 1)
        self.assertEqual(report["agreed_unique_segments"]["represented_metres"], 1250)
        self.assertEqual(report, ft.compare_editions(primary[::-1], separate[::-1], 2023))
        with self.assertRaises(ValueError):
            ft.compare_editions(primary, separate + [separate[0] | {"AADT": 3}], 2023)
        with self.assertRaises(ValueError):
            ft.compare_editions(primary * 2, separate, 2023)

    def test_publication_time_is_separate_from_road_status(self):
        def statement(identifier, when, **changes):
            item = {
                "@type": "NewsArticle",
                "author": {"name": "The State of Queensland"},
                "mainEntityOfPage": "/statements/" + identifier,
                "publisher": {"name": "The State of Queensland"},
                "articleBody": "Captain Cook Highway",
                "datePublished": when,
            } | changes
            return ('<script type="application/ld+json">' + json.dumps(item) + "</script>").encode()

        raw = statement("99525", "2024-01-19T22:23:00Z")
        self.assertEqual(ft.notice_date(raw, "99525"), "2024-01-20")
        for bad in (
            raw * 2,
            raw.replace(b"99525", b"99463"),
            raw.replace(b"Z", b""),
            raw.replace(b"Captain Cook", b"Unknown"),
            raw.replace(b"Queensland", b"XX"),
        ):
            with self.assertRaises(ValueError):
                ft.notice_date(bad, "99525")
        dates = {"99398": "2023-12-22", "99463": "2024-01-10", "99525": "2024-01-20"}
        result = ft.corridor(dates, [ft.ROAD_NAME] * 3)
        self.assertEqual(
            [r["status"] for r in result["reports"]],
            ["reported_closed", "forecast_only", "reported_reopened_with_controls"],
        )
        self.assertIsNone(result["duration_hours"])
        self.assertIsNone(result["affected_segment_ids"])
        self.assertIsNone(result["lost_vehicle_km"])
        with self.assertRaises(ValueError):
            ft.corridor(dates, [ft.ROAD_NAME, "FICTIONAL", ft.ROAD_NAME])
        with self.assertRaises(ValueError):
            ft.corridor(dates | {"99525": "2024-01-19"}, [ft.ROAD_NAME] * 3)
        with self.assertRaises(ValueError):
            ft.corridor({"99463": "2024-01-10"}, [ft.ROAD_NAME] * 3)

    def test_same_section_must_have_one_name(self):
        with self.assertRaises(ValueError):
            ft.inspect_year(segment() + segment(2, 3, ROAD_NAME="DIFFERENT"), 2023, set())

    def test_refuse_bad_identity_counts_or_chainage(self):
        for field, bad in (
            ("DISTRICT_NAME", "Elsewhere"),
            ("DISTRICT_ID", 404),
            ("TRAFFIC_YEAR", 2025),
            ("ROAD_SECTION_ID", "20A "),
            ("ROAD_NAME", ""),
            ("SITE_ID", True),
            ("SITE_TYPE", "UNKNOWN"),
            ("COLLECTION_YEAR", 2024),
            ("AADT", False),
            ("AADT", -1),
            ("AADT", None),
            ("SITE_THROUGH_DISTANCE", float("nan")),
            ("SEG_START_THROUGH_DISTANCE", -1),
            ("SEG_END_THROUGH_DISTANCE", 0),
            ("SEG_START_THROUGH_DISTANCE", 0.0001),
            ("SEG_END_THROUGH_DISTANCE", True),
        ):
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                ft.inspect_year([r | {field: bad} for r in segment()], 2023, set())


if __name__ == "__main__":
    unittest.main()
