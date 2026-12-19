# SPDX-License-Identifier: Apache-2.0
"""Offline tests use one fictitious, isolated source file."""

from copy import deepcopy
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools import coverage_reconciliation as coverage


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.line = b"SF:/home/runner/work/digitalequity/digitalequity/src/example.rs\n"
        self.raw = self.line + b"DA:1,22\nDA:3,0\nLF:3\nLH:2\nend_of_record\n"
        totals = {"lines": 2, "hits": 1, "misses": 1, "partials": 0}
        self.source = {"src/example.rs": ("b" * 40, 3)}
        self.report = {"totals": dict(totals, files=1, sessions=1), "files": [
            {"name": "src/example.rs", "line_coverage": [[1, 0], [3, 1]], "totals": totals}]}
        self.public = {"branch": "main", "commitid": self.sha, "state": "complete",
                       "report": self.report, "totals": self.report["totals"]}
        self.rust = dict(deepcopy(self.report), commit_file_url=coverage.URL + self.sha + "/tree/")

    def check(self):
        return coverage.compare(self.sha, self.raw, self.public, self.rust, self.source)

    def test_checks_da_states_without_equating_summary_denominators(self):
        result = self.check()
        self.assertEqual((result["files"], result["lines"], result["hits"], result["misses"]),
                         (1, 2, 1, 1))
        self.assertEqual((result["native_lf"], result["native_lh"]), (3, 2))

    def test_equal_totals_cannot_hide_misplaced_or_stale_lines(self):
        row = self.report["files"][0]
        for cases in ([[1, 1], [3, 0]], [[1, 0], [1, 1]], [[1, 0], [4, 1]],
                      [[1, False], [3, 1]], [[1, 0], [3, 2]], [[1, 0]]):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                row["line_coverage"] = cases
                self.rust["files"] = deepcopy(self.report["files"])
                self.check()

    def test_impossible_native_summary_bounds_are_rejected(self):
        for fragment in (b"LF:0\nLH:0", b"LF:10000\nLH:1", b"LF:3\nLH:4"):
            raw = self.raw.replace(b"LF:3\nLH:2", fragment)
            with self.subTest(fragment=fragment), self.assertRaises(ValueError):
                coverage.compare(self.sha, raw, self.public, self.rust, self.source)

    def test_same_states_do_not_establish_the_requested_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "provider.json"
            filtered = b'{"lines":2,"diff":0}'
            expected = hashlib.sha256(filtered).hexdigest()
            path.write_bytes(filtered)
            self.assertEqual(coverage.report(path, expected)["lines"], 2)
            path.write_bytes(b'{"lines":2,"diff":[]}')
            with self.assertRaises(ValueError):
                coverage.report(path, expected)
            duplicate = b'{"lines":2,"lines":2}'
            path.write_bytes(duplicate)
            with self.assertRaises(ValueError):
                coverage.report(path, hashlib.sha256(duplicate).hexdigest())

    def test_original_provider_prefix_is_evidence_of_failure(self):
        self.report["files"][0]["name"] = "digitalequity/src/example.rs"
        self.rust["files"] = deepcopy(self.report["files"])
        with self.assertRaises(ValueError):
            self.check()

    def test_native_input_must_name_a_complete_single_record_per_real_source(self):
        for bad in (self.raw * 2, self.raw.replace(b"DA:3", b"DA:1"), self.raw[:-15],
                    self.raw.replace(b"DA:3,0", b"DA:3,-1"), self.raw.replace(b"LH:2", b""),
                    self.raw.replace(b"src/", b"../"), b"", self.raw.replace(b"DA:3", b"DA:4")):
            with self.subTest(raw=bad), self.assertRaises(ValueError):
                coverage.compare(self.sha, bad, self.public, self.rust, self.source)

    def test_revision_processing_and_flagged_report_must_match(self):
        for key, value in (("branch", "other"), ("commitid", "b" * 40), ("state", "pending")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                coverage.compare(self.sha, self.raw, dict(self.public, **{key: value}),
                                 self.rust, self.source)
        self.rust["files"][0]["line_coverage"] = [[1, 1], [3, 0]]
        with self.assertRaises(ValueError):
            self.check()

    def test_source_length_totals_or_duplicate_file_drift_fail(self):
        with self.assertRaises(ValueError):
            coverage.compare(self.sha, self.raw, self.public, self.rust,
                             {"src/example.rs": ("b" * 40, 2)})
        self.rust["totals"]["lines"] = 3
        with self.assertRaises(ValueError):
            self.check()
        self.rust["totals"]["lines"] = 2
        self.report["files"].append(self.report["files"][0])
        with self.assertRaises(ValueError):
            self.check()

    def test_exact_hosted_artifact_and_single_member_are_required(self):
        for extra in (False, True):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr("lcov.info", self.raw)
                if extra:
                    archive.writestr("other", self.raw)
            blob = buf.getvalue()
            digest = hashlib.sha256(blob).hexdigest()
            if not extra:
                self.assertEqual(coverage.read_artifact(blob, digest), self.raw)
                with self.assertRaises(ValueError):
                    coverage.read_artifact(blob, "f" * 64)
            else:
                with self.assertRaises(ValueError):
                    coverage.read_artifact(blob, digest)
