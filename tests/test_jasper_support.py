# SPDX-License-Identifier: Apache-2.0
"""Fictional Mesh Blocks and eligibility-only regional support controls."""

import hashlib
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_mesh as mesh
import jasper_support as support

HEADER = (
    "mb_code_2021,mb_category,sa1_code_2021,sa2_code_2021,sa3_code_2021,state_code_2021,"
    "published_area_sqkm,persons_2021,dwellings_2021,support,count_status,dwelling_status\n"
)
ROW = "31000000001,Residential,30601100001,306011000,30601,3,0.11,24,10,spatial,observed_perturbed,observed_perturbed\n"
TOTAL = "sa3_code_2021,mesh_block_count,persons_2021,dwellings_2021\n30601,1,24,10\n"
BBOX = (145.65, -17.05, 145.85, -16.8)


def block():
    return mesh.crosswalk((HEADER + ROW).encode(), ["30601"])[0]


class SourceTests(unittest.TestCase):
    def test_no_partial_results_when_sources_are_missing(self):
        with (
            tempfile.TemporaryDirectory() as t,
            self.assertRaisesRegex(ValueError, "source file unavailable"),
        ):
            support.replay(Path(t), Path(t))

    def test_native_identifiers_and_counts(self):
        b = block()
        self.assertEqual((b.code, b.sa3, b.persons, b.dwellings), ("31000000001", "30601", 24, 10))
        for before, after in (
            ("24,10", ",10"),
            ("24,10", "24.0,10"),
            ("24,10", "-1,10"),
            (",3,0.11", ",2,0.11"),
            ("Residential", "Unknown"),
            ("observed_perturbed", "unknown"),
            (",spatial,", ",special,"),
            ("0.11", "NaN"),
            ("30601,3", "31001,3"),
            ("31000000001", "3100000000"),
            ("30601100001", "X0601100001"),
        ):
            with self.subTest(after=after), self.assertRaises(ValueError):
                mesh.crosswalk((HEADER + ROW.replace(before, after)).encode(), ["30601"])
        for data in ("", HEADER, HEADER + ROW + ROW, HEADER + ROW + "   ,"):
            with self.assertRaises(ValueError):
                mesh.crosswalk(data.encode(), ["30601"])

    def test_totals_and_release_boundaries(self):
        mesh.check_totals([block()], TOTAL.encode())
        for changed in (
            TOTAL.replace(",24,", ",25,"),
            TOTAL.replace(",1,", ",2,"),
            TOTAL.replace("30601", "30602"),
            TOTAL.replace(",10", ",11"),
            TOTAL + TOTAL.splitlines()[-1],
        ):
            with self.assertRaises(ValueError):
                mesh.check_totals([block()], changed.encode())
        raw = b"raw"
        entry = {"bytes": 3, "sha256": hashlib.sha256(raw).hexdigest()}
        mesh.check_bytes(raw, entry)
        for altered in (b"raW", b"raw!"):
            with self.assertRaises(ValueError):
                mesh.check_bytes(altered, entry)

    def test_record_to_polygon_identity(self):
        b = block()
        record = (b.code, b.kind, b.sa1, b.sa2, "Example", b.sa3, "3", 0.11)
        mesh.check_record(record, b)
        for i in (0, 1, 2, 3, 5, 6, 7):
            with self.subTest(field=i), self.assertRaises(ValueError):
                mesh.check_record((*record[:i], "0", *record[i + 1 :]), b)
        island = replace(b, sa2="315011402", sa3="31501")
        with self.assertRaises(ValueError):
            mesh.check_record((b.code, b.kind, b.sa1, island.sa2, "Other", island.sa3, "3", 0.11), island)

    def test_quarantine_invalid_ring_no_untrusted_bounds(self):
        shape = SimpleNamespace(
            shapeType=5,
            bbox=[145, -17, 146, -16],
            parts=[0],
            points=[(145, -17), (146, -16), (145, -16), (145.8, -17), (145, -17)],
        )
        self.assertFalse(mesh.feature(shape).valid)
        shape.bbox[0] = 141
        with self.assertRaises(ValueError):
            mesh.feature(shape)

    def test_guarded_extent_outside_possible_and_internal(self):
        self.assertEqual(mesh.extent((145.5, -17, 145.6, -16.9), BBOX), "outside")
        self.assertEqual(mesh.extent((145.5, -17, 145.6499, -16.9), BBOX), "possible_clip")
        self.assertEqual(mesh.extent((145.6, -17, 145.75, -16.9), BBOX), "possible_clip")
        self.assertEqual(mesh.extent((145.7, -17, 145.75, -16.9), BBOX), "internal")
        self.assertEqual(mesh.extent((145.7, -17, 145.85, -16.9), BBOX), "possible_clip")


