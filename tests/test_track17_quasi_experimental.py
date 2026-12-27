# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for TRACK-17-PR-3 quasi-experimental & mars frontier."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import quasi_experimental_frontier as qef
from tests import verify_track17_pymars_interop as pymars_interop

EARTH_CONSTRUCTOR_PARAMS = frozenset(
    {
        "max_degree",
        "penalty",
        "max_terms",
        "minspan_alpha",
        "endspan_alpha",
        "minspan",
        "endspan",
        "allow_linear",
        "allow_missing",
        "feature_importance_type",
        "categorical_features",
    }
)


class Track17QuasiExperimentalTests(unittest.TestCase):
    def test_study04_predictions_span_all_eligible_designs_and_no_outcomes(self):
        from tests import verify_track20_mars as t

        points, models = t.study_panel()
        self.assertEqual(len(points), 201)
        self.assertEqual([p.access for p in points], [i/2 for i in range(201)])
        self.assertTrue(all(p.outcome is None and p.year == 3 for p in points))
        knots = ["linear", "d3", "d4", "d5", "d6", "d7",
                 "d34", "d35", "d36", "d37", "d45", "d46", "d47", "d56", "d57", "d67"]
        names = [k + "_" + choice for k in ("outer", "fold0", "fold1", "fold2", "fold3")
                 for choice in knots]
        self.assertEqual(list(models), names)
        self.assertEqual(t.study_control(points, models), t.STUDY_CONTROL)
        schema = json.loads(t.STUDY_SCHEMA.read_bytes())
        self.assertEqual(schema["properties"]["cases"]["const"], names)
        self.assertEqual(schema["properties"]["rows"]["const"], 201)
        self.assertEqual(models["outer_d5"].knots, (47,))
        self.assertEqual(models["fold0_d5"].knots, (48,))
        self.assertEqual(models["fold3_d5"].knots, (46,))
        for name, fit in models.items():
            with self.subTest(model=name):
                spec = t.study_export(fit, points[:1])
                self.assertEqual(set(spec), set(t.PREDICTIVE))
                self.assertEqual(set(spec["params"]), EARTH_CONSTRUCTOR_PARAMS)
                self.assertEqual(spec["metrics"]["rss"], float(fit.rss))
                self.assertEqual(spec["coefficients"], list(map(float, fit.coef)))
                self.assertTrue(all(b["gcv_score"] is b["rss_score"] is None
                                    for b in spec["basis_terms"]))

    def test_study04_refuses_unpinned_holds_and_changed_provider_outputs(self):
        from tests import verify_track20_mars as t

        points, models = t.study_panel()
        fit = models["outer_d34"]
        full = t.grouped.export(fit, points[:1])
        for key, value in {**{k: "changed" for k in t.HOLDS}, "synthetic": 1,
                           "empirical_admission": True, "care_approval": True,
                           "public_promotion_hold": False, "publication_authorised": True,
                           "mars_pinned_revision": "other", "estimation": "forward"}.items():
            with self.subTest(key=key), mock.patch.object(
                    t.grouped, "export", return_value={**full, key: value}), self.assertRaises(ValueError):
                t.study_export(fit, points[:1])
        src = t.study_export(fit, points)
        good = dict(src, module_version=None, basis_terms=[
            dict(v, gcv_score=0., rss_score=0.) for v in src["basis_terms"]])
        t.check_study_export(src, good)
        with self.assertRaises(ValueError):
            t.check_export(src, good)
        self.assertTrue(all(term["rss_score"] is term["gcv_score"] is None for term in src["basis_terms"]))
        with self.assertRaises(ValueError):
            t.check_study_export({**good}, good)
        for change in ({"module_version": "x"}, {"extra": True}, {"basis_terms": src["basis_terms"]},
                       {"coefficients": good["coefficients"][::-1]},
                       {"metrics": dict(good["metrics"], mse=0.)},
                       {"params": dict(good["params"], penalty=3.)},
                       {"feature_schema": dict(n_features=3, feature_names=["context", "access", "year"])}):
            with self.subTest(key=list(change)), self.assertRaises(ValueError):
                t.check_study_export(src, {**good, **change})
        for name, v in (("rss_score", 0), ("gcv_score", None), ("knot_val", 33.),
                        ("variable_idx", False), ("is_right_hinge", False)):
            terms = [*good["basis_terms"][:-1], dict(good["basis_terms"][-1], **{name: v})]
            with self.subTest(name=name), self.assertRaises(ValueError):
                t.check_study_export(src, dict(good, basis_terms=terms))

    def test_study04_prediction_changes_cannot_pass_the_round_trip(self):
        from tests import verify_track20_mars as t

        points, models = t.study_panel()
        fit = models["fold1_d57"]
        source = t.study_export(fit, points)
        returned = dict(source, module_version=None, basis_terms=[
            dict(v, gcv_score=0., rss_score=0.) for v in source["basis_terms"]])
        rows = [dict(access=float(p.access), context=float(p.context), year=float(p.year)) for p in points]
        numbers = [float(fit.predict(p)) for p in points]
        result = t.study_check(fit, points, rows, source, returned, numbers)
        for key in ("original", "reimported", "native", "pair"):
            self.assertLessEqual(result[key], 1e-9)
        for changed in (numbers[::-1], numbers[1:], numbers + numbers[:1],
                        *([*numbers[:-1], last] for last in (True, float("nan"), numbers[-1]+2e-9))):
            with self.subTest(n=len(changed)), self.assertRaises(ValueError):
                t.study_check(fit, points, rows, source, returned, changed)

    def test_mars_training_uses_withheld_interleaved_points_and_exact_hinges(self):
        from tests import verify_track20_mars as t

        rows = t.design()
        self.assertEqual([row["id"] for row in rows], list(range(129)))
        self.assertEqual([row["x0"] for row in rows], [(i - 64) / 32 for i in range(129)])
        self.assertEqual(list(t.KNOTS.values()), [-1.1875, -0.625, 0, 0.625, 1.25])
        for name, knot in t.KNOTS.items():
            truth = [4 + (3 if r["x0"] > knot else 2) * abs(r["x0"] - knot) for r in rows]
            self.assertEqual([r[name] for r in rows[::2]], truth[::2])
            self.assertEqual([r[name] for r in rows[1::2]], [None] * 64)
            spec = t.local_curve(rows, name)
            self.assertEqual(spec["cv_metrics"]["n_rows"], 65)
            self.assertEqual(spec["discovered_knots"], {"x0": [knot]})
            self.assertEqual(spec["track_11_causal_status"], "not_estimable")
            self.assertEqual(spec["track_11_economic_status"], "not_estimable")
            result = t.check_curve(spec, knot, truth)
            self.assertLessEqual(result["withheld_max_abs_error"], 1e-9)
            self.assertLessEqual(result["training_max_abs_error"], 1e-9)
            with self.assertRaises(ValueError):
                t.check_curve(spec, knot, [truth[0], -1, *truth[2:]])
            for key, bad in (("basis_terms", []), ("coefficients", [4., 2., 2.]),
                             ("feature_schema", {"n_features": True, "feature_names": ["x0"]}),
                             ("spec_version", "1.1"), ("model_type", "x")):
                with self.subTest(field=key), self.assertRaises(ValueError):
                    t.check_curve({**spec, key: bad}, knot, truth)
            for field, change in (("variable_idx", False), ("knot_val", knot + 1),
                                  ("is_right_hinge", 1), ("variable_name", "other")):
                bad = json.loads(json.dumps(spec))
                bad["basis_terms"][1][field] = change
                with self.subTest(term=field), self.assertRaises(ValueError):
                    t.check_curve(bad, knot, truth)

    def test_matched_reports_still_need_the_independent_fit_recipe(self):
        from tests import verify_track20_mars as t

        # The zero-knot curve has a known constant-only residual sum of squares.
        constant = t.qef._constant_term()
        hinge = dict(constant, kind="hinge", variable_idx=0, variable_name="x0",
                     parent1=constant, is_right_hinge=False, knot_val=0.,
                     rss_score=162.0913461538462, gcv_score=2.572250366210938)
        model = dict(spec_version="1.0", model_type="Earth", module_version=None,
                     categorical_imputer=None, feature_schema={"feature_names": ["x0"], "n_features": 1},
                     basis_terms=[constant, hinge, {**hinge, "is_right_hinge": True}],
                     coefficients=[4., 2., 3.], metrics={"rss": 0., "mse": 0., "gcv": 0.},
                     params={"allow_linear": False, "allow_missing": False, "categorical_features": [],
                             "endspan": 1, "endspan_alpha": 0., "feature_importance_type": None,
                             "max_degree": 1, "max_terms": 5, "minspan": 1, "minspan_alpha": 0.,
                             "penalty": 2.})
        t.check_fit_reports(model, model, 0.)
        for path, value in [
            (("params", "max_degree"), True), (("params", "max_terms"), 50),
            (("params", "allow_linear"), True), (("params", "minspan"), None),
            (("params", "penalty"), 100.), (("params", "penalty"), "None"),
            (("params", "claim"), False), (("metrics",), None), (("metrics", "rss"), -1.),
            (("metrics", "gcv"), 0), (("metrics", "mse"), "bogus"), (("metrics", "rss"), 1e-19),
            (("metrics", "extra"), 0.), (("coefficients", 0), 4),
            (("basis_terms", 0, "rss_score"), False), (("basis_terms", 2, "parent1", "gcv_score"), False),
            (("basis_terms", 1, "parent1"), None), (("basis_terms", 1, "gcv_score"), 0.),
            (("basis_terms", 2, "rss_score"), "delete"), (("basis_terms", 2, "x"), 0.),
        ]:
            other = json.loads(json.dumps(model))
            container = other
            for key in path[:-1]:
                container = container[key]
            if value == "delete":
                del container[path[-1]]
            else:
                container[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                t.check_fit_reports(other, other, 0.)

        # Compare the adjacent representable values bracketing each
        # exact decimal threshold, not a rounded product of floats.
        import math
        from fractions import Fraction

        underflow = {**model, "metrics": {"rss": math.ulp(0.), "mse": 0., "gcv": 0.}}
        with self.assertRaises(ValueError):
            t.check_fit_reports(underflow, underflow, 0.)

        for key in ("rss", "mse", "gcv"):
            bound = Fraction(65 if key == "rss" else 1, 10**18)
            low = float(bound)
            if low > bound:
                low = math.nextafter(low, 0.)
            high = math.nextafter(low, math.inf)
            self.assertTrue(low < bound < high)
            metrics = dict(rss=65e-18, mse=math.nextafter(1e-18, 0.), gcv=0.)
            low_report = {**model, "metrics": {**metrics, key: low}}
            high_report = {**model, "metrics": {**metrics, key: high}}
            t.check_fit_reports(low_report, low_report, 0.)
            with self.subTest(above=key), self.assertRaises(ValueError):
                t.check_fit_reports(high_report, high_report, 0.)

        outside = 4. + 1e-9
        inside = math.nextafter(outside, 4.)
        good = {**model, "coefficients": [inside, 2. - 1e-11, 3. - 1e-11]}
        bad = {**model, "coefficients": [outside, 2. - 1e-11, 3. - 1e-11]}
        for left, right in ((bad, good), (good, bad)):
            with self.assertRaises(ValueError):
                t.check_fit_reports(left, right, 0.)

    def test_training_request_requires_the_reviewed_table_even_if_relabelled(self):
        from tests import verify_track20_mars as t

        schema = json.loads(t.FIT_SCHEMA.read_bytes())
        self.assertEqual(schema["then"]["properties"]["ipc_sha256"],
                         {"const": "3f28441f1ae50573bacc6ec51f0729d1f52150c11c6a7473454fce3ab4b2c258"})
        self.assertEqual(schema["if"]["properties"], {"role": {"const": "request"}})

    def test_export_may_only_move_fitted_weights_and_scores_by_one_binary64_step(self):
        from math import inf, nan, nextafter
        from tests import verify_track20_mars as t

        adjacent = nextafter(1., inf)
        for key, template in (("coefficients", lambda v: [v]), ("metrics", lambda v: {"rss": v}),
                              ("basis_terms", lambda v: [{"gcv_score": v, "knot_val": 3.}])):
            old = {key: template(1.)}
            self.assertEqual(t.export_steps(old, old), 0)
            self.assertEqual(t.export_steps(old, {key: template(adjacent)}), 1)
            for value in (True, 1, None, nextafter(adjacent, inf), nan, inf):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    t.export_steps(old, {key: template(value)})
        for left, right in (({"params": {"penalty": 1.}}, {"params": {"penalty": adjacent}}),
                            ({"basis_terms": [{"knot_val": 1.}]}, {"basis_terms": [{"knot_val": adjacent}]}),
                            ({"metrics": {"mse": 1.}}, {"metrics": {"rss": 1.}}),
                            ({"coefficients": [3.]}, {"coefficients": [3., 2.]})):
            with self.subTest(left=left), self.assertRaises(ValueError):
                t.export_steps(left, right)

    def test_synthetic_transfer_has_an_independent_rational_oracle_and_retains_holds(self):
        from tests import verify_track20_mars as transfer

        rows, cases = transfer.panel()
        self.assertEqual(len(rows), 115)
        self.assertEqual(set(cases), {"fitted", "split", "interaction"})
        self.assertTrue(all(set(r) == set(transfer.FEATURES) for r in rows))
        for name, spec in cases.items():
            expected = transfer.oracle(spec, rows)
            self.assertEqual(len(expected), 115)
            transfer.compare(qef.predict_mars_model_spec(spec, rows), expected)
            for i, row in enumerate(rows):
                x, y = row["drive_time"], row["irsd"]
                if name == "interaction":
                    self.assertAlmostEqual(expected[i], 10 + .05 * max(0, x - 40) * max(0, 1000 - y))
                if name == "split":
                    self.assertAlmostEqual(expected[i], 4 + max(0, 40 - x) / 2 - max(0, x - 40) / 4)
            for key, bad in [("track_11_causal_status", "ok"), ("epistemic_class", "observed"),
                             ("empirical_design_accepted", True), ("icer", 0), ("emails_sent", False),
                             ("ecological_inference_caveat", False), ("mars_pinned_revision", "x"),
                             ("coefficients", [1]), ("feature_schema", {"feature_names": ["irsd"]})]:
                with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                    transfer.oracle({**spec, key: bad}, rows)

    def test_model_round_trip_rejects_substitution_and_invalid_prediction_vectors(self):
        from tests import verify_track20_mars as transfer

        rows, cases = transfer.panel()
        spec = cases["split"]
        returned = {**{k: spec[k] for k in transfer.PREDICTIVE}, "module_version": None}
        transfer.check_export(spec, returned)
        # Keep the complete shape while changing just one predictive value.
        for key, val in [("coefficients", [4., .5, -.5]), ("basis_terms", []),
                         ("spec_version", "1.1"), ("feature_schema", None),
                         ("module_version", "changed"), ("publication_authorised", True)]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                transfer.check_export(spec, {**returned, key: val})
        for key in returned:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                transfer.check_export(spec, {k: value for k, value in returned.items() if k != key})
        for v in ([], [2, 3], [float("nan")], [float("inf")], [True], [None], ["1"], [1.00001]):
            with self.assertRaises(ValueError):
                transfer.compare(v, [1.])
        self.assertEqual(transfer.compare([1.], [1.]), 0.)
        bad = json.loads(json.dumps(spec))
        bad["basis_terms"][1]["variable_idx"] = 1
        with self.assertRaises(ValueError):
            transfer.oracle(bad, rows)
        for invalid in (float("inf"), None, True, "1"):
            with self.assertRaises(ValueError):
                transfer.oracle(spec, [{**rows[0], "irsd": invalid}])
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            transfer.verify(Path(directory), Path(directory))

    def test_3g_shutdown_feasibility_pass_and_insufficient(self) -> None:
        bundle = qef.build_default_synthetic_bundle(seed=101)
        res = qef.assess_3g_shutdown_feasibility(bundle["panel_rows"])
        self.assertEqual(res["epistemic_class"], "exploratory_feasibility")
        self.assertEqual(res["verdict"], "candidate_for_design_review")
        self.assertEqual(res["blockers"], [])
        self.assertEqual(res["tpg_anticipation_start"], "2023-12")
        self.assertNotIn("2023-12", res["clean_pre_periods"])
        self.assertIn("2023-12", res["anticipation_window_periods"])
        self.assertEqual(
            res["shared_clean_pre_periods"],
            ["2023-07", "2023-08", "2023-09", "2023-10", "2023-11"],
        )
        self.assertEqual(res["shared_post_periods"], ["2024-11", "2024-12"])
        self.assertTrue(res["checks"]["shared_calendar_support_ok"])
        self.assertEqual(res["unsuppressed_sa3s"], 23)
        self.assertEqual(res["any_observed_sa3s"], 24)
        self.assertEqual(res["value_status_counts"]["suppressed"], 1)
        self.assertFalse(res["suppressed_coerced_to_zero"])
        self.assertEqual(res["track_11_causal_status"], "not_estimable")
        self.assertIsNone(res["causal_effect"])

        small_rows = [r for r in bundle["panel_rows"] if r["sa3_code"] < "30106"]
        fail_res = qef.assess_3g_shutdown_feasibility(small_rows)
        self.assertEqual(fail_res["verdict"], "insufficient_support")
        self.assertTrue(any("unsuppressed SA3s" in b for b in fail_res["blockers"]))

    def test_3g_shutdown_requires_observed_longitudinal_support(self) -> None:
        bundle = qef.build_default_synthetic_bundle(seed=102)
        suppressed_post_rows = []
        for row in bundle["panel_rows"]:
            if row["period"] > "2024-10":
                suppressed_post_rows.append(
                    {**row, "outcome_value": None, "value_status": "suppressed"}
                )
            else:
                suppressed_post_rows.append(dict(row))

        res = qef.assess_3g_shutdown_feasibility(suppressed_post_rows)
        self.assertEqual(res["verdict"], "insufficient_support")
        self.assertEqual(res["unsuppressed_sa3s"], 0)
        self.assertEqual(res["post_periods"], [])
        self.assertFalse(res["checks"]["post_periods_ok"])
        self.assertFalse(res["checks"]["independent_clusters_ok"])

        # High-exposure clusters observed only pre; low-exposure only post.
        split_rows = []
        for row in bundle["panel_rows"]:
            is_high = row["exposure_intensity"] >= 0.5
            is_post = row["period"] > "2024-10"
            if (is_high and is_post) or (not is_high and not is_post):
                split_rows.append(
                    {**row, "outcome_value": None, "value_status": "suppressed"}
                )
            else:
                split_rows.append(dict(row))

        split_res = qef.assess_3g_shutdown_feasibility(split_rows)
        self.assertEqual(split_res["verdict"], "insufficient_support")
        self.assertEqual(split_res["unsuppressed_sa3s"], 0)
        self.assertFalse(split_res["checks"]["independent_clusters_ok"])

    def test_3g_shutdown_excludes_december_2023_and_requires_shared_calendar(
        self,
    ) -> None:
        # Only Oct–Dec 2023 pre-periods: Dec 2023 overlaps TPG's 15 Dec 2023 start,
        # leaving only 2 clean pre-periods (< 3).
        dec_rows = []
        for i in range(24):
            sa3 = f"{30300 + i}"
            exp = 0.8 if i < 12 else 0.2
            for p in ("2023-10", "2023-11", "2023-12", "2024-11", "2024-12"):
                dec_rows.append(
                    {
                        "sa3_code": sa3,
                        "period": p,
                        "exposure_intensity": exp,
                        "outcome_value": 10.0 + exp,
                        "value_status": "observed",
                    }
                )
        dec_res = qef.assess_3g_shutdown_feasibility(dec_rows)
        self.assertEqual(dec_res["clean_pre_periods"], ["2023-10", "2023-11"])
        self.assertEqual(dec_res["anticipation_window_periods"], ["2023-12"])
        self.assertFalse(dec_res["checks"]["clean_pre_periods_ok"])
        self.assertEqual(dec_res["verdict"], "insufficient_support")

        # Disjoint calendar periods between high- and low-exposure SA3s:
        # every cluster meets per-cluster pre/post counts, yet zero shared periods exist.
        disjoint_rows = []
        for i in range(24):
            sa3 = f"{30400 + i}"
            is_high = i < 12
            exp = 0.8 if is_high else 0.2
            periods = (
                ("2023-06", "2023-07", "2023-08", "2024-11", "2024-12")
                if is_high
                else ("2023-09", "2023-10", "2023-11", "2025-01", "2025-02")
            )
            for p in periods:
                disjoint_rows.append(
                    {
                        "sa3_code": sa3,
                        "period": p,
                        "exposure_intensity": exp,
                        "outcome_value": 10.0 + exp,
                        "value_status": "observed",
                    }
                )
        disjoint_res = qef.assess_3g_shutdown_feasibility(disjoint_rows)
        self.assertEqual(disjoint_res["unsuppressed_sa3s"], 24)
        self.assertEqual(disjoint_res["shared_clean_pre_periods"], [])
        self.assertEqual(disjoint_res["shared_post_periods"], [])
        self.assertFalse(disjoint_res["checks"]["shared_calendar_support_ok"])
        self.assertFalse(disjoint_res["checks"]["clean_pre_periods_ok"])
        self.assertFalse(disjoint_res["checks"]["post_periods_ok"])
        self.assertEqual(disjoint_res["verdict"], "insufficient_support")

    def test_3g_shutdown_classifies_financial_year_full_intervals(self) -> None:
        fy_periods = [
            "2020-21",
            "2021-22",
            "2022-23",
            "2023-24",
            "2024-25",
            "2025-26",
        ]
        rows = []
        for i in range(24):
            sa3 = f"{30200 + i}"
            exp = 0.8 if i < 12 else 0.2
            for p in fy_periods:
                rows.append(
                    {
                        "sa3_code": sa3,
                        "period": p,
                        "exposure_intensity": exp,
                        "outcome_value": 10.0 + exp,
                        "value_status": "observed",
                    }
                )

        one_post = qef.assess_3g_shutdown_feasibility(rows)
        self.assertEqual(
            one_post["clean_pre_periods"], ["2020-21", "2021-22", "2022-23"]
        )
        self.assertEqual(
            one_post["anticipation_window_periods"], ["2023-24", "2024-25"]
        )
        self.assertEqual(one_post["post_periods"], ["2025-26"])
        self.assertFalse(one_post["checks"]["post_periods_ok"])
        self.assertEqual(one_post["verdict"], "insufficient_support")

        for i in range(24):
            sa3 = f"{30200 + i}"
            exp = 0.8 if i < 12 else 0.2
            rows.append(
                {
                    "sa3_code": sa3,
                    "period": "2026-27",
                    "exposure_intensity": exp,
                    "outcome_value": 10.0 + exp,
                    "value_status": "observed",
                }
            )
        two_post = qef.assess_3g_shutdown_feasibility(rows)
        self.assertEqual(two_post["post_periods"], ["2025-26", "2026-27"])
        self.assertTrue(two_post["checks"]["post_periods_ok"])
        self.assertEqual(two_post["verdict"], "candidate_for_design_review")

    def test_3g_shutdown_rejects_zero_coerced_suppression_and_care_null_receipt(
        self,
    ) -> None:
        bad_row = [
            {
                "sa3_code": "30101",
                "period": "2023-07",
                "exposure_intensity": 0.5,
                "outcome_value": 0.0,
                "value_status": "suppressed",
            }
        ]
        with self.assertRaisesRegex(ValueError, "never zero-coerced"):
            qef.assess_3g_shutdown_feasibility(bad_row)

        care_rows = [
            {
                "sa3_code": "30101",
                "period": "2023-07",
                "exposure_intensity": 0.8,
                "outcome_value": 10.0,
                "value_status": "observed",
                "geography_type": "ILOC",
            }
        ]
        held = qef.assess_3g_shutdown_feasibility(
            care_rows, care_governance_receipt={"receipt_id": None, "signed_by": None}
        )
        self.assertTrue(held["care_safeguards"]["first_nations_strata_present"])
        self.assertFalse(held["care_safeguards"]["care_governance_receipt_supplied"])
        self.assertTrue(held["care_safeguards"]["public_promotion_hold"])

        cleared = qef.assess_3g_shutdown_feasibility(
            care_rows,
            care_governance_receipt={
                "receipt_id": "care-syn-001",
                "signed_by": "synthetic-committee",
            },
        )
        self.assertFalse(cleared["care_safeguards"]["public_promotion_hold"])

    def test_incompatible_smoothness_is_an_empty_plugin_set(self):
        # Pre slopes 0 and -1/2 need curvature >= 1/2. Extrapolating
        # the terminal slope alone would otherwise suggest a valid set at 0.
        for se in [0., .1]:
            result = qef.compute_honest_did_bounds(
                [.5, .5], -.5, .1, se_pre=se, method="smoothness",
                m_grid=[0., .125, .5, 1.], post_horizon=1)
            self.assertEqual(result["breakdown_m_identified_set"], .5)
            self.assertEqual(result["breakdown_m_robust_ci"], 0. if se else .5)
            for bad in result["grid"][:2]:
                self.assertIs(bad["pre_trend_compatible_plug_in"], False)
                for field in ("identified_set_lb", "identified_set_ub", "excludes_zero_id_set"):
                    self.assertIsNone(bad[field])
                if not se:
                    for field in ("ci_lb", "ci_ub", "excludes_zero_ci"):
                        self.assertIsNone(bad[field])
                else:
                    self.assertLess(bad["ci_lb"], 0.)
                    self.assertGreater(bad["ci_ub"], 0.)
            first = result["grid"][2]
            self.assertTrue(first["pre_trend_compatible_plug_in"])
            self.assertEqual((first["identified_set_lb"], first["identified_set_ub"]), (-.5, .5))
            self.assertEqual(result["track_11_causal_status"], "not_estimable")
            self.assertIsNone(result["causal_effect"])
        bad = qef.compute_honest_did_bounds([.5, .5], 2., .1, se_pre=0.,
                                            method="smoothness", m_grid=[.25])
        self.assertIsNone(bad["max_m_summary"]["excludes_zero_id_set"])
        self.assertEqual(bad["breakdown_m_identified_set"], 2.5)

    def test_smoothness_preserves_close_grid_and_replayable_thresholds(self):
        import math
        for bound in (.5000004, .5, 4e-13):
            smaller = .5 if bound > .5 else math.nextafter(bound, 0.)
            for uncertainty in (0., .1):
                args = dict(pre_estimates=[bound, bound], post_estimate=-bound, se_post=.1,
                            se_pre=uncertainty, method="smoothness")
                doc = qef.compute_honest_did_bounds(**args, m_grid=[bound, smaller, bound])
                result = json.loads(json.dumps(doc, allow_nan=False))
                self.assertEqual([r["m"] for r in result["grid"]], [smaller, bound])
                self.assertIsNone(result["grid"][0]["identified_set_lb"])
                self.assertEqual(result["grid"][1], result["max_m_summary"])
                self.assertTrue(result["max_m_summary"]["pre_trend_compatible_plug_in"])
                self.assertEqual(result["max_abs_pre_second_diff"], bound)
                self.assertEqual(result["breakdown_m_identified_set"], bound)
                self.assertEqual(result["breakdown_m_robust_ci"], 0. if uncertainty else bound)
                for key, flag in (("identified_set", "id_set"), ("robust_ci", "ci")):
                    repeat = qef.compute_honest_did_bounds(**args, m_grid=[result["breakdown_m_" + key]])
                    self.assertIs(repeat["grid"][0]["excludes_zero_" + flag], False)

    def test_breakdown_at_nonterminating_or_subdecimal_ratios_replays(self):
        for method in ("smoothness", "relative_magnitudes"):
            for pre, post, h in (([-.2, -.1], 1.2, 2), ([.123456789], .71, 3),
                                 ([-.00000034], .00000171, 1)):
                args = dict(pre_estimates=pre, post_estimate=post, se_post=1e-8,
                            se_pre=0., method=method, post_horizon=h)
                result = qef.compute_honest_did_bounds(**args, m_grid=[0., 1.])
                for key, flag in (("identified_set", "id_set"), ("robust_ci", "ci")):
                    threshold = result["breakdown_m_" + key]
                    replay = qef.compute_honest_did_bounds(**args, m_grid=[threshold])
                    self.assertIs(replay["grid"][0]["excludes_zero_" + flag], False)

    def test_robust_threshold_also_needs_reportable_companion_endpoints(self):
        # The exact positive threshold is below the value at which two
        # distinct plug-in endpoints can be printed around this centre.
        args = dict(pre_estimates=[-.5, .125], post_estimate=.16448536269514716,
                    se_post=.1, se_pre=0., alpha=.1, method="relative_magnitudes")
        result = qef.compute_honest_did_bounds(**args, m_grid=[0., 1e-14])
        self.assertEqual([r["excludes_zero_ci"] for r in result["grid"]], [True, False])
        self.assertFalse(result["breakdown_m_robust_ci_open_at_zero"])
        threshold = result["breakdown_m_robust_ci"]
        self.assertGreater(threshold, 0.)
        self.assertLess(threshold, 1e-14)
        with self.assertRaisesRegex(ValueError, "reporting precision"):
            qef.compute_honest_did_bounds(**args, m_grid=[threshold])

    def test_confidence_boundary_cancellation_and_open_zero(self):
        # The post-only critical value applies at M=0. At M>0 the simultaneous
        # bound is wider, so the infimum admitting zero need not be attained.
        args = dict(pre_estimates=[0.], post_estimate=.21, se_post=.1, se_pre=.1,
                    method="relative_magnitudes")
        doc = qef.compute_honest_did_bounds(**args, m_grid=[0., 1e-12])
        self.assertEqual(doc["breakdown_m_robust_ci"], 0.)
        self.assertTrue(doc["breakdown_m_robust_ci_open_at_zero"])
        self.assertEqual([r["excludes_zero_ci"] for r in doc["grid"]], [True, False])
        args = dict(pre_estimates=[.3917944019402255, .16785457610123644],
                    post_estimate=-4.931377964973766, se_post=.7593509511407345,
                    se_pre=0., method="smoothness", post_horizon=3)
        limit = qef.compute_honest_did_bounds(**args, m_grid=[1.])["breakdown_m_robust_ci"]
        replay = qef.compute_honest_did_bounds(**args, m_grid=[limit])
        self.assertFalse(replay["breakdown_m_robust_ci_open_at_zero"])
        self.assertIs(replay["grid"][0]["excludes_zero_ci"], False)

    def test_decimal_inputs_either_side_of_one_float_curvature_are_distinct(self):
        import math

        for pre, lower in (([.1, .9999999999999999], 1.8999999999999997),
                           ([.20000000000000004, -.4], 1.),
                           ([math.nextafter(.1, 0.), .3], .5)):
            upper = math.nextafter(lower, math.inf)
            with self.subTest(pre=pre):
                doc = qef.compute_honest_did_bounds(
                    pre, -pre[-1], .1, se_pre=0., method="smoothness", m_grid=[lower, upper])
                self.assertEqual([r["pre_trend_compatible_plug_in"] for r in doc["grid"]], [False, True])
                for field in ("max_abs_pre_second_diff", "breakdown_m_identified_set", "breakdown_m_robust_ci"):
                    self.assertEqual(doc[field], upper)
        exact = qef.compute_honest_did_bounds(
            [.1, .3], -.3, .1, se_pre=0., method="smoothness", m_grid=[.5])
        self.assertTrue(exact["grid"][0]["pre_trend_compatible_plug_in"])
        self.assertEqual(exact["breakdown_m_identified_set"], .5)

    def test_decimal_boundary_includes_zero_for_both_restrictions(self):
        for method, pre, post, h, m in (("smoothness", [-.2, -.1], .3, 3, 0.),
                                        ("relative_magnitudes", [-.3, -.1], .2, 1, 1.),
                                        ("relative_magnitudes", [-.3, -.1], -.2, 1, 1.)):
            with self.subTest(method=method, post=post):
                doc = qef.compute_honest_did_bounds(pre, post, .1, se_pre=0.,
                                                   method=method, m_grid=[m], post_horizon=h)
                row = doc["grid"][0]
                self.assertIs(row["excludes_zero_id_set"], False)
                self.assertIn(0., (row["identified_set_lb"], row["identified_set_ub"]))
                self.assertEqual(doc["breakdown_m_identified_set"], m)

    def test_identified_set_oracles_and_null_refusals(self):
        from tests import verify_track20_bounds as checks

        parameters = checks.design()
        self.assertEqual(len(parameters), 96)
        self.assertEqual(len(set(map(checks.encode, parameters))), 96)
        flat = [[0., 0.], -1., 3, .5]
        self.assertEqual(checks.enumerate_bounds(["smoothness", *flat]), [-4., 2.])
        self.assertEqual(checks.enumerate_bounds(["relative_magnitudes", *flat]), [-1., -1.])
        bent = [[.5, .5], -.5, 1, .125]
        self.assertIsNone(checks.enumerate_bounds(["smoothness", *bent]))
        self.assertEqual(checks.enumerate_bounds(["relative_magnitudes", *bent]), [-.5625, -.4375])
        answers = [checks.enumerate_bounds(item) for item in parameters]
        summary = checks.compare(parameters, answers)
        self.assertEqual(summary["empty_sets"], sum(answer is None for answer in answers))
        self.assertGreater(summary["empty_sets"], 0)
        self.assertEqual(summary["max_abs_error"], 0.)
        i = answers.index(None)
        for wrong in ([0., 0.], [], [None, None]):
            with self.assertRaises(ValueError):
                checks.compare(parameters, answers[:i] + [wrong] + answers[i + 1:])
        j = next(i for i, answer in enumerate(answers) if answer is not None)
        for wrong in (None, ["0", "0"], [0., 0.], [False, 0.], [float("nan"), 0.],
                      [float("inf"), 0.], [0.], [9., -1.]):
            with self.assertRaises(ValueError):
                checks.compare(parameters, answers[:j] + [wrong] + answers[j + 1:])
        with self.assertRaises(ValueError):
            checks.compare(parameters, answers[1:])
        with self.assertRaises(ValueError):
            checks.compare(parameters[::-1], answers[::-1])
        original = qef.compute_honest_did_bounds
        for change in ({"causal_effect": 0}, {"track_11_causal_status": "ok"},
                       {"economic_model_accepted": True}, {"emails_sent": False},
                       {"epistemic_class": "observed"}):
            with mock.patch.object(qef, "compute_honest_did_bounds",
                                   side_effect=lambda *a, **k: {**original(*a, **k), **change}):
                with self.assertRaises(ValueError):
                    checks.compare(parameters, answers)

    def test_two_noisy_pre_periods_require_the_complete_held_design(self):
        import pyarrow as pa
        from jsonschema import Draft202012Validator
        from tests import verify_track20_bounds as bridge
        from tests.interop import flci

        data, header = bridge.request(noisy=True)
        schema = Draft202012Validator(json.loads(bridge.NOISY.read_bytes()))
        schema.validate(header)
        self.assertEqual(header["version"], 3)
        self.assertFalse(header["known_pre"])
        self.assertTrue(header["public_promotion_hold"])
        self.assertEqual(header["rows"], 21)
        rows = pa.ipc.open_file(pa.BufferReader(data)).read_all().to_pylist()
        self.assertEqual([list(r.values())[1:] for r in rows], flci.design())
        self.assertEqual([r["id"] for r in rows], list(range(21)))
        for key, value in (("post_se", 0), ("pre_se", 0), ("known_pre", True), ("confidence", 0.9),
                           ("public_promotion_hold", False), ("rows", 20), ("version", 2),
                           ("design_sha256", "0"*64), ("additional", None)):
            self.assertFalse(schema.is_valid({**header, key: value}))
        with self.assertRaises(ValueError):
            bridge.request(noisy=True, known_path=True)

    @staticmethod
    def _affine_answers():
        from tests.interop import flci

        answers = []
        for i, (_, pre, post, h, m, rho) in enumerate(flci.design()):
            u, radius = flci.optimum(m, rho)
            v = 1 - 2*u
            center = pre[0]*u + pre[1]*v + post
            answers.append(dict(id=i, first=u, last=v, effect=1., radius=radius,
                                lower=center-radius, upper=center+radius))
        return answers

    def test_noisy_pre_checks_local_holds_restriction_and_decisions(self):
        from tests.interop import flci

        answers = self._affine_answers()
        original = qef.compute_honest_did_bounds
        labels = dict(track_11_causal_status="accepted", track_11_economic_status="accepted",
                      empirical_design_accepted=0, economic_model_accepted=0, causal_effect=0.,
                      qaly_gain=0., icer=0., emails_sent=False, epistemic_class="observed",
                      method="relative_magnitudes", se_pre_used=0., post_horizon=True)
        changes = [(0., "result", key, value) for key, value in labels.items()] + [
            (0., "grid", "m", 999.), (0., "grid", "m", False),
            (0., "grid", "excludes_zero_id_set", False),
            (.25, "grid", "excludes_zero_id_set", False),
            (.5, "grid", "excludes_zero_id_set", True),
            (.5, "grid", "identified_set_lb", False), (0., "grid", "max_bias_ci", 1.),
            (0., "summary", "ci_ub", 7.)]
        for m, part, key, value in changes:
            def altered(*args, **kwargs):
                result = original(*args, **kwargs)
                if kwargs["se_pre"] == .125 and kwargs["m_grid"] == [m]:
                    if part == "result":
                        result[key] = value
                    elif part == "grid":
                        result["grid"][0][key] = value
                        result["max_m_summary"][key] = value
                    else:
                        result["max_m_summary"] = {**result["max_m_summary"], key: value}
                return result
            with self.subTest(m=m, part=part, key=key, value=value), \
                    mock.patch.object(qef, "compute_honest_did_bounds", side_effect=altered), \
                    self.assertRaises(ValueError):
                flci.compare(answers)

    def test_noisy_pre_uses_exact_wire_values_at_acceptance_boundaries(self):
        from tests.interop import flci

        answers = self._affine_answers()
        # Each exact error exceeds the limit even though cancellation in
        # binary64 arithmetic can move the comparison inside the boundary.
        for i, u, v, r, lo, hi in (
            (16, .5574729114915019, -.11494582398300383, .369026213991035,
             -.008394441738910519, .7296579862431596),
            (3, .2380072330487858, .5239855339024284, .348497103736103,
             .09200108800170059, .7889952954749065),
        ):
            corrupted = {**answers[i], "first": u, "last": v, "radius": r, "lower": lo, "upper": hi}
            with self.subTest(i=i), self.assertRaises(ValueError):
                flci.compare([*answers[:i], corrupted, *answers[i+1:]])

    def test_noisy_pre_binds_both_runs_to_one_source_inventory(self):
        from tests import verify_track20_bounds as c
        from tests.interop import flci

        shared = [c.LOCK, c.WORKER, Path(qef.__file__), Path(c.__file__)]

        def names(*paths):
            return {str(p.relative_to(ROOT)): c.digest(p.read_bytes()) for p in paths}

        known = dict(revision="a"*40, code_sha256=names(*shared, c.KNOWN),
                     scope="synthetic_sets_and_known_path_coverage", request={}, response={}, results={})
        extra = dict(known, code_sha256=names(*shared, Path(flci.__file__), c.NOISY),
                     scope="synthetic_fixed_length_intervals")
        joined = c.combine(known, extra)
        self.assertEqual(joined["code_sha256"], {**known["code_sha256"], **extra["code_sha256"]})
        self.assertEqual(len(known["code_sha256"]), 5)
        for key in extra["code_sha256"]:
            for value in (None, "a"*64):
                files = dict(extra["code_sha256"])
                if value is None:
                    del files[key]
                else:
                    files[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    c.combine(known, dict(extra, code_sha256=files))
        for changes in (dict(revision="b"*40), dict(scope=known["scope"]), dict(publication_authorised=True)):
            with self.assertRaises(ValueError):
                c.combine(known, dict(extra, **changes))

    def test_flci_compares_coefficients_and_coverage_without_equating_methods(self):
        from statistics import NormalDist
        from tests.interop import flci

        m, rho = 0., 0.
        u, radius = flci.optimum(m, rho)
        self.assertAlmostEqual(u, .4, places=13)
        self.assertAlmostEqual(radius, NormalDist().inv_cdf(.975)*(1.2**.5)/8, places=13)
        answers = self._affine_answers()
        summary = flci.compare(answers)
        self.assertEqual(summary["cases"], 21)
        self.assertTrue(summary["all_local_intervals_wider"])
        self.assertEqual(summary["empty_plugin_sets"], 12)
        self.assertGreater(summary["zero_decision_changes"], 0)
        self.assertGreaterEqual(summary["minimum_projected_coverage"], .95)
        self.assertLess(summary["max_projection_change"], 1e-6)
        self.assertFalse(summary["raw_coverage_certified"])
        self.assertEqual(summary["projection_denominator"], 1 << 32)
        for error in (-2e-10, 2e-10, 2e-9):
            altered = dict(answers[0])
            altered["last"] += error
            for key in ("lower", "upper"):
                altered[key] -= .125 * error
            if abs(error) > 1e-9:
                with self.assertRaises(ValueError):
                    flci.compare([altered, *answers[1:]])
            else:
                new = flci.compare([altered, *answers[1:]])
                self.assertGreater(new["max_provider_trend_residual"], 1e-10)
                self.assertEqual(new["minimum_projected_coverage"], summary["minimum_projected_coverage"])
        for bad in (answers[:-1], answers + answers[-1:], answers[::-1]):
            with self.assertRaises(ValueError):
                flci.compare(bad)
        for k in answers[0]:
            for value in (None, False, float("nan"), float("inf"), answers[0][k] + .02):
                with self.subTest(key=k), self.assertRaises(ValueError):
                    flci.compare([{**answers[0], k: value}, *answers[1:]])

    def test_noisy_pre_exchange_rejects_incomplete_and_unordered_answers(self):
        import pyarrow as pa
        from tests.interop import flci

        fields = pa.schema([pa.field("id", pa.uint32(), nullable=False)] + [
            pa.field(k, pa.float64(), nullable=False)
            for k in ("first", "last", "effect", "radius", "lower", "upper")])
        rows = []
        for i, (_, pre, post, _, m, rho) in enumerate(flci.design()):
            u, h = flci.optimum(m, rho)
            v = 1 - 2*u
            center = pre[0]*u + pre[1]*v + post
            rows.append(dict(id=i, first=u, last=v, effect=1., radius=h, lower=center-h, upper=center+h))
        table = pa.Table.from_pylist(rows, schema=fields)
        self.assertEqual(flci.read(table), flci.compare(rows))
        for bad in (table.slice(1), table.drop(["first"]), table.take(list(range(20, -1, -1))),
                    table.replace_schema_metadata({"unexpected":"1"}), pa.Table.from_pylist(rows),
                    table.set_column(3, "effect", pa.nulls(21, pa.float64()))):
            with self.assertRaises(ValueError):
                flci.read(bad)

    def test_known_pre_coverage_checks_each_folded_radius_and_local_interval(self):
        from statistics import NormalDist
        from tests import verify_track20_bounds as checks

        cases = checks.design()
        answers = [checks.enumerate_bounds(case) for case in cases]
        radii = []
        for pair in answers:
            if pair is None:
                radii.append(None)
                continue
            bias = (pair[1] - pair[0]) / 2
            law = NormalDist(bias, 0.125)
            lo, hi = 0., bias + 1.
            for _ in range(64):
                mid = (lo + hi) / 2
                if law.cdf(mid) - law.cdf(-mid) < 0.95:
                    lo = mid
                else:
                    hi = mid
            radii.append(hi)
        self.assertAlmostEqual(radii[0], 0.24499549806750675, places=13)
        result = checks.compare(cases, answers, radii=radii)["known_path"]
        self.assertEqual((result["matches"], result["strictly_conservative"], result["incompatible"]), (27, 54, 15))
        self.assertAlmostEqual(result["minimum_coverage"], .95, places=12)
        self.assertLessEqual(result["maximum_coverage"], .97500000001)
        for wrong in (None, 0., -radii[0], radii[0] + 1e-6, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                checks.compare(cases, answers, radii=[wrong, *radii[1:]])
        empty = radii.index(None)
        for bad in ([], radii[:-1], radii[::-1], radii[:empty] + [0.] + radii[empty+1:]):
            with self.assertRaises(ValueError):
                checks.compare(cases, answers, radii=bad)
        original = qef.compute_honest_did_bounds
        for key, value in (("ci_lb", -1.), ("ci_ub", None), ("ci_lb", True), ("excludes_zero_ci", False)):
            def alter(*args, **kwargs):
                output = original(*args, **kwargs)
                output["grid"][0][key] = value
                return output
            with mock.patch.object(qef, "compute_honest_did_bounds", side_effect=alter), self.assertRaises(ValueError):
                checks.compare(cases, answers, radii=radii)

    def test_bounds_interchange_requires_only_one_canonical_batch(self):
        import pyarrow as pa
        from tests import verify_track20_bounds as checks
        from tests.interop import bounds_worker

        def encode(table, mode):
            labels = {"public_promotion_hold": "false", "epistemic_class": "observed"}
            sink = pa.BufferOutputStream()
            with pa.ipc.new_file(sink, table.schema, metadata=labels if mode == "file" else None) as writer:
                if mode == "batch":
                    writer.write_batch(table.to_batches()[0], custom_metadata=labels)
                else:
                    writer.write_table(table, max_chunksize=17 if mode == "split" else None)
            return sink.getvalue().to_pybytes()

        for known, noisy in ((False, False), (True, False), (False, True)):
            request, _ = checks.request(known_path=known, noisy=noisy)
            fields = [pa.field("id", pa.uint32(), nullable=False),
                      pa.field("lower", pa.float64()), pa.field("upper", pa.float64())]
            if known:
                fields.append(pa.field("folded_radius", pa.float64()))
            if noisy:
                names = ("first", "last", "effect", "radius", "lower", "upper")
                fields = [fields[0]] + [pa.field(k, pa.float64(), nullable=False) for k in names]
                rows = [dict(id=i, **dict.fromkeys(names, 0.)) for i in range(21)]
            else:
                rows = [{"id": i} for i in range(96)]
            answers = pa.Table.from_pylist(rows, schema=pa.schema(fields))
            for read, raw in ((bounds_worker.read_file, request), (checks.read_file, encode(answers, ""))):
                original = pa.ipc.open_file(raw).read_all()
                self.assertTrue(read(raw).equals(original, check_metadata=True))
                extra = original.replace_schema_metadata({"release": "approved"})
                first = original.schema[0].with_metadata({"source": "observed"})
                field = original.set_column(0, first, original.column(0))
                for changed in (b"ignored?" + raw[8:], raw + b"suffix", encode(original, "file"),
                                encode(extra, ""), encode(field, ""),
                                encode(original, "batch"), encode(original, "split")):
                    with self.subTest(known=known, noisy=noisy, columns=original.column_names,
                                      digest=checks.digest(changed)), self.assertRaises(ValueError):
                        read(changed)

    def test_known_pre_exchange_has_a_separate_held_version(self):
        import pyarrow as pa
        from jsonschema import Draft202012Validator, ValidationError
        from tests import verify_track20_bounds as checks

        _, header = checks.request(known_path=True)
        self.assertEqual(header["version"], 2)
        spec = json.loads(checks.KNOWN.read_bytes())
        Draft202012Validator.check_schema(spec)
        validate = Draft202012Validator(spec).validate
        validate(header)
        for key, value in (("post_se", 0), ("known_pre", False), ("confidence", 0.9),
                           ("public_promotion_hold", False), ("version", 1), ("rows", 81),
                           ("response", "identified_only")):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                validate({**header, key: value})
        with self.assertRaises(ValidationError):
            validate(checks.request()[1])
        schema = pa.schema([pa.field("id", pa.uint32(), nullable=False), pa.field("lower", pa.float64()),
                            pa.field("upper", pa.float64()), pa.field("folded_radius", pa.float64())])
        table = pa.Table.from_pylist([{"id": i} for i in range(96)], schema=schema)
        self.assertEqual(checks.read_answers(table, known_path=True), ([None] * 96, [None] * 96))
        with self.assertRaises(ValueError):
            checks.read_answers(table)
        for invalid in (table.slice(1), table.remove_column(3), table.set_column(3, schema[3], pa.array([1.] * 96)),
                        table.replace_schema_metadata({"promotion": "true"})):
            with self.assertRaises(ValueError):
                checks.read_answers(invalid, known_path=True)

    def test_scenario_exchange_is_typed_ordered_and_held(self):
        import pyarrow as pa
        from jsonschema import Draft202012Validator, ValidationError
        from tests import verify_track20_bounds as checks
        schema = json.loads(checks.SCHEMA.read_bytes())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        raw, manifest = checks.request()
        validator.validate(manifest)
        self.assertEqual(manifest["ipc_sha256"], checks.digest(raw))
        self.assertIs(manifest["public_promotion_hold"], True)
        for key, val in (("request_sha256", "0" * 64), ("rows", 2), ("role", "response"),
                         ("public_promotion_hold", False), ("medallion_layer", "platinum")):
            with self.assertRaises(ValidationError):
                validator.validate({**manifest, key: val})
        table = pa.ipc.open_file(pa.BufferReader(raw)).read_all()
        self.assertEqual(table["id"].to_pylist(), list(range(96)))
        self.assertEqual(len(table), 96)
        valid = pa.Table.from_pylist([
            {"id": i, "lower": None, "upper": None} for i in range(96)
        ], schema=pa.schema([pa.field("id", pa.uint32(), nullable=False),
                             pa.field("lower", pa.float64()), pa.field("upper", pa.float64())]))
        self.assertEqual(checks.read_answers(valid), [None] * 96)
        for bad in (table, valid.slice(1), valid.take([0]*96), valid.select(["lower"]),
                    valid.replace_schema_metadata({"calibration": "empirical"}),
                    valid.set_column(2, "upper", pa.array([0.]*96))):
            with self.assertRaises(ValueError):
                checks.read_answers(bad)

    def test_honest_did_relative_magnitudes_and_smoothness(self) -> None:
        # Delta^RM: pre_path = [-0.2, 0.1, -0.05, 0.0] => max first diff = 0.3
        rm = qef.compute_honest_did_bounds(
            pre_estimates=[-0.2, 0.1, -0.05],
            post_estimate=0.9,
            se_post=0.15,
            m_grid=[2.0, 0.0, 1.0, 0.5],
            method="relative_magnitudes",
        )
        self.assertEqual(rm["epistemic_class"], "partial_id_bound")
        self.assertEqual(
            rm["inference_mode"], "conservative_bonferroni_simultaneous_bound"
        )
        self.assertTrue(rm["se_pre_assumed_equal_to_se_post"])
        self.assertAlmostEqual(rm["se_pre_used"], 0.15, places=6)
        self.assertGreater(
            rm["max_abs_pre_first_diff_upper"], rm["max_abs_pre_first_diff"]
        )
        self.assertEqual([r["m"] for r in rm["grid"]], [0.0, 0.5, 1.0, 2.0])
        self.assertEqual(rm["max_m_summary"]["m"], 2.0)
        self.assertAlmostEqual(rm["max_abs_pre_first_diff"], 0.3, places=6)
        self.assertAlmostEqual(rm["bias_scale"], 0.3, places=6)
        self.assertAlmostEqual(rm["breakdown_m_identified_set"], 3.0, places=5)
        widths = [r["identified_set_ub"] - r["identified_set_lb"] for r in rm["grid"]]
        self.assertEqual(widths, sorted(widths))
        ci_widths = [r["ci_ub"] - r["ci_lb"] for r in rm["grid"]]
        self.assertEqual(ci_widths, sorted(ci_widths))

        # Noisy zero pre-trend estimates with nonzero se_pre must still widen
        # relative_magnitudes robust CIs and prevent spurious exclusion of zero.
        noisy_zero_rm = qef.compute_honest_did_bounds(
            pre_estimates=[0.0, 0.0, 0.0],
            post_estimate=0.6,
            se_post=0.1,
            se_pre=0.25,
            m_grid=(0.0, 0.5, 1.0),
            method="relative_magnitudes",
        )
        self.assertEqual(noisy_zero_rm["max_abs_pre_first_diff"], 0.0)
        self.assertGreater(noisy_zero_rm["max_abs_pre_first_diff_upper"], 0.0)
        self.assertGreater(noisy_zero_rm["ci_bias_scale"], 0.0)
        self.assertTrue(noisy_zero_rm["grid"][0]["excludes_zero_ci"])
        self.assertFalse(noisy_zero_rm["grid"][2]["excludes_zero_ci"])
        self.assertIsNotNone(noisy_zero_rm["breakdown_m_robust_ci"])
        self.assertLess(noisy_zero_rm["breakdown_m_robust_ci"], 1.0)

        # Explicit se_pre=0.0 yields conditional known-pre-trend bounds strictly
        # narrower at m > 0 than positive se_pre.
        known_pre_rm = qef.compute_honest_did_bounds(
            pre_estimates=[-0.2, 0.1, -0.05],
            post_estimate=0.9,
            se_post=0.15,
            se_pre=0.0,
            m_grid=(0.0, 1.0),
            method="relative_magnitudes",
        )
        self.assertEqual(
            known_pre_rm["inference_mode"], "conditional_known_pre_trend_bound"
        )
        self.assertLess(
            known_pre_rm["grid"][1]["ci_ub"] - known_pre_rm["grid"][1]["ci_lb"],
            rm["grid"][2]["ci_ub"] - rm["grid"][2]["ci_lb"],
        )

        # Delta^SD: pure linear differential pre-trend with zero true effect.
        # pre_path = [-1.0, -0.5, 0.0] => slope = +0.5 => h=1 linear bias = +0.5.
        lin_trend = qef.compute_honest_did_bounds(
            pre_estimates=[-1.0, -0.5],
            post_estimate=0.5,
            se_post=0.1,
            m_grid=(0.0, 0.25, 0.5),
            method="smoothness",
            post_horizon=1,
        )
        self.assertAlmostEqual(lin_trend["terminal_pre_slope"], 0.5, places=6)
        self.assertAlmostEqual(lin_trend["linear_extrapolated_bias"], 0.5, places=6)
        self.assertAlmostEqual(lin_trend["adjusted_point_estimate"], 0.0, places=6)
        self.assertAlmostEqual(lin_trend["bias_scale"], 1.0, places=6)
        self.assertAlmostEqual(lin_trend["max_abs_pre_second_diff"], 0.0, places=6)
        self.assertTrue(lin_trend["se_pre_assumed_equal_to_se_post"])
        self.assertAlmostEqual(lin_trend["se_effective"], 0.2, places=6)
        m0 = lin_trend["grid"][0]
        self.assertEqual(m0["identified_set_lb"], 0.0)
        self.assertEqual(m0["identified_set_ub"], 0.0)
        self.assertFalse(m0["excludes_zero_id_set"])
        self.assertFalse(m0["excludes_zero_ci"])
        self.assertEqual(lin_trend["breakdown_m_identified_set"], 0.0)
        self.assertEqual(lin_trend["breakdown_m_robust_ci"], 0.0)

        # Delta^SD at horizon h=2: bias_scale = h*(h+1)/2 = 3.0, linear bias = 0.2.
        sd_h2 = qef.compute_honest_did_bounds(
            pre_estimates=[-0.2, -0.1],
            post_estimate=1.2,
            se_post=0.1,
            se_pre=0.0,
            m_grid=(0.0, 0.5, 1.0),
            method="smoothness",
            post_horizon=2,
        )
        self.assertAlmostEqual(sd_h2["linear_extrapolated_bias"], 0.2, places=6)
        self.assertAlmostEqual(sd_h2["adjusted_point_estimate"], 1.0, places=6)
        self.assertAlmostEqual(sd_h2["bias_scale"], 3.0, places=6)
        self.assertAlmostEqual(sd_h2["breakdown_m_identified_set"], 1.0 / 3.0, places=5)
        self.assertTrue(sd_h2["grid"][0]["excludes_zero_id_set"])
        self.assertFalse(sd_h2["grid"][1]["excludes_zero_id_set"])

    def test_manski_bounds_suppression_widening_and_mtr_mts(self) -> None:
        clean = qef.compute_manski_bounds(
            12.0, 10.0, treated_share=0.5, y_min=0.0, y_max=20.0
        )
        noisy = qef.compute_manski_bounds(
            12.0,
            10.0,
            treated_share=0.5,
            y_min=0.0,
            y_max=20.0,
            p_missing_treated=0.2,
            p_missing_control=0.1,
        )
        self.assertEqual(clean["epistemic_class"], "partial_id_bound")
        self.assertGreater(noisy["worst_case_width"], clean["worst_case_width"])

        mtr = qef.compute_manski_bounds(
            12.0,
            10.0,
            treated_share=0.5,
            y_min=0.0,
            y_max=20.0,
            assume_mtr="nonnegative",
            assume_mts=True,
        )
        self.assertGreaterEqual(mtr["tightened_bounds"][0], 0.0)
        self.assertLessEqual(mtr["tightened_bounds"][0], mtr["tightened_bounds"][1])
        self.assertLess(mtr["tightened_width"], clean["worst_case_width"])

        with self.assertRaisesRegex(ValueError, "y_min must be < y_max"):
            qef.compute_manski_bounds(1.0, 1.0, treated_share=0.5, y_min=5.0, y_max=5.0)

    def test_honest_did_refuses_overflow_underflow_and_collapsed_intervals(self):
        for pre, post, se, grid, error in (
            (1e308, 0., .1, 2., "unrepresentable"),
            (.1, .1, .01, 5e-324, "underflow"),
            (.1, 1., .01, 1e-20, "reporting precision"),
            (1., 1., 1e-18, 0., "reporting precision"),
        ):
            with self.subTest(pre=pre, grid=grid), self.assertRaisesRegex(ValueError, error):
                qef.compute_honest_did_bounds([pre], post, se, se_pre=0.,
                                               method="relative_magnitudes", m_grid=[grid])
        zero = qef.compute_honest_did_bounds([1.], 1., .1, se_pre=0., m_grid=[0.])
        row = zero["grid"][0]
        self.assertEqual(row["identified_set_lb"], row["identified_set_ub"])
        self.assertLess(row["ci_lb"], row["ci_ub"])

    def test_manski_cli_preserves_constraints_and_refuses_contradictions(self):
        example = qef.build_default_synthetic_bundle()
        base = dict(y_treated_obs=.5, y_control_obs=.5, y_min=0, y_max=1, treated_share=.5,
                    assume_mtr="nonnegative", assume_mts=True)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            path = folder / "input.json"
            command = [sys.executable, "-I", "-B", str(Path(qef.__file__).resolve()),
                       "--offline", "--input", str(path)]
            for n, changed in enumerate((
                    {}, {"y_treated_obs": .4, "assume_mtr": "nonpositive"},
                    {"y_treated_obs": .7, "p_missing_control": .1, "assume_mts": False},
                    {"y_control_obs": .5000000000001}, {"assume_mts": 1},
                    {"assume_mtr": True}, {"assume_mtr": "decreasing"},
                    {"assume_mst": True})):
                case = {**base, **changed}
                path.write_text(json.dumps({**example, "manski": case}))
                output = folder / f"result{n}.json"
                proc = subprocess.run([*command, "--output", str(output)], text=True, capture_output=True)
                with self.subTest(change=changed):
                    if n < 3:
                        self.assertEqual(proc.returncode, 0, proc.stderr)
                        payload = json.loads(output.read_bytes())
                        self.assertEqual(payload["manski_bounds"], qef.compute_manski_bounds(**case))
                        self.assertEqual(payload["track_11_causal_status"], "not_estimable")
                        self.assertIsNone(payload["causal_effect"])
                    else:
                        self.assertEqual(proc.returncode, 2, proc.stderr)
                        self.assertNotIn("Traceback", proc.stderr)
                        self.assertFalse(output.exists())

    def test_decimal_readback_refuses_to_merge_distinct_input_numbers(self):
        for token in ("0.50000000000000001", "9007199254740993.0", "1e-400", "1e+400"):
            with self.subTest(token=token), self.assertRaisesRegex(ValueError, "precision|range"):
                qef._strict_json_loads(('{"y_control_obs":' + token + '}').encode())
        self.assertEqual(qef._strict_json_loads(b"[1.0e-1, 0.5000, -0.0]"), [.1, .5, 0.])

    def test_manski_does_not_turn_a_small_contradiction_into_a_zero_effect(self):
        for gap in (1e-13, 1e-10, .01):
            with self.subTest(gap=gap), self.assertRaisesRegex(ValueError, "incompatible"):
                qef.compute_manski_bounds(.5, .5 + gap, treated_share=.5,
                                          y_min=0, y_max=1, assume_mts=True, assume_mtr="nonnegative")
        exact = qef.compute_manski_bounds(
            .5, .5, treated_share=.3, y_min=0., y_max=1., assume_mts=True, assume_mtr="nonnegative")
        self.assertEqual(exact["tightened_bounds"], [0., 0.])
        partial = qef.compute_manski_bounds(
            .5000000000001, .5, treated_share=.3, y_min=0., y_max=1.,
            assume_mts=True, assume_mtr="nonnegative")
        self.assertEqual(partial["tightened_bounds"], [0., 1e-13])
        self.assertEqual(partial["tightened_width"], 1e-13)

    def test_manski_preserves_suppression_and_positive_support_under_translation(self):
        for shift in (0, 1_000_000_000, -1_000_000_000):
            bounds = qef.compute_manski_bounds(
                shift + .25, shift + .375, treated_share=.2000000005,
                y_min=shift, y_max=shift + 1, p_missing_treated=.2, p_missing_control=.1,
                assume_mts=True, assume_mtr="nonnegative")
            self.assertEqual(bounds["treated_share"], .2000000005)
            self.assertEqual(bounds["tightened_bounds"], [0., .0625])
            self.assertEqual(bounds["missingness_shares"], {"treated": .2, "control": .1})
            self.assertFalse(bounds["suppressed_coerced_to_zero"])
            self.assertIsNone(bounds["causal_effect"])
            self.assertEqual(bounds["track_11_economic_status"], "not_estimable")
        for invalid in (False, [], {}, 1, "positive", "nonpositive "):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                qef.compute_manski_bounds(.5, .5, treated_share=.3, y_min=0., y_max=1., assume_mtr=invalid)

    def test_manski_matches_the_vertices_of_the_four_conditional_means(self):
        from fractions import Fraction
        from itertools import product

        # Order constraints equate two means or place a mean at a support
        # endpoint. Every vertex therefore uses one of these six levels.
        count = 0
        impossible = 0
        for treated, control, miss1, miss0, share in product(
                (-2, 1, 4), (-2, 1, 4), (0, .25), (0, .5), (.25, .75)):
            p = Fraction(share)
            def support(obs, missing):
                return [(1 - Fraction(missing)) * obs + Fraction(missing) * y for y in (-2, 4)]
            s1, s0 = support(treated, miss1), support(control, miss0)
            levels = sorted({-2, 4, *s1, *s0})
            table = []
            for a, b, c, d in product(levels, repeat=4):
                if s1[0] <= a <= s1[1] and s0[0] <= b <= s0[1]:
                    table.append((p * (a - d) + (1 - p) * (c - b),
                                  a >= c and d >= b, a >= d and c >= b, a <= d and c <= b))
            effects = [row[0] for row in table]
            worst = [float(min(effects)), float(max(effects))]
            for mtr, mts in product((None, "nonnegative", "nonpositive"), (False, True)):
                count += 1
                kwargs = dict(treated_share=share, y_min=-2, y_max=4, p_missing_treated=miss1,
                              p_missing_control=miss0, assume_mtr=mtr, assume_mts=mts)
                values = [y for y, selected, high, low in table
                          if (not mts or selected) and (mtr is None or (high if mtr == "nonnegative" else low))]
                if not values:
                    with self.assertRaisesRegex(ValueError, "incompatible"):
                        qef.compute_manski_bounds(treated, control, **kwargs)
                    impossible += 1
                    continue
                doc = qef.compute_manski_bounds(treated, control, **kwargs)
                self.assertEqual(doc["worst_case_bounds"], worst)
                self.assertEqual(doc["tightened_bounds"], [float(min(values)), float(max(values))])
                self.assertEqual(doc["tightened_width"], float(max(values) - min(values)))
                self.assertEqual(doc["track_11_causal_status"], "not_estimable")
                self.assertIsNone(doc["causal_effect"])
        self.assertEqual(count, 432)
        self.assertGreater(impossible, 0)

    def test_bounds_preserve_integer_identity_and_refuse_unrepresentable_results(self):
        for value in (2 ** 53 + 1, 2 ** 60, 10 ** 401):
            with self.subTest(value=value), self.assertRaises(ValueError):
                qef.compute_manski_bounds(value, value, treated_share=.5, y_min=0, y_max=value,
                                          assume_mts=True, assume_mtr="nonnegative")
            with self.subTest(pre=value), self.assertRaises(ValueError):
                qef.compute_honest_did_bounds([value], 0., .1)
        with self.assertRaisesRegex(ValueError, "unrepresentable"):
            qef.compute_manski_bounds(0., 0., treated_share=.5, y_min=-1e308, y_max=1e308)

    def test_reversible_did_scoping_contract(self) -> None:
        scope = qef.scope_reversible_did_extension()
        self.assertEqual(scope["existing_bridge"], "tools/outcomes_estimator.py")
        self.assertFalse(scope["existing_bridge_modified"])
        self.assertEqual(scope["track_11_causal_status"], "not_estimable")
        names = {e["name"] for e in scope["proposed_estimators"]}
        self.assertIn("de_chaisemartin_dhaultfoeuille_did_m", names)
        self.assertIn("de_chaisemartin_dhaultfoeuille_did_l", names)

    def test_mars_cv_knot_discovery_and_pymars_portable_spec_roundtrip(self) -> None:
        bundle = qef.build_default_synthetic_bundle(seed=7)
        fit = qef.fit_mars_digital_cliff(bundle["mars_rows"], k_folds=5, seed=7)
        self.assertEqual(fit["epistemic_class"], "modelled_scenario")
        self.assertTrue(fit["ecological_inference_caveat"])
        self.assertIn("drive_time", fit["discovered_knots"])
        self.assertLess(
            fit["cv_metrics"]["mars_cv_rmse"], fit["cv_metrics"]["linear_cv_rmse"]
        )

        spec = qef.export_mars_model_spec(fit)
        self.assertEqual(spec["spec_version"], "1.0")
        self.assertEqual(spec["model_type"], "Earth")
        self.assertEqual(spec["mars_pinned_revision"], qef.MARS_PINNED_REVISION)
        self.assertEqual(set(spec["params"]), EARTH_CONSTRUCTOR_PARAMS)
        self.assertIn("metrics", spec)
        for term in spec["basis_terms"]:
            self.assertIn("kind", term)
            self.assertNotIn("type", term)
            if term["kind"] == "hinge":
                self.assertIsInstance(term["variable_idx"], int)
                self.assertIsInstance(term["knot_val"], float)
                self.assertIsInstance(term["is_right_hinge"], bool)
            elif term["kind"] == "interaction":
                self.assertIsInstance(term["parent1"], dict)
                self.assertIsInstance(term["parent2"], dict)

        loaded = json.loads(json.dumps(spec))
        sample_rows = bundle["mars_rows"][:5]
        preds_a = qef.predict_mars_model_spec(spec, sample_rows)
        preds_b = qef.predict_mars_model_spec(loaded, sample_rows)
        self.assertEqual(preds_a, preds_b)

        with self.assertRaisesRegex(ValueError, "unsupported model spec version"):
            qef.predict_mars_model_spec({**spec, "spec_version": "2.0"}, sample_rows)

        # Legacy non-pymars terms using 'type' instead of 'kind' must be rejected.
        bad_terms_spec = {
            **spec,
            "basis_terms": [{"type": "constant"}],
            "coefficients": [1.0],
        }
        with self.assertRaisesRegex(ValueError, "missing a valid 'kind' field"):
            qef.predict_mars_model_spec(bad_terms_spec, sample_rows)

        # Verify explicit degree-2 interaction term roundtrip in pymars schema.
        inter_spec = {
            **loaded,
            "basis_terms": [
                qef._constant_term(),
                qef._interaction_term(
                    qef._hinge_term(0, "drive_time", 40.0, True),
                    qef._hinge_term(1, "irsd", 1000.0, False),
                ),
            ],
            "coefficients": [10.0, 0.05],
        }
        inter_preds = qef.predict_mars_model_spec(inter_spec, sample_rows)
        self.assertEqual(len(inter_preds), len(sample_rows))

    def test_pymars_interop_driver_fails_when_dependencies_missing(self) -> None:
        # Missing pymars/numpy must remain an explicit failure (AGENTS.md),
        # never a silently passing check.
        with mock.patch.dict(
            sys.modules,
            {
                "pymars": None,
                "pymars._model_spec": None,
                "pymars.earth": None,
            },
        ):
            with self.assertRaisesRegex(
                RuntimeError, "requires both 'numpy' and 'pymars'"
            ):
                pymars_interop.verify_pymars_interoperability()
            self.assertEqual(pymars_interop.main(), 1)

    def test_offline_cli_synthetic_labels_and_symlink_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_path = base / "out.json"
            model_path = base / "model.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/quasi_experimental_frontier.py"),
                    "--offline",
                    "--output",
                    str(out_path),
                    "--model-export",
                    str(model_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["synthetic_demonstration"])
            self.assertEqual(
                payload["data_origin"], "synthetic_benchmark_not_empirical_au_data"
            )
            self.assertEqual(payload["track_11_causal_status"], "not_estimable")
            self.assertIsNone(payload["causal_effect"])
            self.assertIsNone(payload["qaly_gain"])
            self.assertIsNone(payload["icer"])
            spec = json.loads(model_path.read_text(encoding="utf-8"))
            self.assertEqual(spec["spec_version"], "1.0")
            self.assertEqual(set(spec["params"]), EARTH_CONSTRUCTOR_PARAMS)

            # Refuse symlink output destination.
            target = base / "real.json"
            link = base / "link.json"
            target.write_text("{}", encoding="utf-8")
            link.symlink_to(target)
            bad = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/quasi_experimental_frontier.py"),
                    "--offline",
                    "--output",
                    str(link),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("symlink", bad.stderr)

            # Refuse colliding --output and --model-export destinations.
            collide_path = base / "same.json"
            collide = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/quasi_experimental_frontier.py"),
                    "--offline",
                    "--output",
                    str(collide_path),
                    "--model-export",
                    str(collide_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(collide.returncode, 2)
            self.assertIn("distinct paths", collide.stderr)

            # Forward custom honest_did alpha and m_grid via run_frontier_bundle.
            custom_bundle = qef.build_default_synthetic_bundle(seed=19)
            custom_bundle["honest_did"]["alpha"] = 0.01
            custom_bundle["honest_did"]["m_grid"] = [0.0, 0.25, 1.5]
            custom_payload, _ = qef.run_frontier_bundle(
                custom_bundle,
                synthetic_demonstration=True,
                data_origin="synthetic_benchmark_not_empirical_au_data",
            )
            self.assertEqual(custom_payload["honest_did_bounds"]["alpha"], 0.01)
            self.assertEqual(
                [r["m"] for r in custom_payload["honest_did_bounds"]["grid"]],
                [0.0, 0.25, 1.5],
            )

            # Reject overlapping monthly and financial-year intervals for the same SA3.
            overlap_rows = [
                {
                    "sa3_code": "30501",
                    "period": "2025-26",
                    "exposure_intensity": 0.8,
                    "outcome_value": 10.0,
                    "value_status": "observed",
                },
                {
                    "sa3_code": "30501",
                    "period": "2025-07",
                    "exposure_intensity": 0.8,
                    "outcome_value": 10.2,
                    "value_status": "observed",
                },
            ]
            with self.assertRaisesRegex(
                ValueError, "overlapping observation intervals"
            ):
                qef.assess_3g_shutdown_feasibility(overlap_rows)


if __name__ == "__main__":
    unittest.main()
