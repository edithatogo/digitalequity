# SPDX-License-Identifier: Apache-2.0
"""Independent checks on a separately supplied September public export."""

import argparse
import csv
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import audit_vintages


class SeptemberReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = audit_vintages.replay(ROOT)
        db = cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(db.close)
        db.execute("CREATE TABLE audit (wkt, fid, tile, op, st, area, audit, prediction, "
                   "feedback, details, y INT, d INT, m INT, batch)")
        with (ROOT / "csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = csv.reader(handle, strict=True)
            next(rows)
            db.executemany("INSERT INTO audit VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    def scalar(self, query):
        return self.db.execute(query).fetchone()[0]

    def test_grouping_and_functional_dependencies(self):
        for key, name in (("wkt", "same_geometry"), ("tile", "same_tile"),
                          ("wkt,tile", "joint")):
            query = (f"SELECT COUNT(DISTINCT prediction) AS n FROM audit GROUP BY {key}, "
                     "op, st, area, audit, feedback, details, y, m, d, batch")
            counts = self.db.execute(f"SELECT COUNT(*), SUM(n>1) FROM ({query})").fetchone()
            self.assertEqual(self.observed[name], dict(zip(("groups", "prediction_disagreements"), counts)))
        query = ("SELECT COUNT(DISTINCT prediction) AS n FROM audit GROUP BY "
                 "wkt, tile, op, st, area, y, m, d, batch")
        counts = self.db.execute(f"SELECT COUNT(*), SUM(n>1) FROM ({query})").fetchone()
        self.assertEqual(self.observed["joint_without_feedback"],
                         dict(zip(("groups", "prediction_disagreements"), counts)))
        self.assertEqual(self.observed["tile_operator_multiple_shapes"], self.scalar(
            "SELECT COUNT(*) FROM (SELECT 1 FROM audit GROUP BY op, tile HAVING COUNT(DISTINCT wkt)>1)"))
        self.assertEqual(self.observed["excess_rows_ignoring_only_fid"], self.scalar(
            "SELECT SUM(n-1) FROM (SELECT COUNT(*) n FROM audit GROUP BY wkt,tile,op,st,area,"
            "audit,prediction,feedback,details,y,d,m,batch)"))

    def test_publication_and_case_fields(self):
        self.assertEqual(self.observed["records"], self.scalar("SELECT COUNT(*) FROM audit"))
        self.assertEqual(self.observed["feedback_contradictions"], self.scalar(
            "SELECT COUNT(*) FROM audit WHERE feedback='Coverage not found' "
            "AND prediction='No MNO claimed coverage'"))
        self.assertEqual(self.observed["field_later_than_batch_prefix"], self.scalar(
            "SELECT COUNT(*) FROM audit WHERE printf('%04d%02d',y,m)>substr(batch,1,6)"))
        self.assertEqual(self.observed["field_before_map_publication_deadline"], self.scalar(
            "SELECT COUNT(*) FROM audit WHERE y*10000+m*100+d<20260630"))

    def test_examples_overlap_without_assigning_a_year(self):
        # Hand union of the selected publisher windows. Compare memberships
        # rather than treating equal totals as sufficient.
        overlap = "(y*100+m BETWEEN 202512 AND 202609)"
        count = self.scalar("SELECT COUNT(*) FROM audit WHERE " + overlap)
        self.assertEqual(self.observed["overlapping_display_months"], count)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM audit WHERE "
                                     + overlap + " != (substr(batch,8,2)='y2')"), 0)
        self.assertEqual(self.observed["y2_label"], count)
        self.assertIsNone(self.observed["map_version_for_rows"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    ROOT = parser.parse_args().sources
    unittest.main(argv=[sys.argv[0]])
