"""Independent timing, completeness and denominator checks; no online calls."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import intervention_history as history


def inventory_fixture():
    rows = [
        {"attributes": {"OBJECTID": 12, "MBSP_ID": "MBSP-QLD-034", "State": "QLD",
                        "Round": "Round 1", "Location": "Goldsborough Valley",
                        "Grantee": "Telstra", "LGA": "Cairns", "Site_Status": "Complete",
                        "Completion_Date": "Jun, 2018"},
         "geometry": {"x": 145.76, "y": -17.19}},
        {"attributes": {"OBJECTID": 31, "MBSP_ID": "MBSP-QLD-099", "State": "QLD",
                        "Round": "Round 1", "Location": "Synthetic site",
                        "Grantee": "Optus", "LGA": "Tablelands", "Site_Status": "On Hold",
                        "Completion_Date": None},
         "geometry": {"x": 145.5, "y": -17.4}},
    ]
    features = {"geometryType": "esriGeometryPoint", "spatialReference": {"wkid": 4326},
                "features": rows}
    return {
        "layer": {"id": 1, "type": "Feature Layer", "geometryType": "esriGeometryPoint",
                  "extent": {"spatialReference": {"wkid": 4326}}, "maxRecordCount": 2000,
                  "fields": [{"name": name, "type": "esriFieldTypeOID" if name == "OBJECTID"
                              else "esriFieldTypeString"} for name in rows[0]["attributes"]]},
        "terms": {"licenseInfo": '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY</a>'},
        "count_before": {"count": 2}, "count_after": {"count": 2},
        "ids_before": {"objectIdFieldName": "OBJECTID", "objectIds": [12, 31]},
        "ids_after": {"objectIdFieldName": "OBJECTID", "objectIds": [31, 12]},
        "features_before": copy.deepcopy(features), "features_after": copy.deepcopy(features),
    }


def outage_html(fields=None, count=1, total=318, duplicate=False):
    values = {
        "Reference": "IM123", "Outage title": "Synthetic regional outage", "Outage type": "Significant local outage",
        "Start date of outage": "16/12/2026", "Start time of outage": "05:27 AEDT",
        "End date of outage": "17/12/2026", "End time of outage": "11:05 AEDT",
        "Duration of outage": "29.38", "Affected suburbs/towns": "Synthetic town",
        "Affected states/territories": "QLD", "Affected postcodes": "4868",
        "Types of services affected": "Mobile data; Mobile voice",
        "Number of each type of services affected": "Mobile data 2523; Mobile voice 2523",
        "Number of premises affected": "Information not available – no technical visibility",
        "Carrier or carriage service provider responsible for resolving outage": "Optus",
        "Date and time entry first published": "17/12/2026",
        "Date and time entry last rectified": "17/12/2026",
    }
    if fields:
        values.update(fields)
    body = ''.join(
        '<p><span class="Results__result-label">' + k + '<span>:</span></span>'
        '<span class="Results__result-value">' + v + '</span></p>' for k, v in values.items()
    )
    card = '<div data-testid="outage-result-0">' + body + '</div>'
    if duplicate:
        card += '<div data-testid="outage-result-1">' + body + '</div>'
    return (f'<html><p>Showing {count} of {total}</p>' + card + '</html>').encode()


class InventoryTests(unittest.TestCase):
    def test_complete_is_not_live_date(self):
        result = history.qualify_inventory(inventory_fixture(), "fnq")
        self.assertEqual(result["record_count"], 2)
        self.assertEqual(result["completion_date_nonempty_count"], 1)
        self.assertEqual(result["actual_operational_dates_established"], 0)
        self.assertFalse(result["untreated_controls_established"])

    def test_national_allows_other_states(self):
        data = inventory_fixture()
        for key in ("features_before", "features_after"):
            data[key]["features"][1]["attributes"].update(State="WA", LGA="Synthetic WA")
        result = history.qualify_inventory(data, "national")
        self.assertEqual(result["by_state"], {"QLD": 1, "WA": 1})
        with self.assertRaisesRegex(ValueError, "outside"):
            history.qualify_inventory(data, "fnq")

    def test_fnq_filter_does_not_hide_source_completeness(self):
        data = inventory_fixture()
        for key in ("features_before", "features_after"):
            data[key]["features"][1]["attributes"]["LGA"] = "Brisbane"
        result = history.qualify_inventory(data, "fnq")
        self.assertEqual(result["source_record_count"], 2)
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["excluded_from_region_count"], 1)

    def test_source_terms_required(self):
        data = inventory_fixture()
        data["terms"]["licenseInfo"] = "Download publicly"
        with self.assertRaisesRegex(ValueError, "licence absent"):
            history.qualify_inventory(data, "fnq")

    def test_membership_and_attribute_drift_fail(self):
        for field in ("count_after", "ids_after", "features_after"):
            with self.subTest(field=field):
                data = inventory_fixture()
                if field == "count_after":
                    data[field]["count"] = 3
                elif field == "ids_after":
                    data[field]["objectIds"] = [12, 32]
                else:
                    data[field]["features"][0]["attributes"]["Completion_Date"] = "Jul, 2018"
                with self.assertRaises(ValueError):
                    history.qualify_inventory(data, "fnq")

    def test_missing_geometry_and_transfer_limit_fail(self):
        for change in ("geometry", "limit"):
            data = inventory_fixture()
            if change == "geometry":
                data["features_before"]["features"][0]["geometry"] = None
            else:
                data["features_before"]["exceededTransferLimit"] = True
            with self.assertRaises(ValueError):
                history.qualify_inventory(data, "fnq")

    def test_duplicate_site_fails(self):
        data = inventory_fixture()
        data["features_before"]["features"][1]["attributes"]["MBSP_ID"] = "MBSP-QLD-034"
        with self.assertRaisesRegex(ValueError, "duplicate funded-site"):
            history.qualify_inventory(data, "fnq")

    def test_offline_replay_and_tamper(self):
        data = inventory_fixture()
        sequence = iter(history.json_bytes(data[n]) for n, _ in history.inventory_requests("fnq"))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "capture"
            history.acquire_inventory(target, "fnq", fetch=lambda _: next(sequence))
            receipt_hash = history.digest((target / "qualification.json").read_bytes())
            self.assertEqual(history.verify_inventory(target, receipt_hash)["record_count"], 2)
            (target / "features_before.json").write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                history.verify_inventory(target, receipt_hash)

    def test_national_requires_regional_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "regional inventory"):
                history.acquire_inventory(Path(tmp) / "national", "national",
                                          fetch=lambda _: self.fail("must not access network"))

    def test_output_is_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "output exists"):
                history.acquire_inventory(Path(tmp), "fnq", fetch=lambda _: b'{}')


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.assets = Path(self.temp.name)
        raw = b"Synthetic independently reviewed operational-status source"
        (self.assets / "source.txt").write_bytes(raw)
        self.ledger = {
            "format": "intervention_evidence_ledger_v1",
            "sources": [{"id": "report", "path": "source.txt", "sha256": hashlib.sha256(raw).hexdigest(),
                         "byte_count": len(raw), "url": "https://example.test/report",
                         "use_permission": "internal_noncommercial", "terms_locator": "page 2"}],
            "claims": [{"id": "site-a", "source_id": "report", "locator": "page 13 table 1",
                        "subject": "Synthetic A", "operator": "Telstra", "kind": "operational_by",
                        "period_start": "2019-06-01", "period_end_exclusive": "2019-07-01"}],
        }

    def test_operational_by_is_one_sided_unknown_timing(self):
        result = history.assess_history(self.ledger, self.assets)
        row = result["claims"][0]
        self.assertIsNone(row["commissioning_lower"])
        self.assertEqual(row["commissioning_upper_exclusive"], "2019-07-01")
        self.assertEqual(row["commissioning_status"], "upper_bound_only")
        self.assertEqual(row["regional_treatment_status"], "unknown")
        self.assertEqual(result["commissioning_intervals"], 0)
        self.assertEqual(result["causal_readiness"], "not_estimable")
        self.assertIsNone(result["effect"])

    def test_forecast_cannot_complete_bound(self):
        forecast = copy.deepcopy(self.ledger["claims"][0])
        forecast.update(id="forecast", kind="forecast", period_start="2018-05-26",
                        period_end_exclusive="2018-05-27")
        self.ledger["claims"].append(forecast)
        result = history.assess_history(self.ledger, self.assets)
        self.assertEqual(result["operational_upper_bounds"], 1)
        self.assertTrue(all(r["commissioning_lower"] is None for r in result["claims"]))

    def test_absence_untested_and_completion_are_not_controls(self):
        for kind in ("observed_not_operational", "untested", "administrative_complete"):
            self.ledger["claims"][0]["kind"] = kind
            result = history.assess_history(self.ledger, self.assets)
            self.assertFalse(result["claims"][0]["untreated_control_eligible"])
            self.assertIsNone(result["claims"][0]["commissioning_upper_exclusive"])

    def test_supported_actual_interval_retains_precision(self):
        self.ledger["claims"][0]["kind"] = "operational_interval"
        result = history.assess_history(self.ledger, self.assets)
        row = result["claims"][0]
        self.assertEqual(row["commissioning_lower"], "2019-06-01")
        self.assertEqual(row["commissioning_upper_exclusive"], "2019-07-01")
        self.assertEqual(result["commissioning_intervals"], 1)
        self.assertFalse(row["untreated_control_eligible"])

    def test_unreviewed_rights_block_evidence_admission(self):
        self.ledger["sources"][0]["use_permission"] = "unreviewed"
        result = history.assess_history(self.ledger, self.assets)
        self.assertEqual(result["operational_upper_bounds"], 0)
        self.assertIsNone(result["claims"][0]["commissioning_upper_exclusive"])

    def test_name_does_not_supply_funded_id(self):
        row = history.assess_history(self.ledger, self.assets)["claims"][0]
        self.assertIsNone(row["funded_site_id"])
        self.ledger["claims"][0]["funded_site_id"] = "MBSP-QLD-034"
        with self.assertRaisesRegex(ValueError, "identity evidence"):
            history.assess_history(self.ledger, self.assets)

    def test_invalid_period_duplicate_claim_and_changed_source_fail(self):
        for change in ("period", "duplicate", "hash"):
            with self.subTest(change=change):
                ledger = copy.deepcopy(self.ledger)
                if change == "period":
                    ledger["claims"][0]["period_end_exclusive"] = "2019-06-01"
                elif change == "duplicate":
                    ledger["claims"].append(ledger["claims"][0])
                else:
                    ledger["sources"][0]["sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    history.assess_history(ledger, self.assets)


class OutageTests(unittest.TestCase):
    def test_known_time_arithmetic_and_service_overlap(self):
        result = history.parse_optus_preview(outage_html())
        row = result["events"][0]
        self.assertEqual(row["duration_seconds"], 106680)  # 29h38m independently specified
        self.assertEqual(row["start_utc"], "2026-12-15T18:27:00+00:00")
        self.assertEqual(row["end_utc"], "2026-12-17T00:05:00+00:00")
        self.assertEqual(row["service_counts"], {"Mobile data": 2523, "Mobile voice": 2523})
        self.assertIsNone(row["unique_people_affected"])
        self.assertFalse(result["analytical_admission"])

    def test_visible_subset_not_entire_register(self):
        result = history.parse_optus_preview(outage_html())
        self.assertEqual(result["parsed_events"], 1)
        self.assertEqual(result["register_total_displayed"], 318)
        self.assertFalse(result["complete_register_acquired"])

    def test_source_duration_cannot_be_decimal_hours(self):
        for duration in ("29.633333", "29.39", "29.99"):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                history.parse_optus_preview(outage_html({"Duration of outage": duration}))

    def test_ambiguous_timezone_or_reversed_outage_fails(self):
        for fields in ({"Start time of outage": "05:27"}, {"End date of outage": "15/12/2026"}):
            with self.assertRaises(ValueError):
                history.parse_optus_preview(outage_html(fields))

    def test_count_and_duplicate_identity_fail(self):
        with self.assertRaisesRegex(ValueError, "count"):
            history.parse_optus_preview(outage_html(count=5))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            history.parse_optus_preview(outage_html(count=2, duplicate=True))

    def test_missing_service_type_fails(self):
        with self.assertRaisesRegex(ValueError, "categories"):
            history.parse_optus_preview(outage_html({"Number of each type of services affected": "Mobile voice 2523"}))


if __name__ == "__main__":
    unittest.main()
