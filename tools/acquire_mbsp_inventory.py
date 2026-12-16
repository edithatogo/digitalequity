#!/usr/bin/env python3
"""Acquire the current Queensland MBSP funded-site inventory outside analysis.

This explicitly online preparation tool uses only the fixed official layer and
its exact item information. Count, object-ID and funded-site membership must
agree before and after a sorted geometry query. All original response bytes are
retained with hashes and UTC retrieval times. A fresh output directory is
required outside this repository; invalid acquisition publishes no success.

The result is a programme inventory, not a complete mobile-network history.
Site_Status and Completion_Date remain original source attributes and do not
establish commissioning, first service, treatment or untreated control areas.
Native offline import, spatial assignment and analytical admission are separate.

Example: python tools/acquire_mbsp_inventory.py --output /tmp/mbsp-inventory
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import datetime
import hashlib
import html
import json
import math
from pathlib import Path
import re
import shutil
import sys
import urllib.parse
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
LAYER_URL = (
    "https://spatial.infrastructure.gov.au/server/rest/services/"
    "Mobile_Black_Spot_Program_Funded/MapServer/1"
)
MAX_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 2000
SELECTION = "State='QLD'"
IDENTITY_FIELDS = ("OBJECTID", "MBSP_ID", "State")
SOURCE_FIELDS = IDENTITY_FIELDS + (
    "Round", "Location", "Grantee", "Site_Status", "Completion_Date",
)


def _query(**parameters: str) -> str:
    values = {"where": SELECTION, **parameters, "f": "json"}
    return LAYER_URL + "/query?" + urllib.parse.urlencode(values)


COUNT_URL = _query(returnCountOnly="true")
IDS_URL = _query(returnIdsOnly="true")
INDEX_URL = _query(
    outFields=",".join(IDENTITY_FIELDS), returnGeometry="false",
    orderByFields="MBSP_ID,OBJECTID", resultRecordCount=str(MAX_RECORDS),
)
FEATURES_URL = _query(
    outFields="*", returnGeometry="true", outSR="4326",
    orderByFields="MBSP_ID,OBJECTID", resultRecordCount=str(MAX_RECORDS),
)
REQUESTS = (
    ("layer", LAYER_URL + "?f=json"),
    ("terms", LAYER_URL + "/iteminfo?f=json"),
    ("count_before", COUNT_URL), ("ids_before", IDS_URL),
    ("index_before", INDEX_URL), ("features", FEATURES_URL),
    ("index_after", INDEX_URL), ("ids_after", IDS_URL),
    ("count_after", COUNT_URL),
)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, url):
        raise ValueError("official MBSP endpoint redirected; review required")


def _fetch(url: str) -> bytes:
    if url not in {value for _, value in REQUESTS}:
        raise ValueError("URL is not a fixed official MBSP request")
    opener = urllib.request.build_opener(_NoRedirects())
    request = urllib.request.Request(
        url, headers={"User-Agent": "digitalequity-mbsp-acquisition/1.0"},
    )
    with opener.open(request, timeout=30) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError("unexpected official MBSP response")
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("source response exceeds byte bound")
    return raw


def _unique_object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValueError("non-finite JSON number: " + value)


def _document(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("source response exceeds byte bound or is empty")
    value = json.loads(raw, object_pairs_hook=_unique_object,
                       parse_constant=_nonfinite)
    return _source_document(value)


def _source_document(value: object) -> dict:
    """Check a decoded source envelope without changing its values."""
    if not isinstance(value, dict):
        raise ValueError("source response must be a JSON object")
    if "error" in value:
        raise ValueError("ArcGIS error response is not an inventory")
    if value.get("exceededTransferLimit") not in (None, False):
        raise ValueError("ArcGIS transfer limit prevents complete acquisition")
    return value


def _crs(value: object) -> None:
    if (not isinstance(value, dict) or value.get("wkid") != 4326
            or value.get("latestWkid", 4326) != 4326
            or any(key in value
                   for key in ("wkt", "vcsWkid", "latestVcsWkid"))):
        raise ValueError("unsupported source CRS; require EPSG:4326")


def _metadata(layer: dict, terms: dict) -> int:
    if (layer.get("id") != 1 or layer.get("type") != "Feature Layer"
            or layer.get("geometryType") != "esriGeometryPoint"
            or layer.get("hasZ") not in (None, False)
            or layer.get("hasM") not in (None, False)):
        raise ValueError("unsupported official layer identity or geometry")
    extent = layer.get("extent")
    if not isinstance(extent, dict):
        raise ValueError("source extent and CRS metadata missing")
    _crs(extent.get("spatialReference"))
    fields = layer.get("fields")
    if (not isinstance(fields, list)
            or any(not isinstance(f, dict) for f in fields)):
        raise ValueError("source field metadata missing")
    names = [field.get("name") for field in fields]
    if (any(not isinstance(name, str) for name in names)
            or len(set(names)) != len(names)):
        raise ValueError("duplicate or invalid field metadata")
    types = {field["name"]: field.get("type") for field in fields}
    for field in SOURCE_FIELDS:
        expected = ("esriFieldTypeOID" if field == "OBJECTID"
                    else "esriFieldTypeString")
        if types.get(field) != expected:
            raise ValueError("source field changed: " + field)
    object_fields = [n for n in names if types[n] == "esriFieldTypeOID"]
    if (object_fields != ["OBJECTID"]
            or layer.get("objectIdField") not in (None, "OBJECTID")):
        raise ValueError("unsupported object ID field")
    limit = layer.get("maxRecordCount")
    if type(limit) is not int or not 1 <= limit <= MAX_RECORDS:
        raise ValueError("unsupported service record-count bound")
    licence = terms.get("licenseInfo")
    # The snapshot is still reviewed at downstream source admission. Merely
    # finding a download URL or a licence on a parent catalogue is insufficient.
    if (not isinstance(licence, str)
            or not re.search(
                r'href\s*=\s*[\"\']https://creativecommons\.org/licenses/by/'
                r'4\.0/(?:legalcode)?[\"\']', html.unescape(licence), re.I)):
        raise ValueError("exact layer iteminfo CC BY 4.0 licence absent")
    return limit


def _count(value: dict, limit: int) -> int:
    count = value.get("count")
    if type(count) is not int or not 1 <= count <= limit:
        raise ValueError("source count is empty or exceeds qualified bound")
    return count


def _object_ids(value: dict, count: int) -> set[int]:
    ids = value.get("objectIds")
    if (value.get("objectIdFieldName") != "OBJECTID"
            or not isinstance(ids, list)):
        raise ValueError("object ID inventory missing")
    if any(type(identity) is not int or identity <= 0 for identity in ids):
        raise ValueError("invalid object ID")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate object ID")
    if len(ids) != count:
        raise ValueError("object ID count differs from service count")
    return set(ids)


def _membership(value: dict, count: int, geometry: bool = False) -> dict:
    features = value.get("features")
    if not isinstance(features, list) or len(features) != count:
        raise ValueError("feature count differs from service count")
    if geometry:
        if (value.get("geometryType") != "esriGeometryPoint"
                or value.get("hasZ") not in (None, False)
                or value.get("hasM") not in (None, False)):
            raise ValueError("unsupported response geometry")
        _crs(value.get("spatialReference"))
    members = {}
    site_ids = set()
    ordered = []
    for feature in features:
        if not isinstance(feature, dict):
            raise ValueError("malformed feature")
        attributes = feature.get("attributes")
        if not isinstance(attributes, dict):
            raise ValueError("feature attributes absent")
        oid, site = attributes.get("OBJECTID"), attributes.get("MBSP_ID")
        if type(oid) is not int or oid <= 0 or oid in members:
            raise ValueError("invalid or duplicate object ID")
        if (not isinstance(site, str) or not site.strip()
                or site != site.strip()
                or site in site_ids):
            raise ValueError("missing, blank or duplicate funded site ID")
        if attributes.get("State") != "QLD":
            raise ValueError("feature is outside the Queensland selection")
        members[oid] = site
        site_ids.add(site)
        ordered.append((site, oid))
        if not geometry:
            continue
        for field in SOURCE_FIELDS[3:]:
            if (field not in attributes or attributes[field] is not None
                    and not isinstance(attributes[field], str)):
                raise ValueError("missing or changed attribute: " + field)
        point = feature.get("geometry")
        if not isinstance(point, dict) or set(point) != {"x", "y"}:
            raise ValueError("unsupported geometry; require located 2D point")
        x, y = point["x"], point["y"]
        if (any(type(v) not in (int, float) or not math.isfinite(v)
                for v in (x, y))
                or not -180 <= x <= 180 or not -90 <= y <= 90):
            raise ValueError("invalid finite longitude/latitude coordinate")
    if ordered != sorted(ordered):
        raise ValueError("response is not sorted by MBSP_ID,OBJECTID")
    return members


def qualify_inventory(documents: dict) -> dict:
    """Recompute the v1 source-derived receipt fields without I/O.

    Snapshot identity/timestamp descriptors are added by acquisition or checked
    separately by offline verification. This preserves the original source
    qualification rules and makes no operational or analytical inference.
    """
    if set(documents) != {name for name, _ in REQUESTS}:
        raise ValueError("inventory requires the nine fixed source responses")
    for document in documents.values():
        _source_document(document)
    limit = _metadata(documents["layer"], documents["terms"])
    count = _count(documents["count_before"], limit)
    if _count(documents["count_after"], limit) != count:
        raise ValueError("service count changed during acquisition")
    before = _object_ids(documents["ids_before"], count)
    after = _object_ids(documents["ids_after"], count)
    if before != after:
        raise ValueError("object ID inventory changed during acquisition")
    members = _membership(documents["features"], count, geometry=True)
    for name in ("index_before", "index_after"):
        index = _membership(documents[name], count)
        if set(index) != before or set(members) != before:
            raise ValueError("query has missing or extra object IDs")
        if index != members:
            raise ValueError("funded site identity changed or differs")
    return {
        "format": "mbsp_qld_inventory_acquisition_v1",
        "phase": "online source preparation; offline native import not run",
        "scope": "Queensland MBSP-funded sites only", "selection": SELECTION,
        "record_count": count, "object_ids": sorted(before),
        "funded_site_ids": sorted(members.values()),
        "completeness": (
            "count, object IDs and funded-site identities agree before and "
            "after geometry query"
        ),
        "source_crs": "EPSG:4326", "geometry_type": "Point",
        "licence": "CC-BY-4.0", "terms_url": LAYER_URL + "/iteminfo?f=json",
        "rights_admission": (
            "exact iteminfo retained; downstream source review required"
        ),
        "publisher_attribution": documents["terms"].get("accessInformation"),
        "complete_network_inventory": False,
        "untreated_controls_established": False,
        "operational_timing_inferred": False,
        "limitations": [
            "Current MBSP membership is not a historical network inventory.",
            "Complete and Completion_Date do not establish first service.",
            "Separate source requests are not a transactional server snapshot.",
            "Native area assignment and WGS84 transformation are not run here.",
            "Publisher suitability at 1:500,000 is not metre accuracy.",
        ],
    }


def acquire_inventory(
    output: Path, fetch: Callable[[str], bytes] = _fetch,
) -> dict:
    """Acquire and qualify a fresh raw inventory with no analytical inference.

    Args:
        output: New directory outside the repository; existing paths refused.
        fetch: Byte fetcher for offline tests. Production uses HTTPS.

    Returns:
        The qualification receipt also written as qualification.json.

    Raises:
        ValueError: Source metadata, completeness, geometry or terms disagree.
        OSError: A request or write fails; no success receipt is published.
    """
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError("output already exists; acquisitions are immutable")
    output = output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("raw acquisition must be outside the repository")
    documents, raw_snapshots, snapshots = {}, {}, []
    for name, url in REQUESTS:
        raw = fetch(url)
        retrieved = datetime.datetime.now(datetime.timezone.utc).isoformat()
        documents[name] = _document(raw)
        raw_snapshots[name + ".json"] = raw
        snapshots.append({
            "path": name + ".json", "url": url,
            "retrieved_at": retrieved.replace("+00:00", "Z"),
            "byte_count": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        })
    receipt = qualify_inventory(documents)
    receipt["snapshots"] = snapshots
    # Validate everything before creating output. Exclusive directory/file
    # creation prevents replacement, and the success receipt is always last.
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir()
    try:
        for name, raw in raw_snapshots.items():
            with (output / name).open("xb") as target:
                target.write(raw)
        receipt_path = output / "qualification.json"
        with receipt_path.open("x", encoding="utf-8") as target:
            json.dump(receipt, target, indent=2, allow_nan=False)
            target.write("\n")
    except BaseException:
        shutil.rmtree(output)
        raise
    return receipt


def main() -> None:
    """Run only the explicit online acquisition, never production analysis."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        receipt = acquire_inventory(args.output)
    except (ValueError, OSError) as error:
        print("MBSP acquisition failed: " + str(error), file=sys.stderr)
        raise SystemExit(1) from error
    print(json.dumps({
        "qualification": str(args.output.resolve() / "qualification.json"),
        "record_count": receipt["record_count"], "scope": receipt["scope"],
    }))


if __name__ == "__main__":
    main()
