# SPDX-License-Identifier: Apache-2.0
"""Synthetic route checks by default. Supply --sources DIR to test the retained public edition."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import audit_route_inventory as routes


def cli(*args):
    return subprocess.run(
        [sys.executable, "-IBS", routes.__file__, *args], check=False, capture_output=True
    )


class InventoryTests(unittest.TestCase):
    def test_unique_objects_belong_to_one_layer(self):
        for keys in ([8, 3], [3, 17]):
            ids = {"objectIdFieldName": "OBJECTID", "objectIds": keys}
            self.assertEqual(routes.reconcile({"count": 2}, ids), 2)

    def test_duplicate_incomplete_and_invalid_responses(self):
        count = {"count": 2}
        ids = {"objectIdFieldName": "OBJECTID", "objectIds": [1, 2]}
        for bad in ([2, 2], [2], [1, 2, 3], [1.0, 3], [True, 2], ["1", 3]):
            with self.subTest(keys=bad), self.assertRaises(ValueError):
                routes.reconcile(count, ids | {"objectIds": bad})
        for left, right in (
            ({"count": True}, ids | {"objectIds": [1]}),
            (count | {"exceededTransferLimit": True}, ids),
            (count, ids | {"exceededTransferLimit": True}),
            (count, ids | {"objectIdFieldName": "fid"}),
            (count, ids | {"error": {}}),
        ):
            with self.assertRaises(ValueError):
                routes.reconcile(left, right)

    def test_file_integrity_and_no_links(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path).resolve()
            blob = b'{"count":1}'
            digest = hashlib.sha256(blob).hexdigest()
            entry = {"bytes": len(blob), "sha256": digest}
            (root / "count.json").write_bytes(blob)
            (root / "alias.json").symlink_to("count.json")
            with routes.files._directory(root) as fd:
                self.assertEqual(routes.read(fd, "count.json", entry), {"count": 1})
                for name, bad in (
                    ("alias.json", entry),
                    ("count.json", entry | {"bytes": len(blob) + 1}),
                    ("count.json", entry | {"sha256": "0" * 64}),
                ):
                    with self.assertRaises(ValueError):
                        routes.read(fd, name, bad)
                (root / "count.json").write_bytes(b'{"count":2}')
                with self.assertRaises(ValueError):
                    routes.read(fd, "count.json", entry)

    def test_pinned_public_query_roles(self):
        lock = routes.source_lock()
        self.assertEqual(len(lock), 20)
        self.assertTrue(
            all(e["url"].startswith("https://spatial.infrastructure.gov.au/") for e in lock.values())
        )
        self.assertEqual(sum("returnIdsOnly=true" in e["url"] for e in lock.values()), 4)
        self.assertEqual(sum("returnCountOnly=true" in e["url"] for e in lock.values()), 4)

    def test_reject_replaced_source_manifest(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(routes, "PROOF", Path(temp).resolve()):
            (routes.PROOF / "sources.json").write_bytes(b'{"sources":{}}')
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                routes.source_lock()

    def test_refuse_missing_sources_missing_offline_and_unknown_flags(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for flags, reason in (
                ([], b"required: --offline"),
                (["--off"], b"required: --offline"),
                (["--offline"], b"main-meta.json"),
                (["--offline", "--rows", "rows.json"], b"unrecognized arguments"),
            ):
                run = cli("--sources", root, *flags)
                self.assertEqual((run.returncode, run.stdout), (2, b""))
                self.assertIn(reason, run.stderr)
                self.assertNotIn(b"Traceback", run.stderr)
            self.assertFalse(list(root.iterdir()))


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--sources":
    root = Path(sys.argv[2])

    def locked_subset(select):
        with routes.files._directory(root) as fd:
            return {n: routes.read(fd, n, entry) for n, entry in routes.source_lock().items() if select(n)}

    class NativeTests(unittest.TestCase):
        def test_changed_terms_and_reversed_dates(self):
            docs = locked_subset(lambda n: n.startswith("roads") or n.endswith("-meta.json"))
            with patch.dict(docs["main-meta.json"], licenseInfo=""), self.assertRaises(ValueError):
                routes.check_items(docs)
            config = docs["roads-items.json"]["widgets"]["widget_6"]["config"]
            config["text"] = (
                config["text"]
                .replace("12 November 2025", "*")
                .replace("31 January 2025", "12 November 2025")
                .replace("*", "31 January 2025")
            )
            with self.assertRaises(ValueError):
                routes.check_items(docs)

        def test_changed_service_metadata(self):
            docs = locked_subset(lambda n: n.startswith("pilot") or n == "roads-map.json")
            layer = docs["pilot0.json"]
            service = docs["pilot-service.json"]
            for obj, key, val in (
                (layer, "id", False),
                (layer, "fields", layer["fields"] + [{"name": "MNO"}]),
                (layer["extent"]["spatialReference"], "wkid", 7844),
                (layer["sourceSpatialReference"], "latestWkid", 7844),
                (service, "units", "esriMeters"),
                (service, "tables", None),
                (service["layers"][0], "geometryType", "esriGeometryPolygon"),
                (service["layers"][0], "id", False),
                (service, "serviceItemId", "other"),
            ):
                with (
                    self.subTest(key=key, val=val),
                    patch.dict(obj, {key: val}),
                    self.assertRaises(ValueError),
                ):
                    routes.service_counts(docs, "pilot", ["Pilot_Audit_Roads"])

        def test_locked_edition(self):
            summary = routes.replay(root)
            self.assertEqual(
                summary["layer_feature_counts"],
                {
                    "Pilot_Audit_Roads": 13901,
                    "Year_1_Roads": 254432,
                    "Year_2_Roads": 292956,
                    "Year_3_Roads": 238132,
                },
            )
            for key in ("surveyed_metres", "survey_denominator", "september_case_comparator"):
                self.assertIsNone(summary[key])
            self.assertFalse(summary["analytical_admission"])
            self.assertFalse(summary["carrier_tiers_admitted"])
            self.assertEqual(summary["absent_tier"], "unknown")
            self.assertEqual(summary["planning_map_coverage_as_of"], "2025-01-31")
            run = cli("--offline", "--sources", root)
            self.assertEqual((run.returncode, run.stderr), (0, b""))
            self.assertEqual(json.loads(run.stdout), summary)

    unittest.main(argv=[sys.argv[0], "NativeTests"])
elif __name__ == "__main__":
    unittest.main()
