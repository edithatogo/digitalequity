# SPDX-License-Identifier: Apache-2.0
"""Validate the regional ABS crosswalk and its 2021 polygon support, offline."""

import csv
import gzip
import hashlib
import io
import itertools
import math
import re
import zipfile
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

import coastal_support
import national_geography as geography
from dea_water import JsonSnapshot
from qld_snapshots import HERE, inventory, snapshot
from source_readiness import strict_json

FOLDER = HERE / "support"
TRACK07 = HERE.parent / "continuation-20261218/sources"
LOCK = "42f186369edbfcbfbc68c6f4344a8b0e531fca430f32d0c5d967e76edea93c77"
ISLANDS = "315011402"
HEADER = (
    "mb_code_2021,mb_category,sa1_code_2021,sa2_code_2021,sa3_code_2021,state_code_2021,"
    "published_area_sqkm,persons_2021,dwellings_2021,support,count_status,dwelling_status"
)
TOTAL = "sa3_code_2021,mesh_block_count,persons_2021,dwellings_2021"
FIELDS = [
    "MB_CODE21",
    "MB_CAT21",
    "SA1_CODE21",
    "SA2_CODE21",
    "SA2_NAME21",
    "SA3_CODE21",
    "STE_CODE21",
    "AREASQKM21",
]


@dataclass(frozen=True)
class Block:
    code: str
    kind: str
    sa1: str
    sa2: str
    sa3: str
    area: Decimal
    persons: int
    dwellings: int


@dataclass(frozen=True)
class Feature:
    bounds: tuple
    rings: tuple
    valid: bool
    shells: int


def check_bytes(data, entry):
    if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("source or decoded crosswalk differs from accepted edition")


def frozen(path, expected):
    item = JsonSnapshot(path.read_bytes())
    if item.digest != expected:
        raise ValueError("unreviewed protocol or receipt: " + path.name)
    return strict_json(item)


def csv_rows(raw, header):
    reader = csv.reader(io.StringIO(raw.decode("utf-8")), strict=True)
    if next(reader, None) != header.split(","):
        raise ValueError("unexpected ABS header")
    return reader


def count(value):
    if not re.fullmatch(r"0|[1-9][0-9]*", value):
        raise ValueError("missing or invalid published count")
    return int(value)


def crosswalk(raw, allowed):
    blocks = {}
    for code, kind, sa1, sa2, sa3, state, area, persons, dwellings, mode, p, d in csv_rows(raw, HEADER):
        if (
            code in blocks
            or state != "3"
            or not re.fullmatch(r"3[0-9]{10}", code)
            or not re.fullmatch(r"3[0-9]{10}", sa1)
            or not re.fullmatch(r"3[0-9]{8}", sa2)
            or sa3 not in allowed
            or kind not in geography.ORDINARY
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", area)
            or Decimal(area) <= 0
            or mode != "spatial"
            or p != "observed_perturbed"
            or d != p
        ):
            raise ValueError("unexpected geographic, count or duplicate support")
        blocks[code] = Block(code, kind, sa1, sa2, sa3, Decimal(area), count(persons), count(dwellings))
    if not blocks or {b.sa3 for b in blocks.values()} != set(allowed):
        raise ValueError("incomplete FNQ release")
    return [blocks[c] for c in sorted(blocks)]


def check_totals(blocks, raw):
    expected = {}
    for code, n, p, d in csv_rows(raw, TOTAL):
        if code in expected:
            raise ValueError("duplicate SA3 total")
        expected[code] = (count(n), count(p), count(d))
    actual = Counter(b.sa3 for b in blocks)
    totals = {
        c: (n, sum(b.persons for b in blocks if b.sa3 == c), sum(b.dwellings for b in blocks if b.sa3 == c))
        for c, n in actual.items()
    }
    if totals != expected:
        raise ValueError("SA3 totals disagree")


def check_record(row, b):
    code, kind, sa1, sa2, name, sa3, state, area = row
    if (
        (code, kind, sa1, sa2, sa3, state) != (b.code, b.kind, b.sa1, b.sa2, b.sa3, "3")
        or (sa2 == ISLANDS) != (name == "Torres Strait Islands")
        or type(area) not in (float, int)
        or Decimal(str(area)) != b.area
    ):
        raise ValueError("native ABS record differs from the crosswalk")


def feature(shape):
    if shape.shapeType != 5 or not shape.points or not shape.parts or shape.parts[0] != 0:
        raise ValueError("unusable ABS polygon")
    x, y = zip(*shape.points)
    bounds = min(x), min(y), max(x), max(y)
    if (
        tuple(shape.bbox) != bounds
        or not all(math.isfinite(v) for v in x + y)
        or not (137 <= bounds[0] < bounds[2] <= 156 and -30 <= bounds[1] < bounds[3] <= -8)
    ):
        raise ValueError("untrusted Mesh Block bounds")
    indices = [*shape.parts, len(shape.points)]
    if any(b <= a for a, b in itertools.pairwise(indices)):
        raise ValueError("invalid part ordering")
    rings = tuple(shape.points[a:b] for a, b in itertools.pairwise(indices))
    try:
        _, shells, _ = coastal_support.validate_rings(rings, esri=True)
    except ValueError:
        # No repair. Any square touched by the envelope is also withheld.
        return Feature(bounds, (), False, 0)
    return Feature(bounds, rings, True, shells)


