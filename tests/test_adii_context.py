# SPDX-License-Identifier: Apache-2.0
"""Single-release context checks with fictional scores and aggregate replay digests."""
import copy
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import adii_context as context
import medallion_python as catalogue
from source_readiness import sha256, strict_json


def example():
    return [
        {"geography_code": code, "metric": metric, "value": (403 - 10 * n) / 10,
         "unit": "index_points_0_to_100", "reference_year": "2024",
         "publication_year": "2025", "source_locator": "Figure 1, page 12",
         "support": "published_small_area_estimate_aggregate",
         "uncertainty": "not_provided_in_figure", "status": "published_estimate"}
        for n, code in enumerate("AUS CAPITAL REST NSW VIC QLD SA WA TAS NT ACT".split())
        for metric in ("adii", "access", "affordability", "digital_ability")
    ]


class ContextTests(unittest.TestCase):
    def test_both_tabular_runs_bind_the_previous_report_readback(self):
        base = Path(__file__).resolve().parents[1]
        verification = base / "conductor/verification"
        proof = verification / "tabular-replay-20261226/actions.json"
        self.assertEqual(sha256(proof), "d5a4e6474edb169881752b1485a394561733ba86260b87e807e22af34a23e9ae")
        decision = strict_json(proof)
        old = verification / "public-replay-20261226/reproduction.json"
        self.assertEqual(sha256(old), decision["baseline_sha256"])
        fields = strict_json(old)["adii_report"]["matching_fields"]
        self.assertEqual(len(fields), 17)
        ref = fields["parquet_readback"]
        self.assertEqual([r["run_id"] for r in decision["runs"]], [51935208504, 51935503878])
        revision = "ebe056d484742353fbf8e62463c82b663115bc2c"
        comparable = []
        for run in decision["runs"]:
            receipts = run["receipts"]
            report = receipts["tabular-report"]
            self.assertEqual(report["actions"], {"GITHUB_SHA": revision, "GITHUB_RUN_ATTEMPT": "1",
                                                 "GITHUB_RUN_ID": str(run["run_id"])})
            earlier = dict(fields, actions=report["actions"], inventory_sha256=run["inventory_sha256"])
            encoded = (json.dumps(earlier, sort_keys=True, indent=2) + "\n").encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), report["report_readback_sha256"])
            self.assertEqual(report["source_sha256"], fields["source_sha256"])
            self.assertEqual(report["silver_parquet_sha256"], ref["published.parquet"]["sha256"])
            self.assertEqual(report["gold_parquet_sha256"], ref["national.parquet"]["sha256"])
            self.assertEqual(report["gold_parquet_sha256"], report["gold_reference_sha256"])
            self.assertNotIn("gold_reference_sha256", receipts["tabular-synthetic"])
            self.assertEqual(receipts["report-gate"]["hub_bytes_uploaded"], 0)
            self.assertEqual(receipts["catalogue-check"]["status"], "passed")
            for label, scope in (("tabular-report", "report_figure_1"), ("tabular-synthetic", "synthetic")):
                r = receipts[label]
                self.assertEqual((r["scope"], r["rows"], r["verified_replays"], r["status"]),
                                 (scope, 44, 2, "passed"))
                self.assertEqual(r["binary_sha256"], report["binary_sha256"])
                self.assertEqual(r["causal_status"], "not_estimable")
                self.assertIsNone(r["fnq_estimate"])
                for key in ("scientific_admission_granted", "publication_authorised", "care_promotion"):
                    self.assertIs(r[key], False)
            comparable.append({k: v for k, v in report.items() if k not in ("actions", "report_readback_sha256")})
        self.assertEqual(comparable[0], comparable[1])

    def test_frozen_geography_and_independent_tenths(self):
        rows = example()
        for index, value in enumerate((40.3, 41.3, 39.3, 43.3)):
            rows[index]["value"] = value
        rows[20]["value"] = 42.1
        before = copy.deepcopy(rows)
        regional, national = context.contrasts(rows)
        self.assertEqual(rows, before)
        self.assertEqual((len(regional), len(national)), (8, 44))
        self.assertEqual({r["geography_code"] for r in regional}, {"AUS", "QLD"})
        self.assertEqual([r["gap_from_national_points"] for r in regional], [0, 0, 0, 0, 1.8, -6, -4, -8])
        self.assertEqual(regional, [r for r in national if r["geography_code"] in {"AUS", "QLD"}])

    def test_refuse_unknown_or_incomplete_frames(self):
        for key, value in (("geography_code", "30601"), ("metric", "other"),
                           ("reference_year", "2023"), ("status", "suppressed"),
                           ("value", True), ("value", math.inf), ("value", -1),
                           ("value", None), ("value", 101), ("value", 1.23)):
            rows = example()
            rows[-1][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                context.contrasts(rows)
        for rows in (example()[:-1], example() + example()[:1], example()[:-1] + example()[:1]):
            with self.assertRaises(ValueError):
                context.contrasts(rows)

    def test_refuse_non_actions_and_untrusted_references(self):
        for env in ({}, {"GITHUB_ACTIONS": "true"}, {"GITHUB_ACTIONS": "true",
                    "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1",
                    "GITHUB_REPOSITORY": "edithatogo/digitalequity", "GITHUB_REF": "refs/heads/topic",
                    "GITHUB_EVENT_NAME": "workflow_dispatch"}):
            with patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                context.action_identity()

    def test_locked_source_and_legacy_oracles(self):
        lock = context.report_lock()
        self.assertEqual([r["id"] for r in lock["sources"]], ["ADII_2025"])
        self.assertEqual(lock["sources"][0]["rights"]["terms_source_id"], "ADII_2025")
        self.assertIn("adii-report/1", catalogue.ADAPTERS)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "lock.json"
            context.write_json(path, lock)
            self.assertEqual(sha256(path), catalogue.ADII_LOCK)
            for scope in ("fnq", "national"):
                legacy = strict_json(context.RECEIPTS / (scope + "-execution.json"))
                oracle, = [r for r in legacy["outputs"] if r["path"] == "adii_geographic_context.csv"]
                self.assertEqual(catalogue.ADII_GOLD[scope], (oracle["bytes"], oracle["sha256"]))

    def test_synthetic_receipt_closure_and_changed_outputs(self):
        # Reference fixture generated by independently framing the four components.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src, output = root / "input", root / "replay"
            src.mkdir()
            report = src / "fixture.txt"
            report.write_bytes(b"synthetic report, no actual source content")
            lock = context.report_lock()
            lock["sources"][0].update(path=report.name, bytes=report.stat().st_size,
                                      sha256=sha256(report), url="https://example.invalid/report")
            context.write_json(root / "reference.json", lock)
            gold = {}
            for scope in ("fnq", "national"):
                stream = io.StringIO(newline="")
                writer = csv.writer(stream)
                writer.writerow([*example()[0], "gap_from_national_points"])
                for index, row in enumerate(example()):
                    if scope == "national" or index < 4 or 20 <= index < 24:
                        writer.writerow([*row.values(), float(-(index // 4))])
                raw = stream.getvalue().encode()
                gold[scope] = len(raw), hashlib.sha256(raw).hexdigest()
            with (patch.object(context, "action_identity", return_value={}),
                  patch.object(context, "report_lock", return_value=lock),
                  patch.object(context.regional, "extract_adii", return_value=(example(), "pdftotext version mock")),
                  patch.object(context, "typed_roundtrip", return_value={"synthetic": True}),
                  patch.object(catalogue, "ADII_GOLD", gold),
                  patch.object(catalogue, "ADII_LOCK", sha256(root / "reference.json"))):
                result = context.materialise(src, output)
                inv = output / "inventory.json"
                pins = result["inventory_sha256"]
                records = catalogue.verify_inventory(inv, pins)
                self.assertEqual(len(records["source_locks"]), 1)
                self.assertEqual(records["source_locks"][0]["sources"][0]["layer"], "bronze")
                self.assertCountEqual([r["layer"] for r in records["runs"][0]["artifacts"]],
                                      ["silver", "gold", "gold"])
                self.assertIsNone(result["fnq_estimate"])
                self.assertIs(result["publication_authorised"], False)
                with self.assertRaises(ValueError):
                    context.materialise(src, output)
                pristine = strict_json(output / "receipt.json")
                inventory = strict_json(inv)

                def refuse_changed(receipt):
                    (output / "receipt.json").unlink()
                    context.write_json(output / "receipt.json", receipt)
                    inventory["python"]["runs"][0]["receipt"]["sha256"] = sha256(output / "receipt.json")
                    inv.unlink()
                    context.write_json(inv, inventory)
                    with self.assertRaises(ValueError):
                        catalogue.verify_inventory(inv, sha256(inv))

                for key, bad in (("publication_authorised", True), ("scientific_admission_granted", True),
                                 ("fnq_estimate", 0), ("source_lock_sha256", "a" * 64),
                                 ("driver_sha256", "a" * 64), ("pdf_extractor", "")):
                    with self.subTest(field=key):
                        refuse_changed(dict(pristine, **{key: bad}))
                for name in ("published.csv", "qld-aus.csv", "national.csv"):
                    path = output / name
                    raw = path.read_bytes()
                    path.write_bytes(raw.replace(b"40.3", b"39.3"))
                    changed = copy.deepcopy(pristine)
                    changed["outputs"][name]["sha256"] = sha256(path)
                    with self.subTest(output=name):
                        refuse_changed(changed)
                    path.write_bytes(raw)
                report.write_bytes(b"untrusted edition")
                refuse_changed(pristine)
                report.write_bytes(b"synthetic report, no actual source content")
            # Synthetic locks must never register under the actual release adapter.
            with self.assertRaises(ValueError):
                catalogue.verify_inventory(inv, sha256(inv))

    def test_wrong_bytes_do_not_yield_a_partial_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "bronze"
            doc = src / context.report_lock()["sources"][0]["path"]
            doc.parent.mkdir(parents=True)
            doc.write_bytes(b"synthetic")
            with patch.object(context, "action_identity", return_value={}), self.assertRaises(ValueError):
                context.materialise(src, root / "run")
            self.assertFalse((root / "run").exists())
            self.assertEqual(doc.read_bytes(), b"synthetic")


if __name__ == "__main__":
    unittest.main()
