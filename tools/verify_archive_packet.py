#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the remaining locked originals and supporting editions on trusted Actions."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
import io
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from uuid import UUID
import xml.etree.ElementTree as ET
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
FOUNDATION_SHA = "09190202d2b04ea80d10aa7ac10d989bf3beda27f2e86e7ed7c8ebb71b15993d"
LOCKS = {
    "hf-raw-archive-intake-20261223.json": "bb69188c6d14cbd3d5a5b363c80f4e7cd925ed538fa77f8b6267150605503221",
    "hf-raw-archive-intake-tranche2-20261223.json": "bbc06c6563036a36182ed8de7b503a79b245615e9bc77089cdfc0cb674a7613a",
}
GROUPS = {
    "abs-geography": ("ABS_ASGS2021_MB", "ABS_ASGS2021_SA1", "ABS_ASGS2021_SA2", "ABS_MB_COUNTS2021"),
    "mbsp": ("MBSP_QLD_20261218", "MBSP_NATIONAL_20261218"),
    "phidu": ("PHIDU_QLD_LGA_202612", "PHIDU_AUST_LGA_202612"),
    "aihw-deaths": ("AIHW_PHE229_20260618",),
}


@dataclass(frozen=True)
class Asset:
    name: str
    kind: str
    url: str
    size: int
    digest: str
    embedded_terms: tuple[int, str] | None = None


WORKFORCE_SHA = "3a64b06a05b1f086185c00b896b4ccef2feebd47ae631c8c9286cae917e28310"
WORKFORCE_IDS = ("HWD_RIGHTS", "NHWDS_METHODS", "HWD_MEDICAL_SUMMARY", "HWD_ALLPROFESSION_STATE")


