# SPDX-License-Identifier: Apache-2.0
"""Synthetic qualification of the shared Track 16 replay boundary."""

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.track16_batch import replay_batch


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data), hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "sources"
        self.root.mkdir()
        self.output = self.root.parent / "output"
        fixtures = [
            ("TRACK-16-PR-1", "ioda", encode({
                "country_code": "AU", "entity_type": "region",
                "entity_code": "AU-FICTION", "datasource": "bgp",
                "spatial_support": "synthetic",
                "records": [
                    {"timestamp_utc": "2023-11-11T00:00:00Z", "value": 100},
                    {"timestamp_utc": "2023-12-13T06:00:00Z", "value": None},
                ],
            })),
            ("TRACK-16-PR-2", "accc_mba", (
                b"quarter,state,remoteness_area,technology,download_mbps_busy_hour,"
                b"upload_mbps_busy_hour,latency_ms_median,daily_outages_mean,sample_services\n"
                b"2026-Q1,QLD,Outer Regional,FTTP,98.4,19.1,11.2,0.08,120\n"
            )),
            ("TRACK-16-PR-3", "aihw_mental_health_sa3", (
                b"reporting_period,asgs_vintage,geography_type,geography_code,geography_name,"
                b"state,denominator_basis,erp_denominator,service_type,service_count,"
                b"patient_count,crude_rate_per_1000,age_standardised_rate_per_1000\n"
                b"2023-24,ASGS2021,SA3,31501,Synthetic area,QLD,abs_erp,26000,"
                b"mbs_mental_health_services,n.p.,n.p.,n.p.,n/a\n"
            )),
        ]
        terms_bytes, terms_sha = write(self.root, "terms.txt", b"Fictional test terms\n")
        self.plan = {
            "schema_version": 1, "country_code": "AU",
            "data_policy": "public_open_data_only",
            "input_class": "synthetic_fixture", "jobs": [],
        }
        for slice_id, family, raw in fixtures:
            source = f"{family}.dat"
            size, digest = write(self.root, source, raw)
            manifest = {
                "schema_version": 1, "country_code": "AU",
                "data_policy": "public_open_data_only", "sources": [{
                    "id": family, "family": family, "licence": "CC BY 4.0",
                    "path": source, "bytes": size, "sha256": digest,
                    "terms_url": "https://example.org/fictional-terms",
                    "terms_path": "terms.txt", "terms_bytes": terms_bytes,
                    "terms_sha256": terms_sha,
                }],
            }
            name = f"{family}.json"
            n, sha = write(self.root, name, encode(manifest))
            self.plan["jobs"].append({
                "slice_id": slice_id, "manifest_path": name,
                "manifest_bytes": n, "manifest_sha256": sha,
            })

    def run_plan(self, output=None):
        _, digest = write(self.root, "batch.json", encode(self.plan))
        return replay_batch(self.root, "batch.json", digest, output or self.output)

    def test_three_adapters_and_deterministic_receipts(self):
        first = self.run_plan()
        other = self.root.parent / "other"
        self.assertEqual(first, self.run_plan(other))
        self.assertEqual(first["status"], "candidate_replay_completed")
        self.assertEqual(len(first["jobs"]), 3)
        self.assertEqual(first["families_present"],
                         ["accc_mba", "aihw_mental_health_sa3", "ioda"])
        self.assertEqual(len(first["families_not_selected"]), 11)
        self.assertFalse(first["scientific_admission_granted"])
        self.assertFalse(first["publication_authorised"])
        self.assertEqual(first["causal_effect"], None)
        self.assertFalse(first["native_dhe_qualification"])
        self.assertEqual(first["materialization"], "summary_only")
        for job, expected in zip(first["jobs"], (2, 1, 1)):
            raw = (self.output / job["receipt"]["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), job["receipt"]["sha256"])
            self.assertEqual(job["row_count"], expected)
        self.assertEqual((self.output / "receipt.json").read_bytes(),
                         (other / "receipt.json").read_bytes())

    def test_partial_batch_retains_absent_family_disposition(self):
        self.plan["jobs"] = self.plan["jobs"][:1]
        result = self.run_plan()
        self.assertEqual(result["families_present"], ["ioda"])
        self.assertEqual(len(result["families_not_selected"]), 13)

    def test_changed_child_manifest_is_refused_without_output(self):
        (self.root / "ioda.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertFalse(self.output.exists())

    def test_changed_source_is_refused_without_partial_output(self):
        (self.root / "aihw_mental_health_sa3.dat").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertFalse(self.output.exists())

    def test_duplicate_slice_refused(self):
        self.plan["jobs"].append(self.plan["jobs"][0])
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_unknown_slice_refused(self):
        self.plan["jobs"][0]["slice_id"] = "TRACK-99"
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_public_candidate_requires_actions_context(self):
        self.plan["input_class"] = "public_source_candidate"
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaises(ValueError):
                self.run_plan()
        self.assertFalse(self.output.exists())

    def test_existing_output_refused(self):
        self.output.mkdir()
        marker = self.output / "keep.txt"
        marker.write_text("keep")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertEqual(marker.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
