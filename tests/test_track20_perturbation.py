# SPDX-License-Identifier: Apache-2.0
"""Known scales, clipping and refusal cases for the synthetic perturbation example."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_perturbation as scenario

SHIFTS = [-2., 2., 0.375, -0.875, 1.5, -2.75, 0.5, -1.]
SIXTEENTHS = {
    (0.5, 1.): [0, 64, 28, 0, 112, 40, 272, 480],
    (1., 1.): [0, 32, 22, 2, 88, 84, 264, 496],
    (2., 1.): [0, 16, 19, 9, 76, 106, 260, 504],
    (1., 2.): [0, 64, 28, 0, 112, 40, 272, 480],
}


def target(pair):
    return [v / 16 for v in SIXTEENTHS[pair]]


class PerturbedMargins(unittest.TestCase):
    def test_scale_clipping_and_two_distinct_controls_for_equal_scale(self):
        self.assertEqual(list(SIXTEENTHS), list(scenario.CASES))
        self.assertEqual(target((0.5, 1.)), target((1., 2.)))
        for pair in SIXTEENTHS:
            values = target(pair)
            self.assertEqual(scenario.align(SHIFTS, values, *pair), values)
            for i in range(8):
                changed = values.copy()
                changed[i] += 1e-7
                with self.subTest(pair=pair, index=i), self.assertRaises(ValueError):
                    scenario.align(SHIFTS, changed, *pair)
        with self.assertRaises(ValueError):
            scenario.align(SHIFTS, target((1., 1.)), 0.5, 1.)

    def test_quantise_only_after_checking_the_returned_target(self):
        actual = target((1., 1.))
        delta = 1 / 128
        shifts = SHIFTS.copy()
        shifts[4] += delta
        with self.assertRaises(ValueError):
            scenario.align(shifts, actual, 1., 1.)
        precise = actual.copy()
        precise[4] += delta
        self.assertEqual(scenario.align(shifts, precise, 1., 1.), actual)
        for value in (True, "0", -0.1, float("nan"), float("inf")):
            bad = actual.copy()
            bad[0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                scenario.align(SHIFTS, bad, 1., 1.)

    def test_only_fixed_software_settings_cross_the_boundary(self):
        self.assertEqual(scenario.budget(2.), dict(epsilon=2., delta=0., mechanism="laplace"))
        for seed, epsilon, sensitivity in ((False, 1., 1.), (16, 1., 1.), (0, 0., 1.),
                                           (1, True, 1.), (4, 1., True), (5, 2., 2.), (1, 1., 0.)):
            engine = Mock()
            with self.subTest(seed=seed, epsilon=epsilon, sensitivity=sensitivity), self.assertRaises(ValueError):
                scenario.perturb(engine, [], seed, epsilon, sensitivity)
            self.assertFalse(engine.mock_calls)

    def test_mixed_native_arguments_keep_the_budget_and_sensitivity_distinct(self):
        engine, calls = Mock(), []
        method = engine.perturb_marginals_laplace_json
        report = scenario.margin(target((1., 2.)))
        method.return_value = scenario.encode(report)
        actual = scenario.perturb(engine, calls, 5, 1., 2.)
        method.assert_called_once_with(scenario.encode(scenario.margin(scenario.COUNTS)), 2.,
                                       scenario.encode(scenario.budget(1.)), 5)
        self.assertEqual(actual, target((1., 2.)))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "perturb_marginals_laplace_json")
        self.assertEqual(calls[0][2], scenario.stamp(dict(result=report)))

    def test_invalid_noise_result_never_reaches_a_fit(self):
        good = scenario.margin(target((1., 1.)))
        invalid = [[], good * 2, [{"dimensions": ["other"], "targets": good[0]["targets"]}]]
        for field, value in (("keys", ["different"]), ("target", -1.), ("target", None), ("target", False)):
            bad = deepcopy(good)
            bad[0]["targets"][0][field] = value
            invalid.append(bad)
        swapped = deepcopy(good)
        swapped[0]["targets"].reverse()
        for result in [*invalid, swapped]:
            engine = Mock()
            engine.perturb_marginals_laplace_json.return_value = scenario.encode(result)
            with self.assertRaises(ValueError):
                scenario.perturb(engine, [], 0, 1., 1.)
            self.assertFalse(engine.synthesize_ipf_json.called)

    def test_fit_is_held_and_its_returned_hash_is_checked(self):
        values = target((2., 1.))
        config = scenario.config(3, 2.)
        self.assertTrue(config["protected_strata_present"])
        self.assertIsNone(config["care_receipt"])
        self.assertIsNone(config["total_population_target"])
        self.assertEqual(config["privacy_budget"], {"epsilon": 2., "delta": 0., "mechanism": "laplace"})
        expected = dict(**scenario.cohort.TAGS, privacy_budget=config["privacy_budget"],
                        public_promotion_hold=True, converged=True, iterations=1,
                        max_marginal_residual=0., total_weight=sum(values), srmse=0.,
                        input_sha256="3"*64, output_sha256=scenario.stamp(values))
        def verify(**fields):
            payload = dict(weights=values, receipt=expected | fields)
            scenario.check_fit(payload, values, config["privacy_budget"], "3"*64)
        verify()
        for key, changed in (("iterations", True), ("total_weight", 70.), ("srmse", False),
                             ("output_sha256", "9"*64), ("input_sha256", "2"*64),
                             ("privacy_budget", None), ("privacy_budget", scenario.budget(1.)),
                             ("public_promotion_hold", False), ("converged", False),
                             ("max_marginal_residual", 0.1)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(**{key: changed})

    def test_refuse_a_mismatched_noise_scale_before_consuming_a_fit(self):
        engine = Mock()
        positive = [128. + v for v in SHIFTS]
        engine.perturb_marginals_laplace_json.side_effect = [
            scenario.encode(scenario.margin(t)) for t in (positive, target((1., 1.)))]
        with self.assertRaises(ValueError):
            scenario.one_seed(engine, [], 0)
        self.assertFalse(engine.synthesize_ipf_json.called)
        self.assertFalse(engine.synthesize_ipf_columnar_json.called)


if __name__ == "__main__":
    unittest.main()
