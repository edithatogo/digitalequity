# SPDX-License-Identifier: Apache-2.0
"""Offline synthetic probes for the bounded Medicare UCC source contract."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import medicare_ucc as ucc


def fixture():
    crs = {"wkid": 7844, "latestWkid": 7844}
    metadata = {"sqlType": "sqlTypeOther", "domain": None, "defaultValue": None}
    fields = [{**metadata, "name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID"},
              {**metadata, "name": "State", "type": "esriFieldTypeString", "alias": "State", "length": 3}]
    item = {"id": ucc.ITEM, "access": "public", "url": ucc.BASE, "accessInformation": ucc.ORG,
            "title": "Medicare Urgent Care Clinics", "licenseInfo": ucc.LICENCE,
            "modified": 1788908410000}
    layer = {"id": 0, "name": ucc.LAYER, "objectIdField": "OBJECTID", "fields": fields,
             "serviceItemId": ucc.ITEM, "geometryType": "esriGeometryPoint", "hasZ": False,
             "hasM": False, "spatialReference": crs, "maxRecordCount": 2000,
             "editingInfo": {"dataLastEditDate": 1787882340723}, "copyrightText": ucc.ORG}
    service = {"serviceItemId": ucc.ITEM, "layers": [{"id": 0, "name": ucc.LAYER}],
               "copyrightText": ucc.ORG, "serviceDescription": "This dataset was published July 2026."}
    sites = [{"attributes": {"OBJECTID": i, "State": state}, "geometry": {"x": x, "y": y}}
             for i, state, x, y in [(4, "QLD", 146, -17), (6, "NSW", 150, -33), (9, "QLD", 145, -16)]]

    def features(rows):
        return {"objectIdFieldName": "OBJECTID", "geometryType": "esriGeometryPoint",
                "globalIdFieldName": "", "uniqueIdField": {"name": "OBJECTID", "isSystemMaintained": True},
                "spatialReference": crs, "fields": copy.deepcopy(fields), "features": copy.deepcopy(rows)}

    def ids(values):
        return {"objectIdFieldName": "OBJECTID", "objectIds": values}

    data = {"terms": item, "service": service, "layer": layer,
            "qld_count": {"count": 2}, "qld_ids": ids([9, 4]), "qld": features(sites[::2]),
            "national_count": {"count": 3}, "national_ids": ids([4, 6, 9]),
            "national": features(sites)}
    for key in ("qld", "qld_count", "qld_ids", "layer", "terms"):
        data[key + "_after"] = copy.deepcopy(data[key])
    return data


class MedicareUCCTests(unittest.TestCase):
    def test_fixed_requests_minimise_fields_and_keep_native_geography(self):
        self.assertEqual(set(ucc.requests()), set(fixture()))
        for url in ucc.requests().values():
            parsed = urlparse(url)
            self.assertEqual(parsed.scheme, "https")
            params = parse_qs(parsed.query)
            if "outFields" in params:
                self.assertEqual(params["outFields"], ["OBJECTID,State"])
                self.assertEqual(params["outSR"], ["7844"])

    def test_complete_native_subset_never_claims_open_clinics(self):
        data = fixture()
        data["qld_after"]["features"].reverse()
        summary = ucc.validate(data)
        self.assertEqual(summary["qld_records"], 2)
        self.assertEqual(summary["national_records"], 3)
        self.assertEqual(summary["distinct_qld_points"], 2)
        self.assertFalse(summary["operational_status_established"])
        self.assertNotIn("OBJECTID", json.dumps(summary))

    def test_counts_membership_geometry_and_version_must_agree(self):
        for key, field, value in [
                ("qld_ids", "objectIds", [4, 7]), ("national_ids", "objectIds", [9, 4, 4]),
                ("qld_count_after", "count", 3), ("national_count", "count", True),
                ("qld", "exceededTransferLimit", True), ("qld", "spatialReference", {"wkid": 4326}),
                ("national", "geometryType", "esriGeometryPolygon"),
                ("layer_after", "editingInfo", {"dataLastEditDate": 1787882340724}),
                ("terms", "licenseInfo", "unspecified"), ("service", "serviceItemId", "different"),
                ("terms", "url", "https://example.org"), ("layer", "maxRecordCount", 1)]:
            with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                data = fixture()
                data[key][field] = value
                ucc.validate(data)

    def test_geographic_and_contact_fields_refused(self):
        for key, part, value in [
                ("qld", "attributes", {"Phone": "forbidden"}),
                ("qld", "attributes", {"OBJECTID": True}),
                ("qld", "geometry", {"x": -17, "y": 146}),
                ("qld", "geometry", {"z": 20}),
                ("qld_after", "geometry", {"x": 146.2}),
                ("national", "geometry", {"x": 146.2}),
                ("national", "attributes", {"State": "VIC"})]:
            with self.subTest(key=key, part=part), self.assertRaises(ValueError):
                data = fixture()
                data[key]["features"][0][part].update(value)
                ucc.validate(data)

    def test_unrequested_arrays_refused_before_persisting_any_query(self):
        for key in ("qld_count", "qld_ids", "qld", "national_count", "national_ids",
                    "national", "qld_after", "qld_ids_after", "qld_count_after"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                data = fixture()
                data[key]["contacts"] = ["fictional"]
                root = Path(directory) / "snapshot"
                calls = []

                def read(name, url):
                    calls.append(name)
                    return json.dumps(data[name]).encode()

                with self.assertRaises(ucc.Refusal):
                    ucc.capture(root, read, clock=lambda: "2026-10-01T00:00:00+00:00")
                self.assertEqual(calls[-1], key)
                self.assertEqual(list(root.iterdir()), [])
                with self.assertRaises(ucc.Refusal):
                    ucc.validate(data)

    def test_nested_feature_metadata_cannot_carry_unrequested_payloads(self):
        for name in ("fields", "uniqueIdField", "globalIdFieldName"):
            with self.subTest(field=name), self.assertRaises(ucc.Refusal):
                data = fixture()
                item = data["national"]
                if name == "fields":
                    item[name][0]["domain"] = {"contacts": ["fictional"]}
                elif name == "uniqueIdField":
                    item[name]["contacts"] = ["fictional"]
                else:
                    item[name] = "unexpected"
                ucc.validate(data)

    def test_source_lock_offline_replay_and_gate_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "snapshot"
            data = fixture()
            release = ucc.capture(root, lambda key, url: json.dumps(data[key]).encode(),
                                  clock=lambda: "2026-10-01T00:00:00+00:00")
            replay = ucc.verify(root, release["dossier_sha256"])
            self.assertEqual(replay, release)
            self.assertFalse(replay["atlas"]["source_admitted"])
            self.assertIsNone(replay["atlas"]["numeric_result"])
            self.assertEqual({b["gate"] for b in replay["atlas"]["blockers"]},
                             {"identity", "currency", "capability", "completeness"})
            with self.assertRaises(FileExistsError):
                ucc.capture(root, lambda key, url: self.fail("reused destination"))
            with self.assertRaises(ValueError):
                ucc.verify(root, "0" * 64)
            (root / "qld.json").write_text("{}")
            with self.assertRaises(ValueError):
                ucc.verify(root, release["dossier_sha256"])

    def test_shared_point_is_not_silently_dropped_or_counted_as_a_unique_premise(self):
        data = fixture()
        for key in ("qld", "qld_after", "national"):
            data[key]["features"][-1]["geometry"] = {"x": 146, "y": -17}
        summary = ucc.validate(data)
        self.assertEqual((summary["qld_records"], summary["distinct_qld_points"]), (2, 1))

    def test_gate_promotion_and_impossible_capture_dates_refused_even_after_rehash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "snapshot"
            data = fixture()
            ucc.capture(root, lambda key, url: json.dumps(data[key]).encode(),
                        clock=lambda: "2026-10-01T00:00:00+00:00")
            path = root / "dossier.json"
            original = json.loads(path.read_bytes())
            for field in ("currency", "timestamp"):
                altered = copy.deepcopy(original)
                if field == "currency":
                    altered["gates"]["currency"] = {"status": "passed", "evidence_ids": ["review"]}
                else:
                    altered["source_lock"]["sources"][0]["retrieved_or_generated_utc"] = "2019-01-01T00:00:00+00:00"
                raw = json.dumps(altered).encode()
                path.write_bytes(raw)
                with self.subTest(field=field), self.assertRaises(ValueError):
                    ucc.verify(root, hashlib.sha256(raw).hexdigest())

    def test_unrecognised_terms_stop_before_feature_collection(self):
        with tempfile.TemporaryDirectory() as folder:
            calls = []

            def read(key, url):
                calls.append(key)
                return json.dumps({**fixture()[key], "licenseInfo": "unknown"}).encode()

            root = Path(folder) / "snapshot"
            with self.assertRaises(ValueError):
                ucc.capture(root, read)
            self.assertEqual(calls, ["terms"])
            self.assertFalse((root / "dossier.json").exists())


if __name__ == "__main__":
    unittest.main()
