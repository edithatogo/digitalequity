"""Keep the handoff and the implementation queue in agreement."""
from collections import Counter
import json
from pathlib import Path
import re
import unittest

BASE = Path(__file__).resolve().parents[1] / "conductor"


class ContinuationRegistryTests(unittest.TestCase):
    def test_public_queue_matches_owning_plans(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        registry = (BASE / "tracks.md").read_text()
        queue = (BASE / "stacked-prs.md").read_text()
        fields = {"in_progress": "active_slices", "completed": "completed_slices",
                  "blocked": "blocked_slices"}
        indicators = {"in_progress": "~", "blocked": "!", "completed": "x", "new": " "}
        for number in range(7, 16):
            track = f"TRACK-{number:02}"
            with self.subTest(track=track):
                record, = [item for item in plan["tracks"] if item["id"] == track]
                path = BASE / record["plan_path"]
                self.assertTrue(path.is_file())
                owner = json.loads(path.with_name("metadata.json").read_bytes())
                self.assertEqual(owner["display_id"], track)
                self.assertEqual(record["metadata_status"], owner["status"])
                parts = [p for p in plan["pull_request_slices"] if p["track_id"] == track]
                if owner["status"] == "archived":
                    self.assertTrue(record["archived"] is True)
                    self.assertEqual(record["lifecycle_status"], "archived")
                    self.assertEqual(record["archive_review_status"], "passed")
                    self.assertEqual(record["status"], "completed")
                    self.assertEqual(owner["execution_status"], "completed")
                    self.assertEqual(owner["remaining_work"], [])
                    self.assertTrue(all(p["status"] == "completed" for p in parts))
                    self.assertNotIn(f"**{track} —", registry)
                    self.assertEqual(path.parent, BASE / "archive" / owner["track_id"])
                    self.assertFalse((BASE / "tracks" / owner["track_id"]).exists())
                    index = (BASE / "archive/index.md").read_text()
                    self.assertIn(f'./{owner["track_id"]}/index.md', index)
                    self.assertNotRegex(path.read_text(), r"(?m)^- \[[!~ ]\]")
                else:
                    self.assertEqual(record["status"], owner["status"])
                    self.assertEqual(path.parent, BASE / "tracks" / owner["track_id"])
                    self.assertIn(f'- [{indicators[owner["status"]]}] **{track} —', registry)
                for part in parts:
                    self.assertEqual(part["plan_path"], record["plan_path"])
                    self.assertEqual(part["spec_path"], record["spec_path"])
                    self.assertTrue((BASE / part["spec_path"]).is_file())
                self.assertEqual(len(parts), owner["planned_pr_count"])
                ids = Counter(p["id"] for p in parts)
                self.assertEqual(ids, Counter(record["pr_ids"]))
                self.assertEqual(ids, Counter({k: 1 for k in ids}))
                for state, key in fields.items():
                    self.assertCountEqual(owner.get(key, []), [p["id"] for p in parts if p["status"] == state])
                for part in parts:
                    prefix = "| " + part["id"] + " |"
                    row, = [line for line in queue.splitlines() if line.startswith(prefix)]
                    self.assertRegex(row.split("|")[4].strip(), "^" + re.escape(part["status"]) + r"\b")
