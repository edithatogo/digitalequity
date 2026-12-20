"""No publisher rows or network calls in routine tests."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import mobile_audit as audit
from tools import track07_release as release
from tools.source_readiness import strict_json


class InventoryTests(unittest.TestCase):
    def test_only_inventory_leaves_acquisition(self):
        data = b"Road,Category\r\nprivate,unknown\r\n"
        result = audit.inventory(data)
        self.assertEqual(result["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(result["columns"], ["Road", "Category"])
        self.assertEqual(result["records"], 1)
        self.assertNotIn("private", str(result))
        self.assertFalse(result["analytical_admission"])

    def test_non_csv_ragged_empty_duplicate_and_unsafe_headers_refused(self):
        for data in (b"<html>failed", b"a,b\nx", b"a,b\n", b"a,A\nx,y",
                     b"a,b\nx,y,z", b"a,b\x00\nc,d", b"=a,b\nc,d"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                audit.inventory(data)

    def test_cli_verifies_expected_identity_without_approving_research(self):
        data = b'Road,Category\r\n"North, one","Two\nlines"\r\n'
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.csv"
            path.write_bytes(data)
            argv = [sys.executable, "-I", "-B", audit.__file__, "--offline",
                    "--csv", str(path), "--expected-sha256", digest]
            result = subprocess.run(argv, check=True, capture_output=True)
            metadata = json.loads(result.stdout)
            self.assertEqual(metadata["records"], 1)
            self.assertFalse(metadata["analytical_admission"])
            path.write_bytes(data.replace(b"North", b"South"))
            refused = subprocess.run(argv, capture_output=True)
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(refused.stdout, b"")
            self.assertNotIn(b"South", refused.stderr)

    def test_browser_inventory_matches_python_on_quoted_multiline_csv(self):
        # The Space runs locally in the reader's browser. Use the same module
        # on synthetic data in CI, without fetching any research files.
        data = b'\xef\xbb\xbfRoad,Category,Other\r\n"A, B","Two\nlines",\r\nx,"A ""quote""",1'
        module = Path(audit.__file__).parent / "mobile-audit" / "audit.mjs"
        script = """
            import {readFileSync} from 'node:fs';
            import {pathToFileURL} from 'node:url';
            import {webcrypto} from 'node:crypto';
            if (!globalThis.crypto) globalThis.crypto = webcrypto;
            const {inspectCsv} = await import(pathToFileURL(process.argv[1]));
            const inventory = await inspectCsv(readFileSync(0));
            console.log(JSON.stringify(inventory));
            for (const text of ['a,A\\nx,y', 'a,b\\nx', 'a,b\\n', 'a,b\\nx,y,z',
                                'a,b\\nx,"open', 'a,b\\n"a"b,x', 'a,b\\nx,\\0',
                                '<html>error</html>', '=x,y\\na,b']) {
                try { await inspectCsv(new TextEncoder().encode(text)); }
                catch { continue; }
                throw Error('unexpected CSV acceptance');
            }
        """
        result = subprocess.run(["node", "--input-type=module", "-e", script, str(module)],
                                input=data, capture_output=True, check=True, timeout=20)
        self.assertEqual(json.loads(result.stdout), audit.inventory(data))
        self.assertEqual(audit.inventory(data)["records"], 2)

    def test_public_checker_matches_the_reviewed_release(self):
        receipt = strict_json(release.EVIDENCE / "track07-mobile-review.json")
        space = receipt["publication"]["space"]
        folder = Path(audit.__file__).parent / "mobile-audit"
        self.assertEqual({r["path"] for r in space["files"]},
                         {"index.html", "page.mjs", "audit.mjs", "README.md"})
        for item in space["files"]:
            data = (folder / item["path"]).read_bytes()
            self.assertEqual(len(data), item["bytes"])
            self.assertEqual(release.git_blob(data), item["git_blob"])
        page = (folder / "index.html").read_text(encoding="utf-8")
        self.assertIn(receipt["audit"]["url"], page)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("form-action 'none'", page)

    def test_map_migration_cannot_qualify_the_earlier_download(self):
        evidence = strict_json(release.EVIDENCE / "track07-mobile-review.json")
        view = evidence["carrier"]["view"]
        self.assertGreater(view["change_log_migration"], evidence["audit"]["publication_date"])
        self.assertIsNone(view["applies_to_september_csv"])
        self.assertIsNone(evidence["audit"]["comparison_release"])
        self.assertEqual(view["series_by_audit_year"]["1"], "ACCC RKR 2025")
        self.assertEqual(view["series_by_audit_year"]["2"], "ACMA standard 2026")
        self.assertEqual(view["series_by_audit_year"]["3"], "ACMA standard 2026")
        self.assertEqual(sum(map(len, view["technologies"].values())), 8)
        for source in ("audit", "carrier"):
            self.assertIs(evidence[source]["analytical_admission"], False)
            self.assertIsNone(evidence[source]["analysis_rows"])
        self.assertIs(evidence["publication"]["raw_audit_included"], False)
        self.assertIs(evidence["publication"]["carrier_geometry_included"], False)


