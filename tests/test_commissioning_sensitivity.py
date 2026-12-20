# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for disagreement over the source of a reported signal."""

import copy
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import commissioning_sensitivity as check


def observation(key, group, status="operational", relation="before"):
    return dict(identity="regional", regional_site=key, location=key, carrier="Synthetic",
                round_name=group, status=status, completion_relation=relation,
                operating_before="2019-07-01" if status == "operational" else None)


def case():
    rows = [
        observation("alpha", "Round 1"),
        observation("beta", "Round 2", relation="after"),
        observation("gamma", "Round 2", relation="after"),
        observation("delta", "Round 3", relation="after"),
        observation("epsilon", "Round 2", "not operational"),
        observation("zeta", "Round 1", "not tested"),
    ]
    return rows, {"Round 1": "2015-06", "Round 2": "2016-07-02", "Round 3": "2018-01"}, {
        "both_years": ["2015-16", "2016-17"], "last_only": ["2016-17"]}


class AttributionTests(unittest.TestCase):
    def test_all_subsets_without_probability_weights(self):
        result = check.sensitivity(*case())
        self.assertEqual(result["combinations"], 8)
        self.assertEqual(result["operational"], 4)
        self.assertEqual(result["positive_before_completion"], 3)
        self.assertEqual(result["negative_after_completion"], 1)
        self.assertEqual(result["always_retained_by_round"], {"Round 1": 1})
        self.assertEqual(result["contested_by_round"], {"Round 2": 2, "Round 3": 1})
        for row in result["calendars"].values():
            self.assertEqual(sum(item["combinations"] for item in row), 8)
            self.assertTrue(all("probability" not in item for item in row))
            self.assertEqual(sorted(item["combinations"] for item in row), [1, 1, 1, 1, 2, 2])

    def test_exclude_until_after_july_and_count_partial_separately(self):
        results = check.sensitivity(*case())["calendars"]
        all_sites, = [r for r in results["both_years"] if r["sites"] == 4]
        self.assertEqual((all_sites["tested_site_years"], all_sites["excluded_site_years"],
                          all_sites["compatible_site_years"], all_sites["partial_only"]), (8, 4, 4, 2))
        self.assertEqual(all_sites["excluded_in_every_year"], 1)
        none_disputed, = [r for r in results["last_only"] if r["sites"] == 1]
        self.assertEqual((none_disputed["tested_site_years"], none_disputed["compatible_site_years"],
                          none_disputed["partial_only"]), (1, 1, 0))

    def test_unmatched_negative_and_untested_remain_outside_combinations(self):
        rows, first, years = case()
        before = check.sensitivity(rows, first, years)
        extra = observation("elsewhere", "Round 9")
        extra.update(identity="outside_region", regional_site=None)
        rows.append(extra)
        rows.append(observation("no signal", "Round 2", "not operational", "after"))
        self.assertEqual(check.sensitivity(rows, first, years), before)
        self.assertIsNone(before["first_service_interval"])
        self.assertIsNone(before["causal_effect"])
        self.assertEqual(before["new_controls"], 0)

    def test_the_earlier_observation_stays_in_the_record(self):
        rows, first, years = case()
        snapshot = copy.deepcopy(rows)
        result = check.sensitivity(rows[::-1], first, years)
        self.assertEqual(rows, snapshot)
        self.assertEqual(result, check.sensitivity(rows, first, years))

    def test_no_conflict_case_is_one_configuration(self):
        rows, first, years = case()
        output = check.sensitivity(rows[:1], first, years)
        self.assertEqual(output["combinations"], 1)
        self.assertEqual(output["calendars"]["both_years"][0]["compatible_site_years"], 2)

    def test_reject_bad_identity_or_ambiguous_observation_window(self):
        for index, field, value in [
            (0, "regional_site", "beta"), (2, "location", "beta"), (3, "regional_site", None),
            (1, "round_name", "unknown"), (2, "status", "unknown"), (4, "operating_before", "2019-07-01"),
            (1, "operating_before", "2019-06-28"), (0, "completion_relation", "unknown"),
            (2, "completion_relation", "same_month"), (0, "identity", "unmatched"),
        ]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                rows, first, years = case()
                rows[index][field] = value
                check.sensitivity(rows, first, years)

    def test_do_not_drop_unknown_nonregional_states(self):
        for identity in ("unknown", None, "regional"):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                rows, first, years = case()
                rows.append(dict(observation("away", "Round 1"), regional_site=None, identity=identity))
                check.sensitivity(rows, first, years)

    def test_reject_invalid_untested_and_unknown_round_values(self):
        for i, field, val in ((5, "round_name", ""), (5, "operating_before", "2019-07-01"),
                              (4, "completion_relation", "later"), (1, "carrier", "")):
            with self.subTest(field=field, value=val), self.assertRaises(ValueError):
                rows, first, years = case()
                rows[i][field] = val
                check.sensitivity(rows, first, years)

    def test_empty_or_incompatible_inputs_fail_closed(self):
        rows, first, years = case()
        for data, cal in [([], years), (rows[1:], years), (rows, {}), (rows, {"bad": ["2015-15"]}),
                          (rows, {"bad": ["2015-16", "2015-16"]})]:
            with self.subTest(cal=cal), self.assertRaises(ValueError):
                check.sensitivity(data, first, cal)

    def test_bounded_enumeration(self):
        rows, first, years = case()
        rows.extend(observation(str(i), "Round 1", relation="after") for i in range(15))
        with self.assertRaises(ValueError):
            check.sensitivity(rows, first, years)

    def test_cli_needs_offline_mode_and_exact_inputs(self):
        for options in ([], ["--offline"]):
            p = subprocess.run([sys.executable, "-IBS", check.__file__, *options],
                               capture_output=True, check=False)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, b"")


if __name__ == "__main__":
    unittest.main()
