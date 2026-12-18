"""Synthetic timing counterexamples and the retained public study boundaries."""
from copy import deepcopy
from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import study_calendar as study


class CalendarTests(unittest.TestCase):
    years = ["2017-18", "2018-19", "2019-20", "2020-21"]

    def test_exclusive_upper_does_not_assign_following_year(self):
        report = study.calendar(self.years, date(2019, 7, 1), 0)
        self.assertEqual(report["possible_onset_years"], self.years[:2])
        self.assertEqual(report["with_base"], ["2018-19"])
        self.assertEqual(report["with_earlier_precontrast"], [])
        self.assertEqual(report["latest_panel_start_for_precontrast"], "2016-17")

    def test_one_extra_day_changes_feasibility_but_does_not_assign_a_cohort(self):
        report = study.calendar(self.years, date(2019, 7, 2), 0)
        self.assertEqual(report["with_earlier_precontrast"], ["2019-20"])
        self.assertIsNone(report["assigned_cohort"])

    def test_anticipation_consumes_a_clean_preperiod(self):
        report = study.calendar(self.years, date(2020, 7, 2), 1)
        self.assertEqual(report["with_base"], ["2019-20", "2020-21"])
        self.assertEqual(report["with_earlier_precontrast"], ["2020-21"])

    def test_post_bound_calendar_cannot_supply_a_new_cohort(self):
        report = study.calendar(self.years, date(2017, 7, 1), 0)
        self.assertEqual(report["possible_onset_years"], [])
        self.assertEqual(report["with_base"], [])

    def test_against_enumerated_financial_years_and_reference_periods(self):
        for upper in (date(2018, 6, 30), date(2018, 7, 1), date(2020, 7, 2), date(2025, 1, 1)):
            for gap in range(3):
                report = study.calendar(self.years, upper, gap)
                starts = [int(label[:4]) for label in self.years]
                base, contrasts = [], []
                for label, cohort in zip(self.years, starts):
                    if date(cohort, 7, 1) >= upper:
                        continue
                    earlier = [year for year in starts if year + gap < cohort]
                    if earlier:
                        base.append(label)
                    if len(earlier) > 1:
                        contrasts.append(label)
                self.assertEqual(report["with_base"], base)
                self.assertEqual(report["with_earlier_precontrast"], contrasts)

    def test_bad_calendars_and_assumptions_refused(self):
        for labels in ([], self.years[:1], self.years[::-1], self.years[::2],
                       ["2019-20", "2019-20"], ["2019-20", "2020-23"]):
            with self.assertRaises(ValueError):
                study.calendar(labels, date(2019, 7, 1), 0)
        for anticipation in (True, 1.5, -1):
            with self.assertRaises(ValueError):
                study.calendar(self.years, date(2019, 7, 1), anticipation)

    def test_real_support_preserves_public_description_and_refuses_fit(self):
        report = study.run()
        self.assertEqual(report["matched_sites"], 17)
        self.assertEqual(report["upper_bound_only"], 12)
        self.assertEqual(report["no_usable_bound"], 5)
        self.assertEqual(report["panels"]["pph"]["anticipation_0"]["with_base"], ["2018-19"])
        self.assertEqual(report["panels"]["pph"]["anticipation_1"]["with_base"], [])
        self.assertEqual(report["panels"]["medicare"]["anticipation_0"]["possible_onset_years"], [])
        self.assertEqual(report["descriptive_pairs_only"], {"fnq": 24, "national": 1317})
        self.assertEqual(report["decision"], "not_estimable")
        self.assertFalse(report["fit_authorised"])
        for key in ("effect", "icer", "qaly_gain"):
            self.assertIsNone(report[key])

    def test_unreviewed_promotions_and_stale_windows_are_refused(self):
        windows, overlap, readiness = study.inputs()
        for field, value in (("eligible_control_areas", 1), ("first_service_assigned_site_periods", 12),
                             ("comparison_status", "untreated"), ("effect", 0),
                             ("upper_exclusive", "2020-07-01"), ("no_usable_bound", 0)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                study.decide({**windows, field: value}, overlap, readiness)
        altered = deepcopy(windows)
        altered["periods"]["2023-24"]["panels"].remove("pph")
        with self.assertRaises(ValueError):
            study.decide(altered, overlap, readiness)
        for key, value in (("causal_effect", 0), ("icer", 0), ("qaly_gain", 0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                study.decide(windows, overlap, {**readiness, key: value})
        with self.assertRaises(ValueError):
            study.decide(windows, {**overlap, "digital_health_association": 0}, readiness)
        altered = deepcopy(overlap)
        altered["scopes"]["national"]["both_available"] += 1
        with self.assertRaises(ValueError):
            study.decide(windows, altered, readiness)
        altered = deepcopy(readiness)
        altered["causal"]["blockers"] = []
        with self.assertRaises(ValueError):
            study.decide(windows, overlap, altered)


if __name__ == "__main__":
    unittest.main()
