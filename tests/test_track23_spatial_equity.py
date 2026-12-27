# SPDX-License-Identifier: Apache-2.0
"""Contract and numerical tests for TRACK-23-PR-1 spatial equity decompositions."""

from __future__ import annotations

import unittest

from frontier import spatial_equity_decomposition as sed


class TestSpatialEquityDecomposition(unittest.TestCase):
    def test_bym2_preserves_suppression_and_parent_rollup(self) -> None:
        areas = [
            {
                "area_id": "A",
                "geography_level": "SA2",
                "parent_id": "P1",
                "population": 1000,
                "observed_count": 400,
            },
            {
                "area_id": "B",
                "geography_level": "SA2",
                "parent_id": "P1",
                "population": 10,
                "observed_count": None,
                "suppressed": True,
            },
            {
                "area_id": "C",
                "geography_level": "SA2",
                "parent_id": "P2",
                "population": 50,
                "observed_count": 5,
            },
        ]
        adj = {"A": ["B", "C"], "B": ["A"], "C": ["A"]}
        res = sed.bym2_smooth(areas, adj, phi=0.7, tau=50.0)
        by_id = {r["area_id"]: r for r in res["areas"]}
        self.assertTrue(by_id["B"]["suppressed"])
        self.assertIsNone(by_id["B"]["smoothed_rate"])
        # Small area C (raw 0.10) is shrunk upward toward global/neighbour rate (~0.386).
        self.assertGreater(by_id["C"]["smoothed_rate"], 0.10)
        self.assertLess(by_id["C"]["smoothed_rate"], 0.40)
        # Parent P1 contains suppressed child B, so rollup must remain suppressed.
        self.assertTrue(res["parent_rollups"]["P1"]["suppressed"])
        self.assertIsNone(res["parent_rollups"]["P1"]["smoothed_rate"])
        self.assertFalse(res["parent_rollups"]["P2"]["suppressed"])

    def test_bym2_care_hold_for_iloc_iare(self) -> None:
        areas = [
            {
                "area_id": "IL1",
                "geography_level": "ILOC",
                "population": 500,
                "observed_count": 100,
            }
        ]
        self.assertTrue(sed.bym2_smooth(areas, {})["public_promotion_hold"])
        # Unsigned receipt must NOT lift the hold.
        self.assertTrue(
            sed.bym2_smooth(areas, {}, care_receipt={"receipt_id": "care-track23-1"})[
                "public_promotion_hold"
            ]
        )
        # A well-formed receipt is not governance approval.
        for level in ("ILOC", "IARE"):
            with self.subTest(level=level):
                result = sed.bym2_smooth(
                    [{**areas[0], "geography_level": level}], {},
                    care_receipt={"receipt_id": "care-track23-1", "signed_by": "panel"},
                )
                self.assertTrue(result["care_receipt_structurally_valid"])
                self.assertTrue(result["public_promotion_hold"])
                self.assertFalse(result["publication_authorised"])
                self.assertIsNone(result["global_rate"])
                self.assertIsNone(result["areas"][0]["smoothed_rate"])
                self.assertEqual(result["areas"][0]["value_status"], "care_held")

    def test_bym2_parent_rollup_is_population_weighted(self) -> None:
        areas = [
            {
                "area_id": "BIG",
                "geography_level": "SA2",
                "parent_id": "P",
                "population": 1000,
                "observed_count": 400,
            },
            {
                "area_id": "TINY",
                "geography_level": "SA2",
                "parent_id": "P",
                "population": 10,
                "observed_count": 1,
            },
        ]
        res = sed.bym2_smooth(areas, {}, phi=0.0, tau=1e-6)
        self.assertGreater(res["parent_rollups"]["P"]["smoothed_rate"], 0.39)

    def test_bym2_suppression_propagates_to_grandparent(self) -> None:
        areas = [
            {
                "area_id": "SA1-1",
                "geography_level": "SA1",
                "parent_id": "SA2-1",
                "population": 10,
                "observed_count": None,
                "suppressed": True,
            },
            {
                "area_id": "SA2-1",
                "geography_level": "SA2",
                "parent_id": "SA3-1",
                "population": 500,
                "observed_count": 100,
            },
            {
                "area_id": "SA2-2",
                "geography_level": "SA2",
                "parent_id": "SA3-1",
                "population": 500,
                "observed_count": 200,
            },
        ]
        res = sed.bym2_smooth(areas, {}, phi=0.0, tau=1e-6)
        self.assertTrue(res["parent_rollups"]["SA2-1"]["suppressed"])
        self.assertTrue(res["parent_rollups"]["SA3-1"]["suppressed"])
        self.assertIsNone(res["parent_rollups"]["SA3-1"]["smoothed_rate"])

    def test_sii_rii_exact_linear_gradient(self) -> None:
        # Midpoint ridits: 0.125, 0.375, 0.625, 0.875; y = 0.4 + 0.5 * r
        strata = [
            {"population": 100, "outcome": 0.4 + 0.5 * r}
            for r in (0.125, 0.375, 0.625, 0.875)
        ]
        res = sed.slope_relative_inequality(strata)
        self.assertAlmostEqual(res["sii"], 0.5, places=12)
        self.assertAlmostEqual(res["rii"], 0.9 / 0.4, places=12)

    def test_kakwani_sign_regressive_vs_progressive(self) -> None:
        regressive = [
            {"population": 100, "ability": 10.0, "payment": 3.0},
            {"population": 100, "ability": 50.0, "payment": 3.0},
        ]
        progressive = [
            {"population": 100, "ability": 10.0, "payment": 1.0},
            {"population": 100, "ability": 50.0, "payment": 9.0},
        ]
        self.assertLess(sed.kakwani_index(regressive)["kakwani"], 0.0)
        self.assertGreater(sed.kakwani_index(progressive)["kakwani"], 0.0)

    def test_kitagawa_exact_identity(self) -> None:
        ga = [
            {"category": "metro", "population": 800, "rate": 0.8},
            {"category": "remote", "population": 200, "rate": 0.5},
        ]
        gb = [
            {"category": "metro", "population": 500, "rate": 0.7},
            {"category": "remote", "population": 500, "rate": 0.4},
        ]
        res = sed.kitagawa_decomposition(ga, gb)
        self.assertAlmostEqual(
            res["composition_effect"] + res["rate_effect"], res["total_gap"], places=12
        )

    def test_kitagawa_rejects_unmatched_categories(self) -> None:
        ga = [
            {"category": "metro", "population": 100, "rate": 0.8},
            {"category": "remote", "population": 100, "rate": 0.2},
        ]
        gb = [{"category": "metro", "population": 100, "rate": 0.8}]
        with self.assertRaises(ValueError):
            sed.kitagawa_decomposition(ga, gb)

    def test_oaxaca_blinder_twofold_identity(self) -> None:
        x_a = [[1.0, 2.0], [2.0, 1.0], [3.0, 4.0], [4.0, 2.0]]
        y_a = [2.0 + 0.5 * x[0] + 1.5 * x[1] for x in x_a]
        x_b = [[0.5, 1.0], [1.0, 2.0], [2.0, 1.5], [2.5, 3.0]]
        y_b = [1.0 + 0.3 * x[0] + 1.2 * x[1] for x in x_b]
        res = sed.oaxaca_blinder_twofold(
            x_a, y_a, x_b, y_b, feature_names=["infrastructure", "affordability"]
        )
        self.assertAlmostEqual(
            res["endowment_effect"] + res["coefficient_effect"],
            res["total_gap"],
            places=10,
        )
        with self.assertRaises(ValueError):
            sed.oaxaca_blinder_twofold(
                [[0.0], [1.0]],
                [0.0, 1.0],
                [[0.0, 0.0], [1.0, 1.0]],
                [0.0, 1.0],
                feature_names=["x"],
            )
        with self.assertRaises(ValueError):
            sed.oaxaca_blinder_twofold(
                [[0.0, 1.0], [1.0, 2.0]],
                [1.0, 3.0],
                [[0.0, 2.0], [1.0, 1.0]],
                [2.0, 2.0],
                feature_names=["x", "x"],
            )

    def test_pipeline_guardrails(self) -> None:
        out = sed.run_spatial_equity_pipeline()
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["geography"], "Australia")
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(out["emails_sent"], 0)
        self.assertIsNone(out["standalone_mchs_dependency"])


