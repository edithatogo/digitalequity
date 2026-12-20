"""Offline single-scene DEA Landsat water qualification. No flood inference."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import strict_json, verify_sources


LOCK = (Path(__file__).resolve().parents[1] /
        "conductor/verification/continuation-20261218/hazards/dea-lock.json")
ITEM = "c53e82bb-768d-5ad8-93ed-fcfb46a9a2c2"
ASSET = ("s3://dea-public-data/derivative/ga_ls_wo_3/1-6-0/095/072/2024/07/17/"
         "ga_ls_wo_3_095072_2024-07-17_final_water.tif")
GRID_KEYS = ("proj:code", "proj:shape", "proj:transform")
TIMES = ("start_datetime", "datetime", "end_datetime", "created")


@dataclass(frozen=True)
class JsonSnapshot:
    """One immutable read for both SHA-256 and the shared strict JSON reader."""

    raw: bytes

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.raw).hexdigest()

    def read_text(self) -> str:
        return self.raw.decode("utf-8")


def partition(bins: list[int], total: int) -> dict:
    """Mutually exclusive support including combinations of WOFL flags."""
    if (type(total) is not int or total <= 0 or len(bins) != 256
            or any(type(n) is not int or n < 0 for n in bins) or sum(bins) != total):
        raise ValueError("incomplete or invalid uint8 histogram")
    # Bit zero takes precedence over other quality flags. Wet alone is 128.
    dry, wet, nodata = bins[0], bins[128], sum(bins[1::2])
    valid = dry + wet
    uncertain = total - valid - nodata
    support = ("no_valid_observation" if not valid else "all_valid_wet" if not dry
               else "all_valid_dry" if not wet else "mixed")
    return {
        "counts": dict(dry=dry, wet=wet, nodata=nodata, uncertain=uncertain),
        "pixels": total, "valid": valid, "support": support,
        "wet_fraction_of_valid": wet / valid if valid else None,
        "unknown_fraction": (nodata + uncertain) / total,
        "population_exposed": None, "flood_event": None, "outage": None,
        "reliability": None, "population_support": "not_joined_including_islands",
    }


def validate_item(item: dict) -> None:
    props, band = item["properties"], item["assets"]["water"]
    required = {"odc:product": "ga_ls_wo_3", "odc:producer": "ga.gov.au",
                "odc:dataset_version": "1.6.0", "dea:dataset_maturity": "final",
                "landsat:collection_category": "T1", "gsd": 30,
                "proj:epsg": 32655, "proj:code": "EPSG:32655"}
    if (item["id"] != ITEM or item["type"] != "Feature" or item["collection"] != "ga_ls_wo_3"
            or any(props.get(k) != v for k, v in required.items())
            or band["href"] != ASSET or band["roles"] != ["data"]
            or band["raster:bands"] != [{"nodata": 1, "data_type": "uint8", "unit": "1"}]):
        raise ValueError("wrong DEA release, quality tier or water band")
    if not all(isinstance(props[k], str) and props[k].endswith("Z") for k in TIMES):
        raise ValueError("UTC observation times required")
    start, observed, end, created = (datetime.fromisoformat(props[k]) for k in TIMES)
    if not start <= observed <= end <= created or observed.date().isoformat() != "2024-07-17":
        raise ValueError("invalid scene chronology")
    height, width = props["proj:shape"]
    affine = props["proj:transform"]
    if (any(type(n) is not int or n <= 0 for n in (height, width))
            or len(affine) != 9 or not all(math.isfinite(n) for n in affine)
            or affine != [30, 0, affine[2], 0, -30, affine[5], 0, 0, 1]
            or any(props[k] != band[k] for k in GRID_KEYS)):
        raise ValueError("unsupported or inconsistent grid")
    west, south, east, north = item["bbox"]
    # A selection check only. The rectangle is not a land or regional mask.
    if not (-180 <= west < 145.75 < east <= 180 and -90 <= south < -16.92 < north <= 90):
        raise ValueError("scene bounds do not span Cairns selection point")


def validate_grid(item: dict, grid: dict, bounds: list[float]) -> None:
    if any(item["properties"][k] != grid[k] for k in GRID_KEYS):
        raise ValueError("GeoTIFF grid differs from STAC")
    left, bottom, right, top = bounds
    west, south, east, north = item["bbox"]
    if not (-180 <= left <= west < east <= right <= 180
            and -90 <= bottom <= south < north <= top <= 90):
        raise ValueError("STAC footprint bounds outside transformed raster envelope")


def read_band(data: bytes, item: dict) -> dict:
    # Only the optional native replay needs geospatial dependencies.
    import numpy as np
    import rasterio
    from rasterio.enums import MaskFlags
    from rasterio.warp import transform_bounds

    with (rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", PROJ_NETWORK="OFF"),
          rasterio.io.MemoryFile(data) as memory, memory.open(driver="GTiff") as src):
        if (src.driver != "GTiff" or src.count != 1 or src.dtypes != ("uint8",)
                or src.crs is None or src.nodata != 1
                or src.mask_flag_enums != ([MaskFlags.nodata],)):
            raise ValueError("unsupported native water band or mask")
        grid = {"proj:code": f"EPSG:{src.crs.to_epsg()}", "proj:shape": list(src.shape),
                "proj:transform": list(src.transform)}
        bounds = list(transform_bounds(src.crs, "EPSG:4326", *src.bounds, densify_pts=101))
        validate_grid(item, grid, bounds)
        bins = np.zeros(256, dtype=np.int64)
        for _, window in src.block_windows(1):
            values = src.read(1, window=window, masked=False)
            bins += np.bincount(values.ravel(), minlength=256)
        return {"grid": grid, "raster_bounds_wgs84": bounds,
                "profile": partition(bins.tolist(), src.width * src.height),
                "runtime": {"python": sys.version.split()[0], "numpy": np.__version__,
                            "rasterio": rasterio.__version__, "gdal": rasterio.__gdal_version__,
                            "proj": rasterio.__proj_version__}}


def validate_lock(lock: dict) -> dict:
    entries = {s["id"]: s for s in lock["sources"]}
    terms = {"DEA_WATER_LANDSAT": "DEA_WATER_PRODUCT", "DEA_WATER_ITEM": "DEA_WATER_PRODUCT",
             "DEA_WATER_PRODUCT": "CC_BY_4_TERMS", "CC_BY_4_TERMS": "CC_BY_4_TERMS"}
    if set(entries) != set(terms) or len(lock["sources"]) != len(terms):
        raise ValueError("incomplete DEA evidence")
    for key, entry in entries.items():
        rights = entry["rights"]
        if (rights["local_research_use"] != "permitted" or rights["terms_source_id"] != terms[key]
                or (key != "CC_BY_4_TERMS" and rights["license"] != "CC-BY-4.0")):
            raise ValueError("unreviewed DEA terms or local access")
    return entries


def inspect(root: Path) -> dict:
    snapshot = JsonSnapshot(LOCK.read_bytes())
    lock = strict_json(snapshot)
    entries = validate_lock(lock)
    verified = verify_sources(lock, root)
    scene, metadata = entries["DEA_WATER_LANDSAT"], entries["DEA_WATER_ITEM"]
    item_snapshot = JsonSnapshot((root / metadata["path"]).read_bytes())
    if item_snapshot.digest != metadata["sha256"]:
        raise ValueError("metadata bytes changed after admission")
    item = strict_json(item_snapshot)
    validate_item(item)
    if (scene["url"] != ASSET.replace("s3://dea-public-data/",
                                      "https://dea-public-data.s3.ap-southeast-2.amazonaws.com/")
            or metadata["url"] != "https://explorer.dea.ga.gov.au/stac/collections/ga_ls_wo_3/items/" + ITEM
            or item["properties"]["datetime"] != scene["reference_period"]
            or metadata["reference_period"] != scene["reference_period"]):
        raise ValueError("source lock differs from reviewed observation")
    data = (root / scene["path"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != scene["sha256"]:
        raise ValueError("water bytes changed after admission")
    return {"schema_version": "1.0.0", "scope": "single_scene_water_quality_only",
            "source_lock_sha256": snapshot.digest, "sources": verified,
            "item": ITEM, "times": {k: item["properties"][k] for k in TIMES},
            "footprint_bounds_wgs84": item["bbox"], **read_band(data, item)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    try:
        print(json.dumps(inspect(parser.parse_args().source_root),
                         indent=2, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, ImportError, TypeError, KeyError, RuntimeError) as error:
        parser.exit(1, f"DEA water qualification refused: {error}\n")
