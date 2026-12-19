# SPDX-License-Identifier: Apache-2.0
"""Known answers for a fictional intervention and controls for public evidence."""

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


if __name__ == "__main__":
    unittest.main()
