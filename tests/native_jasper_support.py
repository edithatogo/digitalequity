# SPDX-License-Identifier: Apache-2.0
"""Check released counts, raw SAR support and inverse-projected centre membership."""

import argparse
import hashlib
import io
import itertools
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np
from affine import Affine
from openpyxl import load_workbook
from pyproj import Geod
from pyproj.transformer import TransformerGroup

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_mesh as mesh
import jasper_support as support
import native_jasper_gfm as raw_gfm


def inverse_labels(features, row, col, code):
    """Independent parity at source longitudes and latitudes. No projected polygon fill."""
    (inverse,) = [
        t
        for t in TransformerGroup(27706, 7844, always_xy=True, allow_ballpark=False).transformers
        if t.operations[1].to_json_dict()["id"]["code"] == code
    ]
    lon, lat = inverse.transform(8400010 + 20 * col, 8099990 - 20 * row, errcheck=True)
    order = np.argsort(lat)
    lon, lat = lon[order], lat[order]
    assigned = np.zeros(len(lat), dtype="int32")
    for label, feature in enumerate(features, 1):
        w, s, e, n = feature.bounds
        lo, hi = np.searchsorted(lat, [s, n])
        ids = lo + np.flatnonzero((lon[lo:hi] >= w) & (lon[lo:hi] <= e))
        if not len(ids):
            continue
        x, y = lon[ids], lat[ids]
        inside = np.zeros(len(x), dtype=bool)
        for ring in feature.rings:
            stops = np.searchsorted(y, np.asarray(ring)[:, 1])
            for ((a, b), (c, d)), (i, j) in zip(
                itertools.pairwise(ring), itertools.pairwise(stops), strict=True
            ):
                if i != j:
                    part = slice(min(i, j), max(i, j))
                    inside[part] ^= x[part] < a + (y[part] - b) * (c - a) / (d - b)
        selected = ids[inside]
        if np.any(assigned[selected]):
            raise AssertionError("overlapping native polygon interiors")
        assigned[selected] = label
    original = np.empty_like(assigned)
    original[order] = assigned
    return original


def touched(features, op, row, col):
    """Trace finer chords directly through integer grid lines, independently of GDAL."""
    left, top = col.min() - 2, row.min() - 2
    grid = np.zeros((row.max() - top + 3, col.max() - left + 3), dtype=bool)

    def mark(u, v):
        c, r = np.floor(u).astype(int), np.floor(v).astype(int)
        keep = (c >= 0) & (c < grid.shape[1]) & (r >= 0) & (r < grid.shape[0])
        grid[r[keep], c[keep]] = True

    endpoints = []
    for f in features:
        w, s, e, n = f.bounds
        if w > 146 or e < 145.5 or n < -17.2 or s > -16.6:
            continue
        for ring in f.rings:
            endpoints.extend(itertools.pairwise(ring))
    start, end = np.asarray(endpoints).transpose(1, 0, 2)
    n = np.maximum(1, np.ceil(np.max(np.abs(end - start), axis=1) / 0.0001).astype(int))
    idx = np.repeat(np.arange(len(n)), n)
    step = ((end - start) / n[:, None])[idx]
    pts = start[idx] + step * (np.arange(len(idx)) - np.repeat(n.cumsum() - n, n))[:, None]

    def pixels(points):
        x, y = op.transform(*points.T, errcheck=True)
        return (x - 8400000) / 20 - left, (8100000 - y) / 20 - top

    x, y = pixels(pts)
    a, b = pixels(pts + step)
    mark(x, y)
    for u, v, other, last, vertical in ((x, a, y, b, True), (y, b, x, a, False)):
        lines = np.floor(np.minimum(u, v)) + 1
        while np.any(active := lines < np.maximum(u, v)):
            t = (lines[active] - u[active]) / (v[active] - u[active])
            crossing = other[active] + (last[active] - other[active]) * t
            for offset in (-1, 0):
                index = lines[active] + offset
                if vertical:
                    mark(index, crossing)
                else:
                    mark(crossing, index)
            lines += 1
    return grid, row - top, col - left


