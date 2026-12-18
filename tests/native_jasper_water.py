"""Opt-in TIFF and coordinate cross-checks on the locked Cairns source packet."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pyproj
import rasterio
import tifffile
from rasterio.warp import transform_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_water as jw


def independent_centres():
    # Dense boundary sampling through pyproj instead of GDAL transform_bounds.
    pyproj.network.set_network_enabled(False)
    to_native = pyproj.Transformer.from_crs(4326, 32655, always_xy=True)
    to_lonlat = pyproj.Transformer.from_crs(32655, 4326, always_xy=True)
    west, south, east, north = jw.BBOX
    left, bottom, right, top = to_native.transform_bounds(west, south, east, north, densify_pts=301)
    x, y = np.meshgrid(np.arange(int(left // 30)-2, int(right // 30)+3) * 30,
                       np.arange(int(bottom // 30)-2, int(top // 30)+3) * 30)
    lon, lat = to_lonlat.transform(x, y, errcheck=True)
    keep = (west <= lon) & (lon < east) & (south <= lat) & (lat < north)
    return x[keep], y[keep]


def independent_codes(path, x, y):
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        tags = page.geotiff_tags
        if (tags["GTRasterTypeGeoKey"] != 1 or tags["ProjectedCSTypeGeoKey"] != 32655
                or tags["ModelPixelScale"] != [30, 30, 0] or page.nodata != 1):
            raise ValueError("native support mismatch")
        left, top = tags["ModelTiepoint"][3:5]
        row = np.floor((top - y) / 30).astype(int)
        col = np.floor((x - left) / 30).astype(int)
        image = page.asarray()
        inside = (row >= 0) & (row < image.shape[0]) & (col >= 0) & (col < image.shape[1])
        data = image[row[inside], col[inside]]
        out = np.full(x.shape, 4, dtype=np.uint8)
        out[inside] = np.select([data == 0, data == 128, data % 2 == 1], [0, 1, 2], default=3)
        return out


class NativeJasperTests(unittest.TestCase):
    def test_independent_reader_agrees_at_every_centre(self):
        report = jw.inspect(self.root)
        self.assertEqual(report["event"]["status"], "target_search_empty")
        controls = report["technical_control"]["per_pair"]
        self.assertEqual(len(controls), 3)
        x, y = independent_centres()
        lock = jw.strict_json(jw.HERE / "source-lock.json")
        entries = {s["id"]: s for s in lock["sources"]}
        items = {f["id"]: f for role in ("prior", "post")
                 for f in jw.strict_json(self.root / entries[role]["path"])["features"]}
        with rasterio.Env(PROJ_NETWORK="OFF"):
            x0, y0 = jw.centres()
            np.testing.assert_array_equal(x, x0)
            np.testing.assert_array_equal(y, y0)
            for result in controls:
                reference = []
                for uid in result["ids"]:
                    original = independent_codes(self.root / entries[uid]["path"], x, y)
                    observed = jw.cells(self.root, entries[uid], items[uid], x, y)
                    np.testing.assert_array_equal(original, observed)
                    reference.append(original)
                both = np.count_nonzero((reference[0] < 2) & (reference[1] < 2))
                self.assertEqual(both, result["common_valid"])
                if not both:
                    self.assertIsNone(result["dry_to_wet_fraction_of_common"])

    def test_synthetic_one_pixel_shift_and_masked_water(self):
        with tempfile.TemporaryDirectory() as tmp, rasterio.Env(PROJ_NETWORK="OFF"):
            root = Path(tmp)
            x = np.arange(360000, 360150, 30)
            y = np.full(5, -1860000)
            results = []
            for shift, values in [(0, [0, 128, 1, 192]), (30, [0, 128, 128, 1])]:
                transform = rasterio.transform.from_origin(359985 + shift, -1859985, 30, 30)
                path = root / f"{shift}.tif"
                with rasterio.open(path, "w", driver="GTiff", width=4, height=1, count=1,
                                   nodata=1, dtype="uint8", crs="EPSG:32655",
                                   transform=transform) as src:
                    src.write(np.array([values], dtype="uint8"), 1)
                    bbox = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
                grid = {"proj:transform": list(transform), "proj:shape": [1, 4],
                        "proj:code": "EPSG:32655"}
                asset = "derivative/ga_ls_wo_3/1-6-0/" + path.name
                source = {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "url": "https://dea-public-data.s3.ap-southeast-2.amazonaws.com/" + asset,
                          "reference_period": "2023-11-11T00:00:00Z"}
                band = {**grid, "href": "s3://dea-public-data/" + asset,
                        "raster:bands": [{"nodata": 1, "data_type": "uint8", "unit": "1"}]}
                props = {**grid, "datetime": source["reference_period"], "odc:dataset_version": "1.6.0",
                         "odc:producer": "ga.gov.au", "proj:epsg": 32655, "gsd": 30}
                item = {"properties": props, "assets": {"water": band}, "bbox": bbox}
                results.append(jw.cells(root, source, item, x, y))
                with self.assertRaisesRegex(ValueError, "input changed"):
                    jw.cells(root, source | {"sha256": "0"*64}, item, x, y)
            self.assertEqual(results[0].tolist(), [0, 1, 2, 3, 4])
            self.assertEqual(results[1].tolist(), [4, 0, 1, 1, 2])
            bins = np.bincount(results[0]*5 + results[1], minlength=25).tolist()
            report = jw.support(bins, 5)
            self.assertEqual(report["common_valid"], 1)
            self.assertEqual(report["transitions"]["wet"]["dry"], 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    NativeJasperTests.root = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]], verbosity=2)
