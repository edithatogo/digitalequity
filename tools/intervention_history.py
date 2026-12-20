#!/usr/bin/env python3
"""Bounded MBSP inventories, reviewed operational evidence and outage previews.

Raw acquisition and all row-level outputs must stay outside the repository.
The current funded inventory, operational observations and commissioning dates
are different products. None of these commands assigns treated/control areas.
Only acquire-inventory performs network requests. Other commands replay saved
bytes and require a separately recorded expected SHA-256.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable
import csv
import datetime as dt
import hashlib
from html.parser import HTMLParser
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import shutil
import sys
import urllib.parse
import urllib.request

if __package__:
    from . import acquire_mbsp_inventory as mbsp
else:
    spec = importlib.util.spec_from_file_location(
        "mbsp_acquisition", Path(__file__).with_name("acquire_mbsp_inventory.py")
    )
    assert spec and spec.loader
    mbsp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mbsp)

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 8 * 1024 * 1024
FNQ_LGAS = (
    "Cairns", "Cassowary Coast", "Cook", "Douglas", "Hope Vale", "Mareeba",
    "Napranum", "Northern Peninsula Area", "Tablelands", "Torres",
    "Torres Strait Island", "Weipa", "Wujal Wujal", "Yarrabah",
)
SELECTIONS = {
    # Qualify the complete Queensland response before deterministic regional
    # filtering. Complex IN queries are rejected by the public endpoint.
    "fnq": "State='QLD'",
    "national": "1=1",
}
STATES = {"ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA", "OT"}
OPTUS_URL = "https://www.optus.com.au/living-network/service-status/national-outage-register"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n").encode()


def document(raw: bytes) -> dict:
    return mbsp._document(raw)


def checked_read(path: Path, sha256: str) -> bytes:
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("expected SHA-256 must be lowercase hexadecimal")
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("source must be a regular file, not a symlink")
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("source exceeds bounded file size or is empty")
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or digest(raw) != sha256:
        raise ValueError("source SHA-256 does not match trusted receipt")
    return raw


def _outside_repo(path: Path) -> Path:
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise ValueError("output exists; use a new immutable destination")
    resolved = path.resolve()
    if resolved == ROOT or ROOT in resolved.parents:
        raise ValueError("real source assets and row outputs must stay outside Git")
    return resolved


def _write_output(path: Path, value: dict) -> None:
    path = _outside_repo(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(json_bytes(value))


def inventory_requests(scope: str) -> tuple[tuple[str, str], ...]:
    if scope not in SELECTIONS:
        raise ValueError("scope must be fnq or national")

    def query(**kwargs: str) -> str:
        values = {"where": SELECTIONS[scope], **kwargs, "f": "json"}
        return mbsp.LAYER_URL + "/query?" + urllib.parse.urlencode(values)

    count = query(returnCountOnly="true")
    ids = query(returnIdsOnly="true")
    features = query(outFields="*", returnGeometry="true", outSR="4326",
                     orderByFields="MBSP_ID,OBJECTID", resultRecordCount="2000")
    return (
        ("layer", mbsp.LAYER_URL + "?f=json"),
        ("terms", mbsp.LAYER_URL + "/iteminfo?f=json"),
        ("count_before", count), ("ids_before", ids),
        ("features_before", features), ("features_after", features),
        ("ids_after", ids), ("count_after", count),
    )


def _fetch(url: str) -> bytes:
    allowed = {u for scope in SELECTIONS for _, u in inventory_requests(scope)}
    if url not in allowed:
        raise ValueError("not a fixed official source request")
    opener = urllib.request.build_opener(mbsp._NoRedirects())
    request = urllib.request.Request(url, headers={
        "User-Agent": "digitalequity-intervention-history/1.0"
    })
    with opener.open(request, timeout=30) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("unexpected source response")
        raw = response.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("source response exceeds acquisition bound")
    return raw


def _features(value: dict, count: int, scope: str) -> list[dict]:
    mbsp._source_document(value)
    if value.get("geometryType") != "esriGeometryPoint":
        raise ValueError("source is not point geometry")
    if value.get("hasZ") not in (None, False) or value.get("hasM") not in (None, False):
        raise ValueError("unexpected geometry dimensions")
    mbsp._crs(value.get("spatialReference"))
    rows = value.get("features")
    if not isinstance(rows, list) or len(rows) != count:
        raise ValueError("features do not match service count")
    seen_ids, seen_sites, order = set(), set(), []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("attributes"), dict):
            raise ValueError("source attributes missing")
        a = row["attributes"]
        oid, site, state = a.get("OBJECTID"), a.get("MBSP_ID"), a.get("State")
        if type(oid) is not int or oid <= 0 or oid in seen_ids:
            raise ValueError("missing or duplicate object ID")
        if not isinstance(site, str) or not site.strip() or site != site.strip() or site in seen_sites:
            raise ValueError("missing or duplicate funded-site ID")
        if state not in STATES:
            raise ValueError("unrecognised state code")
        if scope == "fnq" and state != "QLD":
            raise ValueError("feature outside declared Queensland source selection")
        for field in (*mbsp.SOURCE_FIELDS[3:], "LGA"):
            if field not in a or a[field] is not None and not isinstance(a[field], str):
                raise ValueError("source field missing or changed: " + field)
        point = row.get("geometry")
        if not isinstance(point, dict) or set(point) != {"x", "y"}:
            raise ValueError("require two-dimensional located points")
        x, y = point["x"], point["y"]
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in (x, y)):
            raise ValueError("invalid coordinate")
        # Includes Australian external territories; no metre-accuracy claim.
        if not 95 <= x <= 170 or not -45 <= y <= -9:
            raise ValueError("point outside Australian coordinate bounds")
        seen_ids.add(oid)
        seen_sites.add(site)
        order.append((site, oid))
    if order != sorted(order):
        raise ValueError("funded sites are not in requested stable order")
    return rows


def qualify_inventory(documents: dict, scope: str) -> dict:
    if set(documents) != {n for n, _ in inventory_requests(scope)}:
        raise ValueError("require all eight fixed responses")
    for value in documents.values():
        mbsp._source_document(value)
    limit = mbsp._metadata(documents["layer"], documents["terms"])
    fields = {f["name"]: f["type"] for f in documents["layer"]["fields"]}
    if fields.get("LGA") != "esriFieldTypeString":
        raise ValueError("source LGA metadata absent")
    count = mbsp._count(documents["count_before"], limit)
    if mbsp._count(documents["count_after"], limit) != count:
        raise ValueError("source count changed")
    ids = mbsp._object_ids(documents["ids_before"], count)
    if mbsp._object_ids(documents["ids_after"], count) != ids:
        raise ValueError("source identities changed")
    rows = _features(documents["features_before"], count, scope)
    after = _features(documents["features_after"], count, scope)
    if rows != after:
        raise ValueError("source attributes or geometry changed during acquisition")
    if {r["attributes"]["OBJECTID"] for r in rows} != ids:
        raise ValueError("features and object-ID inventory differ")
    attributes = [r["attributes"] for r in rows
                  if scope != "fnq" or r["attributes"]["LGA"] in FNQ_LGAS]
    if not attributes:
        raise ValueError("regional selection has no funded sites")
    return {
        "format": "mbsp_descriptive_inventory_v1", "scope": scope,
        "selection": SELECTIONS[scope], "source_record_count": count,
        "regional_source_lga_selection": list(FNQ_LGAS) if scope == "fnq" else None,
        "record_count": len(attributes), "excluded_from_region_count": count - len(attributes),
        "source_crs": "EPSG:4326", "geometry_type": "Point",
        "by_state": dict(sorted(Counter(a["State"] for a in attributes).items())),
        "by_source_lga": dict(sorted(Counter(a["LGA"] or "__missing__" for a in attributes).items())),
        "by_administrative_status": dict(sorted(Counter(a["Site_Status"] or "__missing__" for a in attributes).items())),
        "completion_date_nonempty_count": sum(bool(a["Completion_Date"]) for a in attributes),
        "actual_operational_dates_established": 0,
        "untreated_controls_established": False,
        "complete_network_inventory": False,
        "source_licence": "CC-BY-4.0", "terms_url": mbsp.LAYER_URL + "/iteminfo?f=json",
        "publisher_attribution": documents["terms"].get("accessInformation"),
        "use": "descriptive funded-programme inventory; no treatment assignment",
        "limitations": [
            "Membership is current funded programme membership, not historical or full network coverage.",
            "Completion_Date and Complete are administrative fields, never commissioning evidence.",
            "Before/after agreement detects changes; requests are not a transactional server snapshot.",
            "Source-LGA selection is not the six-SA3 health scope or an official FNQ boundary.",
            "No geometry transformation, native health-area assignment or coverage footprint was inferred.",
            "Source location suitability at 1:500,000 does not establish metre accuracy.",
        ],
    }


def acquire_inventory(output: Path, scope: str, fetch: Callable[[str], bytes] = _fetch,
                      regional_evidence: dict | None = None) -> dict:
    output = _outside_repo(output)
    if scope == "national" and not regional_evidence:
        raise ValueError("execute and verify the regional inventory before national acquisition")
    docs, originals, snapshots = {}, {}, []
    for name, url in inventory_requests(scope):
        raw = fetch(url)
        docs[name] = document(raw)
        originals[name + ".json"] = raw
        snapshots.append({"path": name + ".json", "url": url,
                          "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                          "byte_count": len(raw), "sha256": digest(raw)})
    receipt = qualify_inventory(docs, scope)
    receipt["snapshots"] = snapshots
    receipt["regional_execution_evidence"] = regional_evidence
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir()
    try:
        for name, raw in originals.items():
            with (output / name).open("xb") as f:
                f.write(raw)
        with (output / "qualification.json").open("xb") as f:
            f.write(json_bytes(receipt))
    except BaseException:
        shutil.rmtree(output)
        raise
    return receipt


def verify_inventory(directory: Path, receipt_sha256: str) -> dict:
    receipt = document(checked_read(directory / "qualification.json", receipt_sha256))
    scope = receipt.get("scope")
    requests = inventory_requests(scope)
    snapshots = receipt.get("snapshots")
    if not isinstance(snapshots, list) or len(snapshots) != len(requests):
        raise ValueError("snapshot manifest incomplete")
    docs = {}
    for snap, (name, url) in zip(snapshots, requests):
        if set(snap) != {"path", "url", "retrieved_at", "byte_count", "sha256"}:
            raise ValueError("invalid snapshot descriptor")
        if snap["path"] != name + ".json" or snap["url"] != url:
            raise ValueError("snapshot path/URL differs from fixed source")
        timestamp = dt.datetime.fromisoformat(snap["retrieved_at"])
        if timestamp.utcoffset() != dt.timedelta(0):
            raise ValueError("retrieval time must be explicit UTC")
        raw = checked_read(directory / snap["path"], snap["sha256"])
        if type(snap["byte_count"]) is not int or snap["byte_count"] != len(raw):
            raise ValueError("byte count differs")
        docs[name] = document(raw)
    expected = qualify_inventory(docs, scope)
    expected["snapshots"] = snapshots
    expected["regional_execution_evidence"] = receipt.get("regional_execution_evidence")
    if json_bytes(expected) != json_bytes(receipt):
        raise ValueError("qualification receipt disagrees with source bytes")
    if scope == "national":
        gate = receipt.get("regional_execution_evidence")
        if not isinstance(gate, dict) or gate.get("scope") != "fnq" or gate.get("record_count", 0) <= 0:
            raise ValueError("regional execution evidence missing")
    return receipt


def _date(value: str) -> dt.date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("require an ISO date")
    return dt.date.fromisoformat(value)


def assess_history(ledger: dict, assets: Path) -> dict:
    """Validate reviewed claims without making implicit network/area matches.

    A manually reviewed ledger is an explicit interpretation layer, not an
    automated fact extractor. Original bytes and page locators remain required.
    Operational-by is a one-sided bound with unknown lower bound; a forecast
    does not supply that lower bound and never changes the type of another row.
    """
    if ledger.get("format") == "intervention_evidence_ledger_v2":
        return _adjudicate_history(ledger, assets)
    if ledger.get("format") != "intervention_evidence_ledger_v1":
        raise ValueError("unsupported evidence ledger")
    sources = ledger.get("sources")
    claims = ledger.get("claims")
    if not isinstance(sources, list) or not sources or not isinstance(claims, list) or not claims:
        raise ValueError("nonempty sources and claims are required")
    indexed = {}
    for source in sources:
        source_id = source["id"]
        if not isinstance(source_id, str) or not source_id or source_id in indexed:
            raise ValueError("duplicate or absent source ID")
        path = source["path"]
        if not isinstance(path, str) or Path(path).name != path:
            raise ValueError("source path must be a single relative filename")
        raw = checked_read(assets / path, source["sha256"])
        if type(source["byte_count"]) is not int or len(raw) != source["byte_count"]:
            raise ValueError("source byte count differs")
        if source.get("use_permission") not in {"cc_by_4", "internal_noncommercial", "unreviewed"}:
            raise ValueError("unrecognised source permission")
        if not source.get("terms_locator") or not source.get("url"):
            raise ValueError("source terms and URL are required")
        indexed[source_id] = source
    seen, rows = set(), []
    kinds = {"operational_by", "operational_interval", "forecast", "administrative_complete",
             "observed_not_operational", "untested"}
    for claim in claims:
        identity = claim["id"]
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("duplicate or missing claim ID")
        seen.add(identity)
        source = indexed.get(claim.get("source_id"))
        if source is None or not claim.get("locator") or not claim.get("subject") or not claim.get("operator"):
            raise ValueError("claim source/locator/subject/operator is required")
        kind = claim.get("kind")
        if kind not in kinds:
            raise ValueError("unsupported claim kind")
        start, end = _date(claim["period_start"]), _date(claim["period_end_exclusive"])
        if end <= start:
            raise ValueError("claim interval must be nonempty and half-open")
        # Explicit IDs may only be carried with separately reviewed evidence.
        site_id = claim.get("funded_site_id")
        if site_id is not None:
            raise ValueError("funded-site assignment requires v2 inventory-bound identity evidence")
        allowed = source["use_permission"] != "unreviewed"
        actual = kind == "operational_interval" and allowed
        bound = kind == "operational_by" and allowed
        rows.append({
            "claim_id": identity, "source_id": source["id"], "source_sha256": source["sha256"],
            "locator": claim["locator"], "subject": claim["subject"], "operator": claim["operator"],
            "funded_site_id": site_id, "identity_status": "reviewed" if site_id else "unresolved",
            "evidence_kind": kind, "asserted_period_start": start.isoformat(),
            "asserted_period_end_exclusive": end.isoformat(),
            "commissioning_lower": start.isoformat() if actual else None,
            "commissioning_upper_exclusive": end.isoformat() if actual or bound else None,
            "commissioning_status": "interval_evidenced" if actual else "upper_bound_only" if bound else "unknown",
            "use_permission": source["use_permission"],
            "regional_treatment_status": "unknown", "untreated_control_eligible": False,
            "reason": "Requires complete network history, area exposure, reversals and comparison design.",
        })
    counts = Counter(row["evidence_kind"] for row in rows)
    return {
        "format": "intervention_history_assessment_v1", "claims": rows,
        "counts_by_kind": dict(sorted(counts.items())),
        "source_count": len(sources), "claim_count": len(rows),
        "commissioning_intervals": sum(r["commissioning_status"] == "interval_evidenced" for r in rows),
        "operational_upper_bounds": sum(r["commissioning_status"] == "upper_bound_only" for r in rows),
        "causal_readiness": "not_estimable", "effect": None,
        "control_areas_established": 0, "complete_network_history": False,
        "licence": "no new licence assigned; source permissions are retained per claim",
        "limitations": [
            "Manual claims require review of the pinned original source and locators.",
            "Operational-by observations do not establish first-service date or continuous service.",
            "Not operational is a site observation, not evidence of no other mobile service.",
            "An untested site or absent record is unknown, never an untreated control.",
            "No subject-name match is silently converted to a funded-site ID or health-area treatment.",
        ],
    }


def _text(value: object, label: str, maximum: int = 2000) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip() or len(value) > maximum:
        raise ValueError(label + " must be bounded nonempty text")
    return value


def _local_asset(assets: Path, item: dict) -> bytes:
    if not isinstance(item, dict):
        raise ValueError("asset descriptor must be an object")
    name = _text(item.get("path"), "asset path")
    if Path(name).name != name or name in {".", ".."}:
        raise ValueError("asset path must be a single relative filename")
    url = urllib.parse.urlsplit(_text(item.get("url"), "asset URL"))
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise ValueError("asset URL must identify an HTTPS source")
    raw = checked_read(assets / name, item.get("sha256"))
    if type(item.get("byte_count")) is not int or item["byte_count"] != len(raw):
        raise ValueError("asset byte count differs")
    return raw


def _history_sources(sources: list, assets: Path) -> dict:
    if not isinstance(sources, list) or not sources:
        raise ValueError("nonempty sources are required")
    indexed = {}
    for source in sources:
        _local_asset(assets, source)
        source_id = _text(source.get("id"), "source ID")
        if source_id in indexed:
            raise ValueError("duplicate source ID")
        if source.get("use_permission") not in {
            "cc_by_4", "internal_noncommercial", "internal_research", "unreviewed"
        }:
            raise ValueError("unrecognised source permission")
        _text(source.get("permission_basis"), "permission review basis")
        _text(source.get("source_revision"), "source revision")
        if "published_on" not in source:
            raise ValueError("publication date must be supplied or explicitly unknown")
        if source["published_on"] is not None:
            _date(source["published_on"])
        timestamp = dt.datetime.fromisoformat(_text(source.get("retrieved_at"), "retrieval time"))
        if timestamp.utcoffset() != dt.timedelta(0):
            raise ValueError("source retrieval time must be explicit UTC")
        terms = source.get("terms_asset")
        _local_asset(assets, terms)
        _text(terms.get("locator"), "terms locator")
        indexed[source_id] = source
    return indexed


def _history_inventory(binding: dict | None, assets: Path) -> tuple[dict, dict | None]:
    if binding is None:
        return {}, None
    if not isinstance(binding, dict):
        raise ValueError("inventory binding must be an object")
    name = _text(binding.get("directory"), "inventory directory")
    if Path(name).name != name or name in {".", ".."} or (assets / name).is_symlink():
        raise ValueError("inventory directory must be a direct regular directory")
    directory = assets / name
    receipt = verify_inventory(directory, binding.get("receipt_sha256"))
    snapshot = next(s for s in receipt["snapshots"] if s["path"] == "features_before.json")
    original = document(checked_read(directory / snapshot["path"], snapshot["sha256"]))
    rows = [r["attributes"] for r in original["features"]]
    if receipt["scope"] == "fnq":
        rows = [r for r in rows if r["LGA"] in FNQ_LGAS]
    return {r["MBSP_ID"]: r for r in rows}, {
        "receipt_sha256": binding["receipt_sha256"], "scope": receipt["scope"],
        "record_count": receipt["record_count"], "features_sha256": snapshot["sha256"],
    }


def _history_identity(claim: dict, sources: dict, sites: dict, binding: dict | None) -> str:
    site_id, proof = claim.get("funded_site_id"), claim.get("identity_evidence")
    if site_id is None:
        if proof is not None:
            raise ValueError("identity evidence without a funded-site assignment")
        return "unresolved"
    site_id = _text(site_id, "funded-site ID")
    if site_id not in sites or binding is None:
        raise ValueError("funded-site ID absent from the bound inventory")
    if not isinstance(proof, dict):
        raise ValueError("structured identity evidence is required")
    source = sources.get(proof.get("source_id"))
    if source is None:
        raise ValueError("identity evidence source is not admitted")
    _text(proof.get("locator"), "identity evidence locator")
    if proof.get("inventory_receipt_sha256") != binding["receipt_sha256"]:
        raise ValueError("identity review is not bound to this inventory")
    row = sites[site_id]
    if proof.get("method") != "reviewed_programme_site":
        raise ValueError("unsupported explicit identity review method")
    operator, locality = _text(proof.get("operator"), "identity operator"), _text(proof.get("locality"), "identity locality")
    if operator != claim["operator"] or operator != row["Grantee"] or locality != row["Location"]:
        raise ValueError("identity evidence disagrees with inventory operator/locality")
    if claim.get("programme") != "MBSP" or proof.get("programme") != "MBSP":
        raise ValueError("locality in another or unknown programme cannot identify the funded asset")
    if claim.get("programme_round") != row["Round"] or proof.get("programme_round") != row["Round"]:
        raise ValueError("programme round differs from the bound inventory")
    geography = claim["geography"]
    if (geography["kind"] != "source_locality" or geography["name"] != locality
            or geography["state"] != row["State"]):
        raise ValueError("native geography does not corroborate the reviewed identity")
    candidates = [s for s in sites.values() if s["Grantee"] == operator and s["Location"] == locality
                  and s["Round"] == row["Round"] and s["State"] == row["State"]]
    if len(candidates) != 1:
        raise ValueError("operator/locality does not identify a unique funded inventory record")
    return "inventory_bound_reviewed" if source["use_permission"] != "unreviewed" else "permission_blocked"


def _adjudicate_history(ledger: dict, assets: Path) -> dict:
    """Adjudicate manually reviewed, source-bound claims at a verified site.

    The grouping key includes provider and service/technology scope. Negative
    observations, funding and forecasts cannot constrain first service. Source
    interpretation remains independently reviewable; no network coverage or
    untreated-area inference is made from a funded-site identity.
    """
    sources = _history_sources(ledger.get("sources"), assets)
    sites, binding = _history_inventory(ledger.get("inventory"), assets)
    claims = ledger.get("claims")
    if not isinstance(claims, list) or not claims:
        raise ValueError("nonempty claims are required")
    kinds = {"operational_by", "operational_interval", "forecast", "funding_award",
             "administrative_complete", "observed_not_operational", "untested",
             "service_withdrawal", "service_restoration", "technology_reversal", "programme_cancellation"}
    lifecycle = {"service_withdrawal", "service_restoration", "technology_reversal", "programme_cancellation"}
    observations = {"operational_interval", "operational_by", "observed_not_operational",
                    "service_withdrawal", "service_restoration", "technology_reversal"}
    rows, seen, grouped = [], set(), {}
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError("claim must be an object")
        identity = _text(claim.get("id"), "claim ID")
        if identity in seen:
            raise ValueError("duplicate claim ID")
        seen.add(identity)
        source = sources.get(claim.get("source_id"))
        if source is None:
            raise ValueError("claim source is not admitted")
        for name in ("locator", "evidence_excerpt", "subject", "operator", "service_scope"):
            _text(claim.get(name), "claim " + name)
        kind = claim.get("kind")
        if kind not in kinds:
            raise ValueError("unsupported claim kind")
        start, end = _date(claim.get("period_start")), _date(claim.get("period_end_exclusive"))
        if end <= start:
            raise ValueError("claim interval must be nonempty and half-open")
        if kind in observations:
            captured_at = dt.datetime.fromisoformat(source["retrieved_at"])
            # Date-only observations have no asserted timezone. UTC+14 gives
            # the latest possible civil date without assigning a local zone.
            # Keep coarse intervals that overlap capture; never substitute an
            # initial publication date for the capture of a revised source.
            latest_local_date = (captured_at + dt.timedelta(hours=14)).date()
            if start > latest_local_date:
                raise ValueError(f"claim {identity}: actual observation begins after its source capture")
        geography = claim.get("geography")
        if not isinstance(geography, dict) or set(geography) != {"kind", "name", "state", "vintage"}:
            raise ValueError("native geography and explicit unknown fields are required")
        if geography["kind"] == "source_locality":
            _text(geography["name"], "native locality")
            if geography["state"] not in STATES and geography["state"] is not None:
                raise ValueError("unknown native state code")
            if geography["vintage"] is not None:
                _text(geography["vintage"], "native geography vintage")
        elif geography != {"kind": "unknown", "name": None, "state": None, "vintage": None}:
            raise ValueError("unknown geography must remain explicitly unknown")
        identity_status = _history_identity(claim, sources, sites, binding)
        allowed = source["use_permission"] != "unreviewed" and identity_status == "inventory_bound_reviewed"
        row = {
            "claim_id": identity, "source_id": source["id"], "source_sha256": source["sha256"],
            "source_published_on": source["published_on"], "source_revision": source["source_revision"],
            "terms_sha256": source["terms_asset"]["sha256"], "use_permission": source["use_permission"],
            "permission_basis": source["permission_basis"], "locator": claim["locator"],
            "evidence_excerpt": claim["evidence_excerpt"], "subject": claim["subject"],
            "operator": claim["operator"], "service_scope": claim["service_scope"], "geography": geography,
            "programme": claim.get("programme"), "programme_round": claim.get("programme_round"),
            "funded_site_id": claim.get("funded_site_id"), "identity_status": identity_status,
            "identity_evidence": claim.get("identity_evidence"), "evidence_kind": kind,
            "asserted_period_start": start.isoformat(), "asserted_period_end_exclusive": end.isoformat(),
            "admitted_for_site_adjudication": allowed, "regional_treatment_status": "unknown",
            "untreated_control_eligible": False,
        }
        rows.append(row)
        if row["funded_site_id"] is not None:
            key = (row["funded_site_id"], row["operator"], row["service_scope"])
            grouped.setdefault(key, []).append(row)
    adjudications = []
    for (site_id, operator, service_scope), group in sorted(grouped.items()):
        permitted = [r for r in group if r["admitted_for_site_adjudication"]]
        timing = [r for r in permitted if r["evidence_kind"] in {"operational_interval", "operational_by"}]
        starts = [r["asserted_period_start"] for r in timing if r["evidence_kind"] == "operational_interval"]
        ends = [r["asserted_period_end_exclusive"] for r in timing]
        lower, upper = max(starts, default=None), min(ends, default=None)
        disjoint = lower is not None and upper is not None and lower >= upper
        earlier_service = [r for r in permitted if lower is not None
                           and r["evidence_kind"] in {"service_withdrawal", "service_restoration", "technology_reversal"}
                           and r["asserted_period_end_exclusive"] <= lower]
        conflict = disjoint or bool(earlier_service)
        conflicting_ids = {r["claim_id"] for r in timing + earlier_service} if conflict else set()
        status = ("permission_blocked" if not permitted else "conflicting" if conflict else
                  "interval_evidenced" if lower else "upper_bound_only" if upper else "unknown")
        adjudications.append({
            "funded_site_id": site_id, "operator": operator, "service_scope": service_scope,
            "status": status, "commissioning_lower": None if conflict else lower,
            "commissioning_upper_exclusive": None if conflict else upper,
            "claim_ids": sorted(r["claim_id"] for r in group),
            "timing_claim_ids": sorted(r["claim_id"] for r in timing),
            "conflicting_claim_ids": sorted(conflicting_ids),
            "conflict_reasons": (["disjoint_first_service_bounds"] if disjoint else [])
                                + (["service_evidence_precedes_first_service"] if earlier_service else []),
            "lifecycle_claim_ids": sorted(r["claim_id"] for r in permitted if r["evidence_kind"] in lifecycle),
            "continuous_service_established": False, "untreated_control_eligible": False,
            "area_exposure_established": False,
        })
    return {
        "format": "intervention_history_adjudication_v2", "claims": rows, "adjudications": adjudications,
        "inventory_binding": binding, "source_count": len(sources), "claim_count": len(rows),
        "counts_by_kind": dict(sorted(Counter(r["evidence_kind"] for r in rows).items())),
        "adjudicated_commissioning_intervals": sum(a["status"] == "interval_evidenced" for a in adjudications),
        "adjudicated_operational_upper_bounds": sum(a["status"] == "upper_bound_only" for a in adjudications),
        "conflicting_sites": len({a["funded_site_id"] for a in adjudications if a["status"] == "conflicting"}),
        "conflicting_site_service_groups": sum(a["status"] == "conflicting" for a in adjudications),
        "unresolved_identity_claims": sum(r["identity_status"] == "unresolved" for r in rows),
        "causal_readiness": "not_estimable", "effect": None,
        "control_areas_established": 0, "complete_network_history": False,
        "limitations": [
            "Claims and identity decisions require independent review against exact source bytes and terms.",
            "The funded inventory does not prove complete historical network membership or area exposure.",
            "Lifecycle events retain their own service scope and do not establish uninterrupted service.",
            "Publication dates, forecasts, administrative status and negative observations never supply first-service bounds.",
        ],
    }


class _OutageHTML(HTMLParser):
    """Read the displayed result cards only, never hidden scripts or APIs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[dict] = []
        self.current: dict | None = None
        self.depth = 0
        self.capture: str | None = None
        self.span_depth = 0
        self.label = ""
        self.buffer: list[str] = []
        self.visible: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = dict(attrs)
        if tag in {"script", "style"}:
            self.hidden_depth += 1
        if tag == "div":
            if re.fullmatch(r"outage-result-\d+", a.get("data-testid", "")):
                if self.current is not None:
                    raise ValueError("nested outage result")
                self.current, self.depth = {}, 1
            elif self.current is not None:
                self.depth += 1
        if self.current is not None and tag == "span":
            if self.capture:
                self.span_depth += 1
            elif "result-label" in a.get("class", ""):
                self.capture, self.span_depth, self.buffer = "label", 1, []
            elif "result-value" in a.get("class", ""):
                self.capture, self.span_depth, self.buffer = "value", 1, []

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            self.visible.append(data)
        if self.capture:
            self.buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.hidden_depth = max(0, self.hidden_depth - 1)
        if tag == "span" and self.capture:
            self.span_depth -= 1
            if self.span_depth == 0:
                value = " ".join("".join(self.buffer).split()).strip()
                if self.capture == "label":
                    self.label = value.rstrip(":")
                else:
                    if not self.label or self.label in self.current:
                        raise ValueError("outage field label missing or duplicated")
                    self.current[self.label] = value
                self.capture = None
        if tag == "div" and self.current is not None:
            self.depth -= 1
            if self.depth == 0:
                self.rows.append(self.current)
                self.current = None


