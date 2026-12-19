# SPDX-License-Identifier: Apache-2.0
"""Audit an operator's reported electricity exclusions. Never infer mobile service."""

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

HERE = Path(__file__).resolve().parents[1] / "conductor/verification/track-12-20261219/power"
CATALOGUE = "4fc34764e37c4a646ba540eedfb9948ff03af04391b8f94833522fccc9d4a383"
PROTOCOL = "0d97b09b7a424a7d7a524633929b03ac79f7b337979db367d95958ff85954e83"
START = date(2023, 7, 1)
END = date(2024, 6, 30)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def day(value):
    """Recognise the single textual date in this edition and Excel dates."""
    if value == "28-Feb-2024":
        return date(2024, 2, 28)
    if type(value) is int and 45000 <= value <= 46000:
        return date(1899, 12, 30) + timedelta(days=value)
    if isinstance(value, datetime) and value.time() == time() and value.tzinfo is None:
        return value.date()
    raise ValueError("unexpected daily key")


def count(rows):
    return {
        "entries": len(rows),
        "event_ids": len({r[1] for r in rows}),
        "distinct_dates": len({r[0] for r in rows}),
        "category_entries": dict(Counter(str(r[3]) for r in rows if r[3] is not None)),
        "missing_category": sum(r[3] is None for r in rows),
        "product_gap_over_half_minute_per_interruption": sum(r[4] for r in rows),
    }


def screen(areas, records, protocol):
    """One row per date, outage and feeder. Identifiers never leave the process."""
    mapping = {}
    for key, label, kind in areas:
        require(type(key) is int and key not in mapping and isinstance(label, str)
                and label.strip() and kind in {"Short Rural", "Long Rural", "Urban"},
                "invalid annual inventory")
        mapping[key] = (label, kind)
    labels = protocol["labels"]
    require(labels and len(labels) == len(set(labels))
            and set(labels) <= {v[0] for v in mapping.values()}, "unknown or repeated area")
    dates, seen, checked, feeders = {}, set(), [], set()
    for stamp, event, feeder, kind, _cause, n, minutes, reported, category in records:
        require(type(event) is int and type(feeder) is int and feeder in mapping
                and mapping[feeder][1] == kind, "unresolved entry")
        when = datetime.strptime(stamp, "%d/%m/%Y").date()
        require(START <= when <= END and when.strftime("%d/%m/%Y") == stamp,
                "outside reporting period")
        require(dates.setdefault(event, when) == when and (event, feeder) not in seen,
                "duplicate entry or inconsistent event date")
        require(type(n) is int and n > 0 and all(type(v) in (float, int)
                and math.isfinite(v) and v >= 0 for v in (minutes, reported)), "invalid quantities")
        require(category is None or (type(category) is int and category in {2, 5, 6, 7, 8}),
                "unknown exclusion category")
        seen.add((event, feeder))
        feeders.add(feeder)
        # Descriptive tolerance only. Published duration need not be the
        # interruption-weighted mean. Do not replace or sum either field.
        checked.append((when, event, mapping[feeder][0], category,
                        abs(Decimal(str(minutes)) * n - Decimal(str(reported))) * 2 > n))
    windows = {}
    for name, bounds in protocol["windows"].items():
        start, end = map(date.fromisoformat, bounds)
        require(START <= start <= end <= END, "invalid reporting window")
        selected = [r for r in checked if start <= r[0] <= end]
        locations = defaultdict(set)
        for event in selected:
            locations[event[1]].add(event[2])
        windows[name] = {
            "all": count(selected),
            "spanning_multiple_service_areas": sum(len(v) > 1 for v in locations.values()),
            "labels": {k: count([r for r in selected if r[2] == k]) for k in labels},
        }
    return {
        "annual": count(checked),
        "annual_inventory_size": len(mapping),
        "matched_inventory_keys": len(feeders),
        "windows": windows,
        "attributable_events": None, "outage_rate": None, "person_hours": None,
        "restored_by": None, "telecom_dependence_established": False,
        "scope": "Exclusions only. Empty selections give no assurance of service.",
    }


def check_workbook(data, protocol):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(data), data_only=True, read_only=True)
    try:
        inventory = book["3.6.8 Network-feeders"]
        daily = book["6.7 STPIS Daily Performance"]
        exclusions = book["6.8 STPIS Exclusions"]
        notices = book["6.10 SMS notification"]
        require(inventory["B11"].value == "Feeder ID / name"
                and exclusions["B12"].value == "Date of event"
                and exclusions["C12"].value == notices["B11"].value == "Outage ID"
                and daily["G8"].value == "No", "changed template or MAIFI flag")
        areas = [r for r in inventory.iter_rows(min_row=14, min_col=2, max_col=4,
                                               values_only=True) if any(v is not None for v in r)]
        rows = [r for r in exclusions.iter_rows(min_row=14, min_col=2, max_col=10,
                                                values_only=True) if any(v is not None for v in r)]
        out = screen(areas, rows, protocol)
        calendar = list(daily.iter_rows(min_row=16, min_col=2, max_col=27, values_only=True))
        require([day(r[0]) for r in calendar] ==
                [START + timedelta(days=i) for i in range((END - START).days + 1)],
                "daily template is incomplete")
        # Duration-only zeros without an event identifier are not notifications.
        messages = list(notices.iter_rows(min_row=13, min_col=2, max_col=6, values_only=True))
        out["template"] = {
            "days": len(calendar),
            "days_covered_by_call_columns": sum(None not in r[1:3] for r in calendar),
            "days_with_maifi_cells": sum(any(v is not None for v in r[3:]) for r in calendar),
            "notification_rows_with_id": sum(r[0] is not None for r in messages),
            "zero_duration_only_rows": sum(all(x is None for x in r[:4]) and r[4] == 0
                                           for r in messages),
        }
        return out
    finally:
        book.close()


def replay(root):
    catalogue = json.loads(read_edition(HERE / "sources.json", 3322, CATALOGUE))
    protocol = json.loads(read_edition(HERE / "protocol.json", 1555, PROTOCOL))
    assets = {name: read_edition(root / name, item["bytes"], item["sha256"])
              for name, item in catalogue["sources"].items()}
    for page, resource in [("report", "rin"), ("poly", "att3")]:
        link = catalogue["sources"][resource]["url"].removeprefix("https://www.aer.gov.au")
        require(link.encode() in assets[page], "publisher relationship missing")
    return check_workbook(assets["rin"], protocol)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = replay(args.sources)
    except (OSError, ValueError, KeyError):
        parser.error("unverified publisher inputs or workbook structure")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
