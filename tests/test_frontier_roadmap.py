# SPDX-License-Identifier: Apache-2.0
"""Verify Australia-only public-data frontier tracks agree with the registry."""

import json
import re
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "conductor"
INDICATORS = {"new": " ", "in_progress": "~", "completed": "x", "blocked": "!"}
SLICE_FIELDS = {
    "in_progress": "active_slices",
    "completed": "completed_slices",
    "blocked": "blocked_slices",
}


class FrontierRoadmapTests(unittest.TestCase):
    def test_frontier_tracks_match_registry_and_roadmap(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        registry = (BASE / "tracks.md").read_text(encoding="utf-8")
        queue = (BASE / "stacked-prs.md").read_text(encoding="utf-8")
        roadmap = (BASE / "roadmap.md").read_text(encoding="utf-8")
        for token in ("dapane", "mchs", "Platinum", "CARE", "TRACK-16", "TRACK-19", "TRACK-20", "TRACK-23", "two-stage"):
            self.assertIn(token, roadmap)
        for number in (*range(16, 24), 25, 26):
            track = f"TRACK-{number:02}"
            with self.subTest(track=track):
                (record,) = [item for item in plan["tracks"] if item["id"] == track]
                status = record["status"]
                self.assertIn(status, INDICATORS)
                self.assertEqual(record["metadata_status"], status)
                track_dir = BASE / "tracks" / record["conductor_track_id"]
                for name in ("index.md", "metadata.json", "spec.md", "plan.md"):
                    self.assertTrue((track_dir / name).is_file())
                owner = json.loads((track_dir / "metadata.json").read_bytes())
                self.assertEqual(owner["display_id"], track)
                self.assertEqual(owner["status"], status)
                self.assertEqual(owner["scope_boundaries"]["geography"], "Australia")
                self.assertEqual(
                    owner["scope_boundaries"]["external_outreach"],
                    "deferred_to_roadmap",
                )
                parts = [
                    p for p in plan["pull_request_slices"] if p["track_id"] == track
                ]
                self.assertEqual(len(parts), owner["planned_pr_count"])
                self.assertCountEqual(record["pr_ids"], [p["id"] for p in parts])
                # One actionable entry per open package, including planned work.
                todo = [part["id"] for part in parts if part["status"] != "completed"]
                actions = [line.split(maxsplit=1) for line in owner["remaining_work"]]
                self.assertTrue(all(len(action) == 2 for action in actions))
                self.assertCountEqual([action[0] for action in actions], todo)
                self.assertIn(f"- [{INDICATORS[status]}] **{track} —", registry)
                for state, field in SLICE_FIELDS.items():
                    self.assertCountEqual(
                        owner.get(field, []),
                        [p["id"] for p in parts if p["status"] == state],
                    )
                for part in parts:
                    self.assertIn(part["status"], INDICATORS)
                    (row,) = [
                        line
                        for line in queue.splitlines()
                        if line.startswith("| " + part["id"] + " |")
                    ]
                    self.assertRegex(
                        row.split("|")[4].strip(),
                        "^" + re.escape(part["status"]) + r"\b",
                    )
                    if part["status"] == "new":
                        continue
                    ref = part["verification"]
                    self.assertIsInstance(ref, str)
                    evidence = BASE / ref
                    self.assertTrue(evidence.resolve().is_relative_to(BASE.resolve()))
                    self.assertTrue(evidence.is_file(), ref)


    def test_decision_portfolio_binds_protocols_and_retains_all_scientific_holds(self):
        import hashlib

        folder = BASE / "tracks/track_25_research_execution_and_manuscripts_20261223"
        packet = json.loads((folder / "portfolio/feasibility.json").read_bytes())
        self.assertEqual(packet["slice_id"], "TRACK-25-PR-4")
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        slices = {s["id"]: s for s in plan["pull_request_slices"]}
        work = slices[packet["slice_id"]]
        self.assertIn(work["status"], ("in_progress", "completed"))
        self.assertEqual(work["depends_on"], ["TRACK-25-PR-1", "TRACK-17-PR-2"])
        for parent in work["depends_on"]:
            self.assertEqual(slices[parent]["status"], "completed")
            self.assertIn(slices[parent]["verification"], packet["evidence_sha256"])
        self.assertEqual(packet["scope"], "AU_public_protocols_only")
        self.assertEqual(packet["common_rules_sha256"],
                         hashlib.sha256((folder / "portfolio/README.md").read_bytes()).hexdigest())
        self.assertEqual(packet["emails_sent"], 0)
        for flag in ("real_data_executed", "scientific_admission", "publication_authorised",
                     "care_approval", "new_data_acquired"):
            self.assertIs(packet[flag], False)
        self.assertEqual(packet["empirical_outputs"], {
            "causal_status": "not_estimable", "economic_status": "not_estimable",
            "causal_effect": None, "qaly_gain": None, "icer": None,
        })
        studies = packet["protocols"]
        self.assertEqual([record["id"] for record in studies], [f"{n:02}" for n in range(2, 8)])
        self.assertEqual([r["execution_limit"] for r in studies], [
            "feasibility_only", "scenario_only", "feasibility_only", "scenario_only",
            "feasibility_only", "scenario_only",
        ])
        required = {
            "02": slices["TRACK-25-PR-1"]["verification"],
            "03": slices["TRACK-17-PR-2"]["verification"],
            "04": "verification/public-replay-20261226/reproduction.json",
            "05": "verification/track-12-outage-validation-20261221/README.md",
            "06": "protocols/track-11-conditional-sap-20261220.json",
            "07": "protocols/track-11-conditional-economics-20261220.json",
        }
        files = set()
        for record in studies:
            identifier = record["id"]
            p = folder / f"portfolio/study-{identifier}.md"
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), record["protocol_sha256"])
            self.assertTrue(record["owner_tracks"])
            self.assertTrue(record["missing_inputs"])
            self.assertIn(required[identifier], record["evidence"])
            if identifier in ("04", "06"):
                self.assertIn("verification/track-17-20261222/pr3-quasi-experimental-mars.json",
                              record["evidence"])
            files.update(record["evidence"])
            self.assertIs(record["empirical_execution"], False)
        self.assertEqual(set(packet["evidence_sha256"]), files)
        for relative, expected in packet["evidence_sha256"].items():
            self.assertEqual(hashlib.sha256((BASE / relative).read_bytes()).hexdigest(), expected)
        source = "protocols/track-11-study-readiness-20261220.json"
        self.assertIn(source, files)
        readiness = json.loads((BASE / source).read_bytes())
        for family, count in (("causal", 9), ("economic", 8)):
            held = {name: item["status"] for name, item in readiness[family].items()}
            self.assertEqual(len(held), count)
            self.assertEqual(held, packet["held_requirements"][family])
            self.assertTrue(set(held.values()) <= {"insufficient", "missing"})

    def test_track20_enforces_two_stage_upstream_confirmation_gate(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        (record,) = [item for item in plan["tracks"] if item["id"] == "TRACK-20"]
        track_dir = BASE / "tracks" / record["conductor_track_id"]
        owner = json.loads((track_dir / "metadata.json").read_bytes())
        self.assertEqual(
            owner["scope_boundaries"]["retirement_policy"],
            "two_stage_upstream_confirmed_only",
        )
        for name in ("spec.md", "plan.md"):
            text = (track_dir / name).read_text(encoding="utf-8")
            self.assertIn("Stage A", text)
            self.assertIn("Stage B", text)


if __name__ == "__main__":
    unittest.main()
