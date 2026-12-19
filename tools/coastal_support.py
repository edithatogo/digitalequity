# SPDX-License-Identifier: Apache-2.0
"""Queensland projected storm-tide polygons, restricted to native probe support."""

import argparse
import hashlib
import itertools
import json
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import strict_json

LOCK = "d47bb8b53e5f9467d67f5392d6d61b90fcd4e5f85e56deb6121bf7463573760f"
SCALE = 10**15


def coord(raw):
    """Use integer arithmetic at the full decimal precision returned by this service."""
    if type(raw) not in (int, float, Decimal):
        raise ValueError("expected numeric ordinates")
    value = Decimal(str(raw))
    if not value.is_finite() or value.as_tuple().exponent < -15 or abs(value) > 180:
        raise ValueError("unexpected source precision or longitude")
    return int(value * SCALE)


def centres(bounds, columns, rows):
    west, south, east, north = map(coord, bounds)
    if (
        (east - west) % (2 * columns)
        or (north - south) % (2 * rows)
        or not west < east
        or not south < north
    ):
        raise ValueError("unsupported probe grid")
    dx, dy = (east - west) // (2 * columns), (north - south) // (2 * rows)
    return [
        (west + (2 * i + 1) * dx, south + (2 * j + 1) * dy) for j in range(rows) for i in range(columns)
    ]


def index(points):
    by_y = defaultdict(set)
    for x, y in points:
        by_y[y].add(x)
    return sorted(by_y), by_y


