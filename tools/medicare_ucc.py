#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Capture the dated Medicare UCC point inventory or verify a local copy offline.

Only acquire performs network requests. The service-specific terms support
research reuse of this layer. Never request name, address or contact fields.
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import build_opener, Request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.acquire_mbsp_inventory import _NoRedirects
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import MAX_BYTES, checked_read, digest, document, json_bytes

ITEM = "4dd0e3190b4c48e9a9c3df93d2b06525"
BASE = ("https://services5.arcgis.com/OvOcYIrJnM97ABBA/ArcGIS/rest/services/"
        "Medicare_Urgent_Care_Clinics/FeatureServer")
ORG = "Department of Health, Disability and Ageing"
LICENCE = "<p>Creative Commons Attribution (CC BY) 4.0 International</p>"
LAYER = "MUCC_WEBSERVICE_AUST"
FIELDS = {"OBJECTID": "esriFieldTypeOID", "State": "esriFieldTypeString"}
CRS = {"wkid": 7844, "latestWkid": 7844}
# These are the query response fields, distinct from the broader layer metadata.
QUERY_METADATA = {
    "objectIdFieldName": "OBJECTID", "globalIdFieldName": "",
    "uniqueIdField": {"name": "OBJECTID", "isSystemMaintained": True},
    "geometryType": "esriGeometryPoint", "spatialReference": CRS,
    "fields": [
        {"name": "OBJECTID", "alias": "OBJECTID", "type": FIELDS["OBJECTID"],
         "sqlType": "sqlTypeOther", "domain": None, "defaultValue": None},
        {"name": "State", "alias": "State", "type": FIELDS["State"], "length": 3,
         "sqlType": "sqlTypeOther", "domain": None, "defaultValue": None},
    ],
}


class Refusal(ValueError):
    """Only static qualification failures may be shown in CLI diagnostics."""


def requests():
    urls = {"terms": f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}?f=json",
            "service": BASE + "?f=json", "layer": BASE + "/0?f=json"}
    for key, where in (("qld", "State='QLD'"), ("national", "1=1")):
        for suffix, params in (("_count", {"returnCountOnly": "true"}),
                               ("_ids", {"returnIdsOnly": "true"}),
                               ("", {"outFields": "OBJECTID,State", "returnGeometry": "true",
                                     "outSR": "7844", "orderByFields": "OBJECTID"})):
            urls[key + suffix] = BASE + "/0/query?" + urlencode({"where": where, **params, "f": "json"})
    for key in ("qld", "qld_ids", "qld_count", "layer", "terms"):
        urls[key + "_after"] = urls[key]
    return urls


def timestamp(ms):
    if type(ms) is not int or ms <= 0:
        raise Refusal("missing version timestamp")
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def check_terms(item):
    if (item["id"] != ITEM or item["access"] != "public" or item["licenseInfo"] != LICENCE
            or item["title"] != "Medicare Urgent Care Clinics" or item["accessInformation"] != ORG
            or item["url"].lower() != BASE.lower()):
        raise Refusal("unrecognised item, publisher or reuse terms")


def check_count(response):
    if set(response) != {"count"} or type(response["count"]) is not int or response["count"] <= 0:
        raise Refusal("unexpected count response")
    return response["count"]


def check_ids(response):
    if (set(response) != {"objectIdFieldName", "objectIds"}
            or response["objectIdFieldName"] != "OBJECTID"
            or not isinstance(response["objectIds"], list)
            or not all(type(i) is int and i > 0 for i in response["objectIds"])):
        raise Refusal("unexpected identifier response")
    return response["objectIds"]


def points(response):
    metadata = {k: v for k, v in response.items() if k != "features"}
    if (metadata != QUERY_METADATA or metadata["uniqueIdField"]["isSystemMaintained"] is not True
            or not isinstance(response.get("features"), list)):
        raise Refusal("unexpected feature envelope, fields or geometry")
    result = {}
    for site in response["features"]:
        attrs, point = site["attributes"], site["geometry"]
        if set(site) != {"attributes", "geometry"} or set(attrs) != FIELDS.keys() or set(point) != {"x", "y"}:
            raise Refusal("unexpected point attributes or dimensions")
        oid, state, x, y = attrs["OBJECTID"], attrs["State"], point["x"], point["y"]
        if (type(oid) is not int or oid <= 0 or oid in result
                or state not in ("ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA")
                or not all(type(v) in (float, int) and math.isfinite(v) for v in (x, y))
                or not (110 <= x <= 155 and -45 <= y <= -9)
                or (state == "QLD" and not (137 <= x <= 155 and -30 <= y <= -9))):
            raise Refusal("invalid record identity, state or coordinates")
        result[oid] = (state, x, y)
    return result


