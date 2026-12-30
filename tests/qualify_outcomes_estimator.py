#!/usr/bin/env python3
"""Offline numerical qualification of the pinned, external DiD implementation.

Run with the interpreter provisioned from requirements-outcomes.txt. This is an
opt-in estimator qualification, not a dependency of the lightweight contract CI.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import warnings

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import outcomes_estimator as bridge  # noqa: E402


def options(inference="analytical"):
    return {
        "control_group": "nevertreated",
        "anticipation": 0,
        "base_period": "universal",
        "bootstrap_iterations": 999,
        "seed": 20261215,
        "alpha": 0.05,
        "inference": inference,
    }


def tiny_panel(copies=1):
    rows = []
    for group, (cohort, values) in enumerate(
        [(0, [100, 110, 120, 130]), (2, [80, 90, 95, 102]), (3, [60, 70, 80, 83])]
    ):
        for copy_id in range(copies):
            unit = group * copies + copy_id + 1
            for time, value in enumerate(values):
                rows.append(dict(unit_id=unit, time=time, cohort=cohort,
                                 value=value, cluster_id=unit, weight=1.0))
    return {"schema_version": bridge.SCHEMA_VERSION, "rows": rows, "options": options()}


def cluster_shock(cluster, time):
    return math.sin((cluster + 1) * (time + 1) * 0.37) + 0.4 * math.cos(
        (cluster + 1) * (time + 1) * 0.19
    )


def large_panel(inference="analytical"):
    """120 units, 60 assignment clusters, 9 periods; matched untreated means.

    Each of three groups has 20 clusters containing two correlated units. The
    same set of cluster shocks across groups makes the known group mean ATT
    exact without pretending that the units' outcomes are noiseless.
    """
    rows = []
    for group, cohort in enumerate([0, 4, 6]):
        for cluster in range(20):
            for member in range(2):
                unit = group * 40 + cluster * 2 + member + 1
                for time in range(9):
                    effect = 0
                    if cohort and time >= cohort:
                        effect = (-5 if time == cohort else -8) if cohort == 4 else (
                            -7 if time == cohort else -9
                        )
                    value = 100 - 20 * group + 10 * time + cluster_shock(cluster, time)
                    value += 0.2 * member + effect
                    rows.append(dict(unit_id=unit, time=time, cohort=cohort,
                                     value=value, cluster_id=group * 20 + cluster + 1,
                                     weight=1.0))
    return {"schema_version": bridge.SCHEMA_VERSION, "rows": rows,
            "options": options(inference)}


def cell(result, cohort, time):
    return next(row for row in result["group_time"]
                if row["cohort"] == cohort and row["time"] == time)


def event(result, event_time):
    return next(row for row in result["dynamic"] if row["event_time"] == event_time)


class EstimatorQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = large_panel()
        cls.result = bridge.estimate(cls.panel)

    def test_tiny_arithmetic_is_only_numerical_qualification(self):
        import moderndid
        import pandas as pd

        # Five copies avoid the upstream minimum comparison-group guard. They
        # preserve the supplied three trajectories and are NOT independent
        # evidence or a production-inference qualification.
        panel = tiny_panel(copies=5)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = moderndid.att_gt(
                pd.DataFrame(panel["rows"]), yname="value", tname="time",
                idname="unit_id", gname="cohort", weightsname="weight",
                xformla="~1", est_method="dr", control_group="nevertreated",
                anticipation=0, base_period="universal", boot=False,
                cband=False, panel=True, allow_unbalanced_panel=False,
                random_state=20261215, n_jobs=1, backend="numpy",
            )
            dynamic = moderndid.aggte(fit, type="dynamic", boot=False, cband=False,
                                     na_rm=False, random_state=20261215)
        actual = {(int(g), int(t)): float(a)
                  for g, t, a in zip(fit.groups, fit.times, fit.att_gt)}
        for key, expected in {(2, 2): -5.0, (2, 3): -8.0, (3, 3): -7.0}.items():
            self.assertAlmostEqual(actual[key], expected, places=10)
        values = dict(zip(dynamic.event_times, dynamic.att_by_event))
        self.assertAlmostEqual(float(values[0]), -6.0, places=10)
        with self.assertRaises(bridge.EstimatorError):
            bridge.estimate(tiny_panel())
        with self.assertRaisesRegex(bridge.EstimatorError, "nonfinite|degenerate"):
            bridge.estimate(panel)

    def test_known_large_effects_and_real_cluster_support(self):
        result = self.result
        self.assertEqual(result["support"]["n_units"], 120)
        self.assertEqual(result["support"]["n_clusters"], 60)
        self.assertEqual(result["support"]["n_cohorts"], 2)
        for cohort, time, effect in [(4, 4, -5), (4, 5, -8), (6, 6, -7)]:
            row = cell(result, cohort, time)
            self.assertAlmostEqual(row["estimate"], effect, places=10)
            self.assertGreater(row["standard_error"], 0)
            self.assertLess(row["ci_low"], effect)
            self.assertGreater(row["ci_high"], effect)
            self.assertEqual(row["n_treated_units"], 40)
            self.assertEqual(row["n_treated_clusters"], 20)
            self.assertEqual(row["n_control_units"], 40)
            self.assertEqual(row["n_control_clusters"], 20)

    def test_independent_closed_form_cluster_variance(self):
        # Two sample DiD without covariates: cohort and control have the same
        # distribution of 20 independent cluster changes. The package uses an
        # asymptotic influence-function variance, without a t/df correction.
        changes = [cluster_shock(c, 4) - cluster_shock(c, 3) for c in range(20)]
        mean = sum(changes) / len(changes)
        expected_variance = 2 * sum((x - mean) ** 2 for x in changes) / 20 ** 2
        actual = cell(self.result, 4, 4)["standard_error"]
        self.assertAlmostEqual(actual, math.sqrt(expected_variance), places=10)

    def test_minimum_cluster_operating_characteristic_oracle(self):
        # This known-answer check does not assert nominal small-sample coverage.
        sys.path.insert(0, str(ROOT / "tests"))
        import qualify_outcomes_operating_characteristics as audit

        panel = audit.panel(10, 20261230)
        expected = audit.direct_oracle(panel)
        result = bridge.estimate(panel)
        for row in result["group_time"]:
            if row["estimate_status"] != "normalized_reference":
                self.assertAlmostEqual(row["estimate"], expected[row["time"]]["estimate"], places=9)
                self.assertAlmostEqual(row["standard_error"] ** 2, expected[row["time"]]["variance"], places=9)
        law = audit.exact_coverage(10)
        self.assertAlmostEqual(law["pointwise_analytical_coverage"], 0.9206017593572782, places=11)
        for n in (10, 20, 30, 50, 100):
            self.assertLess(audit.exact_coverage(n)["absolute_difference"], 1e-10)

    def test_units_are_not_independent_assignment_clusters(self):
        panel = copy.deepcopy(self.panel)
        for row in panel["rows"]:
            row["cluster_id"] = row["unit_id"]
        unclustered = bridge.estimate(panel)
        independent = cell(unclustered, 4, 4)
        clustered = cell(self.result, 4, 4)
        self.assertAlmostEqual(clustered["estimate"], independent["estimate"], places=12)
        self.assertAlmostEqual(clustered["standard_error"] / independent["standard_error"],
                               math.sqrt(2), places=10)

    def test_unequal_cluster_sizes_use_cluster_sums(self):
        panel = copy.deepcopy(self.panel)
        for group in range(3):
            extra = [dict(row, unit_id=121 + group) for row in panel["rows"]
                     if row["unit_id"] == group * 40 + 1]
            panel["rows"].extend(extra)
        result = bridge.estimate(panel)
        changes = [cluster_shock(c, 4) - cluster_shock(c, 3) for c in range(20)]
        mean = (3 * changes[0] + 2 * sum(changes[1:])) / 41
        expected_variance = 2 * (9 * (changes[0] - mean) ** 2 +
                                 4 * sum((x - mean) ** 2 for x in changes[1:])) / 41 ** 2
        self.assertEqual(result["support"]["n_units"], 123)
        self.assertEqual(result["support"]["n_clusters"], 60)
        self.assertAlmostEqual(cell(result, 4, 4)["standard_error"],
                               math.sqrt(expected_variance), places=10)

    def test_dynamic_composition_weights_and_reference(self):
        self.assertAlmostEqual(event(self.result, 0)["estimate"], -6.0, places=10)
        self.assertEqual([x["cohort"] for x in event(self.result, -6)["cohort_weights"]], [6])
        self.assertEqual([x["cohort"] for x in event(self.result, 3)["cohort_weights"]], [4])
        self.assertEqual([x["weight"] for x in event(self.result, 0)["cohort_weights"]], [0.5, 0.5])
        reference = event(self.result, -1)
        self.assertEqual(reference["estimate_status"], "normalized_reference")
        self.assertIsNone(reference["standard_error"])
        self.assertIsNone(reference["ci_low"])
        self.assertEqual(self.result["pretrend"]["status"], "unavailable_clustered_wald")
        self.assertIsNone(self.result["pretrend"]["p_value"])

    def test_weighted_aggregation_is_not_silently_equal_weighted(self):
        panel = copy.deepcopy(self.panel)
        for row in panel["rows"]:
            if row["cohort"] == 4:
                row["weight"] = 2.0
        weighted = bridge.estimate(panel)
        self.assertAlmostEqual(event(weighted, 0)["estimate"], -17 / 3, places=10)
        weights = event(weighted, 0)["cohort_weights"]
        self.assertAlmostEqual(weights[0]["weight"], 2 / 3, places=12)

    def test_not_yet_controls_and_anticipation_use_both_comparison_periods(self):
        panel = copy.deepcopy(self.panel)
        panel["options"]["control_group"] = "notyettreated"
        result = bridge.estimate(panel)
        self.assertEqual(cell(result, 4, 4)["n_control_units"], 80)
        self.assertEqual(cell(result, 4, 6)["n_control_units"], 40)
        self.assertEqual(cell(result, 6, 0)["n_control_units"], 40)
        panel["options"]["anticipation"] = 1
        result = bridge.estimate(panel)
        self.assertEqual(cell(result, 4, 5)["n_control_units"], 40)
        self.assertEqual(event(result, -2)["estimate_status"], "normalized_reference")

    def test_multiplier_bootstrap_is_reproducible(self):
        panel = large_panel("multiplier_bootstrap")
        first = bridge.estimate(panel)
        second = bridge.estimate(panel)
        self.assertEqual(first, second)
        self.assertEqual(first["interval_type"], "simultaneous_multiplier_bootstrap")
        self.assertGreater(cell(first, 4, 4)["standard_error"], 0)
        panel["options"]["seed"] += 1
        third = bridge.estimate(panel)
        self.assertNotEqual(cell(first, 4, 4)["standard_error"],
                            cell(third, 4, 4)["standard_error"])

    def test_no_control_and_altered_cohort_are_rejected(self):
        panel = copy.deepcopy(self.panel)
        panel["rows"] = [row for row in panel["rows"] if row["cohort"]]
        for rule in ["nevertreated", "notyettreated"]:
            panel["options"]["control_group"] = rule
            with self.assertRaises(bridge.EstimatorError):
                bridge.estimate(panel)
        panel = copy.deepcopy(self.panel)
        panel["rows"][0]["cohort"] = 4
        with self.assertRaisesRegex(bridge.EstimatorError, "cohort"):
            bridge.estimate(panel)

    def test_malformed_or_silently_dropped_inputs_are_rejected(self):
        mutations = [
            lambda p: p["rows"].append(copy.deepcopy(p["rows"][0])),
            lambda p: p["rows"].pop(),
            lambda p: p["rows"][0].update(value=float("nan")),
            lambda p: p["rows"][0].update(value=float("inf")),
            lambda p: p["rows"][0].update(weight=0),
            lambda p: p["rows"][0].update(weight=2),
            lambda p: p["rows"][0].update(unit_id=True),
            lambda p: p["rows"][0].update(cluster_id=999),
            lambda p: p["rows"][0].update(unregistered_covariate=1),
            lambda p: p["options"].update(base_period="varying"),
            lambda p: p["options"].update(alpha=1),
            lambda p: p["options"].update(unregistered_option=True),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                panel = copy.deepcopy(self.panel)
                mutate(panel)
                with self.assertRaises(bridge.EstimatorError):
                    bridge.estimate(panel)

    def test_nonfinite_upstream_output_is_rejected(self):
        import moderndid

        actual = moderndid.att_gt

        def corrupted(*args, **kwargs):
            result = actual(*args, **kwargs)
            standard_errors = result.se_gt.copy()
            standard_errors[0] = float("nan")
            return result._replace(se_gt=standard_errors)

        with patch("moderndid.att_gt", side_effect=corrupted):
            with self.assertRaisesRegex(bridge.EstimatorError, "nonfinite"):
                bridge.estimate(self.panel)

    def test_network_and_duplicate_json_keys_are_rejected(self):
        import socket

        with self.assertRaisesRegex(bridge.EstimatorError, "Network access"):
            socket.getaddrinfo("localhost", 80)
        with self.assertRaisesRegex(bridge.EstimatorError, "Duplicate JSON key"):
            bridge._unique_json_keys([("rows", []), ("rows", [])])

    def test_published_upstream_r_reference(self):
        """Independent rounded R results, not a claim that R ran here.

        Source: ModernDiD's saved r_staggered comparison, R did 2.5.1 /
        ModernDiD 0.3.1. Its first four R coefficients and SEs are published
        to six decimals. Qualify the installed 0.4.1 at that precision.
        """
        import moderndid

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = moderndid.att_gt(
                moderndid.load_mpdta(), yname="lemp", tname="year",
                idname="countyreal", gname="first.treat", xformla="~lpop",
                control_group="nevertreated", base_period="varying",
                est_method="dr", boot=False, cband=False, n_jobs=1,
                backend="numpy",
            )
        actual = {(int(g), int(t)): (float(a), float(s)) for g, t, a, s in
                  zip(fit.groups, fit.times, fit.att_gt, fit.se_gt)}
        reference = {
            (2004, 2004): (-0.014530, 0.022129),
            (2004, 2005): (-0.076422, 0.028671),
            (2004, 2006): (-0.140448, 0.035378),
            (2004, 2007): (-0.106904, 0.032886),
        }
        for key, expected in reference.items():
            for value, target in zip(actual[key], expected):
                self.assertLessEqual(abs(value - target), 0.50001e-6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--write-fixtures", type=Path)
    args = parser.parse_args()
    if args.write_fixtures:
        args.write_fixtures.mkdir(parents=True, exist_ok=True)
        for name, fixture in [("tiny", tiny_panel()), ("tiny_replicated", tiny_panel(5)),
                              ("clustered", large_panel()),
                              ("clustered_bootstrap", large_panel("multiplier_bootstrap"))]:
            (args.write_fixtures / f"{name}.json").write_text(
                json.dumps(fixture, sort_keys=True, indent=2, allow_nan=False) + "\n")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(EstimatorQualification)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if args.receipt:
        receipt = {
            "schema_version": "outcomes-estimator-qualification-1",
            "status": "passed" if result.wasSuccessful() else "failed",
            "tests_run": result.testsRun,
            "failures": [(str(test), error) for test, error in result.failures],
            "errors": [(str(test), error) for test, error in result.errors],
            "python": sys.version,
            "moderndid": importlib.metadata.version("moderndid"),
            "bridge_sha256": hashlib.sha256((ROOT / "tools/outcomes_estimator.py").read_bytes()).hexdigest(),
            "test_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "requirements_sha256": hashlib.sha256((ROOT / "requirements-outcomes.txt").read_bytes()).hexdigest(),
            "tiny_arithmetic": {"ATT_A_2": -5, "ATT_A_3": -8, "ATT_B_3": -7,
                                "event_zero": -6, "equal_copies_per_trajectory": 5,
                                "qualification": "arithmetic_only_not_production_inference"},
            "clustered_fixture": {"units": 120, "clusters": 60, "periods": 9,
                                  "treated_cohorts": [4, 6], "units_per_cluster": 2},
            "r_reference": {"kind": "published_saved_output_not_local_R_execution",
                            "url": "https://moderndid.readthedocs.io/en/stable/r_comparisons/r_staggered.html",
                            "reference_versions": {"moderndid": "0.3.1", "R": "4.3.3", "did": "2.5.1"},
                            "coefficients_and_standard_errors": 8, "absolute_tolerance": 0.50001e-6},
        }
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
