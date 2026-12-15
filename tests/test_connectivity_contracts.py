"""Track 01 row-contract qualification; synthetic evidence only, no analytics.

The extension is composed with the existing shared definitions in memory. These
tests intentionally do not implement source admission, spatial operations,
cross-row estimators, or a second production validator.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry

from tools.check_contracts import FORMATS, load_json


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts/track-01/0.1.0"
FIXTURE = ROOT / "fixtures/connectivity/minimal.json"


class ConnectivityContractAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared = load_json(ROOT / "contracts/0.1.0/schema.json")
        cls.extension = load_json(CONTRACT / "schema.json")
        cls.catalogue = load_json(CONTRACT / "catalogue.json")
        cls.fixture = load_json(FIXTURE)
        cls.shared_names = set(shared["$defs"])
        cls.definitions = {**shared["$defs"], **cls.extension["$defs"]}
        cls.validators = {}
        for name in cls.catalogue["tables"]:
            schema = {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "$defs": cls.definitions,
                "$ref": f"#/$defs/{name}",
            }
            Draft202012Validator.check_schema(schema)
            cls.validators[name] = Draft202012Validator(
                schema, registry=Registry(), format_checker=FORMATS
            )

    def observation(self, identifier="individual_pass"):
        return deepcopy(next(
            row for row in self.fixture["tables"]["connectivity_observation"]["rows"]
            if row["observation_id"] == identifier
        ))

    def discrepancy(self, identifier="individual_failure_fraction"):
        return deepcopy(next(
            row for row in self.fixture["tables"]["coverage_discrepancy"]["rows"]
            if row["discrepancy_id"] == identifier
        ))

    def accepted(self, table, row):
        errors = [e.message for e in self.validators[table].iter_errors(row)]
        self.assertEqual(errors, [])

    def rejected(self, table, row):
        self.assertTrue(list(self.validators[table].iter_errors(row)),
                        "An invalid Track 01 row was accepted")

    def test_extension_owns_two_rows_and_no_shared_definitions(self):
        self.assertEqual(set(self.catalogue["tables"]),
                         {"connectivity_observation", "coverage_discrepancy"})
        self.assertFalse(self.shared_names & set(self.extension["$defs"]))
        self.assertTrue(all(name in self.catalogue["tables"] or
                            name.startswith("connectivity_")
                            for name in self.extension["$defs"]))

    def test_all_synthetic_rows_conform(self):
        for table, data in self.fixture["tables"].items():
            for index, row in enumerate(data["rows"]):
                with self.subTest(table=table, index=index):
                    self.accepted(table, row)

    def test_observation_key_preserves_source_support(self):
        self.assertEqual(
            self.catalogue["tables"]["connectivity_observation"]["primary_key"],
            ["source_release_id", "source_record_id", "metric_support_id"],
        )

    def test_discrepancy_area_reference_has_full_vintage(self):
        fks = self.catalogue["tables"]["coverage_discrepancy"]["foreign_keys"]
        area_fk = next(fk for fk in fks if fk["table"] == "area")
        self.assertEqual(area_fk["fields"],
                         ["area_type", "area_code", "geography_version"])
        self.assertEqual(area_fk["fields"], area_fk["references"])

    def test_every_catalogued_measure_has_an_explicit_status(self):
        for table, spec in self.catalogue["tables"].items():
            properties = self.definitions[table]["properties"]
            required = self.definitions[table]["required"]
            for measure in spec["measures"]:
                self.assertIn(measure["value"], properties)
                self.assertIn(measure["status"], properties)
                self.assertIn(measure["status"], required)

    def test_unknown_columns_and_numeric_identifiers_are_rejected(self):
        row = self.observation()
        row["subscriber_ip"] = "192.0.2.1"
        self.rejected("connectivity_observation", row)
        row = self.observation()
        row["source_record_id"] = 123
        self.rejected("connectivity_observation", row)

    def test_negative_speed_latency_and_counts_are_rejected(self):
        for field in ["upload_mbps", "rtt_ms", "n_tests"]:
            row = self.observation()
            row[field] = -1
            with self.subTest(field=field):
                self.rejected("connectivity_observation", row)

    def test_observed_zero_is_preserved(self):
        row = self.observation()
        row.update(upload_mbps=0, rtt_ms=0)
        self.accepted("connectivity_observation", row)

    def test_null_and_status_cannot_disagree(self):
        row = self.observation()
        row["upload_status"] = "unknown"
        self.rejected("connectivity_observation", row)
        row = self.observation()
        row["rtt_ms"] = None
        self.rejected("connectivity_observation", row)

    def test_each_metric_status_is_required(self):
        row = self.observation()
        del row["rtt_status"]
        self.rejected("connectivity_observation", row)

    def test_upload_and_uncollected_rtt_remain_separate(self):
        row = self.observation("individual_unknown")
        self.assertEqual(row["upload_status"], "not_collected")
        self.assertEqual(row["rtt_status"], "observed")
        row = self.observation()
        row.update(rtt_ms=None, rtt_status="not_collected",
                   source_rtt_metric=None, source_rtt_unit=None)
        self.accepted("connectivity_observation", row)

    def test_numeric_measure_requires_source_name_and_unit(self):
        for field in ["source_upload_metric", "source_upload_unit"]:
            row = self.observation()
            row[field] = None
            with self.subTest(field=field):
                self.rejected("connectivity_observation", row)

    def test_tile_means_cannot_claim_individual_joint_support(self):
        row = self.observation("tile_pass")
        row["joint_support"] = "same_test"
        self.rejected("connectivity_observation", row)
        row = self.observation("tile_pass")
        row["statistic_kind"] = "individual"
        self.rejected("connectivity_observation", row)

    def test_tile_centroid_cannot_replace_native_polygon(self):
        row = self.observation("tile_pass")
        row["geometry"] = struct.pack("<BIdd", 1, 1, 150.0, -30.0).hex()
        self.rejected("connectivity_observation", row)

    def test_unverified_source_latency_is_not_labelled_rtt(self):
        row = self.observation("tile_pass")
        self.assertEqual(row["source_latency_ms"], 100)
        self.assertIsNone(row["rtt_ms"])
        self.assertEqual(row["rtt_status"], "unknown")
        self.assertIsNone(row["source_rtt_metric"])
        self.assertEqual(row["source_latency_metric"], "avg_lat_ms")
        self.assertEqual(row["latency_context"], "source_default")
        self.assertEqual(row["time_normalization"], "calendar_interval_utc")
        self.assertIsNone(row["source_timezone"])

    def test_loaded_latency_is_separate_from_default_latency(self):
        row = self.observation("tile_pass")
        self.assertEqual(row["source_latency_ms"], 100)
        self.assertEqual(row["loaded_download_latency_ms"], 150)
        self.assertEqual(row["loaded_upload_latency_ms"], 200)
        self.accepted("connectivity_observation", row)

    def test_cell_positions_cannot_be_performance_observations(self):
        row = self.observation("cell_position_only")
        row.update(upload_mbps=5, upload_status="observed",
                   source_upload_metric="imagined", source_upload_unit="Mbps")
        self.rejected("connectivity_observation", row)

    def test_source_native_observation_has_no_invented_area_assignment(self):
        row = self.observation("city_aggregate")
        row.update(area_type="SA1", area_code="00001", geography_version="ASGS2021")
        self.rejected("connectivity_observation", row)

    def test_unknown_crs_and_non_utc_time_are_rejected(self):
        row = self.observation()
        row["native_crs"] = "unknown"
        self.rejected("connectivity_observation", row)
        row = self.observation()
        row["observed_start"] = "2025-01-01T00:00:00+10:00"
        self.rejected("connectivity_observation", row)

    def test_quantile_and_setting_correction_are_explicit(self):
        row = self.observation("tile_pass")
        row["statistic_kind"] = "quantile"
        self.rejected("connectivity_observation", row)
        row.update(quantile=0.5, quantile_status="observed")
        self.accepted("connectivity_observation", row)
        row = self.observation()
        row["setting_correction"] = "synthetic correction v1 from in_vehicle"
        self.rejected("connectivity_observation", row)
        row["value_status"] = "estimated"
        self.accepted("connectivity_observation", row)

    def test_rates_require_positive_evaluated_denominator(self):
        row = self.discrepancy()
        row["evaluated_denominator"] = 0
        self.rejected("coverage_discrepancy", row)
        row = self.discrepancy()
        row["value"] = 1.01
        self.rejected("coverage_discrepancy", row)

    def test_individual_test_denominators_cannot_be_fractional(self):
        row = self.discrepancy()
        row.update(numerator=1.5, value=0.5)
        self.rejected("coverage_discrepancy", row)

    def test_mean_tile_flag_is_binary_and_support_scoped(self):
        row = self.discrepancy("tile_pass_flag")
        self.assertEqual(row["metric_support_id"], "tile-pass-support")
        row["value"] = 0.5
        self.rejected("coverage_discrepancy", row)
        row = self.discrepancy("tile_pass_flag")
        row["evaluated_denominator"] = 10
        self.rejected("coverage_discrepancy", row)

    def test_population_screening_retains_both_denominators(self):
        row = self.discrepancy("population_screening")
        self.assertEqual(row["value"], 0.25)
        self.assertEqual(row["numerator"], 100)
        self.assertEqual(row["evaluated_denominator"], 400)
        self.assertEqual(row["unknown_denominator"], 100)
        self.assertEqual(row["total_denominator"], 500)
        self.assertEqual(row["numerator"] / row["total_denominator"], 0.20)
        self.assertEqual(row["denominator_unit"], "persons")

    def test_audit_length_is_not_a_failure_fraction(self):
        row = self.discrepancy("audit_length")
        self.assertEqual(row["value"], 120)
        self.assertEqual(row["unit"], "m")
        row["unit"] = "fraction"
        self.rejected("coverage_discrepancy", row)

    def test_unknown_carrier_cannot_claim_operator_scope(self):
        row = self.discrepancy("tile_pass_flag")
        row["network_scope"] = "operator"
        self.rejected("coverage_discrepancy", row)
        row = self.discrepancy("tile_pass_flag")
        row["operator_id"] = "invented-operator"
        self.rejected("coverage_discrepancy", row)

    def test_legacy_regime_and_research_only_scenario_remain_explicit(self):
        row = self.discrepancy()
        self.assertEqual(row["coverage_regime"], "carrier_legacy")
        row["standard_tier"] = "good"
        self.rejected("coverage_discrepancy", row)
        row = self.discrepancy()
        row["threshold_scenario"]["interpretation"] = "clinically_validated"
        self.rejected("coverage_discrepancy", row)

    def test_source_latency_scenario_is_distinct_from_rtt_scenario(self):
        individual = self.discrepancy()["threshold_scenario"]
        tile = self.discrepancy("tile_pass_flag")["threshold_scenario"]
        self.assertEqual(individual["latency_measure"], "rtt_ms")
        self.assertEqual(tile["latency_measure"], "source_latency_ms")
        self.assertEqual(tile["latency_context"], "source_default")

    def test_unavailable_uncertainty_cannot_have_numeric_bounds(self):
        row = self.discrepancy("tile_pass_flag")
        row.update(uncertainty_lower=0, uncertainty_lower_status="estimated")
        self.rejected("coverage_discrepancy", row)

    def test_fraction_uncertainty_bounds_stay_in_unit_interval(self):
        row = self.discrepancy()
        row.update(uncertainty_status="available", uncertainty_method="cluster_bootstrap",
                   uncertainty_lower=0, uncertainty_lower_status="estimated",
                   uncertainty_upper=1.1, uncertainty_upper_status="estimated",
                   confidence_level=0.95, confidence_level_status="estimated")
        self.rejected("coverage_discrepancy", row)

    def test_mean_tile_flag_cannot_invent_a_sampling_interval(self):
        row = self.discrepancy("tile_pass_flag")
        row.update(uncertainty_status="available", uncertainty_method="cluster_bootstrap",
                   uncertainty_lower=0, uncertainty_lower_status="estimated",
                   uncertainty_upper=1, uncertainty_upper_status="estimated",
                   confidence_level=0.95, confidence_level_status="estimated")
        self.rejected("coverage_discrepancy", row)

    def test_loaded_latency_scenario_requires_loaded_context(self):
        row = self.discrepancy()
        row["threshold_scenario"].update(latency_measure="loaded_upload_latency_ms",
                                         latency_context="unloaded")
        self.rejected("coverage_discrepancy", row)

    def test_exclusion_counts_are_closed_nonnegative_integers(self):
        row = self.discrepancy()
        row["exclusion_counts"]["duplicate"] = -1
        self.rejected("coverage_discrepancy", row)
        row = self.discrepancy()
        row["exclusion_counts"]["unreviewed_reason"] = 1
        self.rejected("coverage_discrepancy", row)

    def test_scenario_hashes_match_the_declared_synthetic_scenarios(self):
        for row in self.fixture["tables"]["coverage_discrepancy"]["rows"]:
            canonical = json.dumps(row["threshold_scenario"], sort_keys=True,
                                   separators=(",", ":"), ensure_ascii=False)
            self.assertEqual(row["scenario_hash"],
                             hashlib.sha256(canonical.encode()).hexdigest())

    def test_fixture_independence_is_known_only_for_repeat_clusters(self):
        observations = self.fixture["tables"]["connectivity_observation"]["rows"]
        repeat = [r for r in observations if r["cluster_id"] == "repeat-cluster-1"]
        self.assertEqual(len(repeat), 2)
        self.assertEqual(sum(r["n_tests"] for r in repeat), 2)
        self.assertEqual(len({r["cluster_id"] for r in repeat}), 1)
        for row in observations:
            if row["evidence_kind"] == "tile_aggregate":
                self.assertIsNone(row["n_independent_units"])
                self.assertEqual(row["n_independent_units_status"], "unknown")


if __name__ == "__main__":
    unittest.main()
