# SPDX-License-Identifier: Apache-2.0
"""Compare directed traversal with fixed relational joins on the inert Silver fixture."""

from collections import Counter, defaultdict, deque
from datetime import UTC, datetime
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from source_readiness import sha256 as file_sha256, strict_json
from temporal_graph import RELATIONS, ROOT, duck_rows, no_symlink_components, require

RECEIPT = ROOT / "conductor/verification/track-26-20261226/pr1-projection-decision.json"
RECEIPT_SHA256 = "fd0d79e9acc8d8d7e950a86764be4a95405a15a40af22f43084d371584151bc1"
CELLS_SHA256 = "07d3a1d090f7f7a62eca558f739f072166472279d7a2df47c5779d2d26b2dd75"

TIMES = {"start": datetime(2023, 12, 12, 14, tzinfo=UTC),
         "change": datetime(2023, 12, 15, 14, tzinfo=UTC)}
SCENARIOS = {"reference": None, "north_off": "power:north"}
AREAS = ("area:a", "area:b", "area:c", "area:d")
MODES = ("road", "digital")
CLINICS = ("clinic:local", "clinic:regional")
SYMBOL = {"available": "+", "unknown": "?", "suppressed": "s", "blocked": "x", "no_path": "-"}
FIELDS = ("phase", "scenario", "area", "mode", "clinic")


def key(row):
    return tuple(row[field] for field in FIELDS)


def _walk_one(adjacency, requires, area, cut):
    """The locked fixture is acyclic with at most one path per mode and destination."""
    pending = deque([(area, [], [])])
    results = {}
    while pending:
        place, route, ties = pending.popleft()
        if place in CLINICS:
            mode = "road" if route[0]["relation"] == "road_leg" else "digital"
            require((mode, place) not in results, "multiple paths outside this fixture")
            path = route + ties
            statuses = {link["status"] for link in path}
            if "unavailable" in statuses or any(tie["target"] == cut for tie in ties):
                status = "blocked"
            elif "suppressed" in statuses:
                status = "suppressed"
            elif "unknown" in statuses:
                status = "unknown"
            else:
                require(statuses == {"available"}, "unexpected path status")
                status = "available"
            results[mode, place] = (status, ">".join(row["id"] for row in path))
            continue
        if place in requires:
            ties = [*ties, requires[place]]
        for edge in adjacency[place]:
            pending.append((edge["target"], [*route, edge], ties))
    return results


def walk(nodes, edges):
    """Evaluate the 64 fixed cells, retaining the dependency IDs for each route."""
    rows = []
    for phase, when in TIMES.items():
        live = {n["id"]: n["type"] for n in nodes
                if n["valid_from"] <= when < n["valid_to"] and n["status"] == "available"}
        require(len(live) == len(nodes) == 15, "missing or inactive endpoint")
        requires = {}
        adjacency = defaultdict(list)
        for edge in edges:
            if not edge["valid_from"] <= when < edge["valid_to"]:
                continue
            src, dst = edge["source"], edge["target"]
            require(src in live and dst in live, "missing endpoint")
            require((live[src], live[dst]) in RELATIONS.get(edge["relation"], ()),
                    "unrecognised directed relation")
            if edge["relation"] == "requires_power":
                require(src not in requires and live[dst] == "power", "ambiguous power supply")
                requires[src] = edge
            else:
                adjacency[src].append(edge)
        require(set(requires) == {k for k in live if live[k] in {"tower", "exchange"}},
                "each telecommunications node needs one power supply")
        for scenario, cut in SCENARIOS.items():
            for area in AREAS:
                paths = _walk_one(adjacency, requires, area, cut)
                for mode, clinic in product(MODES, CLINICS):
                    status, path = paths.get((mode, clinic), ("no_path", ""))
                    rows.append(dict(phase=phase, scenario=scenario, area=area, mode=mode,
                                     clinic=clinic, status=status, path=path))
    return rows


def patterns(rows):
    index = {key(r): SYMBOL[r["status"]] for r in rows}
    return {(t, c): tuple("".join(index[t, c, area, mode, clinic]
                                 for mode, clinic in product(MODES, CLINICS))
                          for area in AREAS)
            for t, c in product(TIMES, SCENARIOS)}


def reconcile(walked, joined):
    frame = set(product(TIMES, SCENARIOS, AREAS, MODES, CLINICS))
    for rows in (walked, joined):
        require(len(rows) == len(frame) and set(map(key, rows)) == frame, "wrong coverage")
    ordered = sorted(walked, key=key)
    require(ordered == sorted(joined, key=key), "relational and traversal results disagree")
    payload = json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode()
    require(sha256(payload).hexdigest() == CELLS_SHA256, "known-answer paths differ")
    return {"compared_cells": len(ordered), "matching_cells": len(ordered),
            "cells_sha256": CELLS_SHA256, "projection_receipt_sha256": RECEIPT_SHA256,
            "status_counts": dict(Counter(r["status"] for r in ordered)),
            "patterns": {t + "/" + c: list(p) for (t, c), p in patterns(ordered).items()},
            "evidence_class": "modelled_scenario", "empirical_use": False,
            "percolation_estimated": False, "publication_authorised": False}


def compare(folder, duckdb):
    """Called after both Parquet hashes and catalogue are independently checked."""
    import pyarrow.parquet as pq

    require(file_sha256(no_symlink_components(RECEIPT)) == RECEIPT_SHA256, "unreviewed projection")
    files = strict_json(RECEIPT)["files"]

    def check():
        for name, evidence in files.items():
            require(file_sha256(no_symlink_components(folder / name)) == evidence["sha256"],
                    "unverified input table")

    check()
    tables = [pq.read_table(folder / f"{kind}.parquet").to_pylist() for kind in ("nodes", "edges")]
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    result = reconcile(walk(*tables), duck_rows(duckdb, folder, sql))
    check()
    return result
