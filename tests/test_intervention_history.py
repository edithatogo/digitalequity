"""Independent timing, completeness and denominator checks; no online calls."""

import copy
import csv
import hashlib
import io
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

    def test_legacy_truthy_values_cannot_assert_reviewed_identity(self):
        for value in (True, 7, "", " ", "MBSP-QLD-034"):
            with self.subTest(value=value):
                ledger = copy.deepcopy(self.ledger)
                ledger["claims"][0].update(funded_site_id=value, identity_evidence=True)
                with self.assertRaises(ValueError):
                    history.assess_history(ledger, self.assets)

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


class AdjudicationTests(unittest.TestCase):
    """Known-answer histories use synthetic sources and a verified inventory."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.assets = Path(self.temp.name)
        source = b"Synthetic source: first mobile service began during June 2019."
        terms = b"Synthetic permission for internal research."
        (self.assets / "source.txt").write_bytes(source)
        (self.assets / "terms.txt").write_bytes(terms)
        data = inventory_fixture()
        sequence = iter(history.json_bytes(data[n]) for n, _ in history.inventory_requests("fnq"))
        history.acquire_inventory(self.assets / "inventory", "fnq", fetch=lambda _: next(sequence))
        receipt_hash = history.digest((self.assets / "inventory/qualification.json").read_bytes())
        self.ledger = {
            "format": "intervention_evidence_ledger_v2",
            "inventory": {"directory": "inventory", "receipt_sha256": receipt_hash},
            "sources": [{
                "id": "report", "path": "source.txt", "sha256": history.digest(source),
                "byte_count": len(source), "url": "https://example.test/report",
                "use_permission": "internal_noncommercial", "permission_basis": "Synthetic permission fixture",
                "published_on": "2019-08-15", "retrieved_at": "2026-12-18T10:00:00+00:00",
                "source_revision": "Synthetic v1",
                "terms_asset": {"path": "terms.txt", "sha256": history.digest(terms),
                                "byte_count": len(terms), "url": "https://example.test/terms",
                                "locator": "Synthetic permission paragraph"},
            }],
            "claims": [{
                "id": "first", "source_id": "report", "locator": "Synthetic paragraph 1",
                "evidence_excerpt": "first mobile service began during June 2019",
                "subject": "Goldsborough Valley", "operator": "Telstra",
                "programme": "MBSP", "programme_round": "Round 1",
                "service_scope": "mobile voice and data; technology unspecified",
                "geography": {"kind": "source_locality", "name": "Goldsborough Valley",
                              "state": "QLD", "vintage": None},
                "kind": "operational_interval", "period_start": "2019-06-01",
                "period_end_exclusive": "2019-07-01", "funded_site_id": "MBSP-QLD-034",
                "identity_evidence": {"source_id": "report", "locator": "Synthetic named locality",
                                      "method": "reviewed_programme_site",
                                      "inventory_receipt_sha256": receipt_hash,
                                      "operator": "Telstra", "locality": "Goldsborough Valley",
                                      "programme": "MBSP", "programme_round": "Round 1"},
            }],
        }

    def add_claim(self, identity, kind, start, end, **extra):
        claim = copy.deepcopy(self.ledger["claims"][0])
        claim.update(id=identity, kind=kind, period_start=start, period_end_exclusive=end, **extra)
        self.ledger["claims"].append(claim)
        return claim

    def assess(self):
        return history.assess_history(self.ledger, self.assets)

    def test_verified_identity_and_original_context_are_retained(self):
        result = self.assess()
        row = result["claims"][0]
        self.assertEqual(row["identity_status"], "inventory_bound_reviewed")
        self.assertEqual(row["identity_evidence"], self.ledger["claims"][0]["identity_evidence"])
        self.assertEqual(row["geography"], self.ledger["claims"][0]["geography"])
        self.assertEqual(row["evidence_excerpt"], self.ledger["claims"][0]["evidence_excerpt"])
        self.assertEqual(result["adjudications"][0]["commissioning_lower"], "2019-06-01")
        self.assertEqual(result["adjudicated_commissioning_intervals"], 1)
        self.assertFalse(result["complete_network_history"])
        self.assertEqual(result["control_areas_established"], 0)

    def test_actual_observations_after_source_capture_are_refused(self):
        for kind in ("operational_interval", "operational_by", "observed_not_operational",
                     "service_withdrawal", "service_restoration", "technology_reversal"):
            with self.subTest(kind=kind):
                ledger = copy.deepcopy(self.ledger)
                ledger["claims"][0].update(kind=kind, period_start="2035-01-01",
                                            period_end_exclusive="2035-02-01")
                with self.assertRaisesRegex(ValueError, "observation.*source capture"):
                    history.assess_history(ledger, self.assets)

    def test_future_forecast_does_not_become_actual_timing(self):
        self.ledger["claims"][0].update(kind="forecast", period_start="2035-01-01",
                                        period_end_exclusive="2035-02-01")
        result = self.assess()
        item = result["adjudications"][0]
        self.assertEqual(item["status"], "unknown")
        self.assertIsNone(item["commissioning_lower"])
        self.assertIsNone(item["commissioning_upper_exclusive"])
        self.assertEqual(result["claims"][0]["asserted_period_start"], "2035-01-01")
        self.assertEqual(result["causal_readiness"], "not_estimable")

    def test_coarse_actual_interval_overlapping_capture_keeps_original_precision(self):
        self.ledger["claims"][0].update(period_start="2026-12-01",
                                        period_end_exclusive="2027-01-01")
        item = self.assess()["adjudications"][0]
        self.assertEqual(item["status"], "interval_evidenced")
        self.assertEqual(item["commissioning_lower"], "2026-12-01")
        self.assertEqual(item["commissioning_upper_exclusive"], "2027-01-01")

    def test_capture_boundary_retains_possible_local_date_without_assigning_timezone(self):
        self.ledger["claims"][0].update(period_start="2026-12-19",
                                        period_end_exclusive="2026-12-20")
        # At 10:00 UTC it can already be the next date at UTC+14. The ledger
        # supplies date-only evidence, so do not assume its observation zone.
        item = self.assess()["adjudications"][0]
        self.assertEqual(item["commissioning_lower"], "2026-12-19")
        self.assertEqual(item["commissioning_upper_exclusive"], "2026-12-20")
        self.ledger["sources"][0]["retrieved_at"] = "2026-12-18T09:59:59+00:00"
        with self.assertRaisesRegex(ValueError, "observation.*source capture"):
            self.assess()

    def test_claim_uses_its_own_capture_not_the_latest_source_in_the_ledger(self):
        newer = copy.deepcopy(self.ledger["sources"][0])
        newer.update(id="later", retrieved_at="2036-01-01T10:00:00+00:00")
        self.ledger["sources"].append(newer)
        self.ledger["claims"][0].update(period_start="2035-01-01",
                                        period_end_exclusive="2035-02-01")
        with self.assertRaisesRegex(ValueError, "observation.*source capture"):
            self.assess()
        self.ledger["claims"][0]["source_id"] = "later"
        self.assertEqual(self.assess()["adjudications"][0]["status"], "interval_evidenced")

    def test_initial_publication_date_does_not_replace_capture_of_a_revision(self):
        self.ledger["sources"][0]["source_revision"] = "Synthetic updated edition"
        self.ledger["claims"][0].update(period_start="2025-06-01",
                                        period_end_exclusive="2025-07-01")
        item = self.assess()["adjudications"][0]
        self.assertEqual(item["status"], "interval_evidenced")
        self.assertEqual(item["commissioning_lower"], "2025-06-01")
        self.assertEqual(item["commissioning_upper_exclusive"], "2025-07-01")

    def test_disjoint_first_service_claims_are_an_unresolved_conflict(self):
        self.add_claim("second", "operational_interval", "2019-07-01", "2019-08-01")
        result = self.assess()
        item = result["adjudications"][0]
        self.assertEqual(item["status"], "conflicting")
        self.assertEqual(item["conflicting_claim_ids"], ["first", "second"])
        self.assertIsNone(item["commissioning_lower"])
        self.assertIsNone(item["commissioning_upper_exclusive"])
        self.assertEqual(result["adjudicated_commissioning_intervals"], 0)

    def test_compatible_intervals_preserve_the_supported_intersection(self):
        self.add_claim("narrower", "operational_interval", "2019-06-10", "2019-06-20")
        result = self.assess()["adjudications"][0]
        self.assertEqual(result["commissioning_lower"], "2019-06-10")
        self.assertEqual(result["commissioning_upper_exclusive"], "2019-06-20")
        self.assertEqual(result["status"], "interval_evidenced")

    def test_forecast_funding_and_administrative_status_never_tighten_bounds(self):
        self.ledger["claims"][0]["kind"] = "operational_by"
        for kind in ("forecast", "funding_award", "administrative_complete"):
            self.add_claim(kind, kind, "2018-01-01", "2018-01-02")
        item = self.assess()["adjudications"][0]
        self.assertEqual(item["status"], "upper_bound_only")
        self.assertIsNone(item["commissioning_lower"])
        self.assertEqual(item["commissioning_upper_exclusive"], "2019-07-01")

    def test_withdrawal_restoration_and_technology_reversal_are_separate_events(self):
        for kind, start, end in (
            ("service_withdrawal", "2019-07-01", "2019-07-02"),
            ("service_restoration", "2019-07-03", "2019-07-04"),
            ("technology_reversal", "2019-07-05", "2019-07-06"),
        ):
            self.add_claim(kind, kind, start, end)
        result = self.assess()
        item = result["adjudications"][0]
        self.assertEqual(item["commissioning_lower"], "2019-06-01")
        self.assertEqual(item["lifecycle_claim_ids"], ["service_restoration", "service_withdrawal", "technology_reversal"])
        self.assertFalse(item["continuous_service_established"])
        self.assertFalse(item["untreated_control_eligible"])

    def test_different_service_scope_cannot_create_or_resolve_a_conflict(self):
        self.add_claim("other-service", "operational_interval", "2019-07-01", "2019-08-01",
                       service_scope="separate technology")
        result = self.assess()
        self.assertEqual(len(result["adjudications"]), 2)
        self.assertTrue(all(a["status"] == "interval_evidenced" for a in result["adjudications"]))

    def test_earlier_lifecycle_evidence_conflicts_with_claimed_first_service(self):
        for kind in ("service_withdrawal", "service_restoration", "technology_reversal"):
            ledger = copy.deepcopy(self.ledger)
            claim = copy.deepcopy(ledger["claims"][0])
            claim.update(id="earlier", kind=kind, period_start="2018-05-01",
                         period_end_exclusive="2018-06-01")
            ledger["claims"].append(claim)
            with self.subTest(kind=kind):
                result = history.assess_history(ledger, self.assets)
                item = result["adjudications"][0]
                self.assertEqual(item["status"], "conflicting")
                self.assertEqual(item["conflicting_claim_ids"], ["earlier", "first"])
                self.assertIsNone(item["commissioning_lower"])
                self.assertEqual(result["adjudicated_commissioning_intervals"], 0)

    def test_conflicting_site_count_deduplicates_service_scopes(self):
        self.add_claim("first-conflict", "operational_interval", "2019-07-01", "2019-08-01")
        self.add_claim("second-scope-first", "operational_interval", "2019-06-01", "2019-07-01",
                       service_scope="separate technology")
        self.add_claim("second-scope-conflict", "operational_interval", "2019-07-01", "2019-08-01",
                       service_scope="separate technology")
        result = self.assess()
        self.assertEqual(result["conflicting_sites"], 1)
        self.assertEqual(result["conflicting_site_service_groups"], 2)

    def test_unreviewed_source_cannot_resolve_conflicting_operational_evidence(self):
        self.ledger["sources"][0]["use_permission"] = "unreviewed"
        result = self.assess()
        self.assertEqual(result["adjudicated_commissioning_intervals"], 0)
        self.assertTrue(all(a["status"] == "permission_blocked" for a in result["adjudications"]))

    def test_funded_identity_must_match_the_bound_inventory_and_source_context(self):
        changes = [
            {"funded_site_id": True}, {"funded_site_id": 4}, {"funded_site_id": " "},
            {"funded_site_id": "MBSP-QLD-404"}, {"operator": "Optus"},
            {"identity_evidence": True},
            {"identity_evidence": {"source_id": "missing", "locator": "elsewhere"}},
        ]
        for change in changes:
            with self.subTest(change=change):
                ledger = copy.deepcopy(self.ledger)
                ledger["claims"][0].update(change)
                with self.assertRaises(ValueError):
                    history.assess_history(ledger, self.assets)

    def test_unresolved_names_remain_unmatched(self):
        self.ledger["claims"][0].update(funded_site_id=None, identity_evidence=None)
        result = self.assess()
        self.assertEqual(result["claims"][0]["identity_status"], "unresolved")
        self.assertEqual(result["adjudications"], [])
        self.assertEqual(result["adjudicated_commissioning_intervals"], 0)

    def test_source_excerpt_geography_and_permission_provenance_are_required(self):
        for field in ("evidence_excerpt", "geography", "service_scope"):
            ledger = copy.deepcopy(self.ledger)
            del ledger["claims"][0][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                history.assess_history(ledger, self.assets)
        (self.assets / "terms.txt").write_bytes(b"Changed permission")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.assess()

    def test_source_publication_date_never_supplies_an_operational_bound(self):
        self.ledger["claims"][0]["kind"] = "operational_by"
        item = self.assess()["adjudications"][0]
        self.assertIsNone(item["commissioning_lower"])
        self.assertEqual(item["commissioning_upper_exclusive"], "2019-07-01")

    def test_identity_review_is_bound_to_the_exact_inventory(self):
        self.ledger["claims"][0]["identity_evidence"]["inventory_receipt_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.assess()

    def test_same_locality_in_another_programme_or_round_is_not_the_funded_asset(self):
        for change in ({"programme": "state programme"}, {"programme_round": "Round 2"}):
            ledger = copy.deepcopy(self.ledger)
            ledger["claims"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                history.assess_history(ledger, self.assets)

    def test_identity_requires_corroborating_native_geography(self):
        self.ledger["claims"][0]["geography"]["state"] = "WA"
        with self.assertRaisesRegex(ValueError, "geography"):
            self.assess()


class VodafoneQualificationTests(unittest.TestCase):
    """Synthetic provider records only; permissions are fixture assertions."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.assets = Path(self.temp.name)
        self.row = {
            "Outage title": "Synthetic outage", "Reference": "2026-999",
            "Outage type": "Significant local outage",
            "Start date of outage": "01/11/2026", "Start time of outage": "05:00 AEST",
            "End date of outage": "01/11/2026", "End time of outage": "06:11 AEST",
            "Duration of outage": "1 hr 11 min", "Affected suburb(s)/towns": "Synthetic town",
            "Affected State(s)/Territories": "QLD", "Affected postcode(s)": "4999",
            "Types of services affected": "Mobile voice, SMS and data",
            "Number of each type of service affected": "Approximately 100 voice, SMS and data services",
            "Number of premises affected": "Unknown",
            "Carrier or carriage service provider responsible for resolving outage": "TPG Telecom",
            "Cause (high-level)": "Power interruption",
            "Cause (related to a natural event or weather)": "No",
            "Additional Information": "", "Date entry first published": "02/11/2026",
            "Date entry last rectified (if relevant)": "",
        }
        self.csv_url = "https://www.vodafone.com.au/content/dam/vha/documents/others/network-outage-register.csv"
        self.manifest = {
            "format": "vodafone_outage_capture_v1", "captures": [],
            "landing_page": self.asset("landing.html", "https://www.vodafone.com.au/network/status/outage-register",
                                       ('<a href="' + self.csv_url + '">CSV</a>').encode()),
            "terms_asset": self.asset("terms.html", "https://www.vodafone.com.au/about/legal/online", b"Synthetic permission"),
            "reporting_rules": self.asset("rules.html", "https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html", b"Synthetic rules"),
            "rights": {"research_copy": "permitted", "analytical_use": "permitted",
                       "redistribution": "unreviewed", "basis": "Synthetic fixture permission only"},
            "independent_record_count": None,
        }
        self.manifest["terms_asset"]["locator"] = "Synthetic permission paragraph"
        self.manifest["reporting_rules"].update(version="Synthetic version", locator="Synthetic schedule")
        self.capture([self.row])

    def asset(self, name, url, raw, mime="text/html;charset=utf-8", stamp="2026-12-18T10:00:00+00:00"):
        (self.assets / name).write_bytes(raw)
        return {"path": name, "url": url, "byte_count": len(raw), "sha256": history.digest(raw),
                "retrieved_at": stamp, "http_metadata": {"status": 200, "final_url": url, "content_type": mime}}

    def capture(self, rows, second=None):
        self.manifest["captures"] = []
        for index, values in enumerate((rows, rows if second is None else second)):
            stream = io.StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=list(self.row))
            writer.writeheader()
            writer.writerows(values)
            self.manifest["captures"].append(self.asset(
                f"capture-{index}.csv", self.csv_url, stream.getvalue().encode(), "text/csv;charset=utf-8",
                f"2026-12-18T10:0{index}:00+00:00"))

    def qualify(self):
        return history.qualify_vodafone_capture(self.manifest, self.assets)

    def test_valid_record_keeps_native_support_without_claiming_scenario_validation(self):
        result = self.qualify()
        event = result["events"][0]
        self.assertEqual(event["duration_seconds"], 4260)
        self.assertEqual(event["start_utc"], "2026-10-31T19:00:00+00:00")
        self.assertEqual(event["end_utc"], "2026-10-31T20:11:00+00:00")
        self.assertEqual(event["source_fields"], self.row)
        self.assertTrue(event["source_record_qualified"])
        self.assertEqual(result["qualified_records"], 1)
        self.assertIsNone(event["unique_people_affected"])
        self.assertIsNone(event["tower_assignment"])
        self.assertIsNone(result["complete_register_acquired"])
        self.assertFalse(result["analytical_admission"])
        self.assertEqual(result["scenario_validation"], "not_estimable")

    def test_missing_zones_are_never_inferred_from_state_or_clocks(self):
        self.row.update({"Start time of outage": "05:00", "End time of outage": "06:11"})
        self.capture([self.row])
        event = self.qualify()["events"][0]
        self.assertIn("missing_or_unrecognised_timezone", event["issues"])
        self.assertIsNone(event["start_utc"])
        self.assertIsNone(event["duration_seconds"])
        self.assertEqual(event["naive_clock_difference_seconds"], 4260)
        self.assertFalse(event["source_record_qualified"])

    def test_explicit_source_offset_overrides_state_and_handles_seconds(self):
        self.row.update({"Start time of outage": "05:00:30 AEDT", "End time of outage": "06:11:30 AEDT"})
        self.capture([self.row])
        event = self.qualify()["events"][0]
        self.assertEqual(event["start_utc"], "2026-10-31T18:00:30+00:00")
        self.assertEqual(event["duration_seconds"], 4260)

    def test_observed_provider_button_link_is_accepted(self):
        item = self.manifest["landing_page"]
        raw = ('<vha-button href="' + self.csv_url + '">CSV</vha-button>').encode()
        (self.assets / item["path"]).write_bytes(raw)
        item.update(sha256=history.digest(raw), byte_count=len(raw))
        self.assertEqual(self.qualify()["qualified_records"], 1)

    def test_offsets_across_clock_change_and_nonpositive_period(self):
        self.row.update({"Start time of outage": "01:50 AEST", "End time of outage": "03:10 AEDT",
                         "Duration of outage": "0 hr 20 min"})
        self.capture([self.row])
        self.assertEqual(self.qualify()["events"][0]["duration_seconds"], 1200)
        for end in ("01:50 AEST", "01:49 AEST"):
            self.capture([{**self.row, "End time of outage": end}])
            self.assertIn("nonpositive_elapsed_duration", self.qualify()["events"][0]["issues"])

    def test_duration_mismatch_and_invalid_minutes_are_quarantined(self):
        for duration in ("1 hr 10 min", "1 hr 60 min", "1.11"):
            with self.subTest(duration=duration):
                self.row["Duration of outage"] = duration
                self.capture([self.row])
                event = self.qualify()["events"][0]
                self.assertFalse(event["source_record_qualified"])
                self.assertTrue(event["issues"])

    def test_publication_and_revision_dates_are_checked_without_swapping_months(self):
        for fields in ({"Date entry first published": "11/10/2026"},
                       {"Date entry last rectified (if relevant)": "01/11/2026"},
                       {"Date entry first published": "02/11/20026"},
                       {"Date entry last rectified (if relevant)": "02/11/2027"}):
            row = {**self.row, **fields}
            self.capture([row])
            with self.subTest(fields=fields):
                self.assertFalse(self.qualify()["events"][0]["source_record_qualified"])

    def test_blank_geography_services_and_provider_are_not_admitted(self):
        for field in ("Affected suburb(s)/towns", "Affected State(s)/Territories", "Affected postcode(s)",
                      "Types of services affected", "Carrier or carriage service provider responsible for resolving outage"):
            self.capture([{**self.row, field: ""}])
            with self.subTest(field=field):
                self.assertFalse(self.qualify()["events"][0]["source_record_qualified"])

    def test_unknown_and_zero_counts_remain_distinct_without_people_totals(self):
        for raw, status in (("", "unknown"), ("Unknown", "unknown"), ("0", "reported_zero"),
                            ("Not applicable", "not_applicable"), ("Suppressed", "suppressed"),
                            ("Approximately 100 voice, SMS and data services", "source_text")):
            self.capture([{**self.row, "Number of each type of service affected": raw,
                           "Number of premises affected": raw}])
            with self.subTest(raw=raw):
                event = self.qualify()["events"][0]
                self.assertEqual(event["service_count_status"], status)
                self.assertEqual(event["premises_count_status"], status)
                self.assertIsNone(event["unique_people_affected"])

    def test_two_captures_detect_changed_revision_membership_and_preserve_both(self):
        second = [{**self.row, "Date entry last rectified (if relevant)": "03/11/2026"},
                  {**self.row, "Reference": "2026-998"}]
        self.capture([self.row], second)
        result = self.qualify()
        self.assertFalse(result["capture_bytes_stable"])
        self.assertEqual(result["changed_references"], ["2026-999"])
        self.assertEqual(result["added_references"], ["2026-998"])
        self.assertEqual(result["qualified_records"], 0)
        self.assertEqual(len(result["captures"]), 2)

    def test_cached_capture_is_not_claimed_to_be_an_independent_fresh_release(self):
        self.manifest["captures"][1]["http_metadata"]["headers"] = {"Age": "687", "ETag": '"same"'}
        result = self.qualify()
        self.assertTrue(result["capture_bytes_stable"])
        self.assertEqual(result["captures"][1]["http_metadata"]["headers"]["Age"], "687")
        self.assertFalse(result["independent_fresh_releases_established"])

    def test_stable_closed_event_must_already_have_ended_at_first_capture(self):
        self.row.update({"Start date of outage": "18/12/2026", "End date of outage": "18/12/2026",
                         "Start time of outage": "09:59:30 UTC", "End time of outage": "10:00:30 UTC",
                         "Duration of outage": "0 hr 1 min", "Date entry first published": "18/12/2026"})
        self.capture([self.row])  # Retained at 10:00 and 10:01 UTC.
        event = self.qualify()["events"][0]
        self.assertIn("event_after_capture", event["issues"])
        self.assertFalse(event["source_record_qualified"])

    def test_http_header_names_are_case_insensitive_and_conflicts_are_refused(self):
        item = self.manifest["captures"][0]
        size = item["byte_count"]
        for headers in ({"content-length": str(size + 1)},
                        {"Content-Length": str(size), "content-length": str(size + 1)},
                        {"content-length": str(size + 1), "content-encoding": "identity"}):
            item["http_metadata"]["headers"] = headers
            with self.subTest(headers=headers), self.assertRaises(ValueError):
                self.qualify()
        # An encoded transfer's length is not the length of the decoded saved body.
        item["http_metadata"]["headers"] = {"content-length": "10", "content-encoding": "gzip"}
        self.assertEqual(self.qualify()["qualified_records"], 1)

    def test_rights_are_separate_and_unreviewed_analysis_blocks_qualification(self):
        self.manifest["rights"]["analytical_use"] = "unreviewed"
        result = self.qualify()
        self.assertEqual(result["qualified_records"], 0)
        self.assertEqual(result["rights"]["research_copy"], "permitted")
        self.assertEqual(result["rights"]["redistribution"], "unreviewed")
        self.manifest["rights"]["analytical_use"] = True
        with self.assertRaises(ValueError):
            self.qualify()

    def test_missing_capture_bad_hash_or_nonofficial_source_fails(self):
        for change in ("missing", "hash", "url", "retrieval", "count"):
            manifest = copy.deepcopy(self.manifest)
            if change == "missing": manifest["captures"].pop()
            elif change == "hash": manifest["terms_asset"]["sha256"] = "0" * 64
            elif change == "url": manifest["captures"][0]["url"] = "https://example.org/export.csv"
            elif change == "retrieval": manifest["captures"][1]["retrieved_at"] = "2026-12-18T09:59:00+00:00"
            else: manifest["independent_record_count"] = 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                history.qualify_vodafone_capture(manifest, self.assets)

    def test_duplicate_references_and_changed_schema_fail(self):
        self.capture([self.row, self.row])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.qualify()
        self.capture([self.row])
        for item in self.manifest["captures"]:
            path = self.assets / item["path"]
            raw = path.read_bytes().replace(b"Outage title", b"Unrecognised header")
            path.write_bytes(raw)
            item.update(sha256=history.digest(raw), byte_count=len(raw))
        with self.assertRaisesRegex(ValueError, "columns"):
            self.qualify()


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
