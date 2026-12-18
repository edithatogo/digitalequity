"""Offline native-grid support for two separately specified Cairns windows."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import GRID_KEYS, JsonSnapshot, strict_json, validate_grid, verify_sources

HERE = (Path(__file__).resolve().parents[1] /
        "conductor/verification/continuation-20261218/hazards/jasper")
AEST = timezone(timedelta(hours=10))
BBOX = [145.65, -17.05, 145.85, -16.8]
EXTENDED = ["2023-11-01", "2023-12-31"]
STATES = ("dry", "wet", "nodata", "uncertain", "outside")


def interval(window):
    start, end = (datetime.fromisoformat(d).replace(tzinfo=AEST) for d in window)
    return "/".join(dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    for dt in (start, end + timedelta(days=1, seconds=-1)))


def search_url(window):
    return "https://explorer.dea.ga.gov.au/stac/search?" + urlencode({
        "collections": "ga_ls_wo_3", "bbox": ",".join(map(str, BBOX)),
        "datetime": interval(window), "limit": 100})


def observation(feature):
    """Return validated fields that decide eligibility and exact pairing."""
    props = feature["properties"]
    uid, stamp = feature["id"], props["datetime"]
    platform = props["platform"]
    maturity, tier = props["dea:dataset_maturity"], props["landsat:collection_category"]
    if (feature["collection"] != "ga_ls_wo_3" or
            not all(isinstance(value, str) and value and value.strip() == value
                    for value in (uid, platform, maturity, tier))):
        raise ValueError("invalid Landsat identity")
    if not isinstance(stamp, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.][0-9]{1,6})?Z", stamp):
        raise ValueError("invalid scene timestamp")
    day = datetime.fromisoformat(stamp).astimezone(AEST).date()
    path, row = props["landsat:wrs_path"], props["landsat:wrs_row"]
    if not all(type(n) is int and 1 <= n <= 999 for n in (path, row)):
        raise ValueError("expected positive three-digit Landsat path and row identifiers")
    if "odc:region_code" in props and props["odc:region_code"] != f"{path:03d}{row:03d}":
        raise ValueError("region differs from Landsat path and row")
    return uid, stamp, day, platform, path, row, maturity, tier


def screened(collection, window, seen):
    features = collection["features"]
    if (collection["type"] != "FeatureCollection" or not isinstance(features, list)
            or any(link["rel"] == "next" for link in collection["links"])
            or any(type(collection[k]) is not int or collection[k] != len(features)
                   for k in ("numberMatched", "numberReturned"))):
        raise ValueError("incomplete STAC search")
    eligible, excluded = {}, []
    for feature in features:
        uid, _, day, platform, path, row, maturity, tier = observation(feature)
        if uid in seen:
            raise ValueError("duplicate observation identity")
        seen.add(uid)
        if not window[0] <= day.isoformat() <= window[1]:
            raise ValueError("scene outside local window")
        if maturity != "final" or tier != "T1" or platform not in ("landsat-8", "landsat-9"):
            excluded.append(uid)
            continue
        key = (day, platform, path, row)
        if key in eligible:
            raise ValueError("ambiguous observation identity")
        eligible[key] = uid
    return eligible, excluded


def check_subset(short, extended, window):
    """Require the same candidates and eligibility under a wider catalogue query."""
    candidates = (observation(feature) for feature in extended["features"])
    matching = {record for record in candidates if window[0] <= record[2].isoformat() <= window[1]}
    if {observation(feature) for feature in short["features"]} != matching:
        raise ValueError("search window disagrees with extended catalogue")


def pair(target, prior, target_window, prior_window):
    seen = set()
    later, e1 = screened(target, target_window, seen)
    earlier, e2 = screened(prior, prior_window, seen)
    pairs = []
    for (day, *key), uid in sorted(later.items()):
        previous = earlier.get((day - timedelta(days=32), *key))
        if previous:
            pairs.append([previous, uid])
    excluded = sorted(e1 + e2)
    status = ("target_search_empty" if not target["features"] else
              "no_eligible_pairs" if not pairs else "paired")
    return {"status": status, "pairs": pairs, "excluded": excluded,
            "unpaired": sorted(seen - set(excluded) - {v for p in pairs for v in p}),
            "target_found": len(target["features"]), "prior_found": len(prior["features"]),
            "common_valid": None}  # Never pool overlapping paths or rows.


def state(code):
    if code == 256:
        return 4
    if code == 0:
        return 0
    if code == 128:
        return 1
    return 2 if code & 1 else 3


def support(bins, total):
    """5x5 transition table, prior rows and target columns, exact AOI denominator."""
    if (type(total) is not int or total < 1 or len(bins) != 25
            or any(type(n) is not int or n < 0 for n in bins) or sum(bins) != total):
        raise ValueError("incomplete transition table")
    common = bins[0] + bins[1] + bins[5] + bins[6]
    return {"cells": total, "common_valid": common, "common_valid_fraction": common / total,
            "dry_to_wet_fraction_of_common": bins[1] / common if common else None,
            "prior": {name: sum(bins[i*5:i*5+5]) for i, name in enumerate(STATES)},
            "target": {name: sum(bins[i::5]) for i, name in enumerate(STATES)},
            "transitions": {name: dict(zip(STATES, bins[i*5:i*5+5]))
                            for i, name in enumerate(STATES)},
            "flood_exposure": None, "population_affected": None}


def check_grid(affine):
    if (len(affine) != 9 or affine != [30, 0, affine[2], 0, -30, affine[5], 0, 0, 1]
            or affine[2] % 30 != 15 or affine[5] % 30 != 15):
        raise ValueError("non-coincident native support")


def centres():
    """Generate a fixed population of cell centres, independently of raster extents."""
    import numpy as np
    from rasterio.warp import transform, transform_bounds

    left, bottom, right, top = transform_bounds("EPSG:4326", "EPSG:32655", *BBOX, densify_pts=101)

    def axis(lo, hi):
        return np.arange(math.floor(lo/30), math.ceil(hi/30) + 1) * 30

    x, y = np.meshgrid(axis(left, right), axis(bottom, top))
    longitude, latitude = transform("EPSG:32655", "EPSG:4326", x.ravel(), y.ravel())
    lon, lat = np.asarray(longitude), np.asarray(latitude)
    if not np.isfinite(lon).all() or not np.isfinite(lat).all():
        raise ValueError("invalid centre transformation")
    west, south, east, north = BBOX
    keep = (west <= lon) & (lon < east) & (south <= lat) & (lat < north)
    return x.ravel()[keep], y.ravel()[keep]


def checked_bytes(root, source):
    snapshot = JsonSnapshot((root / source["path"]).read_bytes())
    if snapshot.digest != source["sha256"]:
        raise ValueError("input changed after verification")
    return snapshot


def cells(root, source, item, x, y):
    import numpy as np
    import rasterio
    from rasterio.enums import MaskFlags
    from rasterio.warp import transform_bounds

    props, asset = item["properties"], item["assets"]["water"]
    expected = asset["href"].replace("s3://dea-public-data/",
                                     "https://dea-public-data.s3.ap-southeast-2.amazonaws.com/")
    if (not asset["href"].startswith("s3://dea-public-data/derivative/ga_ls_wo_3/1-6-0/")
            or expected != source["url"] or props["datetime"] != source["reference_period"]
            or props["odc:dataset_version"] != "1.6.0" or props["odc:producer"] != "ga.gov.au"
            or props["proj:epsg"] != 32655 or props["gsd"] != 30
            or any(asset[k] != props[k] for k in GRID_KEYS)
            or asset["raster:bands"] != [{"nodata": 1, "data_type": "uint8", "unit": "1"}]):
        raise ValueError("mismatched DEA source")
    with (rasterio.io.MemoryFile(checked_bytes(root, source).raw) as memory,
          memory.open(driver="GTiff") as src):
        if (src.count != 1 or src.dtypes != ("uint8",) or src.nodata != 1
                or src.crs is None or src.crs.to_epsg() != 32655
                or src.mask_flag_enums != ([MaskFlags.nodata],)):
            raise ValueError("unsupported raster or mask")
        grid = {"proj:code": "EPSG:32655", "proj:shape": list(src.shape),
                "proj:transform": list(src.transform)}
        validate_grid(item, grid, transform_bounds(src.crs, "EPSG:4326", *src.bounds, densify_pts=101))
        check_grid(grid["proj:transform"])
        col = (x - int(src.transform.c) - 15) // 30
        row = (int(src.transform.f) - 15 - y) // 30
        ok = (col >= 0) & (col < src.width) & (row >= 0) & (row < src.height)
        values = np.full(x.shape, 256, dtype=np.uint16)
        if ok.any():
            rr, cc = row[ok], col[ok]
            r0, r1, c0, c1 = map(int, (rr.min(), rr.max()+1, cc.min(), cc.max()+1))
            tile = src.read(1, window=((r0, r1), (c0, c1)), masked=False)
            values[ok] = tile[rr-r0, cc-c0]
        return np.array([state(i) for i in range(257)], dtype=np.uint8)[values]


def check_rights(entries):
    for uid, entry in entries.items():
        if uid != "CC_BY_4_TERMS":
            ref = "CC_BY_4_TERMS" if uid == "DEA_WATER_PRODUCT" else "DEA_WATER_PRODUCT"
            if entry["rights"]["terms_source_id"] != ref or entry["rights"]["license"] != "CC-BY-4.0":
                raise ValueError("unreviewed terms")


def read_search(root, source, window):
    if source["url"] != search_url(window) or source["reference_period"] != interval(window):
        raise ValueError("search differs from protocol")
    return strict_json(checked_bytes(root, source))


def inspect(root):
    snapshot = JsonSnapshot((HERE / "source-lock.json").read_bytes())
    lock = strict_json(snapshot)
    spec = strict_json(checked_bytes(HERE, {"path": "protocol.json", "sha256": lock["protocol_sha256"]}))
    control = strict_json(checked_bytes(HERE, {"path": "control.json", "sha256": lock["control_sha256"]}))
    if (control["parent_sha256"] != lock["protocol_sha256"] or spec["selection_bbox_wgs84"] != BBOX
            or spec["offset_days"] != 32 or spec["timezone"] != "Australia/Brisbane"):
        raise ValueError("inconsistent protocol")
    verify_sources(lock, root)
    entries = {s["id"]: s for s in lock["sources"]}
    check_rights(entries)
    extended = read_search(root, entries["extended"], EXTENDED)
    screened(extended, EXTENDED, set())
    reports = {"source_lock_sha256": snapshot.digest, "scope": "technical_support_only"}
    reports["wider_catalogue_matched"] = len(extended["features"])
    items = {}
    for name, target, prior, protocol in (("event", "event", "comparison", spec),
                                          ("technical_control", "post", "prior", control)):
        searches, windows = [], []
        for role in (target, prior):
            window = protocol[role + "_local_inclusive"]
            search = read_search(root, entries[role], window)
            check_subset(search, extended, window)
            for feature in search["features"]:
                if feature["id"] in items:
                    raise ValueError("repeated STAC identity")
                items[feature["id"]] = feature
            searches.append(search)
            windows.append(window)
        reports[name] = pair(*searches, *windows)
    import numpy as np
    import rasterio

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", PROJ_NETWORK="OFF"):
        x, y = centres()
        for name in ("event", "technical_control"):
            results = []
            for before, after in reports[name]["pairs"]:
                a, b = (cells(root, entries[uid], items[uid], x, y) for uid in (before, after))
                bins = np.bincount(a * 5 + b, minlength=25).tolist()
                results.append({"ids": [before, after], **support(bins, len(x))})
            reports[name]["per_pair"] = results
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    try:
        print(json.dumps(inspect(parser.parse_args().source_root), indent=2, sort_keys=True, allow_nan=False))
    except (ImportError, OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        parser.exit(1, f"Jasper support refused: {error}\n")
