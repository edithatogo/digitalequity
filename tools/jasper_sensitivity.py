# SPDX-License-Identifier: Apache-2.0
"""Compare paired Jasper classifications under fixed screening and neighbourhood rules, offline."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jasper_gfm as radar
import jasper_mesh as mesh
import jasper_support as support
from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import sha256, strict_json

FOLDER = HERE / "sensitivity"
PLAN = "b9cbf4f0e98d9628bd55acf16e1abc1a0d1d2ecaade19284f5ae90069b673a43"
# Independently generated native TIFF row * 15000 + column, ordered little-endian int32.
ORDER = "d0e39c728c4cfdb7df6c19c2d74ac81aa3952c760bc27a2111cf721a0e7f8c68"
GUARDS = ("primary", "extra_cell")
SCALES = ("single", "joint_square")
TRANSITIONS = (
    "no_to_no",
    "no_to_detection",
    "detection_to_no",
    "detection_to_detection",
    "unobserved_in_either",
    "other_unavailable",
)
WIDTH = len(radar.STATES)


class Evidence(NamedTuple):
    opportunity: frozenset
    change: frozenset


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pinned():
    plan = mesh.frozen(FOLDER / "protocol.json", PLAN)
    audited = mesh.frozen(mesh.FOLDER / "qualification.json", plan["support_qualification_sha256"])
    require(
        audited["status"] == "technical_observation_support_only"
        and audited["geography_lock_sha256"] == mesh.LOCK,
        "unqualified support",
    )
    for name, digest in audited["code_sha256"].items():
        if name.startswith("tools/"):
            require(sha256(HERE.parents[2] / name) == digest, "unreviewed support reader")
    return audited


def spatial(positions, owners, width, n):
    """Positive IDs only. Reconstitute the grid without joining across gaps or row ends."""
    require(type(width) is int and width > 1 and type(n) is int and n > 0, "invalid tile or geography")
    cells = {}
    last = -1
    for index, code in zip(positions, owners, strict=True):
        require(
            type(index) is int and last < index < width * width and type(code) is int and 0 < code <= n,
            "overlapping or invalid assignment",
        )
        cells[index] = code
        last = index
    squares = {
        code
        for i, code in cells.items()
        if i % width != width - 1
        and cells.get(i + 1) == code
        and cells.get(i + width) == code
        and cells.get(i + width + 1) == code
    }
    return set(cells.values()), squares


def mechanisms(evidence, n):
    """Partition blocks by which restrictions remove the last observed change."""
    universe = set(range(1, n + 1))
    for group in evidence.values():
        for state in group.values():
            require(state.change <= state.opportunity <= universe, "change lacks observation opportunity")
        for i in (0, 1):
            require(
                group["strong"][i] <= group["primary"][i] <= group["allow_advisory"][i], "non-nested screen"
            )
    standard, extra = (evidence[g] for g in GUARDS)
    for mode in radar.MODES:
        require(
            all(x <= y for x, y in zip(extra[mode], standard[mode], strict=True)), "non-nested edge guard"
        )
    broad = standard["allow_advisory"]
    base = standard["primary"].change
    edge = extra["primary"].change
    strong = standard["strong"].change
    both = extra["strong"].change
    return {
        "no_opportunity": universe - broad.opportunity,
        "observed_without_change": broad.opportunity - broad.change,
        "advisory_only": broad.change - base,
        "edge_loss": strong - edge,
        "likelihood_loss": edge - strong,
        "either_loss": base - (strong | edge),
        "joint_only_loss": (strong & edge) - both,
        "retained": both,
    }


def strata(blocks, places, groups):
    universe = set(range(1, len(blocks) + 1))
    require(
        sum(map(len, groups.values())) == len(blocks)
        and all(type(i) is int for ids in groups.values() for i in ids)
        and set().union(*groups.values()) == universe,
        "incomplete or overlapping partition",
    )
    require(
        len(places) == len(blocks) and set(places) <= {"invalid", "outside", "internal", "possible_clip"},
        "unknown extent",
    )
    require(
        len({b.code for b in blocks}) == len(blocks)
        and all(type(b.persons) is int and b.persons >= 0 for b in blocks),
        "duplicate block or invalid population",
    )

    def select(test):
        return {i for i, b in enumerate(blocks, 1) if test(b)}

    water = select(lambda b: b.kind == "Water")
    zero = select(lambda b: b.persons == 0)
    islands = select(lambda b: b.sa2 == mesh.ISLANDS)
    subsets = {
        "all": universe,
        "water": water,
        "zero": zero,
        "water_and_zero": water & zero,
        "torres_strait_islands": islands,
        "island_status_unknown": universe - islands,
    }
    for key in sorted({b.sa3 for b in blocks}):
        subsets["sa3_" + key] = select(lambda b, k=key: b.sa3 == k)
    for place in ("outside", "invalid", "internal", "possible_clip"):
        subsets[place] = {i for i, s in enumerate(places, 1) if s == place}
    return {
        label: {why: support.total([blocks[i - 1] for i in ids & members]) for why, ids in groups.items()}
        for label, members in subsets.items()
    }


def sensitivity(blocks, places, evidence):
    def total(ids):
        return support.total([blocks[i - 1] for i in ids])

    groups = mechanisms(evidence, len(blocks))
    unavailable = {i for i, p in enumerate(places, 1) if p in ("outside", "invalid")}
    require(unavailable <= groups["no_opportunity"], "opportunity in unavailable geography")
    baseline = evidence["primary"]["primary"].change
    comparisons = {}
    for guard, variants in evidence.items():
        comparisons[guard] = {}
        for mode, (available, change) in variants.items():
            flags = bytes((i in available) + (i in change) for i in range(1, len(blocks) + 1))
            comparisons[guard][mode] = {
                "blocks_without_opportunity": len(blocks) - len(available),
                "with_change": total(change),
                "lost_change_opportunity_remains": total((baseline & available) - change),
                "lost_change_opportunity_removed": total(baseline - available),
                "added_change": total(change - baseline),
                "ordered_block_states_sha256": hashlib.sha256(flags).hexdigest(),
            }
    return {"by_rule": comparisons, "partition": strata(blocks, places, groups)}


def radar_pairs(root, refs):
    """Retain transitions for the supplemental question only after the original byte checks."""
    lock, entries = inventory(root, "gfm", refs["gfm_lock_sha256"])
    plan = mesh.frozen(HERE / "gfm-protocol.json", refs["gfm_protocol_sha256"])
    prior = mesh.frozen(HERE / "jasper_gfm.json", refs["gfm_receipt_sha256"])["evidence"]
    bbox = plan["selection_bbox_wgs84"]
    require(
        lock["protocol_sha256"] == refs["gfm_protocol_sha256"]
        and radar.LOCK == refs["gfm_lock_sha256"]
        and sha256(HERE.parents[2] / plan["upstream"]["protocol"]) == plan["upstream"]["sha256"]
        and plan["layers"] == radar.LAYERS
        and bbox == prior["selection_bbox_wgs84"]
        and radar.AFFINE == prior["native_transform"]
        and radar.CRS == prior["crs"]
        and plan["inventory"] == {k: entries[k]["sha256"] for k in ("base", "event")},
        "changed radar inputs",
    )
    window, keep = radar.grid(bbox)
    codes = []
    for tag, period in (("base", "comparison_local_inclusive"), ("event", "event_local_inclusive")):
        catalogue = strict_json(JsonSnapshot(snapshot(root, entries[tag])))
        _, states = radar.sequence(radar.items(catalogue), plan[period], entries, root, window, keep)
        codes.append(states)
    pairs = {mode: codes[0][mode] * WIDTH + codes[1][mode] for mode in radar.MODES}
    return bbox, window, keep, pairs, prior["comparisons"]


def check(blocks, places, positions, labels, pairs, expected, reviewed):
    import numpy as np

    require(hashlib.sha256(positions.astype("<i4").tobytes()).hexdigest() == ORDER, "native ordinal drift")
    require(support.denominators(blocks) == reviewed["denominators"], "regional denominator changed")
    masks = {}
    for mode, values in pairs.items():
        raw = support.eligibility(values.tobytes(), expected[mode])
        require(
            hashlib.sha256(raw).hexdigest() == reviewed["eligibility_sha256"][mode], "paired screen drift"
        )
        masks[mode] = np.frombuffer(raw, dtype=np.bool_)
    for strict, loose in (("strong", "primary"), ("primary", "allow_advisory")):
        retained = masks[strict]
        require(
            np.all(masks[loose][retained])
            and np.array_equal(pairs[strict][retained], pairs[loose][retained]),
            "changed common classification",
        )
    for guard, ids in labels.items():
        require(
            hashlib.sha256(ids.astype("<i4").tobytes()).hexdigest() == reviewed["spatial_sha256"][guard]
            and not np.any(ids <= -3),
            "unreviewed or overlapping ownership",
        )
        for mode, mask in masks.items():
            result = support.audit(blocks, places, ids, mask)
            require(
                result["ledger_sha256"] == reviewed["comparison"][guard][mode]["ledger_sha256"],
                "paired block ledger changed",
            )


def categories(pairs):
    """Separate unavailable pairs before classifying either transition direction."""
    import numpy as np

    require(
        pairs.ndim == 1 and pairs.dtype == np.uint8 and not np.any(pairs >= WIDTH**2),
        "invalid ordered states",
    )
    base, event = np.divmod(pairs, WIDTH)
    state = 2 * base + event
    state[(base >= 2) | (event >= 2)] = 5
    state[(base == 2) | (event == 2)] = 4
    return state


def square_loss(blocks, single, square):
    """Did a block lose the target because it had no complete eligible square?"""
    require(
        square.change <= square.opportunity <= single.opportunity
        and square.change <= single.change <= single.opportunity,
        "square support exceeds native support",
    )
    missing = single.change - square.opportunity
    other = (single.change & square.opportunity) - square.change
    return {
        "no_paired_square": support.total([blocks[i - 1] for i in missing]),
        "paired_square_without_target": support.total([blocks[i - 1] for i in other]),
    }


def layout(positions, labels, pairs, n):
    """Refuse impossible positions or conflicting ownership before any nodata filtering."""
    import numpy as np

    require(
        positions.ndim == 1
        and positions.dtype.kind == "i"
        and len(positions) > 0
        and 0 <= positions[0]
        and positions[-1] < radar.SHAPE[0] * radar.SHAPE[1]
        and np.all(positions[1:] > positions[:-1]),
        "invalid or duplicate ordinal",
    )
    require(
        set(labels) == set(GUARDS)
        and set(pairs) == set(radar.MODES)
        and all(x.shape == positions.shape and x.dtype == np.uint8 for x in pairs.values()),
        "missing or unaligned scenarios",
    )
    for ids in labels.values():
        require(
            ids.shape == positions.shape and ids.dtype.kind == "i" and not np.any((ids < -2) | (ids > n)),
            "invalid or overlapping ownership",
        )
    extra = labels["extra_cell"]
    require(not np.any((extra > 0) & (extra != labels["primary"])), "new assignment under stricter guard")


def evaluate(blocks, places, positions, labels, pairs):
    import numpy as np

    layout(positions, labels, pairs, len(blocks))
    summaries = {}
    ledger = {k: {g: {} for g in GUARDS} for k in SCALES}
    for mode, values in pairs.items():
        state = categories(values)
        for guard, ids in labels.items():
            assigned = ids > 0
            counts = np.bincount(state + 6 * assigned, minlength=12).reshape(2, 6)
            require(counts.sum() == len(positions), "centre accounting failed")
            summaries.setdefault(guard, {})[mode] = {
                name: dict(zip(TRANSITIONS, row, strict=True))
                for name, row in zip(("spatially_withheld", "assigned"), counts.tolist(), strict=True)
            }

            def scales(mask, ids=ids):
                return spatial(positions[mask].tolist(), ids[mask].tolist(), radar.SHAPE[1], len(blocks))

            available = scales(assigned & (state < 4))
            gain = scales(assigned & (state == 1))
            for k, a, c in zip(SCALES, available, gain, strict=True):
                ledger[k][guard][mode] = Evidence(frozenset(a), frozenset(c))
    return {
        "centre_accounting": summaries,
        "single_to_square_loss": {
            guard: {
                mode: square_loss(
                    blocks, ledger["single"][guard][mode], ledger["joint_square"][guard][mode]
                )
                for mode in radar.MODES
            }
            for guard in GUARDS
        },
        "whole_block_sensitivity": {k: sensitivity(blocks, places, v) for k, v in ledger.items()},
    }


def replay(geography_root, radar_root):
    reviewed = pinned()
    blocks, features, refs = mesh.load(geography_root)
    require(refs == reviewed["upstream"] and all(f.valid for f in features), "unverified geography")
    import numpy as np
    import rasterio

    with rasterio.Env(PROJ_NETWORK="OFF", GDAL_NUM_THREADS="1", GDAL_CACHEMAX=64 * 1024**2):
        bbox, window, keep, pairs, expected = radar_pairs(radar_root, refs)
        places = [mesh.extent(f.bounds, bbox) for f in features]
        labels = support.assignment(features, places, window, keep)
        (r0, r1), (c0, c1) = window
        rows, cols = np.nonzero(keep.reshape(r1 - r0, c1 - c0))
        positions = (r0 + rows) * radar.SHAPE[1] + c0 + cols
        check(blocks, places, positions, labels, pairs, expected, reviewed)
        comparison = evaluate(blocks, places, positions, labels, pairs)
    return {
        "protocol_sha256": PLAN,
        "native_ordinal_sha256": ORDER,
        "scope": "Radar transitions only. Published Census persons remain in entire 2021 Mesh Blocks.",
        "change_definition": "No detection to detection only. Class zero can include reference water.",
        "causal_effect": None,
        "population_coverage_rate": None,
        "island_status_outside_named_check": None,
        "inundated_land_area": None,
        **comparison,
        "population_exposed": None,
        "all_water_footprint": None,
        "individual_location": None,
        "travel_continuity": None,
        "service_disruption": None,
        "dependency_links": None,
        "person_hours": None,
        "reliability": None,
        "scenario_validation_eligible": False,
        "scientific_acceptance": None,
        "publication_authorised": False,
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
    except (OSError, ImportError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
