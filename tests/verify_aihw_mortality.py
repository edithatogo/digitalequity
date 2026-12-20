# SPDX-License-Identifier: Apache-2.0
"""Independently compare the qualified AIHW report with its physical OOXML cells."""

import argparse
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path, PurePosixPath
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

BOOK = (585021, "af10d71875bf39e350960fd92babd6287362ef2916425962ac053e5448f35045")
# Full producer output retained outside Git from the 20 December 2026 replay.
REPORT = (51073, "9f7bf5089ea5a7281463c1c895e4c6e88be2438533855da76a385bb9b392c053")
LOCK = "355fd1de92a6f69a5bed97384ffd70d3d5ea8ae0bccf02d9418a1ea24869c4cc"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    # JSON comparison distinguishes booleans, integers and floats as well as keys.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sheet_cells(raw, sheet_name):
    """Use the package relationship, not an assumed sheet number or openpyxl."""
    with ZipFile(BytesIO(raw)) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        matching = [sheet for sheet in workbook.iter(NS + "sheet") if sheet.get("name") == sheet_name]
        check(len(matching) == 1, "ambiguous source table")
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = [entry.get("Target") for entry in relationships if entry.get("Id") == matching[0].get(REL)]
        check(len(targets) == 1 and targets[0], "missing worksheet relationship")
        target = targets[0]
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        check(path.startswith("xl/worksheets/") and ".." not in PurePosixPath(path).parts,
              "unexpected worksheet part")
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = ["".join(t.text or "" for t in item.iter(NS + "t"))
                       for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        cells = {}
        for cell in ET.fromstring(archive.read(path)).iter(NS + "c"):
            coordinate = cell.get("r")
            check(coordinate and coordinate not in cells, "duplicate physical source cell")
            check(cell.find(NS + "f") is None, "formula in published source table")
            value = cell.findtext(NS + "v")
            kind = cell.get("t", "n")
            if kind == "inlineStr":
                decoded = "".join(t.text or "" for t in cell.iter(NS + "t"))
            elif value is None:
                decoded = None
            elif kind == "s":
                decoded = strings[int(value)]
            elif kind == "n":
                decoded = float(value) if any(c in value for c in ".eE") else int(value)
            elif kind == "str":
                decoded = value
            else:
                raise ValueError("unexpected physical source cell type")
            cells[coordinate] = decoded
    return cells


def compare_observations(cells, observations):
    expected = []
    fields = ("death_count", "percent_of_under75_deaths", "crude_rate_per_100000", "direct_asr_per_100000")
    for row, year in enumerate(range(1997, 2025), 6):
        check(type(cells[f"A{row}"]) is int and cells[f"A{row}"] == year, "source year axis differs")
        for columns, label in (("BCDE", "Males"), ("GHIJ", "Females"), ("LMNO", "Persons")):
            check(cells[columns[0] + "4"] == label, "source sex header differs")
            values = [cells[col + str(row)] for col in columns]
            check(type(values[0]) is int and values[0] >= 0
                  and all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values[1:])
                  and values[1] <= 100, "unavailable or invalid source measure")
            expected.append({
                "registration_year": year, "sex": label,
                "revision_status": "preliminary" if year in (2023, 2024) else "revised" if year == 2022 else "final",
                "status": "published", **dict(zip(fields, values, strict=True)), "year_cell": f"A{row}",
                "source_cells": {field: col + str(row) for field, col in zip(fields, columns, strict=True)},
            })
    check(canonical(observations) == canonical(expected), "mortality observations, types or locators differ")
    return {"observations": len(expected), "measure_cells": 4 * len(expected),
            "revision_statuses": dict(Counter(item["revision_status"] for item in expected))}


def check_scope(report):
    check(set(report) == {
        "schema", "source_lock_sha256", "workbook", "source_review", "decision", "table", "geography",
        "time_basis", "measure_units", "age_standard_population", "observations", "denominator_counts",
        "confidence_intervals", "local_panel", "causal_effect", "scientific_acceptance", "release_authorised",
    }, "unexpected mortality report contract")
    check(report["schema"] == "digitalequity.aihw-mortality.v1" and report["table"] == "Table S6.3"
          and report["source_lock_sha256"] == LOCK, "wrong mortality table or source lock")
    check(report["workbook"]["sha256"] == BOOK[1] and report["workbook"]["bytes"] == BOOK[0],
          "wrong mortality source edition")
    check(report["geography"] == {"type": "national", "name": "Australia"}
          and report["time_basis"] == "year_of_registration"
          and report["age_standard_population"] == "Australian estimated resident population at 30 June 2001",
          "mortality geography, time or standard population differs")
    check(report["measure_units"] == {
        "death_count": "deaths", "percent_of_under75_deaths": "percent",
        "crude_rate_per_100000": "deaths per 100000 population",
        "direct_asr_per_100000": "deaths per 100000 population; direct standardisation",
    }, "mortality measure units differ")
    check(all(report[key] is None for key in ("denominator_counts", "confidence_intervals", "local_panel", "causal_effect"))
          and all(report[key] is False for key in ("scientific_acceptance", "release_authorised")),
          "unsupported mortality result or acceptance")
    check(report["decision"]["status"] == "eligible_for_adapter_review"
          and report["decision"]["source_admitted"] is False and report["decision"]["native_qualification"] is False,
          "source preparation misrepresented as admission")


def verify(source, path):
    raw = read_edition(source, *BOOK)
    report = json.loads(read_edition(path, *REPORT))
    check_scope(report)
    cells = sheet_cells(raw, "Table S6.3")
    summary = compare_observations(cells, report["observations"])
    # Published totals in another table provide an additional source consistency check.
    # This is the same release and lineage, not independent mortality ascertainment.
    totals = sheet_cells(raw, "Table S6.1")
    for source_columns, total_columns in (("BCDE", "BCDE"), ("GHIJ", "HIJK"), ("LMNO", "NOPQ")):
        check([cells[col + "33"] for col in source_columns] == [totals[col + "16"] for col in total_columns],
              "published 2024 total tables disagree")
    return {**summary, "within_workbook_2024_comparison_cells": 12, "independent_source": False,
            "report_sha256": REPORT[1]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source, args.report), indent=2))
