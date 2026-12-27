# SPDX-License-Identifier: Apache-2.0
"""Test the single-area SEIFA reference against invented workbooks only."""

import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_seifa_sa2 as check


def workbook(rows, excluded=(), sheets=("Table 2", "Table 6")):
    book = Workbook()
    book.remove(book.active)
    for name in sheets:
        table = book.create_sheet(name)
        table.append(["Fictional workbook"])
        if name == "Table 2":
            for code, score, national, state in rows:
                table.append([code, "made up", None, score, None, None, national,
                              None, None, None, None, state])
        elif name == "Table 6":
            for code in excluded:
                table.append([code])
    file = BytesIO()
    book.save(file)
    book.close()
    return file.getvalue()


class ReferenceTests(unittest.TestCase):
    def test_original_edition_uses_the_sa2_terms(self):
        terms, book = check.reviewed()
        self.assertEqual((terms.name, book.name), ("terms", "ABS_SEIFA2021_SA2"))
        self.assertEqual((terms.size, book.size), (98540, 1316059))
        self.assertTrue(terms.digest.startswith("4171bcfa"))
        self.assertTrue(book.digest.startswith("372124bb"))
        self.assertEqual(check.REFERENCE.area, "306011138")
        self.assertEqual(check.REFERENCE.national, 8)
        self.assertEqual(check.REFERENCE.state, 9)
        self.assertEqual(str(check.REFERENCE.score), "1059.603666")
        for row in (terms, book):
            argv = check.command(row, Path("target"))
            self.assertEqual(argv[-2:], ["--", row.url])
            self.assertEqual(argv[0:2], ["curl", "-q"])
            self.assertNotIn("--location", argv)
            self.assertEqual(argv[argv.index("--max-filesize") + 1], str(row.size))
            self.assertEqual(argv[argv.index("--proto") + 1], "=https")
        with self.assertRaises(ValueError):
            check.command(check.intake.Asset("other", "original", book.url, book.size, book.digest), Path("target"))

    def test_only_one_included_row_and_the_original_order_of_deciles(self):
        from decimal import Decimal

        ref = check.Reference("999999999", Decimal("123.456789"), 4, 6)
        exact = (ref.area, 123.45678924, 4, 6)
        other = ("999999998", 122, 1, 1)
        for code in (ref.area, int(ref.area)):
            data = workbook([other, (code, *exact[1:])], ["999999990"])
            self.assertTrue(check.compare(data, ref))
        for values in [(123.456790, 4, 6), (exact[1], 6, 4), (None, 4, 6), (True, 4, 6),
                       ("123.456789", 4, 6), (exact[1], None, 6), (exact[1], 4, 6.5),
                       ("=1", 4, 6), (exact[1], 4, "=3+3")]:
            self.assertFalse(check.compare(workbook([(ref.area, *values)]), ref))
        for book in (workbook([other]), workbook([exact, exact]), workbook([exact], [ref.area]),
                     workbook([exact], [int(ref.area)]), workbook([exact], sheets=("Table 2",)),
                     workbook([exact], sheets=("Table 6",)), b"not a workbook"):
            self.assertFalse(check.compare(book, ref))

    def test_changed_terms_prevent_the_workbook_request_and_results_are_aggregate(self):
        from decimal import Decimal

        reference = check.Reference("999999999", Decimal("111.000000"), 2, 7)
        good = workbook([(reference.area, 111, 2, 7)])
        for scenario in ("pass", "terms", "book", "score", "timeout", "truncated", "http"):
            with self.subTest(scenario=scenario), TemporaryDirectory() as tmp:
                expected = {"terms": b"fictional terms only", "book": good}
                if scenario == "score":
                    expected["book"] = workbook([(reference.area, 111, 7, 2)])
                rows = [check.intake.Asset(name, "terms" if name == "terms" else "original",
                                            "https://example.invalid/" + name, len(data),
                                            hashlib.sha256(data).hexdigest()) for name, data in expected.items()]
                calls = []

                def receive(row, path):
                    calls.append(row.name)
                    data = expected[row.name]
                    if scenario == row.name:
                        data = bytes([data[0] ^ 1]) + data[1:]
                    if scenario == "timeout":
                        raise subprocess.TimeoutExpired("fictional", 1)
                    path.write_bytes(data[:-1] if scenario == "truncated" else data)
                    return subprocess.CompletedProcess([], 0, b"503" if scenario == "http" else b"200")

                root = Path(tmp)
                receipt = root / "receipt.json"
                with patch.object(check, "fetch", receive), patch.object(check, "reviewed", return_value=rows), \
                        patch.object(check, "REFERENCE", reference):
                    code = check.check(root, receipt, {})
                result = json.loads(receipt.read_bytes())
                blocked = scenario in ("terms", "timeout", "truncated", "http")
                self.assertEqual(calls, ["terms"] if blocked else ["terms", "book"])
                self.assertEqual(code, 0 if scenario == "pass" else 1)
                self.assertIs(result["matched"], scenario == "pass")
                self.assertIs(result["attempted"], scenario in ("score", "pass"))
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                self.assertEqual(list(root.iterdir()), [receipt])
                for key in ("publication_authorised", "analytical_admission", "redistribution_authorised",
                            "care_approval", "additional_indices_admitted", "individual_inference"):
                    self.assertIs(result[key], False)
                for secret in ("fictional", "999999999", "111.000000", "example.invalid"):
                    self.assertNotIn(secret, receipt.read_text())


if __name__ == "__main__":
    unittest.main()
