# SPDX-License-Identifier: Apache-2.0
"""Offline exposure support for TMR's Far North District, by traffic year.

The published segment estimates describe different support from observed
trips, event traffic or the population of the road section's host area.
"""

import argparse
import calendar
import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from qld_snapshots import inventory, reviewed, snapshot
from source_readiness import strict_json

LOCK = "eb01776146ab6de11d6bd624e41010f5c2bb1686882a02825a7773eb321588c6"
NOTICE_LOCK = "8397dcc09a8aa7100eee6db590585f7448e1b2d2836de51cee434a762f48170f"
ROAD_NAME = "CAPTAIN COOK HIGHWAY (CAIRNS - MOSSMAN)"
YEARS = (2023, 2024, 2025)
BOTH = "BOTH DIRECTIONS"
WITH = "WITH GAZETTAL"
AGAINST = "AGAINST GAZETTAL"
FIELDS = (
    "TRAFFIC_YEAR",
    "COLLECTION_YEAR",
    "ROAD_SECTION_ID",
    "ROAD_NAME",
    "SITE_ID",
    "SITE_TYPE",
    "SITE_THROUGH_DISTANCE",
    "SEG_START_THROUGH_DISTANCE",
    "SEG_END_THROUGH_DISTANCE",
    "DISTRICT_ID",
    "DISTRICT_NAME",
    "TRAVEL_DIRECTION",
    "AADT",
)


def metres(km):
    if type(km) not in (int, float) or not 0 <= km < 10000:
        raise ValueError("invalid chainage")
    value = Decimal(str(km)) * 1000
    if value != int(value):
        raise ValueError("sub-metre chainage")
    return int(value)


def segments(rows, year):
    groups = defaultdict(dict)
    for row in rows:
        if (
            type(row["TRAFFIC_YEAR"]) is not int
            or row["TRAFFIC_YEAR"] != year
            or type(row["COLLECTION_YEAR"]) is not int
            or not 1900 <= row["COLLECTION_YEAR"] <= year
            or row["DISTRICT_ID"] != 403
            or row["DISTRICT_NAME"] != "Far North"
            or type(row["SITE_ID"]) is not int
            or row["SITE_ID"] <= 0
            or row["SITE_TYPE"] not in ("P", "C")
            or type(row["ROAD_SECTION_ID"]) not in (int, str)
            or not re.fullmatch("[A-Z0-9]+", str(row["ROAD_SECTION_ID"]))
            or not isinstance(row["ROAD_NAME"], str)
            or not row["ROAD_NAME"].strip()
        ):
            raise ValueError("invalid traffic estimate identity")
        start = metres(row["SEG_START_THROUGH_DISTANCE"])
        end = metres(row["SEG_END_THROUGH_DISTANCE"])
        site = metres(row["SITE_THROUGH_DISTANCE"])
        if start >= end or type(row["AADT"]) is not int or row["AADT"] < 0:
            raise ValueError("reversed segment or missing/invalid traffic")
        key = (
            str(row["ROAD_SECTION_ID"]),
            start,
            end,
            row["SITE_ID"],
            site,
            row["COLLECTION_YEAR"],
            row["ROAD_NAME"],
            row["SITE_TYPE"],
        )
        direction = row["TRAVEL_DIRECTION"]
        if direction in groups[key] or direction not in (BOTH, WITH, AGAINST):
            raise ValueError("duplicate or invalid traffic direction")
        groups[key][direction] = row["AADT"]
    for key, values in sorted(groups.items()):
        if set(values) != {BOTH, WITH, AGAINST} or values[WITH] + values[AGAINST] != values[BOTH]:
            raise ValueError("directional totals do not reconcile")
        yield key, values[BOTH]


def total(values, year):
    length = sum(m for m, _ in values)
    traffic = sum(m * v for m, v in values)
    return {
        "segments": len(values),
        "represented_metres": length,
        "estimated_vehicle_metres_per_day": traffic if length else None,
        "estimated_vehicle_metres_in_year": traffic * (366 if calendar.isleap(year) else 365)
        if length
        else None,
    }


