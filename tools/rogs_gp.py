#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile published GP headcounts and workload rates without exporting estimates."""
import argparse
from collections import Counter
from decimal import Decimal
from io import BytesIO
import json
import math
from pathlib import Path
import sys

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

EVIDENCE = ROOT / "conductor/verification/track-09-20261219"
LOCK = "0b1188bee93aa2a949700ee5fc8b871a2ff05b19911062c5829c722884ef4e6c"
PLACES = ("NSW", "Vic", "Qld", "WA", "SA", "Tas", "ACT", "NT", "Aust")
# Tables 10A.19 and 2A.3 list different groups. Ignore overlapping composites.
REGIONS = {
    "Major cities": (0, {"Tas", "NT"}), "Inner regional": (1, {"NT"}),
    "Outer regional": (2, {"ACT"}), "Remote": (4, {"ACT"}), "Very remote": (5, {"ACT", "Vic"}),
}
YEARS = (2024, 2023, 2022, 2021, 2020)


def require(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)


def tenth(x):
    require(type(x) in (int, float) and math.isfinite(x) and x >= 0, "invalid decimal measure")
    value = Decimal(str(x))
    require(value == value.quantize(Decimal("0.1")), "unexpected precision")
    return value


def check_rate(whole, rate, erp, *precise):
    """Intersect the three display-rounding intervals on the FTE scale.

    No single unrounded FTE is recovered. Disjoint or merely touching
    intervals do not establish compatibility.
    """
    require(type(whole) is int and whole >= 0 and type(erp) is int and erp > 0 and len(precise) <= 1,
            "invalid FTE or population")
    r = tenth(rate)
    half = Decimal("0.5")
    step = Decimal("0.05")
    lo = max(0, whole - half, (r - step) * erp / 100000)
    hi = min(whole + half, (r + step) * erp / 100000)
    if precise:
        fine = tenth(precise[0])
        lo, hi = max(lo, fine - step), min(hi, fine + step)
    return "compatible" if lo < hi else "inconsistent"


def region(place, name, whole, rate, erp):
    require(place in PLACES and name in REGIONS, "unknown geography")
    if place in REGIONS[name][1]:
        require((whole, rate, erp) == ("..", "..", ".."), "structural absence differs")
        return "not_applicable"
    return check_rate(whole, rate, erp)


def headcounts(values):
    require(len(values) == len(PLACES) and all(type(v) is int and v >= 0 for v in values),
            "missing or invalid GP headcounts")
    # Compare displayed totals only. Do not impute the difference to a jurisdiction.
    return "reconciled" if sum(values[:-1]) == values[-1] else "hold_unreconciled"


def addresses(year):
    require(type(year) is int and year in YEARS, "unsupported calendar year")
    i = YEARS.index(year)
    return {"headcount": 5 + i, "fte": 17 + i, "rate": 29 + i, "fte_tenth": 11 + 45 * i,
            "region": 5 + 14 * i, "region_erp": 5 + 18 * i,
            "state_erp": (67, 136, 203, 270, 337)[i]}


def rows(book, table, label):
    sheet = "Table " + table
    result = {i: row for i, row in enumerate(book[sheet].values, 1)}
    require(result[1][0] == sheet and " ".join(result[1][10].split()).startswith(label)
            and result[2][11] == "Unit" and tuple(x.split()[0] for x in result[2][12:]) == PLACES,
            "unexpected table or jurisdiction order")
    return result


def labelled(row, label, unit, column=2):
    require(row[column] == label and row[11] == unit, "measure group or units changed")


