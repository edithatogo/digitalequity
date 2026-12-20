# SPDX-License-Identifier: Apache-2.0
"""Offline audit of 2022 BITRE heavy-vehicle median speeds intersecting a Cairns box."""

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from qld_snapshots import inventory, snapshot
from source_readiness import strict_json

HERE = Path(__file__).resolve().parents[1] / "conductor/verification/track-13-20261219/bitre"
LOCK = "83b242a549ae539c3276856cac50fe0b7e159da937414b568b780fa9df30c574"
PERIODS = {
    "hour": tuple(f"{h:02d}" for h in range(24)),
    "month": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
}
TYPES = {"primary", "primary_link", "motorway", "motorway_link", "trunk", "trunk_link"}


def positive_id(value):
    return type(value) is int and value > 0


def collect(ids, pages):
    """Reconcile every page against a separately requested spatial ID manifest."""
    if (
        not ids
        or any(not positive_id(i) for i in ids)
        or len(set(ids)) != len(ids)
        or len(pages) != (len(ids) + 1999) // 2000
    ):
        raise ValueError("invalid BITRE object ID manifest or page count")
    records = []
    for i, page in enumerate(pages):
        if (
            page["objectIdFieldName"] != "objectid"
            or page["exceededTransferLimit"] is not (i + 1 < len(pages))
            or len(page["features"]) != min(2000, len(ids) - 2000 * i)
        ):
            raise ValueError("unexpected page at object ID offset")
        records.extend(f["attributes"] for f in page["features"])
    if [r["objectid"] for r in records] != sorted(ids):
        raise ValueError("missing, repeated or disordered BITRE rows")
    return records


def group(rows, dimension, fragments):
    seen, grouped = set(), defaultdict(dict)
    if not rows:
        raise ValueError("missing speed observations")
    for row in rows:
        oid, way, area = row["objectid"], row["osm_id"], row["lga_name_2022"]
        length, speed, period = row["segment_length"], row["med_speed"], row[dimension]
        if (
            not positive_id(oid)
            or not positive_id(way)
            or oid in seen
            or row["type"] not in TYPES
            or not isinstance(area, str)
            or not area.strip()
            or row["state_name_2021"] != "Queensland"
            or period not in PERIODS[dimension]
            or type(length) not in (int, float)
            or not math.isfinite(length)
            or length <= 0
            or speed is not None
            and (type(speed) not in (int, float) or not math.isfinite(speed) or speed < 0)
        ):
            raise ValueError("unexpected speed, identity, period or road support")
        seen.add(oid)
        scope = (row["name"], row["type"], length)
        if fragments[way].setdefault(area, scope) != scope or area in grouped[way, period]:
            raise ValueError("fragment identity drift or repeated observation")
        grouped[way, period][area] = speed
    return grouped


def support(grouped, dimension, fragments):
    """The reference universe is the union of published parents in both summaries."""
    periods = PERIODS[dimension]
    available = defaultdict(dict)
    partial = conflict = null = zeros = 0
    for (way, period), speeds in grouped.items():
        if speeds.keys() != fragments[way].keys():
            partial += 1
        elif None in speeds.values():
            null += 1
        elif len(set(speeds.values())) > 1:
            conflict += 1
        else:
            # The same parent speed can be repeated on either side of a boundary.
            value = next(iter(speeds.values()))
            available[way][period] = Decimal(str(value))
            zeros += value == 0
    n = sum(len(d) for d in available.values())
    complete = {w for w, d in available.items() if len(d) == len(periods)}
    positive = {w for w in complete if min(available[w].values()) > 0}
    spans = [max(available[w].values()) - min(available[w].values()) for w in positive]
    raw = sum(len(v) for v in grouped.values())
    if n + partial + null + conflict != len(grouped):
        raise ValueError("unreconciled support")
    return {
        "rows": raw,
        "periods": len(periods),
        "extra_fragment_rows": raw - len(grouped),
        "possible_parent_bins": len(fragments) * len(periods),
        "available_parent_bins": n,
        "absent_parent_bins": len(fragments) * len(periods) - len(grouped),
        "partial_parent_bins": partial,
        "conflicting_parent_bins": conflict,
        "null_parent_bins": null,
        "zero_parent_bins": zeros,
        "parents_complete": len(complete),
        "parents_complete_positive": len(positive),
        "median_within_parent_span_kmh": float(median(spans)) if spans else None,
    }, complete


