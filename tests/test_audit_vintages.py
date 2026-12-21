# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls. No network or public rows in the default suite."""

import csv
import hashlib
import json
import subprocess
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import audit_vintages as screen
from tools.mobile_audit import SEPTEMBER_COLUMNS


def record(fid=1, tile=1, lon=145, day=3, batch="202602-y2b3", predicts=True,
           feedback="No feedback from MNO", month=2):
    ring = f"{lon} -15,{lon} -16,{lon+1} -16,{lon} -15"
    return [f"MULTIPOLYGON ((({ring})))", fid, tile, "Optus", "QLD", "test only",
            "No audit roads coverage",
            "With MNO claimed coverage" if predicts else "No MNO claimed coverage",
            feedback, "excluded from output", 2026, day, month, batch]


def sample(*rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(SEPTEMBER_COLUMNS)
    writer.writerows(rows)
    return stream.getvalue().encode()


class VintageTests(unittest.TestCase):
    def check(self, *rows):
        return screen.diagnose(sample(*rows), screen.record())

    def test_identical_location_and_day_do_not_establish_an_operator_prediction(self):
        out = self.check(record(), record(2, tile=2, predicts=False))
        self.assertEqual(out["same_geometry"]["prediction_disagreements"], 1)
        self.assertEqual(out["same_tile"]["prediction_disagreements"], 0)
        self.assertEqual(out["feedback_contradictions"], 0)
        self.assertIsNone(out["map_version_for_rows"])

    def test_check_joint_key_independently_of_each_projection(self):
        out = self.check(record(), record(2, tile=2, predicts=False),
                         record(3, lon=147, predicts=False))
        self.assertEqual(out["joint"], {"groups": 3, "prediction_disagreements": 0})
        for key in ("same_geometry", "same_tile"):
            self.assertEqual(out[key]["prediction_disagreements"], 1)
        opposite = self.check(record(), record(2, predicts=False))
        self.assertEqual(opposite["joint"], {"groups": 1, "prediction_disagreements": 1})

    def test_identical_tile_and_day_can_point_to_another_shape(self):
        out = self.check(record(), record(2, lon=147, predicts=False))
        self.assertEqual(out["same_tile"]["prediction_disagreements"], 1)
        self.assertEqual(out["same_geometry"]["groups"], 2)
        self.assertEqual(out["tile_operator_multiple_shapes"], 1)

    def test_feature_only_duplicate_remains_a_record(self):
        out = self.check(record(), record(2), record(3))
        self.assertEqual(out["records"], 3)
        self.assertEqual(out["excess_rows_ignoring_only_fid"], 2)
        self.assertEqual(out["same_geometry"]["groups"], 1)
        self.assertIsNone(out["independent_observations"])
        self.assertNotIn("excluded from output", str(out))

    def test_day_operator_and_batch_separate_comparisons(self):
        other = record(4, predicts=False)
        other[3] = "TPG"
        out = self.check(record(), record(2, day=5, predicts=False),
                         record(3, batch="202602-b1", predicts=False), other)
        for name in ["same_geometry", "same_tile"]:
            self.assertEqual(out[name], {"groups": 4, "prediction_disagreements": 0})

    def test_feedback_presupposes_coverage_even_for_standalone_rows(self):
        out = self.check(record(predicts=False, feedback="Coverage not found"))
        self.assertEqual(out["feedback_contradictions"], 1)
        self.assertEqual(out["same_geometry"]["prediction_disagreements"], 0)

    def test_feedback_or_details_cannot_hide_candidate_support_disagreement(self):
        for field, value in ((8, "Coverage not found"), (9, "different feedback detail")):
            with self.subTest(field=field):
                positive = record()
                positive[field] = value
                out = self.check(positive, record(2, predicts=False))
                self.assertEqual(out["joint"], {"groups": 2, "prediction_disagreements": 0})
                self.assertEqual(out["joint_without_feedback"],
                                 {"groups": 1, "prediction_disagreements": 1})
                self.assertEqual(out["feedback_contradictions"], 0)
                self.assertIsNone(out["independent_observations"])
                self.assertIsNone(out["map_version_for_rows"])
                self.assertFalse(out["analytical_admission"])
                self.assertNotIn(value, str(out))

    def test_candidate_support_keeps_operator_geography_and_visit_distinct(self):
        alternatives = [record(2, predicts=False, day=5),
                        record(2, predicts=False, batch="202602-b1"),
                        record(2, predicts=False, tile=2),
                        record(2, predicts=False, lon=147)]
        for field, value in ((3, "TPG"), (4, "NSW"), (5, "another synthetic area")):
            other = record(2, predicts=False)
            other[field] = value
            alternatives.append(other)
        for other in alternatives:
            with self.subTest(other=other):
                out = self.check(record(), other)
                self.assertEqual(out["joint_without_feedback"],
                                 {"groups": 2, "prediction_disagreements": 0})

    def test_overlapping_months_include_both_endpoints(self):
        notes = screen.record()
        self.assertEqual(screen.years("2025-12", notes), {1, 2})
        self.assertEqual(screen.years("2026-07", notes), {1, 2, 3})
        self.assertEqual(screen.years("2026-09", notes), {2, 3})
        self.assertEqual(screen.years("2024-04", notes), set())
        out = self.check(record(), record(2, month=8, batch="202608-b9"))
        self.assertEqual(out["overlapping_display_months"], 2)
        self.assertEqual(out["field_later_than_batch_prefix"], 0)
        self.assertEqual(out["field_before_map_publication_deadline"], 1)
        self.assertEqual(out["y2_label"], 1)

    def test_batch_prefix_is_only_a_hypothesis(self):
        out = self.check(record(batch="202501-b7"))
        self.assertEqual(out["field_later_than_batch_prefix"], 1)
        self.assertTrue(out["export_precedes_viewer_migration"])
        self.assertIsNone(out["complete_survey_frame"])
        self.assertFalse(out["analytical_admission"])
        self.assertFalse(out["redistribution"])

    def test_invalid_or_repeated_identifiers_and_reversed_dates_refused(self):
        for items in ([record(), record()], [record(batch="202613-b1")],
                      [record(month=14)], [record(month=9, day=19)]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.check(*items)

    def test_unverified_notes_or_edition_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad"
            bad.write_bytes(screen.LEDGER.read_bytes().replace(b"2026-12-02", b"2026-09-02"))
            with self.assertRaises(ValueError):
                screen.record(bad)
            with self.assertRaises((OSError, ValueError)):
                screen.replay(Path(tmp))


class SingleCsvReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "source.csv"
        self.raw = sample(record())
        self.path.write_bytes(self.raw)
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.notes = {
            "assets": {"csv": {"bytes": len(self.raw), "sha256": self.digest}},
            "csv_published": "2026-09-18",
            "map_publication_deadline": "2026-06-30",
            "viewer": {"migration_logged": "2026-12-02", "collection_windows": []},
        }

    def replay(self, path=None, *, notes=None, pinned=None):
        with patch.object(screen, "record", return_value=self.notes if notes is None else notes), \
                patch.object(screen.mobile_audit, "SEPTEMBER_SHA256", pinned or self.digest):
            return screen.replay_csv(self.path if path is None else path)

    def test_standalone_csv_matches_reused_diagnostic_without_promoting_science(self):
        out = self.replay()
        self.assertEqual(out["records"], 1)
        self.assertEqual(out["joint_without_feedback"], {"groups": 1, "prediction_disagreements": 0})
        self.assertIs(out["analytical_admission"], False)
        self.assertIsNone(out["complete_survey_frame"])
        self.assertIsNone(out["map_version_for_rows"])
        self.assertIs(out["redistribution"], False)
        self.assertNotIn("test only", json.dumps(out))

    def test_byte_mutation_missing_symlink_and_wrong_size_fail_closed(self):
        self.path.write_bytes(self.raw.replace(b"Optus", b"Telst"))
        with self.assertRaisesRegex(ValueError, "edition"):
            self.replay()
        self.path.write_bytes(self.raw)
        linked = Path(self.tmp.name) / "linked.csv"
        linked.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.replay(linked)
        with self.assertRaises(ValueError):
            self.replay(Path(self.tmp.name) / "missing.csv")
        bad = {**self.notes, "assets": {"csv": {"bytes": len(self.raw) + 1, "sha256": self.digest}}}
        with self.assertRaisesRegex(ValueError, "edition"):
            self.replay(notes=bad)

    def test_reject_ledger_that_disagrees_with_independent_source_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.replay(pinned="0" * 64)

    def test_cli_rejects_ambiguous_missing_and_nonmatching_sources(self):
        script = Path(screen.__file__)
        for args in (("--offline",), ("--offline", "--csv", str(self.path), "--sources", "."),
                     ("--offline", "--csv", str(self.path))):
            with self.subTest(args=args):
                p = subprocess.run([sys.executable, "-B", str(script), *args],
                                   cwd=script.parents[1], capture_output=True, timeout=10)
                self.assertEqual(p.returncode, 2)
                self.assertFalse(p.stdout)


if __name__ == "__main__":
    unittest.main()
