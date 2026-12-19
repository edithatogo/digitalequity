# SPDX-License-Identifier: Apache-2.0
"""Known answers for a fictional intervention and controls for public evidence."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import economic_support as economics


class ResourceExamples(unittest.TestCase):
    def test_known_discounted_states_and_joint_moments(self):
        result = economics.evaluate(economics.fixture())
        # First fictional state costs 20+11+22/1.10 versus 10+11+11/1.10.
        # The other costs 20+22/1.10 versus 20+22+44/1.10.
        self.assertEqual(
            result["states"],
            [
                {
                    "id": "one",
                    "weight": "1/4",
                    "intervention": "51",
                    "comparator": "31",
                    "delta_cost": "20",
                    "delta_output": "4",
                },
                {
                    "id": "two",
                    "weight": "3/4",
                    "intervention": "40",
                    "comparator": "82",
                    "delta_cost": "-42",
                    "delta_output": "-2",
                },
            ],
        )
        self.assertEqual(result["mean_delta_by_resource"], {"equipment": "5/2", "field_work": "-29"})
        self.assertEqual(result["resource_units"], {"equipment": "module", "field_work": "labour_hour"})
        self.assertEqual(result["cost_basis"], "present value in fictional base year tokens")
        self.assertEqual(result["mean_delta_cost"], "-53/2")
        self.assertEqual(result["mean_delta_output"], "-1/2")
        self.assertEqual(result["variance_delta_cost"], "2883/4")
        self.assertEqual(result["variance_delta_output"], "27/4")
        self.assertEqual(result["cost_output_covariance"], "279/4")
        self.assertEqual(result["epistemic_status"], "fictional_arithmetic_only")
        self.assertNotIn("icer", result)
        self.assertNotIn("qaly", result)

    def test_fixed_marginals_different_pairing_changes_joint_result(self):
        data = economics.fixture()
        a, b = data["states"]
        a["weight"] = b["weight"] = "0.5"
        before = economics.evaluate(data)
        a["output"], b["output"] = b["output"], a["output"]
        after = economics.evaluate(data)
        self.assertEqual(before["mean_delta_output"], after["mean_delta_output"])
        self.assertEqual(before["mean_delta_cost"], after["mean_delta_cost"])
        self.assertEqual((before["cost_output_covariance"], after["cost_output_covariance"]), ("93", "-93"))
        a["prices"], b["prices"] = b["prices"], a["prices"]
        # Identical price marginals, but costs 40 and -21 instead of 20 and -42.
        self.assertEqual(economics.evaluate(data)["mean_delta_cost"], "19/2")

    def test_no_discount_differs_and_no_intermediate_rounding(self):
        data = economics.fixture()
        data["real_rate"] = "0"
        result = economics.evaluate(data)
        self.assertEqual([s["delta_cost"] for s in result["states"]], ["21", "-44"])
        data["states"][0]["prices"]["equipment"]["amount"] = "0.001"
        self.assertEqual(economics.evaluate(data)["states"][0]["delta_cost"], "11001/1000")

    def test_price_eligibility_and_unit_integrity(self):
        for key, value in (
            ("basis", "grant"),
            ("basis", "average_spend"),
            ("currency", "AUD"),
            ("price_year", 2079),
            ("per", "hours"),
            ("amount", "np"),
            ("amount", None),
            ("amount", True),
            ("amount", "-1"),
            ("amount", "NaN"),
            ("amount", 1.0),
        ):
            data = economics.fixture()
            data["states"][0]["prices"]["equipment"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                economics.evaluate(data)

    def test_missing_repeated_or_incompatible_usage(self):
        for key, value in (
            ("period", 1),
            ("period", True),
            ("resource", "unknown"),
            ("unit", "kilowatt_hours"),
            ("intervention", "np"),
            ("comparator", None),
        ):
            data = economics.fixture()
            data["states"][1]["usage"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                economics.evaluate(data)
        for missing in (True, False):
            data = economics.fixture()
            usage = data["states"][0]["usage"]
            if missing:
                usage.pop()
            else:
                usage.append(usage[0])
            with self.assertRaises(ValueError):
                economics.evaluate(data)

    def test_complete_scope_and_distribution_mandatory(self):
        for key, value in (
            ("perspective", "unknown"),
            ("price_year", None),
            ("timing", "end"),
            ("horizon_years", 1),
            ("horizon_years", True),
            ("real_rate", None),
            ("epistemic_status", "empirical"),
            ("output_unit", "QALY"),
            ("grant", 23),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                economics.evaluate({**economics.fixture(), key: value})
        for key, value in (("weight", "0.74"), ("weight", "0"), ("id", "one"), ("output", None)):
            data = economics.fixture()
            data["states"][1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                economics.evaluate(data)


class PublicEligibility(unittest.TestCase):
    @staticmethod
    def inputs():
        # Invented labels for a flagged site, an unflagged site and a different stage.
        common = {"Grantee": "Example", "State": "QLD", "Location": "Example"}
        asset = dict(
            common,
            LGA="Cairns",
            Round="Round 1",
            Site_Status="Complete",
            MBSP_ID="a",
            Base_Station_Type="Macro cell",
            MNHP_Funded=economics.STAGE_FLAG,
        )
        other = dict(
            asset, MBSP_ID="b", MNHP_Funded="No", Base_Station_Type="Small Cell", Site_Status="In Progress"
        )
        match = dict(common, Local_Government_Area="Cairns", Site_Status="Complete")
        stage = dict(
            match,
            MBSP_ID="a",
            Upgrade_Type="Lead-acid Battery Upgrade",
            Backup_Power_Capcity_after_upgrade__Hours_="≥12",
        )
        combined = dict(
            match,
            Round="Round 1 - Stage 1",
            MNHP_ID="a",
            Upgrade_Type="Battery Capacity Upgrade",
            Backup_Power_Capcity_after_upgrade="12+",
        )
        return [asset, other], [stage], [combined, dict(combined, Round="Round 1 - Stage 2")]

    def test_related_layers_do_not_add_sites_or_conflate_hours(self):
        result = economics.inventory(*self.inputs())
        self.assertEqual(result["regional_mbsp_administrative_status"], {"Complete": 1, "In Progress": 1})
        self.assertEqual(result["queensland_mnhp_combined_records"], 2)
        self.assertEqual(result["queensland_stage_one_sites"], 1)
        self.assertEqual(result["regional_mbsp_sites"], 2)
        self.assertEqual(result["regional_stage_one_sites"], 1)
        self.assertEqual(result["regional_without_stage_one_flag"], 1)
        self.assertEqual(result["dedicated_hours_labels"], {"≥12": 1})
        self.assertEqual(result["combined_hours_labels"], {"12+": 1})
        self.assertEqual(result["dedicated_upgrade_labels"], {"Lead-acid Battery Upgrade": 1})
        self.assertIsNone(result["incremental_backup_hours"])
        self.assertIsNone(result["battery_units"])
        self.assertIsNone(result["local_incremental_cost"])
        self.assertIsNone(result["local_grant"])
        self.assertFalse(result["independent_sources"])
        self.assertNotIn("Example", json.dumps(result))

    def test_do_not_silently_drop_assets_or_assume_other_programs(self):
        for i, key in (
            (0, "LGA"),
            (0, "Round"),
            (0, "Site_Status"),
            (0, "Base_Station_Type"),
            (2, "Round"),
        ):
            inputs = self.inputs()
            inputs[i][1][key] = None
            with self.subTest(key=key, i=i), self.assertRaises(ValueError):
                economics.inventory(*inputs)

    def test_join_must_hold_for_all_three_views(self):
        for i, key, value in [
            (0, "MNHP_Funded", "No"),
            (0, "Round", "Round 7"),
            (0, "State", "SA"),
            (1, "Grantee", "Different"),
            (1, "Location", None),
            (1, "Local_Government_Area", "Cook"),
            (1, "Backup_Power_Capcity_after_upgrade__Hours_", "12+"),
            (2, "MNHP_ID", "b"),
            (2, "Site_Status", "Planned"),
            (2, "Backup_Power_Capcity_after_upgrade", "12"),
            (2, "Round", "Round 2"),
        ]:
            inputs = self.inputs()
            inputs[i][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                economics.inventory(*inputs)
        for index in range(3):
            inputs = self.inputs()
            inputs[index].append(inputs[index][0])
            with self.subTest(index=index), self.assertRaises(ValueError):
                economics.inventory(*inputs)

    def test_queensland_frame_integrity(self):
        ids = {"objectIdFieldName": "OBJECTID", "objectIds": [1, 2]}
        records = {"features": [{"attributes": {"OBJECTID": number, "State": "QLD"}} for number in [1, 2]]}
        self.assertEqual(len(economics.frame({"count": 2}, ids, records)), 2)
        for count, values in [(1, [1, 2]), (2, [1, 1]), (2, [1, 3]), (2, [True, 2])]:
            with self.assertRaises(ValueError):
                economics.frame({"count": count}, {**ids, "objectIds": values}, records)
        with self.assertRaises(ValueError):
            economics.frame({"count": 2}, ids, {**records, "exceededTransferLimit": True})
        records["features"][1]["attributes"]["OBJECTID"] = 1
        with self.assertRaises(ValueError):
            economics.frame({"count": 2}, ids, records)

    def test_no_transfer_or_reconstruction_of_suppressed_counts(self):
        rows = [
            {
                "source_table": "Table 1",
                "source_row": i + 1,
                "scope": "QLD",
                "category": cat,
                "year": "2023-24",
                "episodes": "np",
                "bed_days": 8,
                "expenditure_aud": "20",
                "per_episode_aud": None,
                "per_bed_day_aud": "2.5",
            }
            for i, cat in enumerate(["Acute", "Chronic", "Vaccine", "Total"])
        ]
        result = economics.spend(rows, ["2023-24"])
        # Expenditure and the derived average were each rounded directly from
        # the workbook. The rounded total cannot resolve this half-cent tie.
        for average in ("2.50", "2.51"):
            tie = {**rows[0], "expenditure_aud": "20.04", "per_bed_day_aud": average}
            self.assertEqual(economics.spend([tie, *rows[1:]], ["2023-24"]), result)
        self.assertEqual(
            result,
            {
                "published_aggregates": 4,
                "episodes_np": 4,
                "per_episode_available": 0,
                "per_bed_day_available": 4,
            },
        )
        for key, value in [
            ("source_row", 2),
            ("category", "Total"),
            ("episodes", 0),
            ("episodes", None),
            ("per_episode_aud", "4"),
            ("bed_days", True),
            ("per_bed_day_aud", "np"),
            ("per_bed_day_aud", "2.51"),
            ("expenditure_aud", "20.001"),
            ("scope", "National"),
            ("year", "2024-25"),
        ]:
            changed = [{**rows[0], key: value}, *rows[1:]]
            with self.subTest(key=key), self.assertRaises(ValueError):
                economics.spend(changed, ["2023-24"])

    def test_cli_keeps_fictional_example_separate(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, "-IBS", economics.__file__, "--offline", *args],
                check=False,
                timeout=10,
                capture_output=True,
            )

        ok = run("--fictional")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout), economics.evaluate(economics.fixture()))
        for args in [
            (),
            ("--fictional", "--public"),
            ("--public",),
            ("--fictional", "--sources", "."),
            ("--public", "--timing", ".", "--sources", "."),
        ]:
            error = run(*args)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(error.stdout, b"")
            self.assertNotIn(b"Traceback", error.stderr)


if __name__ == "__main__":
    unittest.main()
