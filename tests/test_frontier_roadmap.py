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
                    if part["status"] == "completed":
                        ref = part["verification"]
                        self.assertIsInstance(ref, str)
                        self.assertTrue((BASE / ref).is_file(), ref)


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