class NativeSupport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks, cls.features, refs = mesh.load(GEO)
        bbox, window, keep, cls.masks = support.screens(RADAR, refs)
        cls.extents = [mesh.extent(f.bounds, bbox) for f in cls.features]
        cls.labels = support.assignment(cls.features, cls.extents, window, keep)
        cls.row, cls.col = raw_gfm.centres()
        r, c = window
        i, j = np.nonzero(keep.reshape(r[1] - r[0], c[1] - c[0]))
        np.testing.assert_array_equal(cls.row, i + r[0])
        np.testing.assert_array_equal(cls.col, j + c[0])

    def test_queensland_census_source(self):
        self.assertEqual((len(self.blocks), sum(b.persons for b in self.blocks)), (5085, 285701))
        self.assertEqual(sum(f.valid for f in self.features), 5085)
        source = (GEO / "abs_mb_counts_2021.xlsx").read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), mesh.geography.SOURCES[1][2])
        book = load_workbook(io.BytesIO(source), read_only=True, data_only=True)
        pending = {b.code: b for b in self.blocks}
        selected = set(pending)
        try:
            for tab in ("Table 3", "Table 3.1"):
                rows = book[tab].iter_rows(min_row=7, max_col=6, values_only=True)
                self.assertEqual(next(rows), mesh.geography.COUNT_HEADER)
                for code, kind, area, d, p, state in rows:
                    if code in selected:
                        b = pending.pop(code)
                        self.assertEqual((kind, d, p, state), (b.kind, b.dwellings, b.persons, 3))
                        self.assertAlmostEqual(area, float(b.area), places=4)
        finally:
            book.close()
        self.assertFalse(pending)

    def test_raw_support_and_whole_block_totals(self):
        masks = {mode: np.ones(self.row.size, dtype=bool) for mode in self.masks}
        for tag in ("base", "event"):
            entries = json.loads((RADAR / f"GFM-{tag}.json").read_bytes())["features"]
            observed = []
            for source in entries:
                arrays = [
                    raw_gfm.read_tiles(
                        RADAR / source["assets"][k]["href"].split("/")[-1], self.row, self.col
                    )
                    for k in (
                        "ensemble_flood_extent",
                        "exclusion_mask",
                        "advisory_flags",
                        "ensemble_likelihood",
                    )
                ]
                if (arrays[0] == 255).all():
                    self.assertTrue(all((a == 255).all() for a in arrays))
                else:
                    observed.append(arrays)
            ((coded, mask, flags, score),) = observed
            complete = (
                (coded != 255) & (mask == 0) & (flags != 255) & (score != 255) & (coded == (score >= 50))
            )
            masks["allow_advisory"] &= complete
            masks["primary"] &= complete & (flags == 0)
            masks["strong"] &= complete & (flags == 0) & ((score <= 25) | (score >= 75))
        for name, mask in masks.items():
            np.testing.assert_array_equal(mask, self.masks[name])
            for label, ids in self.labels.items():
                output = support.audit(
                    self.blocks, self.extents, ids, mask, detailed=label == name == "primary"
                )
                totals = Counter(ids[ids > 0].tolist())
                usable = Counter(ids[(ids > 0) & mask].tolist())
                supported = [b for i, b in enumerate(self.blocks, 1) if usable[i]]
                selected = [output["support"][k] for k in ("some_paired", "all_assigned_paired")]
                self.assertEqual(
                    sum(s["persons_in_blocks"] for s in selected), sum(b.persons for b in supported)
                )
                self.assertEqual(sum(s["blocks"] for s in selected), len(supported))
                self.assertEqual(sum(totals.values()), output["centres"]["assigned"])
                self.assertEqual(sum(usable.values()), output["paired_centres"]["assigned"])
                self.assertEqual(sum(output["paired_centres"].values()), int(mask.sum()))
                self.assertEqual(sum(output["centres"].values()), 1488041)
                if label == name == "primary":
                    for sa3, strata in output["by_sa3"].items():
                        members = [b for b in self.blocks if b.sa3 == sa3]
                        self.assertEqual(sum(x["blocks"] for x in strata.values()), len(members))
                        self.assertEqual(
                            sum(x["persons_in_blocks"] for x in strata.values()),
                            sum(b.persons for b in members),
                        )
                    self.assertEqual(
                        output["torres_strait_islands"]["outside"],
                        {"blocks": 19, "persons_in_blocks": 4132},
                    )
                    self.assertEqual(sum(x["blocks"] for x in output["water"].values()), 59)
                    self.assertEqual(sum(x["persons_in_blocks"] for x in output["water"].values()), 16)
                    self.assertEqual(sum(x["blocks"] for x in output["zero"].values()), 1558)
                    self.assertEqual(sum(x["blocks"] for x in output["water_and_zero"].values()), 56)

    def test_alternate_spatial_reader(self):
        ops = support.operations()
        az, _, dist = Geod(ellps="WGS84").inv(131.5, -19.5, 145.75, -16.91)
        control = (
            6988408.5356 + dist * np.sin(np.radians(az)),
            7654884.53733 + dist * np.cos(np.radians(az)),
        )
        np.testing.assert_allclose(ops[8450].transform(145.75, -16.91), control, rtol=0, atol=0.001)
        direct = {}
        for k, op in ops.items():
            actual = inverse_labels(self.features, self.row, self.col, k)
            direct[k] = actual
            grid, y, x = touched(self.features, op, self.row, self.col)
            for mode, labels in self.labels.items():
                stable = labels >= 0
                np.testing.assert_array_equal(actual[stable], labels[stable])
                margin = range(-1, 2) if mode == "extra_cell" else (0,)
                for u, v in itertools.product(margin, repeat=2):
                    self.assertFalse(grid[y[stable] + u, x[stable] + v].any(), (k, mode, u, v))

        # The two sets of datum disagreements must agree even inside the
        # guard. A 99 m projected chord once put a centre on the wrong side.
        disagrees = direct[8450] != direct[9690]
        np.testing.assert_array_equal(disagrees, self.labels["primary"] == -2)


