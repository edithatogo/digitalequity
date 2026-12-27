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


def rewrite(data, sheet_number, edit):
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET

    output = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(output, "w") as target:
        for name in source.namelist():
            raw = source.read(name)
            if name == f"xl/worksheets/sheet{sheet_number}.xml":
                root = ET.fromstring(raw)
                edit(root)
                raw = ET.tostring(root)
            target.writestr(name, raw)
    return output.getvalue()


class StoredCellTests(unittest.TestCase):
    def setUp(self):
        from decimal import Decimal

        self.ref = check.Reference("913579246", Decimal("111.000000"), 4, 6)
        self.point = (self.ref.area, 111, 4, 6)
        self.data = workbook([self.point])

    def test_text_codes_must_not_hide_an_exclusion(self):
        from xml.etree import ElementTree as ET

        def duplicate_text(root):
            node = root.find(".//{*}c[@r='A2']/{*}is")
            ET.SubElement(node, node[0].tag).text = "different"

        def mixed(root):
            node = root.find(".//{*}c[@r='A2']/{*}is")
            node[0].text = "another"
            run = ET.SubElement(node, node[0].tag[:-1] + "r")
            ET.SubElement(run, node[0].tag).text = self.ref.area

        excluded = workbook([self.point], [self.ref.area])
        for change in (mixed, duplicate_text):
            with self.subTest(variant=change.__name__):
                self.assertFalse(check.compare(rewrite(excluded, 2, change), self.ref))
        for alternate in ("9.13579246e8", "0913579246", " 913579246 ", "913579246.0"):
            with self.subTest(variant=alternate):
                self.assertFalse(check.compare(workbook([self.point], [alternate]), self.ref))

    def test_shared_identifiers_and_rich_runs_remain_literal(self):
        from xml.etree import ElementTree as ET
        from zipfile import ZipFile

        def index(root):
            cell = root.find(".//{*}c[@r='A2']")
            cell.set("t", "s")
            cell.remove(cell[0])
            ET.SubElement(cell, cell.tag[:-1] + "v").text = "0"

        data = rewrite(self.data, 1, index)
        for entry, valid in (("<t>913579246</t>", True), ("<r><t>9135</t></r><r><t>79246</t></r>", True),
                             ("<t>other</t><t>913579246</t>", False)):
            out = BytesIO()
            with ZipFile(BytesIO(data)) as source, ZipFile(out, "w") as target:
                for name in source.namelist():
                    raw = source.read(name)
                    if name == "[Content_Types].xml":
                        types = ET.fromstring(raw)
                        ET.SubElement(types, types[0].tag.replace("Default", "Override"),
                                      PartName="/xl/sharedStrings.xml", ContentType=(
                                          "application/vnd.openxmlformats-officedocument."
                                          "spreadsheetml.sharedStrings+xml"))
                        raw = ET.tostring(types)
                    target.writestr(name, raw)
                target.writestr("xl/sharedStrings.xml",
                                 '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                 f'<si>{entry}</si></sst>')
            with self.subTest(entry=entry):
                self.assertIs(check.compare(out.getvalue(), self.ref), valid)

    def test_mixed_text_and_extra_run_children_are_ambiguous(self):
        from xml.etree import ElementTree as ET

        def corrupt(root):
            node = root.find(".//{*}c[@r='A2']/{*}is")
            text, = node
            if kind == "tail":
                text.tail = "extra"
            elif kind == "prefix":
                node.text = self.ref.area
            else:
                node.remove(text)
                run = ET.SubElement(node, text.tag[:-1] + "r")
                run.append(text)
                if kind == "nested":
                    inner = ET.SubElement(run, run.tag)
                    ET.SubElement(inner, text.tag).text = self.ref.area
                elif kind == "run_text":
                    run.text = self.ref.area
                else:
                    child = ET.SubElement(run, text.tag[:-1] + "rPr")
                    ET.SubElement(child, text.tag).text = self.ref.area

        for kind in ("tail", "prefix", "nested", "run_text", "invalid_properties"):
            for tab in (1, 2):
                with self.subTest(variant=kind, tab=tab):
                    data = workbook([self.point], ["other"])
                    self.assertFalse(check.compare(rewrite(data, tab, corrupt), self.ref))

    def test_decimal_literals_are_compared_before_binary_conversion(self):
        for cell, value, valid in (("D2", "111.0000004999999999", True),
                                   ("D2", "111.0000005", False),
                                   ("D2", "110.9999995000000001", True),
                                   ("D2", "110.9999995", False),
                                   ("G2", "4.0000000000000001", False),
                                   ("L2", "5.9999999999999999", False),
                                   ("D2", "1.11E2", True)):
            with self.subTest(cell=cell, value=value):
                def change(root):
                    root.find(f".//{{*}}c[@r='{cell}']/{{*}}v").text = value
                self.assertIs(check.compare(rewrite(self.data, 1, change), self.ref), valid)

    def test_cached_formula_cannot_hide_an_area_code(self):
        for tab, address in ((1, "A3"), (2, "A2")):
            formula = "=" + self.ref.area
            rows = [self.point] + ([(formula, 1, 1, 1)] if tab == 1 else [])
            altered = workbook(rows, [formula] if tab == 2 else [])

            def cache(root):
                root.find(f".//{{*}}c[@r='{address}']/{{*}}v").text = self.ref.area

            with self.subTest(tab=tab):
                self.assertFalse(check.compare(rewrite(altered, tab, cache), self.ref))

    def test_reader_diagnostics_fail_silently_in_both_tables(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import warnings

        from openpyxl import load_workbook

        for tab, address in ((1, "A3"), (2, "A2"), (1, "D2")):
            with self.subTest(tab=tab, address=address):
                book = load_workbook(BytesIO(self.data))
                cell = book["Table 2" if tab == 1 else "Table 6"][address]
                cell.value = int(self.ref.area)
                cell.number_format = "yyyy-mm-dd"
                file = BytesIO()
                book.save(file)
                book.close()
                with warnings.catch_warnings(), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                    warnings.simplefilter("always")
                    ok = check.compare(file.getvalue(), self.ref)
                self.assertEqual((ok, len(out.getvalue()), len(err.getvalue())), (False, 0, 0))

    def test_duplicate_cells_rows_and_inconsistent_coordinates(self):
        from copy import deepcopy
        from xml.etree import ElementTree as ET

        def duplicate_score(root):
            row = root.find(".//{*}row[@r='2']")
            cell = deepcopy(row.find("{*}c[@r='D2']"))
            cell[0].tag = cell.tag[:-1] + "f"
            row.insert(2, cell)

        def duplicate_row(root):
            rows = root.find("{*}sheetData")
            rows.append(deepcopy(rows[-1]))

        def mask_exclusion(root):
            row = root.find(".//{*}row[@r='2']")
            cell = ET.SubElement(row, row[0].tag, r="A2", t="n")
            ET.SubElement(cell, cell.tag[:-1] + "v").text = "913579247"

        def wrong_row(root):
            root.find(".//{*}c[@r='G2']").set("r", "G3")

        for edit in (duplicate_score, duplicate_row, wrong_row):
            with self.subTest(edit=edit.__name__):
                self.assertFalse(check.compare(rewrite(self.data, 1, edit), self.ref))
        excluded = workbook([self.point], [int(self.ref.area)])
        self.assertFalse(check.compare(rewrite(excluded, 2, mask_exclusion), self.ref))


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
