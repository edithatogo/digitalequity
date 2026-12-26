# SPDX-License-Identifier: Apache-2.0
"""Inert fixtures only. No public CSV, individual, place or network."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import study01_support as study
from study01_health import paired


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


HEALTH = ("total_pph", "gp_attendances", "specialist_attendances", "allied_health_attendances")


def observation(geo, outcome, value="2", *, national=False):
    pph = outcome == "total_pph"
    code, name = ("001NAT", "National") if national else (geo["geography_code"], geo["geography_name"])
    kind = "National" if national else "SA3"
    return dict(geography_type=kind, geography_code=code, geography_name=name,
                geography_key=f"{kind}:{code}", geography_vintage="publisher_defined" if national else "ASGS2021",
                outcome=outcome, dataset="pph" if pph else "medicare", subgroup="All persons",
                year="2023-24" if pph else "2024-25",
                measure="standardised_rate_per_100000" if pph else "crude_rate_per_100",
                source_table="Table4" if pph else "Table 3",
                source_geographic_unit="NAT" if national and pph else kind, source_record_sha256="e"*64,
                source_value=value or "", value=value,
                status=("observed" if pph else "estimated") if value else "suppressed",
                source_flag="" if value else "n.p.",
                source_flag_explanation="" if value else ("Not published" if pph else "Not provided"))


class PairedStudy(unittest.TestCase):
    def setUp(self):
        self.areas = [area(f"{i:05}", f"X{i}", 1 if i % 2 else 0, 5 if i % 2 else 0)
                      for i in range(1, 5)]
        self.codes = [a["geography_code"] for a in self.areas]
        self.cells = [observation(a, outcome, value) for outcome in HEALTH
                      for a, value in zip(self.areas, ["0", "3", None, None], strict=True)]
        self.refs = [observation(None, outcome, national=True) for outcome in HEALTH]

    def test_four_cells_and_unweighted_contrasts(self):
        result = paired(self.codes, self.areas, self.cells + self.refs)
        self.assertEqual(result["all"]["cells"], {k: 4 for k in ("H+S+", "H+S-", "H-S+", "H-S-")})
        for name in HEALTH:
            item = result["outcomes"][name]
            self.assertEqual(item["coverage"], {
                "cells": {k: 1 for k in ("H+S+", "H+S-", "H-S+", "H-S-")},
                "frame": 4, "scored": 2, "health_missing": 2, "irsd_missing": 2,
                "either_missing": 3, "health_reasons": {"suppressed": 2},
                "irsd_reasons": {"no_scored_population": 2}, "joint": "1/4", "among_scored": "1/2"})
            self.assertEqual(item["value"]["five_number"], ["0", "3/4", "3/2", "9/4", "3"])
            self.assertEqual(item["difference"]["five_number"], ["-2", "-5/4", "-1/2", "1/4", "1"])
            self.assertEqual(item["ratio"]["five_number"], ["0", "3/8", "3/4", "9/8", "3/2"])
            self.assertEqual(item["ratio"]["missing"], 2)
        self.assertEqual(result, paired(self.codes[::-1], self.areas[::-1], self.refs + self.cells[::-1]))

    def test_benchmark_absent_withheld_zero_and_precision(self):
        self.refs[0] = observation(None, HEALTH[0], "0", national=True)
        self.refs[1] = observation(None, HEALTH[1], None, national=True)
        self.cells[8] = observation(self.areas[0], HEALTH[2], "1.0000000000000000001")
        items = paired(self.codes, self.areas, self.cells + self.refs[:-1])["outcomes"]
        for name, why in zip(HEALTH, ("zero", "suppressed", None, "absent"), strict=True):
            self.assertEqual(items[name]["reference_issue"], why)
            if why:
                self.assertIsNone(items[name]["ratio"]["five_number"])
        self.assertEqual(items[HEALTH[0]]["difference"], items[HEALTH[0]]["value"])
        self.assertIsNone(items[HEALTH[1]]["difference"]["iqr"])
        self.assertEqual(items[HEALTH[2]]["ratio"]["five_number"][0],
                         "10000000000000000001/20000000000000000000")

    def test_no_scored_areas_nil_or_rounded_preserved(self):
        cells = [observation(self.areas[1], name, None) for name in HEALTH]
        cells[0].update(source_flag="–", source_flag_explanation="Nil or rounded to zero",
                        status="nil_or_rounded_to_zero")
        cells[1].update(source_flag="n.a.", source_flag_explanation="Not applicable - service not available",
                        status="not_applicable")
        result = paired(self.codes[1:2], self.areas[1:2], cells)
        self.assertEqual(result["all"]["health_reasons"],
                         {"suppressed": 2, "not_applicable": 1, "nil_or_rounded_to_zero": 1})
        self.assertEqual(result["all"]["joint"], "0")
        self.assertIsNone(result["all"]["among_scored"])
        self.assertIsNone(result["outcomes"][HEALTH[0]]["value"]["iqr"])

    def test_fixed_frame_and_source_contract_fail_closed(self):
        bad = self.cells[0]
        for key, value in (("geography_type", "SEIFA"), ("geography_vintage", "2016"),
                           ("geography_name", "Y"), ("geography_code", "99999"),
                           ("geography_key", "SA3:00004"), ("year", "2024-25"),
                           ("measure", "population"), ("source_table", "Table 3"),
                           ("subgroup", "Males"), ("dataset", "medicare"), ("outcome", "unknown"),
                           ("source_flag", "n.p."), ("status", "estimated"), ("value", True),
                           ("source_value", "2"), ("source_record_sha256", "")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                paired(self.codes, self.areas, [{**bad, key: value}] + self.cells[1:])
        for value in ("NaN", "-1", "Inf", 0, "1/2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                paired(self.codes, self.areas, [dict(bad, value=value, source_value=value)] + self.cells[1:])
        for cells in (self.cells[1:], self.cells + [bad], self.cells + self.refs*2,
                      self.cells + [dict(self.refs[2], year="2023-24")],
                      self.cells + [self.refs[1], dict(self.refs[2], geography_code="X", geography_key="National:X")],
                      self.cells + [dict(self.refs[2], source_record_sha256=None)],
                      self.cells + [dict(self.refs[1], source_geographic_unit="SA3")],
                      self.cells + [dict(self.refs[2], geography_key="SA3:00001")]):
            with self.assertRaises(ValueError):
                paired(self.codes, self.areas, cells)
        for areas in (self.areas[1:], self.areas*2, [dict(self.areas[0], included_population="8")]+self.areas[1:]):
            with self.assertRaises(ValueError):
                paired(self.codes, areas, self.cells)
        with self.assertRaises(ValueError):
            paired(self.codes*2, self.areas, self.cells)

    def test_nested_frame_sizes_and_reviewed_truncation(self):
        for n in (6, 340):
            areas = [area(f"{i:05}", f"A{i}", 1) for i in range(1, n)]
            areas.append(area("11702", "Marrickville - Sydenham - Peters", 1))
            cells = [observation(a, k) for a in areas for k in HEALTH]
            for row in cells[-4:]:
                row["geography_name"] += "ham"
            result = paired([a["geography_code"] for a in areas], areas, cells + self.refs)
            self.assertEqual(result["all"]["cells"]["H+S+"], n*4)
            self.assertEqual(result["all"]["frame"], n*4)
            self.assertEqual(result["all"]["joint"], "1")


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