def _outage_time(date: str, clock: str) -> dt.datetime:
    match = re.fullmatch(r"(\d{2}:\d{2}(?::\d{2})?) (AEDT|AEST|ACDT|ACST|AWST|UTC)", clock)
    if not match:
        raise ValueError("outage time requires an explicit recognised timezone")
    offsets = {"AEDT": 660, "AEST": 600, "ACDT": 630, "ACST": 570, "AWST": 480, "UTC": 0}
    value = dt.datetime.combine(_outage_date(date), dt.time.fromisoformat(match[1]))
    return value.replace(tzinfo=dt.timezone(dt.timedelta(minutes=offsets[match[2]])))


def _outage_date(value: str) -> dt.date:
    if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
        raise ValueError("outage dates require DD/MM/YYYY")
    return dt.datetime.strptime(value, "%d/%m/%Y").date()


VODAFONE_URLS = {
    "csv": "https://www.vodafone.com.au/content/dam/vha/documents/others/network-outage-register.csv",
    "landing_page": "https://www.vodafone.com.au/network/status/outage-register",
    "terms_asset": "https://www.vodafone.com.au/about/legal/online",
    "reporting_rules": "https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html",
}
VODAFONE_COLUMNS = (
    "Outage title", "Reference", "Outage type", "Start date of outage", "Start time of outage",
    "End date of outage", "End time of outage", "Duration of outage", "Affected suburb(s)/towns",
    "Affected State(s)/Territories", "Affected postcode(s)", "Types of services affected",
    "Number of each type of service affected", "Number of premises affected",
    "Carrier or carriage service provider responsible for resolving outage", "Cause (high-level)",
    "Cause (related to a natural event or weather)", "Additional Information",
    "Date entry first published", "Date entry last rectified (if relevant)",
)


