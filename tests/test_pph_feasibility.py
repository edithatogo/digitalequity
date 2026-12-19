# SPDX-License-Identifier: Apache-2.0
"""Synthetic price, quantity, overlap and historical-window contracts."""

from datetime import date
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import pph_costs as costs, pph_history as pph, pph_feasibility as study


def cost(episodes=2, days=8, spending=32.01):
    return ("2014-15", "National", "Total", "Total potentially preventable", "All Aus",
            "Total", "Persons", 300, episodes, days, 4, spending)


class CostEvidence(unittest.TestCase):
    def test_price_units_and_half_up_use_unrounded_total(self):
        row = costs.select_cost("Table 1", 3, cost())
        self.assertEqual(row["per_episode_aud"], "16.01")
        self.assertEqual(row["per_bed_day_aud"], "4.00")
        self.assertEqual(row["source_row"], 3)
        self.assertEqual(row["expenditure_aud"], "32.01")
        rounded = costs.select_cost("Table 1", 3, cost(spending=32.009))
        self.assertEqual(rounded["expenditure_aud"], "32.01")
        self.assertEqual(rounded["per_episode_aud"], "16.00")

    def test_suppression_and_zero_remain_distinct(self):
        row = costs.select_cost("Table 1", 3, cost("np"))
        self.assertIsNone(row["per_episode_aud"])
        self.assertEqual(row["episodes"], "np")
        self.assertEqual(row["per_bed_day_aud"], "4.00")
        self.assertNotIn("length_of_stay", row)
        for example in (cost(0, 0, 0), cost(2, 3, "np")):
            blank = costs.select_cost("Table 1", 3, example)
            self.assertIsNone(blank["per_episode_aud"])
            self.assertIsNone(blank["per_bed_day_aud"])

    def test_malformed_selected_values_fail_closed(self):
        for example in (cost(1.1), cost(True), cost("Np"), cost(5, 4), cost(days=-2),
                        cost(spending=-2), cost(spending=float("nan")), cost(spending="30.3")):
            with self.subTest(example=example), self.assertRaises(ValueError):
                costs.select_cost("Table 1", 3, example)

    def test_do_not_sum_components_or_substitute_another_stratum(self):
        record = list(cost())
        for index, replacement in ((3, "Other"), (1, "Other state"), (5, "65+"), (6, "Females")):
            changed = record.copy()
            changed[index] = replacement
            self.assertIsNone(costs.select_cost("Table 1", 3, changed))
        selected = costs.select_cost("Table 1", 3, record)
        for data in ([selected], [selected, selected]):
            with self.assertRaises(ValueError):
                costs.check_cost_grid(data)

    def test_no_borrowing_a_cost_denominator_even_when_counts_agree(self):
        rows = [costs.select_cost("Table 1", 3, cost()), costs.select_cost("Table 1", 4, cost("np"))]
        rows[1]["year"] = "2015-16"
        rates = costs.national_overlap(rows, {"2014-15": 2, "2015-16": 40})
        self.assertEqual(rates, {"equal": 1, "unavailable": 1})
        with self.assertRaises(ValueError):
            costs.national_overlap(rows, {"2014-15": 3, "2016-17": 5})


def old_record(n="2,345"):
    return ("2013–14", "Qld", 30601, pph.FNQ["30601"], "Persons", "Total PPH",
            "Total potentially preventable", 45000, "5,333", "5,211", n,
            "2", "0.4", "6,999", "3")


def earlier_record(n=2345, warning=""):
    return ("QLD", "30601", pph.FNQ["30601"], "2013-14", "Total PPH",
            "Total PPH", 5334, warning, 5211, n, 2, .4, 6999, 3, None, None)