def turn(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def contact(a, b, c, d):
    """Intersect lexicographically ordered segments. Only isolated touches can be valid."""
    if b < c or d < a:
        return None
    if b == c or d == a:
        return max(a, c)
    first, second = turn(a, b, c), turn(a, b, d)
    if first == second == 0:
        raise ValueError("overlapping polygon edges")
    if first * second > 0:
        return None
    third, fourth = turn(c, d, a), turn(c, d, b)
    if third * fourth > 0:
        return None
    for side, p in ((first, c), (second, d), (third, a), (fourth, b)):
        if side == 0:
            return p
    raise ValueError("crossing polygon edges")


def contacts(parts):
    """Sweep edge envelopes, retaining incident rays at inter-ring point contacts."""
    edges = []
    for i, ring in enumerate(parts):
        for u, v in itertools.pairwise(ring):
            a, b = sorted((u, v))
            edges.append((a, b, min(a[1], b[1]), max(a[1], b[1]), i))
    active = []
    nodes = defaultdict(lambda: defaultdict(set))
    for edge in sorted(edges):
        a, b, lo, hi, i = edge
        active = [prev for prev in active if prev[1][0] >= a[0]]
        for c, d, lower, upper, j in active:
            if hi < lower or upper < lo:
                continue
            p = contact(a, b, c, d)
            if p is None:
                continue
            if i == j:
                # Vertices are unique, so only adjacent edges can share an endpoint.
                if p not in (a, b) or p not in (c, d):
                    raise ValueError("self-intersection at a non-adjacent edge")
                continue
            nodes[p][i].update(q for q in (a, b) if q != p)
            nodes[p][j].update(q for q in (c, d) if q != p)
        active.append(edge)
    return nodes


def in_sector(p, a, b, q):
    """Is ray pq strictly between pa and pb counterclockwise? Shared rays already failed."""
    left, right = turn(p, a, q) > 0, turn(p, q, b) > 0
    return left and right if turn(p, a, b) > 0 else left or right


def contained(inner, outer):
    # Evaluate just inside the first edge of the inner ring. The rational
    # offset is nonzero and less than one integer coordinate unit, so it
    # avoids every possible vertex contact even when all vertices touch.
    (x, y), (u, v) = inner[:2]
    scale = max(abs(u - x), abs(v - y)) + 1
    px, py = x * scale + u - x, y * scale + v - y
    inside = False
    for (a, b), (c, d) in itertools.pairwise(outer):
        if (b * scale > py) != (d * scale > py):
            cross = (px - a * scale) * (d - b) - (c - a) * (py - b * scale)
            if (cross < 0) == (d > b):
                inside = not inside
    return inside


def check_contacts(nodes, owners):
    """A contact cycle within one shell and its holes disconnects its interior."""
    components = list(range(len(owners)))

    def root(i):
        while i != components[i]:
            components[i] = components[components[i]]
            i = components[i]
        return i

    for p, rays in nodes.items():
        for (a, b), (c, d) in itertools.combinations(rays.values(), 2):
            if in_sector(p, a, b, c) != in_sector(p, a, b, d):
                raise ValueError("rings cross at a shared vertex")
        # Multiple rings at one point form one node, not a cycle. Distinct
        # parts of a multipolygon may touch without joining their interiors.
        first = {}
        for i in rays:
            owner = owners[i]
            if owner not in first:
                first[owner] = i
                continue
            x, y = root(first[owner]), root(i)
            if x == y:
                raise ValueError("ring contacts disconnect polygon interior")
            components[y] = x


def validate_rings(rings, *, esri):
    """Check complete feature topology independently of the chosen sample locations."""
    if not rings:
        raise ValueError("empty polygon")
    parts, areas, bounds = [], [], []
    for ring in rings:
        if len(ring) < 4 or ring[-1] != ring[0]:
            raise ValueError("open or incomplete ring")
        vertices = [(coord(x), coord(y)) for x, y in ring]
        if any(abs(y) > 90 * SCALE for _, y in vertices):
            raise ValueError("invalid latitude")
        if len(set(vertices)) != len(vertices) - 1:
            raise ValueError("repeated or pinched polygon vertex")
        signed = sum(a * d - b * c for (a, b), (c, d) in itertools.pairwise(vertices))
        if not signed:
            raise ValueError("degenerate polygon ring")
        x, y = zip(*vertices)
        bounds.append((min(x), min(y), max(x), max(y)))
        areas.append(signed)
        parts.append(vertices)
    nodes = contacts(parts)
    # ArcGIS responses use clockwise shells. The generic probe helper also
    # supports a consistent reversal of the complete winding convention.
    clockwise = esri or max(areas, key=abs) < 0
    shell = [(a < 0) == clockwise for a in areas]
    owners = []
    for i, (w, s, e, n) in enumerate(bounds):
        larger = [
            j
            for j, (left, bottom, right, top) in enumerate(bounds)
            if left <= w and bottom <= s and e <= right and n <= top and abs(areas[j]) > abs(areas[i])
        ]
        parent = next(
            (j for j in sorted(larger, key=lambda k: abs(areas[k])) if contained(parts[i], parts[j])), None
        )
        if shell[i] != (parent is None or not shell[parent]):
            raise ValueError("orphan hole or invalid ring nesting")
        owners.append(i if shell[i] else parent)
    check_contacts(nodes, owners)
    return parts, sum(shell), len(nodes)


def probe(rings, grid, *, esri=False):
    parts, _, _ = validate_rings(rings, esri=esri)
    return _sample_validated(parts, grid)


def _sample_validated(parts, grid):
    """Even-odd interior across validated parts and holes with explicit edge hits."""
    ys, xs = grid
    inside, boundary = set(), set()
    for vertices in parts:
        for (a, b), (c, d) in itertools.pairwise(vertices):
            for y in ys[bisect_left(ys, min(b, d)) : bisect_right(ys, max(b, d))]:
                for x in xs[y]:
                    cross = (x - a) * (d - b) - (c - a) * (y - b)
                    if cross == 0 and min(a, c) <= x <= max(a, c):
                        boundary.add((x, y))
                    elif (b > y) != (d > y) and (cross < 0) == (d > b):
                        # A rightward ray crosses this edge. Use half-open y
                        # intervals so a shared vertex is never counted twice.
                        inside.symmetric_difference_update(((x, y),))
    return inside - boundary, boundary


def partition(points, high, medium, boundary):
    universe = set(points)
    if not universe or len(universe) != len(points):
        raise ValueError("empty or repeated probes")
    active = universe - boundary
    return {
        "probes": len(universe),
        "high_only": len((active & high) - medium),
        "medium_only": len((active & medium) - high),
        "both": len(active & high & medium),
        "boundary": len(universe & boundary),
        "neither": len(active - high - medium),
    }


def object_ids(response, count=None):
    ids = response["objectIds"]
    if ids is None:
        ids = []
    if (
        response["objectIdFieldName"] != "objectid"
        or response.get("exceededTransferLimit", False) is not False
        or not isinstance(ids, list)
        or any(type(k) is not int or k < 1 for k in ids)
        or len(ids) != len(set(ids))
        or count is not None
        and (type(count) is not int or len(ids) != count)
    ):
        raise ValueError("unreconciled polygon identifiers")
    return set(ids)


def check_page(page, expected, more):
    if (
        page["geometryType"] != "esriGeometryPolygon"
        or page["spatialReference"]["wkid"] != 4283
        or page.get("exceededTransferLimit", False) is not more
        or [f["attributes"]["objectid"] for f in page["features"]] != expected
    ):
        raise ValueError("wrong polygon type, datum, transfer status or identities")


def replay(root):
    lock, entries = inventory(root, "coast", LOCK)
    fixed = JsonSnapshot((HERE / "coast-protocol.json").read_bytes())
    if fixed.digest != lock["protocol_sha256"]:
        raise ValueError("unreviewed projected hazard protocol")
    plan = strict_json(fixed)

    def read(name):
        return strict_json(JsonSnapshot(snapshot(root, entries[name])))

    if (
        read("service")["serviceItemId"] != "52c7802d2f8e42dab4234d506a6288c8"
        or "https://creativecommons.org/licenses/by/4.0/" not in read("service_terms")["licenseInfo"]
        or read("catalogue")["result"]["license_id"] != "CC-BY-4.0"
    ):
        raise ValueError("unconfirmed service identity or terms")
    samples = {str(n): centres(plan["selection_bbox_gda94"], n, n * 5 // 4) for n in (80, 40)}
    checks = [(coord(x), coord(y)) for x, y in plan["probes"]]
    grid = index(samples["80"] + samples["40"] + checks)
    hits, boundaries, layers = {}, set(), {}
    for k, name in (
        (13, "Coastal hazard data not available"),
        (11, "High hazard area"),
        (12, "Medium hazard area"),
    ):
        layer = read(f"layer_{k}")
        if (
            layer["id"] != k
            or layer["name"] != name
            or layer["geometryType"] != "esriGeometryPolygon"
            or layer["sourceSpatialReference"]["wkid"] != 4283
            or layer["spatialReference"]["latestWkid"] != 3857
        ):
            raise ValueError("unexpected spatial support")
        count = read(f"count_{k}")["count"]
        ids = object_ids(read(f"ids_{k}"), count)
        if k == 13:
            if ids or type(count) is not int or count != 0:
                raise ValueError("unavailable coverage intersects selection or is unknown")
            continue
        if not ids or layer["parentLayer"]["id"] != 10 or "2100" not in layer["description"]:
            raise ValueError("missing scenario coverage or horizon")
        alternate = object_ids(read(f"wgs84_{k}"))
        selected = sorted(ids)
        hits[k] = set()
        observed = {p: set() for p in checks}
        rings = vertices = shells = touches = 0
        for offset in range(0, count, 500):
            raw = snapshot(root, entries[f"page_{k}_{offset}"])
            strict_json(JsonSnapshot(raw))  # Reject duplicate keys and non-finite JSON literals.
            page = json.loads(raw, parse_float=Decimal)
            check_page(page, selected[offset : offset + 500], offset + 500 < count)
            for feature in page["features"]:
                parts = feature["geometry"]["rings"]
                rings += len(parts)
                vertices += sum(len(ring) for ring in parts)
                try:
                    validated, exterior, nodes = validate_rings(parts, esri=True)
                except ValueError as exc:
                    raise ValueError(
                        f"layer {k} object {feature['attributes']['objectid']} failed topology: {exc}"
                    ) from exc
                shells += exterior
                touches += nodes
                inside, edge = _sample_validated(validated, grid)
                hits[k].update(inside)
                boundaries.update(edge)
                for p in checks:
                    if p in inside or p in edge:
                        observed[p].add(feature["attributes"]["objectid"])
        disagreements = []
        for i, p in enumerate(checks):
            expected = object_ids(read(f"probe_{k}_{i}"))
            if observed[p] != expected:
                disagreements.append(
                    {"index": i, "local": sorted(observed[p]), "service": sorted(expected)}
                )
        layers[str(k)] = {
            "features": count,
            "rings": rings,
            "vertices": vertices,
            "shells": shells,
            "holes": rings - shells,
            "point_contacts": touches,
            "alternate_wgs84_features": len(alternate),
            "gda94_only": sorted(ids - alternate),
            "wgs84_only": sorted(alternate - ids),
            "point_checks": len(checks),
            "disagreements": disagreements,
        }
    summaries = {}
    for key, points in samples.items():
        counts = partition(points, hits[11], hits[12], boundaries)
        codes = bytes(4 if p in boundaries else int(p in hits[11]) + 2 * int(p in hits[12]) for p in points)
        counts["south_to_north_sha256"] = hashlib.sha256(codes).hexdigest()
        summaries[key] = counts
    return {
        "source_lock_sha256": LOCK,
        "protocol_sha256": fixed.digest,
        "layers": layers,
        "support": summaries,
        "unavailable_mask_intersections": 0,
        "source_crs": "EPSG:4283",
        "horizon": 2100,
        "event_inundation": None,
        "land_area": None,
        "population_exposed": None,
        "outage": None,
        "feature_annual_exceedance_probability": None,
        "exact_one_metre_class": None,
        "status": "review_disagreements"
        if any(x["disagreements"] for x in layers.values())
        else "native_probe_support_only",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))