class _ExportLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in {"a", "vha-button"}:
            self.links.add(urllib.parse.urljoin(VODAFONE_URLS["landing_page"], dict(attrs).get("href", "")))


def _vodafone_asset(item: dict, kind: str, assets: Path) -> tuple[bytes, dt.datetime]:
    raw = _local_asset(assets, item)
    if item["url"] != VODAFONE_URLS[kind]:
        raise ValueError("unexpected Vodafone source URL")
    http = item.get("http_metadata")
    if not isinstance(http, dict) or http.get("status") != 200 or http.get("final_url") != item["url"]:
        raise ValueError("successful original-source HTTP receipt required")
    timestamp = dt.datetime.fromisoformat(_text(item.get("retrieved_at"), "retrieval time"))
    if timestamp.utcoffset() != dt.timedelta(0):
        raise ValueError("retrieval time must be explicit UTC")
    mime = _text(http.get("content_type"), "source MIME type").lower().replace(" ", "")
    if kind == "csv":
        if mime not in {"text/csv;charset=utf-8", "text/csv;charset=iso-8859-1"}:
            raise ValueError("CSV requires a reviewed explicit character encoding")
    elif mime.split(";", 1)[0] != "text/html":
        raise ValueError("source context must be retained HTML")
    source_headers = http.get("headers", {})
    if not isinstance(source_headers, dict):
        raise ValueError("HTTP headers must be an object")
    headers = {}
    for key, value in source_headers.items():
        key = _text(key, "HTTP header name").lower()
        if value is not None and not isinstance(value, str):
            raise ValueError("HTTP header value must be text or null")
        if key in headers and headers[key] != value:
            raise ValueError("conflicting duplicate HTTP header")
        headers[key] = value
    encoding = (headers.get("content-encoding") or "").strip().lower()
    if headers.get("content-length") is not None and encoding in {"", "identity"}:
        if str(len(raw)) != headers["content-length"]:
            raise ValueError("HTTP content length differs from captured bytes")
    return raw, timestamp