class SeptemberStructureTests(unittest.TestCase):
    """All inputs below are fictitious. They exercise grammar, never research."""

    def csv_bytes(self, *edits, headers=None):
        polygon = "MULTIPOLYGON (((10.0 -1.0,11.0 -1.0,10.0 -2.0,10.0 -1.0)))"
        row = [polygon, "1", "321", "TPG", "QLD", "Example",
               "No audit roads coverage", "With MNO claimed coverage",
               "Coverage not found", "PRIVATE DETAIL", "2024", "29", "2", "202409-b1"]
        stream = io.StringIO(newline="")
        out = csv.writer(stream)
        out.writerow(headers or audit.SEPTEMBER_COLUMNS)
        for edit in edits or ({},):
            out.writerow([edit.get(i, v) for i, v in enumerate(row)])
        return stream.getvalue().encode("utf-8-sig")

    def test_identity_is_scoped_to_batch_and_repeated_tiles_are_not_records(self):
        data = self.csv_bytes({}, {13: "202502-y2b2", 10: "2025", 11: "1", 12: "1"},
                              {1: "2", 3: "Optus", 4: "Queensland"})
        report = audit.check_structure(data)
        self.assertTrue(report["batch_fid_unique"])
        self.assertFalse(report["fid_unique"])
        self.assertFalse(report["tile_operator_unique"])
        self.assertEqual(report["field_date_range"], ["2024-02-29", "2025-01-01"])
        self.assertFalse(report["feedback_prediction_conflict"])
        self.assertNotIn("PRIVATE DETAIL", str(report))
        self.assertNotIn("Example", str(report))
        self.assertNotIn("10.0", str(report))
        self.assertFalse(report["analytical_admission"])
        self.assertIsNone(report["analysis_rows"])

    def test_published_definition_conflict_is_visible_without_reclassifying(self):
        absent = "No MNO claimed coverage"
        a = audit.check_structure(self.csv_bytes({7: absent}))
        b = audit.check_structure(self.csv_bytes({7: absent, 8: "No feedback from MNO"}))
        self.assertTrue(a["feedback_prediction_conflict"])
        self.assertFalse(b["feedback_prediction_conflict"])
        for r in (a, b):
            self.assertFalse(r["analytical_admission"])
            self.assertFalse(r["raw_redistribution"])
            self.assertIsNone(r["comparison_release"])
            self.assertIsNone(r["survey_denominator"])

    def test_invalid_headers_keys_dates_or_labels_fail_without_echoing_values(self):
        with self.assertRaises(ValueError):
            audit.check_structure(self.csv_bytes(headers=list(reversed(audit.SEPTEMBER_COLUMNS))))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.check_structure(self.csv_bytes({}, {3: "Telstra", 2: "888"}))
        for edit in ({1: "01"}, {2: "-1"}, {3: "Other"}, {4: "Other"}, {5: "  "},
                     {6: "Other"}, {7: "Other"}, {8: "Other"}, {10: "2025"},
                     {10: "2026", 12: "9", 11: "19"}, {11: "0"}, {12: "13"},
                     {13: "202409"}, {0: "POLYGON EMPTY"}):
            with self.subTest(edit=edit), self.assertRaises(ValueError) as raised:
                audit.check_structure(self.csv_bytes(edit))
            self.assertNotIn("PRIVATE DETAIL", str(raised.exception))
            self.assertNotIn("Other", str(raised.exception))

    def test_multipart_and_holes_require_closed_nonempty_2d_rings(self):
        shell = "0 0,2 0,2 2,0 2,0 0"
        hole = "0.1 0.1,0.1 0.2,0.2 0.2,0.1 0.1"
        multi = f"MULTIPOLYGON ((({shell}),({hole})), ((3 0,4 0,4 1,3 0)))"
        audit.check_structure(self.csv_bytes({0: multi}))
        for invalid in (multi[:-1], multi + " extra", multi.replace(shell, ""),
                        multi.replace(hole, "1 1,1 1,1 1,1 1"),
                        multi.replace(hole, "1 1,2 2,2 1,1 2"),
                        multi.replace(hole, "1 1,2 2,1 1"), multi.replace("4 1", "4 NaN"),
                        multi.replace("4 1", "4 1 0"), multi.replace("4 1", "4 1,"),
                        multi.replace("3 0", "3.0"), multi.replace("), ((", "),(")):
            with self.subTest(wkt=invalid), self.assertRaises(ValueError):
                audit.check_structure(self.csv_bytes({0: invalid}))

    def test_strict_cli_can_never_substitute_an_arbitrary_independent_digest(self):
        data = self.csv_bytes()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.csv"
            path.write_bytes(data)
            args = [sys.executable, "-I", "-B", audit.__file__, "--offline", "--csv",
                    str(path), "--september-2026", "--expected-sha256", hashlib.sha256(data).hexdigest()]
            result = subprocess.run(args, capture_output=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"release fingerprint", result.stderr)
            self.assertNotIn(b"PRIVATE DETAIL", result.stderr)