def inventory(data, scope, maximum, suffix=""):
    count = check_count(data[scope + "_count" + suffix])
    ids = check_ids(data[scope + "_ids" + suffix])
    records = points(data[scope + suffix])
    if count > maximum or len(records) != count or len(ids) != count or records.keys() != set(ids):
        raise Refusal("count and exact identifier membership disagree")
    return records


def validate(data):
    if set(data) != set(requests()) or any("error" in d or d.get("exceededTransferLimit") for d in data.values()):
        raise Refusal("incomplete service responses")
    terms, service, layer = data["terms"], data["service"], data["layer"]
    check_terms(terms)
    if (terms != data["terms_after"] or layer != data["layer_after"]
            or service["serviceItemId"] != ITEM or layer["serviceItemId"] != ITEM
            or service["copyrightText"] != ORG or layer["copyrightText"] != ORG
            or not service["serviceDescription"].endswith("This dataset was published July 2026.")
            or [(s["id"], s["name"]) for s in service["layers"]] != [(0, LAYER)]
            or layer["id"] != 0 or layer["name"] != LAYER or layer["objectIdField"] != "OBJECTID"
            or layer["geometryType"] != "esriGeometryPoint" or layer["hasZ"] or layer["hasM"]
            or layer["spatialReference"] != CRS or type(layer["maxRecordCount"]) is not int
            or not FIELDS.items() <= {(f["name"], f["type"]) for f in layer["fields"]}):
        raise Refusal("publisher, release, schema or version changed")
    qld = inventory(data, "qld", layer["maxRecordCount"])
    national = inventory(data, "national", layer["maxRecordCount"])
    if (qld != inventory(data, "qld", layer["maxRecordCount"], "_after")
            or qld != {i: r for i, r in national.items() if r[0] == "QLD"}):
        raise Refusal("Queensland membership or coordinates disagree")
    return {"publisher_release_month": "2026-07",
            "layer_data_last_edit_utc": timestamp(layer["editingInfo"]["dataLastEditDate"]),
            "item_modified_utc": timestamp(terms["modified"]),
            "qld_records": len(qld), "national_records": len(national),
            "distinct_qld_points": len(set(qld.values())), "native_crs": "EPSG:7844",
            "stable_qld_subset_within_layer": True, "operational_status_established": False}


def fetch(key, url):
    if requests().get(key) != url:
        raise Refusal("unexpected source URL")
    request = Request(url, headers={"User-Agent": "digitalequity-ucc-qualification/1.0"})
    with build_opener(_NoRedirects()).open(request, timeout=30) as response:
        if response.status != 200 or response.geturl() != url:
            raise Refusal("unexpected source response")
        return response.read(MAX_BYTES + 1)


def review_note(summary, hashes):
    """Record the bounded checks separately from the publisher bytes."""
    return {"basis": "Source-specific checks only. Independent review pending.",
            "source_sha256": hashes, "checks": summary,
            "analytical_rights": "The public item explicitly assigns CC BY 4.0 to this service.",
            "attribution": ORG + ", Medicare Urgent Care Clinics. Queensland field selection.",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
            "native_geography": "Publisher State field and native GDA2020 point coordinates.",
            "identity": "Record identifiers are local to the layer. Persistent premises IDs unavailable.",
            "currency": "Publication and edit dates do not establish site opening or closure.",
            "capability": "Programme descriptions do not verify site services or hours.",
            "completeness": "Stable Queensland subset of this programme, wider sector coverage unknown."}


