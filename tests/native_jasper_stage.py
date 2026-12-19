# SPDX-License-Identifier: Apache-2.0
"""Opt-in raw archived stage check. Shares the host Deflate64 decoder only."""

import argparse
import hashlib
import subprocess
import sys
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_stage as js


class GaugeReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = js.replay(ROOT)

    def test_calendar_quality_and_peaks_read_from_wire_fields(self):
        inventory = (ROOT / "stream-gauging-station-network.csv").read_bytes().splitlines()
        self.assertTrue(inventory[0].startswith(b"STATION,STNAME,"))
        names = {x[:7].decode() for x in inventory[1:] if 108 <= int(x[:3]) <= 111}
        self.assertEqual(names, self.output["records"].keys())
        windows = [
            [f"{d:02d}/{month}/2023".encode() for d in range(start, start + 6)]
            for month, start in ((11, 11), (12, 13))
        ]
        targets = set(windows[0] + windows[1])
        quality = Counter()
        for name in names:
            daily, point = {}, {}
            for kind in ("dm", "ps"):
                member = name.lower() + "." + kind + ".csv"
                raw = subprocess.check_output(
                    ["/usr/bin/unzip", "-p", ROOT / "WRM_WM_SDVR_OPEN.zip", member], env={}, timeout=45
                )
                self.assertEqual(self.output["member_sha256"][member], hashlib.sha256(raw).hexdigest())
                for row in raw.splitlines():
                    if row[:10] not in targets:
                        continue
                    fields = row.split(b",")
                    level, code = fields[3:5] if kind == "dm" else fields[1:3]
                    value = None if level == b'""' else Decimal(level.decode()) * 1000
                    day = row[:10]
                    if kind == "dm":
                        quality[int(code)] += 1
                        self.assertNotIn(day, daily)
                        daily[day] = value, int(code)
                    elif value is not None:
                        point.setdefault(day, []).append((value, int(code)))
            self.assertEqual(targets, set(daily))
            for rule, ok in (("primary", {1, 9, 10, 26}), ("sensitivity", {1, 9, 10, 20, 26})):
                reported = self.output["records"][name][rule]
                values = {d: v for d, (v, q) in daily.items() if v is not None and q in ok}
                self.assertEqual(reported["difference_mm"] is not None, len(values) == 12)
                for k, dates in zip(("base", "event"), windows):
                    self.assertEqual(reported[k]["covered_days"], len(values.keys() & set(dates)))
                    if len(values) != 12:
                        self.assertIsNone(reported[k]["point_check"])
                        continue
                    independent_peak = max(v for d in dates for v, q in point[d] if q in ok)
                    self.assertEqual(independent_peak, reported[k]["peak_mm"])
                    self.assertEqual(independent_peak, max(values[d] for d in dates))
        self.assertEqual(quality, {10: 180, 20: 48, 60: 12, 255: 12})

    def test_alternative_archive_members_fail_closed(self):
        with self.assertRaises(ValueError):
            js.extract(None, None, "*.dm.csv")
        with self.assertRaises(ValueError):
            js.extract(None, None, "../110001d.ps.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])
