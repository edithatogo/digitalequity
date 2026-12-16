"""Offline source-completeness checks for the bounded Queensland acquisition."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import urllib.parse

from tools import acquire_mbsp_inventory as acquisition


BASE = (
    "https://spatial.infrastructure.gov.au/server/rest/services/"
    "Mobile_Black_Spot_Program_Funded/MapServer/1"
)


def fixtures():
    """Return source-shaped responses with independently chosen identities."""
    attributes = [
        {"OBJECTID": 37, "MBSP_ID": "MBSP-QLD-034", "State": "QLD",
         "Location": "Goldsborough Valley", "Grantee": "Telstra",
         "Round": "Round 1", "Site_Status": "Complete",
         "Completion_Date": "Jun, 2018"},
        {"OBJECTID": 12, "MBSP_ID": "MBSP5-QLD-014", "State": "QLD",
         "Location": "Fitzroy Island", "Grantee": "Telstra",
         "Round": "Round 5", "Site_Status": "Complete",
         "Completion_Date": "May, 2023"},
    ]
    metadata = {
        "id": 1, "type": "Feature Layer", "geometryType": "esriGeometryPoint",
        "objectIdField": "OBJECTID", "hasZ": False, "hasM": False,
        "extent": {"spatialReference": {"wkid": 4326}},
        "maxRecordCount": 2000,
        "fields": [
            {"name": name, "type": "esriFieldTypeOID" if name == "OBJECTID"
             else "esriFieldTypeString"} for name in attributes[0]
        ],
    }
    index = {"features": [{"attributes": {
        key: row[key] for key in ("OBJECTID", "MBSP_ID", "State")
    }} for row in attributes]}
    features = {
        "geometryType": "esriGeometryPoint",
        "spatialReference": {"wkid": 4326},
        "features": [
            {"attributes": row, "geometry": {"x": x, "y": y}}
            for row, x, y in zip(attributes, [145.76, 145.99], [-17.19, -16.93])
        ],
    }
    return {
        "layer": metadata,
        "terms": {"licenseInfo": (
            'This dataset is licensed under <a href="https://'
            'creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.'
        )},
        "count_before": {"count": 2}, "count_after": {"count": 2},
        "ids_before": {"objectIdFieldName": "OBJECTID", "objectIds": [12, 37]},
        "ids_after": {"objectIdFieldName": "OBJECTID", "objectIds": [37, 12]},
        "index_before": copy.deepcopy(index),
        "index_after": copy.deepcopy(index),
        "features": features,
    }


class FakeSource:
    """Resolve the fixed URLs without allowing an accidental network request."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []
        self.ordinals = {"count": 0, "ids": 0, "index": 0}

    def __call__(self, url):
        self.calls.append(url)
        parsed = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qs(parsed.query)
        if url == BASE + "?f=json":
            name = "layer"
        elif url == BASE + "/iteminfo?f=json":
            name = "terms"
        else:
            endpoint = parsed.scheme + "://" + parsed.netloc + parsed.path
            if endpoint != BASE + "/query":
                raise AssertionError("unexpected endpoint: " + url)
            if query.get("where") != ["State='QLD'"]:
                raise AssertionError("missing exact Queensland selection")
            if query.get("returnCountOnly") == ["true"]:
                kind = "count"
            elif query.get("returnIdsOnly") == ["true"]:
                kind = "ids"
            elif query.get("returnGeometry") == ["false"]:
                kind = "index"
            else:
                kind = "features"
            if kind == "features":
                name = kind
                if query.get("outSR") != ["4326"]:
                    raise AssertionError("unexpected output CRS")
            else:
                ordinal = self.ordinals[kind]
                self.ordinals[kind] += 1
                if ordinal > 1:
                    raise AssertionError("unbounded source queries")
                name = kind + ("_before" if ordinal == 0 else "_after")
        value = self.responses[name]
        if isinstance(value, Exception):
            raise value
        return value if isinstance(value, bytes) else json.dumps(value).encode()


