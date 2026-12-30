# SPDX-License-Identifier: Apache-2.0
"""Known-answer checks for the independently versioned publication package."""
from __future__ import annotations

import copy
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/epistemic-publication/src"))
from epistemic_publication import (  # noqa: E402
    classify_vsup_cell,
    inspect_pmtiles_header,
    screen_complementary_suppression,
    screen_publication,
)


def publication_request():
    return {
        "records": [
            {"id": "one", "stratum": ["group", "small"], "value_status": "suppressed",
             "epistemic_class": "suppressed", "values": [None, None],
             "licence": "licence-a", "protected": True},
            {"id": "two", "stratum": ["group", "small"], "value_status": "suppressed",
             "epistemic_class": "suppressed", "values": [None, None],
             "licence": "licence-b", "protected": True},
        ],
        "published_totals": [["group", "small"]],
        "licence_partitions": {"licence-a": "a", "licence-b": "b"},
        "declared_bundle_licence": "separated_by_record",
        "licence_separation_enforced": True,
        "synthetic_demonstration": True,
        "data_origin": "synthetic known-answer fixture",
        "provenance_labels": ["synthetic"],
        "units": ["dimensionless", "dimensionless"],
        "precision": "ieee754-binary64",
        "public_promotion_hold": True,
        "scientific_limitations": ["synthetic fixture; no empirical claim"],
        "governance_receipt": None,
    }


def header_bytes():
    return struct.pack("<7sB11Q6B4iB2i", b"PMTiles", 3,
                       127, 512, 639, 256, 0, 0, 895, 4096, 340, 340, 340,
                       1, 2, 2, 1, 3, 12, 1129000000, -437000000,
                       1537000000, -100000000, 3, 1333000000, -268500000)


class PublicationPackageTests(unittest.TestCase):
    def test_palette_boundaries_and_noncoercion(self):
        self.assertEqual(classify_vsup_cell(x=0.5, y=0.5, uncertainty=0.0,
                                          status="observed")["bin_id"], "high_both")
        self.assertEqual(classify_vsup_cell(x=1.0, y=0.0, uncertainty=0.35,
                                          status="observed")["bin_id"], "mid_elevated")
        self.assertEqual(classify_vsup_cell(x=1.0, y=1.0, uncertainty=0.65,
                                          status="observed")["bin_id"], "low_support")
        for status in ("suppressed", "unknown"):
            result = classify_vsup_cell(x=None, y=None, uncertainty=None, status=status)
            self.assertFalse(result["plotted_numeric"])
            self.assertFalse(result["publication_authorised"])
            with self.assertRaises(ValueError):
                classify_vsup_cell(x=0.0, y=None, uncertainty=None, status=status)
        for bad in (True, float("nan"), float("inf"), -0.1, 1.1):
            with self.assertRaises(ValueError):
                classify_vsup_cell(x=bad, y=0.0, uncertainty=0.0, status="observed")

    def test_suppression_never_combines_different_strata(self):
        rows = [{"id": level, "stratum": ["group", level], "value_status": "suppressed"}
                for level in ("small", "large")]
        screen = screen_complementary_suppression(rows, [["group", "small"], ["group", "large"]])
        self.assertEqual(screen["reconstructable_strata"], [["group", "large"], ["group", "small"]])
        self.assertFalse(screen["structural_pass"])
        rows.append({**rows[0], "id": "third"})
        screen = screen_complementary_suppression(rows, [["group", "small"], ["group", "large"]])
        self.assertEqual(screen["reconstructable_strata"], [["group", "large"]])

    def test_four_gates_preserve_hold_without_granting_authority(self):
        request = publication_request()
        result = screen_publication(request)
        self.assertEqual([gate["passed"] for gate in result["gates"]], [True, True, True, False])
        request["governance_receipt"] = {"receipt_id": "fixture", "signed_by": "synthetic panel"}
        result = screen_publication(request)
        self.assertTrue(result["structural_pass"])
        self.assertTrue(result["public_promotion_hold"])
        self.assertFalse(result["publication_authorised"])
        self.assertFalse(result["governance_approval"])
        self.assertEqual(result["scientific_limitations"], request["scientific_limitations"])
        self.assertEqual(result["units"], request["units"])
        self.assertEqual(result["precision"], request["precision"])
        for name, value in (("epistemic_class", "causal_estimate"), ("values", [0.0, 0.0]),
                            ("value_status", []), ("protected", "false")):
            altered = copy.deepcopy(request)
            altered["records"][0][name] = value
            with self.assertRaises(ValueError):
                screen_publication(altered)

    def test_pmtiles_exact_bounds_root_limit_and_archive_size(self):
        data = header_bytes()
        result = inspect_pmtiles_header(data, envelope=[110, -46, 160, -8], archive_size=4991)
        self.assertTrue(result["structural_pass"])
        self.assertTrue(result["archive_length_checked"])
        self.assertFalse(result["content_validated"])
        self.assertFalse(result["publication_authorised"])
        with self.assertRaises(ValueError):
            inspect_pmtiles_header(data, archive_size=4990)
        for position, value in ((16, 16384 - 127 + 1), (32, 0), (64, 0), (24, 128)):
            broken = bytearray(data)
            struct.pack_into("<Q", broken, position, value)
            with self.assertRaises(ValueError):
                inspect_pmtiles_header(broken)
        outside = bytearray(data)
        struct.pack_into("<i", outside, 102, 1099999999)
        with self.assertRaises(ValueError):
            inspect_pmtiles_header(outside, envelope=[110, -46, 160, -8])


if __name__ == "__main__":
    unittest.main()