def _vodafone_rows(raw: bytes, mime: str) -> dict:
    encoding = "iso-8859-1" if "iso-8859-1" in mime.lower() else "utf-8-sig"
    reader = csv.DictReader(io.StringIO(raw.decode(encoding), newline=""), strict=True)
    if tuple(reader.fieldnames or []) != VODAFONE_COLUMNS:
        raise ValueError("Vodafone CSV columns differ from the reviewed schema")
    rows = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("CSV row width differs from the reviewed columns")
        reference = row["Reference"]
        if not re.fullmatch(r"\d{4}-\d{3,6}", reference) or reference in rows:
            raise ValueError("missing, malformed or duplicate Vodafone reference")
        rows[reference] = row
        if len(rows) > 10000:
            raise ValueError("CSV exceeds bounded record count")
    if not rows:
        raise ValueError("empty export cannot establish an outage-free period")
    return rows


def _vodafone_event(row: dict, captured_at: dt.datetime) -> dict:
    issues, times, dates, naive_times = [], {}, {}, {}
    for endpoint in ("Start", "End"):
        date, clock = row[f"{endpoint} date of outage"], row[f"{endpoint} time of outage"]
        try:
            dates[endpoint] = _outage_date(date)
            times[endpoint] = _outage_time(date, clock)
        except ValueError:
            issues.append("missing_or_unrecognised_timezone" if re.fullmatch(r"\d{2}:\d{2}(?::\d{2})?", clock)
                          else "invalid_outage_timestamp")
        try:
            if re.fullmatch(r"\d{2}:\d{2}(?::\d{2})?", clock):
                naive_times[endpoint] = dt.datetime.combine(_outage_date(date), dt.time.fromisoformat(clock))
        except ValueError:
            issues.append("invalid_outage_timestamp")
    duration = re.fullmatch(r"(\d+) hr (\d{1,2}) min", row["Duration of outage"])
    reported_seconds = None
    if duration and int(duration[2]) < 60:
        reported_seconds = (int(duration[1]) * 60 + int(duration[2])) * 60
    else:
        issues.append("invalid_reported_duration")
    elapsed, naive_difference = None, None
    if len(times) == 2:
        elapsed = int((times["End"] - times["Start"]).total_seconds())
        if elapsed <= 0:
            issues.append("nonpositive_elapsed_duration")
        if times["End"] > captured_at:
            issues.append("event_after_capture")
        if reported_seconds is not None and reported_seconds != elapsed:
            issues.append("duration_differs_from_elapsed_time")
    elif len(naive_times) == 2:
        naive_difference = int((naive_times["End"] - naive_times["Start"]).total_seconds())
        if naive_difference <= 0:
            issues.append("nonpositive_naive_clock_difference")
        if reported_seconds is not None and reported_seconds != naive_difference:
            issues.append("reported_duration_differs_from_naive_clocks")
    published, rectified = None, None
    try:
        published = _outage_date(row["Date entry first published"])
        rectified_raw = row["Date entry last rectified (if relevant)"]
        rectified = _outage_date(rectified_raw) if rectified_raw else None
        if "Start" in dates and published < dates["Start"]:
            issues.append("publication_precedes_outage")
        if rectified is not None and rectified < published:
            issues.append("rectification_precedes_publication")
        # A date without a timezone may be one local calendar day ahead of UTC.
        latest_local_date = captured_at.date() + dt.timedelta(days=1)
        if published > latest_local_date or (rectified is not None and rectified > latest_local_date):
            issues.append("publication_or_rectification_after_capture")
    except ValueError:
        issues.append("invalid_publication_or_rectification_date")
    for field in ("Outage title", "Outage type", "Affected suburb(s)/towns", "Affected State(s)/Territories",
                  "Affected postcode(s)", "Types of services affected",
                  "Carrier or carriage service provider responsible for resolving outage"):
        if not row[field].strip():
            issues.append("missing_native_context:" + field)
    return {
        "provider": "Vodafone", "provider_reference": row["Reference"], "source_fields": row,
        "start_utc": times["Start"].astimezone(dt.timezone.utc).isoformat() if "Start" in times else None,
        "end_utc": times["End"].astimezone(dt.timezone.utc).isoformat() if "End" in times else None,
        "duration_seconds": elapsed, "reported_duration_seconds": reported_seconds,
        "naive_clock_difference_seconds": naive_difference,
        "first_published_on": published.isoformat() if published else None,
        "last_rectified_on": rectified.isoformat() if rectified else None,
        "rectification_status": "date_provided" if rectified else "no_valid_date_provided",
        "service_count_status": _outage_count_status(row["Number of each type of service affected"]),
        "premises_count_status": _outage_count_status(row["Number of premises affected"]),
        "unique_people_affected": None,
        "native_spatial_support": "provider-listed towns, states and postcodes; no geometry",
        "tower_assignment": None, "household_footprint": None,
        "issues": sorted(set(issues)),
    }


