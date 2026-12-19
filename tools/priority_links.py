# SPDX-License-Identifier: Apache-2.0
"""Screen Queensland's historical aggregate link means for temporal and spatial reuse."""

import argparse
import csv
import io
import json
import re
import sys
from calendar import monthrange
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qld_snapshots import JsonSnapshot, inventory, snapshot, strict_json

HERE = Path(__file__).resolve().parents[1] / "conductor/verification/track-13-20261219/priority-links"
LOCK = "60d652fa5a21bffd268a193c4ed83fabf3f26ab4dc5c8e4692e6fe9dfc860529"
PLAN = "899e1f4fd2bd18edcf6424a74490e10753e37709e84a45487f9af2bbd1a13388"
COLUMNS = [
    "link_details", "origin_desc", "origin_longitude", "origin_latitude",
    "dest_desc", "dest_longitude", "dest_latitude",
]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def rows(data):
    return csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)


def edge(value):
    if not re.fullmatch(r"[1-9][0-9]*->[1-9][0-9]*", value):
        raise ValueError("invalid link identifier")
    a, b = map(int, value.split("->"))
    if a == b:
        raise ValueError("circular link")
    return a, b


def dictionary(data):
    reader = rows(data)
    if next(reader, None) != COLUMNS:
        raise ValueError("link dictionary header changed")
    points = {}
    edges = set()
    for label, origin, x, y, destination, lon, lat in reader:
        a, b = edge(label)
        if (a, b) in edges or not origin.strip() or not destination.strip():
            raise ValueError("repeated or incomplete link")
        edges.add((a, b))
        for node, east, north in ((a, x, y), (b, lon, lat)):
            if any(not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", s) for s in (east, north)):
                raise ValueError("invalid position")
            p = Decimal(east), Decimal(north)
            if abs(p[0]) > 180 or abs(p[1]) > 90 or points.setdefault(node, p) != p:
                raise ValueError("invalid or inconsistent position")
    if not edges or len(set(points.values())) != len(points):
        raise ValueError("empty graph or co-located identifiers")
    return edges


def end_time(text):
    # The two publication formats do not give a UTC offset.
    if re.fullmatch(r"[0-9]{1,2}/[0-9]{2}/[0-9]{4} [0-9]{1,2}:[0-9]{2}", text):
        t = datetime.strptime(text, "%d/%m/%Y %H:%M")
    else:
        match = re.fullmatch(r"(\d\d)/([A-Z]{3})/(\d\d) (\d\d):(\d\d):00\.000000000 (AM|PM)", text)
        if not match or not 1 <= int(match[4]) <= 12:
            raise ValueError("unrecognised period end")
        day, name, year, hour, minute, meridian = match.groups()
        h = int(hour) % 12 + (12 if meridian == "PM" else 0)
        t = datetime(2000 + int(year), MONTHS.index(name) + 1, int(day), h, int(minute))
    if t.minute % 15:
        raise ValueError("off-grid period end")
    return t


@lru_cache(maxsize=131072)
def centiseconds(cell):
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{1,2})?", cell):
        raise ValueError("invalid aggregate seconds")
    unit, _, fraction = cell.partition(".")
    return int(unit) * 100 + int(fraction.ljust(2, "0"))


def month(data, label, edges, seen):
    reader = rows(data)
    header = next(reader, [])
    if not header or header[0] not in {"INTERVAL_END", "interval_end"}:
        raise ValueError("unknown time column")
    keys = [edge(c[1:-1]) for c in header[1:] if c[:1] == c[-1:] == "'"]
    if len(keys) != len(edges) or len(keys) + 1 != len(header) or set(keys) != edges:
        raise ValueError("link set mismatch")
    order = sorted(range(len(keys)), key=keys.__getitem__)
    start = datetime.strptime(label, "%Y-%m")
    days = monthrange(start.year, start.month)[1]
    stop = start + timedelta(days=days)
    counts = [0] * len(keys)
    used = set()
    padding = outside = 0
    for row in reader:
        if len(row) != len(header):
            raise ValueError("interval width changed")
        if not any(row):
            padding += 1
            continue
        t = end_time(row[0])
        if t in used:
            raise ValueError("repeated end within release")
        used.add(t)
        values = [centiseconds(s) for s in row[1:]]
        # Include out-of-month rows in the overlap check, never in that month's support.
        # Hold each ordered vector in memory to count disagreements without
        # choosing a version. Only aggregate counts leave this process.
        vector = ",".join(str(values[i]) for i in order).encode("ascii")
        seen.setdefault(t, []).append((label, vector))
        if start < t <= stop:
            for i, value in enumerate(values):
                counts[i] += value > 0
        else:
            outside += 1
    valid = len(used) - outside
    supported = {k for k, count in zip(keys, counts, strict=True) if count}
    return {
        "labelled_ends": len(used),
        "outside_ends": outside,
        "missing_ends": 96 * days - valid,
        "padding_rows": padding,
        "positive_cells": sum(counts),
        "zero_cells": valid * len(keys) - sum(counts),
        "positive_links": len(supported),
    }, supported


def reuse(seen):
    repeated = [group for group in seen.values() if len(group) > 1]
    same = sum(len({vector for _, vector in group}) == 1 for group in repeated)
    return {"repeated_ends": len(repeated), "matching_ends": same, "conflicting_ends": len(repeated) - same}


