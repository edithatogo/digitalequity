# SPDX-License-Identifier: Apache-2.0
"""Known answers for the inert access projection. No native runtime required."""

import copy
from datetime import UTC, datetime
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import temporal_graph as graph
from source_readiness import sha256, strict_json


class TemporalGraphTests(unittest.TestCase):
    def setUp(self):
        self.doc = strict_json(graph.FIXTURE / "network.json")
        self.source = strict_json(graph.INVENTORY)["sources"][0]["receipt"]

    def test_locked_contract_and_distinct_intervals(self):
        self.assertEqual(sha256(graph.INVENTORY), graph.INVENTORY_SHA256)
        for name, key in (("network.json", "sha256"), ("terms.txt", "terms_sha256")):
            self.assertEqual(sha256(graph.FIXTURE / name), self.source[key])
        nodes, edges = graph.project(self.doc, self.source)
        self.assertEqual([len(nodes), len(edges)], [15, 24])
        self.assertEqual({r["id"] for r in nodes if r["type"] == "area"},
                         {"area:a", "area:b", "area:c", "area:d"})
        self.assertEqual({r["status"] for r in edges},
                         {"available", "unavailable", "unknown", "suppressed"})
        self.assertEqual({r["id"] for r in edges if r["evidence_class"] == "unknown"},
                         {"d-east", "d-west", "c-shared"})
        phases = [r for r in edges if r["source"] == "road:east" and r["target"] == "clinic:local"]
        self.assertEqual([r["status"] for r in phases], ["available", "unavailable"])
        boundary = datetime(2023, 12, 15, 14, tzinfo=UTC)
        self.assertEqual(phases[0]["valid_to"], boundary)
        self.assertEqual(phases[1]["valid_from"], boundary)
        for row in nodes + edges:
            self.assertEqual(row["source_release_id"], "synthetic_access_network_v1")
            self.assertEqual(row["source_sha256"], self.source["sha256"])
            self.assertEqual(row["terms_sha256"], self.source["terms_sha256"])
            self.assertEqual(row["licence"], "Apache-2.0")
            self.assertIn(row["evidence_class"], ("modelled_scenario", "unknown"))
        self.doc["nodes"].reverse()
        self.doc["edges"].reverse()
        self.assertEqual(graph.project(self.doc, self.source), (nodes, edges))

    def test_holds_and_mismatched_source_identity_fail_closed(self):
        for key, value in (
            ("source_release_id", "other"), ("source_id", "different"),
            ("analysis_eligibility", "conditional"), ("reuse_status", "unknown"),
            ("licence_name", "restricted"), ("redistribution_status", "prohibited"),
            ("receipt_status", "metadata_only"), ("access_status", "public"),
            ("native_geography", "IARE"), ("native_resolution", "v2"),
            ("observed_start", "2023-12-13T00:00:00Z"), ("terms_sha256", "1"*64),
            ("sha256", "0"*64), ("attribution", ""),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                graph.project(self.doc, {**self.source, key: value})
        for key, value in (("source_release_id", "other"), ("synthetic", 1),
                           ("native_geography", "ILOC"), ("vintage", "v2"),
                           ("valid_to", "2023-12-16T00:00:00Z"), ("unreviewed", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                graph.project({**self.doc, key: value}, self.source)

    def test_reject_bad_keys_endpoints_support_and_uncertainty(self):
        for table, changes in (
            ("nodes", {"id": "road:a"}), ("nodes", {"type": "area", "id": "area:"}),
            ("nodes", {"zone": "IARE"}), ("nodes", {"type": []}),
            ("nodes", {"population": 4}), ("nodes", {"status": "suppressed"}),
            ("edges", {"source": "area:absent"}), ("edges", {"target": "road:missing"}),
            ("edges", {"source": "clinic:local"}), ("edges", {"relation": "requires_power"}),
            ("edges", {"source": "road:east", "target": "road:east"}),
            ("edges", {"valid_from": "2023-12-12T13:59:59Z"}),
            ("edges", {"valid_to": "2023-12-18T14:00:01Z"}),
            ("edges", {"valid_from": "2023-12-12T14:00:00"}),
            ("edges", {"valid_from": "2023-12-18T14:00:00Z"}),
            ("edges", {"valid_from": "2023-12-18T14:00:01Z"}),
            ("edges", {"valid_to": "2023-12-32T00:00:00Z"}),
            ("edges", {"status": None}), ("edges", {"weight": 0}),
            ("edges", {"evidence_class": "source_observed"}),
        ):
            candidate = copy.deepcopy(self.doc)
            candidate[table][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                graph.project(candidate, self.source)

    def test_never_overwrite_duplicate_or_conflicting_observations(self):
        for table in ("nodes", "edges"):
            candidate = copy.deepcopy(self.doc)
            candidate[table].append(candidate[table][0])
            with self.subTest(table=table), self.assertRaises(ValueError):
                graph.project(candidate, self.source)
            with self.subTest(empty=table), self.assertRaises(ValueError):
                graph.project({**self.doc, table: []}, self.source)
        for status in ("available", "unavailable", "unknown"):
            candidate = copy.deepcopy(self.doc)
            candidate["edges"].append({**candidate["edges"][0], "id": "duplicate", "status": status})
            with self.subTest(status=status), self.assertRaises(ValueError):
                graph.project(candidate, self.source)


if __name__ == "__main__":
    unittest.main()
