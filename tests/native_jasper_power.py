# SPDX-License-Identifier: Apache-2.0
"""Independently check the pinned public workbook via its worksheet XML and SQL."""

import argparse
import sqlite3
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import jasper_power
from tools.edition_bytes import read_edition


def rows(archive, sheet, start, columns):
    strings = ["".join(s.itertext()) for s in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
    table = ET.fromstring(archive.read(f"xl/worksheets/sheet{sheet}.xml")).find("{*}sheetData")
    for row in table:
        if int(row.get("r")) < start:
            continue
        values = {}
        for cell in row:
            col = cell.get("r").rstrip("0123456789")
            value = cell.findtext("{*}v")
            if value is not None and col in columns:
                values[col] = strings[int(value)] if cell.get("t") == "s" else value
        if values:
            yield tuple(values.get(c) for c in columns)


class ElectricityReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = jasper_power.replay(ROOT)
        content = read_edition(ROOT / "rin", 1274648,
                               "ed0ec16640a3f2066ab470b0993f40f2e7b72d37883c7562a419addb4fbba3ad")
        db = cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(db.close)
        db.execute("CREATE TABLE inventory(f TEXT PRIMARY KEY, location TEXT, kind TEXT)")
        db.execute("CREATE TABLE entries(d TEXT, e TEXT, f TEXT, kind TEXT, gap INT, cat TEXT, "
                   "PRIMARY KEY(e,f))")
        with ZipFile(BytesIO(content)) as archive:
            db.executemany("INSERT INTO inventory VALUES (?,?,?)", rows(archive, 5, 14, "BCD"))
            for stamp, event, key, kind, n, duration, total, code in rows(archive, 11, 14, "BCDEGHIJ"):
                d, m, y = stamp.split("/")
                gap = abs(Decimal(total) - int(n) * Decimal(duration)) * 2 > int(n)
                db.execute("INSERT INTO entries VALUES(?,?,?,?,?,?)",
                           (f"{y}-{m}-{d}", event, key, kind, gap, code))
            cls.daily = list(rows(archive, 10, 16, [*"BCDEFGHIJKLMNOPQRSTUVWXYZ", "AA"]))
            cls.notices = list(rows(archive, 13, 13, "BCDEF"))
        db.execute("CREATE VIEW linked AS SELECT * FROM entries JOIN inventory USING(f,kind)")

    def scalar(self, query, args=()):
        return self.db.execute(query, args).fetchone()[0]

    def counts(self, where="1", args=()):
        fields = ("entries", "event_ids", "distinct_dates", "missing_category",
                  "product_gap_over_half_minute_per_interruption")
        row = self.db.execute("SELECT COUNT(*), COUNT(DISTINCT e), COUNT(DISTINCT d), "
                              "COUNT(*)-COUNT(cat), COALESCE(SUM(gap),0) FROM linked WHERE " + where,
                              args).fetchone()
        by_cat = self.db.execute("SELECT cat, COUNT(*) FROM linked WHERE cat IS NOT NULL AND " +
                                 where + " GROUP BY cat", args)
        return {**dict(zip(fields, row, strict=True)), "category_entries": dict(by_cat)}

    def test_inventory_and_annual_counts(self):
        self.assertEqual(self.out["annual_inventory_size"], self.scalar("SELECT COUNT(*) FROM inventory"))
        self.assertEqual(self.out["matched_inventory_keys"], self.scalar("SELECT COUNT(DISTINCT f) FROM linked"))
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM entries"), self.scalar("SELECT COUNT(*) FROM linked"))
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM (SELECT e FROM entries GROUP BY e "
                                     "HAVING COUNT(DISTINCT d) != 1)"), 0)
        self.assertEqual(self.out["annual"], self.counts())

    def test_inclusive_windows_and_exact_service_labels(self):
        windows = {}
        for name, a, b in (("prior", "11-11", "11-16"), ("landfall", "12-13", "12-18"),
                           ("extended", "12-13", "12-24")):
            bounds = ("2023-" + a, "2023-" + b)
            date_filter = "d BETWEEN ? AND ?"
            windows[name] = {
                "all": self.counts(date_filter, bounds),
                "spanning_multiple_service_areas": self.scalar(
                    "SELECT COUNT(*) FROM (SELECT e FROM linked WHERE d BETWEEN ? AND ? "
                    "GROUP BY e HAVING COUNT(DISTINCT location)>1)", bounds),
                "labels": {k: self.counts(date_filter + " AND location=?", (*bounds, k))
                           for k in ("Cairns", "Tully/Innisfail")},
            }
        self.assertEqual(self.out["windows"], windows)

    def test_call_dates_and_notification_placeholders(self):
        for i, (stamp, *_rest) in enumerate(self.daily):
            expected = date(2023, 7, 1) + timedelta(days=i)
            self.assertEqual(stamp, "28-Feb-2024" if expected == date(2024, 2, 28)
                             else str((expected - date(1899, 12, 30)).days))
        self.assertEqual(len(self.daily), 366)
        self.assertEqual(self.out["template"], {
            "days": len(self.daily),
            "days_covered_by_call_columns": sum(bool(r[1] and r[2]) for r in self.daily),
            "days_with_maifi_cells": sum(any(r[3:]) for r in self.daily),
            "notification_rows_with_id": sum(bool(r[0]) for r in self.notices),
            "zero_duration_only_rows": self.notices.count((None, None, None, None, "0")),
        })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    ROOT = parser.parse_args().sources
    unittest.main(argv=[sys.argv[0]])
