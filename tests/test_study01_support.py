# SPDX-License-Identifier: Apache-2.0
"""Inert fixtures only. No public CSV, individual, place or network."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import study01_support as study


def area(code, name, count, total=5):
    return dict(geography_type="SA3", geography_code=code, geography_name=name,
                geography_vintage="ASGS2021", population_reference_year="2021",
                population_in_sa1_irsd_below_900=str(count),
                included_population=str(total), excluded_population="2",
                total_population_in_source=str(total+2),
                included_population_fraction=str(total/(total+2)),
                share_below_900_in_included_population=str(count/total) if total else "",
                status="observed" if total else "no_scored_population")


def panel(identifier="QLD8", name="A", withheld=False):
    return [dict(state=identifier[:2] if identifier.startswith("NT") else "QLD",
                 wave="2024", provider_map_id=identifier, provider_lga_name=name, metric=metric,
                 value_status="source_state_conflict" if withheld else "modelled_estimate",
                 score="" if withheld else "70", gap_from_national="" if withheld else "1")
            for metric in ("diindex", "subinx_acc", "subinx_affd", "subinx_abil")]


class StudySupport(unittest.TestCase):
    def setUp(self):
        self.areas = [area("00001", "A", 1), area("00002", "A ", 3),
                      area("00003", "a", 0, 0), area("00004", "B", 0)]
        self.codes = [r["geography_code"] for r in self.areas]
        self.digital = panel() + panel("NT2") + panel("NT14", "Unreported", True)

    def test_exact_type_seven_and_empty_or_singleton_samples(self):
        self.assertEqual(study.summary([]), dict(eligible=0, missing=0, five_number=None, iqr=None))
        self.assertEqual(study.summary([None, F(1, 3)]),
                         dict(eligible=1, missing=1, five_number=["1/3"]*5, iqr="0"))
        self.assertEqual(study.summary([F(8), F(2), None, F(1), F(3)]),
                         dict(eligible=4, missing=1, five_number=["1", "7/4", "5/2", "17/4", "8"],
                              iqr="5/2"))

    def test_m3_once_per_area_m4_exact_names_ignore_state_count_distinct_native_areas(self):
        result = study.describe(self.areas, self.digital, self.codes, "national")
        self.assertEqual(result["m3"], dict(eligible=3, missing=1,
                         five_number=["0", "1/10", "1/5", "2/5", "3/5"], iqr="3/10"))
        self.assertEqual(result["m4"], dict(sa3s=4, providers=3, withheld=4, collisions=1,
                                            compatible_digital_health_pairs=0))
        self.assertEqual(result, study.describe(self.areas[::-1], self.digital[::-1], self.codes, "national"))
        another = [*self.areas, area("00005", "A", 1)]
        self.assertEqual(study.describe(another, self.digital, self.codes+["00005"],
                                        "national")["m4"]["collisions"], 2)
        public = study.verification_fields(result)
        self.assertNotIn("five_number", json.dumps(public))
        self.assertNotIn("Unreported", json.dumps(public))
        self.assertEqual(public["eligible"], 3)

    def test_national_sized_fixture_matches_exact_order_statistics(self):
        # Explicit type-7 positions for 338 valid values among 340 areas.
        values = [F(i, 337) for i in range(338)] + [None, None]
        result = study.summary(values[::2] + values[1::2])
        self.assertEqual(result, dict(eligible=338, missing=2, iqr="1/2",
                                      five_number=["0", "1/4", "1/2", "3/4", "1"]))
        self.assertEqual(result, study.summary(values[::-1]))

    def test_mutated_frames_denominators_conflicts_and_incomplete_metrics_fail(self):
        for areas, digital in (
            (self.areas[:-1], self.digital), (self.areas*2, self.digital),
            ([dict(self.areas[0], geography_vintage="ASGS2016"), *self.areas[1:]], self.digital),
            ([dict(self.areas[0], share_below_900_in_included_population=".9"),
              *self.areas[1:]], self.digital),
            (self.areas, self.digital[:-1]), (self.areas, self.digital*2),
            (self.areas, panel("NT14")), (self.areas, panel("NT12", withheld=True)),
            (self.areas, panel("NT14", withheld=True)+panel("NT2", withheld=True)),
        ):
            with self.assertRaises(ValueError):
                study.describe(areas, digital, self.codes, "national")

    def test_zero_denominator_and_no_fnq_conflict(self):
        result = study.describe([self.areas[2]], panel(), [self.codes[2]], "fnq")
        self.assertIsNone(result["m3"]["five_number"])
        self.assertEqual(result["m3"]["missing"], 1)
        with self.assertRaises(ValueError):
            study.describe(self.areas, self.digital, self.codes, "fnq")

    def test_reviewed_inputs_and_manual_only_boundary(self):
        sources = study.protocol()
        receipt = json.loads(study.DECISION.read_bytes())
        self.assertEqual(receipt["decision"], "accepted_protocol_only")
        self.assertEqual(len(set(r["run_id"] for r in receipt["panels"])), 3)
        self.assertTrue(all(r["decision"] == "pass_within_scope" for r in receipt["panels"]))
        self.assertFalse(receipt["publication_authorised"] or receipt["full_analysis_accepted"])
        self.assertEqual(len(receipt["required_check_runs"]), 11)
        self.assertTrue(all(r["app"] == 15368 and r["conclusion"] == "success"
                            for r in receipt["required_check_runs"]))
        releases = study.audit.admitted("sources/track07-public-releases.json",
                                       study.audit.RELEASE, {})["releases"]
        for kind, source in (("abs", "ABS_SEIFA_SA3_2021"), ("adii", "ADII_DASHBOARD")):
            self.assertEqual(releases[kind]["revision"], sources[source]["hf_derivative_revision"])
            inventory = study.audit.inventory(kind, releases[kind])
            for scope, digest in sources[source]["derived_table_sha256"].items():
                name = f"seifa/{scope}/seifa_profiles.csv" if kind == "abs" else f"{scope}/adii_lga.csv"
                self.assertEqual(inventory[name]["sha256"], digest)
        for env in ({}, {"GITHUB_ACTIONS": "true"}, {"GITHUB_EVENT_NAME": "pull_request"}):
            with self.assertRaises(ValueError):
                study.check_execution(env)


if __name__ == "__main__":
    unittest.main()