def reconcile(gp_book, erp_book):
    totals = rows(gp_book, "10A.8", "Availability of GPs (number and rate)")
    ra = rows(gp_book, "10A.19", "Availability of GPs by region")
    fine = rows(gp_book, "10A.62", "General practitioner workforce, by sex, by age group")
    population = rows(erp_book, "2A.1", "Estimated resident population (ERP) at 30 June, by age and sex")
    ra_pop = rows(erp_book, "2A.3", "Estimated resident population (ERP) at 30 June, by remoteness area")
    require(totals[4][1] == "Total" and totals[16][1] == "Full-time equivalent"
            and totals[28][1].startswith("Full-time equivalent per 100,000 people")
            and ra[3][0] == "Full-time equivalent GPs", "unexpected numerator definition")
    by_year = {}
    for year in YEARS:
        pos = addresses(year)
        t, f, g, p, r = (pos[k] for k in ("headcount", "fte_tenth", "region", "state_erp", "region_erp"))
        for measure, unit in (("headcount", "no."), ("fte", "no."), ("rate", "rate")):
            labelled(totals[pos[measure]], str(year), unit)
        require(fine[f-8][0] == population[p-64][0] == ra[g-1][1] == ra_pop[r-2][0] == str(year),
                "unaligned periods")
        require(fine[f-7][1] == "Full-time equivalent numbers" and fine[f-6][2].startswith("All people")
                and fine[f][3].startswith("All ages") and fine[f][11] == "no."
                and population[p-19][1] == "All people" and ra_pop[r-1][1] == "Number of people"
                and ra[g+6][2].startswith("per 100,000 people"), "wrong denominator or subgroup")
        labelled(population[p], "All ages", "no.")
        checks = {}
        for col, place in enumerate(PLACES, 12):
            checks[place] = {"total": check_rate(totals[pos["fte"]][col], totals[pos["rate"]][col],
                                                 population[p][col], fine[f][col])}
            for i, (name, (offset, _)) in enumerate(REGIONS.items()):
                count, rate, erp = ra[g+i], ra[g+i+7], ra_pop[r+offset]
                labelled(count, name, "no.")
                labelled(rate, name, "rate", column=3)
                labelled(erp, name, "no.")
                checks[place][name] = region(place, name, count[col], rate[col], erp[col])
        by_year[str(year)] = {"headcount": headcounts(totals[t][12:]), "fte_rate_checks": checks}
    return by_year


def inspect(root):
    lock = document(checked_read(EVIDENCE / "rogs-lock.json", LOCK))
    entries = {entry["id"]: entry for entry in lock["sources"]}
    gates = {name: {"status": "passed", "evidence_ids": ["notes", "review"]}
             for name in ("analytical_rights", "employment_basis", "denominator", "reference_period",
                          "native_geography", "suppression")}
    for name in ("headcount_fte", "completeness"):
        gates[name] = {"status": "insufficient"}
    dossier = {"schema_version": "1.0.0", "candidate_id": "ROGS-2026-GP", "family": "workforce",
               "scope": "Published RoGS consistency checks only", "gates": gates,
               "source_lock": lock, "data_source_id": "gp"}
    decision = evaluate(dossier, root)
    require(decision["status"] == "blocked", "unexpected workforce admission")
    review = document(checked_read(root / entries["review"]["path"], entries["review"]["sha256"]))
    books = []
    try:
        for key in ("gp", "erp"):
            source = entries[key]
            raw = checked_read(root / source["path"], source["sha256"])
            books.append(openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False))
        years = reconcile(*books)
    finally:
        for book in books:
            book.close()
    return {"schema": "digitalequity.rogs-gp-check.v1", "source_lock_sha256": LOCK, "decision": decision,
            "attribution": entries["gp"]["attribution"], "review": review, "years": years,
            "estimates_exported": False, "release_authorised": False}


def run(root, output):
    report = inspect(root)
    years = report["years"]
    summary = {"headcounts": {year: row["headcount"] for year, row in years.items()},
               "fte_rate_checks": Counter(value for row in years.values()
                                          for group in row["fte_rate_checks"].values() for value in group.values()),
               "sha256": digest(json_bytes(report))}
    _write_output(output, report)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output), indent=2))
    except (ValueError, OSError, TypeError, IndexError, KeyError) as exc:
        parser.error(str(exc))