def inspect_year(rows, year, cautions):
    if year not in YEARS or not rows:
        raise ValueError("empty or unexpected traffic year")
    roads, sites, found, names = {}, set(), set(), {}
    gaps = nonzero = outside = zero = old = warnings = 0
    full, fresh, screened, section = [], [], [], []
    for (road, start, end, site, position, collected, name, _), traffic in segments(rows, year):
        if names.setdefault(road, name) != name:
            raise ValueError("inconsistent section name")
        if road in roads:
            if start < roads[road]:
                raise ValueError("overlapping chainage within a road section")
            gaps += start - roads[road]
        elif start:
            nonzero += 1
        roads[road] = end
        sites.add(site)
        found.add((road, site))
        caution = (road, site) in cautions
        inside = start <= position <= end
        outside += not inside
        zero += traffic == 0
        warnings += caution
        old += collected < year
        # Count the combined direction once per represented segment. The same
        # count site may represent separate, disjoint stretches of road.
        pair = (end - start, traffic)
        full.append(pair)
        if road == "20A":
            section.append(pair)
        if collected == year:
            fresh.append(pair)
            if inside and not caution and traffic > 0:
                screened.append(pair)
    if cautions - found:
        raise ValueError("unmatched publication caution")
    return {
        "traffic_year": year,
        "direction_rows": len(rows),
        "sections": len(roads),
        "distinct_sites": len(sites),
        "internal_gap_metres": gaps,
        "nonzero_section_starts": nonzero,
        "older_collection": old,
        "publication_caution": warnings,
        "outside_segment": outside,
        "reported_zero": zero,
        "all_published": total(full, year),
        "same_year": total(fresh, year),
        "same_year_screened": total(screened, year),
        "section_20A": total(section, year),
        "section_20A_name": names.get("20A"),
        "observed_event_vehicle_km": None,
        "crash_rate": None,
        "service_disruption": None,
    }


def district_rows(sheet):
    values = sheet.iter_rows(values_only=True)
    columns = next(values)
    if any(columns.count(k) != 1 for k in FIELDS):
        raise ValueError("missing or duplicated traffic columns")
    indexes = [columns.index(k) for k in FIELDS]
    selected = defaultdict(list)
    for source in values:
        row = dict(zip(FIELDS, (source[i] for i in indexes)))
        if row["TRAFFIC_YEAR"] in YEARS and (
            row["DISTRICT_ID"] == 403 or row["DISTRICT_NAME"] == "Far North"
        ):
            selected[row["TRAFFIC_YEAR"]].append(row)
    return selected


def publication_notes(sheet):
    rows = sheet.iter_rows(values_only=True)
    if next(rows) != ("DISTRICT_ID", "RSECT_ID", "SITE_ID", "T_YEAR", "Notes for Publishing"):
        raise ValueError("unknown audit schema")
    notes = defaultdict(set)
    for district, road, site, year, reason in rows:
        if district == 403 and year in YEARS:
            if not isinstance(reason, str) or not reason.strip() or (str(road), site) in notes[year]:
                raise ValueError("missing or duplicate audit note")
            notes[year].add((str(road), site))
    return notes


def compare_editions(primary, secondary, year):
    """Compare all selected fields, accounting for repeated secondary keys."""

    def index(rows):
        groups = defaultdict(list)
        for r in rows:
            key = (
                str(r["ROAD_SECTION_ID"]),
                r["SITE_ID"],
                metres(r["SEG_START_THROUGH_DISTANCE"]),
                metres(r["SEG_END_THROUGH_DISTANCE"]),
                r["TRAVEL_DIRECTION"],
            )
            if groups[key] and groups[key][0] != r:
                raise ValueError("conflicting rows at the same direction key")
            groups[key].append(r)
        return groups

    a, b = index(primary), index(secondary)
    if not a or not b or len(a) != len(primary):
        raise ValueError("missing edition or repeated primary direction")
    changes = Counter()
    conflicts = 0
    for key in a.keys() & b.keys():
        if a[key][0] != b[key][0]:
            conflicts += 1
            changes.update(k for k in FIELDS if a[key][0][k] != b[key][0][k])
    stable = []
    for (road, start, end, site, *_), traffic in segments(primary, year):
        keys = [(road, site, start, end, d) for d in (BOTH, WITH, AGAINST)]
        if all(a[k] == b.get(k) for k in keys):
            stable.append((end - start, traffic))
    return {
        "secondary_direction_rows": len(secondary),
        "extra_secondary_direction_rows": len(secondary) - len(b),
        "primary_only_direction_rows": len(a.keys() - b.keys()),
        "secondary_only_direction_rows": len(b.keys() - a.keys()),
        "conflicting_direction_rows": conflicts,
        "changed_fields": dict(changes),
        "agreed_unique_segments": total(stable, year),
    }


