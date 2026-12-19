# SPDX-License-Identifier: Apache-2.0
"""Fictional daily and instantaneous stage records with distinct quality fields."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_stage as js

BASE = tuple(date(2023, 11, 11) + timedelta(days=i) for i in range(6))
EVENT = tuple(date(2023, 12, 13) + timedelta(days=i) for i in range(6))
DAYS = BASE + EVENT
HEAD = (
    "Time,108999Z,,108999Z,\nand,100.00,,100.00,\n"
    "Date,Level (Metres),,Level (Metres),\n,Min,Qual,Max,Qual\n"
)
POINT = "Time,108999Z,\nand,100.00,\nDate,Level (Metres),\n,Point,Qual\n"


def parse(records, kind="dm"):
    return js.read_stage(records.encode(), "108999Z", kind, DAYS)


def series():
    return HEAD + "".join(f"{d:%d/%m/%Y} 00:00:00,0.000,20, 1.{i:03}, 10\n" for i, d in enumerate(DAYS))


class GaugeTests(unittest.TestCase):
    def test_station_inventory_uses_id_only(self):
        header = b"STATION,STNAME,LATITUDE,LONGITUDE\n"
        selected = b"108999Z,River at Example,0,0\n"
        self.assertEqual(
            js.stations(header + selected + b"201999B,Other,0,0\n", ["108"]),
            {"108999Z": "River at Example"},
        )
        for data in (selected * 2, b"108999Z,,0,0\n", b"1089,River,0,0\n", b""):
            with self.assertRaises(ValueError):
                js.stations(header + data, ["108"])

    def test_named_stage_maximum_and_time_window(self):
        rows = parse(series() + "19/12/2023 00:00:00,0,10,123.000,10\n")
        self.assertEqual(len(rows), 12)
        out = js.pair(rows, {}, BASE, EVENT, {10})
        self.assertEqual(out["event"]["covered_days"], 6)
        self.assertEqual(out["event"]["peak_days"], ["2023-12-18"])
        self.assertEqual(out["event"]["peak_mm"], 1011)
        self.assertEqual(out["difference_mm"], 6)
        self.assertIsNone(out["event"]["point_check"])

    def test_ties_and_negative_change_are_not_truncated(self):
        rows = parse(series().replace("1.000", "2.000").replace("1.010", "1.011"))
        out = js.pair(rows, {}, BASE, EVENT, {10})
        self.assertEqual(out["difference_mm"], -989)
        self.assertEqual(out["event"]["peak_days"], ["2023-12-17", "2023-12-18"])

    def test_complete_window_required_even_if_lost_day_is_not_the_maximum(self):
        for replacement in (", 255", "1.000, 60", "1.000, 40", "1.000, 250", "1.000, 20"):
            rows = parse(series().replace("1.000, 10", replacement))
            result = js.pair(rows, {}, BASE, EVENT, {10})
            self.assertEqual(result["base"]["covered_days"], 5)
            self.assertIsNone(result["difference_mm"])
            self.assertIsNone(result["base"]["peak_mm"])
            self.assertIsNone(result["event"]["peak_mm"])
            relaxed = js.pair(rows, {}, BASE, EVENT, {10, 20})
            self.assertEqual(relaxed["difference_mm"], 6 if replacement.endswith("20") else None)
        self.assertEqual(js.pair({}, {}, BASE, EVENT, {10})["base"]["absent_days"], 6)

    def test_point_check_cannot_replace_a_daily_record(self):
        raw = POINT + "".join(f"{d:%d/%m/%Y} 15:20:00,1.078,10\n" for d in EVENT)
        point = parse(raw, "ps")
        daily = parse(series())
        confirmed = js.pair(daily, point, BASE, EVENT, {10})
        self.assertEqual(confirmed["event"]["point_check"]["peak_mm"], 1078)
        self.assertFalse(confirmed["event"]["point_check"]["same_peak"])
        self.assertEqual(confirmed["event"]["peak_mm"], 1011)
        incomplete = parse(raw.replace("1.078,10", "1.078,60", 1), "ps")
        self.assertIsNone(js.pair(daily, incomplete, BASE, EVENT, {10})["event"]["point_check"])
        self.assertIsNone(js.pair({}, point, BASE, EVENT, {10})["difference_mm"])

    def test_bad_header_duplicate_timestamp_or_invalid_reading(self):
        for bad in (
            series().replace("Max", "Min"),
            series().replace("108999Z", "108999A"),
            series().replace("100.00", "140.00"),
            series().replace("Qual", "Other"),
            series().replace("Metres", "Feet"),
            series().replace("00:00:00", "09:00:00"),
            series().replace("1.001", "nan"),
            series().replace("1.001", "1.1234"),
            series().replace("1.001", "inf"),
            series().replace(" 10\n", " 256\n"),
            series() + series().splitlines()[-1] + "\n",
        ):
            with self.subTest(row=bad[:72]), self.assertRaises(ValueError):
                parse(bad)
        raw = POINT + "13/12/2023 00:00:00,0.100,10\n" * 2
        with self.assertRaises(ValueError):
            parse(raw, "ps")

    def test_missing_member_is_distinct_from_zero_stage(self):
        rows = parse(series().replace("1.000", "-0.015"))
        self.assertEqual(js.pair(rows, {}, BASE, EVENT, {10})["base"]["covered_days"], 6)
        self.assertIsNone(js.pair({}, {}, BASE, EVENT, {10})["difference_mm"])


if __name__ == "__main__":
    unittest.main()
