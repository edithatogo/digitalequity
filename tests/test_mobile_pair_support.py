# SPDX-License-Identifier: Apache-2.0
"""Fictional RTR histograms. No public measurement records in these tests."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import mobile_pair_support as mobile


def fixture(near=2, far=1, overflow=1):
    # Known counts in [0,3), [3,6), [99,102) and [300,+infinity).
    doc = dict(download_kbit=None, download_kbit_fine=None, upload_kbit=None,
               upload_kbit_fine=None)
    for field, step, cells in (("ping_ms", 30, {0: near + 1, 3: far}),
                               ("ping_ms_fine", 3, {0: near, 1: 1, 33: far})):
        doc[field] = [{"lower_bound": i * step, "upper_bound": (i + 1) * step,
                       "results": cells.get(i, 0)} for i in range(300 // step)]
        if overflow:
            doc[field].append({"lower_bound": 300, "upper_bound": None, "results": overflow})
    return doc


def series():
    return {(tech, floor): mobile.histogram(fixture(k)) for tech in ("4G", "5G")
            for floor, k in ((1, 6), (3000, 4), (5000, 4), (10000, 1))}


class MobilePairSupport(unittest.TestCase):
    def test_coarse_and_fine_are_one_histogram(self):
        result = mobile.histogram(fixture())
        self.assertEqual(len(result), 101)
        self.assertEqual([result[i] for i in (0, 1, 33, 100)], [2, 1, 1, 1])
        self.assertEqual(sum(result), 5)
        self.assertEqual(mobile.histogram(fixture(overflow=0))[-1], 0)

    def test_empty_counts_are_not_missing(self):
        doc = fixture(overflow=0)
        for field in ("ping_ms", "ping_ms_fine"):
            for row in doc[field]:
                row["results"] = 0
        self.assertEqual(mobile.histogram(doc), (0,) * 101)
        doc["ping_ms"] = []
        with self.assertRaises(ValueError):
            mobile.histogram(doc)

    def test_rejects_bad_units_gaps_and_overflow(self):
        for i, key, wrong in [(0, "lower_bound", False), (3, "upper_bound", 12.01),
                              (8, "lower_bound", 23), (99, "upper_bound", None),
                              (100, "upper_bound", 303), (100, "lower_bound", 301)]:
            with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                doc = fixture()
                doc["ping_ms_fine"][i][key] = wrong
                mobile.histogram(doc)

    def test_rejects_unexpected_metrics_identifiers_and_invalid_counts(self):
        for wrong in (-1, None, "1", 1.0, True):
            with self.subTest(value=wrong), self.assertRaises(ValueError):
                doc = fixture()
                doc["ping_ms_fine"][1]["results"] = wrong
                mobile.histogram(doc)
        for field in ("upload_kbit", "device"):
            doc = fixture()
            doc[field] = []
            with self.assertRaises(ValueError):
                mobile.histogram(doc)
        doc = fixture()
        doc["ping_ms"][0]["device"] = "synthetic"
        with self.assertRaises(ValueError):
            mobile.histogram(doc)

    def test_rejects_swapped_bins_even_with_correct_totals(self):
        # Move mass across 30 ms groups. An intra-group edit needs the byte lock.
        for field, other in (("ping_ms", 3), ("ping_ms_fine", 33)):
            doc = fixture()
            a, b = doc[field][0], doc[field][other]
            a["results"], b["results"] = b["results"], a["results"]
            with self.assertRaises(ValueError):
                mobile.histogram(doc)

    def test_overflow_is_a_single_open_tail(self):
        doc = fixture()
        doc["ping_ms"].pop()
        with self.assertRaises(ValueError):
            mobile.histogram(doc)

    def test_filtered_views_do_not_create_independent_pairs(self):
        result = mobile.reconcile(series())
        self.assertEqual(result["views"], 8)
        self.assertEqual(result["distinct_histograms"], 3)
        self.assertEqual(result["technology_with_support"], ["4G", "5G"])
        self.assertTrue(result["open_tail_observed"])
        self.assertFalse(result["fit_authorised"])
        self.assertFalse(result["independent_holdout_verified"])
        self.assertEqual(result["assessment_status"], "scenario_only")
        for key in ("calibrated_score", "heldout_accuracy", "baseline_comparison", "pairs"):
            self.assertIsNone(result[key])
        self.assertNotIn("results", str(result))

    def test_non_nested_bins_fail_even_when_total_falls(self):
        views = series()
        views["5G", 10000] = mobile.histogram(fixture(1, 2))
        with self.assertRaises(ValueError):
            mobile.reconcile(views)

    def test_zero_support_and_absent_view_differ(self):
        views = series()
        for key in views:
            if key[0] == "4G":
                views[key] = (0,) * 101
        self.assertEqual(mobile.reconcile(views)["technology_with_support"], ["5G"])
        del views["4G", 1]
        with self.assertRaises(ValueError):
            mobile.reconcile(views)

    def test_locked_queries_match_requested_technology_time_area_and_upload_units(self):
        lock = mobile.read_verified(mobile.LOCK, mobile.LOCK_SHA, "source lock changed")
        seen = set()
        for entry in lock["sources"]:
            if not entry["path"].endswith(".json"):
                continue
            url = urlsplit(entry["url"])
            self.assertEqual((url.scheme, url.netloc, url.path), (
                "https", "data.netztest.at", "/opendata/opentests/histogram"))
            tech, floor = entry["id"][1:].split("-")
            self.assertEqual(parse_qs(url.query, strict_parsing=True, keep_blank_values=True), {
                "lat": [">-18", "<-11"], "long": [">138", "<147"],
                "time": [">1609459200000", "<1767225600000"],
                "cat_technology": [tech.upper()], "upload_kbit": [">" + floor],
                "measurement": ["ping"]})
            self.assertEqual(entry["rights"]["terms_source_id"], "terms")
            seen.add((tech.upper(), int(floor)))
        self.assertEqual(seen, mobile.VIEWS)

    def test_missing_source_root_is_not_printed(self):
        result = subprocess.run([sys.executable, "-IB", str(ROOT / "tools/mobile_pair_support.py"),
                                 "--offline", "--source-root", "fictional-absent-root"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("fictional-absent-root", result.stderr)


if __name__ == "__main__":
    unittest.main()
