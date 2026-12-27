# SPDX-License-Identifier: Apache-2.0
"""Invented station readings. No service or weather observation is downloaded."""
from datetime import date, timedelta
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import jasper_rainfall as rain


HEADER = ("Product code,Bureau of Meteorology station number,Year,Month,Day,"
          "Rainfall amount (millimetres),Period over which rainfall was measured (days),Quality")
SITE = "000001"


def readings():
    rows = []
    for m, start, units in ((11, 11, 1), (12, 13, 3)):
        for offset in range(7):
            rows.append(f"IDCJAC0009,{SITE},2023,{m},{start+offset},{units}.{offset},1,Y")
    return rows


def packet(rows):
    return ("\r\n".join([HEADER, *rows]) + "\r\n").encode()


def compare(rows):
    raw = packet(rows)
    return rain.compare(raw, station=SITE, expected_sha256=sha256(raw).hexdigest())


class RainfallTests(unittest.TestCase):
    def test_split_nine_oclock_totals_across_civil_boundaries(self):
        r = compare(readings())
        self.assertEqual(r["input_sha256"], sha256(packet(readings())).hexdigest())
        self.assertEqual(r["timezone"], "Australia/Brisbane")
        self.assertEqual(r["unit"], "tenths of a millimetre")
        self.assertEqual(r["event"]["start"], "2023-12-13T00:00:00+10:00")
        self.assertEqual(r["event"]["end_exclusive"], "2023-12-19T00:00:00+10:00")
        self.assertEqual(r["comparison"]["start"], "2023-11-11T00:00:00+10:00")
        for k, lo, hi in (("comparison", 65, 91), ("event", 165, 231)):
            self.assertEqual(r[k]["bounds"], [lo, hi])
            self.assertEqual(r[k]["hours_covered"], 144)
            self.assertEqual(r[k]["contained_periods"], 5)
            self.assertEqual(r[k]["crossing_periods"], 2)
        self.assertEqual(r["difference_bounds"], [74, 166])
        self.assertEqual(r["status"], "conditional_calendar_bounds")
        self.assertFalse(any(r["permissions"].values()))
        self.assertTrue({"aws_identity", "calibration", "analytical_admission", "publication",
                         "redistribution", "flood_attribution"}.issubset(r["permissions"]))
        self.assertNotIn(SITE, json.dumps(r))

    def test_missing_hours_hold_the_contrast_and_keep_the_lower_bound(self):
        for index, hours, lo in ((7, 135, 165), (8, 120, 134), (13, 129, 165)):
            for marker in ("", "blank", "N", "ungraded"):
                rows = readings()
                if not marker:
                    del rows[index]
                elif marker == "blank":
                    rows[index] = rows[index].rsplit(",", 3)[0]+",,,"
                else:
                    rows[index] = rows[index][:-1]+("N" if marker == "N" else "")
                with self.subTest(index=index, marker=marker):
                    out = compare(rows)
                    self.assertEqual(out["event"]["hours_covered"], hours)
                    self.assertEqual(out["event"]["bounds"], [lo, None])
                    self.assertEqual(out["status"], "incomplete_period_support")
                    self.assertIsNone(out["difference_bounds"])
        out = compare(readings()[:7])
        self.assertEqual(out["event"]["bounds"], [0, None])
        self.assertEqual(out["event"]["hours_covered"], 0)
        self.assertIsNone(out["difference_bounds"])

    def test_aggregate_intervals_are_not_divided_by_duration(self):
        rows = readings()[:7] + ["IDCJAC0009,000001,2023,12,19,23.1,7,Y"]
        r = compare(rows)
        self.assertEqual(r["event"]["bounds"], [0, 231])
        self.assertEqual(r["event"]["crossing_periods"], 1)
        self.assertEqual(r["event"]["hours_covered"], 144)
        self.assertEqual(r["difference_bounds"], [-91, 166])
        rows = readings()
        rows[8:13] = ["IDCJAC0009,000001,2023,12,14,,,",
                      "IDCJAC0009,000001,2023,12,18,16.5,5,Y"]
        a = compare(rows)
        self.assertEqual(a["event"]["contained_periods"], 1)
        self.assertEqual(a["event"]["bounds"], [165, 231])
        zeros = [row.rsplit(",", 3)[0]+",0.0,1,Y" for row in readings()]
        self.assertEqual(compare(zeros)["difference_bounds"], [0, 0])

    def test_totals_shared_across_windows_and_one_sided_gaps(self):
        # This single 40-day accumulation crosses every cutoff, including the comparison.
        out = compare(["IDCJAC0009,000001,2023,12,19,11.4,40,Y"])
        self.assertEqual(out["difference_bounds"], [-114, 114])
        self.assertEqual([out[k]["hours_covered"] for k in ("comparison", "event")], [144, 144])
        for label in ("2023,11,11", "2023,12,19"):
            rows = [v for v in readings() if label not in v]
            self.assertIsNone(compare(rows)["difference_bounds"])
        unknown = compare([v.rsplit(",", 3)[0]+",,," for v in readings()])
        self.assertEqual(unknown["event"]["bounds"], [0, None])
        self.assertEqual(unknown["comparison"]["bounds"], [0, None])

    def test_every_partition_against_attainable_hourly_extremes(self):
        # Day zero starts at 09:00 on 10 November. Seven accumulation
        # days bracket the six calendar days. The windows start 32 days apart.
        def groups(offset, mask):
            cuts = [0, *(i for i in range(1, 7) if mask & (1 << (i - 1))), 7]
            return [(offset + a, offset + b, 1 << (b - 1)) for a, b in pairwise(cuts)]

        def check(blocks, skip=None):
            rows = []
            covered = [0, 0]
            lower = upper = 0
            minimum = [0, 0]
            maximum = [0, 0]
            for i, (a, b, amount) in enumerate(blocks):
                label = date(2023, 11, 10) + timedelta(days=b)
                quality = "N" if i == skip else "Y"
                rows.append(f"IDCJAC0009,{SITE},{label:%Y,%m,%d},"
                            f"{amount // 10}.{amount % 10},{b - a},{quality}")
                if i == skip:
                    continue
                # Assign the entire nonnegative amount to each possible
                # hour in turn. A shared accumulation gets one choice.
                choices = set()
                for hour in range(24 * a, 24 * b):
                    prior = 15 <= hour < 15 + 144
                    event = 32 * 24 + 15 <= hour < 32 * 24 + 15 + 144
                    covered[0] += prior
                    covered[1] += event
                    choices.add(int(event) - int(prior))
                for k, sign in enumerate((-1, 1)):
                    minimum[k] += amount * (choices == {sign})
                    maximum[k] += amount * (sign in choices)
                lower += amount * min(choices)
                upper += amount * max(choices)
            result = compare(rows)
            for k, name in enumerate(("comparison", "event")):
                expected = [minimum[k], maximum[k] if covered[k] == 144 else None]
                self.assertEqual(result[name]["bounds"], expected, (blocks, skip))
                self.assertEqual(result[name]["hours_covered"], covered[k])
            if skip is None:
                self.assertEqual(covered, [144, 144])
                self.assertEqual(result["difference_bounds"], [lower, upper], blocks)
            else:
                self.assertLess(min(covered), 144)
                self.assertIsNone(result["difference_bounds"], (blocks, skip))
            self.assertFalse(any(result["permissions"].values()))

        for mask in range(64):
            prior = groups(0, mask)
            for other in range(64):
                check(prior + groups(32, other))
            paired = prior + groups(32, mask)
            for skip in range(len(paired)):
                check(paired, skip)

        # A single total can span the gap between the two windows.
        for a in range(7):
            for b in range(33, 40):
                periods = [(0, a, 3), (a, b, 5), (b, 39, 7)]
                check([row for row in periods if row[0] < row[1]])

    def test_strict_source_bytes_and_header(self):
        raw = packet(readings())
        for data in (raw.replace(b"amount", b"height"), raw+b"\xff", raw+b'"', b"",
                     b"x"*(16*1024*1024+1), bytearray(raw), raw.replace(b"Quality", b"Quality,"),
                     raw.replace(b"2023,12,13", b"0001,01,01"), raw.replace(b",3.0,", b", 3.0,")):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                rain.compare(data, station=SITE, expected_sha256=sha256(data).hexdigest())
        self.assertEqual(compare(readings())["event"], rain.compare(
            raw.replace(b"\r\n", b"\n"), station=SITE,
            expected_sha256=sha256(raw.replace(b"\r\n", b"\n")).hexdigest())["event"])

    def test_ambiguous_edition_station_or_timing_is_refused(self):
        base = readings()
        raw = packet(base)
        for data, station in ((raw+b" ", SITE), (raw, "000002"), (raw, 1)):
            with self.subTest(station=station), self.assertRaises(ValueError):
                rain.compare(data, station=station, expected_sha256=sha256(raw).hexdigest())
        with patch.object(rain, "PROTOCOL_SHA256", "0"*64), self.assertRaises(ValueError):
            compare(base)
        for rows in ([], base+base[-1:], base[::-1], base+[""], [base[0]+",other"]):
            with self.subTest(length=len(rows)), self.assertRaises(ValueError):
                compare(rows)
        for old, new in (("IDCJAC0009", "IDCJAC0010"), ("000001", "1"), ("000001", "000002"),
                         (",12,15,", ",02,30,"), ("3.2", "-1.1"), ("3.2", "3.25"),
                         ("3.2", "nan"), ("3.2", "1e5"), (",1,Y", ",2,Y"), (",1,Y", ",0,Y"),
                         (",1,Y", ",,Y"), (",1,Y", ",2,N"), (",1,Y", ",1,U"), ("3.2", "")):
            with self.subTest(new=new), self.assertRaises(ValueError):
                rows = list(base)
                rows[9] = rows[9].replace(old, new)
                compare(rows)


if __name__ == "__main__":
    unittest.main()