class HistoricalEvidence(unittest.TestCase):
    def test_preserves_native_edition_warning_and_unavailable_value(self):
        left = pph.select_legacy("HPF37", 42, earlier_record("NP", "#"))
        right = pph.select_legacy("HPF50", 22, old_record("n.p"))
        self.assertEqual((left["asgs"], right["asgs"]), ("2011", "2016"))
        self.assertEqual((left["count"], right["count"]), ("NP", "n.p"))
        self.assertEqual(left["source_warning"], "#")
        self.assertEqual(right["bed_days"], 6999)
        self.assertEqual(right["year"], left["year"])
        summary = pph.overlap([left], [right])
        self.assertEqual(summary["count"], {"unavailable": 1})
        self.assertEqual(summary["standardised_rate_per_100000"], {"unavailable": 1})

    def test_overlaps_count_only_common_measures_and_reject_duplicates(self):
        one = pph.select_legacy("HPF37", 22, earlier_record())
        two = pph.select_legacy("HPF50", 44, old_record())
        summary = pph.overlap([one], [two])
        self.assertEqual(summary["count"], {"equal": 1})
        self.assertEqual(summary["standardised_rate_per_100000"], {"different": 1})
        self.assertNotIn("population", summary)
        with self.assertRaises(ValueError):
            pph.overlap([one, one], [two])

    def test_wrong_dimensions_or_grouped_numbers_are_not_published_totals(self):
        for n in ("2,34", "−20", "2.5", "npr", "inf"):
            with self.subTest(n=n), self.assertRaises(ValueError):
                pph.select_legacy("HPF50", 31, old_record(n))
        row = list(old_record())
        row[3] = "Fictional name conflict"
        with self.assertRaises(ValueError):
            pph.select_legacy("HPF50", 9, row)
        row[6] = "Component"
        self.assertIsNone(pph.select_legacy("HPF50", 9, row))

    def test_native_grid_and_period_floor_supplied_separately_by_edition(self):
        rows = []
        for code in pph.FNQ:
            for year in pph.YEARS["HPF50"]:
                row = pph.select_legacy("HPF50", 19 + len(rows), old_record())
                rows.append(dict(row, code=code, year=year))
        upper = date(2019, 7, 1)
        result = pph.panel_screen("HPF50", rows, upper)
        self.assertEqual(result["zero_anticipation"], ["2015-16", "2016-17"])
        self.assertEqual(result["one_year_anticipation"], ["2016-17"])
        self.assertIsNone(result["assigned_cohort"])
        for invalid in (rows[1:], rows + rows[:1], rows[1:] + [dict(rows[0], edition="HPF37")]):
            with self.assertRaises(ValueError):
                pph.panel_screen("HPF50", invalid, upper)
        rows[0]["count"] = "n.p"
        changed = pph.panel_screen("HPF50", rows, upper)
        self.assertEqual(changed["zero_anticipation"], ["2016-17"])
        self.assertEqual(changed["one_year_anticipation"], [])

    def test_forward_and_reverse_geography_and_small_record_flags(self):
        def pair(a, b, weight, flag):
            return [a, pph.FNQ.get(a, "Other"), b, pph.FNQ.get(b, "Other"),
                    weight, "Good", "Good", flag]
        links = [pair(code, code, "1", "0") for code in pph.FNQ if code != "31501"]
        links += [pair("31501", "31501", "0.9999999", "0"),
                  pair("31501", "other", "1.00E-07", "1"), pair("other", "30602", "0.2", "0")]
        result = pph.correspondence(links)
        self.assertEqual(result["one_to_one_unit_weight"], 4)
        self.assertEqual(result["small_links"], 1)
        self.assertEqual(result["multiple_inbound"], 1)
        self.assertEqual(result["multiple_outbound"], 1)
        for bad in (links[1:], links + links[:1], links[:-2],
                    [pair("30601", "30601", "NaN", "0")] + links[1:],
                    [pair("30601", "30601", "wrong", "0")] + links[1:]):
            with self.assertRaises(ValueError):
                pph.correspondence(bad)

    def test_resource_evidence_does_not_assert_identification_or_alter_protocol(self):
        protocol = study.prior_protocol()
        before = json.dumps(protocol)
        current = study.readiness(protocol)
        self.assertEqual(json.dumps(protocol), before)
        self.assertEqual(len(current["causal"]["blockers"]), 9)
        self.assertEqual(len(current["economic"]["blockers"]), 8)
        for key in ("causal_effect", "icer", "qaly_gain"):
            self.assertIsNone(current[key])
        evidence = {r["gate"]: r["status"] for r in current["economic"]["blockers"]}
        for gate in ("resource_quantities", "unit_costs_and_price_year"):
            self.assertEqual(evidence[gate], "insufficient")
        self.assertEqual(evidence["identified_effects"], "missing")


class ConcurrentServices(unittest.TestCase):
    def test_publication_dates_cannot_time_local_services(self):
        releases = {
            "pharmacy-statement.html": b'{"datePublished": "2024-04-24T08:00:00.0000000Z"}',
            "vecs-statement.html": b'{"datePublished": "2024-07-04T03:51:00.0000000Z"}',
        }
        context = study.service_context(releases)
        for invalid in (b"{}", releases["pharmacy-statement.html"] * 2,
                        b'{"datePublished": "2024-04-24T08:00:00"}'):
            with self.assertRaises(ValueError):
                study.service_context(dict(releases, **{"pharmacy-statement.html": invalid}))
        self.assertEqual(context["pharmacy_pilot"]["publication_fy"], "2023-24")
        self.assertTrue(context["pharmacy_pilot"]["publication_in_HPF76"])
        self.assertEqual(context["virtual_emergency_care"]["publication_fy"], "2024-25")
        self.assertFalse(context["virtual_emergency_care"]["publication_in_HPF76"])
        for item in context.values():
            self.assertIsNone(item["local_start"])
            self.assertEqual(item["overlap_with_local_service_use"], "unknown")
            self.assertFalse(item["exposure_assigned"])
