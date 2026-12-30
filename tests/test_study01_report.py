# SPDX-License-Identifier: Apache-2.0
"""Independent formatting checks on existing invented Study 01 observations."""

import copy
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import study01_report as report
import study01_support as support
import test_study01_support as fixtures


def synthetic_inputs():
    """Reuse the qualified test fixture and estimators, not a second implementation."""
    selected = fixtures.ObservationSelection()
    selected.setUp()
    paired = selected.run_study()
    local = fixtures.panel(name="Sample 30601")
    digital = {"fnq": local, "national": local + fixtures.panel("NT14", "Invented", withheld=True)}
    contexts = {scope: support.describe(selected.areas[scope], digital[scope],
                                        [row["geography_code"] for row in selected.areas[scope]], scope)
                for scope in report.SCOPES}
    return paired, contexts


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.paired, self.contexts = synthetic_inputs()

    def test_counts_units_and_exact_known_summary_survive_formatting(self):
        tables = report.tables(self.paired, self.contexts)
        coverage = {(row[0], row[1]): row for row in tables["coverage"][1:]}
        self.assertEqual(coverage["fnq", "all"][2:4], ["24", "20"])
        self.assertEqual(coverage["national", "all"][2:4], ["1360", "1352"])
        self.assertEqual(coverage["fnq", "total_pph"][7], "5/6")
        self.assertEqual(coverage["national", "total_pph"][7], "169/170")
        self.assertEqual(len(coverage), 10)  # No FNQ+national combined denominator.
        values = {(row[0], row[1], row[4]): row for row in tables["contrasts"][1:]}
        row = values["fnq", "total_pph", "value"]
        self.assertEqual(row[2:4], ["2023-24", "standardised_rate_per_100000"])
        self.assertEqual(row[6:], ["5", "1", "0", "1", "2", "4", "5", "3"])
        self.assertEqual(values["national", "total_pph", "ratio"][10], "341/4")
        self.assertEqual(values["fnq", "gp_attendances", "value"][2:4], ["2024-25", "crude_rate_per_100"])
        self.assertEqual(tables["context"][1][6], "1/5")
        self.assertEqual(tables["support"][2][3:], ["4", "1", "0"])

    def test_unavailable_is_neither_pending_nor_numeric_zero(self):
        self.assertEqual(report.numeric(0), "0")
        self.assertEqual(report.numeric(None), "UNAVAILABLE")
        self.assertEqual(report.summary_cells(None), ["PENDING"] * 8)
        self.assertEqual(report.summary_cells({"eligible": 0, "missing": 6, "five_number": None, "iqr": None}),
                         ["0", "6"] + ["UNAVAILABLE"] * 6)
        exact = "1000000000000000001/1000000000000000000"
        self.assertEqual(report.numeric(exact), exact)
        for value in (True, float("nan"), float("inf"), "=SUM(A1)", "NaN"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                report.numeric(value)

    def test_refuse_changed_scope_measure_or_admission(self):
        for key in ("scientific_admission", "publication_authorised"):
            changed = copy.deepcopy(self.paired)
            changed[key] = True
            with self.assertRaises(ValueError):
                report.tables(changed, self.contexts)
            changed = copy.deepcopy(self.paired)
            changed["summaries"]["fnq"][key] = True
            with self.assertRaises(ValueError):
                report.tables(changed, self.contexts)
        changed = copy.deepcopy(self.paired)
        changed["summaries"]["national"]["outcomes"]["total_pph"]["year"] = "2024-25"
        with self.assertRaises(ValueError):
            report.tables(changed, self.contexts)
        with self.assertRaises(ValueError):
            report.tables(self.paired, {"fnq": self.contexts["fnq"]})
        with self.assertRaises(ValueError):
            report.tables(self.paired, None)

    def test_fresh_external_bundle_is_deterministic_and_labelled(self):
        with tempfile.TemporaryDirectory() as work:
            a, b = Path(work) / "a", Path(work) / "b"
            ra = report.write_bundle(a, self.paired, self.contexts, synthetic=True)
            rb = report.write_bundle(b, self.paired, self.contexts, synthetic=True)
            self.assertEqual(ra, rb)
            self.assertEqual(ra["mode"], "synthetic")
            self.assertFalse(ra["publication_authorised"])
            self.assertFalse(ra["scientific_admission"])
            for path in a.iterdir():
                self.assertEqual(path.read_bytes(), (b / path.name).read_bytes())
                if path.name in ra["outputs"]:
                    self.assertEqual(sha256(path.read_bytes()).hexdigest(), ra["outputs"][path.name])
            with (a / "coverage.csv").open(newline="") as stream:
                self.assertTrue(all("SYNTHETIC" in row["preparation_status"] for row in csv.DictReader(stream)))
            self.assertIn("SYNTHETIC", (a / "coverage.svg").read_text())
            self.assertIn("SYNTHETIC", (a / "review.md").read_text())
            source = json.loads((a / "manuscript-source.json").read_bytes())
            self.assertEqual(source["sha256"], sha256((ROOT / source["path"]).read_bytes()).hexdigest())
            self.assertIn(source["revision"], source["url"])
            self.assertFalse((a / "manuscript.md").exists())
            with self.assertRaises(ValueError):
                report.write_bundle(a)
            link = Path(work) / "link"
            link.symlink_to(a, target_is_directory=True)
            with self.assertRaises(ValueError):
                report.write_bundle(link / "new")
        with self.assertRaises(ValueError):
            report.write_bundle(ROOT / "unexpected-report")

    def test_shells_are_pending_with_release_disabled(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / "shells"
            receipt = report.write_bundle(dest)
            self.assertEqual(receipt["mode"], "shells")
            value = json.loads((dest / "review.json").read_text())
            self.assertIn("PENDING", value["label"])
            self.assertTrue(all(row[2:] == ["PENDING"] * 8 for row in value["tables"]["coverage"][1:]))
            self.assertFalse(value["publication_authorised"])
            self.assertFalse(value["scientific_admission"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--demo-output":
        paired, contexts = synthetic_inputs()
        print(json.dumps(report.write_bundle(Path(sys.argv[2]), paired, contexts, synthetic=True),
                         indent=2, sort_keys=True))
    else:
        unittest.main()
