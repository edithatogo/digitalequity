# SPDX-License-Identifier: Apache-2.0
"""Check named Queensland reporting units and read only supplied ED totals."""

import argparse
import csv
import json
import re
import subprocess
import sys
from io import BytesIO, StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition
from tools.intervention_history import (
    _write_output,
    checked_read,
    digest,
    document,
    json_bytes,
)
from tools.source_readiness import verify_sources

EVIDENCE = ROOT / "conductor/verification/track-09-20261219/ed-activity"
LOCK = "677700592949056d0f16b5face77e35202d0d0b2e951a7e783b6e117a125f811"
HEADER = "96682ceb52c06813b9382b1d3a9a09ee99107fe0f107a72d2ace7c31f4d87a7f"
DEFINITIONS = "aaeba49342373473cec25bcf078ea404bbf0a9a1209b0ebf0649be4aea5c088c"
QUARTERS = ("Sep-25", "Dec-25", "Mar-26", "Jun-26")
CAIRNS = {"211": "Atherton", "212": "Babinda", "214": "Cairns", "222": "Innisfail",
          "223": "Mareeba", "224": "Mossman", "227": "Tully"}
CAPE = {"213": "Bamaga", "216": "Cooktown", "226": "Thursday Island", "228": "Weipa"}
ABSENT = {"220": "Gordonvale", "221": "Herberton"}
SELECTED = CAIRNS | CAPE | {"99999": "Queensland"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def check_code(page, code, name):
    matches = re.findall(rf"\b{code.zfill(5)}[ \t]+(.+)$", page, re.MULTILINE)
    check([" ".join(m.split()) for m in matches] == [name.upper() + " HOSPITAL"],
          "reference code and hospital name disagree")


def verify_reference(raw):
    pages = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw, capture_output=True,
                           timeout=30, check=True).stdout.decode().split("\f")
    check(len(pages) >= 103 and "2025-2026" in pages[0] and "V1.0" in pages[0]
          and "Attribution 3.0 Australia" in pages[1], "wrong Appendix A")
    for page, units in ((86, CAIRNS | ABSENT), (103, CAPE)):
        for code, name in units.items():
            check_code(pages[11], code, name)
            check_code(pages[page - 1], code, name)


def dictionary(raw):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        fields = list(book["Sheet1"].iter_rows(max_row=6, values_only=True))
        check(digest(json.dumps(fields, separators=(",", ":")).encode()) == DEFINITIONS,
              "facility, period, triage or attendance definition changed")
    finally:
        book.close()


def selected(rows, quarter, selection):
    groups, result = {}, {}
    for line, row in enumerate(rows, 2):
        check(len(row) == 15 and row[2] == quarter, "unexpected table width or reference period")
        code, name, _, triage, total = row[:5]
        check(re.fullmatch(r"[1-9][0-9]{0,4}", code), "non-canonical facility code")
        check(code not in ABSENT and name not in ABSENT.values(), "previously absent facility now listed")
        if code not in selection and name not in selection.values():
            continue
        check(selection.get(code) == name, "facility code or name changed")
        seen = groups.setdefault(code, set())
        check(triage not in seen, "duplicate triage row")
        seen.add(triage)
        if triage == "ALL":
            check(re.fullmatch(r"0|[1-9][0-9]*", total), "attendance total withheld or invalid")
            result[code] = {"line": line, "attendances": int(total)}
    check(result.keys() == selection.keys() and all(g == {"1", "2", "3", "4", "5", "ALL"} for g in groups.values()),
          "missing reporting unit or invalid triage groups")
    return result


def extract(root):
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK))
    verified = verify_sources(lock, root)
    items = {s["id"]: s for s in lock["sources"]}

    def raw(identity):
        entry = items[identity]
        return read_edition(root / entry["path"], entry["bytes"], entry["sha256"])

    dataset = document(raw("catalogue"))["result"]
    urls = [r["url"] for r in dataset["resources"]]
    check(dataset["organization"]["title"] == "Queensland Health" and dataset["license_url"] == items["cc4"]["url"]
          and all(urls.count(items[k]["url"]) == 1 for k in (*QUARTERS, "dictionary")), "wrong catalogue")
    dictionary(raw("dictionary"))
    verify_reference(raw("appendix"))
    totals = {}
    for month in QUARTERS:
        rows = csv.reader(StringIO(raw(month).decode()), strict=True)
        check(digest(",".join(next(rows)).encode()) == HEADER, "ED fields changed")
        totals[month] = selected(rows, month, SELECTED)
    return {"schema": "digitalequity.qld-ed-attendance.v1", "source_lock_sha256": LOCK,
            "sources": verified, "review": document(raw("review")), "unit": "ED attendances",
            "native_labels": SELECTED, "not_listed": ABSENT, "all_triage_totals": totals,
            "regional_aggregate": None, "resident_rate": None, "current_operation": None,
            "capacity": None, "source_admitted": False, "release_authorised": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = extract(args.source_root)
    _write_output(args.output, report)
    print(digest(json_bytes(report)))
