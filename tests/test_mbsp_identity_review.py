# SPDX-License-Identifier: Apache-2.0
"""Adverse cases for the 2019 programme identity supplement."""

import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import mbsp_identity_review as review


def feature(number, **values):
    return {"attributes": {"objectid": number, **values}}


def site(name="Village", group="Round 2", provider="Telstra"):
    return {
        "MBSP_ID": "X",
        "Location": name,
        "Grantee": provider,
        "State": "QLD",
        "Round": group,
        "Base_Station_Type": "Macro cell",
        "LGA": "Cook",
    }


class GeographyTests(unittest.TestCase):
    def test_concavity_orientation_and_near_boundary(self):
        ring = [[0, 0], [5, 0], [5, 5], [2, 2], [0, 5], [0, 0]]
        for points in (ring, ring[::-1]):
            self.assertTrue(review.inside((1, 1), points))
            self.assertFalse(review.inside((2, 4), points))
            for test in ((0, 1), (2, 2), (3, 3), (1, 1e-10)):
                with self.assertRaises(ValueError):
                    review.inside(test, points)

    def test_open_or_invalid_boundaries_fail(self):
        ring = [[0, 0], [1, 0], [1, 1], [0, 0]]
        for candidate in (ring[:-1], ring[:1], [ring[0], ring[1], [float("nan"), 1], ring[0]]):
            with self.assertRaises(ValueError):
                review.inside((0.3, 0.15), candidate)

    def test_id_count_transfer_and_reassignment(self):
        base = [{"features": [feature(1), feature(2)]}, {"objectIds": [1, 2]}, {"count": 2}]
        self.assertEqual(review.complete(*base), base[0]["features"])
        for value in ({"objectIds": [1, 1]}, {"objectIds": [1, 3]}, {"objectIds": [1]}):
            with self.assertRaises(ValueError):
                review.complete(base[0], value, base[2])
        for value in (dict(base[0], exceededTransferLimit=True), {"features": [feature(1)] * 2}):
            with self.assertRaises(ValueError):
                review.complete(value, *base[1:])
        with self.assertRaises(ValueError):
            review.complete(*base[:2], {"count": 3})

    def test_names_require_locality_vintage_and_lga(self):
        name = feature(
            1,
            place_name="Town",
            type="LOCB",
            status="Y",
            currency="Y",
            lga_name="Test Shire",
            gazetted_date=1234567890000,
        )
        polygon = feature(2, locality="Town", lga="Test Shire")
        review.require_name([name], polygon)
        for key, value in (
            ("type", "PRSH"),
            ("place_name", "Township"),
            ("currency", "N"),
            ("lga_name", "Test"),
            ("gazetted_date", 1577836800000),
            ("gazetted_date", None),
        ):
            bad = copy.deepcopy(name)
            bad["attributes"][key] = value
            with self.assertRaises(ValueError):
                review.require_name([bad], polygon)
        with self.assertRaises(ValueError):
            review.require_name([name, name], polygon)


class AssignmentTests(unittest.TestCase):
    def test_unique_round_carrier_location_requires_regional_scope(self):
        self.assertEqual(review.match([site()], "Village", 2, "Telstra", "Cook"), "X")
        for candidate in (
            [],
            [site(), site()],
            [site("Village East")],
            [site(group="Round 1")],
            [site(provider="Optus")],
            [dict(site(), State="NSW")],
            [dict(site(), LGA="Etheridge")],
        ):
            with self.assertRaises(ValueError):
                review.match(candidate, "Village", 2, "Telstra", "Cook")
        with self.assertRaises(ValueError):
            review.match([dict(site(), LGA="Etheridge")], "Village", 2, "Telstra", "Etheridge")

    def test_no_reassignment_to_replacement_or_control(self):
        claim = {
            "identity": "no_same_round_location",
            "round_name": "Round 4",
            "carrier": "Telstra",
            "location": "Eliot Falls",
            "status": "operational",
            "regional_site": None,
        }
        summary = review.classify([claim], {})
        self.assertEqual(summary[0]["disposition"], "historical_award_not_built")
        self.assertIsNone(summary[0]["current_candidate"])
        self.assertIsNone(summary[0]["operating_before"])
        self.assertIs(summary[0]["eligible_control"], False)
        self.assertTrue(summary[0]["reported_operation_conflicts_with_award_history"])
        for key, value in (
            ("location", "Eliot Fall"),
            ("round_name", "Round 5"),
            ("carrier", "Optus"),
            ("regional_site", "X"),
            ("status", "not tested"),
        ):
            with self.assertRaises(ValueError):
                review.classify([{**claim, key: value}], {})

    def test_unknown_identity_or_duplicate_fails(self):
        case = {
            "identity": "no_same_round_location",
            "round_name": "Round 1",
            "carrier": "Telstra",
            "location": "Goldsborough",
            "status": "operational",
            "regional_site": None,
        }
        self.assertEqual(
            review.classify([case], {"Goldsborough": "X"})[0]["disposition"], "spatial_candidate_only"
        )
        with self.assertRaises(ValueError):
            review.classify([case, case], {"Goldsborough": "X"})
        with self.assertRaises(ValueError):
            review.classify([case], {})

    def test_unique_and_intact_passage(self):
        marker = [(44, "Village Green", 2)]
        good = "Village Green\nNamed Road"
        expected = review.history.digest(good.encode())
        review.check_fragments({44: good}, marker, expected)
        for text in ("Town", "Village Green", good + "\n" + good, good.replace("Named", "Other")):
            with self.assertRaises(ValueError):
                review.check_fragments({44: text}, marker, expected)

    def test_edited_release_fails_before_pdf_decode(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(review.subprocess, "run") as runner:
            path = Path(directory) / "round4.pdf"
            path.write_bytes(b"substitute")
            with self.assertRaises(ValueError):
                review.load_sources(Path(directory))
            runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
