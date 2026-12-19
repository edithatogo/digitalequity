# SPDX-License-Identifier: Apache-2.0
"""Check all frozen probe states against a separate GDAL centre rasterisation."""

import argparse
import hashlib
import itertools
import json
import sys
import unittest
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coastal_support as cs


class CoastalReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = cs.replay(ROOT)

    def test_all_frozen_ring_roles_and_isolated_contacts(self):
        # Separate orientation formula and vertex frequencies, without using
        # the producer's signed areas, integer scale or segment intersections.
        with localcontext() as arithmetic:
            arithmetic.prec = 52
            for k, count, expected in ((11, 68, (178, 463, 312, 36)), (12, 3443, (3443, 229, 170, 61))):
                shells = holes = touches = with_contacts = 0
                ids = set()
                for offset in range(0, count, 500):
                    raw = (ROOT / f"coast-page-{k}-{offset}.json").read_bytes()
                    for feature in json.loads(raw, parse_float=Decimal)["features"]:
                        ids.add(feature["attributes"]["objectid"])
                        seen = Counter()
                        for ring in feature["geometry"]["rings"]:
                            sign = sum((u - x) * (y + v) for (x, y), (u, v) in itertools.pairwise(ring))
                            self.assertNotEqual(sign, 0)
                            shells += sign > 0
                            holes += sign < 0
                            seen.update({tuple(p) for p in ring})
                        touches += sum(n > 1 for n in seen.values())
                        with_contacts += any(n > 1 for n in seen.values())
                layer = self.result["layers"][str(k)]
                self.assertEqual(len(ids), count)
                self.assertEqual((shells, holes, touches, with_contacts), expected)
                self.assertEqual(
                    (layer["shells"], layer["holes"], layer["point_contacts"]), (shells, holes, touches)
                )

    def test_gdal_centre_membership_and_service_spots(self):
        result = self.result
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
