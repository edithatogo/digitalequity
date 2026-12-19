# SPDX-License-Identifier: Apache-2.0
"""Check two historical planning parcels against a complete public MBSP selection.

Only test positional consistency. Edit dates belong to Queensland's cadastre.
The points are from the reviewed inventory and do not locate a 2019 signal.
"""

import argparse
from datetime import datetime, timezone
from decimal import Decimal
from itertools import pairwise, product
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import carrier_site_editions as carrier
from coastal_support import validate_rings
from dea_water import JsonSnapshot
from intervention_history import checked_read, verify_inventory
from qld_snapshots import inventory, snapshot
from source_readiness import strict_json

BASE = Path(__file__).resolve().parents[1] / "conductor/verification/track-08-20261219/parcels"
LOCK = "4d621a939c22ec9de22f504a9f09541e0a0b18883de581a009a4a77083482fde"
# One alternative shares the lot number, the other shares the plan number.
# The alternatives are falsification cases, never completion or service controls.
NUMBERS = {"MBSP2-QLD-037": "4876007", "MBSPPL-QLD-37": "4873021"}
CASES = {
    "Injinoo": ("MBSP2-QLD-037", 28354, ("par", "114", "SP273363"), ("np", "114", "SP273365"),
                [("2018-03-27", "2018-03-27"), ("2019-06-01", "2019-06-30"),
                 ("2020-01-21", "2020-01-21"), ("2020-06-01", "2020-06-30")]),
    "Wonga Beach": ("MBSPPL-QLD-37", 28355, ("wp", "1", "RP706308"), ("w2", "2", "RP706308"),
                    [("2018-07-01", "2018-07-31"), ("2019-06-01", "2019-06-30"),
                     ("2019-10-01", "2019-10-31")]),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def versions(data, ids, count, lot, plan):
    """Validate each complete query, including superseded drawings."""
    rows = data["features"]
    keys = [f["attributes"]["objectid"] for f in rows]
    require(
        data["geometryType"] == "esriGeometryPolygon"
        and data["spatialReference"] == {"wkid": 4283, "latestWkid": 4283}
        and data["objectIdFieldName"] == ids["objectIdFieldName"] == "objectid"
        and all(doc.get("exceededTransferLimit", False) is False for doc in (data, ids, count))
        and type(count["count"]) is int and 0 < count["count"] == len(keys) == len(set(keys))
        and all(type(k) is int for k in keys + ids["objectIds"])
        and keys == sorted(ids["objectIds"]), "incomplete parcel history",
    )
    for row in rows:
        fields = row["attributes"]
        start, end = fields["date_st"], fields["date_end"]
        require(
            (fields["lot"], fields["plan"], fields["lotplan"]) == (lot, plan, lot + plan)
            and fields["cover_typ"] == "Base" and fields["parcel_typ"] == "Lot Type Parcel"
            and all(t is None or type(t) is int for t in (start, end))
            and (start is None or end is None or start < end)
            and type(fields["is_current"]) is int and fields["is_current"] == int(end is None),
            "unmatched parcel or dates",
        )
        rings = row["geometry"]["rings"]
        require(len(rings) == 1, "expected one base ring")
        validate_rings(rings, esri=True)

    def order(row):
        start = row["attributes"]["date_st"]
        return -math.inf if start is None else start

    ordered = sorted(rows, key=order)
    for left, right in pairwise(ordered):
        end = left["attributes"]["date_end"]
        require(end is not None and end == order(right), "gap or overlap in edits")
    require(ordered[-1]["attributes"]["date_end"] is None, "missing current record")
    return ordered


def at(series, first, last):
    """Select only when one edit spans the entire closed observation window."""
    require(first <= last, "reversed observation window")
    hits = []
    for row in series:
        info = row["attributes"]
        start, end = info["date_st"], info["date_end"]
        if (start is None or start <= first) and (end is None or end > last):
            hits.append(row)
    require(len(hits) == 1, "unresolved observation window")
    return hits[0]


def margin(point, ring):
    """Signed distance to the nearest projected edge, positive inside."""
    x, y = point
    require(math.isfinite(x) and math.isfinite(y), "invalid projected point")
    inside = False
    distance = math.inf
    for (a, b), (c, d) in pairwise(ring):
        dx, dy = c - a, d - b
        square = dx * dx + dy * dy
        require(math.isfinite(square) and square > 0, "invalid projected edge")
        t = max(0, min(1, ((x - a) * dx + (y - b) * dy) / square))
        distance = min(distance, math.hypot(x - a - t * dx, y - b - t * dy))
        if (b > y) != (d > y) and x < a + (y - b) * dx / dy:
            inside = not inside
    require(math.isfinite(distance) and distance > 1e-7, "unresolved edge")
    return distance if inside else -distance


def compare(sites, candidate, ring, transform):
    """Retain all funded points. The five-decimal rounding box is hypothetical."""
    require(candidate in sites, "missing programme identity")
    margins = {key: margin(transform(*p), ring) for key, p in sites.items()}
    x, y = sites[candidate]
    corners = [margin(transform(x + a, y + b), ring)
               for a, b in product((-0.000005, 0.000005), repeat=2)]
    return {
        "all_central_points_inside": sum(value > 0 for value in margins.values()),
        "candidate_inside": margins[candidate] > 0,
        "signed_grid_metres": round(margins[candidate], 3),
        "four_corners_inside": sum(value > 0 for value in corners),
        "corner_range_grid_metres": [round(min(corners), 3), round(max(corners), 3)],
    }


def matches(steps, code):
    return any(step.get("id") == {"authority": "INVERSE(EPSG)", "code": code} for step in steps)


def transformations(zone):
    from pyproj import Transformer, network
    from pyproj.transformer import TransformerGroup
    require(not network.is_network_enabled(), "offline PROJ required")
    area = Transformer.from_crs(4283, zone, always_xy=True, allow_ballpark=False)
    available = TransformerGroup(4326, zone, always_xy=True, allow_ballpark=False)
    selected = {}
    for code in (1150, 9688):
        options = [t for t in available.transformers
                   if matches([op.to_json_dict() for op in t.operations], code)]
        require(len(options) == 1 and options[0].accuracy == 3, "unqualified datum operation")
        selected[code] = options[0]
    return area, selected


def epoch(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) * 1000


def state_points(root, programme):
    directory = root / programme["directory"]
    require(not directory.is_symlink(), "unexpected inventory link")
    prior = verify_inventory(directory, programme["sha256"])
    require(prior["scope"] == "fnq" and prior["selection"] == "State='QLD'"
            and prior["source_licence"] == programme["license"] == "CC-BY-4.0"
            and prior["record_count"] == 31 and prior["source_record_count"] == 258, "unreviewed state selection")
    raw = checked_read(directory / "features_before.json", programme["features_sha256"])
    source = strict_json(JsonSnapshot(raw))
    require(source["spatialReference"]["wkid"] == 4326, "expected WGS 84")
    points = {}
    for row in source["features"]:
        info = row["attributes"]
        points[info["MBSP_ID"]] = info["Longitude"], info["Latitude"]
    require(len(points) == prior["source_record_count"], "incomplete state frame")
    for name, (key, *_) in CASES.items():
        named = [r["attributes"] for r in source["features"] if r["attributes"]["MBSP_ID"] == key]
        require(len(named) == 1 and named[0]["Grantee"] == "Telstra"
                and named[0]["Location"] == name, "changed programme identity")
    return points


def assess(records, candidate, sites, zone, windows):
    area, methods = transformations(zone)
    editions = {}
    for first, last in windows:
        row = at(records, epoch(first), epoch(last) + 86400000 - 1)
        identity = str(row["attributes"]["objectid"])
        if identity not in editions:
            ring = [area.transform(*p, errcheck=True) for p in row["geometry"]["rings"][0]]
            editions[identity] = {
                "dates": [],
                "accuracy_label": row["attributes"]["acc_code"],
                "inverse_operations": {
                    str(code): compare(sites, candidate, ring, method.transform)
                    for code, method in methods.items()
                },
            }
        editions[identity]["dates"].append([first, last])
    return {"edits_checked": len(records), "grid_epsg": zone, "selected_edits": editions}


def site_number(group, editions, project_id, number):
    """Challenge a proposed identifier. Never infer service or fill absent years."""
    project, = [p for p in group if p.key == project_id]
    require(carrier.compatible(editions, project, number), "duplicate or contradictory carrier identifier")
    years, links = [], {4: [], 5: []}
    for edition in editions:
        if edition.carrier != project.carrier:
            continue
        site = edition.ids.get(number)
        if not site or not site.deployed or site.funding_round != project.funding_round:
            continue
        years.append(edition.year)
        for places, matched in links.items():
            if carrier.rounded(project.position, places) != carrier.rounded(site.position, places):
                continue
            if any(p == project and s == site and single
                   for p, s, single in edition.matches(group, places)):
                matched.append(edition.year)
    return {
        "inventory_years": years, "four_decimal_places": links[4], "five_decimal_places": links[5],
        "first_service": None, "observation_attributed": False,
    }


def carrier_inputs(root, programme):
    with carrier.files._directory(carrier.BASE) as fd:
        sources = carrier.files._parse_document(carrier.read(fd, "sources.json", carrier.LOCK))["sources"]
    require(sources["selection.json"]["sha256"] == programme["features_sha256"], "different state selection")
    with carrier.files._directory(root) as fd:
        data = {n: carrier.read(fd, n, entry["sha256"]) for n, entry in sources.items()}
    require(all(len(data[n]) == entry["bytes"] for n, entry in sources.items()), "source size changed")
    selected = json.loads(data["selected.json"])
    require(selected == sorted(set(selected)) and set(NUMBERS) <= set(selected), "changed regional cohort")
    group = carrier.projects(json.loads(data["selection.json"], parse_float=Decimal), set(selected))
    return group, carrier.release(sources, data)


def replay(root, carrier_root):
    lock, entries = inventory(root, "source", LOCK, folder=BASE)

    def read(key):
        return strict_json(JsonSnapshot(snapshot(root, entries[key])))

    layer = read("lots-layer")
    require(layer["sourceSpatialReference"]["wkid"] == 4283
            and layer["timeInfo"]["startTimeField"] == "date_st"
            and layer["timeInfo"]["endTimeField"] == "date_end"
            and "creativecommons.org/licenses/by/4.0/" in read("lots-desc")["licenseInfo"],
            "unreviewed layer, dates or terms")
    sites = state_points(root, lock["programme"])
    group, editions = carrier_inputs(carrier_root, lock["programme"])
    results = {}
    for name, (key, zone, proposed, other, windows) in CASES.items():
        results[name] = {"candidate_number": site_number(group, editions, key, NUMBERS[key])}
        for role, (prefix, lot, plan) in (("proposed", proposed), ("alternative", other)):
            history = versions(read(prefix + "cells"), read(prefix + "ids"), read(prefix + "count"), lot, plan)
            results[name][role] = assess(history, key, sites, zone, windows)
    return {
        "scope": "Retrospective positional sensitivity only. Archive time is the edit time.",
        "state_inventory": len(sites),
        "operation_accuracy_metres": 3,
        "sites": results,
        "transmitter_identified": False, "new_service_intervals": 0, "controls_added": 0,
        "service_area": None, "causal_assignment": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--carrier-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = replay(args.source_root, args.carrier_root)
        print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))
    except (ValueError, OSError, KeyError, ImportError, TypeError, RuntimeError) as exc:
        parser.error(str(exc))
