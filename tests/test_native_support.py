# SPDX-License-Identifier: Apache-2.0
"""Known-answer native support and aggregation checks; no real observations."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.native_support import build_index, exact_support_key, rollup_counts


def block(mb, sa1, sa2, sa3, persons, category="Residential", support="spatial"):
    return {
        "mb_code_2021": mb, "mb_category": category,
        "sa1_code_2021": sa1, "sa2_code_2021": sa2, "sa3_code_2021": sa3,
        "state_code_2021": "3", "published_area_sqkm": "1" if support == "spatial" else "",
        "persons_2021": str(persons), "dwellings_2021": "1" if support == "spatial" else "",
        "support": support, "count_status": "observed_perturbed",
        "dwelling_status": "observed_perturbed" if support == "spatial" else "not_applicable",
    }


def fixture():
    return [
        block("30000000001", "30000000101", "300000101", "30001", 5),
        block("30000000002", "30000000101", "300000101", "30001", 7),
        block("30000000003", "30000000102", "300000101", "30001", 0),
        block("30000000004", "30000000201", "300000201", "30002", 9),
        block("30000000005", "30000009999", "300009999", "39999", 3,
              "NOUSUALRESIDENCE", "special_purpose"),
    ]


def count(code, value, status="observed"):
    return {
        "area_type": "SA1", "area_code": code, "geography_version": "ASGS2021",
        "reference_period": "2021", "period_type": "calendar_year",
        "date_precision": "year", "population_concept": "usual_resident_persons",
        "source_count": value, "source_count_status": status,
        "source_release_id": "synthetic-edition", "run_id": "synthetic-run",
        "allocation_method": None,
    }


class NativeSupportTests(unittest.TestCase):
    def setUp(self):
        self.index = build_index(fixture())

    def test_native_parent_and_mass_conservation(self):
        self.assertEqual(self.index["parents"]["SA1"]["30000000101"], "30001")
        self.assertEqual(self.index["population"]["SA1"]["30000000101"], 12)
        self.assertEqual(self.index["population"]["SA3"], {"30001": 12, "30002": 9})
        self.assertEqual(self.index["persons_spatial"], 21)
        self.assertEqual(self.index["persons_special"], 3)
        self.assertNotIn("39999", self.index["parents"]["SA3"])
        self.assertEqual(build_index(reversed(fixture())), self.index)

    def test_duplicate_block_rejected(self):
        with self.assertRaises(ValueError):
            build_index(fixture() + [fixture()[0]])

    def test_conflicting_parent_rejected(self):
        rows = fixture()
        rows[1]["sa2_code_2021"] = "300000201"
        with self.assertRaises(ValueError):
            build_index(rows)

    def test_exact_area_and_period_are_both_required(self):
        row = count("30000000101", 12)
        self.assertEqual(exact_support_key(self.index, row),
                         ("SA1", "30000000101", "ASGS2021", "2021", "calendar_year", "year"))
        for field, value in (("geography_version", "ASGS2016"),
                             ("area_type", "LGA"), ("area_code", "unknown"),
                             ("period_type", "unknown"), ("date_precision", "unknown")):
            changed = {**row, field: value}
            self.assertIsNone(exact_support_key(self.index, changed), field)
        self.assertNotEqual(exact_support_key(self.index, {**row, "reference_period": "2022"}),
                            exact_support_key(self.index, row))

    def test_complete_counts_and_observed_zero(self):
        result = rollup_counts(self.index, "SA1", [
            count("30000000101", 12), count("30000000102", 0), count("30000000201", 9),
        ])
        self.assertEqual([r["source_count"] for r in result], [12, 9])
        self.assertEqual([r["source_count_status"] for r in result], ["observed", "observed"])

    def test_missing_and_suppressed_are_not_reconstructed(self):
        result = rollup_counts(self.index, "SA1", [
            count("30000000101", None, "suppressed"), count("30000000102", 0),
        ])
        self.assertEqual([r["source_count"] for r in result], [None, None])
        self.assertEqual([r["source_count_status"] for r in result], ["suppressed", "unknown"])
        self.assertNotIn("known_subtotal", result[0])

    def test_wrong_concept_or_edition_or_period_rejected(self):
        a = count("30000000101", 12)
        b = count("30000000102", 0)
        for field, value in (("population_concept", "abs_erp"),
                             ("reference_period", "2022"),
                             ("source_release_id", "other"),
                             ("geography_version", "ASGS2016"),
                             ("allocation_method", "estimated_area_weights")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                rollup_counts(self.index, "SA1", [a, {**b, field: value}])

    def test_duplicate_unknown_and_contradictory_count_rejected(self):
        a = count("30000000101", 12)
        for rows in ([a, a], [count("30000009999", 3)],
                     [{**a, "source_count_status": "suppressed"}],
                     [{**a, "source_count": 13}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                rollup_counts(self.index, "SA1", rows)


if __name__ == "__main__":
    unittest.main()
