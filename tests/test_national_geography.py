import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import national_geography as geo


def fixture():
    mb = {
        "10000010000": ("Residential", "10101000101", "101010001", "10101", "1", 1.0),
        "10000009499": ("NOUSUALRESIDENCE", "19999999999", "199999999", "19999", "1", None),
        geo.OUTSIDE: ("Outside Australia", geo.OUTSIDE, "ZZZZZZZZZ", "ZZZZZ", "Z", None),
    }
    counts = {"10000010000": ("Residential", 1.0, 10, 25, 1),
              "10000009499": ("NOUSUALRESIDENCE", None, None, 3, 1)}
    sa1 = {v[1]: (v[2], v[3], v[4]) for v in mb.values()}
    sa2 = {v[2]: (v[3], v[4]) for v in mb.values()}
    return mb, counts, sa1, sa2


class NativeGeographyTests(unittest.TestCase):
    def test_native_parent_join_and_separate_nonspatial_population(self):
        summary, rows = geo.reconcile(*fixture())
        self.assertEqual(summary["persons_spatial"], 25)
        self.assertEqual(summary["persons_special"], 3)
        self.assertEqual(summary["persons_total"], 28)
        self.assertEqual(summary["missing_count_codes"], [geo.OUTSIDE])
        self.assertEqual(summary["null_dwellings_count"], 1)
        self.assertEqual(rows, [("10101", 1, 25, 10)])
        self.assertFalse(summary["spatial_geometry_qualified"])

    def test_missing_special_dwellings_are_distinct_from_observed_zero(self):
        f = fixture()
        f[0]["17000001777"] = ("SHIPPING", "19797979797", "197979797", "19797", "1", None)
        f[1]["17000001777"] = ("SHIPPING", None, 0, 0, 1)
        f[2]["19797979797"] = ("197979797", "19797", "1")
        f[3]["197979797"] = ("19797", "1")
        summary, _ = geo.reconcile(*f)
        groups = {row["category"]: row for row in summary["special_purpose"]}
        self.assertIsNone(groups["NOUSUALRESIDENCE"]["observed_dwellings"])
        self.assertEqual(groups["NOUSUALRESIDENCE"]["missing_dwelling_mesh_blocks"], 1)
        self.assertEqual(groups["SHIPPING"]["observed_dwellings"], 0)
        self.assertEqual(groups["SHIPPING"]["missing_dwelling_mesh_blocks"], 0)

    def test_missing_regular_count_is_rejected(self):
        f = fixture(); del f[1]["10000010000"]
        with self.assertRaisesRegex(ValueError, "count"):
            geo.reconcile(*f)

    def test_extra_count_is_rejected(self):
        f = fixture(); f[1]["12345678901"] = f[1]["10000010000"]
        with self.assertRaisesRegex(ValueError, "count"):
            geo.reconcile(*f)

    def test_duplicate_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            geo.unique([("a", 1), ("a", 1)])

    def test_parent_mismatch_is_rejected(self):
        f = fixture(); f[2]["10101000101"] = ("101010002", "10101", "1")
        with self.assertRaisesRegex(ValueError, "parent"):
            geo.reconcile(*f)

    def test_missing_or_unrepresented_parent_is_rejected(self):
        f = fixture(); del f[3]["101010001"]
        with self.assertRaisesRegex(ValueError, "parent"):
            geo.reconcile(*f)
        f = fixture(); f[3]["101010002"] = ("10101", "1")
        with self.assertRaisesRegex(ValueError, "parent"):
            geo.reconcile(*f)

    def test_workbook_and_boundary_fields_must_agree(self):
        for field, value in ((0, "Water"), (1, 2.0), (4, 2)):
            f = fixture(); row = list(f[1]["10000010000"])
            row[field] = value; f[1]["10000010000"] = tuple(row)
            with self.subTest(field=field), self.assertRaises(ValueError):
                geo.reconcile(*f)

    def test_invalid_counts_cannot_become_observed_zero(self):
        for field in (2, 3):
            for value in (None, True, -1, .5, "1", float("nan")):
                f = fixture(); row = list(f[1]["10000010000"])
                row[field] = value; f[1]["10000010000"] = tuple(row)
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    geo.reconcile(*f)

    def test_outside_australia_must_have_no_population(self):
        f = fixture(); f[1][geo.OUTSIDE] = ("Outside Australia", None, None, 0, 0)
        with self.assertRaises(ValueError):
            geo.reconcile(*f)
        f = fixture(); del f[0][geo.OUTSIDE]
        with self.assertRaises(ValueError):
            geo.reconcile(*f)

    def test_zero_population_water_and_tiny_area_are_retained(self):
        f = fixture(); f[0]["10000010001"] = ("Water", "10101000101", "101010001", "10101", "1", 0.0000001)
        f[1]["10000010001"] = ("Water", 0.0000001, 0, 0, 1)
        summary, rows = geo.reconcile(*f)
        self.assertEqual(rows, [("10101", 2, 25, 10)])
        self.assertEqual(summary["zero_person_mesh_blocks"], 1)

    def test_special_category_requires_special_native_support(self):
        f = fixture(); row = list(f[0]["10000010000"]); row[0] = "SHIPPING"
        f[0]["10000010000"] = tuple(row)
        row = list(f[1]["10000010000"]); row[0] = "SHIPPING"; f[1]["10000010000"] = tuple(row)
        with self.assertRaises(ValueError):
            geo.reconcile(*f)

    def test_source_hash_and_terms_are_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); p = root / "terms.html"
            identity = ("terms.html", 7, hashlib.sha256(b"allowed").hexdigest())
            with self.assertRaises(OSError):
                geo.verify_file(root, identity)
            p.write_bytes(b"allowed"); self.assertEqual(geo.verify_file(root, identity), p)
            p.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                geo.verify_file(root, identity)

    def test_source_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "actual").write_bytes(b"x")
            (root / "alias").symlink_to(root / "actual")
            with self.assertRaises(ValueError):
                geo.verify_file(root, ("alias", 1, hashlib.sha256(b"x").hexdigest()))

    def test_geography_vintage_cannot_be_inferred_from_column_position(self):
        with self.assertRaises(ValueError):
            geo.check_fields(["MB_CODE16", "SA1_CODE16"], ("MB_CODE21", "SA1_CODE21"))

    def test_runtime_admits_only_the_exact_reviewed_dependency_pair(self):
        for reader, workbook, permitted in (("3.2.0", "3.1.5", True),
                                            ("2.3.1", "3.1.5", False),
                                            ("3.2.1", "3.1.5", False),
                                            ("3.2.0", "3.1.6", False)):
            packages = {"pyshp": reader, "openpyxl": workbook}
            with self.subTest(packages=packages), patch.object(
                    geo.importlib.metadata, "version", side_effect=packages.__getitem__):
                if permitted:
                    self.assertEqual(geo.runtime_identity()["packages"], packages)
                else:
                    with self.assertRaisesRegex(ValueError, "reviewed pyshp/openpyxl"):
                        geo.runtime_identity()

    def test_regional_receipt_and_outputs_are_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = []
            for name in geo.OUTPUT_NAMES:
                target = root / name; target.write_bytes(b"fixture")
                outputs.append(geo.identity(target))
            receipt = {"schema_version": "1.0.0", "status": "passed", "scope": "fnq",
                       "geography_vintage": "ASGS2021", "fnq_sa3_codes": list(geo.FNQ_CODES),
                       "tool_sha256": geo.sha256(Path(geo.__file__)), "sources": geo.source_identities(),
                       "outputs": outputs, "regional_baseline": geo.FNQ_EXPECTED,
                       "runtime": geo.runtime_identity()}
            path = root / "receipt.json"; path.write_text(json.dumps(receipt))
            digest = geo.sha256(path)
            geo.verify_regional(path, digest)
            with self.assertRaises(ValueError):
                geo.verify_regional(path, "0" * 64)
            (root / geo.OUTPUT_NAMES[0]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                geo.verify_regional(path, digest)

    def test_stale_code_and_false_scope_receipts_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); path = root / "receipt.json"
            for receipt in ({"scope": "national", "status": "passed"},
                            {"scope": "fnq", "status": "passed", "tool_sha256": "0" * 64}):
                path.write_text(json.dumps(receipt))
                with self.assertRaises(ValueError):
                    geo.verify_regional(path, geo.sha256(path))

    def test_output_directory_must_be_fresh_and_outside_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp); existing = parent / "old"; existing.mkdir()
            with self.assertRaises(ValueError):
                geo.output_directory(existing)
        with self.assertRaises(ValueError):
            geo.output_directory(Path(geo.__file__).resolve().parents[1] / "forbidden-data")

    def test_output_cannot_reenter_checkout_through_dotdot(self):
        root = Path(geo.__file__).resolve().parents[1]
        path = Path(root.anchor) / "tmp" / ".." / root.relative_to(root.anchor) / "forbidden-data"
        with self.assertRaises(ValueError):
            geo.output_directory(path)

    def test_national_execution_rejects_missing_acceptance_before_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "trusted regional"):
                geo.run(root / "missing-source", root / "out", "national")
            self.assertFalse((root / "out").exists())

    def test_workbook_ignores_only_declared_footer(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "counts.xlsx"
            book = Workbook(); book.remove(book.active)
            for name in (*geo.COUNT_SHEETS, "Contents", "Explanatory Notes"):
                sheet = book.create_sheet(name)
                if name in geo.COUNT_SHEETS:
                    for col, value in enumerate(geo.COUNT_HEADER, 1):
                        sheet.cell(7, col, value)
            sheet = book["Table 1"]
            for col, value in enumerate(("10000010000", "Residential", 1.0, 10, 25, 1), 1):
                sheet.cell(8, col, value)
            sheet.cell(9, 1, "Unexpected omitted row")
            book.save(path)
            with self.assertRaisesRegex(ValueError, "invalid Census"):
                geo.read_counts(path)
            sheet.cell(9, 1, next(iter(geo.FOOTERS))); book.save(path)
            self.assertEqual(set(geo.read_counts(path)), {"10000010000"})
            book.close()


if __name__ == "__main__":
    unittest.main()
