# SPDX-License-Identifier: Apache-2.0
"""Inventory preparation tests using fictional existing medallion entries."""

import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.prepare_medallion_registration import compose_inventory, health_source_ids


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            "schema_version": "1.1.0",
            "sources": [{"native": "retained"}],
            "runs": [{"native": "manifest"}],
            "python": {
                "schema_version": "1.0.0",
                "interpreter": {"path": "/fixture/python", "sha256": "1" * 64,
                                "version": "3.15.1"},
                "runs": [{"id": "existing", "receipt": {"sha256": "2" * 64}}],
            },
        }
        self.entry = {"id": "incoming", "receipt": {"sha256": "3" * 64}}

    def test_preserves_existing_inventory_and_is_idempotent(self):
        original = copy.deepcopy(self.base)
        result = compose_inventory(self.base, [self.entry])
        self.assertEqual(self.base, original)
        self.assertEqual(result["sources"], original["sources"])
        self.assertEqual(result["runs"], original["runs"])
        self.assertEqual(result["python"]["interpreter"], original["python"]["interpreter"])
        self.assertEqual(result["python"]["runs"], original["python"]["runs"] + [self.entry])
        self.assertEqual(compose_inventory(result, [self.entry]), result)

    def test_conflicting_run_identity_is_refused(self):
        changed = {**self.entry, "id": "existing"}
        with self.assertRaises(ValueError):
            compose_inventory(self.base, [changed])

    def test_same_receipt_under_new_identity_is_refused(self):
        alias = {"id": "alias", "receipt": {"sha256": "2" * 64}}
        with self.assertRaises(ValueError):
            compose_inventory(self.base, [alias])

    def test_native_only_inventory_requires_receiving_interpreter_decision(self):
        with self.assertRaises(ValueError):
            compose_inventory({"schema_version": "1.0.0", "sources": [], "runs": []},
                              [self.entry])

    def test_exact_health_source_and_terms_matching(self):
        lock = {"sources": [
            {"id": "terms", "sha256": "5" * 64, "url": "https://example.invalid/terms"},
            {"id": "pph-exact", "bytes": 12, "sha256": "4" * 64,
             "url": "https://example.invalid/source", "rights": {
                 "license": "fictional", "local_research_use": "permitted",
                 "terms_source_id": "terms"}},
        ]}
        requirements = {"pph": {
            "bytes": 12, "sha256": "4" * 64, "source_url": "https://example.invalid/source",
            "license": "fictional", "terms_sha256": "5" * 64,
            "terms_url": "https://example.invalid/terms",
        }}
        self.assertEqual(health_source_ids(lock, requirements), {"pph": "pph-exact"})
        wrong = copy.deepcopy(lock)
        wrong["sources"][0]["sha256"] = "6" * 64
        with self.assertRaises(ValueError):
            health_source_ids(wrong, requirements)
        duplicate = copy.deepcopy(lock)
        duplicate["sources"].append({**lock["sources"][1], "id": "alias"})
        with self.assertRaises(ValueError):
            health_source_ids(duplicate, requirements)


class PublicReadbackTests(unittest.TestCase):
    def test_only_the_reviewed_paths_are_silver_candidates(self):
        from tools import prepare_medallion_registration as check

        result = check.public_plan()
        self.assertEqual(result["roles"], {
            "abs": {"materialised_derivative": 18, "supporting_evidence": 10, "reconciliation_evidence": 1},
            "adii": {"materialised_derivative": 2, "supporting_evidence": 6}})
        self.assertEqual(result["paths"], 37)
        self.assertEqual(result["distinct_file_digests"], 36)
        self.assertEqual(result["distinct_candidate_digests"], 19)
        self.assertEqual(result["candidate_files"], 20)
        self.assertFalse(result["catalogue_registration"])
        for k in ("originals_verified", "producer_closure_verified", "native_dhe_qualification",
                  "scientific_admission_granted", "publication_authorised", "adii_sa3_allocation"):
            self.assertIs(result[k], False)
        self.assertNotIn("paths_by_role", result)

    def test_manifest_and_purpose_must_agree_even_when_totals_match(self):
        from tools import prepare_medallion_registration as check
        import json

        packet = json.loads(check.PACKET.read_bytes())
        editions = json.loads(check.PUBLIC_RELEASE.read_bytes())["releases"]
        self.assertEqual(check.reconcile_public(packet["public_releases"], editions)["paths"], 37)
        for index in range(2):
            for field in ("repository", "revision", "license", "kind"):
                changed = copy.deepcopy(packet["public_releases"])
                changed[index][field] = "other"
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
            for field in ("candidate_layer", "purpose", "path", "sha256", "bytes", "storage", "oid"):
                changed = copy.deepcopy(packet["public_releases"])
                docs = changed[index]["files"]
                a, b = [next(i for i, row in enumerate(docs) if row["candidate_layer"] == label)
                        for label in (None, "silver")]
                if docs[a][field] == docs[b][field]:
                    docs[a][field] = "invalid"
                else:
                    docs[a][field], docs[b][field] = docs[b][field], docs[a][field]
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
            for mutation in ("omit", "repeat"):
                changed = copy.deepcopy(packet["public_releases"])
                docs = changed[index]["files"]
                if mutation == "omit":
                    docs.pop()
                else:
                    docs.append(copy.deepcopy(docs[0]))
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
        for changed in ([], packet["public_releases"] * 2, packet["public_releases"][:1]):
            with self.assertRaises(ValueError):
                check.reconcile_public(changed, editions)

    def test_public_readback_does_not_silently_ignore_a_requested_receipt(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        from tools import prepare_medallion_registration as check

        args = ["prepare", "--check-public-readback", "first", "--check-public-readback", "second"]
        with (patch.object(sys, "argv", args), patch.object(check, "check_public_readback") as reader,
              redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err):
            check.main()
        self.assertEqual(err.exception.code, 2)
        reader.assert_not_called()

    def test_public_readback_rejects_substitute_evidence_and_drift(self):
        from tools import prepare_medallion_registration as check
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "invented.json"
            fixture.write_text('{"kind": "native_support_readback", "status": "passed"}')
            with self.assertRaises(ValueError):
                check.check_public_readback(fixture)
            for name in ("PACKET", "PUBLIC_RELEASE", "PAIRED_RUNS"):
                with self.subTest(name=name), patch.object(check, name, fixture), self.assertRaises(ValueError):
                    check.public_plan()


if __name__ == "__main__":
    unittest.main()
