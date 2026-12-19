# SPDX-License-Identifier: Apache-2.0
"""Offline GP consistency challenge. A successful replay preserves the 2024 hold."""
import argparse
from contextlib import ExitStack, closing
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import sys

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

LOCK = ROOT / "conductor/verification/track-09-20261219/headcount/source-lock.json"
LOCK_SHA256 = "662382ef3354ea3a36483dd4960b89883d15c307d85ce43ec154b8ae89384419"
PLACES = ("NSW", "Vic", "Qld", "WA", "SA", "Tas", "ACT", "NT", "Aust")
FIELDS = ("Table_Number", "Year", "Measure", "Age", "Sex", "Indigenous_Status", "Remoteness",
          "SEIFA_IRSD", "Year_Dollars", *(f"Description{i}" for i in range(1, 8)), "Uncertainty",
          "Data_Source", "Unit", *PLACES[:-1], "Other", "Total", "Aus Gov", "Aust")
# Title, CSV subgroup, first published row, first calendar year reviewed.
TABLES = {
    "10A.8": ("Availability of GPs (number and rate)", "All people", 5, 2014),
    "10A.20": ("Availability of female GPs", "Females", 4, 2015),
    "10A.21": ("Availability of male GPs", "Males", 4, 2015),
}
PC_NOTES = {41: "distinctly counted", 42: "FTE numbers", 43: "MBS Online",
            44: "billing amount", 45: "Medicare", 46: "three months", 48: "Jervis Bay"}
