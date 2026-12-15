"""Independent numerical and rendering oracles for indoor report qualification.

All geometry examples below are exact synthetic rectangles in square metres.
Actual native outputs are checked separately by the qualification driver.
No repository production module is imported.
"""
from __future__ import annotations

from decimal import Decimal
import json
import math
from pathlib import Path
from statistics import NormalDist
import unittest

D = Decimal


def reference_score(samples):
    eligible = sum((D(str(w)) for w, _ in samples), D(0))
    evaluated = D(0)
    expected_adequate = D(0)
    for weight, probability in samples:
        weight = D(str(weight))
        if weight < 0:
            raise ValueError("Negative population weight")
        if probability is not None:
            probability = D(str(probability))
            if not 0 <= probability <= 1:
                raise ValueError("Probability outside reference domain")
            evaluated += weight
            expected_adequate += weight * probability
    return {"eligible": eligible, "evaluated": evaluated, "unevaluated": eligible - evaluated,
            "score": 100 * expected_adequate / evaluated if evaluated else None}


def rectangle_union_area(rectangles):
    # Analytic sweep over rectangle coordinates, independent of native GIS.
    for x0, y0, x1, y1 in rectangles:
        if not x0 < x1 or not y0 < y1:
            raise ValueError("Expected a positive rectangle")
    xs = sorted({x for x0, _, x1, _ in rectangles for x in (x0, x1)})
    area = D(0)
    for left, right in zip(xs, xs[1:]):
        bands = sorted((D(str(y0)), D(str(y1))) for x0, y0, x1, y1 in rectangles
                       if x0 < right and x1 > left)
        length = D(0)
        current = None
        for bottom, top in bands:
            if current is None:
                current = (bottom, top)
            elif bottom <= current[1]:
                current = (current[0], max(top, current[1]))
            else:
                length += current[1] - current[0]
                current = (bottom, top)
        if current is not None:
            length += current[1] - current[0]
        area += (D(str(right)) - D(str(left))) * length
    return area


def support(population, cell_area, union_area, complete, method):
    if population is None:
        return {"eligible": None, "evaluated": None, "unevaluated": None}
    population, cell_area, union_area = map(lambda v: D(str(v)), (population, cell_area, union_area))
    if population < 0 or cell_area <= 0 or not 0 <= union_area <= cell_area:
        raise ValueError("Invalid independent support example")
    if method == "areal":
        evaluated = population * union_area / cell_area
    elif method == "conditional":
        evaluated = population if complete and union_area > 0 else D(0)
    else:
        raise ValueError("Unknown allocation")
    return {"eligible": population, "evaluated": evaluated, "unevaluated": population - evaluated}


def full_or_partial(populations):
    known = sum((D(str(v)) for v in populations if v is not None), D(0))
    missing = sum(v is None for v in populations)
    return {"full": None if missing else known, "partial_known": known, "missing_count": missing}


def independent_entry_loss(coefficients, frequency, angle, probability):
    # Standard-library binary64 crosscheck of separately frozen 80-digit values.
    c = {key: float(value) for key, value in coefficients.items()}
    x = math.log10(frequency)
    z = NormalDist().inv_cdf(probability)
    a = c["r"] + c["s"] * x + c["t"] * x * x + 0.212 * abs(angle) + z * (c["u"] + c["v"] * x)
    b = c["w"] + c["x"] * x + z * (c["y"] + c["z"] * x)
    terms = [a * math.log(10) / 10, b * math.log(10) / 10, -3 * math.log(10) / 10]
    top = max(terms)
    return (top + math.log(sum(math.exp(term - top) for term in terms))) * 10 / math.log(10)


