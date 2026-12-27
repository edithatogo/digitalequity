# SPDX-License-Identifier: Apache-2.0
"""Bounded synthetic reference for spatial posterior means and joint uncertainties."""
from itertools import product
import math
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit("use Python 3.15.1")

import numpy as np
from scipy.integrate import cubature
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import spatial_posterior as posterior


def cell(key, events, population, **changes):
    return dict(dict(area_id=key, geography_level="SA1", observed_count=events,
                     population=population, synthetic=True), **changes)


def direct_pair():
    """Integrate a pair in independent, unshifted normal coordinates."""
    # Two connected vertices give a scaled intrinsic off-diagonal of -1.
    # Use the known transform. Do not share the model covariance or its mode.
    prior = list(product((-1., 0., 1.), (0., .7), (1., 4.)))
    mu, phi, tau = np.asarray(prior).T

    def integrand(points):
        x = points[:, :1]
        y = points[:, 1:]
        a = expit(mu + x/np.sqrt(tau))
        b = expit(mu + (y*np.sqrt(1-phi**2) - phi*x)/np.sqrt(tau))
        mean = (3*a + 4*b)/7
        density = np.exp(-.5*(x*x+y*y))/(2*math.pi)
        likelihood = 3*a*(1-a)**2 * 4*b**3*(1-b)
        return ((density * likelihood)[:, :, None] *
                np.stack([np.ones_like(a), a, b, mean, a*a, b*b, mean*mean], axis=-1))

    result = cubature(integrand, [-9., -9.], [9., 9.], rule="gk15",
                      rtol=2e-10, atol=2e-13, max_subdivisions=3000)
    if result.status != "converged":
        raise ValueError("reference integral did not converge")
    parts = result.estimate
    total = parts[:, 0].sum()
    moments = parts.sum(axis=0) / total
    means = moments[1:4]
    return prior, parts[:, 0]/total, means, np.sqrt(moments[4:]-means**2)