def notice_date(data, identifier):
    bodies = re.findall(rb'<script type="application/ld\+json">(.*?)</script>', data, re.DOTALL)
    if len(bodies) != 1:
        raise ValueError("expected exactly one news statement")
    article = strict_json(JsonSnapshot(bodies[0]))
    if (
        article["@type"] != "NewsArticle"
        or article["mainEntityOfPage"] != "/statements/" + identifier
        or article["publisher"]["name"] != "The State of Queensland"
        or article["author"]["name"] != "The State of Queensland"
        or "Captain Cook Highway" not in article["articleBody"]
    ):
        raise ValueError("unmatched State road statement")
    published = datetime.fromisoformat(article["datePublished"])
    if published.utcoffset() != timedelta(0):
        raise ValueError("expected UTC publication timestamp")
    return published.astimezone(timezone(timedelta(hours=10))).date().isoformat()


def corridor(dates, names):
    """Manual abstractions of pinned, individually reviewed official statements."""
    if names != [ROAD_NAME] * len(YEARS) or dates != {
        "99398": "2023-12-22",
        "99463": "2024-01-10",
        "99525": "2024-01-20",
    }:
        raise ValueError("road identity or statement dates changed")
    reports = [
        ("99398", "reported_closed", "Buchan(s) Point to Oak Beach", 27),
        ("99463", "forecast_only", "Ellis Beach to Port Douglas", None),
        ("99525", "reported_reopened_with_controls", "Buchans Point to Oak Beach", None),
    ]
    return {
        "road_section": "20A",
        "support": "historical named road only",
        "reports": [
            {
                "id": k,
                "published_aest": dates[k],
                "status": status,
                "named_limits": extent,
                "reported_closed_km": km,
            }
            for k, status, extent, km in reports
        ],
        "onset": None,
        "actual_reopening_time": None,
        "duration_hours": None,
        "affected_segment_ids": None,
        "lost_vehicle_km": None,
        "network_outage": None,
    }


def replay(root):
    _, entries = reviewed(root, "census", LOCK)
    from openpyxl import load_workbook

    def book(role):
        return load_workbook(
            BytesIO(snapshot(root, entries[role])), read_only=True, keep_links=False, data_only=False
        )

    with closing(book("series")) as source:
        by_year = district_rows(source["aadt_2015_2025"])
        notes = publication_notes(source["audit_2023_2025"])
    with closing(book("annual")) as source:
        check = district_rows(source["Sheet 1"])
    if any(len(by_year[year]) != 510 for year in YEARS):
        raise ValueError("incomplete locked traffic inventory")
    estimates = [inspect_year(by_year[y], y, notes[y]) for y in YEARS]
    _, notices = inventory(root, "notice", NOTICE_LOCK)
    dates = {n: notice_date(snapshot(root, notices[n]), n) for n in ("99398", "99463", "99525")}
    return {
        "scope": "TMR district 403, published segments only",
        "source_lock_sha256": LOCK,
        "notice_lock_sha256": NOTICE_LOCK,
        "named_road_reports": corridor(dates, [y["section_20A_name"] for y in estimates]),
        "annual_2025_cross_check": compare_editions(by_year[2025], check[2025], 2025),
        "estimates": estimates,
        "observed_trips": None,
        "complete_closure_history": None,
        "regional_denominator_complete": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, OSError, BadZipFile, StopIteration, ImportError) as exc:
        parser.error(str(exc))