def _outage_count_status(value: str) -> str:
    value = value.strip().lower()
    if value in {"", "unknown", "not available", "n/a"}:
        return "unknown"
    return {"0": "reported_zero", "not applicable": "not_applicable", "suppressed": "suppressed"}.get(value, "source_text")


def qualify_vodafone_capture(manifest: dict, assets: Path) -> dict:
    """Replay two fixed-source CSV captures; quarantine defects without repair."""
    if manifest.get("format") != "vodafone_outage_capture_v1":
        raise ValueError("unsupported Vodafone capture manifest")
    captures = manifest.get("captures")
    if not isinstance(captures, list) or len(captures) != 2:
        raise ValueError("exactly two separately retained captures required")
    if manifest.get("independent_record_count", False) is not None:
        raise ValueError("independent count must remain unknown without a source-bound count contract")
    rights = manifest.get("rights")
    if not isinstance(rights, dict) or any(rights.get(k) not in {"permitted", "unreviewed", "prohibited"}
                                          for k in ("research_copy", "analytical_use", "redistribution")):
        raise ValueError("separate reviewed rights statuses are required")
    _text(rights.get("basis"), "rights review basis")
    context = {}
    for kind in ("landing_page", "terms_asset", "reporting_rules"):
        raw, _ = _vodafone_asset(manifest.get(kind), kind, assets)
        context[kind] = manifest[kind]
        if kind == "landing_page":
            links = _ExportLinks()
            links.feed(raw.decode("utf-8"))
            links.close()
            if VODAFONE_URLS["csv"] not in links.links:
                raise ValueError("official landing page does not identify the captured CSV export")
    _text(manifest["terms_asset"].get("locator"), "terms locator")
    _text(manifest["reporting_rules"].get("locator"), "rules locator")
    _text(manifest["reporting_rules"].get("version"), "rules version")
    tables, timestamps = [], []
    for capture in captures:
        raw, timestamp = _vodafone_asset(capture, "csv", assets)
        tables.append(_vodafone_rows(raw, capture["http_metadata"]["content_type"]))
        timestamps.append(timestamp)
    if timestamps[1] <= timestamps[0] or captures[0]["path"] == captures[1]["path"]:
        raise ValueError("captures need distinct paths and increasing retrieval times")
    before, after = tables
    stable = captures[0]["sha256"] == captures[1]["sha256"]
    # Stable bytes must be plausible at the first capture as well as the second.
    event_capture_time = timestamps[0] if stable else timestamps[1]
    events = [_vodafone_event(row, event_capture_time) for row in after.values()]
    permitted = rights["research_copy"] == rights["analytical_use"] == "permitted"
    for event in events:
        event["source_record_qualified"] = stable and permitted and not event["issues"]
    return {
        "format": "vodafone_outage_qualification_v1", "captures": captures, **context,
        "rights": rights, "parsed_events": len(events), "events": events,
        "capture_bytes_stable": stable, "complete_http_responses_retained": True,
        "independent_fresh_releases_established": False,
        "added_references": sorted(after.keys() - before.keys()),
        "removed_references": sorted(before.keys() - after.keys()),
        "changed_references": sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        "independent_record_count": None, "complete_register_acquired": None,
        "qualified_records": sum(e["source_record_qualified"] for e in events),
        "events_with_source_defects": sum(bool(e["issues"]) for e in events),
        "issue_counts": dict(sorted(Counter(i for e in events for i in e["issues"]).items())),
        "analytical_admission": False, "scenario_validation": "not_estimable",
        "limitations": [
            "Equal response bytes may be cached; they do not establish two independent provider releases.",
            "A full HTTP response does not establish complete register or outage-universe coverage.",
            "Source-record qualification requires reviewed permission and consistent explicit timestamps.",
            "Unzoned clock subtraction is diagnostic only, never elapsed time or an inferred timezone.",
            "No records are repaired, no blank counts become zero, and overlapping service counts are not summed.",
            "Provider towns and postcodes do not establish affected towers, households or population.",
            "Scenario validation still requires compatible asset links and an independent observation protocol.",
        ],
    }


