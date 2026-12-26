#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write real vector tiles from six invented rectangles in the atlas test frame."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from frontier.australian_atlas import evaluate_platinum_checklist, inspect_pmtiles_header, require
from qualify_native_suite import outside_git
from source_readiness import sha256
from verify import new_output_directory, no_symlink_components, write_json

# Invented layout only. No boundaries, indices or location estimates are inferred.
CELLS = (
    ("39901", 144.05, -17.15, "observed", 0, 0.42),
    ("39902", 145.00, -17.15, "observed", 0.57, 0.78),
    ("39903", 145.64, -17.15, "suppressed", None, None),
    ("39904", 144.05, -17.68, "suppressed", None, None),
    ("39905", 145.00, -17.68, "unknown", None, None),
    ("39906", 145.64, -17.68, "low_support", 0.81, 0.76),
)
LAYER = "synthetic_areas"
ARCHIVE = "synthetic-areas.pmtiles"


def example():
    return {
        "schema_version": "0.1", "bundle_id": "synthetic-tiles-1", "country_code": "AU",
        "synthetic_demonstration": True, "data_origin": "synthetic_invented_rectangles",
        "licence_separation_enforced": True, "declared_bundle_licence": "CC BY 4.0",
        "published_state_totals": [], "records": [
            {"sa3_code": code, "sa3_name": f"Synthetic area {code}", "state": "QLD",
             "geography_type": "SA3", "value_status": status,
             "epistemic_class": status if health is None else "modelled_scenario",
             "health_deficit": health, "digital_gap": digital,
             "licence": "CC BY 4.0", "source_family": "synthetic_tile_example"}
            for code, _, _, status, health, digital in CELLS],
    }


def canonical(doc):
    return json.dumps(doc, sort_keys=True, allow_nan=False)


def features(bundle):
    """Only the declared synthetic edition may enter this writer."""
    require(canonical(bundle) == canonical(example()), "unreviewed atlas fixture")
    checklist = evaluate_platinum_checklist(bundle)
    require(checklist["platinum_ready"] and checklist["synthetic_demonstration"],
            "synthetic atlas checklist failed")
    records = []
    for row, (code, x, y, *_) in zip(bundle["records"], CELLS, strict=True):
        require(code == row["sa3_code"], "geography mismatch")
        properties = {k: row[k] for k in ("sa3_code", "state", "geography_type", "value_status",
                                          "epistemic_class", "licence", "source_family")}
        properties["synthetic"] = "yes"
        if row["value_status"] == "observed":
            for field in ("health_deficit", "digital_gap"):
                properties[field] = row[field]
        right, top = round(x + 0.41, 2), round(y + 0.32, 2)
        ring = [[x, y], [right, y], [right, top], [x, top], [x, y]]
        records.append({"type": "Feature", "properties": properties,
                        "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return {"type": "FeatureCollection", "name": LAYER, "features": records}


def gdal(*args):
    env = {**os.environ, "PROJ_NETWORK": "OFF", "GDAL_NUM_THREADS": "1",
           "GDAL_PAM_ENABLED": "NO", "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
    return subprocess.run(["ogr2ogr", *args], capture_output=True, check=True, timeout=60, env=env).stdout


def approved(doc, path):
    outside_git(no_symlink_components(path))
    expected = features(example())
    require(canonical(doc) == canonical(expected), "unexpected synthetic geometry or attributes")
    return expected


def write_archive(doc, path):
    doc = approved(doc, path)
    require(not path.exists(), "output exists")
    with TemporaryDirectory(dir=path.parent) as scratch:
        source = Path(scratch) / "areas.geojson"
        write_json(source, doc)
        gdal("-f", "PMTiles", path, source, "-nln", LAYER,
             "-dsco", "NAME=Synthetic atlas example", "-dsco", "DESCRIPTION=Invented regions only",
             "-dsco", "MINZOOM=6", "-dsco", "MAXZOOM=8", "-dsco", "BUFFER=0")


def validate_level(doc, materialised, zoom):
    """Match the projected corners to within one MVT quantisation unit."""
    expected = {r["properties"]["sa3_code"]: r for r in doc["features"]}
    require(len(materialised) == len(expected) == 6, "unexpected feature count")
    radius = 6378137
    grid = 2 * math.pi * radius / (4096 * 2**zoom)
    for row in materialised:
        actual = row["properties"]
        source = expected.pop(actual["sa3_code"], None)
        require(source is not None and actual == source["properties"], "attribute mismatch")
        geometry = row["geometry"]
        require(geometry["type"] == "MultiPolygon", "unexpected MVT geometry")
        ((ring,),) = geometry["coordinates"]
        require(len(ring) == 5 and ring[0] == ring[-1], "expected closed rectangle")
        projected = []
        for lon, lat in source["geometry"]["coordinates"][0][:-1]:
            projected.append((radius * math.radians(lon), radius * math.asinh(math.tan(math.radians(lat)))))
        # The ring can start at any corner and either winding is valid here.
        ordered = [projected, projected[::-1]]
        require(any(all(max(abs(x - u), abs(y - v)) <= grid
                        for (x, y), (u, v) in zip(ring[:-1], way[i:] + way[:i], strict=True))
                    for way in ordered for i in range(4)), "MVT ring changed")
    require(not expected, "missing area")


def readback(path, doc):
    doc = approved(doc, path)
    require(path.is_file() and sha256(path) ==
            "c6bbeed3940b8f502fae96046152514efdd2726608bfad595b85863b9c37aa2a",
            "unknown archive bytes")
    with path.open("rb") as stream:
        header = inspect_pmtiles_header(stream.read(127))
    require(header["tile_type"] == "mvt" and header["min_zoom"] == 6 and header["max_zoom"] == 8
            and header["addressed_tiles_count"] == 4
            and header["tile_data_offset"] + header["tile_data_bytes"] == path.stat().st_size,
            "unexpected archive extent")
    for zoom in (6, 7, 8):
        decoded = gdal("-f", "GeoJSON", "/vsistdout/", "-oo", f"ZOOM_LEVEL={zoom}", path, LAYER)
        validate_level(doc, json.loads(decoded)["features"], zoom)
    return header


def build(destination):
    version = gdal("--version").decode().strip()
    require(version.startswith("GDAL 3.10.3,"), "expected GDAL 3.10.3")
    outside_git(no_symlink_components(destination))
    folder = new_output_directory(ROOT, destination)
    bundle = example()
    doc = features(bundle)
    path = folder / ARCHIVE
    write_archive(doc, path)
    with TemporaryDirectory(dir=folder) as scratch:
        replay = Path(scratch) / ARCHIVE
        write_archive(doc, replay)
        require(sha256(replay) == sha256(path), "PMTiles replay differs")
    header = readback(path, doc)
    write_json(folder / "synthetic-areas.json", bundle)
    result = {"status": "passed", "archive_sha256": sha256(path), "bytes": path.stat().st_size,
              "header": header, "gdal": version, "replays": 2, "synthetic": True,
              "levels_checked": [6, 7, 8], "feature_instances": 18, "features_per_level": 6,
              "publication_authorised": False, "scientific_admission": False,
              "bundle_sha256": sha256(folder / "synthetic-areas.json")}
    write_json(folder / "receipt.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2, sort_keys=True))
