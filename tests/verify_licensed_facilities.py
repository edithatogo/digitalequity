# SPDX-License-Identifier: Apache-2.0
"""Reproduce the Queensland register overlap using MuPDF, OOXML and in-memory SQL."""

import argparse
import hashlib
import json
import sqlite3
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition

REPORT = (6726, "5f43840e894f17dc2fcb175dffcbcab970a8bdfb19dede66205186821e82b3bb")


def check(ok, error):
    if not ok:
        raise ValueError(error)


def normal(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def state_rows(raw, root):
    # MuPDF requires a seekable PDF. Never reopen a mutable source for parsing.
    with TemporaryDirectory(dir=root) as scratch:
        path = Path(scratch) / "edition.pdf"
        path.write_bytes(raw)
        out = subprocess.run(["mutool", "draw", "-q", "-F", "stext", "-o", "-", str(path)],
                             check=True, timeout=30, capture_output=True)
    pages = ET.fromstring(out.stdout).findall("page")
    check(len(pages) == 6, "wrong page count")
    for page, expected in zip(pages, (21, 24, 22, 24, 23, 13), strict=True):
        lines = []
        for line in page.findall(".//line"):
            left, top, _, _ = map(float, line.get("bbox").split())
            if top < (100 if page.get("id") == "page1" else 32) or top >= 532 or left >= 418:
                continue
            # One MuPDF line spans two columns. Keep the office glyphs only.
            text = "".join(c.get("c") for c in line.findall(".//char") if float(c.get("x")) < 418)
            if text.strip():
                lines.append((top, round(left), text))
        grouped = []
        for y, x, text in sorted(lines):
            check(x in (60, 206, 208), "unrecognised text column")
            if not grouped or y - grouped[-1][0] > 11:
                grouped.append((y, [], []))
            grouped[-1][1 if x == 60 else 2].append(text)
        check(len(grouped) == expected, "changed office rows")
        for _, names, offices in grouped:
            label, office = normal(" ".join(names)), normal(" ".join(offices))
            check(label and office, "blank name or office")
            yield label, office, None if office.endswith(" qld") else office.split()[-1]


def federal_rows(raw):
    with ZipFile(BytesIO(raw)) as book:
        check(ET.fromstring(book.read("xl/tables/table1.xml")).get("ref") == "A1:L1362", "wrong table")
        strings = ["".join(si.itertext()) for si in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        rows = ET.fromstring(book.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
        check(len(rows) == 1362, "incomplete table")
        for row in rows[1:]:
            cells = {}
            for cell in row:
                value = cell.findtext("{*}v")
                cells[cell.get("r")[0]] = strings[int(value)] if cell.get("t") == "s" else value
            if cells["A"] == "PRIVATE" and cells["B"] == "QLD":
                address = normal(" ".join(cells[c] for c in "EFBG"))
                yield normal(cells["C"]), address, cells["G"], cells["D"], cells["J"][0]


def verify(root, path):
    report = json.loads(read_edition(path, *REPORT))
    raw = (ROOT / "conductor/verification/track-09-20261219/licensed-facilities/source-lock.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == report["source_lock_sha256"], "source binding changed")
    files = {item["id"]: read_edition(root / item["path"], item["bytes"], item["sha256"])
             for item in json.loads(raw)["sources"]}
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE q (name TEXT PRIMARY KEY, address TEXT UNIQUE, postcode TEXT)")
        db.execute("CREATE TABLE f (name TEXT PRIMARY KEY, address TEXT UNIQUE, postcode TEXT, id TEXT UNIQUE, tier TEXT)")
        db.executemany("INSERT INTO q VALUES (?,?,?)", state_rows(files["licensed"], root))
        db.executemany("INSERT INTO f VALUES (?,?,?,?,?)", federal_rows(files["declared"]))
        queries = {
            "listed_organisations": "q",
            "private_qld_declarations": "f",
            "common_names": "q JOIN f USING(name)",
            "state_only_names": "q LEFT JOIN f USING(name) WHERE f.name IS NULL",
            "federal_only_names": "f LEFT JOIN q USING(name) WHERE q.name IS NULL",
            "exact_name_and_address_candidates": "q JOIN f USING(name,address)",
            "same_postcode_different_address": "q JOIN f USING(name,postcode) WHERE q.address <> f.address",
            "postcode_conflict": "q JOIN f USING(name) WHERE q.postcode <> f.postcode",
            "absent_postcode": "q JOIN f USING(name) WHERE q.postcode IS NULL",
            "different_name_same_address": "q JOIN f USING(address) WHERE q.name <> f.name",
            "competing_address_for_name_match": (
                "q JOIN f USING(address) WHERE q.name<>f.name AND "
                "(q.name IN (SELECT name FROM f) OR f.name IN (SELECT name FROM q))"
            ),
        }
        for field, clause in queries.items():
            check(report[field] == db.execute("SELECT count(*) FROM " + clause).fetchone()[0], field)
        tiers = dict(db.execute("SELECT tier, count(*) FROM q JOIN f USING(name,address) GROUP BY tier"))
        check(tiers == report["candidate_categories"], "federal categories differ")
        check(not report["source_admitted"] and not report["release_authorised"]
              and report["operating_count"] is None and report["service_capacity"] is None, "overstatement")
        return {"inventory_and_overlap_checks": len(queries), "category_checks": len(tiers)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source_root, args.report)))
