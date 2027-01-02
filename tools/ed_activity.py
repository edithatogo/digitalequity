# SPDX-License-Identifier: Apache-2.0
"""Check named Queensland reporting units and read only supplied ED totals."""

import argparse
import csv
import json
import math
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

# Exact recovered editions; these do not alter the current extractor or the
# earlier failed layout predicates. The workbook has no physical header.
HISTORICAL_HEADER = (
    "Facility/HHS Code", "Facility/HHS Desc", "Last Month in QTR", "Triage Category",
    "Number of Attendances", "Variation in the number of attendances (%)",
    "Patients Seen within clinically recommended times (%)", "Median Waiting time to treatment (minutes)",
    "Patients who did not wait for treatment (%)", "Patients admitted from the Emergency Department (%)",
    "Admissions to hospital within 4 hours (%)", "Patients whose ED stay was within 4 hours (%)",
    "Number of patients who left after treatment commenced",
    "Percentage of patients who left after treatment commenced (%)",
    "Number of patients who did not wait for treatment", "Median Wait Traffic Light",
)
HISTORICAL_DICTIONARY = (13361, "b2ed005825516754a8a3337ea56c6346922add0be34cd1fc1dcf9c88951bcbbe")
HISTORICAL_EDITIONS = {
    "2022Q4": dict(bytes=69622, sha256="ba60a501bf3fe6ae88562bc8a1413ad79e45906b1129489045d6af89ffaf6e9f",
                   format="XLSX", literal="DEC 2022", start="2022-10-01", end_exclusive="2023-01-01"),
    "2023Q3": dict(bytes=41865, sha256="bad7588a75ad1c1008284a3f639f2332ee35aa0dfbe88752d97a39e0ccc34e12",
                   format="CSV", literal="Sep-23", start="2023-07-01", end_exclusive="2023-10-01"),
    "2023Q4": dict(bytes=43352, sha256="af1abae575c83855b75b6b19639a453359a06a4b6aaec84b32f86cb2ff787bc4",
                   format="CSV", literal="Dec-23", start="2023-10-01", end_exclusive="2024-01-01"),
    "2024Q1": dict(bytes=43448, sha256="3bb27d49cb35137d0d8779ee8cc4efd6335de1f3e3c914caa28b65cee281df9c",
                   format="CSV", literal="Mar-24", start="2024-01-01", end_exclusive="2024-04-01"),
}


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


def dictionary(raw, *, historical=False):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        fields = list(book["Sheet1"].iter_rows(max_row=6, values_only=True))
        check(digest(json.dumps(fields, separators=(",", ":")).encode()) == DEFINITIONS,
              "facility, period, triage or attendance definition changed")
        if historical:
            rows = list(book["Sheet1"].iter_rows(values_only=True))
            check(len(rows) == 17 and rows[0] == ("_id", "column", "headings", "description")
                  and all(len(row) == 4 and type(row[1]) is int for row in rows[1:])
                  and [(row[1], row[2]) for row in rows[1:]] == list(enumerate(HISTORICAL_HEADER, 1)),
                  "historical dictionary ordinals or headings changed")
    finally:
        book.close()


def _historical_workbook(raw, period):
    """Use existing literal-cell checks; only the declared shared-string period is accepted."""
    from openpyxl import load_workbook
    from zipfile import ZipFile
    from tools import verify_ed_layouts as layouts

    check(layouts.files.shape("XLSX", raw), "historical workbook container changed")
    with ZipFile(BytesIO(raw)) as archive:
        items = archive.infolist()
        check(len(items) <= 128 and sum(item.file_size for item in items) <= 16 * 1024 * 1024,
              "historical workbook limit")
        shared = layouts.shared_literals(archive)
        literals = layouts.literal_sheet(archive.read(layouts.SHEET), shared)
        check(literals and all(kind == "s" and shared[int(value)] == period for kind, value in literals),
              "historical workbook requires the exact shared-string period in every row")
    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        check(book.sheetnames == ["Sheet1"] and len(book.worksheets) == 1,
              "historical workbook requires one Sheet1")
        sheet = book.worksheets[0]
        check(sheet.sheet_state == "visible" and sheet._worksheet_path == layouts.SHEET
              and sheet._shared_strings == shared, "historical workbook sheet or shared text changed")
        sheet.reset_dimensions()
        rows = list(sheet.iter_rows(values_only=True))
        check(len(rows) == len(literals) and all(5 <= len(row) <= 15 for row in rows),
              "historical workbook row or column count changed")
        return [(line, line, list(row) + [None] * (15 - len(row))) for line, row in enumerate(rows, 1)]
    finally:
        book.close()


