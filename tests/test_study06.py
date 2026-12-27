# SPDX-License-Identifier: Apache-2.0
"""Study 06 is a five-month descriptive support test on invented areas."""
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from frontier import shutdown_frame as frame


class ShutdownFrameTests(unittest.TestCase):
    def test_national_cuts_and_unclassified_areas(self):
        out = frame.run()
        self.assertEqual(out["cuts"], (F(69, 320), F(191, 320)))
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["bounds_epistemic_class"], "partial_id_bound")
        self.assertEqual(out["classified"], dict(low=16, high=16, middle=30))
        self.assertEqual(out["bounds"][-4:], ((F(1, 4), F(1, 2)), (0, 1), None, None))
        self.assertEqual(out["baseline"], dict(resolved=62, interval=2, zero=1, missing=1,
                                               early_timing=1, unknown_timing=1, timing_population=160,
                                               resolved_population=4960, interval_population=180))
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(out["track_11_economic_status"], "not_estimable")
        self.assertIsNone(out["causal_effect"])
        self.assertIs(out["synthetic"], True)
        self.assertIs(out["public_promotion_hold"], True)
        for flag in ("care_approval", "empirical_admission", "publication_authorised",
                     "economic_model_accepted", "empirical_design_accepted"):
            self.assertIs(out[flag], False)

    def test_cuts_exclude_partial_coverage_and_include_ties(self):
        self.assertIsNone(frame._cuts([None, (0, 1)]))
        self.assertIsNone(frame._cuts([(F(1, 3), F(1, 3))] * 5))
        bounds = [(F(i, 4),)*2 for i in range(5)] + [(0, F(1, 8)), None]
        cuts = frame._cuts(bounds)
        self.assertEqual(cuts, (F(1, 4), F(3, 4)))
        self.assertEqual([frame._group(p, cuts) for p in bounds],
                         ["low", "low", "middle", "high", "high", None, None])
        area = next(frame._areas())
        for changes in (dict(residents=True), dict(dependent=-1), dict(dependent=70, unresolved=11),
                        dict(unresolved=False), dict(residents=0, dependent=1)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                frame._bounds(area._replace(**changes))

    def test_support_and_classification_precede_any_outcomes(self):
        with patch.object(frame, "_cuts", return_value=(F(1, 8), F(7, 8))), \
                patch.object(frame, "_months") as read, self.assertRaises(ValueError):
            frame.run()
        read.assert_not_called()
        with patch.object(frame, "REGION", (2, 3)), self.assertRaises(ValueError):
            frame.run()
        with patch.object(frame, "SHARED", ((0, 2),)), self.assertRaises(ValueError):
            frame.run()
        with self.assertRaises(TypeError):
            frame.run([])

    def test_baseline_precedes_anticipation_and_outcome_support(self):
        areas = tuple(frame._areas())
        self.assertEqual(areas[1].anticipation, "2023-08-30")
        self.assertIsNone(areas[2].anticipation)
        for value, reason in ((None, "unknown_timing"), ("2023-08-30", "early_timing"),
                              ("2023-08-31", "early_timing")):
            area = areas[0]._replace(anticipation=value)
            self.assertEqual(frame._baseline_reason(area), reason)
            self.assertIsNone(frame._bounds(area))
        for change in (dict(completion=None), dict(completion="2023-08-31"),
                       dict(completion="2023-11-30", anticipation="2023-12-01")):
            self.assertIsNone(frame._bounds(areas[0]._replace(**change)))
        for value in ("2023-09-01", "2023-11-30"):
            area = areas[0]._replace(anticipation=value)
            self.assertIsNone(frame._baseline_reason(area))
            self.assertEqual(frame._bounds(area), (0, 0))
            self.assertFalse(frame._eligible(area))

        # The pre-correction thresholds cannot be used on the eligible frame.
        with patch.object(frame, "_cuts", return_value=(F(63, 320), F(189, 320))), \
                patch.object(frame, "_months") as read, self.assertRaisesRegex(ValueError, "cut mismatch"):
            frame.run()
        read.assert_not_called()

    def test_monthly_completeness_and_calendar_limits(self):
        row = next(frame._areas())
        sample = [m for m in frame._months() if m.uid == row.uid]
        self.assertIsNone(frame._reason(row, sample, "video"))
        self.assertEqual(frame._reason(row, sample[:-1], "video"), "month")
        self.assertEqual(frame._reason(row, sample[::-1], "phone"), "month")
        for changes in (dict(anticipation="2023-11-30"), dict(completion="2024-11-01"),
                        dict(anticipation=None), dict(completion=None),
                        dict(completion="2023-12-02", anticipation="2023-12-03")):
            self.assertFalse(frame._eligible(row._replace(**changes)))
        self.assertTrue(frame._eligible(row._replace(anticipation="2023-12-01", completion="2024-10-31")))
        for value in (None, 0, -1, False):
            bad = [sample[0]._replace(residents=value), *sample[1:]]
            self.assertEqual(frame._reason(row, bad, "video"), "denominator")
        for value in ("suppressed", "not_applicable", "missing"):
            bad = [sample[0]._replace(phone=value), *sample[1:]]
            self.assertEqual(frame._reason(row, bad, "phone"), value)
            self.assertIsNone(frame._reason(row, bad, "video"))
        for value in (-1, False, 0., "unknown"):
            bad = [sample[0]._replace(phone=value), *sample[1:]]
            with self.assertRaises(ValueError):
                frame._reason(row, bad, "phone")

    def test_component_minima_and_paths_via_excluded_areas(self):
        ids = [1, 2, 3, 4, 5]
        labels = frame._labels(ids, [(1, 2), (2, 3)])
        self.assertEqual(frame._components(([1, 4], [3, 5]), labels), (1, 1, 1))
        for case in ((4, 10, 6), (10, 4, 6), (5, 5, 9)):
            self.assertFalse(frame._supported(case))
        self.assertTrue(frame._supported((5, 5, 10)))

    def test_one_more_neighbour_breaks_the_national_phone_threshold(self):
        areas = tuple(frame._areas())
        groups = [frame._group(frame._bounds(a), frame.LOCKED) for a in areas]
        panel = {i: [] for i in frame.NATIONAL}
        for row in frame._months():
            panel[row.uid].append(row)
        labels = frame._labels(frame.NATIONAL, frame.SHARED)
        coverage = frame.NEIGHBOURS["coverage"]
        for extra, total in (((), 20), (((10, 48),), 19)):
            record = frame._compare(frame.NATIONAL, groups, areas, panel, labels, "phone", coverage + extra)
            self.assertEqual(sum(record["components"]), total)
            self.assertEqual(record["contrast"] is None, total < 20)

    def test_mixed_clusters_count_once_and_neighbour_checks_recompute_support(self):
        out = frame.run()
        for item, n in (("video", 11), ("phone", 10)):
            for case, low in (("main", 12), ("boundary", 10), ("coverage", 9)):
                record = out["national"][item][case]
                self.assertEqual(record["components"], (low, n, 1))
                self.assertEqual(record["contrast"] is None, low+n+1 < 20)
                self.assertEqual(record["excluded"].get("adjacent", 0), 12-low)
                self.assertEqual(record["excluded"]["early_timing"], 1)
                self.assertEqual(record["excluded"]["unknown_timing"], 1)
                self.assertGreater(record["low_loss"], 0)
                self.assertGreater(record["high_loss"], 0)
                regional = out["regional"][item][case]
                self.assertIsNone(regional["contrast"])
                # Area 8 touches high area 49 outside the region.
                self.assertEqual(regional["excluded"].get("adjacent", 0), int(case != "main"))


class IndependentComparisons(unittest.TestCase):
    def test_quartiles_against_inclusive_interpolation(self):
        import random
        from statistics import quantiles

        rng = random.Random(62026)
        for n in range(2, 161):
            for _ in range(5):
                sample = [F(rng.randrange(13), 12) for _ in range(n)]
                a, _, c = quantiles(sample, n=4, method="inclusive")
                bounds = [(x, x) for x in sample] + [None, (F(0), F(1))]
                rng.shuffle(bounds)
                self.assertEqual(frame._cuts(bounds), (a, c) if a < c else None)

    def test_graph_labels_against_depth_first_search(self):
        import random

        rng = random.Random(63026)
        for n in range(2, 65):
            pairs = [(i, j) for i in range(n) for j in range(i)]
            for rep in range(8):
                edges = rng.sample(pairs, k=min(n-1, 1+rep*n//5))
                graph = [set() for _ in range(n)]
                for i, j in edges:
                    graph[i].add(j)
                    graph[j].add(i)
                groups = [rng.choice((1, 2, 0, 0)) for _ in range(n)]
                pending = set(range(n))
                counts = [0] * 4
                while pending:
                    todo = [pending.pop()]
                    arms = 0
                    while todo:
                        vertex = todo.pop()
                        arms |= groups[vertex]
                        discovered = graph[vertex] & pending
                        pending -= discovered
                        todo.extend(discovered)
                    counts[arms] += 1
                memberships = [[i for i, k in enumerate(groups) if k == arm] for arm in (1, 2)]
                observed = frame._components(memberships, frame._labels(range(n), edges))
                self.assertEqual(observed, tuple(counts[1:]))

    @staticmethod
    def delta(i, item):
        # A single signed linear combination of the five midpoint rates.
        nums = ([(3*i + 2*t + (i % 7 if t > 2 else 0)) % 19 for t in range(5)] if item == "video"
                else [(i + t**2 + (i % 3 if t > 2 else 0)) % 13 for t in range(5)])
        changes = zip(nums, (-2, -2, -2, 3, 3), strict=True)
        return sum(F(count*coef*1000, 6*(1000+5*(i % 5+t))) for t, (count, coef) in enumerate(changes))

    def test_all_twelve_comparisons_have_the_expected_support_and_differences(self):
        out = frame.run()
        self.assertEqual(out["bounds"][:64], tuple(
            None if i in (1, 2) else (F(i, 80),)*2 for i in range(64)))
        accepted = 0
        for panel in ("regional", "national"):
            for item in ("video", "phone"):
                low = set(range(18)) - {1, 2} - ({3} if item == "video" else {11})
                high = set(range(48, 64)) - {60, 62} - ({51} if item == "video" else {50, 53})
                if panel == "regional":
                    low &= {0, 8, 10}
                    high &= {53, 54, 57}
                for key, blocked in (("main", set()), ("boundary", {7, 8}), ("coverage", {7, 8, 9})):
                    record = out[panel][item][key]
                    left, right = low - blocked, high
                    self.assertEqual(record["areas"], (len(left), len(right)))
                    self.assertEqual(record["low_loss"], len(left & {1, 4, 7, 10, 13, 16}))
                    self.assertEqual(record["high_loss"], len(right & {49, 52, 55, 58, 61}))
                    self.assertEqual(sum(record["areas"]) + sum(record["excluded"].values()),
                                     68 if panel == "national" else 10)
                    size = ((len(left), len(right), 0) if panel == "regional"
                            else (len(left)-3, len(right)-2, 1))
                    self.assertEqual(record["components"], size)
                    expected = None
                    if sum(size) >= 20 and min(size[:2]) >= 5:
                        accepted += 1
                        expected = (sum(self.delta(i, item) for i in right) / len(right)
                                    - sum(self.delta(i, item) for i in left) / len(left))
                    self.assertEqual(record["contrast"], expected)
        self.assertEqual(accepted, 6)

    def test_every_field_in_the_invented_inputs_is_bound(self):
        attempts = 0
        for fn in ("_areas", "_months"):
            rows = list(getattr(frame, fn)())
            for i, row in enumerate(rows):
                for key, value in row._asdict().items():
                    altered = rows.copy()
                    altered[i] = row._replace(**{key: value+1 if type(value) is int else "other"})
                    with patch.object(frame, fn, return_value=altered), self.assertRaisesRegex(
                            ValueError, "fixed synthetic"):
                        frame.run()
                    attempts += 1
        self.assertEqual(attempts, 2176)


if __name__ == "__main__":
    unittest.main()
