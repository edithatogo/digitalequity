# SPDX-License-Identifier: Apache-2.0
"""Queensland projected storm-tide polygons, restricted to native probe support."""

import argparse
import hashlib
import json
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import itertools

from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import strict_json

LOCK = "b19d3a8ca8ff3c3386ee4a26724318b8a38a4ca82474d3b783387401f964a1f6"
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


def probe(rings, grid):
    """Even-odd interior across parts and holes with explicit edge hits."""
    if not rings:
        raise ValueError("empty polygon")
    ys, xs = grid
    inside, boundary = set(), set()
    for ring in rings:
        if len(ring) < 4 or ring[-1] != ring[0]:
            raise ValueError("open or incomplete ring")
        vertices = [(coord(x), coord(y)) for x, y in ring]
        if any(abs(y) > 90 * SCALE for _, y in vertices):
            raise ValueError("invalid latitude")
        signed = 0
        for (a, b), (c, d) in itertools.pairwise(vertices):
            signed += a * d - b * c
            for y in ys[bisect_left(ys, min(b, d)) : bisect_right(ys, max(b, d))]:
                for x in xs[y]:
                    cross = (x - a) * (d - b) - (c - a) * (y - b)
                    if cross == 0 and min(a, c) <= x <= max(a, c):
                        boundary.add((x, y))
                    elif (b > y) != (d > y) and (cross < 0) == (d > b):
                        # A rightward ray crosses this edge. Use half-open y
                        # intervals so a shared vertex is never counted twice.
                        inside.symmetric_difference_update(((x, y),))
        if not signed:
            raise ValueError("degenerate polygon ring")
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
        rings = vertices = 0
        for offset in range(0, count, 500):
            raw = snapshot(root, entries[f"page_{k}_{offset}"])
            strict_json(JsonSnapshot(raw))  # Reject duplicate keys and non-finite JSON literals.
            page = json.loads(raw, parse_float=Decimal)
            check_page(page, selected[offset : offset + 500], offset + 500 < count)
            for feature in page["features"]:
                parts = feature["geometry"]["rings"]
                rings += len(parts)
                vertices += sum(len(ring) for ring in parts)
                inside, edge = probe(parts, grid)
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
