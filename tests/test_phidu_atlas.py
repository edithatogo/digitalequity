# SPDX-License-Identifier: Apache-2.0
"""Synthetic contract tests. No publisher assets or network access required."""

import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import phidu_atlas as atlas


class WorkbookTests(unittest.TestCase):
    def test_count_and_rate_are_distinct_from_fte(self):
        row = atlas.profession(8, 20000, 40)
        self.assertEqual(row["registered_count"], 8)
        self.assertEqual(row["erp"], 20000)
        self.assertEqual(row["rate_per_100000"], 40)
        self.assertNotIn("fte", row)
        self.assertNotIn("capacity", row)

    def test_zero_is_published_zero(self):
        self.assertEqual(atlas.profession(0, 1000, 0)["registered_count"], 0)
        for marker in (None, "#", "n.p.", "n.a.", ".."):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                atlas.profession(marker, 1000, 0)

    def test_reject_invalid_or_inconsistent_measures(self):
        for values in ((True, 1, 100000), (0, True, 0), (1, 0, 0), (1.5, 100, 1500),
                       (-1, 1000, -100), (8, 20000, 41), (8, 20000, 40.1),
                       (8, 20000, math.inf), (0, 1000, False), (0, 1000, math.nan)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                atlas.profession(*values)

    def test_invalid_lga_keys(self):
        inventory = {"32080": "Cairns"}
        for code, name in ((32080.0, "Cairns"), (True, "Cairns"), (32080, "Other"),
                           (39999, "Unknown Qld"), (None, "Queensland"), (32080, "")):
            with self.subTest(code=code, name=name), self.assertRaises(ValueError):
                atlas.area(code, name, inventory, set())
        with self.assertRaises(ValueError):
            atlas.area(32080, "Cairns", inventory, {"32080"})
        self.assertEqual(atlas.area(32080, "Cairns", inventory, set()), "32080")

    def test_column_orientation(self):
        row = [32080, "Cairns"] + [3, 30000, 10, None] * 14 + [1, 30000, 100000/30000]
        items = atlas.workforce(row, 18)
        self.assertEqual(len(items), 15)
        self.assertEqual(items[0]["source_cell"], "C18")
        self.assertEqual(items[-1]["source_cell"], "BG18")
        self.assertEqual(items[0]["registered_count"], 3)
        self.assertEqual(items[-1]["registered_count"], 1)
        row[3:5] = 15000, 20
        with self.assertRaisesRegex(ValueError, "population"):
            atlas.workforce(row, 18)

    def test_non_integer_registrations_are_never_headcounts(self):
        observed = atlas.profession(5.2, 10400.0, 50, "72800")
        self.assertEqual(observed["status"], "fractional_input_unresolved")
        self.assertIsNone(observed["registered_count"])
        self.assertIsNone(observed["erp"])
        self.assertIsNone(observed["rate_per_100000"])
        with self.assertRaises(ValueError):
            atlas.profession(5.2, 10400.0, 51, "72800")
        with self.assertRaises(ValueError):
            atlas.profession(5.2, 10400.0, 50, "32080")

    def test_suppressed_registration_does_not_reconstruct_rate_or_erp(self):
        result = atlas.profession("#", "..", "..", "44000")
        self.assertEqual(result["status"], "source_suppressed")
        self.assertIsNone(result["registered_count"])
        for malformed in [("#", 2000, 5), ("#", "..", 0), ("#", None, None)]:
            with self.assertRaises(ValueError):
                atlas.profession(*malformed, "44000")

    def test_preserve_all_three_ed_states(self):
        self.assertEqual(atlas.presentation((6.25, 123.5, 100, "**"), "32080")["estimated_count"], 6.25)
        for code, cells, expected in [
                ("32080", ("#", "..", "..", ".."), "source_suppressed"),
                ("71150", (None,) * 4, "source_blank")]:
            row = atlas.presentation(cells, code)
            self.assertEqual(row["status"], expected)
            self.assertIsNone(row["estimated_count"])
            self.assertIsNone(row["indirect_asr_per_100000"])
        for bad in (("#", 30, 100, ".."), (None,) * 4, (5.9, 1, 100, ""), (6, True, 10, ""),
                    (6, -1, 90, ""), (6, 8, float("inf"), ""), (6, 4, 50, "***")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                atlas.presentation(bad, "32080")

    def test_fractional_estimates_and_quality_flags(self):
        row = [32080, "Cairns", "Poor"] + [20.8, 703.8, 101, "*", None] * 5 + [112, 800.5, 110, ""]
        items = atlas.emergency(row, 18)
        self.assertEqual(items["allocation_quality"], "Poor")
        self.assertEqual(items["estimates"][0]["estimated_count"], 20.8)
        self.assertEqual(items["estimates"][-1]["source_cell"], "AC18")
        self.assertEqual(items["estimates"][-1]["estimated_count"], 112)
        row[2] = "Observed"
        with self.assertRaises(ValueError):
            atlas.emergency(row, 18)

    def test_national_requires_exact_verified_regional_result(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            receipt = root / "regional.json"
            args = SimpleNamespace(scope="aust", source_root=root, output=root / "out", regional=None)
            with self.assertRaisesRegex(ValueError, "regional"):
                atlas.run(args)
            self.assertFalse(args.output.exists())
            receipt.write_text('{"scope":"qld","status":"passed"}')
            with self.assertRaisesRegex(ValueError, "regional"):
                atlas.match_regional(receipt, {"scope":"qld", "profiles":{}})
            self.assertFalse(args.output.exists())

    def test_output_refuses_existing_or_in_repo_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                atlas.output_path(Path(tmp))
            with self.assertRaises(ValueError):
                atlas.output_path(atlas.ROOT / "data" / "example")
            self.assertEqual(atlas.output_path(Path(tmp) / "new"), Path(tmp).resolve() / "new")

    def test_unreviewed_gate_never_passes(self):
        def stub(dossier, _root):
            return dossier["gates"]

        with patch.object(atlas, "evaluate", stub):
            with patch.dict(atlas.GATES, phidu=atlas.GATES["phidu"] + ("future_requirement",)):
                gates = atlas.gate({}, None, "qld", "phidu")
                self.assertNotEqual(gates.get("future_requirement", {}).get("status"), "passed")

    def test_cross_release_comparison_ignores_addresses_only(self):
        row = {"name": "Cairns", "workforce": [{"source_cell": "C9", "registered_count": 11}],
               "ed": {"allocation_quality": "Poor", "estimates": [{"source_cell": "D9", "status": "source_suppressed"}]}}
        left = {"32080": row}
        right = copy.deepcopy(left)
        right["32080"]["workforce"][0]["source_cell"] = "C243"
        atlas.same_region(left, right)
        for field in ("workforce", "ed", "name", "membership"):
            changed = copy.deepcopy(right)
            if field == "workforce":
                changed["32080"][field][0]["registered_count"] = 12
            elif field == "ed":
                changed["32080"][field]["allocation_quality"] = "Good"
            elif field == "name":
                changed["32080"][field] = "Brisbane"
            else:
                changed["32810"] = row
            with self.subTest(field=field), self.assertRaises(ValueError):
                atlas.same_region(left, changed)

    def test_physical_snapshot_rejects_change_or_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            book = root / "book"
            book.write_bytes(b"v1")
            entry = {"path": book.name, "sha256": atlas.digest(b"v1"), "bytes": 2}
            self.assertEqual(atlas.snapshot(root, entry), b"v1")
            book.write_bytes(b"v2")
            with self.assertRaises(ValueError):
                atlas.snapshot(root, entry)
            original = root / "original"
            original.write_bytes(b"v1")
            link = root / "link"
            link.symlink_to(original)
            with self.assertRaises(ValueError):
                atlas.snapshot(root, dict(entry, path=link.name))

    def test_reject_shifted_measures_dates_and_licence(self):
        rows = [[None] * 61 for _ in range(5)]
        rows[0][1] = atlas.LICENCE
        rows[0][2::4] = atlas.GROUPS
        rows[3][2::4] = [2023] * 15
        rows[4][:2] = atlas.AREA_HEADER
        for i in range(2, 59, 4):
            rows[4][i:i+3] = ("Number", "Population (ERP)", "Rate per 100,000 people")
        atlas.check_header(list(map(tuple, rows)))
        for i, j, v in ((0, 1, ""), (0, 6, "Total Medical Practitioners"), (3, 58, 2024),
                        (4, 1, "Residence"), (4, 3, "Number")):
            changed = copy.deepcopy(rows)
            changed[i][j] = v
            with self.subTest(i=i, j=j), self.assertRaises(ValueError):
                atlas.check_header(list(map(tuple, changed)))


if __name__ == "__main__":
    unittest.main()