def workforce_references() -> list[Asset]:
    """Four Track 09 captures only. Retain the distinction between annual editions."""
    raw = (ROOT / "conductor/verification/track-09-source-followup-20261220/workforce-research.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != WORKFORCE_SHA:
        raise ValueError("changed workforce reference record")
    entries = {r["id"]: r for r in json.loads(raw)["sources"]}
    return [Asset(key, "terms" if key == "HWD_RIGHTS" else "support",
                  entries[key]["url"], entries[key]["captured_bytes"], entries[key]["sha256"])
            for key in WORKFORCE_IDS]


JASPER_LOCK = "1bea18bcd935175266a465fe3819cfeee000c4b9b7e29b358ff0b992b2314640"
JASPER_CATALOGUES = ("event", "comparison", "post", "prior", "extended")
JASPER_IDS = ("CC_BY_4_TERMS", "DEA_WATER_PRODUCT", *JASPER_CATALOGUES)


def jasper_protocol():
    """Use the reviewed Track 12 local windows, without opening any water asset."""
    if not __package__ and str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools import jasper_water as water

    location = ROOT / "conductor/verification/continuation-20261218/hazards/jasper"
    lock = water.strict_json(water.checked_bytes(location, {"path": "source-lock.json", "sha256": JASPER_LOCK}))
    spec, control = (water.strict_json(water.checked_bytes(location, {
        "path": key + ".json", "sha256": lock[key + "_sha256"]})) for key in ("protocol", "control"))
    if (control["parent_sha256"] != lock["protocol_sha256"] or spec["selection_bbox_wgs84"] != water.BBOX
            or spec["offset_days"] != 32 or spec["timezone"] != "Australia/Brisbane"):
        raise ValueError("changed Jasper selection parameters")
    entries = {row["id"]: row for row in lock["sources"]}
    water.check_rights(entries)
    windows = {role: rule[role + "_local_inclusive"] for role, rule in
               (("event", spec), ("comparison", spec), ("post", control), ("prior", control))}
    windows["extended"] = water.EXTENDED
    for name, window in windows.items():
        source = entries[name]
        if source["url"] != water.search_url(window) or source["reference_period"] != water.interval(window):
            raise ValueError("unexpected Jasper calendar or search")
    return water, entries, windows


def jasper_references() -> list[Asset]:
    _, entries, _ = jasper_protocol()
    kinds = ["terms", "support"] + ["catalogue"] * 5
    return [Asset(name, kind, entries[name]["url"], entries[name]["bytes"], entries[name]["sha256"])
            for name, kind in zip(JASPER_IDS, kinds, strict=True)]


def jasper_calendar(bodies: dict[str, bytes]) -> dict:
    """Compare the four windows with one wider search. Return only support counts."""
    if set(bodies) != set(JASPER_CATALOGUES):
        raise ValueError("expected the exact Jasper catalogue selection")
    water, _, windows = jasper_protocol()
    try:
        searches = {k: water.strict_json(water.JsonSnapshot(raw)) for k, raw in bodies.items()}
        json.dumps(searches, allow_nan=False)
        for role, search in searches.items():
            if ("error" in search or "errors" in search or search.get("success", True) is not True
                    or not isinstance(search["links"], list) or not isinstance(search["features"], list)):
                raise ValueError("invalid STAC document")
            for link in search["links"]:
                rel = link.get("rel") if isinstance(link, dict) else None
                if (not isinstance(rel, str) or not rel.strip()
                        or rel.strip().casefold() in ("next", "prev", "previous")):
                    raise ValueError("incomplete STAC listing")
            context = search.get("context", {})
            if not isinstance(context, dict) or any(
                    type(context[k]) is not int or context[k] != len(search["features"])
                    for k in ("matched", "returned") if k in context):
                raise ValueError("inconsistent STAC counts")
            # The exact request ends at 13:59:59 UTC, before the final
            # fractional second of the Brisbane calendar day.
            start, end = map(datetime.fromisoformat, water.interval(windows[role]).split("/"))
            for item in search["features"]:
                stamp = water.observation(item)[1]
                if not start <= datetime.fromisoformat(stamp) <= end:
                    raise ValueError("scene outside the exact locked UTC query")
        extended = searches["extended"]
        water.screened(extended, windows["extended"], set())
        counts = {"wider_catalogue_matched": len(extended["features"])}
        for label, target, prior in (("event", "event", "comparison"), ("technical_control", "post", "prior")):
            for role in (target, prior):
                water.check_subset(searches[role], extended, windows[role])
            support = water.pair(searches[target], searches[prior], windows[target], windows[prior])
            counts[label] = {key: support[key] for key in ("status", "target_found", "prior_found")}
            counts[label].update({key: len(support[key]) for key in ("pairs", "excluded", "unpaired")})
    except (KeyError, IndexError, TypeError, OverflowError, RecursionError, ValueError) as exc:
        raise ValueError("incomplete or inconsistent Jasper catalogue") from exc
    return counts


MBS_LOCK = "131ccc1e69772a88216f8cae448fb35704d2527e34da68538e647b6bb7d2f627"
MBS_SUPPORT = ("landing", "data_terms", "sa_terms", "sa_scope")
MBS_WINDOWS = {
    "2023-11": "November 2023", "2023-12": "December 2023", "2024-01": "January 2024",
    "2024-09": "September 2024", "2024-10": "October 2024", "2024-11": "November 2024",
}


def medicare_lock() -> dict:
    path = ROOT / "conductor/verification/track-09-20261219/mbs-modality/source-lock.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MBS_LOCK:
        raise ValueError("changed Medicare reference lock")
    return {entry["id"]: entry for entry in json.loads(raw)["sources"]}


def medicare_references() -> list[Asset]:
    entries = medicare_lock()
    roles = [("cc_au", "terms"), *((key, "support") for key in MBS_SUPPORT), ("catalogue", "catalogue")]
    return [Asset(key, kind, entries[key]["url"], entries[key]["bytes"], entries[key]["sha256"])
            for key, kind in roles]


def medicare_months(raw: bytes) -> dict[str, str | None]:
    """Look for six exact processing-month links. No item file is opened."""
    if not __package__ and str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools import mbs_modality_support as previous

    data = previous.document(raw)
    json.dumps(data, allow_nan=False)
    result = data.get("result")

    def complete(obj):
        return (isinstance(obj, dict) and not {"error", "errors"}.intersection(obj)
                and obj.get("success", True) is True and obj.get("exceededTransferLimit", False) is False)

    if not complete(data) or not complete(result) or "resources" not in result:
        raise ValueError("incomplete Medicare catalogue")
    notes = result.get("notes")
    if not isinstance(notes, str) or not re.search(r"\bexclu(?:de[sd]?|ding|sions?)\b", notes, re.I):
        raise ValueError("missing Medicare exclusion text")
    records = result["resources"]
    if not isinstance(records, list):
        raise ValueError("unexpected Medicare catalogue")
    declared = result.get("num_resources", len(records))
    if type(declared) is not int or declared != len(records):
        raise ValueError("unexpected Medicare resource count")
    # Reuse the original publisher, licence, item range and 13 edition checks.
    known = medicare_lock()
    anchors = {known[k]["resource_id"] for k in (*previous.MONTHS, "2026-H1")}
    try:
        previous.check_catalogue(raw, known)
    except (KeyError, TypeError) as exc:
        raise ValueError("incomplete Medicare evidence") from exc

    by_title = {}
    by_file = {}
    seen = set()
    reviewed = []
    for item in records:
        if (not complete(item) or item.get("package_id") != result["id"]
                or not all(isinstance(item.get(k), str) and item[k].strip() for k in ("id", "name", "url"))):
            raise ValueError("invalid Medicare resource")
        key = item["id"]
        if key in seen or str(UUID(key)) != key:
            raise ValueError("duplicate or noncanonical Medicare identifier")
        seen.add(key)
        name = " ".join(item["name"].split()).casefold()
        path = unquote(urlsplit(item["url"]).path, errors="strict").rstrip("/").casefold()
        if any(part != key for part in re.findall(r"/resource/([^/]+)", path)):
            raise ValueError("conflicting Medicare resource path")
        filename = path.rsplit("/", 1)[-1]
        by_title.setdefault(name, []).append(item)
        by_file.setdefault(filename, []).append(item)
        if key in anchors:
            if type(item["size"]) is not int:
                raise ValueError("invalid Medicare anchor size")
            reviewed.append((name, filename))
    if any(len(by_title[n]) != 1 or len(by_file[f]) != 1 for n, f in reviewed):
        raise ValueError("ambiguous Medicare anchor")
    base = f"https://data.gov.au/data/dataset/{result['id']}/resource/"
    links = {}
    for period, month in MBS_WINDOWS.items():
        title = month + " - MBS Item Data"
        filename = month.lower().replace(" ", "-") + "-mbs-item-data.csv"
        named = by_title.get(title.casefold(), [])
        paths = by_file.get(filename, [])
        if not named and not paths:
            links[period] = None
            continue
        if len(named) != 1 or len(paths) != 1 or named[0] is not paths[0]:
            raise ValueError("ambiguous Medicare month")
        row = named[0]
        identity = row["id"]
        if (row["name"] != title or row["url"] != f"{base}{identity}/download/{filename}"
                or row.get("format") != "CSV" or row.get("state") != "active"
                or type(row.get("size")) is not int or row["size"] <= 0):
            raise ValueError("unverified Medicare month")
        links[period] = identity
    return links


ED_LOCK = "677700592949056d0f16b5face77e35202d0d0b2e951a7e783b6e117a125f811"


def ed_entries() -> dict[str, dict]:
    raw = (ROOT / "conductor/verification/track-09-20261219/ed-activity/source-lock.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != ED_LOCK:
        raise ValueError("changed ED reference lock")
    return {row["id"]: row for row in json.loads(raw)["sources"]}


def ed_references() -> list[Asset]:
    entries = ed_entries()
    return [Asset(key, kind, entries[key]["url"], entries[key]["bytes"], entries[key]["sha256"])
            for key, kind in (("cc4", "terms"), ("dictionary", "support"), ("catalogue", "catalogue"))]


def ed_quarters(raw: bytes) -> dict[str, str | None]:
    """Preserve the exact four-link rule. Label hints never qualify a quarter."""
    return ed_listing(raw)[0]


def _ed_periods(label: str) -> set[str]:
    """Find explicit quarter-end month/year or Qn/year tokens, without inferring dates."""
    if not isinstance(label, str):
        return set()
    matches = re.findall(
        r"(?<![A-Za-z0-9])(mar(?:ch)?|jun(?:e)?|sep(?:t(?:ember)?)?|dec(?:ember)?|q[1-4])"
        r"[ ._/-]*(?:quarter[ ._/-]+)?(?:20)?([0-9]{2})(?![A-Za-z0-9])",
        label, flags=re.IGNORECASE | re.ASCII)
    months = {"mar": "1", "jun": "2", "sep": "3", "dec": "4"}
    return {"20" + year + "Q" + months.get(key[:3].lower(), key[-1]) for key, year in matches}


def _ed_labels(rows, base, periods):
    """Count label patterns only. Exclude free text, paths and non-catalogue URLs."""
    entries = ed_entries()
    controls = {entries[key]["url"] for key in ("Sep-25", "Dec-25", "Mar-26", "Jun-26")}
    counts = dict.fromkeys(("CSV", "XLS", "XLSX"), 0)
    classified = {key: [] for key in periods}
    other = mixed = skipped = known = 0
    for row in rows:
        prefix = base + row["id"] + "/download/"
        link = row["url"]
        name = link.removeprefix(prefix)
        match = re.fullmatch(r"[a-z0-9][a-z0-9_.-]*\.(csv|xlsx?)", name, re.IGNORECASE | re.ASCII)
        if (not link.startswith(prefix) or not match or row.get("state", "active") != "active"
                or match[1].upper() != row.get("format") or name == "ed_website_descriptions.xlsx"):
            skipped += 1
            continue
        fmt = row["format"]
        counts[fmt] += 1
        known += link in controls
        file_labels = _ed_periods(name)
        title_labels = _ed_periods(row.get("name"))
        labels = file_labels | title_labels
        if len(labels) > 1:
            mixed += 1
        elif not labels or labels.isdisjoint(classified):
            other += 1
        else:
            label, = labels
            evidence = "both" if file_labels and title_labels else "filename" if file_labels else "title"
            classified[label].append({"id": row["id"], "format": fmt, "evidence": evidence,
                                      "url_sha256": hashlib.sha256(link.encode()).hexdigest()})
    return {"known_csv_links": known, "counts": counts, "unexamined": skipped,
            "mixed_labels": mixed, "other_or_unlabelled": other, "reference_period_verified": False,
            "periods": {key: {"count": len(items), "unique": items[0] if len(items) == 1 else None}
                        for key, items in classified.items()}}


def ed_listing(raw: bytes) -> tuple[dict[str, str | None], dict]:
    """Identify links in a matched catalogue. Never open a linked data file."""
    if not __package__ and str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.intervention_history import document

    doc = document(raw)  # Same duplicate-key, error and truncation checks as Track 09.
    json.dumps(doc, allow_nan=False)  # Also reject overflow in otherwise valid exponents.
    dataset = "aa3844e0-1b00-4f7b-be91-ef9fb7592c65"
    base = f"https://www.data.qld.gov.au/dataset/{dataset}/resource/"
    terms, dictionary, _ = ed_references()
    result = doc.get("result")
    if (not isinstance(result, dict) or doc.get("success") is not True or result.get("id") != dataset
            or result.get("state", "active") != "active" or "error" in result
            or not isinstance(result.get("organization"), dict)
            or result["organization"].get("title") != "Queensland Health"
            or result.get("license_url") != terms.url):
        raise ValueError("unexpected ED catalogue authority")
    rows = result.get("resources")
    if not isinstance(rows, list):
        raise ValueError("invalid ED resources")
    declared = result.get("num_resources", len(rows))
    if type(declared) is not int or declared != len(rows):
        raise ValueError("declared ED resource count differs from the listing")
    by_name = {}
    seen = set()
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("url"), str)
                or not isinstance(row.get("id"), str) or row.get("package_id", dataset) != dataset):
            raise ValueError("invalid ED resource identity")
        identity = str(UUID(row["id"]))
        if identity in seen or identity != row["id"]:
            raise ValueError("noncanonical or duplicate ED resource ID")
        seen.add(identity)
        # Recognise potential aliases before insisting on an exact canonical URL.
        path = unquote(urlsplit(row["url"]).path, errors="strict")
        name = path.rstrip("/").rsplit("/", 1)[-1].casefold()
        by_name.setdefault(name, []).append(row)
    fields, = by_name.get("ed_website_descriptions.xlsx", [])
    if (fields["url"] != dictionary.url or fields.get("state", "active") != "active"
            or fields["id"] != dictionary.url.split("/resource/")[1].split("/")[0]):
        raise ValueError("ED dictionary changed")
    links = {}
    for period, suffix in (("2022Q4", "dec22"), ("2023Q3", "sep23"), ("2023Q4", "dec23"), ("2024Q1", "mar24")):
        name = f"ed_hosp_{suffix}.csv"
        if name not in by_name:
            links[period] = None
            continue
        row, = by_name[name]
        identity = row["id"]
        if (row["url"] != f"{base}{identity}/download/{name}" or row.get("format") != "CSV"
                or row.get("state", "active") != "active"):
            raise ValueError("ambiguous or changed ED quarter link")
        links[period] = identity
    return links, _ed_labels(rows, base, links)


