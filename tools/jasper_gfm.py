# SPDX-License-Identifier: Apache-2.0
"""Offline GFM comparison at native pixel centres for two historical radar sequences."""

import argparse
import hashlib
import json
import math
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import sha256, strict_json

LOCK = "10fcf0fc01106d46e8ea1a661613d6b3ca56add460a371af3b03c53e3c702021"
LAYERS = ["ensemble_flood_extent", "exclusion_mask", "advisory_flags", "ensemble_likelihood"]
MODES = ("primary", "allow_advisory", "strong")
STATES = (
    "no_detection",
    "detected",
    "unobserved",
    "weak",
    "advisory",
    "discordant",
    "excluded",
    "incomplete",
    "overlap_conflict",
)
AFFINE = [20, 0, 8400000, 0, -20, 8100000]
SHAPE = [15000, 15000]
CRS = "EPSG:27706"


def classify(slices, mode):
    """One state per centre. No majority voting or summing across overlapping slices."""
    if mode not in MODES or not slices:
        raise ValueError("missing observations or undefined sensitivity")
    states = set()
    for detection, exclusion, advice, score in slices:
        if any(
            type(v) is not int or v != 255 and not 0 <= v <= upper
            for v, upper in zip((detection, exclusion, advice, score), (1, 1, 3, 100))
        ):
            raise ValueError("unrecognised GFM class")
        if detection == score == 255:
            continue
        if 255 in (detection, exclusion, advice, score):
            states.add("incomplete")
        elif exclusion:
            states.add("excluded")
        elif detection != int(score >= 50):
            states.add("discordant")
        elif advice and mode != "allow_advisory":
            states.add("advisory")
        elif mode == "strong" and 25 < score < 75:
            states.add("weak")
        else:
            states.add(STATES[detection])
    if "detected" in states and "no_detection" in states:
        return "overlap_conflict"
    return max(states, key=STATES.index, default="unobserved")


def summarise(counts, centres):
    if (
        type(centres) is not int
        or centres < 1
        or any(
            type(n) is not int or n < 0 or a not in STATES or b not in STATES
            for (a, b), n in counts.items()
        )
        or sum(counts.values()) != centres
    ):
        raise ValueError("invalid or incomplete native support")
    common = sum(n for (a, b), n in counts.items() if a in STATES[:2] and b in STATES[:2])
    new = counts.get(("no_detection", "detected"), 0)
    return {
        "centres": centres,
        "base": {s: sum(v for (a, _), v in counts.items() if a == s) for s in STATES},
        "event": {s: sum(v for (_, b), v in counts.items() if b == s) for s in STATES},
        "transitions": {
            a: {b: n for (first, b), n in counts.items() if first == a and n}
            for a in STATES
            if any(k[0] == a and counts[k] for k in counts)
        },
        "both_eligible": common,
        "new_detections": new if common else None,
        "new_detection_fraction_of_common": new / common if common else None,
        "population_exposed": None,
        "inundated_land_area": None,
        "service_disruption": None,
    }


def items(search):
    rows = search["features"]
    if (
        search["type"] != "FeatureCollection"
        or not rows
        or any(
            type(search[k]) is not int or search[k] != len(rows)
            for k in ("numberReturned", "numberMatched")
        )
        or any(link["rel"] == "next" for link in search["links"])
        or len({f["id"] for f in rows}) != len(rows)
    ):
        raise ValueError("incomplete or ambiguous GFM search")
    return rows


def observed(stamp, interval):
    utc = datetime.fromisoformat(stamp)
    if utc.utcoffset() != timedelta(0):
        raise ValueError("expected UTC observation")
    local = utc.astimezone(timezone(timedelta(hours=10)))
    if not interval[0] <= local.date().isoformat() <= interval[1]:
        raise ValueError("observation outside AEST window or missing UTC")
    return local


def grid(bbox):
    """Transform native cell centres and apply the half-open geographic rectangle."""
    import numpy as np
    from rasterio.warp import transform, transform_bounds

    left, bottom, right, top = transform_bounds("EPSG:4326", CRS, *bbox, densify_pts=101)
    c0 = math.floor((left - AFFINE[2]) / 20) - 1
    c1 = math.ceil((right - AFFINE[2]) / 20) + 1
    r0 = math.floor((AFFINE[5] - top) / 20) - 1
    r1 = math.ceil((AFFINE[5] - bottom) / 20) + 1
    if not (0 <= r0 < r1 <= SHAPE[0] and 0 <= c0 < c1 <= SHAPE[1]):
        raise ValueError("selection outside native tile")
    x, y = np.meshgrid(AFFINE[2] + 10 + 20 * np.arange(c0, c1), AFFINE[5] - 10 - 20 * np.arange(r0, r1))
    longitude, latitude = transform("EPSG:27706", "EPSG:4326", x.ravel(), y.ravel())
    lon, lat = np.array(longitude), np.array(latitude)
    if not np.isfinite(lon).all() or not np.isfinite(lat).all():
        raise ValueError("invalid projected centre")
    west, south, east, north = bbox
    keep = (west <= lon) & (lon < east) & (south <= lat) & (lat < north)
    return ((r0, r1), (c0, c1)), keep


def read_band(raw, window, keep):
    from rasterio.io import MemoryFile

    with MemoryFile(raw) as data, data.open() as src:
        if (
            src.driver != "GTiff"
            or src.crs is None
            or src.crs.to_epsg() != 27706
            or list(src.transform)[:6] != AFFINE
            or list(src.shape) != SHAPE
            or src.tags().get("AREA_OR_POINT") != "Area"
            or src.dtypes != ("uint8",)
            or src.nodata != 255
            or src.scales != (1.0,)
            or src.offsets != (0.0,)
        ):
            raise ValueError("unreviewed GFM grid or coding")
        return src.read(1, window=window, masked=False).ravel()[keep]


