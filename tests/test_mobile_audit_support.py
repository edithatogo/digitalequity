"""Fictional, already crosswalked observation keys. No source rows."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from mobile_audit_support import compare_support


def key(record="r1", support="provider-A", release="edition-1"):
    return dict(source_record_id=record, metric_support_id=support, source_release_id=release)


class AuditSupportTests(unittest.TestCase):
    def test_selected_only_never_establishes_the_survey_frame(self):
        self.assertEqual(compare_support([key()])["status"], "frame_missing")
        result = compare_support([key()], [key() | {"category": "nonaligned"}])
        self.assertEqual(result["status"], "identical_support_requires_origin_review")
        self.assertIsNone(result["surveyed_metres"])
        self.assertFalse(result["analytical_admission"])

    def test_absence_cannot_imply_alignment_or_outage(self):
        frame = [key() | {"category": "nonaligned"},
                 key("r2") | {"category": "unknown"},
                 key("r3") | {"category": "aligned"}]
        result = compare_support([key()], frame)
        self.assertEqual(result["status"], "consistent_keys_only")
        self.assertEqual(result["frame_counts"], {"nonaligned": 1, "aligned": 1, "unknown": 1})
        self.assertNotIn("provider-A", str(result))
        self.assertIsNone(result["outage_count"])
        self.assertFalse(result["analytical_admission"])

    def test_zero_selected_cases_requires_independent_nonempty_support(self):
        for category in ("aligned", "unknown", "nonaligned"):
            with self.subTest(category=category):
                result = compare_support([], [key() | {"category": category}])
                self.assertEqual(result["selected_count"], 0)
                self.assertEqual(result["outside_frame"], 0)
                self.assertEqual(result["frame_counts"], {
                    label: int(label == category) for label in ("aligned", "nonaligned", "unknown")
                })
                self.assertEqual(result["unlisted_nonaligned"], int(category == "nonaligned"))
                self.assertEqual(result["status"], "support_disagreement" if category == "nonaligned"
                                 else "consistent_keys_only")
                self.assertIsNone(result["surveyed_metres"])
                self.assertIsNone(result["outage_count"])
                self.assertFalse(result["analytical_admission"])
        for frame in (None, []):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                compare_support([], frame)

    def test_all_composite_keys_and_symmetric_disagreements(self):
        for change in (key("r2"), key(support="provider-B")):
            result = compare_support([key()], [change | {"category": "nonaligned"}])
            self.assertEqual(result["outside_frame"], 1)
            self.assertEqual(result["unlisted_nonaligned"], 1)
            self.assertEqual(result["status"], "support_disagreement")
        for label in ("unknown", "aligned"):
            result = compare_support([key()], [key() | {"category": label}])
            self.assertEqual(result["conflicting_or_unresolved"], 1)
            self.assertEqual(result["status"], "support_disagreement")

    def test_mixed_releases_cannot_augment_the_survey_denominator(self):
        for label in ("aligned", "unknown", "nonaligned"):
            frame = [key() | {"category": "nonaligned"},
                     key("r2", release="edition-2") | {"category": label}]
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "release"):
                compare_support([key()], frame)
        with self.assertRaisesRegex(ValueError, "release"):
            compare_support([key(), key("r2", release="edition-2")])

    def test_selected_and_survey_frame_must_share_the_same_source_release(self):
        # Each input separately has one valid release; they cannot be combined.
        selected = [key(record="r1", release="edition-2026-09")]
        frame = [key(record="r1", release="edition-2026-10") | {"category": "nonaligned"}]
        with self.assertRaisesRegex(ValueError, "release"):
            compare_support(selected, frame)
        # An empty selected set does not itself identify an edition.
        result = compare_support([], frame)
        self.assertEqual(result["status"], "support_disagreement")
        self.assertEqual(result["unlisted_nonaligned"], 1)
        self.assertFalse(result["analytical_admission"])

    def test_refuse_empty_malformed_duplicated_or_unmapped(self):
        row = key() | {"category": "nonaligned"}
        for selected, frame in [([], None), ([key()], []), ([key(), key()], None),
                                ([key()], [row, row]), ([key()], [key()]),
                                ([key(" ")], None), ([key()], [key() | {"category": "pending"}])]:
            with self.assertRaises(ValueError):
                compare_support(selected, frame)


if __name__ == "__main__":
    unittest.main()