class SyntheticGeometry(unittest.TestCase):
    def test_ambiguous_and_malformed(self):
        a = np.array([[2, 1, 1, 2, 2, 0, 0]], dtype="int32")
        b = np.array([[2, 2, 1, 2, 2, 0, 0]], dtype="int32")
        c = np.array([[2, 1, 1, 1, 1, 0, 0]], dtype="int32")
        edge = np.array([[False, False, False, True, False, False, False]])
        clear = np.zeros_like(edge)
        first = (a, c, edge, clear)
        second = (b, c, clear, clear)
        results = support.decisions(first, second)
        self.assertEqual(results["primary"].tolist(), [[-3, -2, 1, -1, 2, 0, 0]])
        self.assertEqual(results["extra_cell"].tolist(), [[-3, -2, -1, -1, -1, 0, 0]])
        with self.assertRaises(ValueError):
            support.decisions(first, (b[:, 1:], c, edge, clear))
        with self.assertRaises(ValueError):
            support.audit([], [], a.ravel(), clear.ravel())
        with self.assertRaises(ValueError):
            support.decisions(first, (b, np.zeros_like(c), clear, clear))

    def test_hole_island_exact_edge_and_invalid_envelopes(self):
        class Identity:
            @staticmethod
            def transform(x, y, errcheck):
                return x, y

        def box(a, b, c, d):
            return [(a, b), (a, d), (c, d), (c, b), (a, b)]

        rings = (
            box(0, 0, 0.01, 0.01),
            box(0.003, 0.003, 0.007, 0.007)[::-1],
            box(0.013, 0.004, 0.018, 0.009),
        )
        f = mesh.Feature((0, 0, 0.018, 0.01), rings, True, 2)
        g = mesh.Feature((0.001, 0.001, 0.002, 0.002), (), False, 0)
        result = support.burn(
            [f, g], ["internal", "invalid"], Identity(), (10, 20), Affine(0.001, 0, 0, 0, -0.001, 0.01)
        )
        values = support.decisions(result, result)["primary"]
        self.assertEqual(values[4, 4], 0)
        self.assertEqual(values[3, 15], 1)
        self.assertEqual(values[8, 1], -4)
        self.assertEqual(values[4, 2], -1)
        self.assertEqual(values[4, 3], -1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geography-root", type=Path, required=True)
    parser.add_argument("--radar-root", type=Path, required=True)
    args = parser.parse_args()
    GEO, RADAR = args.geography_root, args.radar_root
    unittest.main(argv=[sys.argv[0]], verbosity=2)