class InventoryAcquisitionTests(unittest.TestCase):
    """Test source disagreement and publication failure without live HTTP."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.output = Path(self.temporary.name) / "inventory"
        self.responses = fixtures()

    def run_acquisition(self):
        source = FakeSource(self.responses)
        receipt = acquisition.acquire_inventory(self.output, fetch=source)
        return receipt, source

    def reject(self, pattern):
        with self.assertRaisesRegex(ValueError, pattern):
            self.run_acquisition()
        self.assertFalse(self.output.exists())

    def test_success_preserves_bytes_semantics_and_scoped_receipt(self):
        receipt, source = self.run_acquisition()
        self.assertEqual(receipt["record_count"], 2)
        self.assertEqual(receipt["object_ids"], [12, 37])
        self.assertEqual(receipt["funded_site_ids"],
                         ["MBSP-QLD-034", "MBSP5-QLD-014"])
        self.assertEqual(receipt["scope"], "Queensland MBSP-funded sites only")
        self.assertFalse(receipt["complete_network_inventory"])
        self.assertFalse(receipt["untreated_controls_established"])
        self.assertFalse(receipt["operational_timing_inferred"])
        self.assertEqual(receipt["licence"], "CC-BY-4.0")
        self.assertEqual(len(source.calls), 9)
        for snapshot in receipt["snapshots"]:
            raw = (self.output / snapshot["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             snapshot["sha256"])
            self.assertEqual(len(raw), snapshot["byte_count"])
            self.assertTrue(snapshot["retrieved_at"].endswith("Z"))
        raw = (self.output / "features.json").read_bytes()
        self.assertEqual(raw, json.dumps(self.responses["features"]).encode())
        row = json.loads(raw)["features"][0]["attributes"]
        self.assertEqual(row["Completion_Date"], "Jun, 2018")
        self.assertEqual(row["Site_Status"], "Complete")
        self.assertNotIn("service_start_date", row)

    def test_null_completion_is_preserved_without_event_inference(self):
        self.responses["features"]["features"][0]["attributes"].update(
            Completion_Date=None, Site_Status="In Progress",
        )
        receipt, _ = self.run_acquisition()
        stored = json.loads((self.output / "features.json").read_bytes())
        attributes = stored["features"][0]["attributes"]
        self.assertIsNone(attributes["Completion_Date"])
        self.assertFalse(receipt["operational_timing_inferred"])

    def test_existing_output_is_never_touched_or_refetched(self):
        self.output.mkdir()
        sentinel = self.output / "existing.json"
        sentinel.write_bytes(b"unchanged")
        fetch = mock.Mock(side_effect=AssertionError("must not fetch"))
        with self.assertRaisesRegex(ValueError, "already exists"):
            acquisition.acquire_inventory(self.output, fetch=fetch)
        self.assertEqual(sentinel.read_bytes(), b"unchanged")
        fetch.assert_not_called()

    def test_arcgis_error_at_any_stage_does_not_publish(self):
        for name in self.responses:
            with self.subTest(name=name):
                self.responses = fixtures()
                self.responses[name] = {"error": {"code": 500}}
                self.reject("ArcGIS error")

    def test_truncated_feature_or_index_response_is_rejected(self):
        for name in ("features", "index_before", "index_after", "ids_before"):
            with self.subTest(name=name):
                self.responses = fixtures()
                self.responses[name]["exceededTransferLimit"] = True
                self.reject("transfer limit")

    def test_count_drift_or_missing_object_id_is_rejected(self):
        self.responses["count_after"]["count"] = 3
        self.reject("count")
        self.responses = fixtures()
        self.responses["ids_before"]["objectIds"] = [12]
        self.reject("count")

    def test_duplicate_extra_or_replaced_object_ids_are_rejected(self):
        for values in ([12, 12], [12, 37, 99], [12, 99]):
            with self.subTest(values=values):
                self.responses = fixtures()
                self.responses["ids_after"]["objectIds"] = values
                self.reject("object ID|count")

    def test_missing_extra_and_replaced_feature_identity_is_rejected(self):
        for action in ("missing", "extra", "replaced"):
            with self.subTest(action=action):
                self.responses = fixtures()
                rows = self.responses["features"]["features"]
                if action == "missing":
                    rows.pop()
                elif action == "extra":
                    rows.append(copy.deepcopy(rows[-1]))
                else:
                    rows[0]["attributes"]["MBSP_ID"] = "MBSP-QLD-999"
                self.reject("count|duplicate|site identity")

    def test_duplicate_blank_missing_or_changed_site_identity_is_rejected(self):
        for value in ("MBSP5-QLD-014", "", None, "MBSP-QLD-999"):
            with self.subTest(value=value):
                self.responses = fixtures()
                attributes = self.responses["index_after"]["features"][0]
                attributes["attributes"]["MBSP_ID"] = value
                self.reject("site ID|site identity")

    def test_non_queensland_feature_is_rejected(self):
        self.responses["features"]["features"][0]["attributes"]["State"] = "NSW"
        self.reject("Queensland")

    def test_unsorted_geometry_snapshot_is_rejected(self):
        self.responses["features"]["features"].reverse()
        self.reject("sorted")

    def test_unknown_crs_geometry_and_nonfinite_coordinates_are_rejected(self):
        for geometry in (None, {"x": 145, "y": -17, "z": 3},
                         {"x": 181, "y": -17}, {"x": True, "y": -17},
                         {"x": float("nan"), "y": -17}):
            with self.subTest(geometry=geometry):
                self.responses = fixtures()
                self.responses["features"]["features"][0]["geometry"] = geometry
                self.reject("geometry|coordinate|non-finite")
        self.responses = fixtures()
        self.responses["features"]["spatialReference"]["wkid"] = 7844
        self.reject("CRS")
        self.responses = fixtures()
        self.responses["layer"]["geometryType"] = "esriGeometryPolygon"
        self.reject("geometry")

    def test_missing_or_changed_terms_do_not_grant_rights(self):
        for info in (None, "Public download", "CC BY-NC 4.0"):
            with self.subTest(info=info):
                self.responses = fixtures()
                self.responses["terms"]["licenseInfo"] = info
                self.reject("licence")

    def test_duplicate_json_keys_and_oversized_bytes_are_rejected(self):
        self.responses["count_before"] = b'{"count": 2, "count": 3}'
        self.reject("duplicate JSON")
        self.responses = fixtures()
        self.responses["features"] = b" " * (acquisition.MAX_BYTES + 1)
        self.reject("byte bound")

    def test_fetch_failure_and_write_failure_leave_no_success(self):
        self.responses["index_after"] = OSError("network unavailable")
        with self.assertRaisesRegex(OSError, "network unavailable"):
            self.run_acquisition()
        self.assertFalse(self.output.exists())
        self.responses = fixtures()
        original = Path.open

        def failing_open(path, *args, **kwargs):
            if path.name == "features.json" and args and args[0] == "xb":
                raise OSError("disk full")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "open", failing_open):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.run_acquisition()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
