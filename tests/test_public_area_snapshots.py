# SPDX-License-Identifier: Apache-2.0
"""Check the five offline supplements' source bindings without any public data."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bitre_support
import coastal_support
import fnq_traffic
import jasper_gfm
import jasper_stage
import qld_snapshots as qs


class SnapshotTests(unittest.TestCase):
    def test_reviewed_lock_digests_and_terms(self):
        releases = (
            (qs.HERE, "census", fnq_traffic.LOCK),
            (qs.HERE, "notice", fnq_traffic.NOTICE_LOCK),
            (qs.HERE, "coast", coastal_support.LOCK),
            (qs.HERE, "hydro", jasper_stage.LOCK),
            (qs.HERE, "gfm", jasper_gfm.LOCK),
            (bitre_support.HERE, "bitre", bitre_support.LOCK),
        )
        bindings = {}
        for folder, key, digest in releases:
            raw = (folder / f"{key}-lock.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
            release = json.loads(raw)
            sources = release["sources"]
            ids = {item["id"] for item in sources}
            self.assertEqual(len(ids), len(sources))
            self.assertEqual(len({item["path"] for item in sources}), len(sources))
            for item in sources:
                self.assertTrue(item["url"].startswith("https://"))
                self.assertEqual(Path(item["path"]).name, item["path"])
                self.assertIn(item["rights"]["terms_source_id"], ids)
                self.assertEqual(item["rights"]["redistribution"], "not_assessed")
                self.assertEqual(item["rights"]["local_research_use"], "permitted")
                identity = item["sha256"], item["bytes"], item["url"]
                self.assertEqual(bindings.setdefault(item["path"], identity), identity)
            if "protocol_sha256" in release:
                path = {
                    "coast": "coast-protocol.json",
                    "gfm": "gfm-protocol.json",
                    "hydro": "protocol.json",
                }
                self.assertEqual(
                    hashlib.sha256((folder / path[key]).read_bytes()).hexdigest(),
                    release["protocol_sha256"],
                )

    def test_changed_bytes_cannot_pass_snapshot_after_verification(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            item = {"path": "x", "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
            (root / "x").write_bytes(b"abc")
            self.assertEqual(qs.snapshot(root, item), b"abc")
            for corrupt in (b"abd", b"abc\n", b""):
                (root / "x").write_bytes(corrupt)
                with self.assertRaises(ValueError):
                    qs.snapshot(root, item)

    def test_stale_inventory_and_duplicate_json_keys_fail_before_file_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = b'{"sources":[],"sources":[]}'
            (root / "test-lock.json").write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                qs.inventory(root, "test", "0" * 64, root)
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                qs.inventory(root, "test", hashlib.sha256(raw).hexdigest(), root)

    def test_missing_source_never_becomes_a_zero_or_empty_result(self):
        with tempfile.TemporaryDirectory() as empty:
            for module in (bitre_support, coastal_support, fnq_traffic, jasper_gfm, jasper_stage):
                with (
                    self.subTest(module=module),
                    self.assertRaisesRegex(ValueError, "source file unavailable"),
                ):
                    module.replay(Path(empty))


if __name__ == "__main__":
    unittest.main()
