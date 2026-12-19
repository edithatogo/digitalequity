#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check published pharmacy approval aggregates offline without exporting counts."""
import argparse
from contextlib import ExitStack, closing
from io import BytesIO
import json
from pathlib import Path
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.health_atlas_readiness import FACILITY, evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes
from tools.rogs_gp import PLACES, require, rows

LOCK = ROOT / "conductor/verification/track-09-20261219/pharmacy/source-lock.json"
LOCK_SHA = "a036a2814276ac40246fb067bd27d2080ddaf05a7d10fbbd9291ad3750690b70"
GROUPS = ("MM 1 – Metropolitan areas", "MM 2 – Regional centres", "MM 3 – Large rural towns",
          "MM 4 – Medium rural towns", "MM 5 – Small rural towns", "MM 6 – Remote communities",
          "MM 7 – Very remote communities", "MM 2 to 7 – Regional, rural and remote areas")
# Actual structural markers. A displayed numeric zero stays distinct from '..'.
ABSENT = ({"Tas", "NT"}, set(), {"ACT", "NT"}, {"ACT", "NT"}, set(), {"ACT"}, {"Vic", "ACT"}, set())
YEAR_ROWS = (3, 68, 133, 198, 263, 285, 307, 329, 351)


def counts(values, absent):
    require(len(values) == len(PLACES), "incomplete jurisdiction row")
    for place, value in zip(PLACES, values):
        if place in absent:
            require(value == "..", "not-applicable marker changed")
        else:
            require(type(value) is int and value >= 0, "missing, suppressed or invalid count")
    require(sum(n for n in values[:-1] if n != "..") == values[-1], "national count mismatch")
    return tuple(values)


def combine(disjoint):
    totals = []
    for column in zip(*disjoint, strict=True):
        observed = [n for n in column if n != ".."]
        require(observed, "cannot total a structurally absent column")
        totals.append(sum(observed))
    return counts(totals, set())


def geography(year):
    require(type(year) is int and 2017 <= year <= 2025, "unsupported reporting year")
    if year == 2017:
        return "held_classification_conflict"
    return "MMM 2023" if year == 2025 else "MMM 2019"


def current_line(row, year, group, *, series=False):
    label = str(year) if series else GROUPS[group]
    require(row[2] == label and row[11] == "no.", "pharmacy area, year or count unit changed")
    # In 2017 the Tasmania MM 1 cell is numeric despite footnote (b). Retain the
    # contradiction for review. Do not translate PhARIA to MMM or relocate a cell.
    absent = {"NT"} if year == 2017 and group == 0 else ABSENT[group]
    values = counts(row[12:], absent)
    if year == 2017 and group == 0:
        require(values[PLACES.index("Tas")] > 0, "2017 geographic contradiction changed")
    if group == 7:
        require(values[PLACES.index("ACT")] == 0, "ACT nonmetro annotation conflict changed")
    return values


def current(book):
    by_area = rows(book, "10A.17", "Approved suppliers of PBS medicines by Modified Monash Model")
    by_year = rows(book, "10A.18", "Approved suppliers of PBS medicines by remoteness area")
    for table, note in ((by_area, 376), (by_year, 156)):
        require("at 30 June" in " ".join(table[1][10].split())
                and "2017 to 2024 data is based on MMM 2019. 2025 data is based on MMM 2023." in table[note][2]
                and "Tasmania and the NT have no metropolitan areas" in table[note+1][2]
                and "ACT has no rural and remote areas" in table[note+2][2]
                and "PBS approvals system" in table[note+4][4], "changed date, source or geographic basis")
    require(by_year[45][0] == "Number of pharmacies", "expected pharmacies only")
    results = {}
    for i, start in enumerate(YEAR_ROWS):
        year = 2025 - i
        detailed = year >= 2022
        first = start + (21 if detailed else 8)
        require(by_area[start][0] == str(year) and by_area[first-1][1] == "Number of pharmacies",
                "unexpected reporting period or supplier category")
        groups = range(8) if detailed else (0, 7)
        lines = [current_line(by_area[first+j], year, group) for j, group in enumerate(groups)]
        if detailed:
            require(combine(lines[1:7]) == lines[-1], "MM 2–7 subtotal mismatch")
        for offset, group, line in ((47, 0, lines[0]), (57, 7, lines[-1])):
            other = by_year[offset+i]
            require(by_year[offset-1][1] == GROUPS[group]
                    and current_line(other, year, group, series=True) == line, "table 10A.18 mismatch")
        # Only the two non-overlapping broad bands enter the within-year total.
        results[year] = combine([lines[0], lines[-1]])
    return results


