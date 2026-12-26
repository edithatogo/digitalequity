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

    def test_decision_binds_both_receiving_gates_and_three_equivalent_replays(self):
        import temporal_lookup as lookup

        path = lookup.ROUTE_DECISION.with_name("pr3-lookup-decision.json")
        self.assertEqual(sha256(path), "61b03422d9f25b474fa242f04e084c939d7bc63253bdc0e172be055628f521d7")
        receipt = strict_json(path)
        self.assertEqual(receipt["decision"], "keep_sql")
        self.assertTrue(receipt["synthetic"])
        for key in ("scientific_admission", "publication_authorised", "care_approval",
                    "production_serving", "raw_redistribution_authorised", "external_outreach"):
            self.assertIs(receipt[key], False)
        prereg, comparison = receipt["receiving_decisions"]
        self.assertEqual(prereg["main_commit"], comparison["base_commit"])
        self.assertEqual((prereg["pr"], comparison["pr"]), (182, 183))
        for record in (prereg, comparison):
            checks = record["required_check_runs"]
            self.assertEqual(len({j["name"] for j in checks}), 11)
            self.assertTrue(all(j["app"] == 15368 and j["conclusion"] == "success" for j in checks))
            self.assertEqual([j["name"] for j in checks if j["completed_at"] > record["merged_at"]],
                             record["checks_after_merge"])
            self.assertEqual(record["open_review_threads_at_reception"], 0)
            self.assertEqual(len({r["run_id"] for r in record["panels"]}), 3)
            self.assertTrue(all(r["disposition"] == "pass" for r in record["panels"]))
        for name, checksum in receipt["accepted_files_sha256"].items():
            if name.startswith(("fixtures/", "tools/", "conductor/", "tests/verify_track26_")):
                self.assertEqual(sha256(graph.ROOT / name), checksum)
        self.assertEqual(receipt["hosted_check"]["conclusion"], "success")
        self.assertEqual(receipt["hosted_check"]["name"], "synthetic-silver")
        self.assertEqual(receipt["hosted_check"]["trigger"], "pull_request")
        header, _ = lookup.protocol()
        answers = lookup.answer_key(header)
        self.assertEqual(receipt["quality"], lookup.grade(answers, answers))
        self.assertEqual(receipt["response_sha256"], lookup.digest(answers))
        self.assertEqual([r["location"] for r in receipt["replays"]], ["local", "local", "hosted"])
        for replay in receipt["replays"]:
            self.assertEqual(replay["deterministic_sha256"], receipt["deterministic_sha256"])
            self.assertEqual(set(replay["times"]), {"sql", "walk"})
            for metrics in replay["times"].values():
                self.assertEqual(metrics["builds"], 10)
                self.assertEqual(metrics["lookups"], 6400)
                self.assertLessEqual(metrics["max_build_ns"], 5_000_000_000)
                self.assertLessEqual(metrics["max_warm_p95_ns"], 50_000_000)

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

    def test_lookups_ignore_question_numbers_and_reject_unknown_or_extra_terms(self):
        import temporal_lookup as lookup
        import temporal_routes as routes

        nodes, edges = graph.project(self.doc, self.source)
        rows = routes.walk(nodes, edges)
        index, _ = lookup.make_index(lambda: (rows[::-1], edges))
        header, queries = lookup.protocol()
        answers = [lookup.answer(index, query) for query in queries]
        key = lookup.answer_key(header)
        self.assertEqual(answers, key)
        self.assertEqual([lookup.answer(index, q) for q in reversed(queries)], answers[::-1])
        self.assertEqual(lookup.grade(answers, key), {
            "queries": 32, "exact_responses": 32, "correct_answers": 26,
            "exact_edge_sets": 26, "complete_lineage": 26, "lineage_rules_met": 32,
            "valid": 26, "answered": 26, "refusals": 6, "correct_refusals": 6,
            "expected_pairs": 121, "returned_pairs": 121, "matched_pairs": 121,
            "precision": 1., "recall": 1., "coverage": 1., "passed": True})
        for bad in ("", "01 " + queries[0], queries[1].upper(), queries[2] + " ",
                    "access  start reference area:a", "lineage\tlicence", "lineage licence\n",
                    "power start area:d clinic:z", "path start north_off area:a tower clinic:local",
                    "path north_off start area:a digital clinic:local", "access start actual area:b"):
            self.assertEqual(lookup.answer(index, bad), {"answer": "declined", "edges": []})
        for changed in (rows[1:], rows + rows[:1], [dict(rows[0], path="")]+rows[1:]):
            with self.assertRaises(ValueError):
                lookup.make_index(lambda: (changed, edges))
        with self.assertRaises(ValueError):
            lookup.make_index(lambda: (rows, [e for e in edges if e["id"] != "power-main"]))
        with self.assertRaises(ValueError):
            lookup.make_index(lambda: (rows, [dict(e, target="power:south") if e["id"] == "power-main"
                                              else e for e in edges]))
        self.assertNotIn("lineage", lookup.answer(index, "lineage terms"))

    def test_scores_distinguish_citations_lineage_and_refused_questions(self):
        import temporal_lookup as lookup

        header, _ = lookup.protocol()
        key = lookup.answer_key(header)
        for pos, alt in [(0, {"edges": ["a-east"]}), (2, {"answer": "blocked"}),
                         (9, {"lineage": None}), (25, {"answer": "declined"}),
                         (27, {"answer": "available"}), (30, {"edges": ["a-east"]})]:
            got = copy.deepcopy(key)
            got[pos].update(alt)
            self.assertFalse(lookup.grade(got, key)["passed"])
        got = copy.deepcopy(key)
        got[0]["edges"] = ["a-east", "west", "b-east"]
        report = lookup.grade(got, key)
        self.assertEqual(report["matched_pairs"], 120)
        self.assertEqual(report["returned_pairs"], 122)
        self.assertAlmostEqual(report["precision"], 120 / 122)
        self.assertAlmostEqual(report["recall"], 120 / 121)
        self.assertFalse(report["passed"])
        with self.assertRaises(ValueError):
            lookup.grade(key[:-1], key)
        self.assertEqual(lookup.timing([5, 2, 7, 1, 6]), {"count": 5, "median_ns": 5,
                                                      "p95_ns": 7, "max_ns": 7})
        self.assertEqual(lookup.timing(list(range(1, 101)))["p95_ns"], 95)
        self.assertEqual(lookup.decision([{"sql": True, "walk": True}] * 2), "keep_sql")
        self.assertEqual(lookup.decision([{"sql": False, "walk": True}] * 2), "select_traversal")
        self.assertEqual(lookup.decision([{"sql": False, "walk": True}, {"sql": True, "walk": True}]), "defer")
        self.assertEqual(lookup.decision([{"sql": False, "walk": False}] * 2), "defer")

    def test_refusing_valid_questions_is_never_retrieval_success(self):
        import temporal_lookup as lookup

        header, _ = lookup.protocol()
        key = lookup.answer_key(header)
        report = lookup.grade([{"answer": "declined", "edges": []} for _ in key], key)
        self.assertEqual(report["correct_answers"], 0)
        self.assertEqual(report["answered"], 0)
        self.assertEqual(report["coverage"], 0)
        self.assertEqual(report["complete_lineage"], 0)
        self.assertEqual(report["exact_edge_sets"], 0)
        self.assertEqual(report["lineage_rules_met"], 6)
        self.assertEqual(report["correct_refusals"], 6)
        self.assertEqual(report["exact_responses"], 6)
        self.assertFalse(report["passed"])

    def test_declines_require_absence_of_lineage_even_if_value_is_null(self):
        import temporal_lookup as lookup

        header, _ = lookup.protocol()
        key = lookup.answer_key(header)
        replies = copy.deepcopy(key)
        next(row for row in replies if row["answer"] == "declined")["lineage"] = None
        report = lookup.grade(replies, key)
        self.assertEqual(report["lineage_rules_met"], 31)
        self.assertEqual(report["exact_responses"], 31)
        self.assertEqual(report["correct_refusals"], 5)
        self.assertEqual(report["complete_lineage"], 26)
        self.assertFalse(report["passed"])

    def test_build_clock_counts_loading_and_indexing_without_shared_integrity_checks(self):
        import temporal_lookup as lookup
        import temporal_routes as routes
        from unittest.mock import patch

        nodes, edges = graph.project(self.doc, self.source)
        rows = routes.walk(nodes, edges)
        events = []

        def instrument(name, function):
            def call(*args):
                events.append(name)
                return function(*args)
            return call

        ticks = iter([100, 140])
        with (patch.object(lookup, "perf_counter_ns", instrument("clock", ticks.__next__)),
              patch.object(lookup, "provenance", instrument("provenance", lookup.provenance)),
              patch.object(lookup, "digest", instrument("routes", lookup.digest)),
              patch.object(lookup, "strict_json", instrument("inventory", lookup.strict_json)),
              patch.object(routes, "key", instrument("path", routes.key))):
            index, duration = lookup.make_index(instrument("load", lambda: (rows, edges)))
        self.assertEqual(len(index["paths"]), 64)
        self.assertEqual(duration, 40)
        self.assertEqual(events[:3], ["provenance", "clock", "load"])
        self.assertEqual(events[-3:], ["clock", "routes", "inventory"])
        self.assertEqual(set(events[3:-3]), {"path"})

    def test_timing_failures_require_remeasurement_before_a_recommendation(self):
        import temporal_lookup as lookup
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            import verify_track26_lookup as driver
        finally:
            sys.path.pop(0)
        header, _ = lookup.protocol()
        key = lookup.answer_key(header)

        def repeat():
            return [dict(manifest_sha256="one", measurements={method: dict(
                      answers=copy.deepcopy(key), build=lookup.timing([5_000_000_000] * 5),
                      warm=lookup.timing([50_000_000] * 3200)) for method in ("sql", "walk")})
                    for _ in range(2)]

        self.assertEqual(driver.score(repeat(), key)[0], "keep_sql")
        for slow in ("sql", "walk"):
            one = repeat()
            one[0]["measurements"][slow]["build"]["max_ns"] += 1
            self.assertEqual(driver.score(one, key)[0], "defer")
            both = repeat()
            for run in both:
                run["measurements"][slow]["warm"]["p95_ns"] += 1
            self.assertEqual(driver.score(both, key)[0], "defer")
        drift = repeat()
        drift[1]["measurements"]["walk"]["answers"][0]["answer"] = "blocked"
        with self.assertRaises(ValueError):
            driver.score(drift, key)
        with self.assertRaises(ValueError):
            driver.score(repeat()[:1], key)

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