HWD_NOTES = {14: "calendar year 2024", 29: "billing amount", 30: "Multi state",
             31: "3 month processing lag", 78: "Territory breakdown exclude", 82: "Jervis Bay"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_lock():
    return document(checked_read(LOCK, LOCK_SHA256))


def verified_sources(root, entries):
    """Check every retained original, including terms, before parsing any data."""
    require(root.is_dir() and not root.is_symlink(), "invalid source root or symlink")
    root = root.resolve()
    require(not root.is_relative_to(ROOT), "external source root required")
    result = {}
    for name, item in entries.items():
        path = root / item["path"]
        require(path.resolve() == path and path.is_relative_to(root) and path.is_file(),
                f"{name} missing, path escape or symlink. Restore the locked original")
        # The report exceeds checked_read's 8 MiB ceiling. Bound each read by its pinned size.
        size = item["bytes"]
        with path.open("rb") as stream:
            raw = stream.read(size + 1)
        require(len(raw) == size and digest(raw) == item["sha256"], f"{name} size or SHA-256 changed")
        result[name] = raw
    return result


def csv_index(raw):
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    require(tuple(reader.fieldnames or ()) == FIELDS, "CSV columns changed")
    index = {}
    for row in reader:
        table = row["Table_Number"]
        if table not in TABLES:
            continue
        whole = table == "10A.8"
        selector, expected = ("Description2", "Total") if whole else ("Description1", "Number of GPs")
        if row[selector] != expected:
            continue
        require(None not in row and row["Unit"] == "no." and row["Measure"] == "Availability of GPs"
                and row["Age"] == "All ages" and row["Sex"] == TABLES[table][1]
                and row["Indigenous_Status"] == "All people" and row["Remoteness"] == "All areas"
                and (row["Description1"], row["Description2"], row["Description6"]) == (
                    ("General practitioners", "Total", "") if whole else ("Number of GPs", "", "Sex"))
                and row["Data_Source"] == ("Australian Government Department of Health Disability and Ageing "
                                           "(unpublished) Medicare Benefits Schedule (MBS) statistics"),
                "CSV measure or source changed")
        # These blank columns carry no evidence for allocating the discrepancy.
        require(all(row[key] == "" for key in ("Uncertainty", "Other", "Total", "Aus Gov", "SEIFA_IRSD",
                                               "Year_Dollars", "Description3", "Description4",
                                               "Description5", "Description7")), "unexpected CSV stratum")
        key = table, row["Year"]
        require(key not in index, "duplicate CSV headcount")
        require(all(re.fullmatch(r"[1-9][0-9]*", row[p] or "") for p in PLACES), "invalid CSV headcount")
        index[key] = tuple(int(row[p]) for p in PLACES)
    return index


def rows(book, name, limit, width):
    return dict(enumerate(book[name].iter_rows(max_row=limit, max_col=width, values_only=True), 1))


def notes_at(data, expected):
    for position, phrase in expected.items():
        require(phrase in (data[position][2] or ""), "method note changed")


def literal_counts(values):
    require(all(type(x) is int and x > 0 for x in values), "expected published positive integer headcounts")
    return values


def table_rows(book, table, end, start):
    title, _, first, _ = TABLES[table]
    sheet = "Table " + table
    data = rows(book, sheet, 48 if table == "10A.8" else first + end - start, 21)
    footnote = " (h)" if table == "10A.8" else " (i)"
    headers = tuple(place + footnote if place in ("NSW", "WA") else place for place in PLACES)
    require(data[1][0] == sheet and (data[1][10] or "").startswith(title)
            and data[2][11] == "Unit" and tuple((v or "").replace("\u00a0", " ") for v in data[2][12:]) == headers,
            "RoGS table or jurisdiction order changed")
    if table == "10A.8":
        require(data[3][0] == "General practitioners" and data[4][1] == "Total", "wrong GP measure")
        if end == 2024:
            notes_at(data, PC_NOTES)
    else:
        require(data[3][0] == "Number of GPs", "wrong subgroup measure")
    result = {}
    for year in range(end, start - 1, -1):
        row = data[first + end - year]
        require(row[2] == str(year) and row[11] == "no.", "RoGS period or unit changed")
        result[year] = literal_counts(row[12:])
    return result


def check_calendar(book, rogs_national):
    """Compare the national value only. Assess HWD state conventions within HWD."""
    notes = rows(book, "Notes", 82, 3)
    notes_at(notes, HWD_NOTES)
    require((notes[74][1] or "").strip() == "Geography" and (notes[80][1] or "").strip() == "Population",
            "HWD geographical and population notes must remain separate")
    national = rows(book, "National - Providers", 11, 7)
    regions = [rows(book, name.upper(), 12, 7) for name in PLACES[:-1]]
    for data in [national, *regions]:
        require(data[9][1:] == tuple(range(2020, 2026))
                and " ".join((data[10][0] or "").split()) == "NUMBER OF PRIMARY CARE GPs",
                "wrong HWD period or measure")
        literal_counts(data[11][1:])
    require(national[7][0] == "National summary of Primary Care GP workforce"
            and (national[11][0] or "").strip() == "Total" and national[11][5] == rogs_national,
            "national calendar headcounts disagree")
    for data in regions:
        require((data[7][0] or "").endswith("(based on service location)"), "HWD geographical basis changed")
        require((data[11][0] or "").strip() == "Multi-state"
                and (data[12][0] or "").strip() == "Single-state", "HWD counting rule changed")
        literal_counts(data[12][1:])
    for col in range(1, 7):
        single = sum(data[12][col] for data in regions)
        multiple = sum(data[11][col] for data in regions)
        require(single < national[11][col] < multiple, "unexpected HWD partition")
        if col == 5:
            require(single + 1 != national[11][col], "single-state pattern requires new review")


def review(current, prior, csv_raw, calendar):
    records = csv_index(csv_raw)
    national = {}
    matched = overlap = 0
    for table, (_, _, _, start) in TABLES.items():
        old = table_rows(prior, table, 2023, 2019)
        for year, values in table_rows(current, table, 2024, start).items():
            require(records.pop((table, str(year)), None) == values, "CSV and workbook differ")
            matched += len(values)
            if year in old:
                require(values == old[year], "prior edition overlap changed")
                overlap += len(values)
            national[table, year] = values[-1]
            subtotal = sum(values[:-1])
            if year == 2024 and table == "10A.8":
                require(subtotal + 1 == values[-1], "2024 partition changed")
            elif year == 2024 and table == "10A.20":
                require(subtotal != values[-1], "subgroup partition changed")
            else:
                require(subtotal == values[-1], "unexpected jurisdiction partition")
    require(not records and (matched, overlap) == (279, 135), "unreviewed coverage")
    # The published subgroup series do not establish an exhaustive partition.
    for year in range(2015, 2025):
        require(national["10A.20", year] + national["10A.21", year] != national["10A.8", year],
                "national subgroup pattern changed")
    check_calendar(calendar, national["10A.8", 2024])
    return {"cross_format_cells": matched, "matching_cells_2019_2023": overlap,
            "national_2024_agrees": True, "independent_evidence": False,
            "geographic_partition_explained": False, "reconciliation": "hold_unreconciled",
            "source_admitted": False, "numeric_export": False, "release_authorised": False}


def run(root, output):
    data = verified_sources(root, load_lock()["sources"])
    with ExitStack() as stack:
        # Read formula expressions, never a potentially stale cached result.
        def book(key):
            return stack.enter_context(closing(openpyxl.load_workbook(
                BytesIO(data[key]), read_only=True, data_only=False, keep_links=False)))

        result = review(book("rogs_2026"), book("rogs_2025"), data["rogs_csv"], book("hwd_calendar"))
    report = {"source_lock_sha256": LOCK_SHA256, "checks": result}
    _write_output(output, report)
    return {"sha256": digest(json_bytes(report)), "reconciliation": result["reconciliation"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output)))
    except (ValueError, OSError, TypeError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