def calendar_support(labels, seen):
    """Keep disagreements and file/month defects separate from true grid gaps."""
    buckets = defaultdict(dict)
    for t, group in seen.items():
        label = (t - timedelta(minutes=15)).strftime("%Y-%m")
        buckets[label][t] = group
    result = {}
    for label in labels:
        start = datetime.strptime(label, "%Y-%m")
        count = len(buckets[label])
        result[label] = {
            "observed_ends": count,
            "unseen_ends": monthrange(start.year, start.month)[1] * 96 - count,
            "conflicting_ends": reuse(buckets[label])["conflicting_ends"],
        }
    return result


def balance(calendar, seen):
    """Reconcile distinct ends. Quarantine each disputed vector in full."""
    inside = sum(m["observed_ends"] for m in calendar.values())
    unseen = sum(m["unseen_ends"] for m in calendar.values())
    conflicts = sum(m["conflicting_ends"] for m in calendar.values())
    compared = changed = zero_changes = 0
    for t, group in seen.items():
        if len(group) < 2 or (t - timedelta(minutes=15)).strftime("%Y-%m") not in calendar:
            continue
        versions = {vector for _, vector in group}
        if len(versions) < 2:
            continue
        for values in zip(*(vector.split(b",") for vector in versions), strict=True):
            compared += 1
            if len(set(values)) > 1:
                changed += 1
                zero_changes += b"0" in values
    return {
        "expected_calendar_ends": inside + unseen,
        "inside_calendar_ends": inside,
        "outside_calendar_ends": len(seen) - inside,
        "unseen_calendar_ends": unseen,
        "conflicting_calendar_ends": conflicts,
        "uncontested_calendar_ends": inside - conflicts,
        "compared_cells_at_conflicts": compared,
        "differing_cells": changed,
        "zero_positive_disagreements": zero_changes,
        "conflict_pooling_permitted": False,
    }


def components(edges):
    graph = defaultdict(set)
    for a, b in edges:
        graph[a].add(b)
        graph[b].add(a)
    groups = {}
    number = 0
    for first in sorted(graph):
        if first in groups:
            continue
        stack = [first]
        while stack:
            point = stack.pop()
            if point not in groups:
                groups[point] = number
                stack.extend(graph[point] - groups.keys())
        number += 1
    return number, groups


def overlap(left, right):
    a = {p for link in left for p in link}
    b = {p for link in right for p in link}
    return {
        "edges": [len(left), len(right)],
        "nodes": [len(a), len(b)],
        "shared_nodes": len(a & b),
        "reversed_pairs": sum((v, u) in right for u, v in left),
    }


def compare(edges, first, last):
    count, groups = components(edges)

    def screen(left):
        right = edges - left
        return {"allocated": overlap(left, right), "positive": overlap(first & left, last & right)}

    blocked = screen({(a, b) for a, b in edges if groups[a] % 2 == 0})
    if blocked["allocated"]["shared_nodes"]:
        raise ValueError("invalid component assignment")
    return {
        "component_count": count,
        "components": blocked,
        "alternating": screen(set(sorted(edges)[::2])),
    }


def audit(root):
    plan = JsonSnapshot((HERE / "protocol.json").read_bytes())
    if plan.digest != PLAN:
        raise ValueError("split protocol changed")
    protocol = strict_json(plan)
    lock, sources = inventory(root, "priority", LOCK, HERE)
    data = strict_json(JsonSnapshot(snapshot(root, sources["catalogue"])))
    catalogue = data["result"]
    if (data.get("success") is not True or catalogue["name"] != lock["dataset"]
            or catalogue["license_id"] != "CC-BY-4.0"
            or catalogue["license_url"] != "https://creativecommons.org/licenses/by/4.0/"):
        raise ValueError("catalogue identity or rights mismatch")
    resources = catalogue["resources"]
    files = {key: value for key, value in sources.items() if key not in {"catalogue", "terms"}}
    if sorted(r["url"] for r in resources) != sorted(v["url"] for v in files.values()):
        raise ValueError("release set mismatch")
    edges = dictionary(snapshot(root, files["links"]))
    seen, reports, support = {}, {}, {}
    for label in sorted(files.keys() - {"fields", "links"}):
        reports[label], support[label] = month(snapshot(root, files[label]), label, edges, seen)
    calendar = calendar_support(reports, seen)
    pairs = defaultdict(dict)
    for t, group in seen.items():
        if len(group) > 1:
            pairs["/".join(label for label, _ in group)][t] = group
    return {
        "inventory_sha256": LOCK,
        "protocol_sha256": PLAN,
        "months": reports,
        "unique_ends_all_files": len(seen),
        "calendar_union": calendar,
        "calendar_balance": balance(calendar, seen),
        "overlap": reuse(seen),
        "by_file_overlap": {k: reuse(v) for k, v in pairs.items()},
        "split": compare(edges, support[protocol["first_month"]], support[protocol["last_month"]]),
        "assessment_status": "scenario_only",
        "fit_authorised": False,
        "reference_journeys": None,
        "heldout_accuracy": None,
        "baseline_comparison": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(args.source_root)
    except (OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
