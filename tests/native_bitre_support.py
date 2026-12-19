# SPDX-License-Identifier: Apache-2.0
"""Opt-in SQLite cross-check of the raw published speed groups and missing bins."""

import argparse
import json
import sqlite3
import sys
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bitre_support as bs


class NativeSpeedTests(unittest.TestCase):
    def test_distinct_parent_support_and_cross_view_overlap(self):
        report = bs.replay(ROOT)["speed_support"]
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE speeds (view_id, osm, bin, value INTEGER, area)")
            for index, dim, offsets, n in ((0, "hour", 5, 24), (2, "month", 4, 12)):
                for page in range(offsets):
                    body = (ROOT / f"travel-bitre-{index}-{page * 2000}.json").read_text()
                    features = json.loads(body, parse_float=Decimal)["features"]
                    for feature in features:
                        row = feature["attributes"]
                        scaled = row["med_speed"] * 100_000_000
                        self.assertEqual(scaled, int(scaled))
                        db.execute(
                            "INSERT INTO speeds VALUES (?, ?, ?, ?, ?)",
                            (index, row["osm_id"], row[dim], int(scaled), row["lga_name_2022"]),
                        )
                per_bin = db.execute(
                    """
                    SELECT osm, bin, COUNT(*), COUNT(DISTINCT value), COUNT(DISTINCT area)
                    FROM speeds WHERE view_id = ? GROUP BY osm, bin""",
                    (index,),
                ).fetchall()
                self.assertTrue(
                    all(distinct == 1 and count == areas for _, _, count, distinct, areas in per_bin)
                )
                self.assertEqual(len(per_bin), report[dim]["available_parent_bins"])
                self.assertEqual(sum(row[2] - 1 for row in per_bin), report[dim]["extra_fragment_rows"])
                complete = db.execute(
                    """
                    SELECT osm, (MAX(value)-MIN(value)) AS spread FROM speeds
                    WHERE view_id = ? GROUP BY osm
                    HAVING COUNT(DISTINCT bin) = ? AND MIN(value) > 0 ORDER BY spread""",
                    (index, n),
                ).fetchall()
                self.assertEqual(len(complete), report[dim]["parents_complete_positive"])
                size = len(complete)
                median = (complete[(size - 1) // 2][1] + complete[size // 2][1]) / 200_000_000
                self.assertEqual(median, report[dim]["median_within_parent_span_kmh"])
            seen, complete = db.execute("""
                SELECT COUNT(*), SUM(n=36) FROM
                  (SELECT osm, COUNT(DISTINCT view_id || '_' || bin) AS n FROM speeds
                   GROUP BY osm HAVING COUNT(DISTINCT view_id)=2)""").fetchone()
            self.assertEqual(seen, report["parents_present_in_both"])
            self.assertEqual(complete, report["parents_complete_in_both"])
            self.assertIsNone(report["validated_score"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])
