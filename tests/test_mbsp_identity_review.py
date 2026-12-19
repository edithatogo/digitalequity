# SPDX-License-Identifier: Apache-2.0
"""Adverse cases for the 2019 programme identity supplement."""

import copy
import json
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
    def test_nonzero_area_self_crossing_fails(self):
        ring = [[0, 0], [5, 5], [0, 5], [4, 0], [0, 0]]
        for points in (ring, ring[::-1]):
            with self.subTest(points=points), self.assertRaisesRegex(ValueError, "crossing polygon edges"):
                review.inside((1.5, 4.7), points)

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
        self.assertIsNone(summary[0]["funded_asset_operating_before"])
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
            review.classify([case], {"Goldsborough": "MBSP-QLD-034"})[0]["disposition"],
            "spatial_candidate_only",
        )
        with self.assertRaises(ValueError):
            review.classify([case, case], {"Goldsborough": "X"})
        with self.assertRaises(ValueError):
            review.classify([case], {})

    def test_reject_wrong_round_operator_or_candidate(self):
        case = {
            "identity": "no_same_round_location",
            "round_name": "Round 2",
            "carrier": "Telstra",
            "location": "Cooktown",
            "status": "operational",
            "regional_site": None,
            "operating_before": "2019-07-01",
        }
        checked = {"Cooktown": "MBSP2-QLD-036"}
        for key, bad in (("round_name", "Round 1"), ("carrier", "Optus"), ("identity", "carrier_conflict")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.classify([{**case, key: bad}], checked)
        with self.assertRaises(ValueError):
            review.classify([case], {"Cooktown": "MBSP-QLD-034"})
        row = review.classify([case], checked)[0]
        self.assertEqual(row["source_observation_before"], "2019-07-01")
        self.assertIsNone(row["funded_asset_operating_before"])

    def test_round_count_disallows_boolean_id(self):
        with self.assertRaises(ValueError):
            review.complete({"features": [feature(True)]}, {"objectIds": [1]}, {"count": 1})
        with self.assertRaises(ValueError):
            review.complete(
                {"features": [feature(1)]}, {"objectIds": [1], "exceededTransferLimit": True}, {"count": 1}
            )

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


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    root = Path(sys.argv[2])

    class NativeTests(unittest.TestCase):
        def test_review_scope(self):
            summary, rows = review.replay(root)
            self.assertEqual(len(rows), 13)
            self.assertEqual(sum(r["source_observation_before"] == "2019-07-01" for r in rows), 10)
            self.assertTrue(
                all(
                    r["funded_asset_operating_before"] is None and r["eligible_control"] is False
                    for r in rows
                )
            )
            self.assertEqual(sum(bool(r["current_candidate"]) for r in rows), 3)
            self.assertEqual(summary["reported_operation_conflicts"], 1)
            self.assertEqual(
                [
                    summary[k]
                    for k in (
                        "prior_regional_matches",
                        "prior_upper_bounds",
                        "new_admitted_sites",
                        "first_service_intervals",
                        "controls",
                    )
                ],
                [17, 12, 0, 0, 0],
            )
            self.assertIsNone(summary["effect"])

        def test_changed_award_and_alternative_are_rejected(self):
            files = review.load_sources(root / "public-identity")
            rows = "\n".join(review.pages(files["round4.pdf"], 1, 6).values())
            senate = review.pages(files["senate.pdf"], 314, 321)
            faq = files["faq.html"].decode()
            self.assertEqual(review.review_awards(rows, senate, faq), 26)
            for bad in (
                rows.replace("Eliot Falls", "Wrong Falls"),
                rows.replace("Musgrave River Rh", "Other Rh"),
            ):
                with self.assertRaises(ValueError):
                    review.review_awards(bad, senate, faq)
            changed = senate[321].replace("Yarraden 5 Telstra", "Yarraden 4 Optus")
            with self.assertRaises(ValueError):
                review.review_awards(rows, {**senate, 321: changed}, faq)
            with self.assertRaises(ValueError):
                review.review_awards(rows, senate, faq.replace("<p>Eliot Falls, QLD</p>", ""))
            with self.assertRaises(ValueError):
                review.review_awards(
                    rows,
                    senate,
                    faq.replace("<li>Musgrave River", "<li>Eliot Falls, QLD</li><li>Musgrave River"),
                )

        def test_changed_boundaries_and_licence_are_rejected(self):
            files = review.load_sources(root / "public-identity")
            inventory = json.loads(
                review.history.checked_read(root / "fnq/features_before.json", review.prior.FEATURES["fnq"])
            )
            for key, item in (
                ("qld-locality-terms.json", "result"),
                ("qld-names-terms.json", "result"),
                ("localities.json", "spatialReference"),
            ):
                change = json.loads(files[key])
                change[item]["license_id" if item == "result" else "wkid"] = "changed"
                with self.assertRaises(ValueError):
                    review.geographic_check({**files, key: json.dumps(change).encode()}, inventory)
            candidate = next(
                f for f in inventory["features"] if f["attributes"]["MBSP_ID"] == "MBSP2-QLD-036"
            )
            candidate["geometry"] = {"x": 148, "y": -25}
            with self.assertRaises(ValueError):
                review.geographic_check(files, inventory)

    unittest.main(argv=[sys.argv[0], "NativeTests"])
elif __name__ == "__main__":
    unittest.main()
