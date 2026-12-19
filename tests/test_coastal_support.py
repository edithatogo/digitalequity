# SPDX-License-Identifier: Apache-2.0
"""Fictional Esri ring, spatial support and complete-response controls."""

import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coastal_support as cs


def box(left, bottom, right, top):
    return [[left, bottom], [left, top], [right, top], [right, bottom], [left, bottom]]


def point(x, y):
    return cs.coord(x), cs.coord(y)


class CoastalTests(unittest.TestCase):
    def test_holes_disconnected_parts_and_horizontal_boundaries(self):
        outer, hole, separate = box(1, 1, 5, 6), box(2, 2, 4, 4), box(8, 1, 10, 3)
        probes = cs.index(
            [
                point(1, 1),
                point(3, 1),
                point(3, 3),
                point(3, 4),
                point(4, 3),
                point(4, 4),
                point(3, 5),
                point(9, 2),
                point(20, 4),
            ]
        )
        for rings in ([outer, hole[::-1], separate], [hole, separate[::-1], outer[::-1]]):
            inside, edge = cs.probe(rings, probes)
            self.assertEqual(inside, {point(3, 5), point(9, 2)})
            self.assertEqual(edge, {point(1, 1), point(3, 1), point(3, 4), point(4, 3), point(4, 4)})

    def test_tangent_and_oblique_edge(self):
        ring = [[0, 0], [3, 3], [0, 6], [0, 0]]
        samples = [point(1, 1), point(1, 3), point(3, 3), point(2, 6), point(0, 4)]
        inside, edge = cs.probe([ring], cs.index(samples))
        self.assertEqual(inside, {samples[1]})
        self.assertEqual(edge, {samples[0], samples[2], samples[4]})

    def test_invalid_rings_and_precision(self):
        for rings in (
            [],
            [[]],
            [box(0, 1, 2, 3)[:-1]],
            [box(0, 1, 0, 3)],
            [box(-181, 1, 2, 3)],
            [box(1, 0, 3, 91)],
            [box(True, 0, 3, 4)],
        ):
            with self.assertRaises(ValueError):
                cs.probe(rings, cs.index([point(1, 1)]))
        for value in (True, Decimal("NaN"), Decimal("0.0000000000000001")):
            with self.assertRaises(ValueError):
                cs.coord(value)

    def test_boundaries_override_overlap_and_outside_is_not_safe(self):
        points = [point(x, 2) for x in range(5)]
        result = cs.partition(points, set(points[:3]), set(points[1:4]), {points[2]})
        self.assertEqual(
            result, {"high_only": 1, "medium_only": 1, "both": 1, "boundary": 1, "neither": 1, "probes": 5}
        )
        with self.assertRaises(ValueError):
            cs.partition(points * 2, set(), set(), set())

    def test_ids_and_transfer_limits_are_checked(self):
        ids = {"objectIdFieldName": "objectid", "objectIds": [4, 2]}
        self.assertEqual(cs.object_ids(ids, 2), {2, 4})
        self.assertEqual(cs.object_ids({"objectIdFieldName": "objectid", "objectIds": None}, 0), set())
        for value, count in (([4, 4], 2), (None, 2), ([4], 2), ([True, 4], 2), ([], False)):
            with self.assertRaises(ValueError):
                cs.object_ids(ids | {"objectIds": value}, count)
        for change in (
            {"exceededTransferLimit": True},
            {"geometryType": "esriGeometryPoint"},
            {"spatialReference": {"wkid": 4326}},
            {"features": []},
        ):
            page = {
                "geometryType": "esriGeometryPolygon",
                "spatialReference": {"wkid": 4283},
                "features": [{"attributes": {"objectid": 3}, "geometry": {"rings": [box(0, 0, 1, 1)]}}],
            }
            with self.assertRaises(ValueError):
                cs.check_page(page | change, [3], False)

    def test_all_frozen_probe_centres_are_strictly_inside(self):
        bounds = [145.65, -17.05, 145.85, -16.8]
        large = cs.centres(bounds, 80, 100)
        small = cs.centres(bounds, 40, 50)
        self.assertEqual(len(large), 8000)
        self.assertEqual(len(small), 2000)
        self.assertFalse(set(large) & set(small))
        self.assertEqual(min(large), point(145.65125, -17.04875))


if __name__ == "__main__":
    unittest.main()
