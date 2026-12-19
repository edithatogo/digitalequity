# SPDX-License-Identifier: Apache-2.0
"""Synthetic support, leakage and refusal checks for BITRE segment summaries."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bitre_support as bs


def observation(oid=1, parent=7, speed=41, area="Cairns", dim="hour", period="08", **fields):
    return (
        dict(
            objectid=oid,
            osm_id=parent,
            med_speed=speed,
            segment_length=1,
            state_name_2021="Queensland",
            lga_name_2022=area,
            type="primary",
            name="Example",
            **{dim: period},
        )
        | fields
    )


def profile(dim, parent, speed):
    return [
        observation(oid=parent * 100 + i, parent=parent, speed=speed + i, dim=dim, period=t)
        for i, t in enumerate(bs.PERIODS[dim])
    ]


def month(**options):
    return observation(dim="month", period="April", **options)


class SupportTests(unittest.TestCase):
    def test_agreeing_boundary_fragments_are_not_independent_records(self):
        hr = [observation(), observation(oid=2, area="Mareeba", segment_length=0.3)]
        mo = [month(), month(oid=2, area="Mareeba", segment_length=0.3)]
        out = bs.audit(hr, mo)
        self.assertEqual(out["parents"], 1)
        self.assertEqual(out["fragments"], 2)
        self.assertEqual(out["hour"]["rows"], 2)
        self.assertEqual(out["hour"]["available_parent_bins"], 1)
        self.assertEqual(out["hour"]["extra_fragment_rows"], 1)
        self.assertEqual(out["hour"]["absent_parent_bins"], 23)
        self.assertEqual(out["month"]["absent_parent_bins"], 11)
        self.assertEqual(out["parents_present_in_both"], 1)
        self.assertIsNone(out["observed_trip_seconds"])
        self.assertIsNone(out["validated_score"])
        self.assertFalse(out["eligible_for_calibration"])

    def test_fragment_missing_disagreement_zero_and_null_are_distinct(self):
        hr = [
            observation(),
            observation(oid=2, area="Mareeba", speed=20),
            observation(oid=3, parent=8, speed=0),
            observation(oid=4, parent=9, speed=None),
        ]
        out = bs.audit(hr, [month()])
        self.assertEqual(out["hour"]["conflicting_parent_bins"], 1)
        self.assertEqual(out["hour"]["null_parent_bins"], 1)
        self.assertEqual(out["hour"]["zero_parent_bins"], 1)
        self.assertEqual(out["hour"]["available_parent_bins"], 1)
        self.assertEqual(out["month"]["absent_parent_bins"], 35)
        self.assertEqual(out["month"]["partial_parent_bins"], 1)
        self.assertIsNone(out["hour"]["median_within_parent_span_kmh"])

    def test_keep_full_support_separate_and_stable(self):
        hr = profile("hour", 4, 10) + profile("hour", 3, 0) + [observation(parent=6)]
        mo = profile("month", 4, 11) + [month(parent=8)]
        out = bs.audit(hr, mo)
        self.assertEqual(out, bs.audit(hr[::-1], mo[::-1]))
        self.assertEqual(out["parents"], 4)
        self.assertEqual(out["parents_present_in_both"], 1)
        self.assertEqual(out["parents_complete_in_both"], 1)
        self.assertEqual(out["hour"]["parents_complete"], 2)
        self.assertEqual(out["hour"]["parents_complete_positive"], 1)
        self.assertEqual(out["hour"]["median_within_parent_span_kmh"], 23)
        self.assertEqual(out["month"]["median_within_parent_span_kmh"], 11)
        self.assertIsNone(out["independent_vehicles"])

    def test_decimal_support_retains_published_speed_precision(self):
        hr = [x | {"med_speed": 40.1} for x in profile("hour", 4, 40)]
        hr[-1]["med_speed"] = 60.3
        report = bs.audit(hr, [month()])
        self.assertEqual(report["hour"]["median_within_parent_span_kmh"], 20.2)

    def test_refuse_identity_drift_or_repeated_keys(self):
        x = observation()
        for rows in ([x, x], [x, x | {"objectid": 2}], [x, x | {"osm_id": 8}]):
            with self.assertRaises(ValueError):
                bs.audit(rows, [month()])
        for attr in ({"name": "Other"}, {"segment_length": 2}, {"type": "trunk"}):
            with self.assertRaises(ValueError):
                bs.audit([x], [month(**attr)])

    def test_refuse_malformed_unaligned_support(self):
        for field, bad in (
            ("hour", "24"),
            ("hour", "8"),
            ("osm_id", 1.1),
            ("osm_id", False),
            ("segment_length", 0),
            ("segment_length", True),
            ("med_speed", -1),
            ("med_speed", float("nan")),
            ("med_speed", True),
            ("objectid", 0),
            ("type", "service"),
            ("state_name_2021", "Other"),
            ("lga_name_2022", ""),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bs.audit([observation() | {field: bad}], [month()])
        with self.assertRaises(ValueError):
            bs.audit([observation()], [month() | {"month": "Unknown"}])
        with self.assertRaises(ValueError):
            bs.audit([], [month()])

    def test_page_id_manifest_and_transfer_flags(self):
        rows = [observation(), observation(oid=2, parent=9)]
        page = {
            "exceededTransferLimit": False,
            "objectIdFieldName": "objectid",
            "features": [{"attributes": r} for r in rows],
        }
        self.assertEqual(bs.collect([2, 1], [page]), rows)
        for ids, pages in (
            ([1, 1], [page]),
            ([1], [page]),
            ([1, 2], [page, page]),
            ([1, 2], [page | {"exceededTransferLimit": True}]),
            ([1, 2, 3], [page]),
            ([True, 2], [page]),
            ([1, 2], [page | {"features": page["features"][::-1]}]),
        ):
            with self.assertRaises(ValueError):
                bs.collect(ids, pages)


if __name__ == "__main__":
    unittest.main()