class P4IndependentOracles(unittest.TestCase):
    def test_synthetic_reference_56_and_conditional_80(self):
        self.assertEqual(reference_score([(60, 0.8), (40, 0.2)]),
                         {"eligible": D(100), "evaluated": D(100), "unevaluated": D(0), "score": D(56)})
        self.assertEqual(reference_score([(60, 0.8), (40, None)]),
                         {"eligible": D(100), "evaluated": D(60), "unevaluated": D(40), "score": D(80)})

    def test_zero_evaluated_has_no_score(self):
        self.assertIsNone(reference_score([(60, None), (40, None)])["score"])
        self.assertIsNone(reference_score([(0, 0.8)])["score"])

    def test_reference_domain_rejects_invalid_weight_probability(self):
        for samples in [[(-1, 0.8)], [(10, -0.1)], [(10, 1.1)]]:
            with self.assertRaises(ValueError):
                reference_score(samples)

    def test_disjoint_duplicate_overlap_union_is_not_raw_area_sum(self):
        first, second = (0, 0, 2, 10), (2, 0, 5, 10)
        self.assertEqual(rectangle_union_area([first, second]), 50)
        self.assertEqual(rectangle_union_area([first, second, first]), 50)
        self.assertEqual(rectangle_union_area([first, (1, 0, 4, 10)]), 40)

    def test_two_allocation_methods_conserve_same_population(self):
        self.assertEqual(support(100, 100, 50, True, "areal"),
                         {"eligible": D(100), "evaluated": D(50), "unevaluated": D(50)})
        self.assertEqual(support(100, 100, 50, True, "conditional"),
                         {"eligible": D(100), "evaluated": D(100), "unevaluated": D(0)})
        weights = [D(100) * D(area) / D(50) for area in (20, 30)]
        self.assertEqual(weights, [D(40), D(60)])

    def test_no_footprint_and_incomplete_domain_retain_mass(self):
        for method in ("areal", "conditional"):
            self.assertEqual(support(40, 100, 0, True, method)["unevaluated"], 40)
        self.assertEqual(support(100, 100, 20, False, "areal")["evaluated"], 20)
        self.assertEqual(support(100, 100, 20, False, "conditional")["evaluated"], 0)

    def test_partial_native_crosswalk_retains_uncovered_mass(self):
        cell_population = D(100) * D(".75")
        result = support(cell_population, 75, 20, True, "areal")
        self.assertEqual(result, {"eligible": D(75), "evaluated": D(20), "unevaluated": D(55)})
        self.assertEqual(D(100) - result["eligible"], 25)

    def test_missing_and_observed_zero_are_distinct(self):
        self.assertEqual(full_or_partial([100, None, 0]), {"full": None, "partial_known": D(100), "missing_count": 1})
        self.assertEqual(full_or_partial([0, 0]), {"full": D(0), "partial_known": D(0), "missing_count": 0})
        self.assertEqual(support(None, 100, 50, True, "areal"), {"eligible": None, "evaluated": None, "unevaluated": None})
        self.assertEqual(support(0, 100, 50, True, "areal")["evaluated"], 0)

    def test_positive_sliver_is_not_discarded(self):
        result = support(100, 100, D(".000001"), True, "areal")
        self.assertEqual(result["evaluated"], D(".000001"))
        self.assertEqual(result["unevaluated"], D("99.999999"))

    def test_exposure_bounds_include_unassessed_population(self):
        # Threshold is entry loss in dB, not clinical performance.
        units = [(60, 25, 35), (20, 10, 15)]
        threshold, unevaluated = 20, 20
        lower = sum(pop for pop, low, _ in units if low >= threshold)
        upper = sum(pop for pop, _, high in units if high >= threshold) + unevaluated
        self.assertEqual((lower, upper), (60, 80))

    def test_frozen_itu_vectors_with_independent_standard_library(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/indoor/entry-loss-oracles.json"
        source = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(source["model_cases"]), 22)
        for case in source["model_cases"]:
            with self.subTest(material=case["material_class"], frequency=case["frequency_ghz"],
                              angle=case["facade_elevation_angle_degrees"], probability=case["nonexceedance_probability"]):
                actual = independent_entry_loss(source["coefficients"][case["material_class"]],
                                                case["frequency_ghz"], case["facade_elevation_angle_degrees"],
                                                case["nonexceedance_probability"])
                self.assertLessEqual(abs(actual - float(case["entry_loss_db_decimal"])), case["absolute_tolerance_db"])

    def test_passive_html_rejects_active_elements_and_external_resources(self):
        import importlib.util
        import tempfile
        path = Path(__file__).resolve().parents[1] / "tools/qualify_indoor_report.py"
        spec = importlib.util.spec_from_file_location("indoor_qualification", path)
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        with tempfile.TemporaryDirectory() as directory:
            html = Path(directory) / "map.html"
            html.write_text('<html><p>&lt;svg onload=alert(1)&gt;</p><svg><path d="M0,0 L1,1 Z"/></svg></html>')
            driver.passive_html(html)
            for payload in ['<script>alert(1)</script>', '<svg onload="alert(1)">', '<img src="https://example.test/a.png">', '<style>@import url("https://example.test/a.css");</style>']:
                html.write_text(payload)
                with self.assertRaises(AssertionError):
                    driver.passive_html(html)


if __name__ == "__main__":
    unittest.main()
