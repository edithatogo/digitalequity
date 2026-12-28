# SPDX-License-Identifier: Apache-2.0
"""Known-answer native support and aggregation checks; no real observations."""

import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.native_support import (assess_outcome_pair, assess_retained_outcome_pair,
                                  build_index, build_outcome_grid,
                                  exact_support_key, rollup_counts, build_integrated_grid,
                                  materialise_integrated_grid, verify_materialised_grid)


def block(mb, sa1, sa2, sa3, persons, category="Residential", support="spatial"):
    return {
        "mb_code_2021": mb, "mb_category": category,
        "sa1_code_2021": sa1, "sa2_code_2021": sa2, "sa3_code_2021": sa3,
        "state_code_2021": "3", "published_area_sqkm": "1" if support == "spatial" else "",
        "persons_2021": str(persons), "dwellings_2021": "1" if support == "spatial" else "",
        "support": support, "count_status": "observed_perturbed",
        "dwelling_status": "observed_perturbed" if support == "spatial" else "not_applicable",
    }


def fixture():
    return [
        block("30000000001", "30000000101", "300000101", "30001", 5),
        block("30000000002", "30000000101", "300000101", "30001", 7),
        block("30000000003", "30000000102", "300000101", "30001", 0),
        block("30000000004", "30000000201", "300000201", "30002", 9),
        block("30000000005", "30000009999", "300009999", "39999", 3,
              "NOUSUALRESIDENCE", "special_purpose"),
    ]


def count(code, value, status="observed"):
    return {
        "area_type": "SA1", "area_code": code, "geography_version": "ASGS2021",
        "reference_period": "2021", "period_type": "calendar_year",
        "date_precision": "year", "population_concept": "usual_resident_persons",
        "source_count": value, "source_count_status": status,
        "source_release_id": "synthetic-edition", "run_id": "synthetic-run",
        "allocation_method": None,
    }


