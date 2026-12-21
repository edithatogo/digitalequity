# SPDX-License-Identifier: Apache-2.0
"""GoTrack source invariants; --sources adds original-edition checks."""

import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import gotrack_measurements as audit


def encoded(headers, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    return stream.getvalue().encode()


def track(identity="1", device="20", mode="1", duration="0.1"):
    return [identity, device, "60", duration, "6", "3", "0", "0", mode, ""]


def point(identity, route, second, latitude="12.345678"):
    return [identity, latitude, "45.678912", route, f"2015-01-01 00:00:{second:02d}"]


def assess(tracks, points):
    return audit.assess(encoded(audit.TRACK_FIELDS, tracks), encoded(audit.POINT_FIELDS, points))


class Checks(unittest.TestCase):
    def test_documented_minutes_are_not_silently_replaced_with_hours(self):
        result = assess([track()], [point("1", "1", 0), point("2", "1", 20)])
        check = result["summary_time_units"]
        self.assertEqual(check["declared_unit"], "minutes")
        self.assertEqual(check["unscaled_speed_time_matches_distance"], 1)
        self.assertEqual(check["documented_minutes_match_distance"], 0)
        self.assertIsNone(check["inferred_unit"])
        self.assertFalse(check["correction_applied"])
        corrected = assess([track(duration="6")], [point("1", "1", 0), point("2", "1", 20)])
        self.assertEqual(corrected["summary_time_units"]["documented_minutes_match_distance"], 1)
        self.assertEqual(corrected["summary_time_units"]["unscaled_speed_time_matches_distance"], 0)

    def test_clock_offset_and_sampling_are_observed_separately(self):
        result = assess([track()], [point("1", "1", 0), point("2", "1", 5), point("3", "1", 17)])
        self.assertEqual(result["recorded_fix_interval_utc"], ["2015-01-01T03:00:00Z", "2015-01-01T03:00:17Z"])
        self.assertEqual(result["fix_gaps_seconds"]["car"], {"count": 2, "min": 5, "median": 8.5, "max": 12})
        self.assertIsNone(result["independent_reference_journeys"])
        self.assertIsNone(result["heldout_accuracy"])
        self.assertFalse(result["fit_authorised"])

    def test_overlapping_instrument_windows_and_touching_windows(self):
        result = assess(
            [track("1"), track("2"), track("3")],
            [point("1", "1", 0), point("2", "1", 20), point("3", "2", 10),
             point("4", "2", 30), point("5", "3", 30), point("6", "3", 40)],
        )
        self.assertEqual(result["same_device_overlapping_track_pairs"], 1)
        self.assertEqual(result["declared_devices"], 1)
        self.assertEqual(result["devices_with_repeated_tracks"], 1)

    def test_relabelled_trajectories_and_points_remain_repeated_measurements(self):
        original = assess([track()], [point("1", "1", 0), point("2", "1", 10)])
        relabelled = assess([track("99", "888")], [point("91", "99", 0), point("92", "99", 10)])
        self.assertEqual(original["measurement_content_sha256"], relabelled["measurement_content_sha256"])
        pooled = assess([track(), track("99", "888")],
                        [point("1", "1", 0), point("2", "1", 10),
                         point("91", "99", 0), point("92", "99", 10)])
        self.assertEqual(pooled["repeated_track_contents_ignoring_identifiers"], 1)
        self.assertEqual(pooled["repeated_fix_contents_ignoring_identifiers"], 2)
        self.assertFalse(pooled["holdout_admitted"])

    def test_duplicate_fix_and_clock_reversal_stay_visible(self):
        result = assess([track()], [point("1", "1", 10), point("2", "1", 10), point("3", "1", 0)])
        self.assertEqual(result["repeated_fix_contents_within_track"], 1)
        self.assertEqual(result["nonincreasing_native_order_steps"], {"equal": 1, "decreasing": 1})

    def test_primary_keys_and_foreign_keys_are_required(self):
        for tracks, points in (
            ([track(), track()], [point("1", "1", 0)]),
            ([track()], [point("1", "1", 0), point("1", "1", 10)]),
            ([track()], [point("1", "2", 0)]),
        ):
            with self.assertRaises(ValueError):
                assess(tracks, points)

    def test_missing_track_points_are_preserved(self):
        result = assess([track(), track("2")], [point("1", "1", 0)])
        self.assertEqual(result["tracks_without_points"], 1)
        self.assertEqual(result["zero_fix_span_tracks"], 1)
        self.assertFalse(result["holdout_admitted"])

    def test_invalid_numbers_times_schema_and_width_are_rejected(self):
        for latitude in ("NaN", "Infinity", "91", "-91", ""):
            with self.subTest(latitude=latitude), self.assertRaises(ValueError):
                assess([track()], [point("1", "1", 0, latitude)])
        for duration in ("NaN", "Infinity", "-1", ""):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                assess([track(duration=duration)], [point("1", "1", 0)])
        invalid = point("1", "1", 0)
        invalid[-1] = "2015-01-01 00:00:00+00:00"
        with self.assertRaises(ValueError):
            assess([track()], [invalid])
        for raw in (b"id,id\n1,2\n", encoded(audit.TRACK_FIELDS, [track()[:-1]])):
            with self.assertRaises(ValueError):
                audit.assess(raw, encoded(audit.POINT_FIELDS, [point("1", "1", 0)]))

    def test_output_contains_no_raw_identifiers_or_locations(self):
        value = assess([track("123456789", "987654321")],
                       [point("555555", "123456789", 0), point("555556", "123456789", 10)])
        rendered = json.dumps(value)
        for private_value in ("123456789", "987654321", "555555", "12.345678", "45.678912"):
            self.assertNotIn(private_value, rendered)

    def test_pinned_reader_rejects_same_length_replacement_and_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            raw = b"abcd"
            path = directory / "source.csv"
            path.write_bytes(raw)
            with patch.object(audit, "EDITIONS", {"source.csv": (4, hashlib.sha256(raw).hexdigest())}):
                self.assertEqual(audit.read_sources(directory), [raw])
                path.write_bytes(b"abce")
                with self.assertRaises(ValueError):
                    audit.read_sources(directory)
                path.unlink()
                (directory / "target").write_bytes(raw)
                path.symlink_to("target")
                with self.assertRaises(ValueError):
                    audit.read_sources(directory)

    def test_cli_refuses_missing_inputs_without_disclosing_paths(self):
        for flags in ([], ["--offline"]):
            result = subprocess.run(
                [sys.executable, "-IB", audit.__file__, *flags,
                 "--sources", "/unavailable/private-location"],
                capture_output=True, check=False,
            )
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertNotIn(b"private-location", result.stderr)


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    source_root = Path(sys.argv[2])

    class Native(unittest.TestCase):
        def test_original_measurement_counts_and_duplicate_evidence(self):
            result = audit.assess(*audit.read_sources(source_root))
            self.assertEqual((result["tracks"], result["points"], result["declared_devices"]), (163, 18107, 28))
            self.assertEqual(result["track_modes"], {"car": 87, "bus": 76})
            self.assertEqual(result["repeated_fix_contents_within_track"], 2)
            self.assertEqual(result["same_device_overlapping_track_pairs"], 55)
            self.assertEqual(result["summary_time_units"]["unscaled_speed_time_matches_distance"], 163)
            self.assertFalse(result["fit_authorised"])
            self.assertIsNone(result["heldout_accuracy"])

        def test_cli_uses_exact_source_bytes_and_keeps_scores_null(self):
            result = subprocess.run([sys.executable, "-IB", audit.__file__, "--offline", "--sources", str(source_root)], capture_output=True, check=False)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertEqual(json.loads(result.stdout), audit.assess(*audit.read_sources(source_root)))

    unittest.main(argv=[sys.argv[0], "Native"])
elif __name__ == "__main__":
    unittest.main()