CARRIER_SHA = "b09bad83ee39ab2d3713f0d4daee3d2482cb0b4add284cf374558b6f7286cbf0"


def carrier_manifest() -> dict:
    raw = (ROOT / "conductor/verification/track-08-20261219/carrier-editions/sources.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != CARRIER_SHA:
        raise ValueError("changed January inventory manifest")
    return json.loads(raw)["sources"]


def carrier_years() -> list[Asset]:
    entries = carrier_manifest()
    selection = [("rkr.json", "catalogue"), ("guide.pdf", "support")]
    selection += [(f"{carrier}-{year}.csv", "original")
                  for carrier in ("Optus", "Telstra") for year in range(2024, 2027)]
    return [Asset(name, kind, entries[name]["url"], entries[name]["bytes"], entries[name]["sha256"])
            for name, kind in selection]


def band_fields(raw: bytes, carrier: str, year: int, count: int) -> dict:
    """Use the Track 08 schema and validate the file year before reporting column names."""
    if not __package__:
        sys.path.insert(0, str(ROOT))
    from tools.carrier_site_editions import Edition

    edition = Edition(raw, carrier, year)
    if len(edition.rows) != count or edition.year_errors:
        raise ValueError("changed inventory size or year")
    header = next(csv.reader(io.StringIO(raw.decode("latin-1"), newline=""), strict=True))
    fields = [k for k in header if k.startswith(("UMTS", "WCDMA"))]
    if any(not re.fullmatch(r"(?:UMTS|WCDMA)[0-9]+", name) for name in fields):
        raise ValueError("unrecognised inventory field")
    return {"rows": count, "reported_3g_fields": sorted(fields)}


POWER_SHA = "4fc34764e37c4a646ba540eedfb9948ff03af04391b8f94833522fccc9d4a383"


def power() -> list[Asset]:
    raw = (ROOT / "conductor/verification/track-12-20261219/power/sources.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != POWER_SHA:
        raise ValueError("Track 12 power catalogue changed")
    items = json.loads(raw)["sources"]
    return [Asset(key, kind, items[key]["url"], items[key]["bytes"], items[key]["sha256"])
            for key, kind in (("copyright", "terms"), ("report", "support"), ("rin", "original"))]


def reliability_labels(path: Path | io.BytesIO) -> dict[str, int]:
    """Count literal, non-formula worksheet cells in the exact public RIN workbook."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    labels = {"SAIDI": 0, "SAIFI": 0}

    def text(node):
        # The descendants of rPh are pronunciations, not displayed text.
        plain, runs = node.findall(ns + "t"), node.findall(ns + "r")
        if len(plain) > 1 or (plain and runs):
            raise ValueError("ambiguous literal text")
        if plain:
            return plain[0].text or ""
        parts = []
        for run in runs:
            literals = run.findall(ns + "t")
            if len(literals) != 1:
                raise ValueError("invalid rich text run")
            parts.append(literals[0].text or "")
        return "".join(parts)

    with zipfile.ZipFile(path) as book:
        sheets = [n for n in book.namelist() if re.fullmatch(r"xl/worksheets/sheet[1-9][0-9]*\.xml", n)]
        shared = "xl/sharedStrings.xml"
        names = [*sheets, shared] if shared in book.namelist() else sheets
        if (not 1 <= len(sheets) <= 128 or any(book.namelist().count(n) != 1 for n in names)
                or sum(book.getinfo(n).file_size for n in names) > 64 * 1024 * 1024):
            raise ValueError("unexpected workbook members")
        table = []
        if shared in names:
            strings = ET.fromstring(book.read(shared))
            if strings.tag != ns + "sst":
                raise ValueError("unexpected string table")
            table = [text(node) for node in strings.findall(ns + "si")]
        for sheet in sheets:
            root = ET.fromstring(book.read(sheet))
            data = root.findall(ns + "sheetData")
            if root.tag != ns + "worksheet" or len(data) != 1:
                raise ValueError("missing or duplicate worksheet data")
            for cell in data[0].iterfind(ns + "row/" + ns + "c"):
                if cell.find(ns + "f") is not None:
                    continue
                if cell.get("t") == "s":
                    if len(cell.findall(ns + "v")) != 1 or cell.find(ns + "is") is not None:
                        raise ValueError("ambiguous shared cell")
                    index = cell.findtext(ns + "v", "")
                    if not re.fullmatch(r"[0-9]{1,8}", index) or int(index) >= len(table):
                        raise ValueError("invalid shared string index")
                    value = table[int(index)]
                elif cell.get("t") == "inlineStr":
                    inline = cell.findall(ns + "is")
                    if len(inline) != 1 or cell.find(ns + "v") is not None:
                        raise ValueError("invalid inline cell")
                    value = text(inline[0])
                else:
                    continue
                for key in labels:
                    labels[key] += bool(re.search(r"\b" + key + r"\b", value, re.IGNORECASE))
    return labels


def foundation(group: str) -> list[Asset]:
    raw = (ROOT / "conductor/verification/track-00-source-availability.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != FOUNDATION_SHA:
        raise ValueError("Track 00 source receipt changed")
    sources = json.loads(raw)["source_updates"]
    if group == "abs-gcp-qld":
        item, = sources["ABS_DATAPACKS"]["qualified_assets"]
        return [Asset(item["source_id"], "original", item["asset_url"], item["asset_bytes"],
                      item["asset_sha256"], (item["terms_bytes"], item["terms_sha256"]))]
    if group == "acma-rrl-docs":
        docs = {row["file"]: row for row in sources["ACMA_RRL_LICENSE"]["evidence"]}
        return [Asset(name, kind, docs[name]["url"], docs[name]["bytes"], docs[name]["sha256"])
                for name, kind in (("rrl-terms.txt", "terms"), ("rrl-format.xlsx", "support"))]
    raise ValueError("unknown Track 00 source")


def embedded_match(path: Path | io.BytesIO, terms: tuple[int, str]) -> dict:
    """Only inspect members of the expected size inside an already verified archive."""
    length, expected = terms
    result = {"expected_bytes": length, "expected_sha256": expected, "exact": False}
    try:
        with zipfile.ZipFile(path) as archive:
            files = [f for f in archive.infolist() if f.file_size == length and not f.is_dir()]
            result["candidate_count"] = len(files)
            matches = sum(hashlib.sha256(archive.read(member)).hexdigest() == expected
                          for member in files)
            result.update(matches=matches, exact=matches == 1)
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error):
        result["format_error"] = True
    return result


def select(group: str) -> list[Asset]:
    if group not in GROUPS:
        raise ValueError("unknown intake packet group")
    assets = {}
    supporting = []
    for name, expected in LOCKS.items():
        raw = (ROOT / "conductor/protocols" / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("intake packet differs from its reviewed edition")
        packet = json.loads(raw)
        assets.update((item["source_id"], item) for item in packet["assets"])
        supporting.extend(packet.get("supporting_evidence", []))

    sources = [assets[name] for name in GROUPS[group]]
    terms = {(s["terms_url"], s["terms_sha256"]) for s in sources}
    result = [Asset(s["source_id"], "original", s["source_url"], s["bytes"], s["sha256"])
              for s in sources]
    if group == "abs-geography":
        # This earlier 98,540-byte edition has a different digest from the SEIFA terms.
        (url, digest), = terms
        result.append(Asset("ABS_GEO_TERMS", "terms", url, 98540, digest))
    else:
        prefix = group.split("-")[0].upper() + "_"
        selected = {row["id"]: row for row in supporting if row["id"].startswith(prefix)}
        # The METEOR definitions have their own terms alongside the AIHW workbook.
        for row in selected.values():
            link = row.get("rights", {}).get("terms_source_id")
            if link:
                linked = selected[prefix + link]
                terms.add((linked["source_url"], linked["sha256"]))
        for row in selected.values():
            pair = row["source_url"], row["sha256"]
            kind = "terms" if pair in terms else "support"
            result.append(Asset(row["id"], kind, pair[0], row["bytes"], pair[1]))
    if terms != {(r.url, r.digest) for r in result if r.kind == "terms"}:
        raise ValueError("missing terms for a selected original")
    return result


def command(row: Asset, path: Path) -> list[str]:
    # The largest group has eight objects. Bound each attempt including retries.
    dictionary = row.name == "dictionary"
    if dictionary and row != ed_references()[1]:
        raise ValueError("unrecognised dictionary edition")
    search = row.name in JASPER_CATALOGUES
    if search and row not in jasper_references()[2:]:
        raise ValueError("unrecognised Jasper catalogue request")
    handoff = dictionary or search
    direct = (row.name in WORKFORCE_IDS or row.name in MBS_SUPPORT
              or row.name == "cc_au" or row.url.startswith("https://data.gov.au/")
              or row.name in JASPER_IDS or row.embedded_terms is not None or row.name in ("rrl-terms.txt", "rrl-format.xlsx")
              or (row.name in ("cc4", "catalogue") and row in ed_references())
              or row.url.startswith("https://www.aer.gov.au/"))
    # The ED workbook and five reviewed searches may take one HTTPS hop.
    # No forwarded credentials. Discard headers and all location details.
    redirects = "1" if handoff else ("0" if direct else "3")
    summary = "%{http_code}:%{num_redirects}" if handoff else "%{http_code}"
    return ["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
            "--location", "--max-redirs", redirects, "--silent", "--fail",
            "--connect-timeout", "8", "--max-time", "38", "--retry", "2",
            "--retry-max-time", "42", "--max-filesize", str(row.size + 1048576),
            "--output", str(path), "--write-out", summary, "--", row.url]


def fetch(row: Asset, path: Path) -> subprocess.CompletedProcess:
    require_manual_main()
    return subprocess.run(command(row, path), capture_output=True, timeout=53, check=False)


def observe(row: Asset, scratch: Path, *, screen: str | None = None,
            catalogues: dict[str, bytes] | None = None) -> dict:
    if catalogues is not None and (screen or row not in jasper_references()[2:]):
        raise ValueError("unexpected Jasper reference")
    if screen is not None and not (
        (screen == "qld-ed-quarters" and row == ed_references()[-1])
        or (screen == "sa-mbs-months" and row == medicare_references()[-1])
        or (screen == "accc-site-years" and row in carrier_years()[2:])
        or (screen == "aer-ergon-rin" and row == power()[-1])
    ):
        raise ValueError("structure check is not bound to this source")
    outcome = {"id": row.name, "kind": row.kind, "expected_bytes": row.size,
               "expected_sha256": row.digest, "exact": False}
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        path = Path(directory) / "response"
        try:
            response = fetch(row, path)
        except subprocess.TimeoutExpired:
            return {**outcome, "error": "deadline"}
        status = response.stdout
        if row.name == "dictionary" or row.name in JASPER_CATALOGUES:
            parsed = re.fullmatch(rb"([0-9]{3}):([01])", status)
            if not parsed:
                return {**outcome, "curl_exit": response.returncode, "error": "invalid_handoff_summary"}
            status = parsed[1]
            outcome["redirects"] = int(parsed[2])
        elif not re.fullmatch(rb"[0-9]{3}", status):
            return {**outcome, "curl_exit": response.returncode, "error": "invalid_http_summary"}
        outcome.update(curl_exit=response.returncode, http_status=status.decode("ascii"))
        if response.returncode or status != b"200":
            return outcome
        if not path.is_file():
            return {**outcome, "error": "missing_response"}
        # Reuse the same bounded bytes for size, digest and any structural check.
        # Large files without a reader can still be hashed incrementally.
        body = None
        with path.open("rb") as stream:
            if screen or row.embedded_terms or catalogues is not None:
                limit = min(16 * 1024 * 1024, row.size + 1048576)
                body = stream.read(limit + 1)
                if len(body) > limit:
                    return {**outcome, "error": "structure_input_too_large"}
                size, actual = len(body), hashlib.sha256(body).hexdigest()
            else:
                size, digest = 0, hashlib.sha256()
                while block := stream.read(1048576):
                    size += len(block)
                    digest.update(block)
                actual = digest.hexdigest()
        exact = size == row.size and actual == row.digest
        if exact and catalogues is not None:
            catalogues[row.name] = body
        if exact and row.embedded_terms:
            outcome["embedded_terms"] = embedded_match(io.BytesIO(body), row.embedded_terms)
        if exact and screen == "qld-ed-quarters":
            try:
                outcome["quarter_resources"], outcome["quarter_label_check"] = ed_listing(body)
            except (ValueError, RecursionError):
                outcome["error"] = "unverified_quarter_catalogue"
        elif exact and screen == "sa-mbs-months":
            try:
                outcome["month_resources"] = medicare_months(body)
            except (ValueError, RecursionError):
                outcome["error"] = "unverified_medicare_catalogue"
        elif exact and screen == "accc-site-years":
            carrier, year = row.name.removesuffix(".csv").split("-")
            try:
                outcome["schema"] = band_fields(body, carrier, int(year),
                                                carrier_manifest()[row.name]["data_rows"])
            except (ValueError, csv.Error):
                outcome["error"] = "unverified_inventory_structure"
        elif exact and screen == "aer-ergon-rin":
            try:
                outcome["label_cells"] = reliability_labels(io.BytesIO(body))
            except (ValueError, KeyError, ET.ParseError, zipfile.BadZipFile, RuntimeError, zlib.error):
                outcome["error"] = "unreadable_workbook_structure"
        return {**outcome, "observed_bytes": size, "observed_sha256": actual, "exact": exact}


def check(rows: list[Asset], receipt: Path, identity: dict, scratch: Path) -> int:
    group = identity.get("source")
    if not isinstance(group, str):
        raise ValueError("a reviewed group is required")
    documents = group == "acma-rrl-docs"
    pack = group == "abs-gcp-qld"
    energy = group == "aer-ergon-rin"
    annual = group == "accc-site-years"
    ed = group == "qld-ed-quarters"
    jasper = group == "dea-jasper"
    medicare = group == "sa-mbs-months"
    workforce = group == "hwd-references"
    if workforce:
        if rows != workforce_references():
            raise ValueError("expected the exact workforce notice, methods and two summaries")
    elif medicare:
        if rows != medicare_references():
            raise ValueError("expected Medicare terms, support and catalogue only")
    elif jasper:
        if rows != jasper_references():
            raise ValueError("expected the locked terms, guide and five searches")
    elif ed:
        if rows != ed_references():
            raise ValueError("expected ED deed, dictionary and catalogue")
    elif annual:
        if rows != carrier_years():
            raise ValueError("expected the six January editions and reference documents")
    elif energy:
        if rows != power():
            raise ValueError("expected the reviewed AER selection")
    elif documents or pack:
        if rows != foundation(group):
            raise ValueError("expected the exact Track 00 selection")
    elif rows != select(group) or not {"original", "terms"}.issubset({r.kind for r in rows}):
        raise ValueError("expected the exact intake packet with source and terms")
    results = []
    data = {**identity, "status": "identity_checks_pending", "observations": results,
            "publication_authorised": False, "analytical_admission": False,
            "hub_bytes_uploaded": 0, "source_exact": False, "terms_exact": False}

    if workforce:
        data.update(workforce_lock_sha256=WORKFORCE_SHA, redistribution_authorised=False,
                    staffing_estimated=False, common_period_verified=False)
    if jasper:
        catalogues = {}
        data.update(jasper_lock_sha256=JASPER_LOCK, calendar=None, catalogue_exact=False,
                    raster_support_verified=False, water_change=None, calibration_authorised=False,
                    redistribution_authorised=False)
    if medicare:
        data.update(mbs_lock_sha256=MBS_LOCK, catalogue_exact=False, month_resources=None,
                    service_dates_identified=False, redistribution_authorised=False)
    if ed:
        data.update(ed_lock_sha256=ED_LOCK, catalogue_exact=False, quarter_resources=None, quarter_label_check=None,
                    redistribution_authorised=False, calibration_authorised=False)
    if annual:
        data.update(carrier_manifest_sha256=CARRIER_SHA, catalogue_exact=False,
                    redistribution_authorised=False, service_dates_identified=False,
                    reliance_identified=False)
    if energy:
        data.update(power_catalogue_sha256=POWER_SHA, reliability_estimates_admitted=False,
                    redistribution_authorised=False, label_cells=None)

    def save():
        temporary = scratch / "packet-status.tmp"
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        temporary.replace(receipt)

    save()
    for row in rows:
        if workforce and results and not results[0]["exact"]:
            break
        if jasper and row.kind == "catalogue" and all(r["exact"] for r in results):
            results.append(observe(row, scratch, catalogues=catalogues))
        elif (ed or medicare) and row.kind == "catalogue" and all(r["exact"] for r in results):
            observation = observe(row, scratch, screen=group)
            field = "quarter_resources" if ed else "month_resources"
            data[field] = observation.pop(field, None)
            if ed:
                data["quarter_label_check"] = observation.pop("quarter_label_check", None)
            results.append(observation)
        elif annual and row.kind == "original" and all(r["exact"] for r in results[:2]):
            results.append(observe(row, scratch, screen=group))
        elif energy and row.kind == "original" and all(r["exact"] for r in results):
            observation = observe(row, scratch, screen=group)
            data["label_cells"] = observation.pop("label_cells", None)
            results.append(observation)
        else:
            results.append(observe(row, scratch))
        save()
    for label, kind in (("source", "original"), ("terms", "terms"), ("support", "support")):
        matches = [r["exact"] for r in results if r["kind"] == kind]
        data[label + "_exact"] = all(matches) if matches else None
    if pack:
        data["terms_exact"] = results[0].get("embedded_terms", {}).get("exact", False)
    if documents or workforce:
        data["source_exact"] = False
    passed = all(r["exact"] for r in results) and data["terms_exact"] is True
    data["status"] = "packet_incomplete_or_changed"
    if workforce:
        if not data["terms_exact"]:
            data["status"] = "workforce_notice_unverified"
        elif passed:
            data["status"] = "workforce_references_only"
    elif jasper:
        data["source_exact"] = False
        data["catalogue_exact"] = all(r["exact"] for r in results[2:])
        if passed:
            try:
                data["calendar"] = jasper_calendar(catalogues)
            except ValueError:
                data["status"] = "unverified_catalogue_calendar"
                passed = False
            else:
                data["status"] = "matched_catalogue_calendar_only"
    elif medicare:
        data["source_exact"] = False
        data["catalogue_exact"] = results[-1]["exact"]
        if passed:
            links = data["month_resources"]
            passed = links is not None and set(links) == set(MBS_WINDOWS) and all(links.values())
            data["status"] = "month_references_matched_only" if passed else "month_references_incomplete"
    elif ed:
        data["source_exact"] = False
        data["catalogue_exact"] = results[-1]["exact"]
        if passed:
            links = data["quarter_resources"]
            passed = links is not None and len(links) == 4 and all(links.values())
            data["status"] = "quarter_references_matched_only" if passed else "quarter_references_incomplete"
    elif annual:
        data["catalogue_exact"] = results[0]["exact"]
        data["terms_exact"] = False  # Licence ID in the catalogue, no legal-code match.
        passed = all(r["exact"] for r in results) and all(r.get("schema") for r in results[2:])
        if passed:
            data["status"] = "annual_schema_matched_only"
    elif energy and passed:
        passed = data["label_cells"] is not None
        data["status"] = "matched_label_screen_only" if passed else "workbook_screen_failed"
    elif passed:
        data["status"] = ("reference_documents_matched_no_technical_archive" if documents else
                          "packet_matched_rights_and_readback_pending")
    save()
    return 0 if passed else 1


def require_manual_main() -> None:
    required = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "edithatogo/digitalequity",
                "GITHUB_REPOSITORY_ID": "1497110892", "GITHUB_REF": "refs/heads/main",
                "GITHUB_EVENT_NAME": "workflow_dispatch"}
    if any(os.environ.get(key) != value for key, value in required.items()):
        raise ValueError("read-only intake requires the trusted main workflow")


def trusted_dispatch() -> tuple[Path, Path, dict]:
    require_manual_main()
    root = Path(os.environ["RUNNER_TEMP"])
    receipt = root / "hf-source-preflight/receipt.json"
    current = json.loads(receipt.read_bytes())
    identity = {"schema_version": "1.0.0", "git_revision": os.environ["GITHUB_SHA"],
                "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
                "event": "workflow_dispatch"}
    if (current.get("status") != "offline_packet_verified_live_recovery_not_run"
            or any(current.get(key) != value for key, value in identity.items())):
        raise ValueError("preflight receipt does not match this dispatch")
    return root, receipt, identity


def main(group: str) -> int:
    root, receipt, identity = trusted_dispatch()
    if group == "hwd-references":
        return check(workforce_references(), receipt, {**identity, "source": group}, root)
    if group == "sa-mbs-months":
        return check(medicare_references(), receipt, {**identity, "source": group}, root)
    if group == "dea-jasper":
        return check(jasper_references(), receipt, {**identity, "source": group}, root)
    if group == "qld-ed-quarters":
        return check(ed_references(), receipt, {**identity, "source": group}, root)
    if group == "accc-site-years":
        return check(carrier_years(), receipt, {**identity, "source": group}, root)
    if group == "aer-ergon-rin":
        return check(power(), receipt, {**identity, "source": group}, root)
    if group in ("acma-rrl-docs", "abs-gcp-qld"):
        return check(foundation(group), receipt, {**identity, "source": group,
                     "foundation_sha256": FOUNDATION_SHA}, root)
    rows = select(group)
    return check(rows, receipt, {**identity, "source": group, "packets": LOCKS}, root)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("select one reviewed group")
    raise SystemExit(main(sys.argv[1]))