def sequence(rows, interval, entries, root, window, keep):
    import numpy as np
    from rasterio.crs import CRS as RasterCRS

    report, columns, times = [], [], []
    for f in sorted(rows, key=lambda x: x["properties"]["datetime"]):
        props = f["properties"]
        time = observed(props["datetime"], interval)
        times.append(time)
        tile = "OC020M_E084N078T3"
        expected = "ENSEMBLE_FLOOD_" + time.astimezone(UTC).strftime("%Y%m%dT%H%M%S")
        if (
            f["id"] != expected + "_VV_" + tile
            or f["collection"] != "GFM"
            or props["processing:version"] != "GFM v3.1.0"
            or props["processing:level"] != "L3"
            or props["constellation"] != "sentinel-1"
            or props["sar:polarizations"] != ["VV"]
            or props["sar:instrument_mode"] != "IW"
            or props["Equi7Tile"] != tile
            or props["proj:shape"] != SHAPE
            or props["proj:transform"] != AFFINE
            or RasterCRS.from_wkt(props["proj:wkt2"]) != RasterCRS.from_epsg(27706)
            or props["gsd"] != 20
            or type(props["anomaly_detected"]) is not bool
            or not all(props["flood_members"][k] is True for k in ("DLR", "LIST", "TUW"))
        ):
            raise ValueError("unexpected radar product or native support")
        for layer in LAYERS:
            asset = f["assets"][layer]
            (band,) = asset["bands"]
            source = entries[f["id"] + "/" + layer]
            if (
                asset["href"] != source["url"]
                or band["name"] != layer
                or band["nodata"] != 255
                or band["data_type"] != "uint8"
                or band["spatial_resolution"] != 20
            ):
                raise ValueError("unexpected STAC layer")
            columns.append(read_band(snapshot(root, source), window, keep))
        detection, exclusion, _, score = columns[-4:]
        disputed = (detection == 1) & (exclusion == 0) & (score < 50)
        report.append(
            {
                "item": f["id"],
                "local_time": time.isoformat(),
                "tile_anomaly": props["anomaly_detected"],
                "mapped_centres": int((detection != 255).sum()),
                "raw_positive_centres": int((detection == 1).sum()),
                "unexcluded_positives_below_50": int(disputed.sum()),
                "disputed_score_range": [int(score[disputed].min()), int(score[disputed].max())]
                if disputed.any()
                else None,
            }
        )
    if len(times) != 3 or times[-1] - times[0] > timedelta(seconds=60):
        raise ValueError("not one reviewed acquisition sequence")
    # Classify the distinct native tuples and expand by inverse indices. This
    # preserves every centre without millions of repeated Python calls.
    data = np.column_stack(columns)
    _, first, inverse = np.unique(
        data.view(f"V{data.shape[1]}").ravel(), return_index=True, return_inverse=True
    )
    combinations = data[first].reshape(len(first), len(rows), len(LAYERS)).tolist()
    states = {}
    for mode in MODES:
        codes = np.array([STATES.index(classify(c, mode)) for c in combinations], dtype=np.uint8)
        states[mode] = codes[inverse]
    return report, states


def replay(root):
    lock, entries = inventory(root, "gfm", LOCK)
    import numpy as np
    import rasterio

    fixed = JsonSnapshot((HERE / "gfm-protocol.json").read_bytes())
    if fixed.digest != lock["protocol_sha256"]:
        raise ValueError("unreviewed GFM analysis plan")
    plan = strict_json(fixed)
    upstream = plan["upstream"]
    if (
        plan["layers"] != LAYERS
        or sha256(HERE.parents[2] / upstream["protocol"]) != upstream["sha256"]
        or plan["inventory"] != {k: entries[k]["sha256"] for k in ("base", "event")}
    ):
        raise ValueError("GFM catalogue or protocol changed")
    with rasterio.Env(PROJ_NETWORK="OFF", GDAL_NUM_THREADS="1", GDAL_CACHEMAX=64 * 1024**2):
        window, keep = grid(plan["selection_bbox_wgs84"])
        sequences, codes = {}, {}
        for tag, field in (("base", "comparison_local_inclusive"), ("event", "event_local_inclusive")):
            search = strict_json(JsonSnapshot(snapshot(root, entries[tag])))
            sequences[tag], codes[tag] = sequence(items(search), plan[field], entries, root, window, keep)
    width = len(STATES)
    summaries = {}
    for mode in MODES:
        joint = codes["base"][mode] * width + codes["event"][mode]
        bins = np.bincount(joint)
        counts = {(STATES[i // width], STATES[i % width]): int(n) for i, n in enumerate(bins) if n}
        summaries[mode] = summarise(counts, int(keep.sum()))
        summaries[mode]["ordered_state_pairs_sha256"] = hashlib.sha256(joint.tobytes()).hexdigest()
    return {
        "source_lock_sha256": LOCK,
        "protocol_sha256": fixed.digest,
        "crs": CRS,
        "native_transform": AFFINE,
        "selection_bbox_wgs84": plan["selection_bbox_wgs84"],
        "sequences": sequences,
        "comparisons": summaries,
        "population_join": None,
        "island_support": None,
        "interpretation": "CEMS GFM v3.1.0 classifications, no detection includes reference water",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, OSError, ImportError) as exc:
        parser.error(str(exc))
