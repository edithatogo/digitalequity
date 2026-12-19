# SPDX-License-Identifier: Apache-2.0
"""Screen the ACCC catalogue and two historical 3G editions without exporting locations."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import stat
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_mbsp_inventory as files

BASE = (
    Path(__file__).resolve().parents[1]
    / "conductor/verification/track-07-20261219/carrier-maps"
)
LOCK = "7c44ad4024808ed7689109fbf38401f43ea584be13bd9d6ecec2062d3e08fc6a"
K = "{http://www.opengis.net/kml/2.2}"
X = "{http://www.w3.org/2001/XMLSchema}"
LAYERS = {
    "outdoor25.kml": (2025, "Outdoor"),
    "external25.kml": (2025, "Ext Ant"),
    "outdoor.kml": (2026, "Outdoor"),
    "external.kml": (2026, "Ext Ant"),
}


def require(condition):
    if not condition:
        raise ValueError("unverified historical map evidence")


def read(fd, name, entry):
    """Larger KML files need a separate cap. Authenticate the exact bytes parsed."""
    size = entry["bytes"]
    require(Path(name).name == name and 0 < size <= 30_000_000)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size == size)
        raw = stream.read(size + 1)
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == entry["sha256"])
    return raw


def inventory(resources):
    """Count catalogue entries, without equating bundled maps to individual files."""
    for key in ("id", "url", "name"):
        require(len({r[key] for r in resources if r[key]}) == len(resources))
    counts, maps = Counter(), Counter()
    for item in resources:
        kind, *detail = item["name"].split(" - ")
        kind = kind.lower()
        fmt = item["format"]
        if fmt == "PDF":
            counts["guide_or_letter"] += 1
            continue
        require(len(detail) >= 2 and re.fullmatch(r"20[0-9]{2}(?: v2)?", detail[-1]))
        year = int(detail[-1][:4])
        if kind == "mobile sites":
            require(fmt == "CSV" and len(detail) == 2)
            counts["site_files"] += 1
        elif kind == "coverage map":
            require(fmt in ("KML", "ZIP", "ZIP/KML") and len(detail) >= 4)
            counts["combined_maps"] += 1
            maps[year] += 1
        else:
            require(
                kind == "coverage maps by frequency band" and fmt in ("ZIP", "ZIP/KML")
            )
            counts["band_archives"] += 1
            maps[year] += 1
    require(maps and counts.total() == len(resources))
    return dict(
        counts,
        resources=len(resources),
        latest_year=max(maps),
        latest_map_files=maps[max(maps)],
    )


def sites(raw, year):
    rows = csv.DictReader(io.StringIO(raw.decode("latin-1"), newline=""), strict=True)
    fields = rows.fieldnames or []
    require(
        len(fields) == len(set(fields)) and {"Year", "MNO", "RFNSA ID"} <= set(fields)
    )
    bands = {f for f in fields if f.startswith(("UMTS", "WCDMA"))}
    require(bands == {2025: {"UMTS900", "UMTS2100"}, 2026: {"UMTS900"}}[year])
    ids = set()
    size = 0
    for row in rows:
        require(None not in row and None not in row.values())
        require(row["Year"] == str(year) and row["MNO"] == "Optus")
        flags = {row[k] for k in bands}
        require(flags <= {"Y", ""})
        size += 1
        if "Y" in flags:
            # Count each row once. Preserve leading zeros and the native identifier width.
            code = row["RFNSA ID"].strip()
            require(re.fullmatch(r"[0-9]{6,7}", code) and code not in ids)
            ids.add(code)
    require(size > 0)
    return {"rows": size, "three_g_rows": len(ids), "distinct_ids": len(ids)}


def check_boundary_rule(raw):
    """Read just the two cardinality rules. Do not resolve imports or validate full geometry."""
    schema = ET.fromstring(raw)
    (polygon,) = schema.findall(
        f"{X}complexType[@name='PolygonType']//{X}element[@ref='kml:innerBoundaryIs']"
    )
    (inner,) = schema.findall(f"{X}element[@name='innerBoundaryIs']")
    (ring,) = schema.findall(
        f"{X}complexType[@name='BoundaryType']/{X}sequence/{X}element[@ref='kml:LinearRing']"
    )
    require(
        polygon.get("maxOccurs") == "unbounded"
        and inner.get("type") == "kml:BoundaryType"
    )
    require(ring.get("maxOccurs", "1") == "1")


def layer(raw, year, mode):
    """Inspect grouping and metadata only. No geocoding or polygon repair."""
    root = ET.fromstring(raw)
    require(
        root.tag == K + "kml"
        and mode in {"Outdoor", "Ext Ant"}
        and year in (2025, 2026)
    )
    suffix = "Out" if mode == "Outdoor" else "Ext"
    expected = (
        f"Optus_3G_2026_{suffix}" if year == 2026 else f"Optus 3G {mode} 2025 V4-B"
    )
    (schema,) = root.findall(f".//{K}Schema")
    require(schema.get("name") == expected and schema.get("id"))
    fields = [e.get("name") for e in schema.findall(K + "SimpleField")]
    base = {"LEGEND", "THRESHOLD", "COLOR"}
    required = base | (
        {"Prediction"} if year == 2026 else {"Prediction_name", "layer", "path"}
    )
    require(len(fields) == len(required) and set(fields) == required)
    labels = set()
    marks = root.findall(f".//{K}Placemark")
    require(marks)
    counts = Counter()
    for mark in marks:
        (record,) = mark.findall(f"{K}ExtendedData/{K}SchemaData")
        require(record.get("schemaUrl") == "#" + schema.get("id"))
        entries = record.findall(K + "SimpleData")
        values = {e.get("name"): (e.text or "").strip() for e in entries}
        require(
            len(entries) == len(required)
            and set(values) == required
            and values["LEGEND"]
        )
        require(values["THRESHOLD"] == ("-103" if mode == "Outdoor" else "-111"))
        labels.add(values["LEGEND"])
        polygons = mark.findall(f".//{K}Polygon")
        require(polygons)
        counts["polygons"] += len(polygons)
        for polygon in polygons:
            (outer,) = polygon.findall(K + "outerBoundaryIs")
            require(len(outer.findall(K + "LinearRing")) == 1)
            for boundary in polygon.findall(K + "innerBoundaryIs"):
                rings = len(boundary.findall(K + "LinearRing"))
                require(rings)
                counts["inner_boundaries"] += 1
                counts["inner_rings"] += rings
                counts["multi_ring_boundaries"] += rings > 1
                counts["rings_beyond_first"] += rings - 1
    return {
        "placemarks": len(marks),
        "distinct_labels": len(labels),
        "polygons": counts["polygons"],
        "inner_boundaries": counts["inner_boundaries"],
        "inner_rings": counts["inner_rings"],
        "multi_ring_boundaries": counts["multi_ring_boundaries"],
        "rings_beyond_first": counts["rings_beyond_first"],
        "site_crosswalk": None,
        "standard_tier": False,
        "geometry_admitted": False,
    }, labels


def replay(path):
    with files._directory(BASE) as fd:
        manifest = files._parse_document(
            read(fd, "sources.json", {"bytes": 4862, "sha256": LOCK})
        )
    entries = manifest["sources"]
    with files._directory(path) as fd:
        data = {name: read(fd, name, entry) for name, entry in entries.items()}
    check_boundary_rule(data["ogckml22.xsd"])
    response = files._parse_document(data["rkr.json"])
    catalogue = response["result"]
    require(response["success"] is True and catalogue["license_id"] == "cc-by-2.5")
    resources = catalogue["resources"]
    counts = inventory(resources)
    index = {r["url"]: r for r in resources}
    for name, entry in entries.items():
        if "resource" in entry:
            r = index[entry["url"]]
            require(r["name"] == entry["resource"] and r["size"] == entry["bytes"])
            if name in LAYERS:
                year, mode = LAYERS[name]
                require(r["name"] == f"Coverage map - Optus - 3G - {mode} - {year}")
                require(r["id"] == entry["resource_id"] and r["format"] == "KML")
    frames = {str(y): sites(data[f"Optus-{y}.csv"], y) for y in (2025, 2026)}
    maps, labels = {}, {}
    for name, (year, mode) in LAYERS.items():
        maps[name], labels[year, mode] = layer(data[name], year, mode)
    return {
        "source_lock": LOCK,
        "catalogue_entries": counts,
        "site_frame": frames,
        "map_structure": maps,
        "common_labels_by_mode": {
            mode: len(labels[2025, mode] & labels[2026, mode])
            for mode in ("Outdoor", "Ext Ant")
        },
        "label_identity_stable": None,
        "site_service": None,
        "audit_comparator": None,
        "driven_road_denominator": None,
        "analytical_admission": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(
            json.dumps(replay(args.sources), sort_keys=True, indent=2, allow_nan=False)
        )
    except (ValueError, OSError, KeyError, TypeError, csv.Error, ET.ParseError):
        parser.error(
            "check the locked catalogue, historical maps and inventory editions"
        )
