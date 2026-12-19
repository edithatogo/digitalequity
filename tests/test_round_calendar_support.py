# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for a conditional round-level falsification screen."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import round_calendar_support as study

BUDGET = " ".join(
    f"The first round {n} base station was activated {when}."
    for n, when in enumerate(("in October 2010", "on 30 June 2012"), 1)
)
ANNUAL = "The first base station under the Priority Locations round was activated in July 2013."
ROUNDS = {"Round 1": "2010-10", "Round 2": "2012-06-30", "Round 3": "2013-07"}


class RoundCalendar(unittest.TestCase):
    def test_changed_date_from_alternate_decoder_rejected(self):
        lock = {
            "sources": [{"id": key, "path": key, "sha256": "unused"} for key in ("budget", "annual")],
            "physical_pages": {"budget": 1, "annual": 2},
            "reviewed_activation_sha256": study.history.digest(study.history.json_bytes(ROUNDS)),
        }

        def page(text):
            return subprocess.CompletedProcess(
                [], 0, stdout=("Mobile Black Spot Program " + text).encode(), stderr=b""
            )

        decoded = [page(BUDGET), page(ANNUAL), page(BUDGET.replace("2010", "2009")), page(ANNUAL)]
        with (
            patch.object(study.source_readiness, "verify_sources"),
            patch.object(study.history, "checked_read", return_value=b"fixture"),
            patch.object(study.subprocess, "run", side_effect=decoded),
        ):
            self.assertEqual(study.chronology(Path("."), lock), ROUNDS)
            with self.assertRaises(ValueError):
                study.chronology(Path("."), lock)

    def test_months_and_days_retain_source_precision(self):
        self.assertEqual(study.activations(BUDGET, ANNUAL), ROUNDS)

    def test_announcements_forecasts_and_ambiguity_cannot_supply_floors(self):
        for left, right in (
            (BUDGET.replace("activated", "announced"), ANNUAL),
            (BUDGET, ANNUAL.replace("was activated", "will be activated")),
            (BUDGET, ANNUAL.replace("first ", "")),
            (BUDGET + " " + BUDGET, ANNUAL),
            (BUDGET.replace("30 June", "31 June"), ANNUAL),
            (BUDGET.replace("October", "Oct"), ANNUAL),
        ):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                study.activations(left, right)

    def test_pair_vs_distinct_site_counts_and_partial_first_year(self):
        positive = {"Round 1": 2, "Round 2": 1, "Round 3": 3}
        result = study.screen(positive, ROUNDS, ["2010-11", "2011-12"])
        self.assertEqual(result["distinct_sites"], 6)
        self.assertEqual(result["partial_only_site_years"], 3)
        self.assertEqual(result["tested_site_years"], 12)
        self.assertEqual(result["ruled_out_site_years"], 7)
        self.assertEqual(result["sites_ruled_out_for_all_years"], 3)
        first, second = result["by_year"].values()
        self.assertEqual(first["ruled_out"], 4)
        self.assertEqual(first["not_ruled_out"], 2)
        self.assertEqual(first["partial_year_only"], 2)
        self.assertEqual(second["ruled_out"], 3)
        self.assertEqual(second["partial_year_only"], 1)
        self.assertEqual(second["ruled_out_rounds"], ["Round 3"])

    def test_midnight_boundary_and_unknown_july_day(self):
        for raw, expected in (("2010-07-01", 0), ("2010-07", 0), ("2010-07-02", 2)):
            output = study.screen({"Round 1": 2}, {"Round 1": raw}, ["2010-11"])
            self.assertEqual(output["by_year"]["2010-11"]["partial_year_only"], expected)
            self.assertEqual(output["ruled_out_site_years"], 0)

    def test_unknown_round_and_repeated_year_fail_closed(self):
        for counts, years in (({"Round 4": 1}, ["2012-13"]), ({"Round 1": 1}, ["2010-11"] * 2)):
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                study.screen(counts, ROUNDS, years)

    def test_invalid_denominators_and_malformed_precision_refused(self):
        for count, floor in (
            (False, "2010-10"),
            (0, "2010-10"),
            (-1, "2010-10"),
            (1, "2010-13"),
            (1, "2010"),
            (1, "2011-06-31"),
        ):
            with self.subTest(count=count, floor=floor), self.assertRaises(ValueError):
                study.screen({"A": count}, {"A": floor}, ["2010-11"])

    def test_exact_hpf50_counts_and_pre_post_windows(self):
        years = ["2012-13", "2013-14", "2014-15", "2015-16", "2016-17", "2017-18"]
        expected = {"zero_anticipation": years[3:5], "one_year_anticipation": years[4:5]}
        summary = {
            "years": years,
            "area_years": 36,
            "observed_counts": 36,
            "asgs": "2016",
            "assigned_cohort": None,
            **expected,
        }
        panel = {
            "required_pre": 3,
            "required_post_including_onset": 2,
            "count_calendar_by_release": {"HPF50": summary},
        }
        rows = [
            {"edition": "HPF50", "code": code, "year": y, "count": 0, "asgs": "2016"}
            for y in years
            for code in study.FNQ
        ]
        self.assertEqual(study.calendars(panel, rows), expected)
        for replacement in (
            {"count": None},
            {"count": False},
            {"count": -1},
            {"asgs": "2021"},
            {"edition": "HPF76"},
            rows[1],
        ):
            with self.subTest(value=replacement), self.assertRaises(ValueError):
                study.calendars(panel, [{**rows[0], **replacement}, *rows[1:]])
        for changed in (
            {"observed_counts": 35},
            {"assigned_cohort": "2016-17"},
            {"one_year_anticipation": years[3:5]},
        ):
            with self.subTest(change=changed), self.assertRaises(ValueError):
                altered = {"HPF50": {**summary, **changed}}
                study.calendars({**panel, "count_calendar_by_release": altered}, rows)
        with self.assertRaises(ValueError):
            study.calendars(panel, [*rows[:-1], rows[0], rows[-1]])

    def test_only_unique_positive_same_round_funded_matches_enter(self):
        positive = {
            "round_name": "Round 1",
            "location": "Example",
            "carrier": "X",
            "status": "operational",
            "regional_site": "A",
            "identity": "regional",
            "operating_before": "2019-07-01",
        }
        negative = dict(
            positive,
            regional_site="B",
            location="Example2",
            status="not operational",
            operating_before=None,
        )
        unresolved = dict(positive, identity="carrier_conflict", regional_site=None)
        a = {
            "MBSP_ID": "A",
            "Round": "Round 1",
            "Location": "Example",
            "Grantee": "X",
            "LGA": "Cairns",
            "State": "QLD",
        }
        rows = [positive, negative, dict(unresolved, location="Elsewhere")]
        assets = [a, dict(a, MBSP_ID="B", Location="Example2")]
        self.assertEqual(study.by_round(rows, assets), {"Round 1": 1})
        for altered in (
            rows + [positive],
            [dict(positive, carrier="Other")],
            [dict(positive, round_name="Round 2")],
            [dict(positive, operating_before=None)],
            [dict(positive, identity="outside_region")],
        ):
            with self.subTest(rows=altered), self.assertRaises(ValueError):
                study.by_round(altered, assets)

    def test_offline_and_verified_files_required(self):
        with tempfile.TemporaryDirectory() as directory:
            for mode in ([], ["--offline"]):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-IBS",
                        study.__file__,
                        *mode,
                        "--timing",
                        directory,
                        "--chronology",
                        directory,
                        "--verification",
                        directory,
                    ],
                    capture_output=True,
                    check=False,
                    timeout=10,
                )
                self.assertEqual((proc.returncode, proc.stdout), (2, b""))
                self.assertNotIn(directory.encode(), proc.stderr)
                self.assertNotIn(b"Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
