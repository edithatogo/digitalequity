"""No publisher rows or network calls in routine tests."""
import hashlib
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
