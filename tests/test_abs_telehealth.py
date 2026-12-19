# SPDX-License-Identifier: Apache-2.0
"""Synthetic Patient Experiences Survey checks, independent of real inputs."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import abs_telehealth as survey


class ExperienceTests(unittest.TestCase):
    def test_keep_distinct_error_scales_and_perturbed_totals(self):
        obs = survey.observation(10.1, 6.3, 22.7, 1.1, '#,##0.0')
        self.assertEqual(obs["persons_thousands"], 10.1)
        self.assertEqual(obs["estimate_rse_percent"], 6.3)
        self.assertEqual(obs["proportion_percent"], 22.7)
        self.assertEqual(obs["margin_95_percentage_points"], 1.1)
        self.assertEqual(obs["estimate_quality"], "published")

    def test_refuse_missing_links_nonfinite_percentage_and_unreviewed_inputs(self):
        for value in (None, "np", "..", True, -1, math.nan, math.inf):
            for j in range(4):
                values = [8, 10, 30, 2, '#,##0.0']
                values[j] = value
                with self.subTest(value=value, field=j), self.assertRaises(ValueError):
                    survey.observation(*values)
        with self.assertRaises(ValueError):
            survey.observation(1, 2, 101, 1, '#,##0.0')

    def test_native_caution_flags_and_rse_must_agree(self):
        for rse in (25, 30.1, 50):
            with self.subTest(rse=rse):
                flagged = survey.observation(11, rse, 2, 1, '"*"#,##0.0')
                self.assertEqual(flagged["estimate_quality"], "use_with_caution")
                with self.assertRaises(ValueError):
                    survey.observation(11, rse, 2, 1, '#,##0.0')
        for rse, fmt in [(24.9, '"*"#,##0.0'), (51, '"**"#,##0.0'), (8.8, "General")]:
            with self.assertRaises(ValueError):
                survey.observation(11, rse, 2, 1, fmt)

    def test_zero_uncertainty_is_labelled_as_rounded(self):
        result = survey.observation(10, 0, 95.4, 0, '#,##0.0')
        self.assertTrue(result["rounded_zero_error"])
        self.assertEqual(result["margin_95_percentage_points"], 0)
        self.assertFalse(survey.observation(10, 5, 12, 3, '#,##0.0')["rounded_zero_error"])

    def test_dimensions_cannot_be_crossed(self):
        dims = [survey.dimension(i) for i in range(6, 15)]
        self.assertEqual(dims, ["irsd_2016"] * 5 + ["remoteness_2016"] * 3 + ["australia"])
        for i in (5, 15, True, 6.5):
            with self.assertRaises(ValueError):
                survey.dimension(i)


if __name__ == "__main__":
    unittest.main()