def historical(book):
    # Use only within-jurisdiction sums across the original PhARIA groups.
    sheet = book["Table 10A.17"]
    data = dict(enumerate(sheet.iter_rows(max_row=84, values_only=True), 1))
    require(data[1][0] == sheet.title and "by PhARIA area at 30 June 2017" in data[1][4]
            and tuple(s.split()[0] for s in data[2][5:14]) == PLACES
            and data[23][0] == "Number of pharmacies"
            and "PhARIA 1 represents 'urban'" in data[77][1], "invalid 2018 pharmacy table")
    lines = []
    for index, suffix in enumerate(("1", "2", "3", "4", "5", "6", "2–6"), 24):
        require(data[index][2] == "PhARIA " + suffix, "PhARIA group changed")
        lines.append(counts(data[index][5:14], set()))
    require(combine(lines[1:6]) == lines[-1], "PhARIA 2–6 subtotal mismatch")
    return combine([lines[0], lines[-1]])


def reference(book):
    # Personal Table 13 reference only. Its WA/SA and NT/ACT order differs from RoGS.
    sheet = book["Table13-14(a)-(b)"]
    data = list(sheet.iter_rows(min_row=2, max_row=13, max_col=2, values_only=True))
    require(data[0][0] == "Table 13: Number of PBS Approved Suppliers, 30 June 2025"
            and data[2][0] == "Pharmacy State"
            and " ".join(data[2][1].split()) == "Number of Community Pharmacies",
            "incorrect PBS edition or supplier class")
    lookup = dict(data[3:])
    keys = [place.upper() for place in PLACES[:-1]] + ["Total"]
    require(set(lookup) == set(keys), "duplicate or missing PBS jurisdiction")
    return counts([lookup[key] for key in keys], set())


def differences(left, right):
    return [name for name, x, y in zip(PLACES, left, right, strict=True) if x != y]


def inspect(root):
    lock = document(checked_read(LOCK, LOCK_SHA))
    # The personal PBS reference is outside the facility candidate and its rights.
    dossier = {"schema_version": "1.0.0", "family": "pharmacy", "candidate_id": "ROGS-PHARMACY-2026",
               "scope": lock["scope"], "source_lock": lock, "data_source_id": "current",
               "gates": {gate: {"status": "insufficient"} for gate in FACILITY}}
    decision = evaluate(dossier, root)
    require(decision["status"] == "blocked", "unexpected facility admission")
    raw = {}
    # evaluate() streamed all report files, including both imprints. Recheck
    # workbook buffers before parsing and check every external reference file.
    books = [s for s in lock["sources"] if s["path"].endswith(".xlsx")]
    for source in books + lock["personal_reference_only"]:
        path = root / source["path"]
        data = checked_read(path, source["sha256"])
        require(len(data) == source["bytes"], "size differs from lock")
        if path.suffix == ".xlsx":
            raw[path.name] = data
    with ExitStack() as stack:
        def read(name):
            book = load_workbook(BytesIO(raw[name]), read_only=True, data_only=True, keep_links=False)
            return stack.enter_context(closing(book))
        totals = current(read("rogs.xlsx"))
        old = historical(read("2018-chapter10-attachment.xlsx"))
        baseline = reference(read("pbs.xlsx"))
    return {"schema": "digitalequity.pharmacy-approval-check.v1", "source_lock_sha256": LOCK_SHA,
            "decision": decision, "attribution": [s["attribution"] for s in lock["sources"]
                                                 if s["id"] in ("current", "archive")],
            "geographic_basis_at_30_june": {str(year): geography(year) for year in totals},
            "rogs_2017_total_disagreements": differences(totals[2017], old),
            "table_13_2025_total_disagreements": differences(totals[2025], baseline),
            "shared_approvals_lineage": True, "independent_inventory": False,
            "substate_trends_authorised": False, "release_authorised": False}


def run(root, output):
    report = inspect(root)
    _write_output(output, report)
    return {"sha256": digest(json_bytes(report)), "facility_admission": report["decision"]["status"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output)))
    except (ValueError, TypeError, KeyError, OSError, IndexError) as error:
        parser.error(str(error))