def polygons(raw, blocks):
    import shapefile

    stem = "MB_2021_AUST_GDA2020"
    native = {b.code: b for b in blocks}
    areas = {b.sa3 for b in blocks}
    found = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        expected = {stem + ext for ext in (".prj", ".shp", ".shx", ".dbf", ".xml")}
        if (
            len(archive.namelist()) != 5
            or set(archive.namelist()) != expected
            or archive.read(stem + ".prj").decode().strip() != geography.PROJECTION
        ):
            raise ValueError("unreviewed boundary archive or datum")
        with (
            archive.open(stem + ".dbf") as db,
            archive.open(stem + ".shp") as shp,
            archive.open(stem + ".shx") as shx,
            shapefile.Reader(shp=shp, dbf=db, shx=shx) as reader,
        ):
            if reader.shapeType != 5 or reader.numRecords != reader.numShapes:
                raise ValueError("nonpolygon or inconsistent shape index")
            geography.check_fields([f[0] for f in reader.fields[1:]], FIELDS)
            for row in reader.iterRecords(fields=FIELDS):
                code = row[0]
                if row[5] not in areas and code not in native:
                    continue
                if code not in native or code in found:
                    raise ValueError("unexpected or duplicate FNQ Mesh Block")
                check_record(row, native[code])
                shape = reader.shape(row.oid)
                if shape.oid != row.oid:
                    raise ValueError("polygon record mismatch")
                found[code] = feature(shape)
    if found.keys() != native.keys():
        raise ValueError("missing FNQ polygon")
    return [found[b.code] for b in blocks]


def extent(bounds, bbox):
    # These envelopes classify potential truncation only. The generous
    # 0.001-degree margin exceeds one sample spacing at FNQ latitudes.
    x, y, u, v = bounds
    w, s, e, n = bbox
    guard = 0.001
    if u < w - guard or x > e + guard or v < s - guard or y > n + guard:
        return "outside"
    if x > w + guard and y > s + guard and u < e - guard and v < n - guard:
        return "internal"
    return "possible_clip"


def load(root):
    lock, entries = inventory(root, "support", LOCK, FOLDER)
    plan = frozen(FOLDER / "protocol.json", lock["protocol_sha256"])
    refs = plan["sources"]
    prior = frozen(TRACK07 / "track07-geography-fnq.json", refs["track07_geography_fnq_sha256"])
    hub = frozen(TRACK07 / "track07-public-releases.json", refs["track07_public_releases_sha256"])[
        "releases"
    ]["abs"]
    if (
        prior["status"] != "passed"
        or prior["scope"] != "fnq"
        or prior["boundary_crs"] != "EPSG:7844"
        or hub["revision"] != refs["hub_revision"]
        or hub["visibility"] != "public"
        or hub["license"] != "cc-by-4.0"
    ):
        raise ValueError("unqualified regional reference")
    outputs = {s["path"]: s for s in prior["outputs"]}
    original = {s["path"]: s for s in prior["sources"]}
    for k in ("geometry", "counts_check", "totals", "crosswalk", "hub_card", "hub_terms"):
        entry = entries[k]
        if k in ("geometry", "counts_check"):
            reviewed = original[entry["path"]]
        else:
            (reviewed,) = [
                s for s in hub["files"] if entry["url"].endswith("/" + hub["revision"] + "/" + s["path"])
            ]
        if any(entry[tag] != reviewed[tag] for tag in ("sha256", "bytes")):
            raise ValueError("geographic source changed")
    decoded = gzip.decompress(snapshot(root, entries["crosswalk"]))
    check_bytes(decoded, outputs[geography.OUTPUT_NAMES[0]])
    totals = snapshot(root, entries["totals"])
    check_bytes(totals, outputs[geography.OUTPUT_NAMES[1]])
    pop = plan["population"]
    blocks = crosswalk(decoded, pop["sa3"])
    check_totals(blocks, totals)
    if (
        pop["sa3"] != prior["fnq_sa3_codes"]
        or prior["regional_baseline"] != geography.FNQ_EXPECTED
        or len(blocks) != pop["mesh_blocks"]
        or sum(b.persons for b in blocks) != pop["published_persons"]
        or not any(b.sa2 == ISLANDS for b in blocks)
    ):
        raise ValueError("unreconciled regional denominator")
    return blocks, polygons(snapshot(root, entries["geometry"]), blocks), refs