def dossier(hashes, sizes, captured):
    sources = []
    for key, url in {**requests(), "review": "local:review.json"}.items():
        local = key == "review"
        sources.append({
            "id": key, "path": key + ".json", "url": url,
            "bytes": sizes[key], "sha256": hashes[key], "retrieved_or_generated_utc": captured[key],
            "reference_period": "July 2026 publication, service dates unavailable",
            "native_support": "Medicare UCC programme, State and EPSG:7844 points",
            "attribution": "Local source qualification" if local else ORG,
            "rights": {"license": "internal assessment" if local else "CC-BY-4.0",
                       "local_research_use": "permitted", "terms_source_id": "review" if local else "terms",
                       "redistribution": "not_assessed" if local else "permitted_with_conditions"}})
    gates = {key: {"status": "insufficient"} for key in ("identity", "currency", "capability", "completeness")}
    for key in ("analytical_rights", "native_geography"):
        gates[key] = {"status": "passed", "evidence_ids": ["review"]}
    return {"schema_version": "1.0.0", "family": "urgent_care", "candidate_id": "MEDICARE_UCC_QLD_202607",
            "scope": "Queensland Medicare UCC programme points for the urgent-care atlas",
            "gates": gates, "data_source_id": "qld",
            "source_lock": {"schema_version": "1.0.0", "sources": sources}}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def capture(root, read=fetch, clock=utc_now):
    if root.resolve().is_relative_to(ROOT):
        raise Refusal("use a fresh destination outside the repository")
    root.mkdir(parents=True, exist_ok=False)
    raw, data, captured = {}, {}, {}
    for key, url in requests().items():
        body = read(key, url)
        obj = document(body)
        if key in ("terms", "terms_after"):
            check_terms(obj)
        elif key.removesuffix("_after").endswith("_count"):
            check_count(obj)
        elif key.removesuffix("_after").endswith("_ids"):
            check_ids(obj)
        elif key in ("qld", "qld_after", "national"):
            points(obj)
        captured[key] = clock()
        raw[key], data[key] = body, obj
    note = review_note(validate(data), {k: digest(v) for k, v in raw.items()})
    raw["review"] = json_bytes(note)
    captured["review"] = clock()
    raw["dossier"] = json_bytes(dossier({k: digest(v) for k, v in raw.items()},
                                         {k: len(v) for k, v in raw.items()}, captured))
    for key, body in raw.items():
        with (root / (key + ".json")).open("xb") as stream:
            stream.write(body)
    return verify(root, digest(raw["dossier"]))


def verify(root, expected):
    record = document(checked_read(root / "dossier.json", expected))
    entries = record["source_lock"]["sources"]
    hashes = {entry["id"]: entry["sha256"] for entry in entries}
    sizes = {entry["id"]: entry["bytes"] for entry in entries}
    times = {entry["id"]: entry["retrieved_or_generated_utc"] for entry in entries}
    if record != dossier(hashes, sizes, times):
        raise Refusal("changed source URLs, review or atlas gate declarations")
    data = {k: document(checked_read(root / (k + ".json"), hashes[k])) for k in requests()}
    summary = validate(data)
    instants = [datetime.fromisoformat(t) for t in times.values()]
    layer_edit = datetime.fromisoformat(summary["layer_data_last_edit_utc"])
    if (any(t.utcoffset() != timedelta(0) for t in instants) or instants != sorted(instants)
            or datetime.fromisoformat(summary["item_modified_utc"]) > instants[0]
            or layer_edit > datetime.fromisoformat(times["layer"])):
        raise Refusal("capture dates are inconsistent with publisher metadata")
    note = review_note(summary, {k: hashes[k] for k in requests()})
    if checked_read(root / "review.json", hashes["review"]) != json_bytes(note):
        raise Refusal("review does not reproduce from original bytes")
    atlas = evaluate(record, root)
    return {"dossier_sha256": expected, "summary": summary, "atlas": atlas}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    subs = parser.add_subparsers(dest="action", required=True)
    acquire = subs.add_parser("acquire")
    acquire.add_argument("--directory", type=Path, required=True)
    replay = subs.add_parser("verify")
    replay.add_argument("--directory", type=Path, required=True)
    replay.add_argument("--offline", action="store_true", required=True)
    replay.add_argument("--dossier-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.action == "acquire":
            result = capture(args.directory)
        else:
            result = verify(args.directory, args.dossier_sha256)
    except Refusal as exc:
        parser.error(str(exc))
    except (ValueError, KeyError, OSError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        parser.error(f"source qualification failed ({type(exc).__name__})")
    print(json.dumps(result, allow_nan=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