def audit(hour_rows, month_rows):
    fragments = defaultdict(dict)
    groups = {k: group(rows, k, fragments) for k, rows in (("hour", hour_rows), ("month", month_rows))}
    hour, a = support(groups["hour"], "hour", fragments)
    month, b = support(groups["month"], "month", fragments)
    common = {w for w, _ in groups["hour"]} & {w for w, _ in groups["month"]}
    return {
        "parents": len(fragments),
        "fragments": sum(len(x) for x in fragments.values()),
        "parents_present_in_both": len(common),
        "parents_complete_in_both": len(a & b),
        "hour": hour,
        "month": month,
        "eligible_for_calibration": False,
        "independent_vehicles": None,
        "observed_trip_seconds": None,
        "holdout_assignment": None,
        "validation_residuals": None,
        "validated_score": None,
        "missing": [
            "directed journeys",
            "departure and arrival",
            "operating conditions",
            "independent instrument and trip identities",
            "pre-frozen holdout",
        ],
        "use": "Aggregate heavy-vehicle support only. Both views share the calendar year.",
    }


def replay(root):
    lock, entries = inventory(root, "bitre", LOCK, HERE)

    def read(name):
        return strict_json(JsonSnapshot(snapshot(root, entries[name])))

    service = read("service")
    if (
        service["type"] != "Feature Service"
        or service["access"] != "public"
        or "2022 calendar year" not in service["description"]
        or "small sample size" not in service["description"]
        or "Creative Commons Attribution 4.0" not in service["licenseInfo"]
    ):
        raise ValueError("unexpected BITRE period, limitations or terms")
    rows = {}
    for dim, index in (("hour", 0), ("month", 2)):
        layer, item = read(dim + "_layer"), read(dim + "_map")
        (display,) = read(dim + "_config")["operationalLayers"]
        labels = {f["fieldName"]: f["label"] for f in display["popupInfo"]["fieldInfos"]}
        if (
            display["url"] != f"{service['url']}/{index}"
            or layer["id"] != index
            or layer["serviceItemId"] != service["id"]
            or item["access"] != "public"
            or "2022 calendar year" not in item["description"]
            or layer["maxRecordCount"] != 2000
            or layer["geometryType"] != "esriGeometryPolyline"
            or layer["spatialReference"]["latestWkid"] != 3857
            or labels["segment_length"] != "Segment Length (km)"
            or labels["med_speed"] != "Speed (kmh)"
            or labels[dim] != dim.title()
        ):
            raise ValueError("unconfirmed layer identity, scope or units")
        manifest = read(dim + "_ids")
        if manifest["objectIdFieldName"] != "objectid":
            raise ValueError("unknown object ID field")
        ids = manifest["objectIds"]
        pages = [read(f"{dim}_{offset}") for offset in range(0, len(ids), 2000)]
        rows[dim] = collect(ids, pages)
        check = read(dim + "_counts")
        counts = {f["attributes"][dim]: f["attributes"]["record_count"] for f in check["features"]}
        if (
            len(counts) != len(check["features"])
            or check["exceededTransferLimit"] is not False
            or counts != Counter(row[dim] for row in rows[dim])
        ):
            raise ValueError("published counts and spatial pages disagree")
    return {
        "source_lock_sha256": LOCK,
        "period": lock["period"],
        "selection_bbox_wgs84": lock["selection_bbox_wgs84"],
        "selection": "Provider intersection in WGS84. Native layer EPSG:3857. No length clipping.",
        "speed_support": audit(rows["hour"], rows["month"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
