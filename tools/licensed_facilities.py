# SPDX-License-Identifier: Apache-2.0
"""Compare two dated public registers in memory. Export aggregate checks only."""

import argparse
import json
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition
from tools.health_atlas_readiness import FACILITY
from tools.intervention_history import (
    _write_output,
    checked_read,
    digest,
    document,
    json_bytes,
)
from tools.source_readiness import verify_sources

EVIDENCE = ROOT / "conductor/verification/track-09-20261219/licensed-facilities"
LOCK_SHA = "e67c1e54c3572de596a6901d67a775011e5e9d60487c96343ea4d3bf4cf1247a"
HEADERS = "b59e67e180b55c87e957af0be5f9cde7a23565a5d67955d13d0bf7765fd64a1c"
DEFINITIONS = "4af227ca2d1c1e8719586db45161423383ee46b3b12ba36125465e0e54f1ae03"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def key(value):
    check(isinstance(value, str) and value.strip(), "empty identity component")
    usual = " ".join(unicodedata.normalize("NFC", value).split()).casefold()
    check(not any(marker in usual for marker in ("@", "://", "www.")), "contact field outside scope")
    return usual


@dataclass(frozen=True, repr=False)
class Listing:
    name: str
    address: str
    postcode: str | None
    provider: str | None
    category: str | None


def record(name, address, provider=None, category=None):
    value = key(address)
    match = re.fullmatch(r".+ qld(?: (4[0-9]{3}))?", value)
    check(match, "unrecognised office address ending")
    return Listing(key(name), value, match[1], provider, category)


def private(row):
    check(len(row) == 12 and tuple(row[:2]) == ("PRIVATE", "QLD"), "outside declared comparison population")
    name, provider, street, suburb, postcode = row[2:7]
    check(isinstance(provider, str) and re.fullmatch(r"[0-9]{7}[A-Z]", provider),
          "ambiguous hospital identifier")
    check(type(postcode) is int and 4000 <= postcode <= 4999, "unexpected declared postcode")
    check(isinstance(row[9], str) and re.fullmatch(r"[A-G] - .+", row[9]), "unrecognised class")
    return record(name, f"{key(street)} {key(suburb)} QLD {postcode}", provider, row[9][0])


def page_rows(page, words):
    # This edition has 9.6–9.8 point line wraps and at least 13.4 points between
    # records. Group columns together before splitting words by horizontal position.
    body = sorted((y, x, text) for y, x, text in words
                  if (100 if page == 1 else 32) < y < 532 and x < 418)
    lines, previous = [], 0
    for y, x, text in body:
        gap = y - previous
        if gap > 13:
            check(60 <= x <= 61, "missing organisation column")
            lines.append(([], []))
        else:
            check(gap == 0 or 9.5 <= gap <= 10, "unreviewed vertical spacing")
        previous = y
        lines[-1][int(x >= 201)].append(text)
    return [record(" ".join(name), " ".join(address)) for name, address in lines]


def licensed(raw):
    # Only the checked PDF goes to Poppler. No extracted XML, contacts or
    # reproduction of the source table is written to disk.
    output = subprocess.run(["pdftotext", "-bbox", "-", "-"], input=raw, capture_output=True,
                            timeout=30, check=True)
    pages = ET.fromstring(output.stdout).findall(".//{*}page")
    check(len(pages) == 6, "unexpected number of pages")
    records = []
    for i, page in enumerate(pages, 1):
        check((float(page.get("width")), float(page.get("height"))) == (792, 594), "page size changed")
        words = sorted((round(float(w.get("yMin")), 1), float(w.get("xMin")), w.text)
                       for w in page.findall(".//{*}word"))
        if i == 1:
            header = " ".join(t for y, x, t in words if y < 100 and x < 418)
            check(header == "Licenced Facilities List Organisation name Office address", "incorrect register")
        check(" ".join(t for y, x, t in words if y > 532) == "20 October 2026", "unexpected edition date")
        records.extend(page_rows(i, words))
    names = [r.name for r in records]
    check(len(records) == 127 and names == sorted(names), "licensed register coverage or order changed")
    return records


def fingerprint(values):
    return digest(json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode())


def declarations(raw):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        check(book.sheetnames == ["Declared Hospitals"], "wrong declaration workbook")
        rows = book.active.values
        check(fingerprint(next(rows)) == HEADERS, "declaration labels changed")
        providers, categories, result = Counter(), set(), []
        for row in rows:
            # Identifiers outside this scope can be repeated or combined.
            # Check ambiguity against the whole column. Do not deduplicate.
            providers.update(re.findall(r"[0-9]{7}[A-Z]", row[3]))
            if row[:2] == ("PRIVATE", "QLD"):
                result.append(private(row))
                categories.add(row[9])
        check(len(result) == 133 and all(providers[item.provider] == 1 for item in result),
              "missing or ambiguous Queensland declaration")
        check(fingerprint(sorted(categories)) == DEFINITIONS, "changed federal category definitions")
        return result
    finally:
        book.close()


def index(records):
    check(records and len({r.name for r in records}) == len({r.address for r in records}) == len(records),
          "missing list, repeated name or shared address requires review")
    return {r.name: r for r in records}


def compare(licences, declarations):
    state, federal = index(licences), index(declarations)
    check(all(r.provider is None and r.category is None for r in licences), "expected state licence rows")
    check(len({r.provider for r in declarations}) == len(declarations)
          and all(r.provider and r.category and r.postcode for r in declarations),
          "non-unique or incomplete declarations")
    candidates, holds = Counter(), Counter()
    names = state.keys() & federal.keys()
    for name in names:
        a, b = state[name], federal[name]
        if a.address == b.address:
            candidates[b.category] += 1
        elif not a.postcode:
            holds["absent_postcode"] += 1
        elif a.postcode != b.postcode:
            holds["postcode_conflict"] += 1
        else:
            holds["same_postcode_different_address"] += 1
    by_address = {r.address: r.name for r in declarations}
    other = [(r.name, by_address[r.address]) for r in licences
             if r.address in by_address and by_address[r.address] != r.name]
    competing = sum(left in names or right in names for left, right in other)
    return {
        "listed_organisations": len(state), "private_qld_declarations": len(federal),
        "common_names": len(names), "state_only_names": len(state) - len(names),
        "federal_only_names": len(federal) - len(names),
        "exact_name_and_address_candidates": candidates.total(),
        "candidate_categories": dict(sorted(candidates.items())),
        "same_postcode_different_address": holds["same_postcode_different_address"],
        "postcode_conflict": holds["postcode_conflict"], "absent_postcode": holds["absent_postcode"],
        "different_name_same_address": len(other), "competing_address_for_name_match": competing,
        "operating_count": None, "service_capacity": None, "source_admitted": False, "release_authorised": False,
    }


def extract(root):
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))
    checked = verify_sources(lock, root)
    files = {s["id"]: s for s in lock["sources"]}

    def raw(identity):
        entry = files[identity]
        return read_edition(root / entry["path"], entry["bytes"], entry["sha256"])

    assessment = document(raw("review"))
    check(set(assessment["facility_checks"]) == set(FACILITY), "facility checks changed")
    check(b"20 October 2026" in raw("licensed_notice") and b"18 December 2026" in raw("declared_notice"),
          "edition notices disagree")
    return {"schema": "digitalequity.qld-licence-comparison.v1", "source_lock_sha256": LOCK_SHA,
            "sources": checked, "review": assessment, **compare(licensed(raw("licensed")), declarations(raw("declared")))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = extract(args.source_root)
    _write_output(args.output, report)
    print(digest(json_bytes(report)))