class ConditionalSpatialTests(unittest.TestCase):
    def setUp(self):
        self.pair = [{"area_id": key, "geography_level": "SA1", "population": 10,
                      "observed_count": cases, "parent_id": "region"}
                     for key, cases in [("a", 8), ("b", 2)]]
        self.edges = {"a": ["b"], "b": ["a"]}

    def test_exact_two_site_mode_and_scaled_path(self):
        import math

        # The centered intrinsic two-site covariance scales to [[1,-1],[-1,1]].
        # Symmetry then reduces the score equation to one variable.
        for phi in (0., .5, 1.):
            fit = sed.bym2_smooth(self.pair, self.edges, phi=phi, tau=2.)
            lower, upper = .5, .8
            for _ in range(80):
                p = (lower + upper) / 2
                if 2 * math.log(p / (1 - p)) < (1 + phi) * (8 - 10 * p):
                    lower = p
                else:
                    upper = p
            rows = {r["area_id"]: r for r in fit["areas"]}
            self.assertAlmostEqual(rows["a"]["smoothed_rate"], p, places=9)
            self.assertAlmostEqual(rows["b"]["smoothed_rate"], 1 - p, places=9)
            self.assertEqual(fit["estimator"], "binomial_bym2_conditional_mode")
            self.assertIs(fit["publication_authorised"], False)
            self.assertEqual(fit["track_11_causal_status"], "not_estimable")
        path = {"a": ["b"], "b": ["a", "c"], "c": ["b"]}
        scaled = sed.scaled_icar(["a", "b", "c"], path)
        scale = (5*2*5)**(1/3)
        for i, row in enumerate([[5,-1,-4],[-1,2,-1],[-4,-1,5]]):
            for j, numerator in enumerate(row):
                self.assertAlmostEqual(scaled[i][j], numerator / scale, places=12)
        self.assertEqual(sed.scaled_icar(["x"], {"x": []}), [[1.]])

    def test_four_levels_do_not_double_count_or_reconstruct(self):
        parents = [{"area_id": node, "geography_level": level, "parent_id": parent}
                   for node, level, parent in (("region", "SA2", "district"),
                                               ("district", "SA3", "network"),
                                               ("network", "PHN", None))]
        fit = sed.bym2_smooth(self.pair + parents, self.edges)
        self.assertEqual(fit["observed_leaves"], 2)
        for p in parents:
            self.assertAlmostEqual(fit["parent_rollups"][p["area_id"]]["smoothed_rate"], .5)
        for masked in (None, 0, 9):
            cells = self.pair + [dict(p) for p in parents]
            cells[0] = {**cells[0], "observed_count": masked, "suppressed": True}
            cells[2].update(population=20, observed_count=17)
            held = sed.bym2_smooth(cells, self.edges)
            self.assertIsNone(held["global_rate"])
            self.assertEqual(held["observed_leaves"], 0)
            self.assertTrue(all(p["smoothed_rate"] is None for p in held["parent_rollups"].values()))
            self.assertTrue(all(r["smoothed_rate"] is r["observed_rate"] is None for r in held["areas"]))
            self.assertTrue(held["public_promotion_hold"])
        cells[0] = {**self.pair[0], "observed_count": 8}
        cells[2]["observed_count"] = 10
        regular = sed.bym2_smooth(cells, self.edges)
        self.assertEqual(regular["global_rate"], .5)
        self.assertEqual(regular["observed_leaves"], 2)

    def test_primary_and_consequential_holds_do_not_enter_the_prior(self):
        extra = [{"area_id": "x", "geography_level": "SA1", "observed_count": 1,
                  "population": 1, "value_status": "suppressed"},
                 {"area_id": "z", "geography_level": "SA1", "observed_count": None},
                 {"area_id": "q", "geography_level": "SA1", "value_status": "not_licensed"},
                 {"area_id": "r", "geography_level": "SA1", "value_status": "not_applicable"},
                 {"area_id": "s", "geography_level": "SA1", "value_status": "complementary_suppressed"},
                 {"area_id": "u", "geography_level": "IARE", "observed_count": 0, "population": 9000}]
        fit = sed.bym2_smooth(self.pair + extra, {"a": ["b", "x"], "b": ["a"], "x": ["a"]})
        self.assertEqual(fit["global_rate"], .5)
        self.assertEqual(fit["observed_leaves"], 2)
        keyed = {r["area_id"]: r for r in fit["areas"]}
        self.assertEqual([keyed[r["area_id"]]["value_status"] for r in extra],
                         ["suppressed", "missing", "not_licensed", "not_applicable",
                          "complementary_suppressed", "care_held"])
        for r in extra:
            self.assertIsNone(keyed[r["area_id"]]["observed_rate"])
            self.assertNotIn("population", keyed[r["area_id"]])
        self.assertEqual(keyed["a"]["smoothed_rate"],
                         sed.bym2_smooth(self.pair, self.edges)["areas"][0]["smoothed_rate"])
        all_held = sed.bym2_smooth(extra, {})
        self.assertIsNone(all_held["global_rate"])
        self.assertEqual(all_held["iterations"], 0)
        zero = sed.bym2_smooth([{**self.pair[0], "observed_count": 0}], {})
        self.assertEqual(zero["global_rate"], 0.)
        self.assertEqual(zero["areas"][0]["observed_rate"], 0.)

    def test_refuse_ambiguous_support_or_failed_solver(self):
        for edge in ({"a": ["x"]}, {"a": ["b"]}, {"a": ["a"]},
                     {"a": ["b", "b"], "b": ["a"]}, {"c": []}, {"a": ["b"], "b": None}):
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                sed.bym2_smooth(self.pair, edge)
        for field, value in (("geography_level", "LGA"), ("area_id", "b"), ("area_id", ""),
                             ("parent_id", "a"), ("parent_id", "b"), ("population", True),
                             ("observed_count", 11), ("observed_count", 2.5),
                             ("value_status", "unknown_label"), ("suppressed", "no")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                sed.bym2_smooth([{**self.pair[0], field: value}, self.pair[1]], {})
        for kwargs in ({"phi": True}, {"tau": False}, {"max_iter": 0},
                       {"tol": float("nan")}, {"max_iter": 1, "tol": 1e-13}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                sed.bym2_smooth(self.pair, self.edges, **kwargs)

    def test_covariance_requires_a_declared_connected_component(self):
        for keys, graph in [
            ([], {}), (["x"], {"x": ["x"]}), (["x", "x"], {"x": []}),
            (["a", "b"], {"a": ["b"], "b": []}),
            (["a", "b"], {"a": ["b", "b"], "b": ["a"]}),
            (["a", "b"], {"a": [], "b": []}),
        ]:
            with self.subTest(keys=keys, graph=graph), self.assertRaises(ValueError):
                sed.scaled_icar(keys, graph)
        chain = [str(i) for i in range(65)]
        graph = {k: [j for j in chain if abs(int(j) - int(k)) == 1] for k in chain}
        with self.assertRaises(ValueError):
            sed.scaled_icar(chain, graph)
        for key, value in (("phi", float("inf")), ("tau", 5e-324), ("tau", 10**1000)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                sed.bym2_smooth(self.pair, self.edges, **{key: value})

    def test_primary_hold_on_a_parent_masks_its_descendants(self):
        parent = dict(area_id="region", geography_level="SA2")
        for fields in ({"suppressed": True}, {"value_status": "complementary_suppressed"},
                       {"care_governed_stratum": True}, {"public_promotion_hold": True}):
            with self.subTest(fields=fields):
                result = sed.bym2_smooth(self.pair + [{**parent, **fields}], self.edges)
                self.assertEqual(result["observed_leaves"], 0)
                self.assertTrue(result["public_promotion_hold"])
                self.assertTrue(all(r["smoothed_rate"] is None and r["observed_rate"] is None
                                    for r in result["areas"]))

    def test_only_matched_parent_totals_can_be_combined(self):
        parent = dict(area_id="region", geography_level="SA2", population=20, observed_count=10)
        for key, bad in [("population", 21), ("observed_count", 0), ("population", True),
                         ("observed_count", 10.), ("observed_count", -1)]:
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                sed.bym2_smooth(self.pair + [{**parent, key: bad}], {})
        valid = sed.bym2_smooth(self.pair + [parent], {})
        self.assertEqual(valid["observed_leaves"], 2)
        self.assertIsNone(valid["areas"][2]["observed_rate"])
        self.assertAlmostEqual(valid["areas"][2]["smoothed_rate"], .5)

    def test_no_vintage_or_geography_alias_can_mix_support(self):
        a, b = self.pair
        a = dict(a, geography_vintage=2021, country_code="AU")
        same = sed.bym2_smooth([a, dict(b, boundary_vintage="2021")], self.edges)
        self.assertEqual(same["observed_leaves"], 2)
        self.assertEqual([v["geography_vintage"] for v in same["areas"]], ["2021", "2021"])
        for extra in ({}, {"vintage": 2016}, {"vintage": 2016, "boundary_vintage": 2021},
                      {"vintage": True}, {"vintage": 2021, "country_code": "NZ"},
                      {"vintage": 2021, "geography_type": "ILOC"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                sed.bym2_smooth([a, {**b, **extra}], self.edges)

    def test_protected_flags_on_ordinary_areas_are_respected(self):
        for key in ("care_governed_stratum", "care_public_promotion_hold", "public_promotion_hold"):
            with self.subTest(key=key):
                a, b = self.pair
                first = sed.bym2_smooth([{**a, key: True}, b], self.edges)
                repeat = sed.bym2_smooth([{**a, key: True, "observed_count": 1}, b], self.edges)
                self.assertEqual(first, repeat)
                self.assertTrue(first["public_promotion_hold"])
                self.assertEqual(first["observed_leaves"], 1)
                self.assertIsNone(first["areas"][0]["smoothed_rate"])
                with self.assertRaises(ValueError):
                    sed.bym2_smooth([{**a, key: "false"}, b], self.edges)

    def test_islands_and_different_levels_have_separate_support(self):
        a = dict(area_id="q", geography_level="SA3", population=40, observed_count=4)
        fit = sed.bym2_smooth(self.pair + [a], self.edges)
        self.assertIsNone(fit["global_rate"])
        self.assertEqual(fit["observed_rate_by_level"], {"SA1": .5, "SA3": .1})
        self.assertEqual(fit["areas"][:2], sed.bym2_smooth(self.pair, self.edges)["areas"])
        zero = sed.bym2_smooth([dict(a, population=0, observed_count=0)], {})
        self.assertIsNone(zero["global_rate"])
        self.assertEqual(zero["areas"][0]["value_status"], "zero_population")
        self.assertTrue(zero["public_promotion_hold"])

    def test_overflow_in_a_finite_prior_is_not_convergence(self):
        # The reciprocal precision is finite. At the initial fit the
        # scalar Jacobian for either island is 1 + 2.5/tau, which overflows.
        with self.assertRaisesRegex(ValueError, "non-finite"):
            sed.bym2_smooth(self.pair, {}, tau=1e-308)

    def test_area_and_rollup_show_the_same_reason_for_a_hold(self):
        parent = dict(area_id="region", geography_level="SA2")
        for reason, flags in [
            ("missing", {"value_status": "missing"}),
            ("not_licensed", {"value_status": "not_licensed"}),
            ("care_held", {"care_governed_stratum": True}),
            ("promotion_held", {"public_promotion_hold": True}),
            ("suppressed", {"suppressed": True}),
            ("complementary_suppressed", {"value_status": "complementary_suppressed"}),
        ]:
            with self.subTest(reason=reason):
                result = sed.bym2_smooth(self.pair + [{**parent, **flags}], self.edges)
                for row in (result["areas"][2], result["parent_rollups"]["region"]):
                    self.assertIs(row["held"], True)
                    self.assertEqual(row["value_status"], reason)
                    self.assertEqual(row["suppressed"], reason in ("suppressed", "complementary_suppressed"))
                    self.assertIsNone(row["smoothed_rate"])
                self.assertTrue(result["public_promotion_hold"])

    def test_no_conflicting_classification_or_observed_alias_is_ignored(self):
        parent = dict(area_id="region", geography_level="SA2")
        for change in ({"epistemic_class": "suppressed"}, {"epistemic_class": "suppressed_held"},
                       {"epistemic_class": "observed", "suppressed": True},
                       {"observed": True}, {"status": "not_licensed"}, {"care_required": True},
                       {"synthetic": False}, {"synthetic": 1}):
            with self.subTest(change=change):
                for rows in ([{**self.pair[0], **change}, self.pair[1]],
                             self.pair + [{**parent, **change}]):
                    with self.assertRaises(ValueError):
                        sed.bym2_smooth(rows, self.edges)
        declared = sed.bym2_smooth([dict(r, synthetic=True) for r in self.pair], self.edges)
        self.assertEqual(declared, sed.bym2_smooth(self.pair, self.edges))


class EquityIndexTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(category=str(i), rate=y, population=weight, payment=z, ability=a, outcome=y)
                     for i, (weight, a, y, z) in enumerate(((2, 5, 3, 4), (3, 5, 2, 1), (5, 9, 1, 2)))]
        self.methods = (sed.slope_relative_inequality, sed.kakwani_index)

    def test_ranks_with_ties_and_incomplete_support(self):
        first, second, last = self.rows
        a = sed.kakwani_index([first, second, last])
        b = sed.kakwani_index([second, first, last])
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["gini_ability"], 1/7)
        self.assertAlmostEqual(a["concentration_payment"], -1/42)
        self.assertAlmostEqual(a["kakwani"], -1/6)
        with self.assertRaises(ValueError):
            sed.kakwani_index([last, first, second])
        for method in self.methods:
            result = method(self.rows + [dict(value_status="missing"), dict(value_status="suppressed"),
                                         dict(suppressed=True), dict(value_status="not_licensed")])
            self.assertEqual((result["n_strata"], result["n_suppressed_excluded"],
                              result["n_other_excluded"]), (3, 2, 2))
            self.assertTrue(result["public_promotion_hold"])
            self.assertFalse(result["publication_authorised"])

    def test_zero_and_signed_endpoints_withhold_the_ratio(self):
        for lo, hi in ((0, 1), (1, 0), (3, -1), (-1, 3), (-1, -2)):
            result = sed.slope_relative_inequality(
                [dict(population=10, outcome=lo + (hi-lo)*r) for r in (.25, .75)])
            self.assertAlmostEqual(result["sii"], hi-lo)
            self.assertIsNone(result["rii"])

    def test_refuse_unsafe_unsupported_and_nonfinite_values(self):
        for change in (dict(population=False), dict(population=-1), dict(population=float("inf")),
                       dict(geography_type="IARE"), dict(geography_level="ILOC"),
                       dict(geography_level="SA2", geography_type="ILOC"),
                       dict(care_governed_stratum=True), dict(care_public_promotion_hold=True),
                       dict(public_promotion_hold=True), dict(suppressed="false"),
                       dict(value_status="unknown_label"), dict(synthetic=False),
                       dict(epistemic_class="suppressed_held"), dict(status="not_licensed"),
                       dict(epistemic_class="observed", suppressed=True)):
            rows = [{**self.rows[0], **change}, *self.rows[1:]]
            with self.subTest(change=change):
                for method in self.methods:
                    with self.assertRaises(ValueError):
                        method(rows)
                with self.assertRaises(ValueError):
                    sed.kitagawa_decomposition(self.rows, rows)
        for field, method in (("outcome", self.methods[0]), ("ability", self.methods[1]),
                              ("payment", self.methods[1])):
            for value in (True, float("nan"), float("inf"), "2"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    method([{**self.rows[0], field: value}, *self.rows[1:]])
        with self.assertRaises(ValueError):
            sed.slope_relative_inequality([dict(population=1, outcome=y) for y in (-1e308, 1e308)])

    def test_kitagawa_requires_two_complete_groups(self):
        result = sed.kitagawa_decomposition(self.rows, self.rows[::-1])
        self.assertEqual([result[k] for k in ("total_gap", "rate_effect", "composition_effect")], [0]*3)
        for change in (dict(suppressed=True), dict(value_status="missing"), dict(category="1"),
                       dict(category=""), dict(rate=True), dict(rate=float("nan"))):
            rows = [{**self.rows[0], **change}, *self.rows[1:]]
            with self.subTest(change=change), self.assertRaises(ValueError):
                sed.kitagawa_decomposition(rows, self.rows)

    def test_homogeneous_protected_groups_are_independently_rejected(self):
        for level in ("ILOC", "IARE"):
            rows = [dict(row, geography_level=level) for row in self.rows]
            for method, args in ((self.methods[0], (rows,)), (self.methods[1], (rows,)),
                                 (sed.kitagawa_decomposition, (rows, rows))):
                with self.subTest(level=level, method=method):
                    with self.assertRaisesRegex(ValueError, "protected strata"):
                        method(*args)
        for change in (dict(geography_level="SA3"), dict(geography_vintage=2021)):
            mixed = [{**self.rows[0], **change}, *self.rows[1:]]
            with self.assertRaisesRegex(ValueError, "share geography and vintage"):
                sed.kakwani_index(mixed)

    def test_subnormal_centring_and_exact_orthogonality(self):
        # The first example uses two normal outcomes one subnormal unit apart.
        minimum, step = 2.**-1022, 2.**-1074
        for xa, ya, xb, target in [
            ([0., 2.**-80], [minimum, minimum+step], [0., 2.**995], -1.),
            ([-minimum, minimum], [0., step], [0., 2.**54], -1.),
            ([0., 2.**-1000], [0., step], [2.**73, 3*2.**73], -1.),
            ([0., 1.], [0., step], [1.e300, 2.e300], -1.5e300*step),
            ([0., 0., step], [0., 0., 2.**-74], [0., 2.**-999], -1.),
        ]:
            with self.subTest(xa=xa):
                result = sed.oaxaca_blinder_twofold(
                    [[x] for x in xa], ya, [[x] for x in xb], [0., 0.], feature_names=["x"])
                self.assertAlmostEqual(result["endowment_effect"]/target, 1., places=13)
                self.assertAlmostEqual(result["coefficient_effect"]/target, -1., places=13)
        # Both centred cross products vanish exactly, even after rescaling x.
        for xa, ya, xb, yb in [
            ([0, 1, 5], [9, 0, 6], [99999999, 100000001], [5, 5]),
            ([0, 1, 5], [9, 0, 6], [0, 2**54], [5, 5]),
            ([v*2.**-55 for v in (3, 3, -4, -1, -1)], [15, 0, 20, -35, 0], [0, 2], [0, 0]),
        ]:
            fit = sed.oaxaca_blinder_twofold(
                [[x] for x in xa], ya, [[x] for x in xb], yb, feature_names=["x"])
            self.assertEqual(fit["endowment_by_feature"]["x"], 0.)
            self.assertEqual(fit["coefficient_effect"], 0.)

    def test_known_three_factor_decomposition(self):
        result = sed.run_spatial_equity_pipeline()["oaxaca_blinder"]
        self.assertEqual(result["reference_group"], "A")
        self.assertAlmostEqual(result["endowment_by_feature"]["infrastructure"], .03125)
        self.assertAlmostEqual(result["endowment_by_feature"]["affordability"], .0625)
        self.assertAlmostEqual(result["endowment_by_feature"]["digital_ability"], -.015625)
        self.assertAlmostEqual(result["endowment_effect"], .078125)
        self.assertAlmostEqual(result["coefficient_effect"], .0625)
        self.assertAlmostEqual(result["total_gap"], .140625)
        self.assertFalse(result["publication_authorised"])

    def test_rank_and_scale_checks_with_large_offsets(self):
        for base in (0., 1.e8, 2.**53):
            # Three strictly separated values. Fitting the shifted slope
            # should not require estimating an enormous intercept.
            a = [[base+x] for x in (0, 2, 6)]
            b = [[base+x] for x in (2, 4, 8)]
            result = sed.oaxaca_blinder_twofold(a, [1., 2., 4.], b, [0., 1., 3.], feature_names=["x"])
            self.assertAlmostEqual(result["total_gap"], 1.)
            self.assertAlmostEqual(result["endowment_effect"], -1.)
            self.assertAlmostEqual(result["coefficient_effect"], 2.)
        # The exact slope is about 1e-400, but its contribution is representable.
        scaled = sed.oaxaca_blinder_twofold(
            [[-1e300], [1e300]], [-1e-100, 1e-100], [[0.], [2e300]], [0., 0.], feature_names=["x"])
        self.assertAlmostEqual(scaled["endowment_effect"]/1e-100, -1.)
        self.assertAlmostEqual(scaled["coefficient_effect"]/1e-100, 1.)
        for columns, labels in [([[.1]]*3, ["x"]), ([[i, 2*i] for i in range(3)], ["x", "y"]),
                                ([[1], [True], [0]], ["x"]), ([[1], [0], [float("nan")]], ["x"]),
                                ([[1], [0], [2]], [" "])]:
            with self.subTest(columns=columns, labels=labels), self.assertRaises(ValueError):
                sed.oaxaca_blinder_twofold(columns, [1, 2, 4], columns, [0, 2, 3], feature_names=labels)


if __name__ == "__main__":
    unittest.main()