def historical_rows(raw: bytes, dictionary_raw: bytes, *, edition: str) -> dict:
    """Normalize five native fields from one explicit edition, without admitting a dataset.

    This source adapter is deliberately not wired into the current extraction CLI.
    A caller must retain source/terms locks and obtain separate hosted source-cell,
    suppression, historical identity, triage completeness and scientific reviews.
    Unknown or suppressed attendance cells fail; they are never zero-filled or
    reconstructed. Columns after five are preserved without semantic harmonisation.
    """
    check(type(edition) is str and edition in HISTORICAL_EDITIONS, "unknown historical ED edition")
    spec = HISTORICAL_EDITIONS[edition]
    check(type(raw) is bytes and (len(raw), digest(raw)) == (spec["bytes"], spec["sha256"]),
          "historical source identity changed")
    check(type(dictionary_raw) is bytes and (len(dictionary_raw), digest(dictionary_raw)) == HISTORICAL_DICTIONARY,
          "historical dictionary identity changed")
    dictionary(dictionary_raw, historical=True)
    workbook = spec["format"] == "XLSX"
    if workbook:
        located = _historical_workbook(raw, spec["literal"])
    else:
        check(b"\0" not in raw, "NUL in historical CSV")
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        check(tuple(next(reader, ())) == HISTORICAL_HEADER and reader.line_num == 1,
              "historical CSV header changed")
        located, previous = [], 1
        for row in reader:
            check(len(located) < 8192 and len(row) == 16, "historical CSV row or column limit")
            located.append((previous + 1, reader.line_num, row))
            previous = reader.line_num
    check(0 < len(located) <= 8192, "historical source has no bounded data rows")
    rows, names, seen = [], {}, set()
    for first, last, native in located:
        check(all(type(value) in (str, int, float, type(None))
                  and (type(value) is not float or math.isfinite(value)) for value in native),
              "historical source contains an ambiguous cell type")
        code, name, period, triage, total = native[:5]
        # Numeric cells must already be exact integers. Text codes keep leading zeroes.
        code = str(code) if type(code) is int else code
        triage = str(triage) if type(triage) is int else triage
        total = str(total) if type(total) is int else total
        check(type(code) is str and re.fullmatch(r"[0-9]{1,5}", code), "invalid native reporting-unit code")
        check(type(name) is str and bool(name.strip()) and not any(c in name for c in "\r\n\0"),
              "missing or ambiguous native reporting-unit name")
        check(period == spec["literal"] and type(triage) is str and triage in {"1", "2", "3", "4", "5", "ALL"},
              "historical period or triage changed")
        check(type(total) is str and re.fullmatch(r"0|[1-9][0-9]*", total), "attendance total withheld or invalid")
        check(names.setdefault(code, name) == name and (code, triage) not in seen,
              "duplicate or inconsistent native reporting-unit identity")
        seen.add((code, triage))
        rows.append(dict(source_row=first, source_row_end=last, native_values=native,
                         reporting_unit_code=code, reporting_unit_name=name, period=edition,
                         triage_category=triage, attendance_events=int(total)))
    return dict(schema="digitalequity.qld-ed-native-rows.v1", edition=edition,
                source_bytes=spec["bytes"], source_sha256=spec["sha256"], source_format=spec["format"],
                dictionary_bytes=HISTORICAL_DICTIONARY[0], dictionary_sha256=HISTORICAL_DICTIONARY[1],
                source_sheet="Sheet1" if workbook else None, header_row=None if workbook else 1,
                first_data_row=1 if workbook else 2, native_header=None if workbook else list(HISTORICAL_HEADER),
                dictionary_first_five=list(HISTORICAL_HEADER[:5]), unqualified_column_ordinals=list(range(6, 16 if workbook else 17)),
                period=dict(literal=spec["literal"], quarter=edition, start=spec["start"], end_exclusive=spec["end_exclusive"]),
                unit="ED attendance events", rows=rows, historical_identity_qualified=False,
                triage_completeness_qualified=False, regional_aggregate=None, resident_rate=None,
                source_admitted=False, catalogue_registered=False, scientific_accepted=False,
                redistribution_authorised=False, publication_authorised=False)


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
