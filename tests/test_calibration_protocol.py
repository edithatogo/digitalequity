# SPDX-License-Identifier: Apache-2.0
"""Contract checks use fictional tokens and transient, synthetic source files."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/calibration_protocol.py"
sys.path.insert(0, str(TOOL.parent))
import calibration_protocol as protocol


class CalibrationProtocolTests(unittest.TestCase):
    def test_no_observations_keeps_scores_null(self):
        run = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--offline"],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        receipt = json.loads(run.stdout)
        self.assertEqual(receipt["evidence_status"], "missing")
        self.assertEqual(receipt["assessment_status"], "scenario_only")
        self.assertIsNone(receipt["calibrated_score"])
        self.assertIsNone(receipt["validated_travel_seconds"])
        self.assertEqual(receipt["null_reason"], "no_independent_empirical_validation")

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.plan = {
            "schema_version": "0.1.0-draft", "study": "example", "family": "mobile",
            "geography_type": "site_block", "geography_vintage": "2021",
            "frozen_at": "2026-01-01T00:00:00Z",
            "training_blocks": ["west"], "holdout_blocks": ["east"],
            "training_start": "2026-02-01T00:00:00Z",
            "holdout_start": "2026-03-01T00:00:00Z",
            "holdout_end": "2026-04-01T00:00:00Z", "max_pair_seconds": 120,
        }
        self.rows = []
        for i, block in enumerate(("west", "east")):
            for j, position in enumerate(("outdoor", "indoor")):
                self.rows.append({
                    "id": f"obs-{i}-{j}", "block": block, "cluster": f"c{i}",
                    "instrument_token": f"instrument-{i}", "instrument_class": "test-kit",
                    "operator": "operator", "host": "carrier", "technology": "4G",
                    "endpoint": "probe-one", "pair": f"p{i}", "site": f"s{i}",
                    "position": position, "at": f"2026-0{i+2}-01T00:0{j*2}:00Z",
                    "method": "direct_upload_and_round_trip", "upload_mbps": 5 if j else 0,
                    "upload_bytes": 625000 if j else 0, "upload_duration_us": 1000000,
                    "episode_seconds": 2, "probe_start_us": 2000, "probe_end_us": 102000, "rtt_us": 100000,
                })
        self.review = {"decision": "local_research", "access": "public",
                       "consent_basis": "consented",
                       "review_ref": "synthetic-review"}

    def travel(self):
        self.plan["family"] = "travel"
        del self.plan["max_pair_seconds"]
        self.rows = [{
            "id": f"trip-{i}", "block": block, "cluster": f"c{i}",
            "instrument_token": f"kit-{i}", "instrument_class": "logger",
            "method": "observed_trip", "route": f"r{i}", "mode": "driving",
            "conditions": "dry", "depart": f"2026-0{i+2}-04T00:00:10Z",
            "arrive": f"2026-0{i+2}-04T00:01:00Z", "observed_seconds": 50,
        } for i, block in enumerate(("west", "east"))]

    def lock(self, *, rights="permitted", source_kind="synthetic", terms="terms"):
        entries = []

        def save(key, data):
            body = json.dumps(data).encode()
            (self.root / key).write_bytes(body)
            sha = hashlib.sha256(body).hexdigest()
            entries.append({
                "id": key, "path": key, "bytes": len(body), "sha256": sha,
                "url": "https://example.org/" + key, "attribution": "Synthetic",
                "reference_period": "2026", "native_support": "test sites",
                "rights": {"license": "synthetic", "local_research_use": rights,
                           "terms_source_id": terms, "redistribution": "not_permitted"},
            })
            return sha

        data = {"study": "example", "family": self.plan["family"],
                "kind": source_kind, "rows": self.rows}
        save("governance", {
            "study": "example", "family": self.plan["family"],
            "terms_sha256": save("terms", {"synthetic": True}),
            "plan_sha256": save("plan", self.plan), "data_sha256": save("data", data),
            **self.review,
        })
        lock = json.dumps({"schema_version": "1.0.0", "sources": entries}).encode()
        (self.root / "lock").write_bytes(lock)
        return hashlib.sha256(lock).hexdigest()

    def run_locked(self, digest, *extra):
        return subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--offline",
                               "--source-lock", "lock", "--expected-sha256", digest,
                               "--source-root", ".", *extra], cwd=self.root, capture_output=True,
                              text=True, check=False)

    def accepted(self, **kwargs):
        digest = self.lock(**kwargs)
        result = self.run_locked(digest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("instrument-0", result.stdout)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["source_lock_sha256"], digest)
        self.assertIsNone(summary["calibrated_score"])
        self.assertIsNone(summary["validated_travel_seconds"])
        self.assertFalse(summary["fit_authorised"])
        return summary

    def refuses(self, reason, digest=None, **kwargs):
        result = self.run_locked(digest or self.lock(**kwargs))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn(reason, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_complete_pairs_at_tolerance_boundary_count_once_in_each_partition(self):
        check = self.accepted()
        self.assertEqual(check["evidence_status"], "synthetic_checked")
        self.assertEqual(check["units"], {"training": 1, "holdout": 1})
        self.assertEqual(check["family"], "mobile")
        self.rows.reverse()
        self.assertEqual(self.accepted()["units"], check["units"])

    def test_travel_timing_and_waiver(self):
        self.travel()
        self.review["consent_basis"] = "documented_waiver"
        self.assertEqual(self.accepted()["units"], {"training": 1, "holdout": 1})

    def test_no_holdout_yields_incomplete_not_a_pass_or_an_estimate(self):
        del self.rows[2:]
        self.assertEqual(self.accepted()["evidence_status"], "incomplete")

    def test_invalid_pair_and_time_gap(self):
        self.rows[1]["at"] = "2026-02-01T00:02:01Z"
        self.refuses("pair timing")
        self.rows.pop(1)
        self.refuses("incomplete pair")

    def test_context_cannot_be_pooled(self):
        for key in ("site", "cluster", "instrument_token", "instrument_class", "host",
                    "operator", "technology", "endpoint"):
            with self.subTest(key=key):
                old = self.rows[0][key]
                self.rows[0][key] = "different"
                self.refuses("context")
                self.rows[0][key] = old

    def test_no_coverage_tiles_unverified_latency_or_imputations(self):
        for key, value in (("method", "tile_average"), ("upload_mbps", None),
                           ("upload_mbps", -1), ("upload_mbps", True),
                           ("rtt_us", 50000), ("probe_end_us", 2000),
                           ("probe_start_us", False), ("rtt_us", 100000.0)):
            with self.subTest(key=key, value=value):
                old = self.rows[0][key]
                self.rows[0][key] = value
                self.refuses("mobile")
                self.rows[0][key] = old

    def test_probe_offsets_are_relative_to_episode_start(self):
        row = self.rows[0]
        row.update(probe_start_us=1900000, probe_end_us=2000000)
        self.assertEqual(self.accepted()["units"]["training"], 1)
        for start in (1900001, 3000000):
            with self.subTest(start=start):
                row.update(probe_start_us=start, probe_end_us=start + 100000)
                self.refuses("mobile round trip")

    def test_upload_counter_mismatch_and_episode_duration(self):
        for key, value in (("upload_bytes", 624999), ("upload_duration_us", 0),
                           ("episode_seconds", 0), ("upload_bytes", True)):
            with self.subTest(key=key):
                old = self.rows[1][key]
                self.rows[1][key] = value
                self.refuses("mobile")
                self.rows[1][key] = old
        self.rows[1]["at"] = "2026-02-01T00:00:01Z"
        self.refuses("overlapping mobile")

    def test_complete_episode_must_finish_within_window(self):
        self.plan["holdout_end"] = "2026-03-01T00:02:01Z"
        self.refuses("window")

    def test_duplicated_row_or_episode_rejected_even_with_changed_id(self):
        self.rows.append(dict(self.rows[0]))
        self.refuses("duplicate")
        self.rows[-1]["id"] = "new"
        self.rows[-1]["pair"] = "new"
        self.refuses("duplicate")

    def test_leakage_by_instrument_cluster_or_site(self):
        for key in ("instrument_token", "cluster", "site"):
            with self.subTest(key=key):
                old = self.rows[2][key]
                for row in self.rows[2:]:
                    row[key] = self.rows[0][key]
                self.refuses("leakage")
                for row in self.rows[2:]:
                    row[key] = old

    def test_spatial_and_temporal_holdouts_must_both_apply(self):
        self.plan["training_blocks"].append("east")
        self.refuses("overlap")
        self.plan["training_blocks"].pop()
        self.rows[2]["at"] = "2026-02-28T23:59:59Z"
        self.refuses("window")

    def test_journey_clock_and_source_type(self):
        self.travel()
        row = self.rows[0]
        row["method"] = "modelled_osrm"
        self.refuses("travel")
        row["method"] = "observed_trip"
        row["observed_seconds"] = 55
        self.refuses("travel")

    def test_reference_route_cannot_leak_into_validation(self):
        self.travel()
        self.rows[1]["route"] = self.rows[0]["route"]
        self.refuses("leakage")

    def test_consent_rights_and_receipt_binding(self):
        self.refuses("rights", rights="unknown")
        self.refuses("terms", terms="plan")
        for item in ({"consent_basis": "unknown"}, {"decision": "withdrawn"},
                     {"access": "restricted"},
                     {"review_ref": ""}, {"data_sha256": "0"*64},
                     {"plan_sha256": "a"*64}, {"terms_sha256": "b"*64}):
            with self.subTest(item=item):
                old = self.review.copy()
                self.review.update(item)
                self.refuses("governance")
                self.review = old

    def test_tampering_rejected_before_calculation(self):
        receipt = self.lock()
        self.refuses("lock", digest="0"*64)
        (self.root / "data").write_text("{}")
        self.refuses("rights", digest=receipt)

    def test_direct_identifiers_and_unrecognised_fields_refused(self):
        self.rows[0]["device_serial"] = "forbidden"
        self.refuses("fields")

    def test_overlapping_reference_trips_and_end_boundary(self):
        self.travel()
        self.rows.append(dict(self.rows[0], id="trip-3", depart="2026-02-04T00:00:20Z",
                              arrive="2026-02-04T00:01:10Z"))
        self.refuses("overlapping travel")
        self.rows.pop()
        self.plan["holdout_end"] = self.rows[1]["arrive"]
        self.refuses("window")

    def test_unknown_context_same_position_and_mixed_instrument_classes(self):
        self.rows[0]["position"] = "indoor"
        self.refuses("duplicate pair position")
        self.rows[0]["position"] = "outdoor"
        self.rows[0]["operator"] = self.rows[1]["operator"] = "unknown"
        self.refuses("context")
        self.rows[0]["operator"] = self.rows[1]["operator"] = "operator"
        self.rows[0]["instrument_class"] = "second"
        self.refuses("context")

    def test_plan_freeze_blocks_and_invalid_times(self):
        self.plan["frozen_at"] = "2026-02-02T00:00:00Z"
        self.refuses("frozen")
        self.plan["frozen_at"] = "2026-01-01T00:00:00Z"
        self.rows[0]["at"] = "2026-02-30T00:00:00Z"
        self.refuses("window")
        self.rows[0]["block"] = "other"
        self.refuses("block")
        self.plan["training_blocks"].append("EAST")
        self.refuses("overlap")

    def test_duplicate_json_key_has_sanitised_error(self):
        self.lock()
        path = self.root / "lock"
        path.write_bytes(b'{"sensitive": 1, "sensitive": 2, ' + path.read_bytes()[1:])
        result = self.run_locked(hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("sensitive", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_replacing_packet_around_parse_cannot_bypass_trusted_digest(self):
        digest = self.lock()
        original = protocol.strict_json
        # Replace a file only during parsing, then restore it before any later hash.
        # The consumed JSON must be the exact bytes the trust check covered.
        for key in ("data", "lock"):
            path = self.root / key
            retained = path.read_bytes()

            def replace_during_read(value):
                path.write_bytes(b'{"untrusted":true}')
                try:
                    return original(value)
                finally:
                    path.write_bytes(retained)

            with self.subTest(key=key), patch.object(protocol, "strict_json", replace_during_read):
                _, data = protocol.read_packet(self.root / "lock", self.root, digest)
                self.assertEqual(data["rows"], self.rows)

    def test_prior_plan_digest_blocks_a_relocked_split(self):
        digest = self.lock()
        pinned = hashlib.sha256((self.root / "plan").read_bytes()).hexdigest()
        base = json.loads(self.run_locked(digest).stdout)
        self.assertFalse(base["prior_plan_digest_matched"])
        verified = self.run_locked(digest, "--expected-plan-sha256", pinned)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertTrue(json.loads(verified.stdout)["prior_plan_digest_matched"])
        self.plan["holdout_start"] = "2026-02-28T00:00:00Z"
        changed = self.run_locked(self.lock(), "--expected-plan-sha256", pinned)
        self.assertEqual(changed.returncode, 2)
        self.assertIn("prior plan", changed.stderr)
        self.assertEqual(changed.stdout, "")

    def add_repeat(self):
        for row in self.rows[2:4]:
            self.rows.append(dict(row, id="repeat-" + row["id"], pair="repeat",
                                  at=row["at"].replace("03-01", "03-02")))

    def test_repeat_visits_do_not_inflate_distinct_support(self):
        self.add_repeat()
        self.plan["holdout_blocks"].append("unobserved")
        check = self.accepted()
        self.assertEqual(check["units"]["holdout"], 2)
        self.assertEqual(check["support"]["holdout"],
                         {"allocated_blocks": 2, "observed_blocks": 1,
                          "clusters": 1, "instruments": 1, "sites_or_routes": 1})
        self.assertIsNone(check["heldout_accuracy"])
        self.assertIsNone(check["baseline_comparison"])
        self.assertEqual(check["assessment_status"], "scenario_only")

    def test_repeated_site_and_instrument_cannot_change_identity_context(self):
        self.add_repeat()
        for key in ("instrument_class", "cluster"):
            previous = self.rows[-1][key]
            for row in self.rows[-2:]:
                row[key] = "changed"
            self.refuses("inconsistent repeated")
            for row in self.rows[-2:]:
                row[key] = previous

    def test_route_reassignment_under_new_token_case_is_detected(self):
        self.travel()
        self.plan["holdout_blocks"].append("further-east")
        self.rows.append(dict(self.rows[-1], id="new", route="R1", block="further-east",
                              instrument_token="new-instrument"))
        self.refuses("inconsistent repeated")

    def test_observed_packet_never_discloses_counts_or_device_tokens(self):
        summary = self.accepted(source_kind="observed")
        self.assertEqual(summary["evidence_status"], "requires_review")
        self.assertNotIn("units", summary)
        self.assertNotIn("support", summary)
        self.assertIsNone(summary["heldout_accuracy"])
        self.assertIsNone(summary["baseline_comparison"])


if __name__ == "__main__":
    unittest.main()
