# SPDX-License-Identifier: Apache-2.0
"""Audit paired sampling support only, without assigning people or hazard values to cells."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jasper_gfm as radar
import jasper_mesh as mesh
from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import sha256, strict_json

BUCKETS = ("invalid", "outside", "no_stable_centre", "none_paired", "some_paired", "all_assigned_paired")
DECISIONS = {
    -4: "invalid_envelope",
    -3: "overlap",
    -2: "datum_disagreement",
    -1: "edge_guard",
    0: "no_owner",
}
OPERATIONS = (8450, 9690)


def eligibility(pairs, reviewed):
    """Drop the detection classes before introducing any geography."""
    width = len(radar.STATES)
    if (
        len(pairs) != reviewed["centres"]
        or not pairs
        or max(pairs) >= width**2
        or hashlib.sha256(pairs).hexdigest() != reviewed["ordered_state_pairs_sha256"]
    ):
        raise ValueError("GFM cell support or order changed")
    table = bytes(int(i // width < 2 and i % width < 2) for i in range(256))
    result = pairs.translate(table)
    if result.count(1) != reviewed["both_eligible"]:
        raise ValueError("GFM eligibility differs")
    return result


def screens(root, refs):
    lock, entries = inventory(root, "gfm", refs["gfm_lock_sha256"])
    plan = mesh.frozen(HERE / "gfm-protocol.json", refs["gfm_protocol_sha256"])
    prior = mesh.frozen(HERE / "jasper_gfm.json", refs["gfm_receipt_sha256"])["evidence"]
    if (
        lock["protocol_sha256"] != refs["gfm_protocol_sha256"]
        or radar.LOCK != refs["gfm_lock_sha256"]
        or plan["layers"] != radar.LAYERS
        or plan["selection_bbox_wgs84"] != prior["selection_bbox_wgs84"]
        or sha256(HERE.parents[2] / plan["upstream"]["protocol"]) != plan["upstream"]["sha256"]
        or list(radar.AFFINE) != prior["native_transform"]
        or radar.CRS != prior["crs"]
        or plan["inventory"] != {k: entries[k]["sha256"] for k in ("base", "event")}
    ):
        raise ValueError("unreviewed radar plan or spatial support")
    import numpy as np

    window, keep = radar.grid(plan["selection_bbox_wgs84"])
    codes = []
    for tag, period in (("base", "comparison_local_inclusive"), ("event", "event_local_inclusive")):
        catalogue = strict_json(JsonSnapshot(snapshot(root, entries[tag])))
        _, states = radar.sequence(radar.items(catalogue), plan[period], entries, root, window, keep)
        codes.append(states)
    masks = {}
    for mode in radar.MODES:
        pairs = codes[0][mode] * len(radar.STATES) + codes[1][mode]
        raw = eligibility(pairs.tobytes(), prior["comparisons"][mode])
        masks[mode] = np.frombuffer(raw, dtype=np.bool_)
    if np.any(masks["strong"] & ~masks["primary"]) or np.any(masks["primary"] & ~masks["allow_advisory"]):
        raise ValueError("unexpected ordering of eligibility screens")
    return plan["selection_bbox_wgs84"], window, keep, masks


def operations():
    """Select the two explicit datum operations offline, with longitude first."""
    from pyproj import network
    from pyproj.transformer import TransformerGroup

    network.set_network_enabled(False)
    options = TransformerGroup(7844, 27706, always_xy=True, allow_ballpark=False)
    selected = {}
    for t in options.transformers:
        ids = [op.to_json_dict().get("id", {}) for op in t.operations]
        if len(ids) != 3 or ids[-1] != {"authority": "EPSG", "code": 17776}:
            continue
        code = ids[1].get("code")
        if code not in OPERATIONS:
            continue
        authority = "EPSG" if code == 8450 else "INVERSE(EPSG)"
        if ids[1].get("authority") != authority or t.accuracy != 3 or code in selected:
            raise ValueError("ambiguous datum operation")
        selected[code] = t
    if set(selected) != set(OPERATIONS):
        raise ValueError("both GDA2020 operations are required")
    checks = {8450: (8505526.134, 7880947.508), 9690: (8505525.203, 7880946.096)}
    for k, t in selected.items():
        xy = t.transform(145.75, -16.91, errcheck=True)
        if not all(map(math.isfinite, xy)) or math.dist(xy, checks[k]) > 0.005:
            raise ValueError("Equi7 control or axis order differs")
    return selected


def project(rings, operation):
    """Subdivide in the source coordinates before the nonlinear projection."""
    import numpy as np

    projected = []
    for ring in rings:
        xy = np.asarray(ring, dtype=np.float64)
        delta = np.diff(xy, axis=0)
        # Finer chords match the independently inverse-projected datum
        # disagreements, including centres inside the edge exclusion.
        n = np.maximum(1, np.ceil(np.max(np.abs(delta), axis=1) / 0.0002).astype(int))
        if n.max() > 1:
            index = np.repeat(np.arange(len(n)), n)
            frac = (np.arange(len(index)) - np.repeat(n.cumsum() - n, n)) / n[index]
            xy = np.vstack((xy[index] + delta[index] * frac[:, None], xy[-1]))
        x, y = operation.transform(xy[:, 0], xy[:, 1], errcheck=True)
        projected.append(list(zip(x.tolist(), y.tolist(), strict=True)))
    return projected


def burn(features, extents, operation, shape, affine):
    """Two passes separate centre assignment from overlapping or edge-hit squares."""
    import numpy as np
    from rasterio.enums import MergeAlg
    from rasterio.features import rasterize

    polygons, lines, invalid = [], [], []
    for label, (feature, status) in enumerate(zip(features, extents, strict=True), 1):
        if status == "outside":
            continue
        if not feature.valid:
            a, b, c, d = feature.bounds
            rings = project([[(a, b), (a, d), (c, d), (c, b), (a, b)]], operation)
            invalid.append({"type": "Polygon", "coordinates": rings})
            continue
        rings = project(feature.rings, operation)
        # GDAL parity fill treats all rings together, including disjoint parts.
        polygons.append(({"type": "Polygon", "coordinates": rings}, label))
        lines.append({"type": "MultiLineString", "coordinates": rings})
    options = {"out_shape": shape, "skip_invalid": False}
    labels = np.zeros(shape, dtype="int32")
    counts = np.zeros_like(labels)
    boundary = np.zeros(shape, dtype="uint8")
    quarantine = np.zeros_like(boundary)
    if polygons:
        labels = rasterize(polygons, transform=affine, dtype="int32", **options)
        counts = rasterize(
            [p for p, _ in polygons], transform=affine, dtype="int32", merge_alg=MergeAlg.add, **options
        )
        # Four 2 cm shifts also catch exact grid-edge and corner coincidences.
        for dx, dy in ((0, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            moved = affine @ affine.translation(dx * 0.001, dy * 0.001)
            boundary |= rasterize(lines, transform=moved, all_touched=True, dtype="uint8", **options)
    if invalid:
        quarantine = rasterize(invalid, transform=affine, all_touched=True, dtype="uint8", **options)
    return labels, counts, boundary.astype(bool), quarantine.astype(bool)


def expand(mask):
    import numpy as np

    windows = np.lib.stride_tricks.sliding_window_view(np.pad(mask, 1), (3, 3))
    return windows.any(axis=(-2, -1))


def decisions(first, second):
    """A nonpositive code withholds a centre. No order-dependent winner."""
    import numpy as np

    a, na, ba, qa = first
    b, nb, bb, qb = second
    if any(arr.shape != a.shape for arr in (*first, *second)):
        raise ValueError("unaligned decision grids")
    if (
        np.any(na < 0)
        or np.any(nb < 0)
        or np.any(a < 0)
        or np.any(b < 0)
        or np.any((a > 0) != (na > 0))
        or np.any((b > 0) != (nb > 0))
    ):
        raise ValueError("inconsistent ownership or overlap counts")
    uncertain = ba | bb
    quarantine = expand(qa | qb)
    values = {}
    for label, edge in (("primary", uncertain), ("extra_cell", expand(uncertain))):
        choice = np.select([quarantine, (na > 1) | (nb > 1), a != b, edge], [-4, -3, -2, -1], default=a)
        values[label] = choice
    return values


def assignment(features, extents, window, keep):
    import numpy as np
    from affine import Affine

    (r0, r1), (c0, c1) = window
    # Keep a halo beyond the selection so adjacent edges reach the larger guard.
    grid = Affine(*radar.AFFINE) @ Affine.translation(c0 - 2, r0 - 2)
    shape = (r1 - r0 + 4, c1 - c0 + 4)
    ops = operations()
    results = decisions(*(burn(features, extents, ops[k], shape, grid) for k in OPERATIONS))
    labels = {k: a[2:-2, 2:-2].ravel()[keep] for k, a in results.items()}
    if np.any((labels["extra_cell"] > 0) & (labels["extra_cell"] != labels["primary"])):
        raise ValueError("additional guard assigned a new centre")
    return labels


def total(rows):
    return {"blocks": len(rows), "persons_in_blocks": sum(b.persons for b in rows)}


def denominators(rows):
    return {
        "all": total(rows),
        "water": total([b for b in rows if b.kind == "Water"]),
        "zero": total([b for b in rows if b.persons == 0]),
        "water_and_zero": total([b for b in rows if b.kind == "Water" and not b.persons]),
        "torres_strait_islands": total([b for b in rows if b.sa2 == mesh.ISLANDS]),
    }


def bucket(place, n, m):
    if type(n) is not int or type(m) is not int or not 0 <= m <= n:
        raise ValueError("invalid centre count")
    if place in ("invalid", "outside"):
        if n:
            raise ValueError("unavailable block was assigned centres")
        return place
    if place not in ("internal", "possible_clip"):
        raise ValueError("unreviewed footprint")
    if not n:
        return "no_stable_centre"
    return "none_paired" if not m else "all_assigned_paired" if n == m else "some_paired"


def strata(blocks, locations, assigned, paired):
    groups = {s: [] for s in BUCKETS}
    for block, place, n, m in zip(blocks, locations, assigned, paired, strict=True):
        groups[bucket(place, n, m)].append(block)
    counts = {s: total(group) for s, group in groups.items()}
    if any(sum(t[k] for t in counts.values()) != v for k, v in total(blocks).items()):
        raise ValueError("geographic totals do not close")
    return counts


def audit(blocks, places, labels, eligible, *, detailed=False):
    import numpy as np

    if (
        labels.shape != eligible.shape
        or labels.ndim != 1
        or eligible.dtype != np.bool_
        or labels.dtype.kind != "i"
        or np.any(labels < min(DECISIONS))
        or np.any(labels > len(blocks))
    ):
        raise ValueError("invalid spatial assignment or eligibility")

    def counts(values):
        ids = np.bincount(values[values > 0], minlength=len(blocks) + 1)[1:]
        summary = {v: int((values == k).sum()) for k, v in DECISIONS.items()}
        summary["assigned"] = int(ids.sum())
        if sum(summary.values()) != len(values):
            raise ValueError("unreconciled radar support")
        return ids.tolist(), summary

    assigned, cells = counts(labels)
    paired, usable = counts(labels[eligible])
    rows = list(zip(blocks, places, assigned, paired, strict=True))
    ledger = [[b.code, place, n, m, bucket(place, n, m)] for b, place, n, m in rows]
    result = {
        "centres": cells,
        "paired_centres": usable,
        "support": strata(blocks, places, assigned, paired),
        "ledger_sha256": hashlib.sha256(json.dumps(ledger, separators=(",", ":")).encode()).hexdigest(),
    }
    if detailed:

        def split(select):
            args = [row for row in rows if select(*row[:2])]
            return strata(*zip(*args)) if args else strata([], [], [], [])

        result["by_sa3"] = {
            k: split(lambda b, _, code=k: b.sa3 == code) for k in sorted({r.sa3 for r in blocks})
        }
        result["by_extent"] = {k: split(lambda _, p, status=k: p == status) for k in sorted(set(places))}
        result["water"] = split(lambda b, _: b.kind == "Water")
        result["zero"] = split(lambda b, _: b.persons == 0)
        result["water_and_zero"] = split(lambda b, _: b.kind == "Water" and b.persons == 0)
        result["torres_strait_islands"] = split(lambda b, _: b.sa2 == mesh.ISLANDS)
    return result


def replay(geography_root, radar_root):
    blocks, features, refs = mesh.load(geography_root)
    import rasterio

    with rasterio.Env(PROJ_NETWORK="OFF", GDAL_NUM_THREADS="1", GDAL_CACHEMAX=64 * 1024**2):
        bbox, window, keep, masks = screens(radar_root, refs)
        places = [mesh.extent(f.bounds, bbox) if f.valid else "invalid" for f in features]
        labels = assignment(features, places, window, keep)
        results = {
            k: {
                mode: audit(blocks, places, ids, m, detailed=k == mode == "primary")
                for mode, m in masks.items()
            }
            for k, ids in labels.items()
        }
    return {
        "scope": "Paired observation support in 2021 Mesh Blocks. Persons are whole-block counts only.",
        "geography_vintage": "ASGS2021",
        "population_basis": "Published perturbed 2021 Census usual resident counts",
        "spatial_sha256": {
            k: hashlib.sha256(ids.astype("<i4").tobytes()).hexdigest() for k, ids in labels.items()
        },
        "eligibility_sha256": {k: hashlib.sha256(m.tobytes()).hexdigest() for k, m in masks.items()},
        "geography_lock_sha256": mesh.LOCK,
        "upstream": refs,
        "denominators": denominators(blocks),
        "geometry": {
            "valid": sum(f.valid for f in features),
            "multipart": sum(f.shells > 1 for f in features),
            "rings": sum(len(f.rings) for f in features),
            "crs": "EPSG:7844",
            "operations": ["8450 + 17776", "inverse 9690 + 17776"],
        },
        "screens": results,
        "population_exposed": None,
        "population_in_rectangle": None,
        "island_status_outside_named_check": None,
        "all_water_footprint": None,
        "inundation": None,
        "population_coverage_rate": None,
        "validation_against_outages": None,
        "causal_effect": None,
        "service_disruption": None,
        "person_hours": None,
        "reliability": None,
        "scenario_validation_eligible": False,
        "scientific_acceptance": None,
        "publication_authorised": False,
        "credits": [
            "Australian Bureau of Statistics, ASGS Edition 3 and 2021 Census Mesh Block Counts. Crosswalk reorganised by DigitalEquity.",
            "Contains modified Copernicus Emergency Management Service information, Global Flood Monitoring, acquired in 2023 and processed in 2024, supplied by EODC. Eligibility compared by this project.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--geography-root", type=Path, required=True)
    parser.add_argument("--radar-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(
            json.dumps(
                replay(args.geography_root, args.radar_root), sort_keys=True, indent=2, allow_nan=False
            )
        )
    except (OSError, ImportError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
