"""Opt-in comparison of GDAL block reads with independent TIFF decoding."""

import argparse
from pathlib import Path
import sys
import unittest

import numpy as np
import rasterio
from rasterio.warp import transform
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import dea_water as dea


class NativeWaterTests(unittest.TestCase):
    def test_independent_reader_and_boolean_counts(self):
        result = dea.inspect(self.root)
        with tifffile.TiffFile(self.root / "water.tif") as tif:
            page = tif.pages[0]
            tags = page.geotiff_tags
            self.assertEqual(tags["ProjectedCSTypeGeoKey"], 32655)
            self.assertEqual(tags["ProjLinearUnitsGeoKey"], 9001)
            self.assertEqual(tags["GTRasterTypeGeoKey"], 1)
            self.assertEqual(page.nodata, 1)
            self.assertEqual(page.dtype, np.uint8)
            self.assertEqual(list(page.shape), result["grid"]["proj:shape"])
            self.assertEqual(tags["ModelPixelScale"], [30.0, 30.0, 0.0])
            grid = result["grid"]["proj:transform"]
            self.assertEqual(tags["ModelTiepoint"], [0, 0, 0, grid[2], grid[5], 0])
            cells = page.asarray()
        expected = {
            "dry": np.count_nonzero(cells == 0),
            "wet": np.count_nonzero(cells == 128),
            "nodata": np.count_nonzero(cells & 1),
            "uncertain": np.count_nonzero(((cells & 1) == 0) & ((cells & 126) != 0)),
        }
        self.assertEqual(result["profile"]["counts"], expected)
        self.assertEqual(sum(expected.values()), cells.size)

    def test_utm_origin_and_negative_northing(self):
        # Zone 55 central meridian at the equator is 147 E, 500000 m easting.
        with rasterio.Env(PROJ_NETWORK="OFF"):
            lon, lat = transform("EPSG:32655", "EPSG:4326", [500000, 500000], [0, -1])
        self.assertAlmostEqual(lon[0], 147, places=9)
        self.assertAlmostEqual(lat[0], 0, places=9)
        self.assertLess(lat[1], 0)

    def test_bad_band_or_mask(self):
        for change in ({"nodata": 0}, {"count": 2}, {"dtype": "uint16"}, {"crs": None}):
            settings = dict(driver="GTiff", width=2, height=2, count=1, nodata=1,
                            crs="EPSG:32655", dtype="uint8",
                            transform=rasterio.transform.from_origin(30, -60, 30, 30))
            with self.subTest(change=change), rasterio.io.MemoryFile() as memory:
                with memory.open(**(settings | change)):
                    pass
                with self.assertRaisesRegex(ValueError, "unsupported native"):
                    dea.read_band(memory.read(), {})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    NativeWaterTests.root = parser.parse_args().source_root
    print("Independent TIFF reader", tifffile.__version__)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