class SpatialPosteriorTests(unittest.TestCase):
    def test_joint_reference_for_two_neighbours_and_their_parent(self):
        areas = [cell("a", 1, 3, parent_id="p"), cell("b", 3, 4, parent_id="p"),
                 cell("p", 4, 7, geography_level="SA2")]
        result = posterior.integrate_bym2(areas, {"a": ["b"], "b": ["a"]})
        prior, masses, means, deviations = direct_pair()
        # Cross-check the unshifted reference with a separate normal
        # density grid on [-10, 10] squared at spacing 1/16.
        np.testing.assert_allclose(means, [.471981308878, .614078710980, .553179824365],
                                   rtol=0, atol=1e-9)
        np.testing.assert_allclose(deviations, [.188034478085, .171933827203, .145210372219],
                                   rtol=0, atol=1e-9)
        actual = result["hyperparameters"]
        self.assertEqual([(p["intercept"], p["phi"], p["tau"]) for p in actual], prior)
        np.testing.assert_allclose([p["probability"] for p in actual], masses, rtol=0, atol=1e-8)
        rows = [result["areas"][key] for key in "abp"]
        np.testing.assert_allclose([r["mean"] for r in rows], means, rtol=0, atol=1e-8)
        np.testing.assert_allclose([r["sd"] for r in rows], deviations, rtol=0, atol=1e-8)
        self.assertEqual(rows[-1]["value_status"], "submitted_children_only")
        self.assertIn(result["quadrature_order"], (20, 32, 48, 64))
        self.assertLessEqual(result["quadrature_difference"], 1e-8)
        self.assertTrue(result["synthetic"])
        self.assertFalse(result["publication_authorised"])
        self.assertEqual(result["epistemic_class"], "modelled_scenario")
        self.assertEqual(result["track_11_causal_status"], "not_estimable")
        self.assertEqual(result["track_11_economic_status"], "not_estimable")
        self.assertIsNone(result["causal_effect"])

    def test_islands_are_dependent_through_the_shared_prior(self):
        areas = [cell(k, 1, 2, parent_id="p") for k in "ab"]
        result = posterior.integrate_bym2(areas, {})
        rows = result["areas"]
        for k in "abp":
            self.assertAlmostEqual(rows[k]["mean"], .5, places=11)
        self.assertAlmostEqual(rows["a"]["sd"], rows["b"]["sd"], places=12)
        # Conditional independence given the triple does not survive mixing.
        self.assertGreater(rows["p"]["sd"]**2, rows["a"]["sd"]**2 / 2)
        self.assertLess(rows["p"]["sd"], rows["a"]["sd"])
        self.assertAlmostEqual(rows["a"]["sd"], .195497321666, delta=1e-8)
        self.assertAlmostEqual(rows["p"]["sd"], .168565567700, delta=1e-8)
        masses = {(r["intercept"], r["phi"], r["tau"]): r["probability"]
                  for r in result["hyperparameters"]}
        self.assertEqual(len(masses), 12)
        self.assertAlmostEqual(sum(masses.values()), 1., places=12)
        for (mu, phi, tau), mass in masses.items():
            self.assertGreater(mass, 0.)
            self.assertAlmostEqual(mass, masses[mu, 0., tau], places=12)
            self.assertAlmostEqual(mass, masses[-mu, phi, tau], places=12)

    def test_path_complements_permutations_and_four_levels(self):
        areas = [cell("a", 0, 2, parent_id="p"), cell("b", 1, 5, parent_id="p"),
                 cell("c", 6, 6, parent_id="p"),
                 cell("p", 7, 13, geography_level="SA2", parent_id="q"),
                 cell("q", 7, 13, geography_level="SA3", parent_id="r"),
                 cell("r", 7, 13, geography_level="PHN")]
        edges = {"a": ["b"], "b": ["a", "c"], "c": ["b"]}
        original = posterior.integrate_bym2(areas, edges)
        reverse = {k: v[::-1] for k, v in reversed(edges.items())}
        self.assertEqual(original, posterior.integrate_bym2(areas[::-1], reverse))
        other = posterior.integrate_bym2(
            [dict(r, observed_count=r["population"] - r["observed_count"]) for r in areas], edges)
        rows = original["areas"]
        for k in "abcpqr":
            b = other["areas"][k]
            self.assertAlmostEqual(rows[k]["mean"] + b["mean"], 1., delta=1e-8)
            self.assertAlmostEqual(rows[k]["sd"], b["sd"], delta=1e-8)
        weighted = sum(r["population"] * rows[r["area_id"]]["mean"] for r in areas[:3]) / 13
        for k in "pqr":
            self.assertAlmostEqual(rows[k]["mean"], weighted, places=12)
            self.assertAlmostEqual(rows[k]["sd"], rows["p"]["sd"], places=12)

    def test_removing_a_held_neighbour_changes_neither_moments_nor_evidence(self):
        a = cell("a", 7, 12, parent_id="p")
        base = posterior.integrate_bym2([a], {})
        for hold in (dict(suppressed=True), dict(value_status="not_licensed"),
                     dict(value_status="missing"), dict(care_governed_stratum=True),
                     dict(public_promotion_hold=True), dict(care_public_promotion_hold=True)):
            with self.subTest(hold=hold):
                for count in (None, 0, 4):
                    b = cell("b", count, 4, parent_id="p", **hold)
                    held = posterior.integrate_bym2([a, b], {"a": ["b"], "b": ["a"]})
                    self.assertEqual(held["areas"]["a"], base["areas"]["a"])
                    self.assertEqual(held["hyperparameters"], base["hyperparameters"])
                    self.assertTrue(held["public_promotion_hold"])
                    for k in "bp":
                        self.assertIsNone(held["areas"][k]["mean"])
                        self.assertIsNone(held["areas"][k]["sd"])

    def test_no_likelihood_from_an_unavailable_sample_or_held_total(self):
        shared = [cell("a", 0, 2, parent_id="p"), cell("b", 1, 2, parent_id="p", suppressed=True),
                  cell("p", 1, 4, geography_level="SA2", parent_id="q")]
        for areas in (shared, [cell("x", 0, 0)], [cell("x", None, 8)],
                      [cell("x", 3, 9, geography_level="ILOC")],
                      [cell("x", 5, 8, geography_level="IARE")]):
            with self.subTest(areas=areas):
                fit = posterior.integrate_bym2(areas, {})
                self.assertTrue(fit["public_promotion_hold"])
                self.assertEqual(fit["hyperparameters"], [])
                self.assertIsNone(fit["quadrature_difference"])
                self.assertIsNone(fit["quadrature_order"])
                self.assertTrue(all(r["mean"] is r["sd"] is None for r in fit["areas"].values()))

    def test_island_estimates_are_identical_across_reporting_layouts(self):
        # A shared parent may become unavailable when another child is held.
        # The fitted leaf and the entire hyperparameter vector must be identical.
        for events, size in ((1, 2), (0, 4), (7, 12), (18, 20)):
            single = cell("a", events, size)
            linked = dict(single, parent_id="p")
            paths = [[linked],
                     [linked, cell("p", events, size, geography_level="SA2", parent_id="q")],
                     [linked, cell("b", None, None, value_status="suppressed", parent_id="p")]]
            base = posterior.integrate_bym2([single], {})
            for path in paths:
                with self.subTest(events=events, path=path):
                    other = posterior.integrate_bym2(path, {})
                    self.assertEqual(other["areas"]["a"], base["areas"]["a"])
                    self.assertEqual(other["hyperparameters"], base["hyperparameters"])
                    self.assertEqual(other["quadrature_order"], base["quadrature_order"])
                    for key, row in other["areas"].items():
                        if row["mean"] is not None:
                            self.assertEqual(row["mean"], base["areas"]["a"]["mean"])
                            self.assertEqual(row["sd"], base["areas"]["a"]["sd"])

    def test_only_a_declared_parent_can_have_a_vintage(self):
        child = cell("a", 1, 2, parent_id="p", vintage=2016)
        first = posterior.integrate_bym2([child], {})
        other = cell("x", None, None, geography_level="SA2", value_status="not_licensed", vintage=2021)
        held = posterior.integrate_bym2([other, child], {})
        self.assertEqual(held["areas"]["x"]["value_status"], "not_licensed")
        self.assertEqual(held["areas"]["x"]["geography_vintage"], "2021")
        self.assertEqual(held["areas"]["p"], first["areas"]["p"])
        self.assertIsNone(held["areas"]["p"]["geography_vintage"])
        self.assertEqual(held["hyperparameters"], first["hyperparameters"])
        parent = cell("p", 1, 2, geography_level="SA2", vintage=2021)
        declared = posterior.integrate_bym2([other, child, parent], {})
        self.assertEqual(declared["areas"]["p"], dict(first["areas"]["p"], geography_vintage="2021"))
        self.assertEqual(declared["areas"]["a"]["geography_vintage"], "2016")

    def test_reject_unmarked_out_of_scope_or_inconsistent_inputs(self):
        a = cell("a", 1, 2)
        unmarked = a.copy()
        del unmarked["synthetic"]
        chain = [cell(k, 1, 2) for k in "abcd"]
        edges = {"a": ["b"], "b": ["a", "c"], "c": ["b", "d"], "d": ["c"]}
        for areas, graph in [
            ([], {}), ([unmarked], {}), ([dict(a, synthetic=1)], {}), ([dict(a, synthetic=False)], {}),
            ([dict(a, epistemic_class="suppressed_held")], {}), ([dict(a, country_code="NZ")], {}),
            ([cell("x", 2, 21)], {}), ([cell("x", 1, 1.)], {}),
            ([cell("x", 2, 1)], {}), ([cell("x", True, 1)], {}),
            ([a, cell("b", 0, 3, geography_level="SA2")], {}),
            ([a, cell("b", 0, 3, vintage="2021")], {}),
            ([a, a], {}), ([a], {"a": ["a"]}), (chain, edges),
            ([cell(str(i), 0, 1) for i in range(13)], {}),
            ([cell(str(i), None, 1) for i in range(49)], {}),
            ([dict(a, parent_id="p"), cell("p", 0, 2, geography_level="SA2")], {}),
        ]:
            with self.subTest(count=len(areas), graph=graph), self.assertRaises(ValueError):
                posterior.integrate_bym2(areas, graph)

    def test_nonfinite_or_unconverged_moments_are_withheld(self):
        a = [cell("a", 1, 2)]
        with patch.object(posterior, "_moments", return_value=(np.array([np.nan]),)*3):
            with self.assertRaisesRegex(ValueError, "nonfinite"):
                posterior.integrate_bym2(a, {})
        with patch.object(posterior, "ORDERS", (12,)):
            with self.assertRaisesRegex(ValueError, "refinement"):
                posterior.integrate_bym2(a, {})

    def test_fixed_higher_order_regression_on_38_examples(self):
        # Use an additional order to catch gross refinement errors.
        # Only direct_pair is an independent numerical reference.
        rng = random.Random(5511)
        for i in range(38):
            cells = {}
            for k in "abc"[:1 + i % 3]:
                n = rng.choice([1, 3, 4, 10, 20])
                cells[k] = (rng.choice([0, n, rng.randrange(n+1)]), n)
            graph = {k: [m for m in cells if m != k and (abs(ord(m)-ord(k)) == 1 or i % 2)]
                     for k in cells}
            args = list(cells), graph, cells, np.eye(len(cells))
            with self.subTest(trial=i):
                a, b, c, order, _ = posterior._refine(*args)
                self.assertIn(order, (20, 32, 48, 64))
                self.assertLess(abs(sum(c) - 1.), 1e-12)
                self.assertTrue(np.all((a >= 0) & (a <= 1)))
                self.assertTrue(np.all((b >= 0) & (b <= .5)))
                for x, y in zip((a, b, c), posterior._moments(*args, 56), strict=True):
                    self.assertLess(float(np.max(np.abs(x - y))), 1e-8)


if __name__ == "__main__":
    unittest.main()
