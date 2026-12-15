"""Acceptance tests for public contract behaviour, using synthetic records only."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.check_contracts import ROOT, load_json, validate_bundle


class ContractAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = load_json(ROOT / "fixtures/contracts/minimal.json")

    def setUp(self):
        self.data = deepcopy(self.fixture)

    def rows(self, table):
        return self.data["tables"][table]["rows"]

    def accepted(self):
        self.assertEqual(validate_bundle(self.data), [])

    def rejected(self, fragment):
        errors = validate_bundle(self.data)
        self.assertTrue(errors, "Invalid contract was accepted")
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_complete_synthetic_bundle(self):
        self.accepted()

    def test_validation_does_not_open_a_network_socket(self):
        with patch("socket.socket", side_effect=AssertionError("Network attempted")):
            self.accepted()

    def test_duplicate_composite_area_key_is_rejected(self):
        self.rows("area").append(deepcopy(self.rows("area")[0]))
        self.rejected("duplicate primary key")

    def test_leading_zero_identifier_remains_a_string(self):
        codes = [r["area_code"] for r in self.rows("area")]
        self.assertIn("00123", codes)
        self.accepted()

    def test_same_code_in_different_vintages_is_valid(self):
        rows = [r for r in self.rows("area") if r["area_code"] == "00123"]
        self.assertGreaterEqual(len({r["geography_version"] for r in rows}), 2)
        self.accepted()

    def test_numeric_geographic_code_is_rejected(self):
        self.rows("area")[0]["area_code"] = 123
        self.rejected("schema")

    def test_missing_vintage_is_rejected(self):
        del self.rows("population")[0]["geography_version"]
        self.rejected("schema")

    def test_cross_vintage_reference_is_rejected(self):
        self.rows("population")[0]["geography_version"] = "ASGS1900"
        self.rejected("foreign key")

    def test_unstated_crs_is_rejected(self):
        del self.data["tables"]["area"]["geo"]["columns"]["geometry"]["crs"]
        self.rejected("schema")

    def test_mislabelled_datum_is_rejected(self):
        self.data["tables"]["area"]["geo"]["columns"]["geometry"]["crs"]["name"] = "GDA94"
        self.rejected("crs")

    def test_suppressed_value_cannot_be_numeric(self):
        r = self.rows("population")[0]
        r["source_count_status"] = "suppressed"
        r["source_count"] = 0
        self.rejected("source_count")

    def test_observed_value_cannot_be_null(self):
        r = self.rows("population")[0]
        r["source_count_status"] = "observed"
        r["source_count"] = None
        self.rejected("source_count")

    def test_explicit_observed_zero_is_valid(self):
        r = self.rows("population")[0]
        r["source_count"] = 0
        r["source_count_status"] = "observed"
        self.accepted()

    def test_crosswalk_lost_population_is_rejected(self):
        self.rows("area_crosswalk")[0]["weight"] = 0.10
        self.rejected("crosswalk mass")

    def test_crosswalk_inconsistent_residual_is_rejected(self):
        self.rows("area_crosswalk")[0]["uncovered_weight"] = 0.10
        self.rejected("crosswalk residual")

    def test_residual_mass_is_counted_once(self):
        rows = self.rows("area_crosswalk")
        first = rows[0]
        group = [r for r in rows if all(r[k] == first[k] for k in (
            "source_area_type", "source_area_code", "source_geography_version",
            "target_area_type", "target_geography_version", "weight_basis", "reference_period",
        ))]
        self.assertEqual(len(group), 2)
        for r, weight in zip(group, [0.2, 0.7]):
            r["weight"], r["uncovered_weight"] = weight, 0.1
        self.accepted()

    def test_unreachable_is_not_a_zero_minute_route(self):
        r = self.rows("route_time")[0]
        r["route_status"] = "unreachable"
        r["duration_s"] = 0
        self.rejected("route")

    def test_stale_facility_version_is_rejected(self):
        self.rows("route_time")[0]["facility_version"] = "nonexistent-version"
        self.rejected("foreign key")

    def test_zero_minute_reachable_route_is_valid(self):
        r = self.rows("route_time")[0]
        r.update(route_status="reachable", duration_s=0, duration_s_status="estimated",
                 distance_m=0, distance_m_status="estimated")
        self.accepted()

    def test_legacy_prediction_cannot_claim_standard_tier(self):
        r = self.rows("coverage_prediction")[0]
        r["coverage_regime"] = "carrier_legacy"
        r["standard_tier"] = "good"
        self.rejected("coverage")

    def test_prediction_cannot_borrow_another_operator_domain(self):
        self.rows("coverage_prediction")[0]["operator_id"] = "wrong-operator"
        self.rejected("coverage domain")

    def test_client_details_cannot_enter_radio_inventory(self):
        self.rows("radio_site")[0]["client_name"] = "Synthetic restricted field"
        self.rejected("schema")

    def test_unknown_column_is_rejected(self):
        self.rows("facility")[0]["unreviewed_attribute"] = 1
        self.rejected("schema")

    def test_metadata_only_source_cannot_feed_a_run(self):
        metadata = next(r for r in self.rows("source_release") if r["receipt_status"] == "metadata_only")
        self.rows("run_manifest")[0]["inputs"][0]["source_release_id"] = metadata["source_release_id"]
        self.rejected("source admission")

    def test_metadata_only_source_cannot_feed_canonical_rows(self):
        metadata = next(r for r in self.rows("source_release") if r["receipt_status"] == "metadata_only")
        self.rows("population")[0]["source_release_id"] = metadata["source_release_id"]
        self.rejected("source admission")

    def test_manifest_hash_must_match_the_source_receipt(self):
        self.rows("run_manifest")[0]["inputs"][0]["sha256"] = "0" * 64
        self.rejected("input hash")

    def test_verified_asset_needs_a_hash(self):
        source = next(r for r in self.rows("source_release") if r["receipt_status"] == "verified_asset")
        source["sha256"] = None
        self.rejected("schema")

    def test_invalid_calendar_date_is_rejected(self):
        self.rows("run_manifest")[0]["created_at"] = "2026-02-30T00:00:00Z"
        self.rejected("created_at")

    def test_non_utc_timestamp_is_rejected(self):
        self.rows("run_manifest")[0]["created_at"] = "2026-12-15T00:00:00+10:00"
        self.rejected("created_at")

    def test_reversed_validity_interval_is_rejected(self):
        self.rows("area")[0].update(valid_from="2026-12-15", valid_to="2026-01-01")
        self.rejected("half-open interval")

    def test_source_url_cannot_embed_credentials(self):
        self.rows("source_release")[0]["landing_url"] = "https://user:password@example.invalid/"
        self.rejected("landing_url")

    def test_row_source_must_belong_to_its_run(self):
        second = deepcopy(next(r for r in self.rows("source_release") if r["receipt_status"] == "verified_asset"))
        second["source_release_id"] = "second_eligible_source"
        self.rows("source_release").append(second)
        row = next(r for r in self.rows("population") if r["run_id"] is not None)
        row["source_release_id"] = second["source_release_id"]
        self.rejected("run provenance")

    def test_licence_report_cannot_invent_a_source(self):
        self.rows("run_manifest")[0]["source_licence_report"][0]["source_release_id"] = "nonexistent_source"
        self.rejected("licence report")

    def test_licence_report_cannot_upgrade_source_permissions(self):
        self.rows("run_manifest")[0]["source_licence_report"][0]["redistribution_status"] = "permitted"
        self.rejected("licence report")

    def test_licence_report_must_cover_all_inputs(self):
        second = deepcopy(next(r for r in self.rows("source_release") if r["receipt_status"] == "verified_asset"))
        second["source_release_id"] = "second_eligible_source"
        self.rows("source_release").append(second)
        run = self.rows("run_manifest")[0]
        new_input = deepcopy(run["inputs"][0])
        new_input["source_release_id"] = second["source_release_id"]
        run["inputs"].append(new_input)
        self.rejected("licence report")

    def test_integer_spelling_cannot_overflow_a_double(self):
        self.rows("covariate")[0]["value"] = 10 ** 400
        self.rejected("DOUBLE")


class StrictJsonAcceptance(unittest.TestCase):
    def test_nonfinite_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            for token in ["NaN", "Infinity", "-Infinity", "1e9999"]:
                p.write_text('{"weight":' + token + '}')
                with self.subTest(token=token), self.assertRaises(ValueError):
                    load_json(p)

    def test_duplicate_json_member_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text('{"area_code":"00123","area_code":"123"}')
            with self.assertRaises(ValueError):
                load_json(p)

    def test_integer_spelling_cannot_bypass_numeric_range(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text('{"value":' + str(10 ** 400) + '}')
            with self.assertRaisesRegex(ValueError, "DOUBLE"):
                load_json(p)

    def test_malformed_envelope_returns_json_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            for value in [[], None, {"tables": []}, {"tables": {"area": {"rows": 7}}}]:
                with self.subTest(value=value):
                    p.write_text(json.dumps(value))
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "tools/check_contracts.py"), "--fixture", str(p)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(json.loads(result.stdout)["status"], "failed")
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
