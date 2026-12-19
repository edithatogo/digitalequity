# SPDX-License-Identifier: Apache-2.0
"""Verify the frozen public national audit route plans offline. Never infer measured journeys."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_mbsp_inventory as files

PROOF = Path(__file__).resolve().parents[1] / "conductor/verification/track-07-20261219/routes"
LOCK = "d24b21c3986eb29f1c2cd235f94232bd9438a95ef792735db8da51e2ff498b57"
ITEMS = {
    "roads": ("Web Experience", "2c2a2ffb0a9d47e7b0e50590da86ee66"),
    "roads-map": ("Web Map", "06adbe6ad6f74bb9be0af805386d41f9"),
    "pilot": ("Map Service", "39c2b7ee3e164e92b6afbd3430ea36a0"),
    "main": ("Map Service", "6c099487f4f14857a5db771ca7960731"),
}
MAIN_FIELDS = ("OBJECTID", "OSM_ID", "name", "Major_Urban", "Shape_Length")
SCHEMAS = {
    "Pilot_Audit_Roads": ("OBJECTID", "Shape", "OSM_ID", "name"),
    "Year_1_Roads": MAIN_FIELDS,
    "Year_2_Roads": MAIN_FIELDS,
    "Year_3_Roads": ("OBJECTID", "osm_id", "name", "oneway", "Shape_Length"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_lock():
    with files._directory(PROOF) as fd:
        raw, _ = files._read_regular(fd, "sources.json")
    require(hashlib.sha256(raw).hexdigest() == LOCK, "unreviewed audit route manifest")
    return files._parse_document(raw)["sources"]


def read(fd, name, entry):
    """Check and parse one immutable read. Only the pinned leaf names are used."""
    require(Path(name).name == name, "unexpected source path")
    raw, _ = files._read_regular(fd, name)
    require(
        len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"],
        f"{name} differs from the reviewed edition",
    )
    return files._parse_document(raw)


def reconcile(count, response):
    """Reconcile the two all-feature queries within a single planned road layer."""
    require(
        count.keys() == {"count"} and response.keys() == {"objectIdFieldName", "objectIds"},
        "unexpected count or ID response",
    )
    keys = response["objectIds"]
    require(
        response["objectIdFieldName"] == "OBJECTID"
        and type(count["count"]) is int
        and count["count"] > 0
        and isinstance(keys, list)
        and all(type(k) is int and k > 0 for k in keys)
        and len(set(keys)) == len(keys) == count["count"],
        "incomplete or duplicate route IDs",
    )
    return len(keys)


def check_items(docs):
    for name, (kind, item) in ITEMS.items():
        meta = docs[name + "-meta.json"]
        require(
            (meta["type"], meta["id"], meta["access"]) == (kind, item, "public")
            and "Creative Commons Attribution 4.0 International" in meta["licenseInfo"],
            f"unconfirmed {name} release or terms",
        )
    app = docs["roads-items.json"]
    source = app["dataSources"]["dataSource_1"]
    require(
        (source["type"], source["itemId"]) == ("WEB_MAP", ITEMS["roads-map"][1]),
        "road viewer uses another map",
    )
    note = app["widgets"]["widget_6"]["config"]["text"]
    require(
        all(
            note.count(word) == 1
            for word in (
                "de-scoped",
                "replacements",
                "last published 12 November 2025",
                "as at 31 January 2025",
            )
        ),
        "planning map context changed",
    )


def wgs84(crs):
    return crs["wkid"] == crs["latestWkid"] == 4326


def service_counts(docs, prefix, names):
    item = docs[prefix + "-meta.json"]
    service = docs[prefix + "-service.json"]
    matched = [v for v in docs["roads-map.json"]["operationalLayers"] if v.get("itemId") == item["id"]]
    require(
        len(matched) == 1
        and matched[0]["url"] == item["url"]
        and service["serviceItemId"] == item["id"]
        and service["units"] == "esriDecimalDegrees"
        and wgs84(service["spatialReference"])
        and service["tables"] == [],
        f"ambiguous {prefix} service or units",
    )
    expected = list(enumerate(names))
    require(
        all(type(v["id"]) is int and v["geometryType"] == "esriGeometryPolyline" for v in service["layers"])
        and sorted((v["id"], v["name"]) for v in service["layers"]) == expected,
        f"changed {prefix} layer catalogue",
    )
    result = {}
    for number, name in expected:
        key = prefix + str(number)
        layer = docs[key + ".json"]
        require(
            layer["serviceItemId"] == item["id"]
            and type(layer["id"]) is int
            and layer["id"] == number
            and layer["name"] == name
            and layer["type"] == "Feature Layer"
            and layer["geometryType"] == "esriGeometryPolyline"
            and layer["relationships"] == []
            and wgs84(layer["extent"]["spatialReference"])
            and wgs84(layer["sourceSpatialReference"])
            and wgs84(layer["spatialReference"])
            and tuple(field["name"] for field in layer["fields"]) == SCHEMAS[name]
            and layer["fields"][0]["type"] == "esriFieldTypeOID",
            f"unreviewed {name} structure",
        )
        result[name] = reconcile(docs[key + "-count.json"], docs[key + "-ids.json"])
    return result


def replay(root):
    lock = source_lock()
    with files._directory(root) as fd:
        docs = {name: read(fd, name, entry) for name, entry in lock.items()}
    check_items(docs)
    counts = service_counts(docs, "pilot", ["Pilot_Audit_Roads"])
    counts.update(service_counts(docs, "main", ["Year_1_Roads", "Year_2_Roads", "Year_3_Roads"]))
    return {
        "scope": "planned_route_inventory_only",
        "manifest_sha256": LOCK,
        "layer_feature_counts": counts,
        "planning_map_coverage_as_of": "2025-01-31",
        "september_case_comparator": None,
        "survey_denominator": None,
        "surveyed_metres": None,
        "carrier_tiers_admitted": False,
        "absent_tier": "unknown",
        "analytical_admission": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.sources), indent=2, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