class SupportTests(unittest.TestCase):
    def test_only_pair_eligibility_survives(self):
        pairs = bytes([0, 1, 9, 10, 2, 18, 80])
        source = {
            "centres": 7,
            "both_eligible": 4,
            "ordered_state_pairs_sha256": hashlib.sha256(pairs).hexdigest(),
        }
        self.assertEqual(support.eligibility(pairs, source), b"\1\1\1\1\0\0\0")
        for changed in (pairs[::-1], pairs + b"\0", pairs[:-1]):
            with self.assertRaises(ValueError):
                support.eligibility(changed, source)
        for changed in ({"centres": 6}, {"both_eligible": 5}):
            with self.assertRaises(ValueError):
                support.eligibility(pairs, source | changed)

    def test_whole_block_population_never_apportioned(self):
        blocks = [replace(block(), code=str(i), persons=n) for i, n in enumerate((55, 55, 2, 0, 7, 9))]
        blocks[3] = replace(blocks[3], kind="Water")
        boxes = ["internal", "possible_clip", "outside", "possible_clip", "internal", "invalid"]
        result = support.strata(blocks, boxes, [2, 2, 0, 0, 3, 0], [1, 0, 0, 0, 3, 0])
        self.assertEqual(result["some_paired"], {"blocks": 1, "persons_in_blocks": 55})
        self.assertEqual(result["none_paired"]["persons_in_blocks"], 55)
        self.assertEqual(result["all_assigned_paired"]["persons_in_blocks"], 7)
        self.assertEqual(result["outside"]["persons_in_blocks"], 2)
        self.assertEqual(result["no_stable_centre"], {"blocks": 1, "persons_in_blocks": 0})
        self.assertEqual(result["invalid"]["persons_in_blocks"], 9)
        self.assertFalse(any("exposed" in key for key in result))

    def test_withhold_unreconciled_or_impossible_support(self):
        for status, n, m in (
            ("outside", 1, 0),
            ("invalid", 2, 0),
            ("unreviewed", 1, 0),
            ("internal", 0, 1),
            ("internal", 2, -1),
            ("internal", 1, True),
        ):
            with self.assertRaises(ValueError):
                support.strata([block()], [status], [n], [m])
        with self.assertRaises(ValueError):
            support.strata([block()], ["internal"], [], [])

    def test_leave_unknowns_in_denominator(self):
        b = block()
        rows = [
            b,
            replace(b, kind="Water", persons=0),
            replace(b, kind="Water", persons=5),
            replace(b, persons=0),
        ]
        summary = support.denominators(rows)
        self.assertEqual(summary["all"], {"blocks": 4, "persons_in_blocks": 29})
        self.assertEqual(summary["water"], {"blocks": 2, "persons_in_blocks": 5})
        self.assertEqual(summary["water_and_zero"]["blocks"], 1)
        self.assertEqual(summary["zero"]["blocks"], 2)
        self.assertEqual(summary["torres_strait_islands"]["blocks"], 0)


if __name__ == "__main__":
    unittest.main()
