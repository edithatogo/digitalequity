# SPDX-License-Identifier: Apache-2.0
"""Read raw GeoTIFF blocks with tifffile and rebuild GFM support independently."""

import argparse
import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pyproj
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_gfm as g


def centres():
    pyproj.network.set_network_enabled(False)
    projection = "+proj=aeqd +lat_0=-19.5 +lon_0=131.5 +x_0=6988408.5356 +y_0=7654884.53733 +datum=WGS84"
    forward = pyproj.Transformer.from_crs(4326, projection, always_xy=True)
    inverse = pyproj.Transformer.from_crs(projection, 4326, always_xy=True)
    west, south, east, north = 145.65, -17.05, 145.85, -16.8
    l, b, r, t = forward.transform_bounds(west, south, east, north, densify_pts=301)
    x, y = np.meshgrid(
        10 + 20 * np.arange(int(l // 20) - 3, int(r // 20) + 4),
        10 + 20 * np.arange(int(t // 20) + 3, int(b // 20) - 4, -1),
    )
    lon, lat = inverse.transform(x, y, errcheck=True)
    keep = (lon >= west) & (lon < east) & (lat >= south) & (lat < north)
    return (8100000 - y[keep]) // 20, (x[keep] - 8400000) // 20


def read_tiles(path, row, col):
    with tifffile.TiffFile(path) as image:
        page = image.pages[0]
        tags = page.geotiff_tags
        required = {
            "GTRasterTypeGeoKey": 1,
            "GeographicTypeGeoKey": 4326,
            "ProjCoordTransGeoKey": 12,
            "ProjLinearUnitsGeoKey": 9001,
            "ProjFalseEastingGeoKey": 6988408.5356,
            "ProjFalseNorthingGeoKey": 7654884.53733,
            "ProjCenterLongGeoKey": 131.5,
            "ProjCenterLatGeoKey": -19.5,
            "ModelPixelScale": [20, 20, 0],
            "ModelTiepoint": [0, 0, 0, 8400000, 8100000, 0],
        }
        if (
            any(tags[k] != v for k, v in required.items())
            or page.nodata != 255
            or page.shape != (15000, 15000)
            or page.tilelength != 512
            or page.tilewidth != 512
        ):
            raise ValueError("unexpected raw GeoTIFF support")
        top, bottom = row.min() // 512, row.max() // 512
        left, right = col.min() // 512, col.max() // 512
        block = np.empty(((bottom - top + 1) * 512, (right - left + 1) * 512), dtype=np.uint8)
        for i in range(top, bottom + 1):
            for j in range(left, right + 1):
                index = int(30 * i + j)
                image.filehandle.seek(page.dataoffsets[index])
                raw = image.filehandle.read(page.databytecounts[index])
                values, offset, _ = page.decode(raw, index)
                if offset[2:4] != (512 * i, 512 * j):
                    raise ValueError("misplaced TIFF block")
                y, x = 512 * (i - top), 512 * (j - left)
                block[y : y + 512, x : x + 512] = values[0, :, :, 0]
        return block[row - 512 * top, col - 512 * left]


class RadarReplay(unittest.TestCase):
    def test_every_native_centre_and_sensitivity(self):
        result = g.replay(ROOT)
        row, col = centres()
        for mode in ("primary", "allow_advisory", "strong"):
            self.assertEqual(len(row), result["comparisons"][mode]["centres"])
        observed = {}
        for tag in ("event", "base"):
            catalogue = json.loads((ROOT / f"GFM-{tag}.json").read_text())
            self.assertEqual(len(catalogue["features"]), 3)
            for feature in catalogue["features"]:
                layers = [
                    read_tiles(ROOT / entry["href"].split("/")[-1], row, col)
                    for entry in (
                        feature["assets"][k]
                        for k in (
                            "ensemble_flood_extent",
                            "exclusion_mask",
                            "advisory_flags",
                            "ensemble_likelihood",
                        )
                    )
                ]
                if np.all(layers[0] == 255):
                    self.assertTrue(all(np.all(a == 255) for a in layers))
                else:
                    self.assertNotIn(tag, observed)
                    observed[tag] = layers
        for mode, output in result["comparisons"].items():
            grids = {}
            for tag, (coded, mask, flags, score) in observed.items():
                self.assertTrue(np.array_equal(coded == 255, score == 255))
                self.assertFalse(((mask == 255) | (flags == 255)).any())
                states = coded.copy()
                if mode == "strong":
                    states[(score > 25) & (score < 75)] = 3
                if mode != "allow_advisory":
                    states[flags > 0] = 4
                states[((coded == 1) & (score < 50)) | ((coded == 0) & (score >= 50))] = 5
                states[mask > 0] = 6
                states[coded == 255] = 2
                grids[tag] = states
            encoded = grids["base"] * 9 + grids["event"]
            self.assertEqual(
                hashlib.sha256(encoded.tobytes()).hexdigest(), output["ordered_state_pairs_sha256"]
            )
            self.assertEqual(
                int(((grids["base"] < 2) & (grids["event"] < 2)).sum()), output["both_eligible"]
            )
            self.assertEqual(
                int(((grids["base"] == 0) & (grids["event"] == 1)).sum()), output["new_detections"]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])
