# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for the Study 04 jurisdiction and year splits."""
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from frontier import grouped_hinges as group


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


if __name__ == "__main__":
    unittest.main()
