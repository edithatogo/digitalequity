# SPDX-License-Identifier: Apache-2.0
"""Public aggregate timing receipts and fictional site-period counterexamples."""

from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/intervention_windows.py"
sys.path.insert(0, str(ROOT))
from tools import intervention_windows as windows


def run_cli(*argv):
    return subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--offline", *argv],
                          capture_output=True, text=True)


class WindowTests(unittest.TestCase):
    def test_public_annual_panel_deduplicates_overlap_and_preserves_unknowns(self):
        result = run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["support"], "aggregate_receipts")
        self.assertEqual(report["sites"], 17)
        self.assertEqual(report["unique_site_periods"], 136)
        periods = report["periods"]
        self.assertEqual(len(periods), 8)
        self.assertEqual(periods["2023-24"]["panels"], ["medicare", "pph"])
        self.assertEqual(periods["2024-25"]["panels"], ["medicare"])
        self.assertEqual(periods["2017-18"]["first_service_before_end"], [0, 17])
        self.assertEqual(periods["2018-19"]["first_service_before_start"], [0, 17])
        self.assertEqual(periods["2018-19"]["first_service_before_end"], [12, 17])
        self.assertEqual(periods["2019-20"]["first_service_before_start"], [12, 17])
        self.assertEqual(periods["2024-25"]["first_service_before_start"], [12, 17])
        self.assertEqual(report["causal_readiness"], "not_estimable")
        self.assertIsNone(report["effect"])
        self.assertEqual(report["eligible_control_areas"], 0)
        self.assertEqual(report["unknown_exposure_site_periods"], 136)
        self.assertEqual(report["first_service_assigned_site_periods"], 0)
        self.assertNotIn("funded_site_id", result.stdout)
        self.assertNotIn("/workspace", result.stdout)

    def test_boundaries_against_enumerated_possible_histories(self):
        start, end = date(2018, 7, 1), date(2019, 7, 1)
        day = timedelta(days=1)
        for upper in (start - day, start, start + day, end - day, end, end + day):
            # One bounded and one unbounded first-service date. Representatives
            # span each distinct before/during/after outcome for either site.
            candidates = (start - 3 * day, start, end - day, end, end + day)
            alternatives = [(a, b) for a in candidates if a < upper for b in candidates]
            states = windows.period_states(start, end, upper, 1, 1)
            for key, condition in [
                    ("first_service_before_start", lambda t: t < start),
                    ("first_service_before_end", lambda t: t < end),
                    ("first_service_during_period", lambda t: start <= t < end)]:
                possible = [sum(condition(t) for t in pair) for pair in alternatives]
                self.assertEqual(states[key], [min(possible), max(possible)])
        with self.assertRaises(ValueError):
            windows.period_states(end, start, end, 1, 1)

    def test_no_timing_claims_from_unmatched_or_permission_blocked_sites(self):
        report = windows.diagnostic()
        self.assertEqual(report["unmatched_historical_claims"], 13)
        self.assertEqual(report["unmatched_upper_bounds"], 10)
        self.assertEqual(report["no_usable_bound"], 5)
        self.assertEqual(report["periods"]["2018-19"]["before_end_only_established"], 12)
        self.assertEqual(report["periods"]["2019-20"]["first_service_during_period"], [0, 5])
        self.assertEqual(report["site_period_states"], {
            "before_start_established": 72, "before_end_only_established": 12,
            "not_resolved_by_end": 52,
        })
        self.assertEqual(report["comparison_status"], "unknown")

    def test_altered_historical_support_and_timing_conflicts_refused(self):
        for key, replacement in (("adjudicated_commissioning_intervals", 1),
                                 ("unique_adjudicated_sites", 18),
                                 ("unresolved_identity_claims", 11),
                                 ("control_areas_established", 1),
                                 ("adjudication_status_counts", {"upper_bound_only": 12,
                                    "unknown": 4, "conflicting": 1})):
            with self.subTest(key=key):
                earlier, review = windows.receipts()
                review["counts"][key] = replacement
                with self.assertRaises(ValueError):
                    windows.check_support(earlier, review)
        earlier, review = windows.receipts()
        review["verification_checks"][-1]["passed"] = False
        with self.assertRaises(ValueError):
            windows.check_support(earlier, review)
        earlier, review = windows.receipts()
        earlier["history_qualification"]["operational_upper_bounds"] = 21
        with self.assertRaises(ValueError):
            windows.check_support(earlier, review)

    def test_counts_must_be_strict_and_reconcile_each_denominator(self):
        for key, value in (("claim_count", 1), ("source_count", 1), ("control_areas_established", False),
                           ("adjudicated_commissioning_intervals", 0.0),
                           ("unresolved_identity_claims", 13.0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                previous, review = windows.receipts()
                review["counts"][key] = value
                windows.check_support(previous, review)
        for bounded in (-1, 2, 12.0):
            previous, review = windows.receipts()
            review["counts"].update(adjudicated_operational_upper_bounds=bounded,
                                    adjudication_status_counts={"upper_bound_only": bounded,
                                                                 "unknown": 17 - bounded})
            with self.subTest(bounded=bounded), self.assertRaises(ValueError):
                windows.check_support(previous, review)
        previous, review = windows.receipts()
        with self.assertRaises(ValueError):
            windows.check_support(previous, review | {"passed": "false"})
        review["counts"]["counts_by_kind"].update(operational_interval=0, untested=4)
        with self.assertRaises(ValueError):
            windows.check_support(previous, review)

    def test_invalid_history_and_period_inputs_fail_closed(self):
        for key, value in (("complete_network_history", True), ("control_areas_established", 2),
                           ("commissioning_intervals", False), ("operational_upper_bounds", 22.0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                previous, review = windows.receipts()
                previous["history_qualification"][key] = value
                windows.check_support(previous, review)
        for bounded, unknown in ((-1, 18), (12, -2), (True, 2), (12, 5.0)):
            with self.assertRaises(ValueError):
                windows.period_states(date(2019, 7, 1), date(2020, 7, 1), date(2019, 7, 1),
                                      bounded, unknown)

    def test_adjudication_requires_exact_external_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fictional.json"
            path.write_text('{"funded_site_id":"never_echo_this"}')
            result = run_cli("--adjudication", str(path))
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("never_echo_this", result.stderr)
            self.assertIn("incompatible timing evidence", result.stderr)

    def test_optional_local_readback_reconciles_inventory_without_exporting_sites(self):
        previous, review = windows.receipts()
        identity = {"funded_site_id": "fictional", "operator": "demo", "service_scope": "mobile"}
        unknown = {**identity, "status": "unknown", "claim_ids": ["demo"],
                   "commissioning_lower": None, "commissioning_upper_exclusive": None,
                   "timing_claim_ids": [], "conflict_reasons": [], "conflicting_claim_ids": [],
                   "continuous_service_established": False, "area_exposure_established": False,
                   "untreated_control_eligible": False}
        claim = {**identity, "claim_id": "demo", "admitted_for_site_adjudication": True,
                 "evidence_kind": "untested", "identity_status": "inventory_bound_reviewed"}
        review["counts"] = {"claim_count": 1, "unique_adjudicated_sites": 1,
                            "unresolved_identity_claims": 0, "counts_by_kind": {"untested": 1},
                            "adjudication_status_counts": {"unknown": 1}}
        sample = {"format": "intervention_history_adjudication_v2", "claims": [claim],
                  "adjudications": [unknown], "conflicting_sites": 0, "complete_network_history": False,
                  "effect": None, "control_areas_established": 0,
                  "inventory_binding": {"receipt_sha256": review["inventory_receipt_sha256"]}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.json"
            raw = json.dumps(sample).encode()
            path.write_bytes(raw)
            review["output"] = {"sha256": hashlib.sha256(raw).hexdigest(), "byte_count": len(raw)}
            self.assertIsNone(windows.crosscheck(path, previous, review))
            orphan = {**claim, "claim_id": "orphan", "operator": "other"}
            sample["claims"].append(orphan)
            review["counts"].update(claim_count=2, counts_by_kind={"untested": 2})
            raw = json.dumps(sample).encode()
            path.write_bytes(raw)
            review["output"] = {"sha256": hashlib.sha256(raw).hexdigest(), "byte_count": len(raw)}
            with self.assertRaises(ValueError):
                windows.crosscheck(path, previous, review)
            sample["claims"].pop()
            review["counts"].update(claim_count=1, counts_by_kind={"untested": 1})
            raw = json.dumps(sample).encode()
            path.write_bytes(raw)
            review["output"] = {"sha256": hashlib.sha256(raw).hexdigest(), "byte_count": len(raw)}
            review["inventory_receipt_sha256"] = "e" * 64
            with self.assertRaises(ValueError):
                windows.crosscheck(path, previous, review)

    def test_aggregate_readback_and_conflict_or_inference_refusal(self):
        previous, review = windows.receipts()
        source = previous["history_qualification"]["original_asset"]["sha256"]
        group = {"operator": "demo", "service_scope": "mobile", "claim_ids": ["first"],
                 "status": "upper_bound_only", "commissioning_lower": None,
                 "commissioning_upper_exclusive": "2019-07-01", "timing_claim_ids": ["first"],
                 "funded_site_id": "fictional", "conflict_reasons": [], "conflicting_claim_ids": [],
                 "continuous_service_established": False, "area_exposure_established": False,
                 "untreated_control_eligible": False}
        claim = {"operator": "demo", "service_scope": "mobile", "claim_id": "first", "funded_site_id": "fictional", "source_sha256": source,
                 "evidence_kind": "operational_by", "admitted_for_site_adjudication": True,
                 "asserted_period_end_exclusive": "2019-07-01"}
        self.assertIsNone(windows.check_group(group, {"first": claim}, source, "2019-07-01"))
        for key, value in (("commissioning_lower", "2018-01-01"),
                           ("commissioning_upper_exclusive", "2020-01-01"),
                           ("status", "conflicting"), ("timing_claim_ids", []),
                           ("continuous_service_established", True),
                           ("area_exposure_established", True),
                           ("untreated_control_eligible", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                windows.check_group({**group, key: value}, {"first": claim}, source, "2019-07-01")
        for key, value in (("operator", "other"), ("service_scope", "other"),
                           ("timing_claim_ids", ["first", "first"]), ("claim_ids", []),
                           ("claim_ids", ["first", "first"])):
            with self.subTest(field=key), self.assertRaises(ValueError):
                windows.check_group(group | {key: value}, {"first": claim}, source, "2019-07-01")
        candidate = claim | {"claim_id": "blocked", "evidence_kind": "operational_interval",
                             "admitted_for_site_adjudication": False}
        claims = {"first": claim, "blocked": candidate}
        full = group | {"claim_ids": ["blocked", "first"]}
        windows.check_group(full, claims, source, "2019-07-01")
        for altered in (group, full | {"status": "unknown", "commissioning_upper_exclusive": None,
                                      "timing_claim_ids": []}):
            with self.assertRaises(ValueError):
                windows.check_group(altered, claims, source, "2019-07-01")
        claim["admitted_for_site_adjudication"] = False
        with self.assertRaises(ValueError):
            windows.check_group(group, {"first": claim}, source, "2019-07-01")


if __name__ == "__main__":
    unittest.main()
