# SPDX-License-Identifier: Apache-2.0
"""Fictional Esri ring, spatial support and complete-response controls."""

import itertools
import sys
import unittest
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coastal_support as cs


def box(left, bottom, right, top):
    return [[left, bottom], [left, top], [right, top], [right, bottom], [left, bottom]]


def hole(x, y, a, b):
    return [[x - a, y], [x, y - b], [x + a, y], [x, y + b], [x - a, y]]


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

    def test_reject_self_intersections_even_with_nonzero_area_or_no_nearby_probe(self):
        for ring in (
            [[0, 0], [5, 5], [0, 5], [4, 0], [0, 0]],  # nonzero signed area
            [[0, 0], [0, 5], [5, 5], [5, 0], [3, 0], [0, 2], [1, 0], [0, 0]],
            [[0, 0], [0, 4], [0, 2], [3, 2], [3, 0], [0, 0]],  # backtracking
            [[0, 0], [0, 4], [2, 2], [4, 4], [4, 0], [2, 2], [0, 0]],
            [[0, 0], [0, 4], [0, 4], [2, 4], [2, 0], [0, 0]],
        ):
            for candidate in (ring, ring[::-1]):
                with self.subTest(ring=candidate), self.assertRaises(ValueError):
                    cs.probe([candidate], cs.index([point(40, 40)]))

    def test_every_ordered_quadrilateral_on_three_by_three_lattice(self):
        # For these integer differences the line-intersection determinant has
        # magnitude at most 8. Enumerating those fractions also catches touches.
        points = list(itertools.product(range(3), repeat=2))
        factors = {Fraction(i, n) for n in range(1, 9) for i in range(n + 1)}
        traces = {
            (a, b): {(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])) for t in factors}
            for a, b in itertools.permutations(points, 2)
        }
        for a, b, c, d in itertools.permutations(points, 4):
            ring = [a, b, c, d, a]
            invalid = bool(traces[a, b] & traces[c, d] or traces[b, c] & traces[d, a])
            if invalid:
                with self.assertRaises(ValueError, msg=ring):
                    cs.probe([ring], cs.index([]))
            else:
                cs.probe([ring], cs.index([]))

    def test_reject_crossings_overlaps_and_coincident_rings(self):
        outer = box(0, 0, 10, 10)
        for rings in (
            [outer, box(1, -1, 3, 4)],
            [outer, box(10, 1, 12, 4)],
            [outer, outer[::-1]],
            [outer, hole(10, 5, 2, 2)],  # crosses only at two vertices
            [outer, box(0, 1, 3, 5)[::-1]],  # shared edge with a hole
            [outer, hole(4, 4, 3, 3), hole(6, 4, 3, 3)],
        ):
            with self.subTest(rings=rings), self.assertRaises(ValueError):
                cs.probe(rings, cs.index([]))

    def test_ring_roles_and_invalid_nesting(self):
        outer = box(0, 0, 10, 10)
        for rings in (
            [outer, box(1, 1, 3, 3)],
            [outer, hole(12, 3, 1, 1)],
            [outer, hole(5, 5, 4, 4), hole(5, 5, 1, 1)],
        ):
            with self.subTest(rings=rings), self.assertRaises(ValueError):
                cs.probe(rings, cs.index([]))
        with self.assertRaises(ValueError):
            cs.probe([outer[::-1]], cs.index([]), esri=True)
        island = box(4, 4, 6, 6)
        inside, edge = cs.probe(
            [island, hole(5, 5, 4, 4), outer], cs.index([point(1, 1), point(3, 5), point(5, 5)]), esri=True
        )
        self.assertEqual(inside, {point(1, 1), point(5, 5)})
        self.assertFalse(edge)

    def test_reject_disconnected_interior_from_single_hole_or_chain(self):
        outer = box(0, 0, 10, 10)
        for rings in (
            [outer, hole(5, 5, 5, 2)],
            [outer, hole(5, 3, 3, 3), hole(5, 8, 2, 2)],
        ):
            with self.subTest(rings=rings), self.assertRaises(ValueError):
                cs.probe(rings, cs.index([]))

    def test_point_touches_are_not_crossings_or_contact_cycles(self):
        outer = box(0, 0, 10, 10)
        lower = [[0, 5], [1, 2], [2, 4], [0, 5]]
        upper = [[0, 5], [2, 6], [1, 8], [0, 5]]
        nearby = box(10, 10, 12, 12)
        inside, edge = cs.probe(
            [nearby, upper, outer, lower],
            cs.index([point(0, 5), point(1, 5), point(10, 10), point(11, 11)]),
            esri=True,
        )
        self.assertEqual(edge, {point(0, 5), point(10, 10)})
        self.assertEqual(inside, {point(1, 5), point(11, 11)})

    def test_large_ordinates_retain_sub_float_adjacency(self):
        x = Decimal(145)
        gap = Decimal("1e-15")
        outer = box(140, -20, x, -10)
        valid = box(x + gap, -18, 149, -15)
        invalid = box(x - gap, -18, 149, -15)
        cs.probe([outer, valid], cs.index([]))
        with self.assertRaises(ValueError):
            cs.probe([outer, invalid], cs.index([]))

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