class NativeSupportTests(unittest.TestCase):
    def setUp(self):
        self.index = build_index(fixture())

    def test_native_parent_and_mass_conservation(self):
        self.assertEqual(self.index["parents"]["SA1"]["30000000101"], "30001")
        self.assertEqual(self.index["population"]["SA1"]["30000000101"], 12)
        self.assertEqual(self.index["population"]["SA3"], {"30001": 12, "30002": 9})
        self.assertEqual(self.index["persons_spatial"], 21)
        self.assertEqual(self.index["persons_special"], 3)
        self.assertNotIn("39999", self.index["parents"]["SA3"])
        self.assertEqual(build_index(reversed(fixture())), self.index)

    def test_duplicate_block_rejected(self):
        with self.assertRaises(ValueError):
            build_index(fixture() + [fixture()[0]])

    def test_conflicting_parent_rejected(self):
        rows = fixture()
        rows[1]["sa2_code_2021"] = "300000201"
        with self.assertRaises(ValueError):
            build_index(rows)

    def test_exact_area_and_period_are_both_required(self):
        row = count("30000000101", 12)
        self.assertEqual(exact_support_key(self.index, row),
                         ("SA1", "30000000101", "ASGS2021", "2021", "calendar_year", "year"))
        for field, value in (("geography_version", "ASGS2016"),
                             ("area_type", "LGA"), ("area_code", "unknown"),
                             ("period_type", "unknown"), ("date_precision", "unknown")):
            changed = {**row, field: value}
            self.assertIsNone(exact_support_key(self.index, changed), field)
        self.assertNotEqual(exact_support_key(self.index, {**row, "reference_period": "2022"}),
                            exact_support_key(self.index, row))

    def test_complete_counts_and_observed_zero(self):
        result = rollup_counts(self.index, "SA1", [
            count("30000000101", 12), count("30000000102", 0), count("30000000201", 9),
        ])
        self.assertEqual([r["source_count"] for r in result], [12, 9])
        self.assertEqual([r["source_count_status"] for r in result], ["observed", "observed"])

    def test_missing_and_suppressed_are_not_reconstructed(self):
        result = rollup_counts(self.index, "SA1", [
            count("30000000101", None, "suppressed"), count("30000000102", 0),
        ])
        self.assertEqual([r["source_count"] for r in result], [None, None])
        self.assertEqual([r["source_count_status"] for r in result], ["suppressed", "unknown"])
        self.assertNotIn("known_subtotal", result[0])

    def test_wrong_concept_or_edition_or_period_rejected(self):
        a = count("30000000101", 12)
        b = count("30000000102", 0)
        for field, value in (("population_concept", "abs_erp"),
                             ("reference_period", "2022"),
                             ("source_release_id", "other"),
                             ("geography_version", "ASGS2016"),
                             ("allocation_method", "estimated_area_weights")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                rollup_counts(self.index, "SA1", [a, {**b, field: value}])

    def test_duplicate_unknown_and_contradictory_count_rejected(self):
        a = count("30000000101", 12)
        for rows in ([a, a], [count("30000009999", 3)],
                     [{**a, "source_count_status": "suppressed"}],
                     [{**a, "source_count": 13}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                rollup_counts(self.index, "SA1", rows)



class OutcomeSupportTests(unittest.TestCase):
    def setUp(self):
        self.index = build_index(fixture())
        self.row = {
            "area_type": "SA3", "area_code": "30001", "geography_version": "ASGS2021",
            "native_support": "SA3/30001/ASGS2021",
            "source_release_id": "fictional-release", "source_revision": "fictional-v1",
            "outcome_id": "fictional-rate", "outcome_definition_version": "fictional-definition",
            "measure_type": "crude_rate", "subgroup_id": "all-persons",
            "period_start": "2021-07-01T00:00:00Z", "period_end": "2022-07-01T00:00:00Z",
            "period_type": "financial_year", "date_precision": "year",
            "source_period_label": "2021-22", "observation_window_type": "annual",
            "window_dependency": "nonoverlapping",
            "value": 12.5, "value_status": "observed", "value_unit": "events_per_1000_persons",
            "numerator": 10, "numerator_status": "observed", "numerator_unit": "events",
            "denominator": 800, "denominator_status": "observed", "denominator_unit": "persons",
            "rate_multiplier": 1000, "rate_multiplier_status": "observed",
            "reference_population_id": None, "item_definition_version": None,
            "suppression_reason": None,
        }
        self.later = {**self.row, "period_start": "2022-07-01T00:00:00+00:00",
                      "period_end": "2023-07-01T00:00:00Z", "source_period_label": "2022-23"}
        self.basis = {key: self.row[key] for key in (
            "source_release_id", "source_revision", "outcome_id",
            "outcome_definition_version", "measure_type", "subgroup_id")}
        self.basis.update(denominator_basis="published_erp", geographic_attribution="residence",
                          review_receipt_sha256="a" * 64)

    def compare(self, left=None, right=None, left_basis=None, right_basis=None):
        return assess_outcome_pair(self.index, left or self.row, right or self.later,
                                   left_basis or self.basis, right_basis or self.basis)

    def retained(self, *, first=None, second=None, **changes):
        evidence = {
            "source_definition": b"Fictional events per thousand\n",
            "producer_manifest": b"Fictional producer v1\n",
            "terms": b"Fictional terms v1\n",
        }
        fields = ("area_type", "area_code", "geography_version", "native_support",
                  "period_start", "period_end", "period_type", "date_precision",
                  "source_period_label", "observation_window_type", "window_dependency")
        document = {
            "schema": "dhe-outcome-definition-pair-v1",
            "decision": "definition_reviewed",
            "review_id": "fictional-review-01",
            "input_class": "synthetic_fixture",
            **{k + "_sha256": hashlib.sha256(v).hexdigest() for k, v in evidence.items()},
            **{k: v for k, v in self.basis.items() if k != "review_receipt_sha256"},
            **{k: self.row[k] for k in (
                "value_unit", "numerator_unit", "denominator_unit", "rate_multiplier",
                "rate_multiplier_status", "reference_population_id", "item_definition_version")},
            "ordered_supports": [{k: row[k] for k in fields}
                                 for row in (first or self.row, second or self.later)],
            **changes,
        }
        encoded = (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()
        return dict(evidence, input_class="synthetic_fixture", review_receipt=encoded,
                    expected_review_sha256=hashlib.sha256(encoded).hexdigest())

    def test_retained_definition_known_answer(self):
        packet = self.retained()
        digest = "42b0445222afcb183e796040a2a2866b3b196bd629c840523d670118558e02c7"
        self.assertEqual(len(packet["review_receipt"]), 1624)
        self.assertEqual(packet["expected_review_sha256"], digest)
        pair = assess_retained_outcome_pair(self.index, self.row, self.later, **packet)
        self.assertTrue(pair["retained_definition_bytes_matched"])
        self.assertEqual(pair["review_receipt_sha256"], [digest, digest])
        self.assertTrue(pair["descriptive_comparison_eligible"])
        self.assertEqual(pair["temporal_relation"], "adjacent_before")
        for field in ("review_receipts_verified_here", "numerical_reconstruction_permitted",
                      "causal_identification_granted", "publication_authorised"):
            self.assertIs(pair[field], False)
        for key in ("source_definition", "producer_manifest", "terms"):
            self.assertEqual(pair[key + "_sha256"], hashlib.sha256(packet[key]).hexdigest())

    def test_retained_definition_requires_the_independent_pin_and_all_files(self):
        packet = self.retained()
        for field in ("source_definition", "producer_manifest", "terms", "review_receipt"):
            for bad in (b"", b"  ", None, bytearray(packet[field]), packet[field] + b" "):
                with self.subTest(field=field, bad=type(bad)), self.assertRaises(ValueError):
                    assess_retained_outcome_pair(self.index, self.row, self.later,
                                                 **{**packet, field: bad})
        for pin in (None, "", "f" * 64, packet["expected_review_sha256"].upper()):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                assess_retained_outcome_pair(self.index, self.row, self.later,
                                             **dict(packet, expected_review_sha256=pin))

    def test_retained_definition_rejects_rehashed_inconsistent_receipts(self):
        for change in ({"schema": "new"}, {"review_id": " "}, {"decision": "held"},
                       {"outcome_id": "other"}, {"review_receipt_sha256": "a" * 64},
                       {"geographic_attribution": "unknown"}, {"denominator_basis": "unknown"},
                       {"rate_multiplier": 1000.0}, {"source_definition_sha256": "b" * 64},
                       {"producer_manifest_sha256": "c" * 64}, {"terms_sha256": "d" * 64},
                       {"ordered_supports": []}, {"input_class": "admitted_outcome_candidate"},
                       {"publication_authorised": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                assess_retained_outcome_pair(self.index, self.row, self.later,
                                             **self.retained(**change))
        packet = self.retained()
        raw = packet["review_receipt"]
        for data in (raw.rstrip(), b'{"decision":"held",' + raw[1:], b"[]", b"\xff"):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                assess_retained_outcome_pair(self.index, self.row, self.later,
                                             **dict(packet, review_receipt=data,
                                                    expected_review_sha256=hashlib.sha256(
                                                        data).hexdigest()))

    def test_retained_definition_binds_both_native_windows_and_all_units(self):
        packet = self.retained()
        fields = ("source_release_id", "source_revision", "outcome_id",
                  "outcome_definition_version", "measure_type", "subgroup_id", "value_unit",
                  "numerator_unit", "denominator_unit", "rate_multiplier",
                  "rate_multiplier_status", "reference_population_id", "item_definition_version",
                  "area_type", "area_code", "geography_version", "native_support",
                  "period_start", "period_end", "period_type", "date_precision",
                  "source_period_label", "observation_window_type", "window_dependency")
        for side in (0, 1):
            for key in fields:
                with self.subTest(side=side, key=key), self.assertRaises(ValueError):
                    pair = [dict(self.row), dict(self.later)]
                    pair[side][key] = 1000.0 if key == "rate_multiplier" else "changed"
                    assess_retained_outcome_pair(self.index, *pair, **packet)
        with self.assertRaises(ValueError):
            assess_retained_outcome_pair(self.index, self.later, self.row, **packet)

    def test_retained_definition_preserves_holds(self):
        withheld = dict(self.later, value=None, value_status="suppressed",
                        suppression_reason="fictional withholding")
        for right, reason in ((withheld, "published_value_not_observed"),
                              (self.row, "same_or_dependent_observation_windows"),
                              (dict(self.later, period_end="2023-06-30T00:00:00Z"),
                               "unqualified_calendar_window")):
            with self.subTest(reason=reason):
                result = assess_retained_outcome_pair(self.index, self.row, right,
                                                       **self.retained(second=right))
                self.assertTrue(result["retained_definition_bytes_matched"])
                self.assertIn(reason, result["reasons"])
                self.assertFalse(result["descriptive_comparison_eligible"])
                self.assertFalse(result["publication_authorised"])

    def test_retained_definition_separates_actions_and_synthetic_classes(self):
        from unittest.mock import patch

        packet = dict(self.retained(), input_class="admitted_outcome_candidate")
        with patch.dict("os.environ", {}, clear=True), self.assertRaisesRegex(
                ValueError, "GitHub Actions"):
            assess_retained_outcome_pair(self.index, self.row, self.later, **packet)
        with self.assertRaises(ValueError):
            assess_retained_outcome_pair(self.index, self.row, self.later,
                                         **dict(packet, input_class="unspecified"))

    def test_adjacent_half_open_periods_and_reviewed_measure(self):
        result = self.compare()
        self.assertEqual(result["temporal_relation"], "adjacent_before")
        self.assertEqual(result["disposition"], "compatible_published_descriptive_pair")
        self.assertTrue(result["descriptive_comparison_eligible"])
        self.assertFalse(result["causal_identification_granted"])
        self.assertFalse(result["publication_authorised"])
        self.assertNotIn("difference", result)

    def test_same_period_and_overlapping_windows_not_independent(self):
        same = self.compare(right=self.row)
        self.assertEqual(same["temporal_relation"], "same")
        self.assertFalse(same["descriptive_comparison_eligible"])
        overlap = self.compare(right={**self.later, "period_start": "2022-01-01T00:00:00Z"})
        self.assertEqual(overlap["temporal_relation"], "overlap")
        self.assertFalse(overlap["descriptive_comparison_eligible"])
        rolling = self.compare(right={**self.later, "window_dependency": "overlapping"})
        self.assertFalse(rolling["descriptive_comparison_eligible"])

    def test_area_and_measure_support_not_interchangeable(self):
        different_area = {**self.later, "area_code": "30002", "native_support": "SA3/30002/ASGS2021"}
        for row in (different_area, {**self.later, "value_unit": "events_per_100000_persons"},
                    {**self.later, "rate_multiplier": 100000},
                    {**self.later, "period_type": "calendar_year"}):
            with self.subTest(row=row):
                self.assertFalse(self.compare(right=row)["descriptive_comparison_eligible"])

    def test_denominator_and_attribution_are_explicit(self):
        for key, value in (("denominator_basis", "census_usual_residents"),
                           ("geographic_attribution", "provider")):
            with self.subTest(key=key):
                self.assertFalse(self.compare(right_basis={**self.basis, key: value})
                                 ["descriptive_comparison_eligible"])
        with self.assertRaises(ValueError):
            self.compare(right_basis={**self.basis, "denominator_basis": "unknown"})

    def test_edition_binding_and_reference_population(self):
        changed = {**self.later, "source_revision": "fictional-v2"}
        with self.assertRaises(ValueError):
            self.compare(right=changed)
        self.assertFalse(self.compare(right=changed,
                                     right_basis={**self.basis, "source_revision": "fictional-v2"})
                         ["descriptive_comparison_eligible"])
        left = {**self.row, "measure_type": "direct_standardised_rate",
                "reference_population_id": "fictional-standard-a"}
        right = {**self.later, "measure_type": "direct_standardised_rate",
                 "reference_population_id": "fictional-standard-b"}
        basis = {**self.basis, "measure_type": "direct_standardised_rate"}
        self.assertFalse(self.compare(left, right, basis, basis)["descriptive_comparison_eligible"])

    def test_published_rate_with_suppressed_numerator_stays_published(self):
        left = {**self.row, "numerator": None, "numerator_status": "suppressed",
                "suppression_reason": "fictional withholding"}
        result = self.compare(left=left)
        self.assertTrue(result["descriptive_comparison_eligible"])
        self.assertFalse(result["numerical_reconstruction_permitted"])
        self.assertEqual(result["left_statuses"]["numerator"], "suppressed")
        withheld = {**left, "value": None, "value_status": "suppressed"}
        self.assertFalse(self.compare(left=withheld)["descriptive_comparison_eligible"])

    def test_invalid_intervals_and_inconsistent_values_refused(self):
        for row in (
            {**self.later, "period_end": self.later["period_start"]},
            {**self.later, "period_start": "2022-07-01T00:00:00.0000001Z"},
            {**self.later, "period_start": "2022-07-01T00:00:00+10:00"},
            {**self.later, "value_status": "suppressed"},
            {**self.later, "denominator": -1},
            {**self.later, "native_support": "SA3/30002/ASGS2021"},
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.compare(right=row)

    def test_observed_zero_and_estimated_disposition(self):
        self.assertTrue(self.compare(left={**self.row, "value": 0, "numerator": 0})
                        ["descriptive_comparison_eligible"])
        estimated = self.compare(left={**self.row, "value_status": "estimated"})
        self.assertFalse(estimated["descriptive_comparison_eligible"])
        self.assertEqual(estimated["left_statuses"]["value"], "estimated")


    def test_annual_label_must_match_complete_reviewed_utc_window(self):
        short = {**self.later, "period_end": "2022-08-01T00:00:00Z"}
        wrong_label = {**self.later, "source_period_label": "2023-24"}
        local_calendar = {**self.later, "period_start": "2022-06-30T14:00:00Z",
                          "period_end": "2023-06-30T14:00:00Z"}
        for row in (short, wrong_label, local_calendar):
            with self.subTest(row=row):
                self.assertFalse(self.compare(right=row)["descriptive_comparison_eligible"])

    def test_quarterly_complete_utc_windows_are_comparable(self):
        left = {**self.row, "period_type": "quarter", "date_precision": "quarter",
                "observation_window_type": "quarterly", "source_period_label": "2022-Q1",
                "period_start": "2022-01-01T00:00:00Z", "period_end": "2022-04-01T00:00:00Z"}
        right = {**left, "source_period_label": "2022-Q2", "period_start": "2022-04-01T00:00:00Z",
                 "period_end": "2022-07-01T00:00:00Z"}
        self.assertTrue(self.compare(left, right)["descriptive_comparison_eligible"])
        self.assertFalse(self.compare(left, {**right, "period_end": "2022-07-02T00:00:00Z"})
                         ["descriptive_comparison_eligible"])



class LongitudinalGridTests(unittest.TestCase):
    def setUp(self):
        existing = OutcomeSupportTests()
        existing.setUp()
        self.index, self.row, self.later = existing.index, existing.row, existing.later
        fields = ("value_unit", "numerator_unit", "denominator_unit", "rate_multiplier",
                  "rate_multiplier_status", "reference_population_id", "item_definition_version")
        self.basis = {**existing.basis, **{k: self.row[k] for k in fields}}
        self.basis["producer_manifest_sha256"] = "b" * 64
        self.basis["terms_sha256"] = "c" * 64
        period_fields = ("period_start", "period_end", "period_type", "date_precision",
                         "source_period_label", "observation_window_type", "window_dependency")
        self.periods = [{k: r[k] for k in period_fields} for r in (self.row, self.later)]
        self.second = {**self.later, "area_code": "30002", "native_support": "SA3/30002/ASGS2021",
                       "value": 0, "numerator": 0}
        self.withheld = {**self.later, "value": None, "value_status": "suppressed",
                         "numerator": None, "numerator_status": "suppressed",
                         "suppression_reason": "fictional withholding"}
        self.series = [
            {"series_id": "rate", "basis": self.basis, "rows": [self.row, self.withheld, self.second]},
            {"series_id": "other", "basis": {**self.basis, "outcome_id": "other-outcome"},
             "rows": [{**self.row, "outcome_id": "other-outcome"},
                      {**self.second, "outcome_id": "other-outcome", "value_status": "estimated"}]},
        ]

    def grid(self, series=None, periods=None, areas=None, input_class="synthetic_fixture"):
        return build_outcome_grid(self.index, area_type="SA3",
                                  area_codes=areas if areas is not None else ["30001", "30002"],
                                  periods=periods if periods is not None else self.periods,
                                  series=series if series is not None else self.series,
                                  input_class=input_class)

    def test_expected_grid_retains_every_cell_and_original_status(self):
        grid = self.grid()
        self.assertEqual(grid["expected_cells"], 8)
        self.assertEqual(grid["expected_area_periods"], 4)
        self.assertEqual(grid["cell_status_counts"],
                         {"absent_from_supplied_input": 3, "estimated": 1, "observed": 3, "suppressed": 1})
        cells = {(r["area_code"], r["period_start"], r["series_id"]): r for r in grid["cells"]}
        withheld = cells["30001", "2022-07-01T00:00:00Z", "rate"]
        self.assertEqual(withheld["cell_status"], "suppressed")
        self.assertEqual(withheld["observation"], self.withheld)
        self.assertEqual(cells["30002", "2022-07-01T00:00:00Z", "rate"]["observation"]["value"], 0)
        absent = cells["30002", "2021-07-01T00:00:00Z", "rate"]
        self.assertEqual(absent["cell_status"], "absent_from_supplied_input")
        self.assertIsNone(absent["observation"])
        self.assertIsNone(absent["source_row_sha256"])
        self.assertEqual(grid["all_series_observed_area_periods"], 1)
        self.assertFalse(grid["scientific_admission_granted"])
        self.assertFalse(grid["publication_authorised"])
        self.assertFalse(grid["source_review_verified_here"])

    def test_input_order_does_not_change_panel_and_outputs_are_detached(self):
        original = self.grid()
        reversed_series = [{**s, "rows": list(reversed(s["rows"]))} for s in reversed(self.series)]
        self.assertEqual(original, self.grid(series=reversed_series,
                                             periods=list(reversed(self.periods)),
                                             areas=["30002", "30001"]))
        original["cells"][0]["observation"] = None
        self.assertEqual(self.series[0]["rows"][0], self.row)
        self.assertIsNotNone(self.grid()["cells"][0]["observation"])

    def test_duplicate_cell_refused_even_if_utc_spelling_differs(self):
        duplicate = {**self.row, "period_start": "2021-07-01T00:00:00+00:00"}
        with self.assertRaises(ValueError):
            self.grid(series=[{**self.series[0], "rows": [self.row, duplicate]}])

    def test_incompatible_measure_or_source_basis_is_not_silently_joined(self):
        for change in ({"value_unit": "events_per_100000_persons"},
                       {"source_revision": "other-edition"},
                       {"rate_multiplier": 100000},
                       {"area_code": "39999", "native_support": "SA3/39999/ASGS2021"},
                       {"window_dependency": "overlapping"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.grid(series=[{**self.series[0], "rows": [self.row, {**self.later, **change}]}])
        with self.assertRaises(ValueError):
            self.grid(series=[self.series[0], {**self.series[0], "series_id": "duplicate"}])

    def test_incomplete_or_ambiguous_expected_grid_refused(self):
        for periods in ([self.periods[0], self.periods[0]],
                        [self.periods[0], {**self.periods[1], "period_end": "2022-08-01T00:00:00Z"}],
                        [self.periods[0], {**self.periods[1], "source_period_label": "2023-24",
                                          "period_start": "2023-07-01T00:00:00Z",
                                          "period_end": "2024-07-01T00:00:00Z"}]):
            with self.subTest(periods=periods), self.assertRaises(ValueError):
                self.grid(periods=periods)
        for areas in (["30001", "30001"], ["39999"], ["30001"]):
            with self.subTest(areas=areas), self.assertRaises(ValueError):
                self.grid(areas=areas)

    def test_empty_series_is_explicit_not_observed_zero(self):
        empty = {**self.series[0], "rows": []}
        grid = self.grid(series=[empty])
        self.assertEqual(grid["cell_status_counts"], {"absent_from_supplied_input": 4})
        self.assertEqual(grid["all_series_observed_area_periods"], 0)
        self.assertEqual(grid["series"][0]["basis"], self.basis)
        self.assertTrue(all(c["observation"] is None for c in grid["cells"]))

    def test_declared_real_source_requires_actions_context(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"GITHUB_ACTIONS": "false"}):
            with self.assertRaises(ValueError):
                self.grid(input_class="admitted_outcome_candidate")



class IntegratedGridTests(unittest.TestCase):
    def setUp(self):
        prior = LongitudinalGridTests()
        prior.setUp()
        self.index, self.periods, self.outcomes = prior.index, prior.periods, prior.series
        self.arguments = {
            "area_type": "SA3", "area_codes": ["30001", "30002"],
            "periods": self.periods, "outcome_series": self.outcomes,
            "input_class": "synthetic_fixture",
        }
        pins = {k: "d" * 64 for k in
                ("review_receipt_sha256", "producer_manifest_sha256", "terms_sha256")}
        self.covariate = {
            "schema_version": "0.1.0", "source_release_id": "fictional-context", "run_id": "fictional-cov-run",
            "area_type": "SA3", "area_code": "30001", "geography_version": "ASGS2021",
            "variable_id": "fictional-deprivation", "definition_version": "fictional-v1",
            "stratum_id": "all", "unit": "index_points", "native_support": "SA3:ASGS2021",
            "reference_period": "2021-22", "period_type": "financial_year", "date_precision": "year",
            "value": 0, "value_status": "observed", "numerator": None, "numerator_status": "not_applicable",
            "denominator": None, "denominator_status": "not_applicable",
        }
        cb = {k: self.covariate[k] for k in ("source_release_id", "run_id", "variable_id",
              "definition_version", "stratum_id", "unit", "native_support")}
        cb.update(pins, denominator_basis="not_applicable", geographic_attribution="area_population",
                  period_semantics="complete_utc_calendar_window")
        self.exposure = {
            "schema_version": "0.1.0", "source_release_id": None, "run_id": "fictional-exp-run",
            "area_type": "SA3", "area_code": "30001", "geography_version": "ASGS2021",
            **{k: self.periods[0][k] for k in ("period_start", "period_end", "period_type",
                                               "date_precision", "source_period_label")},
            "exposure_definition_version": "fictional-commissioning-v1",
            "network_scope_id": "fictional-network", "intensity_unit": "site_count",
            "coverage_regime": "unknown", "regime_bridge_id": None, "allocation_method": "native",
            "feature_source_hashes": [{"source_release_id": "fictional-sites", "sha256": "e" * 64}],
            "intervention_ids": [], "treatment_status": "unknown", "treatment_cohort_id": None,
            "cohort_status": "unknown", "treatment_date_lower": None, "treatment_date_upper": None,
            "treatment_date_precision": "unknown", "comparison_eligible": False,
            "eligibility_reason": "fictional incomplete inventory", "uncertainty_type": "unknown",
            "intensity": None, "intensity_status": "unknown", "intensity_lower": None,
            "intensity_lower_status": "unknown", "intensity_upper": None, "intensity_upper_status": "unknown",
            "eligible_population_persons": 12, "eligible_population_persons_status": "observed",
            "unevaluated_population_persons": 12, "unevaluated_population_persons_status": "observed",
        }
        eb = {k: self.exposure[k] for k in ("source_release_id", "run_id", "exposure_definition_version",
              "network_scope_id", "intensity_unit", "coverage_regime", "regime_bridge_id",
              "allocation_method", "feature_source_hashes")}
        eb.update(pins)
        self.context = [
            {"series_id": "deprivation", "kind": "covariate", "basis": cb, "rows": [self.covariate]},
            {"series_id": "commissioning", "kind": "exposure", "basis": eb, "rows": [self.exposure]},
        ]

    def build(self, context=None, **overrides):
        return build_integrated_grid(self.index, **{**self.arguments, **overrides},
                                     context_series=self.context if context is None else context)

    def test_exact_context_join_preserves_outcomes_and_absent_exposures(self):
        result = self.build()
        self.assertEqual(result["expected_cells"], 16)
        self.assertEqual(result["expected_area_periods"], 4)
        self.assertEqual(result["cell_status_counts"],
                         {"absent_from_supplied_input": 9, "estimated": 1,
                          "observed": 4, "suppressed": 1, "unknown": 1})
        by_key = {(r["area_code"], r["period_start"], r["series_id"]): r for r in result["cells"]}
        self.assertEqual(by_key["30001", "2021-07-01T00:00:00Z", "deprivation"]["observation"], self.covariate)
        self.assertEqual(by_key["30001", "2021-07-01T00:00:00Z", "commissioning"]["observation"], self.exposure)
        absent = by_key["30001", "2022-07-01T00:00:00Z", "commissioning"]
        self.assertEqual(absent["cell_status"], "absent_from_supplied_input")
        self.assertIsNone(absent["observation"])
        self.assertFalse(result["causal_identification_granted"])
        self.assertFalse(result["publication_authorised"])
        self.assertEqual(result["all_series_observed_area_periods"], 0)
        self.assertEqual(result, self.build(context=list(reversed(self.context))))

    def test_reject_context_alias_duplicate_and_incompatible_support(self):
        c, e = self.context
        for bad in (
            [{**c, "series_id": "rate"}],
            [c, {**c, "series_id": "alias"}],
            [{**c, "rows": [self.covariate, self.covariate]}],
            [{**c, "rows": [{**self.covariate, "reference_period": "2021"}]}],
            [{**c, "rows": [{**self.covariate, "native_support": "LGA:ASGS2021"}]}],
            [{**c, "rows": [{**self.covariate, "unit": "persons"}]}],
            [{**c, "basis": {**c["basis"], "period_semantics": "point_in_time"}}],
            [{**e, "rows": [{**self.exposure, "period_end": "2022-08-01T00:00:00Z"}]}],
            [{**e, "rows": [{**self.exposure, "feature_source_hashes": []}]}],
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.build(context=bad)

    def test_unknown_exposure_cannot_be_treated_as_zero_or_control(self):
        e = self.context[1]
        for change in ({"intensity": 0, "intensity_status": "observed"},
                       {"comparison_eligible": True}, {"treatment_cohort_id": "invented"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build(context=[{**e, "rows": [{**self.exposure, **change}]}])

    def test_context_status_nulls_and_explicit_empty_series(self):
        c = self.context[0]
        with self.assertRaises(ValueError):
            self.build(context=[{**c, "rows": [{**self.covariate, "value_status": "suppressed"}]}])
        result = self.build(context=[{**c, "rows": []}])
        self.assertEqual(result["expected_cells"], 12)
        self.assertTrue(all(r["observation"] is None for r in result["cells"]
                            if r["series_id"] == "deprivation"))

    def test_physical_candidate_preserves_typed_values_and_original_rows(self):
        import json
        import tempfile
        import pyarrow.parquet as pq
        from tools.source_readiness import sha256
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "candidate"
            result = materialise_integrated_grid(self.index, output=output,
                                                 context_series=self.context, **self.arguments)
            table = pq.read_table(output / "integrated-panel.parquet")
            self.assertEqual(table.num_rows, 16)
            self.assertEqual(result["outputs"][0]["sha256"], sha256(output / "integrated-panel.parquet"))
            self.assertEqual(result["row_count"], 16)
            self.assertEqual(result["cell_status_counts"], self.build()["cell_status_counts"])
            self.assertEqual(str(table.schema.field("value").type), "double")
            self.assertEqual(table.column("value").null_count, 11)
            self.assertEqual(table.schema.metadata[b"digitalequity.publication_authorised"], b"false")
            decoded = table.to_pylist()
            self.assertEqual([json.loads(r["observation_json"]) if r["observation_json"] else None
                              for r in decoded], [r["observation"] for r in self.build()["cells"]])
            self.assertTrue(any(r["series_id"] == "deprivation" and r["value"] == 0
                                and r["cell_status"] == "observed" for r in decoded))
            self.assertTrue(all(r["value"] is None for r in decoded if r["series_id"] == "commissioning"))
            with self.assertRaises(ValueError):
                materialise_integrated_grid(self.index, output=output,
                                            context_series=self.context, **self.arguments)



    def test_retained_artifact_replay_requires_exact_receipt_and_inputs(self):
        import json
        import tempfile
        from tools.source_readiness import sha256
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "candidate"
            result = materialise_integrated_grid(self.index, output=output,
                                                 context_series=self.context, **self.arguments)
            receipt = output / "receipt.json"
            pin = sha256(receipt)
            files = {p.name: sha256(p) for p in output.iterdir()}
            verified = verify_materialised_grid(self.index, output=output, expected_receipt_sha256=pin,
                                                context_series=self.context, **self.arguments)
            self.assertEqual(verified["status"], "retained_panel_replay_verified")
            self.assertEqual(verified["receipt_sha256"], pin)
            self.assertEqual(verified["row_count"], 16)
            self.assertFalse(verified["catalogue_registration"])
            self.assertEqual(files, {p.name: sha256(p) for p in output.iterdir()})
            self.assertEqual(result["frame"]["area_codes"], ["30001", "30002"])
            self.assertEqual(len(result["frame"]["periods"]), 2)
            with self.assertRaises(ValueError):
                verify_materialised_grid(self.index, output=output, expected_receipt_sha256="0" * 64,
                                         context_series=self.context, **self.arguments)
            changed = [{**self.context[0], "rows": [{**self.covariate, "value": 1}]}, self.context[1]]
            with self.assertRaises(ValueError):
                verify_materialised_grid(self.index, output=output, expected_receipt_sha256=pin,
                                         context_series=changed, **self.arguments)
            table = output / "integrated-panel.parquet"
            original = table.read_bytes()
            table.write_bytes(original + b"changed")
            with self.assertRaises(ValueError):
                verify_materialised_grid(self.index, output=output, expected_receipt_sha256=pin,
                                         context_series=self.context, **self.arguments)
            table.write_bytes(original)
            forged = json.loads(receipt.read_text())
            forged["catalogue_registration"] = True
            receipt.write_text(json.dumps(forged))
            with self.assertRaises(ValueError):
                verify_materialised_grid(self.index, output=output, expected_receipt_sha256=sha256(receipt),
                                         context_series=self.context, **self.arguments)


if __name__ == "__main__":
    unittest.main()
