"""Dev-only spatial acceptance checks; the subprocess needs system GDAL bindings.

Run with either Python: ``python3 -m unittest discover -s tests -p
test_spatial_fixtures.py``. Set DHE_GDAL_PYTHON to override /usr/bin/python3.
This dependency is not the project's production runtime.
"""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "tools/check_spatial_fixtures.py"
GDAL_PYTHON = os.environ.get("DHE_GDAL_PYTHON", "/usr/bin/python3")


class SpatialFixtureAcceptance(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(
            (ROOT / "fixtures/contracts/spatial-reference.json").read_text()
        )
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.bundle = None

    def run_checker(self):
        reference = self.directory / "reference.json"
        reference.write_text(json.dumps(self.data))
        command = [GDAL_PYTHON, str(CHECKER), "--reference", str(reference)]
        if self.bundle is not None:
            bundle_path = self.directory / "bundle.json"
            bundle_path.write_text(json.dumps(self.bundle))
            command += ["--bundle", str(bundle_path)]
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=20,
            # The checker must override an inherited request to enable networking.
            env={**os.environ, "PROJ_NETWORK": "ON"},
        )
        self.assertTrue(result.stdout, result.stderr)
        return result.returncode, json.loads(result.stdout)

    def rejected(self, fragment):
        returncode, report = self.run_checker()
        self.assertNotEqual(returncode, 0, "Invalid spatial fixture was accepted")
        self.assertEqual(report["status"], "failed")
        self.assertIn(fragment, " ".join(report["errors"]))

    def test_fixed_references_pass_offline(self):
        returncode, report = self.run_checker()
        self.assertEqual(returncode, 0, report)
        self.assertEqual(report["status"], "passed")
        self.assertFalse(report["runtime"]["proj_network_enabled"])
        self.assertEqual(report["counts"], {
            "crs": 2, "coordinates": 3, "projected_areas": 4, "allocations": 3
        })
        self.assertEqual(report["production_overlay_validation"], "not_performed")
        self.assertEqual(report["geoparquet_container_validation"], "not_performed")
        self.assertGreater(report["bundle_geometry_counts"]["non_null_geometries"], 0)

    def test_reversed_axis_contract_is_rejected(self):
        self.data["coordinate_contract"]["geographic_tuple_order"].reverse()
        self.rejected("axis order")

    def test_swapped_coordinate_values_are_rejected(self):
        case = self.data["coordinate_cases"][0]
        case["source_xy"].reverse()
        raw = bytes.fromhex(case["source_wkb_hex"])
        case["source_wkb_hex"] = (raw[:5] + raw[13:21] + raw[5:13]).hex()
        self.rejected("coordinates")

    def test_mislabelled_gda94_definition_is_rejected_even_with_matching_hash(self):
        artifact = self.data["crs_artifacts"][1]
        definition = json.loads((ROOT / artifact["path"]).read_text())
        definition["base_crs"]["name"] = "GDA94"
        definition["base_crs"]["datum"]["name"] = "Geocentric Datum of Australia 1994"
        definition["base_crs"]["id"]["code"] = 4283
        path = self.directory / "mislabelled.projjson"
        path.write_text(json.dumps(definition))
        artifact["path"] = str(path)
        artifact["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.rejected("definition")

    def test_changed_crs_hash_is_rejected(self):
        self.data["crs_artifacts"][0]["sha256"] = "0" * 64
        self.rejected("hash")

    def test_wrong_expected_area_is_rejected(self):
        self.data["projected_area_cases"][0]["expected_area_m2"] += 100
        self.rejected("area")

    def test_corrupt_wrong_type_empty_nonfinite_3d_and_invalid_wkb_are_rejected(self):
        original = deepcopy(self.data)
        point = original["coordinate_cases"][0]["source_wkb_hex"]
        polygon = bytes.fromhex(original["projected_area_cases"][0]["wkb_hex"])
        mutations = {
            "truncated": "01030000000100000005000000",
            "wrong_type": point,
            "empty": (bytes.fromhex(point)[:5] + struct.pack("<dd", float("nan"), float("nan"))).hex(),
            "nonfinite": (bytes.fromhex(point)[:5] + struct.pack("<dd", float("inf"), -25)).hex(),
            "three_dimensional": (struct.pack("<BI", 1, 1001) + bytes.fromhex(point)[5:] + struct.pack("<d", 0)).hex(),
            "self_intersection": (polygon[:29] + polygon[45:61] + polygon[29:45] + polygon[61:]).hex(),
        }
        for label, value in mutations.items():
            with self.subTest(label=label):
                self.data = deepcopy(original)
                if label in {"empty", "nonfinite", "three_dimensional"}:
                    self.data["coordinate_cases"][0]["source_wkb_hex"] = value
                else:
                    self.data["projected_area_cases"][0]["wkb_hex"] = value
                self.rejected("geometry")

    def test_fractional_population_cannot_be_rounded(self):
        self.data["allocation_cases"][1]["expected_allocated_population"] = [25, 76]
        self.rejected("allocation")

    def test_uncovered_population_cannot_be_erased(self):
        self.data["allocation_cases"][2]["expected_unallocated_population"] = 0
        self.rejected("allocation")

    def load_bundle(self):
        self.bundle = json.loads((ROOT / "fixtures/contracts/minimal.json").read_text())
        return self.bundle["tables"]

    def test_bundle_nonempty_hex_must_be_valid_wkb(self):
        self.load_bundle()["area"]["rows"][0]["geometry"] = "01020304"
        self.rejected("geometry")

    def test_bundle_cannot_relabel_canonical_crs(self):
        self.load_bundle()["area"]["geo"]["columns"]["geometry"]["crs"]["id"]["code"] = 4283
        self.rejected("explicit CRS")

    def test_bundle_coordinates_must_be_within_canonical_bounds(self):
        row = self.load_bundle()["radio_site"]["rows"][0]
        raw = bytes.fromhex(row["geometry"])
        row["geometry"] = (raw[:5] + struct.pack("<dd", 0, -25)).hex()
        self.rejected("bounds")

    def test_bundle_required_geometry_cannot_be_null(self):
        self.load_bundle()["radio_site"]["rows"][0]["geometry"] = None
        self.rejected("not nullable")


if __name__ == "__main__":
    unittest.main()