def parse_optus_preview(raw: bytes) -> dict:
    """Qualify only displayed closed events; no outage universe or footprint."""
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("HTML size exceeds bound")
    parser = _OutageHTML()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    visible = " ".join(" ".join(parser.visible).split())
    count = re.search(r"Showing\s+(\d+)\s+of\s+(\d+)", visible)
    if not count or not parser.rows or parser.current is not None or int(count[1]) != len(parser.rows):
        raise ValueError("displayed count and parsed result cards disagree")
    if int(count[2]) < len(parser.rows):
        raise ValueError("total register count is smaller than displayed count")
    rows, ids = [], set()
    required = {"Reference", "Outage title", "Outage type", "Start date of outage",
                "Start time of outage", "End date of outage", "End time of outage",
                "Duration of outage", "Affected suburbs/towns", "Affected states/territories",
                "Affected postcodes", "Types of services affected",
                "Number of each type of services affected", "Number of premises affected",
                "Carrier or carriage service provider responsible for resolving outage",
                "Date and time entry first published", "Date and time entry last rectified"}
    for row in parser.rows:
        if not required <= row.keys():
            raise ValueError("required outage fields missing")
        identity = row["Reference"]
        if not re.fullmatch(r"IM\d+[A-Z]?", identity) or identity in ids:
            raise ValueError("missing or duplicate provider outage reference")
        ids.add(identity)
        if row["Carrier or carriage service provider responsible for resolving outage"] != "Optus":
            raise ValueError("unexpected responsible provider")
        start = _outage_time(row["Start date of outage"], row["Start time of outage"])
        end = _outage_time(row["End date of outage"], row["End time of outage"])
        seconds = int((end - start).total_seconds())
        if seconds <= 0:
            raise ValueError("closed outage must have positive duration")
        # Source displays 29.38 for 29h38m; never treat it as decimal hours.
        duration = re.fullmatch(r"(\d+)\.(\d{2})", row["Duration of outage"])
        if not duration or int(duration[2]) >= 60:
            raise ValueError("unrecognised source duration representation")
        if (int(duration[1]) * 60 + int(duration[2])) * 60 != seconds:
            raise ValueError("source duration differs from timestamp arithmetic")
        counts = {}
        for item in row["Number of each type of services affected"].split(";"):
            match = re.fullmatch(r"(.+?)\s+(\d+)", item.strip())
            if not match or match[1] in counts:
                raise ValueError("service count absent or duplicate")
            counts[match[1]] = int(match[2])
        if set(counts) != {s.strip() for s in row["Types of services affected"].split(";")}:
            raise ValueError("service-count categories differ from affected service types")
        rows.append({
            "provider": "Optus", "provider_reference": identity,
            "revision_date_raw": row["Date and time entry last rectified"],
            "source_fields": row, "start_at": start.isoformat(), "end_at": end.isoformat(),
            "start_utc": start.astimezone(dt.timezone.utc).isoformat(),
            "end_utc": end.astimezone(dt.timezone.utc).isoformat(),
            "duration_seconds": seconds, "service_counts": counts,
            "unique_people_affected": None, "unique_people_affected_status": "unknown",
            "native_spatial_support": "provider-listed towns/postcodes; no geometry",
            "household_footprint": None, "tower_assignment": None,
        })
    return {
        "format": "optus_outage_local_preview_v1", "source_url": OPTUS_URL,
        "source_sha256": digest(raw), "source_bytes": len(raw),
        "parsed_events": len(rows), "register_total_displayed": int(count[2]),
        "complete_register_acquired": len(rows) == int(count[2]), "events": rows,
        "rights_status": "resource reuse terms unresolved; local qualification preview only",
        "analytical_admission": False, "causal_readiness": "not_estimable",
        "limitations": [
            "Only server-rendered cards were captured; remaining pages and CSV export were not acquired.",
            "Reporting thresholds select events; absent reports are not evidence of uninterrupted service.",
            "Voice/data counts may describe the same service; they are never summed as people.",
            "Source timezone labels control conversion, even for Queensland or Western Australia.",
            "No outage-to-fire match, resilience rate or affected population is estimated.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    acquire = sub.add_parser("acquire-inventory")
    acquire.add_argument("--scope", required=True, choices=SELECTIONS)
    acquire.add_argument("--output", type=Path, required=True)
    acquire.add_argument("--regional-directory", type=Path)
    acquire.add_argument("--regional-receipt-sha256")
    verify = sub.add_parser("verify-inventory")
    verify.add_argument("--directory", type=Path, required=True)
    verify.add_argument("--receipt-sha256", required=True)
    history = sub.add_parser("assess-history")
    history.add_argument("--ledger", type=Path, required=True)
    history.add_argument("--ledger-sha256", required=True)
    history.add_argument("--assets", type=Path, required=True)
    history.add_argument("--output", type=Path, required=True)
    outage = sub.add_parser("preview-optus")
    outage.add_argument("--html", type=Path, required=True)
    outage.add_argument("--sha256", required=True)
    outage.add_argument("--output", type=Path, required=True)
    vodafone = sub.add_parser("qualify-vodafone")
    vodafone.add_argument("--manifest", type=Path, required=True)
    vodafone.add_argument("--manifest-sha256", required=True)
    vodafone.add_argument("--assets", type=Path, required=True)
    vodafone.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "acquire-inventory":
            regional = None
            if args.scope == "national":
                if not args.regional_directory or not args.regional_receipt_sha256:
                    raise ValueError("national acquisition requires verified regional receipt")
                prior = verify_inventory(args.regional_directory, args.regional_receipt_sha256)
                if prior["scope"] != "fnq":
                    raise ValueError("regional prerequisite must have scope fnq")
                regional = {"scope": "fnq", "record_count": prior["record_count"],
                            "receipt_sha256": args.regional_receipt_sha256}
            result = acquire_inventory(args.output, args.scope, regional_evidence=regional)
        elif args.command == "verify-inventory":
            result = verify_inventory(args.directory, args.receipt_sha256)
        elif args.command == "assess-history":
            result = assess_history(document(checked_read(args.ledger, args.ledger_sha256)), args.assets)
            result["ledger_sha256"] = args.ledger_sha256
            _write_output(args.output, result)
        elif args.command == "qualify-vodafone":
            result = qualify_vodafone_capture(document(checked_read(args.manifest, args.manifest_sha256)), args.assets)
            result["manifest_sha256"] = args.manifest_sha256
            _write_output(args.output, result)
        else:
            result = parse_optus_preview(checked_read(args.html, args.sha256))
            _write_output(args.output, result)
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as error:
        print("Intervention qualification failed: " + str(error), file=sys.stderr)
        raise SystemExit(1) from error
    summary = {k: v for k, v in result.items() if k not in {"claims", "adjudications", "events", "snapshots", "captures", "limitations"}}
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
