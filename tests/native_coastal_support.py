# SPDX-License-Identifier: Apache-2.0
"""Check all frozen probe states against a separate GDAL centre rasterisation."""

import argparse
import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coastal_support as cs


class CoastalReplay(unittest.TestCase):
    def test_gdal_centre_membership_and_service_spots(self):
        result = cs.replay(ROOT)
        self.assertEqual(result["status"], "native_probe_support_only")
        polygons = {}
        for k, count in ((11, 68), (12, 3443)):
            layer = result["layers"][str(k)]
            self.assertEqual(layer["point_checks"], 4)
            self.assertEqual(layer["disagreements"], [])
            polygons[k] = []
            for offset in range(0, count, 500):
                page = json.loads((ROOT / f"coast-page-{k}-{offset}.json").read_text())
                for feature in page["features"]:
                    # GDAL's scanline fill accepts a list of rings with even-odd
                    # parity. These are temporary masks, never geometry exports.
                    polygons[k].append({"type": "Polygon", "coordinates": feature["geometry"]["rings"]})
            self.assertEqual(len(polygons[k]), count)
        with rasterio.Env(PROJ_NETWORK="OFF", GDAL_NUM_THREADS="1"):
            for columns, rows in ((80, 100), (40, 50)):
                transform = rasterio.transform.from_bounds(145.65, -17.05, 145.85, -16.8, columns, rows)
                masks = [
                    rasterize(
                        polygons[k],
                        out_shape=(rows, columns),
                        transform=transform,
                        dtype="uint8",
                        all_touched=False,
                        skip_invalid=False,
                    )
                    for k in (11, 12)
                ]
                codes = np.flipud(masks[0] + 2 * masks[1])
                evidence = result["support"][str(columns)]
                self.assertEqual(evidence["boundary"], 0)
                self.assertEqual(
                    hashlib.sha256(codes.tobytes()).hexdigest(), evidence["south_to_north_sha256"]
                )
                self.assertEqual(
                    np.bincount(codes.ravel(), minlength=4).tolist(),
                    [evidence[k] for k in ("neither", "high_only", "medium_only", "both")],
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])
