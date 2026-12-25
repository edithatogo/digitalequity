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


if __name__ == "__main__":
    unittest.main()
