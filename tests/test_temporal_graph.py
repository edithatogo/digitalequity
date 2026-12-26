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

    def test_receiving_chronology_and_adjudication_precede_retrieval(self):
        import temporal_routes as routes

        path = routes.RECEIPT.with_name("pr2-route-decision.json")
        self.assertEqual(sha256(path), "6b6475be31b91b24efcbf2cd1dcb4c218b18926ecea4ffb304d92f705c4e5069")
        evidence = strict_json(path)
        self.assertEqual(evidence["access_comparison"]["cells_sha256"], routes.CELLS_SHA256)
        self.assertEqual(evidence["files"], strict_json(routes.RECEIPT)["files"])
        self.assertEqual(len(evidence["required_check_runs"]), 11)
        self.assertTrue(all(j["conclusion"] == "success" for j in evidence["required_check_runs"]))
        self.assertEqual([j for j in evidence["required_check_runs"] if j["completed_at"] > evidence["merged_at"]],
                         evidence["checks_after_merge"])
        self.assertEqual([j["name"] for j in evidence["checks_after_merge"]], ["evidence"])
        self.assertEqual({j["name"] for j in evidence["earlier_review"]["failed_checks"]}, {"evidence", "privacy"})
        directory = graph.ROOT / "conductor/tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval"
        self.assertEqual(sha256(directory / "adjudication.json"),
                         "ebe220bcb975ad16f347c10cb394bdfdfbaaae5a085f97fb279ddb0f6f5663f1")
        data = strict_json(directory / "adjudication.json")
        self.assertEqual(data["inventory_sha256"], sha256(graph.INVENTORY))
        for name, digest in data["files"].items():
            self.assertEqual(sha256(directory / name), digest)
        self.assertEqual(data["common"]["source_sha256"], self.source["sha256"])
        self.assertEqual(data["common"]["terms_sha256"], self.source["terms_sha256"])
        self.assertEqual(data["common"]["licence"], self.source["licence_name"])
        self.assertEqual(data["common"]["source_release_id"], self.source["source_release_id"])
        ids = [f"{n:02d}" for n in range(1, 33)]
        queries = (directory / "queries.txt").read_text().splitlines()
        answers = [line.split() for line in (directory / "answers.txt").read_text().splitlines()]
        self.assertEqual([q.split()[0] for q in queries], ids)
        self.assertEqual([a[0] for a in answers], ids)
        self.assertEqual(sum(a[1] == "declined" for a in answers), 6)
        observed = {e["id"] for e in self.doc["edges"]}
        for _, verdict, *edges in answers:
            self.assertTrue(edges)
            if edges != ["-"]:
                self.assertNotEqual(verdict, "declined")
                self.assertEqual(edges, sorted(set(edges)))
                self.assertTrue(set(edges) <= observed)
        self.assertEqual(sum(len(a) - 2 for a in answers if a[2] != "-"), 121)
        self.assertEqual(len({r["run_id"] for r in data["reviews"]}), 3)
        self.assertTrue(all(r["disposition"] == "pass" for r in data["reviews"]))

    def test_two_route_types_at_both_clocks_and_power_settings(self):
        import temporal_routes as routes

        # Left to right: road local, road regional, digital local, digital regional.
        # + = available, - = no path, x = blocked, ? = unknown, s = suppressed.
        expected = {
            ("start", "reference"): ("++++", "+-+-", "-+?-", "?s+-"),
            ("start", "north_off"): ("++x+", "+-x-", "-+x-", "?sx-"),
            ("change", "reference"): ("x+++", "x-+-", "-+?-", "xs+-"),
            ("change", "north_off"): ("x+x+", "x-x-", "-+x-", "xsx-"),
        }
        nodes, edges = graph.project(self.doc, self.source)
        rows = routes.walk(nodes, edges)
        self.assertEqual(rows, routes.walk(nodes[::-1], edges[::-1]))
        self.assertEqual(len(rows), 64)
        self.assertEqual(routes.patterns(rows), expected)
        self.assertEqual(len({routes.key(row) for row in rows}), 64)
        self.assertEqual(sum(r["status"] == "suppressed" for r in rows), 4)
        # Relay uses southern power, but its shared exchange uses northern power.
        pulse, = [r for r in rows if routes.key(r) == (
            "change", "north_off", "area:d", "digital", "clinic:local")]
        self.assertEqual(pulse["status"], "blocked")
        self.assertEqual(pulse["path"], "d-relay>haul-relay>session-main>power-relay>power-main")
        self.assertEqual(routes.reconcile(rows, rows)["compared_cells"], 64)
        for field in ("status", "path", "area"):
            candidate = [*rows]
            candidate[0] = {**candidate[0], field: "changed"}
            with self.subTest(field=field), self.assertRaises(ValueError):
                routes.reconcile(rows, candidate)
        edited = [{**r, "path": r["path"].replace("power-main", "power-relay")} for r in rows]
        with self.assertRaises(ValueError):
            routes.reconcile(edited, edited)
        for other in (rows[1:], rows + rows[:1], rows[:-1] + rows[:1]):
            with self.assertRaises(ValueError):
                routes.reconcile(other, other)

    def test_missing_or_duplicate_power_is_not_free_connectivity(self):
        import temporal_routes as routes

        nodes, edges = graph.project(self.doc, self.source)
        tie, = [e for e in edges if e["id"] == "power-main"]
        for inconsistent in ([e for e in edges if e is not tie], edges + [tie]):
            with self.assertRaises(ValueError):
                routes.walk(nodes, inconsistent)
        clipped = copy.deepcopy(nodes)
        clipped[0]["valid_to"] = clipped[0]["valid_from"]
        with self.assertRaises(ValueError):
            routes.walk(clipped, edges)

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
