# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for the Study 04 jurisdiction and year splits."""
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from frontier import grouped_hinges as group
from frontier import outer_holdouts as outer


class GroupedHinges(unittest.TestCase):
    @staticmethod
    def panel(n=40):
        rows = []
        for j in range(n):
            x = 2 * j
            context = F((j * j + 1) % 13, 14)
            for t in range(3):
                y = 700 - x + 3 * context + 2 * t + 5 * max(0, x - 39)
                rows.append(group.Row(j, j % 4, t, x, context, y))
        return rows

    def test_exact_hinge_and_full_rank(self):
        rows = self.panel()
        fits = group.fits(rows)
        self.assertEqual(len(fits), 46)
        median = fits[5,]
        self.assertEqual(median.knots, (39,))
        self.assertEqual(median.coef, (700, -1, 3, 2, 5))
        self.assertEqual(median.rss, 0)
        self.assertIsNone(fits[1,])
        self.assertIsNone(fits[9,])
        self.assertGreater(fits[()].rss, 0)
        self.assertEqual(fits, group.fits(rows[::-1]))
        with self.assertRaises(ValueError):
            group.fits([r._replace(context=1) for r in rows])

    def test_fold_recomputes_knots_and_excludes_outside_range_before_scoring(self):
        rows = self.panel()
        selection = group.select(rows)
        self.assertEqual(set(selection["folds"]), set(range(4)))
        for g, fold in selection["folds"].items():
            clean = [r for r in rows if r.group != g]
            self.assertEqual(fold["fits"], group.fits(clean))
            self.assertEqual(fold["scored"], tuple((r.area, r.year) for r in rows
                             if r.group == g and min(x.access for x in clean) <= r.access <=
                             max(x.access for x in clean)))
            self.assertEqual(fold["fits"][5,].knots, ((40, 39, 39, 38)[g],))
        self.assertEqual(len(selection["loss"]), 46)
        self.assertIsNone(selection["loss"][9,])
        self.assertEqual(selection["loss"][selection["winner"]], min(
            v for v in selection["loss"].values() if v is not None))
        changed = [r._replace(outcome=r.outcome + 300) if r.area == 0 else r for r in rows]
        self.assertEqual(group.select(changed)["folds"][0], selection["folds"][0])

    def test_ties_use_fewer_then_earlier_deciles(self):
        rows = [r._replace(outcome=100+r.access+r.year) for r in self.panel()]
        out = group.select(rows)
        self.assertEqual(out["winner"], ())
        self.assertEqual(group._winner({(6,): F(2), (3, 4): F(2), (4,): F(2), (): F(3)}), (4,))
        for spec, model in out["full"].items():
            if model:
                self.assertEqual(model.rss, 0)
                self.assertEqual(model.coef[4:], (0,) * len(spec))

    def test_rejects_leaks_and_empty_jurisdictions(self):
        rows = self.panel()
        for alternate in (dict(year=3), dict(access=True), dict(outcome=None), dict(context=F(2)),
                          dict(outcome=0.0), dict(group=2), dict(area=9)):
            with self.subTest(bad=alternate), self.assertRaises(ValueError):
                group.select([rows[0]._replace(**alternate), *rows[1:]])
        for trial in (rows[:-1], rows + rows[:1], [r for r in rows if r.group != 3],
                      [r._replace(access=100) if r.group==2 else r for r in rows]):
            with self.assertRaises(ValueError):
                group.select(trial)

    def test_exports_use_fold_coefficients_and_preserve_holds(self):
        import json
        from frontier import quasi_experimental_frontier as legacy

        rows = self.panel()
        for model in group.fits(rows).values():
            if model is None:
                continue
            exported = json.loads(json.dumps(group.export(model), allow_nan=False))
            self.assertEqual(exported["spec_version"], "1.0")
            self.assertTrue(exported["synthetic"] and exported["public_promotion_hold"])
            self.assertFalse(exported["publication_authorised"])
            self.assertEqual(exported["track_11_causal_status"], "not_estimable")
            self.assertEqual(exported["metrics"], dict(rss=float(model.rss), mse=None, gcv=None))
            self.assertFalse(exported["empirical_admission"])
            self.assertEqual(exported["params"]["max_terms"], len(model.coef))
            self.assertTrue(all(t["gcv_score"] is t["rss_score"] is None
                                for t in exported["basis_terms"]))
            future = [row._replace(year=3) for row in rows[::3]]
            inputs = [dict(access=r.access, context=float(r.context), year=r.year) for r in future]
            predicted = legacy.predict_mars_model_spec(exported, inputs)
            for y, r in zip(predicted, future, strict=True):
                self.assertAlmostEqual(y, float(model.predict(r)), places=9)

    def test_duplicate_knots_distinct_area_floor_and_equal_area_loss(self):
        # Repeated years from a single area do not satisfy an area floor.
        small = self.panel(18)
        self.assertTrue(all(m is None for k, m in group.fits(small).items() if k))
        tied = [r._replace(access=0 if r.area < 10 else 30 if r.area < 30 else 60)
                for r in self.panel()]
        tied_fits = group.fits(tied)
        self.assertEqual(tied_fits[4,].knots, (30,))
        self.assertEqual(tied_fits[6,].knots, (30,))
        self.assertIsNone(tied_fits[4, 6])
        uneven = [r._replace(access=90) if r.area == 0 and r.year < 2 else r for r in self.panel()]
        # Give the remaining observation an in-range score.
        uneven[2] = uneven[2]._replace(access=10)
        report = group.select(uneven)
        fold = report["folds"][0]
        self.assertEqual(fold["excluded"], ((0, 0), (0, 1)))
        test = [r for r in uneven if r.group == 0 and (r.area, r.year) in fold["scored"]]
        expected = abs(fold["fits"][()].predict(uneven[2]) - uneven[2].outcome)
        self.assertEqual(fold["losses"][()][0], expected)
        by_row = [abs(fold["fits"][()].predict(r) - r.outcome) for r in test]
        self.assertNotEqual(sum(by_row) / len(by_row), sum(fold["losses"][()].values()) / 10)
        scores = [err for f in report["folds"].values() for err in f["losses"][()].values()]
        self.assertEqual(report["loss"][()], sum(scores) / len(scores))

    def test_lossy_exports_refused_without_changing_exact_selection(self):
        for d in (10**6, 10**13, 10**18):
            rows = [r._replace(access=50 + F(r.area, d), outcome=700 + r.area + r.year)
                    for r in self.panel()]
            report = group.select(rows)
            self.assertEqual(report["winner"], ())
            self.assertEqual(report["full"][()].rss, 0)
            for key in ((), (4, 6)):
                with self.subTest(d=d, key=key), self.assertRaises(ValueError):
                    group.export(report["full"][key])
        tiny = F(1, 10**350)
        rows = [r._replace(outcome=700 - r.access + 3*r.context + 2*r.year
                           + tiny * max(0, r.access - 39)) for r in self.panel()]
        fits = group.fits(rows)
        self.assertGreater(fits[()].rss, 0)
        self.assertEqual(fits[5,].coef[-1], tiny)
        for model in (fits[()], fits[5,], group.Fit((50, 50 + tiny), (1, 2, 3, 4, 5, 6), 0),
                      group.Fit((), (0, 1, 2, 3), 10**360)):
            with self.subTest(knots=model.knots), self.assertRaises(ValueError):
                group.export(model)
        rows = [r._replace(access=r.area, context=F(1, 2) + F(r.area % 2, 10**18),
                           outcome=100 + r.area + r.year + r.area % 2) for r in self.panel()]
        with self.assertRaises(ValueError):
            group.export(group.fits(rows)[()])

    def test_export_checks_actual_training_and_scoring_points(self):
        model = group.fits(self.panel())[5,]
        check = group.Row(42, 1, 3, F(59, 3), F(17, 20), None)
        group.export(model, [check])
        predict = group.portable.predict_mars_model_spec

        def altered(spec, inputs):
            result = predict(spec, inputs)
            return [y + (p["access"] == float(check.access)) for y, p in zip(result, inputs, strict=True)]

        with patch.object(group.portable, "predict_mars_model_spec", side_effect=altered):
            with self.assertRaisesRegex(ValueError, "predictions"):
                group.export(model, [check])
        for change in (dict(year=4), dict(access=-1), dict(context=2), dict(access=True),
                       dict(context=None), dict(access=F(1, 10**400))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                group.export(model, [check._replace(**change)])


class OuterHoldouts(unittest.TestCase):
    @staticmethod
    def panel(n=10):
        areas, cells = [], []
        for i in range(n):
            areas.append(outer.Area(i, i % 5, i % 11, 14, i, -1))
            for t in range(4):
                cells.append(outer.Cell(i, 2024 + t, 2 * i, 100 + i + t))
        return areas, cells

    def test_latest_consecutive_releases_and_locked_denominators(self):
        a, c = self.panel()
        releases = [2027, 2017, 2022, 2025, 2020, 2018, 2024, 2019, 2026, 2029]
        frame = outer.freeze(releases, a, c)
        self.assertEqual(frame.years, (2024, 2025, 2026, 2027))
        self.assertEqual(frame, outer.freeze(reversed(releases), a[::-1], c[::-1]))
        self.assertEqual(len(frame.rows), 40)
        self.assertEqual(frame.areas[4].unscored, 4)
        self.assertEqual(frame.areas[4].residual, -1)
        self.assertEqual(frame.rows[16], group.Row(4, 4, 0, 8, F(2, 7), 104))
        self.assertEqual(len(frame.coverage), 20)
        self.assertTrue(all(x.total == x.eligible == x.balanced == 2 for x in frame.coverage))
        self.assertFalse(frame.exclusions)
        for bad in ([1, 2, 4, 5, 6], [2024, 2025, 2026, True], releases + [2025]):
            with self.assertRaises(ValueError):
                outer.freeze(bad, a, c)

    def test_exclusions_reduce_support_across_all_four_years(self):
        a, c = self.panel()
        a[0] = a[0]._replace(scored=0, unscored=20)
        c[4] = c[4]._replace(outcome=None)
        c[8] = c[8]._replace(access=None, compatible=False)
        del c[15]
        frame = outer.freeze(range(2024, 2028), a, c)
        self.assertEqual(len(frame.rows), 24)
        self.assertEqual({r.area for r in frame.rows}, set(range(4, 10)))
        self.assertEqual(len(frame.exclusions), 7)
        self.assertIn((0, 2026, ("context",)), frame.exclusions)
        self.assertIn((1, 2024, ("outcome",)), frame.exclusions)
        self.assertIn((2, 2024, ("definition", "access")), frame.exclusions)
        self.assertIn((3, 2027, ("missing",)), frame.exclusions)
        self.assertEqual(sum(x.eligible for x in frame.coverage), 33)
        self.assertEqual(sum(x.balanced for x in frame.coverage), 24)
        self.assertIsNone(frame.areas[0].share)
        self.assertEqual(frame.areas[0].unscored, 20)

    def test_roster_refuses_changed_or_duplicate_support(self):
        a, c = self.panel()
        years = range(2024, 2028)
        for bad in ([a[0]] + a, [], [a[0]._replace(jurisdiction=True)] + a[1:],
                    [a[0]._replace(below=15)] + a[1:], [a[0]._replace(scored=None)] + a[1:],
                    [a[0]._replace(unscored=-1)] + a[1:], [a[0]._replace(residual=False)] + a[1:]):
            with self.assertRaises(ValueError):
                outer.freeze(years, bad, c)
        for bad in (c + [c[2]], [c[0]._replace(number=12)], [c[0]._replace(start=2028)],
                    [c[0]._replace(access=101)], [c[0]._replace(access=False)],
                    [c[0]._replace(outcome=-1)], [c[0]._replace(compatible=1)]):
            with self.assertRaises(ValueError):
                outer.freeze(years, a, bad)
        a[0] = outer.Area(0, 0, None, None, None, None)
        self.assertIsNone(outer.freeze(years, a, c).areas[0].share)

    def test_anchors_count_same_sign_once_per_fit_and_include_empty_fits(self):
        def fit(*pairs):
            return group.Fit(tuple(x for x, _ in pairs), (1, 1, 1, 1, *(b for _, b in pairs)), 0)

        models = {0: fit((30, 1)), 1: fit((25, 1), (31, 2)), 2: fit((29, -2), (35, 1)),
                  3: fit((32, 0)), 4: fit((30, -1)), 5: fit()}
        anchors = outer._anchors(models)
        self.assertEqual(len(anchors), 6)
        self.assertEqual(anchors[0], outer.Anchor(0, 30, 1, (0, 1, 2)))
        self.assertEqual(anchors[-1], outer.Anchor(4, 30, -1, (2, 4)))
        self.assertNotIn(3, {a.group for a in anchors})
        self.assertFalse(outer._stable(models, anchors, -1, [-1] * 6))
        enough = {g: models[g] for g in range(4)}
        yes = outer._anchors(enough)
        self.assertTrue(outer._stable(enough, yes, -1, [-1, -1, -1, 1]))
        self.assertFalse(outer._stable(enough, yes, -1, [-1, -1, 0, 0]))
        self.assertFalse(outer._stable(enough, yes, 0, [-1] * 4))
        self.assertIsNone(outer._stable(enough, yes, None, [-1, -1, -1, None]))

    def test_frozen_roster_also_detects_changes_to_excluded_cells(self):
        a, c = self.panel(40)
        years = range(2024, 2028)
        c[0] = c[0]._replace(outcome=None)
        frozen = outer.freeze(years, a, c)
        changed = c.copy()
        changed[3] = c[3]._replace(access=23)
        with self.assertRaisesRegex(ValueError, "record changed"):
            outer.compare(years, a, changed, locked=frozen)

    def test_errors_use_identical_areas_and_keep_violations_separate(self):
        points = (outer.Prediction(0, 0, 3, 5, 15, 13, 17, True, False),
                  outer.Prediction(1, 0, 3, 7, 10, 14, 13, True, True),
                  outer.Prediction(2, 1, 3, 8, 10, 13, 11, True, True),
                  outer.Prediction(3, 1, 3, 12, 10, 9, 5, False, False),
                  outer.Prediction(0, 0, 0, 2, 99, 0, 0, False, False))
        scores = outer._scores(points, (0, 1))
        self.assertEqual(scores["primary"][None], outer.Loss(3, 3, 2, -1))
        self.assertEqual(scores["primary"][0], outer.Loss(2, 3, F(5, 2), F(-1, 2)))
        self.assertEqual(scores["squared"][None], outer.Loss(3, F(29, 3), F(14, 3), -5))
        self.assertEqual(scores["central"][None], outer.Loss(2, F(7, 2), 2, F(-3, 2)))
        self.assertEqual(scores["outside"][1], outer.Loss(1, 1, 5, 4))
        self.assertEqual(scores["outside"][0], outer.Loss(0, None, None, None))
        self.assertEqual(scores["spatial"][0]["outside"][None], outer.Loss(1, 99, 99, 0))
        self.assertEqual(scores["spatial"][1]["in_range"][None].n, 0)
        held = outer._scores(points[:2] + points[3:], (0, 1))
        self.assertIsNone(held["primary"][None].delta)
        self.assertEqual(held["primary"][None].n, 2)
        self.assertIsNone(held["squared"][None].delta)
        self.assertIsNone(held["central"][None].delta)
        self.assertEqual(held["primary"][0].linear, 3)

    @staticmethod
    def threshold_panel():
        a, c = OuterHoldouts.panel(65)
        cells = []
        for cell in c:
            x = 5 * (cell.number // 5)
            y = 600 - x + 2 * a[cell.number].share + 3 * (cell.start - 2024) + 6 * max(0, x - 30)
            cells.append(cell._replace(access=x, outcome=y))
        return a, cells

    def test_nested_temporal_comparison_and_holds(self):
        areas, cells = self.threshold_panel()
        years = range(2024, 2028)
        frame = outer.freeze(years, areas, cells)
        report = outer.compare(years, areas, cells, locked=frame)
        self.assertTrue(report["synthetic"] and report["public_promotion_hold"])
        self.assertFalse(report["publication_authorised"] or report["empirical_admission"])
        self.assertFalse(report["care_approval"] or report["causal_threshold"])
        self.assertEqual(report["epistemic_class"], "modelled_scenario")
        self.assertEqual(len(report["predictions"]), 260)
        self.assertEqual(report["scores"]["primary"][None].n, 65)
        self.assertEqual(report["scores"]["primary"][None].selected, 0)
        self.assertLess(report["scores"]["primary"][None].delta, 0)
        self.assertEqual(report["scores"]["central"][None].n, 55)
        self.assertEqual(report["scores"]["squared"][None].selected, 0)
        self.assertEqual(len(report["anchors"]), 5)
        self.assertTrue(report["stable"])
        for g, record in report["training"].items():
            self.assertEqual(record["winner"], (5,))
            self.assertEqual(record["full"][5,].knots, (30,))
            self.assertEqual(record["span"], (0, 60))
            self.assertEqual(record["central"], (5, 55))
            self.assertEqual(len(record["keys"]), 156)
            self.assertTrue(all(i % 5 != g and t < 3 for i, t in record["keys"]))
            self.assertEqual(len(record["folds"]), 4)
            for item in [record, *record["folds"].values()]:
                fits = item["fits"] if "fits" in item else item["full"]
                self.assertEqual(len(fits), 46)
                self.assertEqual(set(item["exports"]), {k for k, m in fits.items() if m})
                self.assertTrue(all(spec["public_promotion_hold"] for spec in item["exports"].values()))

        changed = [r._replace(outcome=r.outcome + 100, access=100) if r.start == 2027 and r.number % 5 == 0
                   else r for r in cells]
        with self.assertRaises(ValueError):
            outer.compare(years, areas, changed, locked=frame)
        held = outer.compare(years, areas, changed, locked=outer.freeze(years, areas, changed))
        self.assertEqual(held["training"], report["training"])
        self.assertIsNone(held["stable"])
        self.assertIsNone(held["scores"]["primary"][None].delta)
        self.assertEqual(held["scores"]["outside"][0].n, 13)
        self.assertIsNone(held["scores"]["outside"][None].delta)

    def test_outer_fit_stops_on_insufficient_or_singular_support(self):
        a, c = self.panel()
        years = range(2024, 2028)
        for rows in ([r._replace(access=42) for r in c], [r for r in c if r.number % 5 != 3]):
            with self.assertRaises(ValueError):
                outer.compare(years, a, rows, locked=outer.freeze(years, a, rows))


if __name__ == "__main__":
    unittest.main()
