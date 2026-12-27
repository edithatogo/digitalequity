# SPDX-License-Identifier: Apache-2.0
"""Enumerate every assignment of types to seven households independently of the updater."""
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_people as people


def assignments():
    groups = Counter()
    for state in product((0, 1), repeat=7):
        groups[sum(state[:3]), sum(state[3:])] += 1
    return groups


def exact(args, weights):
    result = list(map(float, weights))
    return dict(weights=result, receipt=dict(
        **people.cohort.TAGS, converged=True, iterations=2, max_marginal_residual=0.,
        srmse=0., total_weight=7., public_promotion_hold=True, privacy_budget=None,
        input_sha256=people.rust_digest(args), output_sha256=people.cohort.stamp(result)))


class HouseholdPeople(unittest.TestCase):
    def test_all_count_solutions_and_pooled_ambiguity(self):
        groups = assignments()
        self.assertEqual((len(groups), sum(groups.values())), (20, 128))
        for (a, b), n in groups.items():
            with self.subTest(a=a, b=b):
                self.assertGreater(n, 0)
                self.assertEqual(people.solutions(a, b), [(3-a, a, 4-b, b)])
        self.assertEqual(sum(n for (a, b), n in groups.items() if a+b == 3), 35)
        self.assertEqual(set(people.solutions(1, 2, "pooled")),
                         {(3, 0, 1, 3), (2, 1, 2, 2), (1, 2, 3, 1), (0, 3, 4, 0)})
        self.assertEqual(people.solutions(1, 2, "unsupported"), [])

    def test_protect_both_input_orders_and_count_person_multiplicity(self):
        a, b = (people.arguments(1, 3, reverse, "area") for reverse in (False, True))
        self.assertEqual(a[0], b[0][::-1])
        self.assertEqual(a[1:], b[1:])
        self.assertEqual(a[2], {"A-adult": 5., "A-child": 1., "B-adult": 5., "B-child": 3.})
        self.assertIs(a[3]["protected_strata_present"], True)
        self.assertIsNone(a[3]["total_population_target"])
        self.assertEqual(a[3]["max_iterations"], 128)
        self.assertEqual([r["person_counts"]["A-adult"] for r in a[0][:2]], [2, 1])
        self.assertEqual(people.rust_digest(a),
                         "47cb15957a0f60ff0b0ef7de31bc581ea29d0314b41d33c28a41ef8860b56d5a")
        self.assertEqual(people.rust_digest(b),
                         "3b11838ead255f4fa7de445444d7e7b27f50ead3edaa02cc53694786bd4e93c8")
        for args in ((-1, 2, False, "area"), (1., 2, False, "area"), (True, 1, True, "area"),
                     (1, 5, False, "area"), (1, 1, 0, "area"), (1, 1, True, "other")):
            with self.assertRaises(ValueError):
                people.arguments(*args)

    def test_declared_solution_recomputes_margins_and_binds_both_messages(self):
        args = people.arguments(1, 3, False, "area")
        fit = exact(args, (2, 1, 1, 3))
        self.assertTrue(people.validate(args, fit))
        for field, value in (("public_promotion_hold", False), ("iterations", True), ("converged", False),
                             ("output_sha256", "0"*64), ("input_sha256", "a"*64), ("total_weight", 14),
                             ("max_marginal_residual", 1.), ("srmse", .01), ("privacy_budget", {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                people.validate(args, dict(fit, receipt=fit["receipt"] | {field: value}))
        # Preserve household, area and population totals, but put one
        # of the children in the wrong area.
        with self.assertRaises(ValueError):
            people.validate(args, exact(args, (1, 2, 2, 2)))
        for v in (True, "1", -1., float("nan"), float("inf")):
            with self.subTest(value=v), self.assertRaises(ValueError):
                people.validate(args, dict(fit, weights=[2., 1., v, 3.]))

    def test_small_residual_or_known_solution_alone_cannot_release_a_fit(self):
        args = people.arguments(1, 3, False, "area")
        fit = exact(args, (2, 1, 1, 3))
        for state in ([], [(2, 1, 1, 3)]*2):
            self.assertIsNone(people.choose(args, fit, state))
        self.assertEqual(people.choose(args, fit, [(2, 1, 1, 3)]), (2, 1, 1, 3))
        with self.assertRaises(ValueError):
            people.choose(args, fit, [(2, 1, 2, 2)])

    def test_validate_order_before_converting_counts_to_household_members(self):
        counts = (2, 1, 1, 3)
        self.assertEqual(people.strata(counts)[0],
                         dict(stratum_id="A-0", area_id="A", age_group="adult", count=4))
        for bad in ((2, 1, 1), (2, 1, 1, 4), (2, 1, -1, 5), (2, 1, True, 3)):
            with self.assertRaises(ValueError):
                people.strata(bad)
        for (a, b) in assignments():
            frame = people.strata((3-a, a, 4-b, b))
            self.assertEqual(len(frame), len({r["stratum_id"] for r in frame}))
            self.assertTrue(all(r["count"] > 0 for r in frame))
            members = [(r["area_id"], r["age_group"]) for r in frame for _ in range(r["count"])]
            self.assertEqual(len(members), 14)
            for label, n, children, offset in (("A", 3, a, 0), ("B", 4, b, 6)):
                self.assertEqual(members[offset:offset+2*n],
                                 [(label, "adult")]*(2*n-2*children)
                                 + [(label, "adult"), (label, "child")]*children)

    def test_mixing_two_children_cannot_pass_on_area_counts_alone(self):
        pattern = (1, 2, 2, 2)
        data = people.reference(pattern, "c"*64)
        self.assertEqual(people.population(data, pattern, "c"*64), data["manifest"]["output_sha256"])
        bad = deepcopy(data)
        x, y = bad["agents"][3], bad["agents"][4]
        self.assertNotEqual(x["age_group"], y["age_group"])
        x["age_group"], y["age_group"] = y["age_group"], x["age_group"]
        bad["manifest"]["output_sha256"] = people.rust_digest(bad["agents"])
        with self.assertRaises(ValueError):
            people.population(bad, pattern, "c"*64)
        for field, value in (("agent_id", False), ("address_id", "x"), ("school_id", "x"),
                             ("household_id", "hh:B:0"), ("area_id", "B")):
            bad = deepcopy(data)
            bad["agents"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                people.population(bad, pattern, "c"*64)
        for field, value in (("public_promotion_hold", False), ("household_count", 8), ("agent_count", 13),
                             ("upstream_cohort_sha256", "1"*64), ("output_sha256", "0"*64)):
            bad = deepcopy(data)
            bad["manifest"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                people.population(bad, pattern, "c"*64)

    def test_call_has_four_typed_arguments_and_two_distinct_hashes(self):
        args = people.arguments(1, 3, False, "area")
        trace, engine = [], Mock()
        engine.synthesize_ipu_json.return_value = people.cohort.encode(exact(args, (2, 1, 1, 3)))
        fit = people.fit(engine, trace, args)
        engine.synthesize_ipu_json.assert_called_once_with(*map(people.cohort.encode, args))
        self.assertTrue(people.validate(args, fit))
        self.assertEqual(trace, [["synthesize_ipu_json", people.cohort.stamp({"arguments": args}),
                                  people.cohort.stamp({"result": fit})]])
        self.assertNotEqual(trace[0][1], trace[0][2])

    def test_bad_fit_never_calls_population_builder(self):
        trace, engine, simulator = [], Mock(), Mock()
        args = people.arguments(1, 3, False, "area")
        replacement = exact(args, (1, 2, 2, 2))
        engine.synthesize_ipu_json.return_value = people.cohort.encode(replacement)
        with self.assertRaises(ValueError):
            people.compare(engine, simulator, trace, 1, 3, False, "area")
        self.assertEqual(simulator.mock_calls, [])


if __name__ == "__main__":
    unittest.main()
