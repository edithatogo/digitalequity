# SPDX-License-Identifier: Apache-2.0
"""Replay monthly AIHW HWE 97 GP attendance shares on native strata offline."""

import argparse
import json
import math
import sys
from datetime import datetime
from io import BytesIO
from itertools import batched
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition
from tools.health_atlas_readiness import GATES, evaluate
from tools.intervention_history import (
    _write_output,
    checked_read,
    digest,
    document,
    json_bytes,
)
from tools.phidu_atlas import FNQ

EVIDENCE = ROOT / "conductor/verification/track-09-20261219/gp-billing"
LOCK_SHA = "7373599725d0a333f39007c43c95ab54fa14ec50fd82c3d96648165f1c352c59"
# AIHW label and state per LGA. ABS differences are audited by the separate reader.
AREA_SHA = "dd8de27957b3d15fda52d02e8e7a054d4929e5a0ace46e6537b8f0a5b105f6e1"
TABLES = {
    "Table 1": ("for Australia", ()),
    "Table 2": ("by state/territory", ("State",)),
    "Table 3": ("by LGA", ("State", "LGA", "LGA name")),
}
METRICS = ("Bulk-billing rate", "Bulk billing incentive benefits", "Bulk-billed GP attendance benefits",
           "Bulk-billed services", "Total bulk-billed benefits")
STATES = ("NSW", "Vic", "Qld", "SA", "WA", "Tas", "NT", "ACT")
LOCAL = {("Age group", label) for label in ("0-15", "16-64", "65+")} | {("Total", "Total")}
STRATA = LOCAL | {("SEIFA", label) for label in (
    "quintile 1 (lowest socioeconomic area)", "quintile 2", "quintile 3", "quintile 4",
    "quintile 5 (highest socioeconomic area)",
)}
ABSENT = {("ACT", "SEIFA", "quintile 2"), ("ACT", "SEIFA", "quintile 3")}
AXIS = tuple(datetime(year, month, 1) for year in range(1984, 2027) for month in range(1, 13)
             if (1984, 2) <= (year, month) <= (2026, 10))
MONTHS = [{"service_month": date.strftime("%Y-%m"), "preliminary": date >= AXIS[-3]}
          for date in AXIS[-12:]]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def review():
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))
    entry = next(s for s in lock["sources"] if s["id"] == "review")
    return document(checked_read(EVIDENCE / "review.json", entry["sha256"]))


def check_gates(gates):
    check(set(gates) == set(GATES["further_outcomes"]), "outcome evidence requirements changed")


def check_header(sheet, title, header):
    scope, geography = TABLES[sheet]
    expected = f"{sheet}: Medicare bulk-billing rates and bulk billed benefits for GP attendances {scope}"
    check(title and title[0] == expected and all(v is None for v in title[1:]), "unexpected table identity")
    check(header == geography + ("Demography", "Demography value", "Metric") + AXIS,
          "unexpected labels or service-month axis")


def rate_block(sheet, first_row, rows):
    """Validate the linked disclosure mask, retaining only published rates."""
    label_count = len(TABLES[sheet][1]) + 2
    width = label_count + 1 + len(AXIS)
    check(len(rows) == len(METRICS) and all(len(row) == width for row in rows),
          "incomplete metric group")
    labels = rows[0][:label_count]
    for row, metric in zip(rows, METRICS, strict=True):
        check(row[:label_count + 1] == labels + (metric,), "linked fields disagree on scope or metric")
    first = get_column_letter(width - len(MONTHS) + 1)
    last = get_column_letter(width)
    monthly = []
    for col in range(width - len(MONTHS), width):
        values = [row[col] for row in rows]
        if values[0] == "n.p.":
            check(all(v == "n.p." for v in values), "partial withholding")
            monthly.append({"status": "n.p.", "fraction": None})
        else:
            check(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values)
                  and values[0] <= 1, "invalid or partially withheld monthly group")
            monthly.append({"status": "published", "fraction": values[0]})
    return {"source_cells": f"{first}{first_row}:{last}{first_row}", "labels": labels, "monthly": monthly}


def check_coverage(sheet, seen):
    if sheet == "Table 1":
        expected = STRATA
    elif sheet == "Table 2":
        expected = {(state, *group) for state in STATES for group in STRATA} - ABSENT
    else:
        inventory = {code: (state, name) for state, code, name, _, _ in seen}
        fingerprint = digest(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode())
        check(fingerprint == AREA_SHA and FNQ <= inventory.keys(), "unexpected LGA codes, names or jurisdictions")
        expected = {(state, code, name, *group) for code, (state, name) in inventory.items() for group in LOCAL}
    check(seen == expected, "strata omitted, repeated under another identity or invented")


def read_table(sheet, rows):
    check_header(sheet, next(rows, ()), next(rows, ()))
    profiles, seen = [], set()
    for index, block in enumerate(batched(rows, len(METRICS), strict=True)):
        profile = rate_block(sheet, 3 + index * len(METRICS), block)
        check(profile["labels"] not in seen, "duplicate stratum")
        seen.add(profile["labels"])
        profiles.append(profile)
    check_coverage(sheet, seen)
    return {"fields": TABLES[sheet][1] + ("Demography", "Demography value"), "profiles": profiles}


def extract(source_root):
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))
    assessment = review()
    check_gates(assessment["gates"])
    dossier = {
        "schema_version": "1.0.0", "family": "further_outcomes", "scope": assessment["scope"],
        "candidate_id": assessment["candidate_id"], "source_lock": lock, "data_source_id": "book",
        "gates": {key: {"status": "passed", "evidence_ids": ids}
                  for key, ids in assessment["gates"].items()},
    }
    decision = evaluate(dossier, source_root)
    check(decision["status"] == "eligible_for_adapter_review", "outcome evidence incomplete")
    sources = {source["id"]: source for source in lock["sources"]}

    def raw(identity):
        item = sources[identity]
        return read_edition(source_root / item["path"], item["bytes"], item["sha256"])

    resources = document(raw("resources"))["results"]
    check(len(resources) == 1 and resources[0]["catNum"] == "HWE 97"
          and "https://www.aihw.gov.au" + resources[0]["resultUrl"] == sources["book"]["url"]
          and resources[0]["resultFileType"] == "XLSX", "ambiguous workbook provenance")
    book = openpyxl.load_workbook(BytesIO(raw("book")), read_only=True, data_only=False, keep_links=False)
    try:
        check(book.sheetnames == ["Contents", *TABLES], "unexpected workbook structure")
        tables = {name: read_table(name, book[name].values) for name in TABLES}
    finally:
        book.close()
    return {
        "schema": "digitalequity.hwe97-monthly.v1", "source_lock_sha256": LOCK_SHA,
        "source_review": assessment, "decision": decision, "workbook": sources["book"],
        "metric": METRICS[0], "months": MONTHS, "tables": tables,
        "absent_state_strata": sorted(ABSENT), "absent_abs_lgas": ["99399"],
        "different_abs_jurisdiction": ["51710", "51860"], "fnq_lga_selection": sorted(FNQ),
        "denominator_count": None, "per_capita_rate": None, "modality_rate": None,
        "facility_capacity": None, "release_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = extract(args.source_root)
    _write_output(args.output, result)
    print(digest(json_bytes(result)))


if __name__ == "__main__":
    main()
