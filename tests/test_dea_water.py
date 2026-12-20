"""TRACK-12 spatial admission and pixel classification on synthetic support."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import dea_water as dea


def counts(*codes):
    bins = [0] * 256
    for code in codes:
        bins[code] += 1
    return dea.partition(bins, len(codes))


class WaterTests(unittest.TestCase):
    def test_all_bit_patterns_are_conserved_once(self):
        report = counts(*range(256))
        self.assertEqual(report["counts"],
                         {"dry": 1, "wet": 1, "nodata": 128, "uncertain": 126})
        self.assertEqual(report["valid"], 2)
        self.assertEqual(report["wet_fraction_of_valid"], 0.5)
        self.assertEqual(report["unknown_fraction"], 254 / 256)

    def test_mixed_water_and_quality_bits_never_count_as_wet_or_dry(self):
        for flag in (2, 4, 8, 16, 32, 64, 126):
            with self.subTest(flag=flag):
                report = counts(flag, flag | 128, 129, 255)
                self.assertEqual(report["counts"]["uncertain"], 2)
                self.assertIsNone(report["wet_fraction_of_valid"])
                self.assertEqual(report["support"], "no_valid_observation")

    def test_no_land_or_population_inference(self):
        for codes, label in [([128, 128, 1], "all_valid_wet"),
                             ([0, 0], "all_valid_dry"), ([0, 128], "mixed")]:
            report = counts(*codes)
            self.assertEqual(report["support"], label)
            for field in ("population_exposed", "flood_event", "outage", "reliability"):
                self.assertIsNone(report[field])

    def test_reject_empty_incomplete_or_corrupt_histogram(self):
        for bins, total in [([0] * 256, 0), ([0] * 256, 1), ([1], 1),
                            ([True] + [0] * 255, 1), ([-1, 2] + [0] * 254, 1)]:
            with self.assertRaises(ValueError):
                dea.partition(bins, total)

    def setUp(self):
        grid = {"proj:shape": [2, 3], "proj:transform": [30, 0, 30, 0, -30, -60, 0, 0, 1],
                "proj:code": "EPSG:32655"}
        self.item = {
            "id": dea.ITEM, "collection": "ga_ls_wo_3", "type": "Feature",
            "bbox": [145, -18, 147, -16],
            "properties": {**grid, "odc:product": "ga_ls_wo_3", "odc:dataset_version": "1.6.0",
                           "odc:producer": "ga.gov.au", "dea:dataset_maturity": "final",
                           "proj:epsg": 32655, "gsd": 30, "landsat:collection_category": "T1",
                           "start_datetime": "2024-07-17T00:00:00Z",
                           "datetime": "2024-07-17T00:00:05Z",
                           "end_datetime": "2024-07-17T00:00:10Z",
                           "created": "2024-08-01T00:00:00Z"},
            "assets": {"water": {**grid, "href": dea.ASSET, "roles": ["data"],
                                 "raster:bands": [{"nodata": 1, "data_type": "uint8", "unit": "1"}]}}}
        self.grid = copy.deepcopy(grid)

    def test_metadata_grid_and_footprint(self):
        dea.validate_item(self.item)
        dea.validate_grid(self.item, self.grid, [144, -19, 148, -15])

    def test_refuse_date_identity_crs_or_asset_mismatch(self):
        for key, value in [("proj:epsg", 32755), ("odc:dataset_version", "2.0.0"),
                           ("dea:dataset_maturity", "interim"), ("gsd", 15),
                           ("created", "2023-02-01T00:00:00Z"),
                           ("datetime", "2024-07-17T00:00:05"),
                           ("end_datetime", "2024-07-16T23:59:59Z")]:
            bad = copy.deepcopy(self.item)
            bad["properties"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                dea.validate_item(bad)
        for key, value in [("href", "file:///wrong"), ("proj:shape", [3, 2]),
                           ("raster:bands", [{"nodata": 0, "data_type": "uint8"}])]:
            bad = copy.deepcopy(self.item)
            bad["assets"]["water"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                dea.validate_item(bad)

    def test_refuse_false_spatial_match(self):
        with self.assertRaises(ValueError):
            dea.validate_grid(self.item, self.grid, [-160, 60, -145, 69])
        self.grid["proj:transform"][2] += 30
        with self.assertRaises(ValueError):
            dea.validate_grid(self.item, self.grid, [144, -19, 148, -15])
        self.item["bbox"] = [140, -32, 141, -30]
        with self.assertRaises(ValueError):
            dea.validate_item(self.item)

    def test_licence_or_evidence_drift_stops_before_decode(self):
        for field, value in (("license", "unknown"), ("terms_source_id", "DEA_WATER_ITEM"),
                             ("local_research_use", "not_permitted")):
            lock = dea.strict_json(dea.LOCK)
            lock["sources"][0]["rights"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                dea.validate_lock(lock)
        lock = dea.strict_json(dea.LOCK)
        lock["sources"].pop()
        with self.assertRaises(ValueError):
            dea.validate_lock(lock)

    def test_identity_binds_the_bytes_parsed_after_source_checks(self):
        for replace in ("lock.json", "item.json"):
            with self.subTest(replace=replace), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                lock = dea.strict_json(dea.LOCK)
                for source in lock["sources"]:
                    data = (json.dumps(self.item).encode() if source["path"] == "item.json"
                            else b"synthetic evidence")
                    source.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                    if source["id"] in ("DEA_WATER_ITEM", "DEA_WATER_LANDSAT"):
                        source["reference_period"] = self.item["properties"]["datetime"]
                    (root / source["path"]).write_bytes(data)
                raw = json.dumps(lock).encode()
                lock_path = root / "lock.json"
                lock_path.write_bytes(raw)
                verify = dea.verify_sources

                def change_after_verification(evidence, folder):
                    verified = verify(evidence, folder)
                    # Even valid JSON with altered whitespace is a different edition.
                    path = root / replace
                    path.write_bytes(path.read_bytes() + b" ")
                    return verified

                with (patch.object(dea, "LOCK", lock_path),
                      patch.object(dea, "verify_sources", side_effect=change_after_verification),
                      patch.object(dea, "read_band", return_value={}) as decode):
                    if replace == "item.json":
                        with self.assertRaisesRegex(ValueError, "metadata bytes changed"):
                            dea.inspect(root)
                        decode.assert_not_called()
                    else:
                        result = dea.inspect(root)
                        self.assertEqual(result["source_lock_sha256"], hashlib.sha256(raw).hexdigest())
                        decode.assert_called_once()

    def test_missing_or_substituted_bytes_fail_before_native_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for entry in dea.strict_json(dea.LOCK)["sources"]:
                (root / entry["path"]).write_bytes(b"altered")
            with patch.object(dea, "read_band") as decode:
                with self.assertRaisesRegex(ValueError, "source bytes differ"):
                    dea.inspect(root)
                decode.assert_not_called()


if __name__ == "__main__":
    unittest.main()
