# SPDX-License-Identifier: Apache-2.0
"""Check month-end enrolment coverage against a frozen public MBS item replay."""
import argparse
import calendar
import csv
import json
import re
import sys
from decimal import Decimal
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import mbs_modality_support as items
from tools.intervention_history import (
    _write_output,
    checked_read,
    digest,
    document,
    json_bytes,
)
from tools.mbs_modality_support import ITEMS, MONTHS, STATES, month_name, require

EVIDENCE = items.EVIDENCE.parent / "enrolment"
LOCK_SHA = "2610163aca9ac4370cd77551c5b2ef3b55ef4e73e221762860d682a8645e0e4b"
COLUMNS = ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "ACT", "NT", "Australia"]
LABELS = ["1 person", *(f"{n} persons" for n in range(2, 13)),
          "Total number of cards", "Total eligible persons", "Total persons on cards",
          "Persons on two or more cards", "Average persons per card"]


def count(value):
    require(re.fullmatch(r"0|[1-9][0-9]*|[1-9][0-9]{0,2}(,[0-9]{3})+", value),
            "suppressed or noncanonical enrolment count")
    return int(value.replace(",", ""))


def read_table(raw, period):
    require(period in MONTHS, "unreviewed month")
    year, month = map(int, period.split("-"))
    end = calendar.monthrange(year, month)[1]
    title = f"Table 2.2: Medicare - Enrolment Data as at {month_name(period)} {end}, {year}"
    if period == "2026-10":
        title = "Medicare - Enrolment Data as at 31OCT2026"
    rows = list(csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
    require(all(len(row) == 10 for row in rows)
            and rows[:3] == [[title] + [""] * 9, [""] * 10, ["Number of cards with", *COLUMNS]]
            and [row[0] for row in rows[3:]] == LABELS, "unreviewed date, label or table shape")
    numeric = [[count(v) for v in row[1:]] for row in rows[3:-1]]
    require(all(sum(row[:-1]) == row[-1] for row in numeric), "State totals disagree with Australia")
    result = {}
    for state, values, average in zip(COLUMNS, zip(*numeric, strict=True), rows[-1][1:], strict=True):
        cards, eligible, entries, multiple = values[-4:]
        require(cards > 0 and sum(values[:12]) == cards, "card counts disagree")
        require(sum(n * v for n, v in enumerate(values[:12], 1)) == entries, "card entries disagree")
        require(0 < eligible <= entries and 0 <= multiple <= entries, "invalid population count")
        require(re.fullmatch(r"[0-9]+(\.[0-9]{1,2})?", average)
                and abs(Decimal(entries) / cards - Decimal(average)) <= Decimal("0.005"),
                "average persons per card disagrees at published precision")
        # Multiple-card persons are not duplicate entries. Never subtract or reconstruct a population.
        if state != "Australia":
            result[state] = eligible
    return result


def compare(rows, eligible):
    observed = [(row["processing_month"], row["item"], row["state"]) for row in rows]
    expected = {(p, i, s) for p in MONTHS for i in ITEMS for s in STATES}
    require(len(observed) == len(expected) and set(observed) == expected, "unexpected or repeated item key")
    require(set(eligible) == set(MONTHS) and all(set(v) == set(STATES) for v in eligible.values()),
            "missing or extra enrolment key")
    require(all(type(n) is int and n > 0 for v in eligible.values() for n in v.values()),
            "unusable eligible count")
    return {"schema": "digitalequity.mbs-enrolment-support.v1", "lock_sha256": LOCK_SHA,
            "published_item_cells": len(rows), "population_field": "Total eligible persons",
            "reference": "Month end. Same State labels only. Matching allocation rules are unverified.",
            "snapshots": [{"period": p, "state": s, "eligible": eligible[p][s]} for p in MONTHS for s in STATES],
            "holds": list(items.HOLDS), "population_rate": None,
            "source_admitted": False, "release_authorised": False}


def load_lock():
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))
    require(lock["items_lock_sha256"] == items.LOCK_SHA and set(lock["resources"]) == set(MONTHS),
            "enrolment and MBS release scopes disagree")
    return lock


def run(root, claims, output):
    require(root.is_dir() and not root.is_symlink() and not root.resolve().is_relative_to(ROOT)
            and not claims.resolve().is_relative_to(ROOT), "use external retained inputs")
    lock = load_lock()
    raw = checked_read(root / "catalogue.json", lock["catalogue_sha256"])
    items.check_catalogue(raw, {e["id"]: e for e in items.load_lock()["sources"]})
    package = document(raw)["result"]
    claims_report = document(checked_read(claims, lock["item_report_sha256"]))
    require(claims_report["source_lock_sha256"] == items.LOCK_SHA
            and claims_report["decision"]["status"] == "blocked"
            and claims_report["population_rate"] is None, "changed item admission status")
    eligible = {}
    for period, source in lock["resources"].items():
        found = [r for r in package["resources"] if r["id"] == source["id"]]
        require(len(found) == 1 and found[0]["state"] == "active" and found[0]["format"] == "CSV"
                and found[0]["package_id"] == package["id"]
                and all(found[0][key] == source[key] for key in ("url", "name", "size", "last_modified"))
                and source["name"].replace("–", "-") == f"{month_name(period)} {period[:4]} - Medicare Enrolment Data",
                "enrolment resource identity changed")
        raw = checked_read(root / f"enrolment-{period}.csv", source["sha256"])
        require(len(raw) == source["size"], "enrolment size mismatch")
        eligible[period] = read_table(raw, period)
    report = compare(claims_report["services_by_published_cell"], eligible)
    _write_output(output, report)
    return {"sha256": digest(json_bytes(report)), "state_months": len(report["snapshots"]),
            "item_cells": report["published_item_cells"], "status": "linkage_unverified"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--item-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.item_report, args.output)))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))
