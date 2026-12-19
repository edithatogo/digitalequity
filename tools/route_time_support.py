# SPDX-License-Identifier: Apache-2.0
"""Check reuse and internal consistency of public Brisbane corridor summaries, offline."""

import argparse
import calendar
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_mbsp_inventory as files

BASE = Path(__file__).resolve().parents[1] / "conductor/verification/track-13-20261219/route-times"
LOCK = "8a718ce2d5336d86fe66e7146afeab866ddb807a596cbfeefc33d53ef2b114e8"
OLD = "traffic-corridors-average-peak-travel-times"
NEW = "traffic-management-key-corridor-monthly-performance-report"
ROUTES = NEW + "-routes"
PUBLISHER = "Brisbane City Council"
DOMAIN = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets/"
BOUNDARY = 2024 * 12 + 1
COLUMNS = {
    "older": [
        "id",
        "date",
        "corridor_name",
        "origin_to_destination",
        "corridor_length_km",
        "am_peak_7_9am_seconds",
        "pm_peak_4_7pm_seconds",
    ],
    "newer": [
        "index",
        "site_id",
        "year",
        "month",
        "avg_weekday_daily_traffic_veh_day",
        "avg_veh_hr_am_peak_7_9am",
        "avg_veh_hr_pm_peak_4_7pm",
        "travel_time_am_peak_7_9am_seconds",
        "travel_time_pm_peak_4_7pm_seconds",
        "speed_am_peak_7_9am_km_hr",
        "speed_pm_peak_4_7pm_km_hr",
    ],
    "crosswalk": ["site_id", "site", "distance", "region", "start_intersection", "end_intersection"],
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(fd, name, digest):
    require(Path(name).name == name, "expected a leaf name")
    raw, _ = files._read_regular(fd, name)
    require(hashlib.sha256(raw).hexdigest() == digest, f"{name} differs from reviewed edition")
    return raw


def manifest():
    with files._directory(BASE) as fd:
        return files._parse_document(read(fd, "sources.json", LOCK))["sources"]


def inputs(root):
    sources = manifest()
    with files._directory(root) as fd:
        data = {k: read(fd, k, s["sha256"]) for k, s in sources.items()}
    require(all(len(data[k]) == s["bytes"] for k, s in sources.items()), "size change")
    return data


def positive(text):
    require(re.fullmatch("[1-9][0-9]*", text), "expected a positive integral field")
    return int(text)


def hundredths(text):
    require(re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", text), "unresolved or changed precision")
    whole, _, fraction = text.partition(".")
    n = 100 * int(whole) + int(fraction.ljust(2, "0"))
    require(n > 0, "nonpositive quantity")
    return n


def month(value):
    require(re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", value), "invalid year-month")
    return int(value[:4]) * 12 + int(value[5:])


def bounds(meta, whole=False):
    """Return whole calendar months, excluding partial boundary months."""
    dates = meta["metas"]["custom"]
    first, last = (
        date.fromisoformat(dates[f"data-temporal-coverage-{side}-custom"]) for side in ("from", "to")
    )
    a = first.day != 1
    b = last.day != calendar.monthrange(last.year, last.month)[1]
    require(first <= last and (whole or not (a or b)), "ambiguous temporal coverage")
    start = first.year * 12 + first.month + a
    end = last.year * 12 + last.month - b
    require(start <= end, "no complete calendar months")
    return start, end


def table(raw, columns, count):
    header, *rows = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(
        type(count) is int
        and count > 0
        and header == columns
        and len(set(header)) == len(columns)
        and len(rows) == count
        and all(len(r) == len(header) for r in rows),
        "CSV schema or count drift",
    )
    return rows


def grid(observed, sites, start, end):
    expected = {(s, t) for t in range(start, end + 1) for s in sites}
    require(bool(expected) and set(observed) == expected, "incomplete or unexpected site-month grid")


def release(data):
    sources = manifest()
    docs = {}
    rows = {}
    for key, name, csv_name, year in (
        ("older", OLD, "old-rows.csv", 2018),
        ("newer", NEW, "new-rows.csv", 2026),
        ("crosswalk", ROUTES, "reference.csv", 2020),
    ):
        meta = docs[key] = files._parse_document(data[key + ".json"])
        d = meta["metas"]["default"]
        require(
            meta["dataset_id"] == name
            and meta["has_records"] is True
            and sources[key + ".json"]["url"] == DOMAIN + name
            and sources[csv_name]["url"].startswith(DOMAIN + name + "/exports/csv?")
            and d["publisher"] == PUBLISHER
            and d["license"] == "CC BY 4.0"
            and d["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
            and d["attributions"] == [f"© {PUBLISHER} {year}"]
            and d["geographic_reference"] == ["au_60_31000"],
            "unverified dataset, provenance or terms",
        )
        require([x["name"] for x in meta["fields"]] == COLUMNS[key], "changed column semantics")
        rows[key] = table(data[csv_name], COLUMNS[key], d["records_count"])
    current = docs["newer"]
    require(
        NEW in docs["older"]["metas"]["default"]["description"]
        and OLD in current["metas"]["default"]["description"],
        "unconfirmed succession",
    )
    for key in ("newer", "crosswalk"):
        linked = docs[key]["metas"]["data-and-resources"]["linked-datasets"]
        require(
            "'Site ID'" in linked and ROUTES + "/information/" in linked and NEW + '/"' in linked,
            "unconfirmed route linkage",
        )
    require(
        [a["url"] for a in current["attachments"]] == [sources["metadata.csv"]["url"]],
        "unverified attachment",
    )
    notes = table(data["metadata.csv"], ["Attribute", "Attribute Description"], 10)
    conflicts = []
    for (label, desc), field in zip(notes, current["fields"][1:], strict=True):
        require(label == field["label"], "inconsistent data dictionary")
        if desc.strip() != field["description"].strip():
            conflicts.append(field["name"])
        if field["name"].startswith(("travel_time_", "speed_")):
            expected = (
                "median time in seconds"
                if field["name"].startswith("travel_time_")
                else "using the median TT Seconds and Corridor Length"
            )
            require(expected in desc and "up to January 2024 average" in desc, "changed timing basis")
    require(conflicts == ["avg_veh_hr_pm_peak_4_7pm"], "unreviewed dictionary conflict")
    return docs, rows


def overlap(before, after):
    common = before.keys() & after.keys()
    return {
        "common_keys": len(common),
        "equal_both_peaks": sum(before[k] == after[k] for k in common),
        "equal_peak_seconds": sum(a == b for k in common for a, b in zip(before[k], after[k], strict=True)),
    }


def disjoint(distance, seconds, speed, width):
    """Intersect length with speed times duration using exact integers.

    Distance and speed use hundredths of km and km/h. One width adds half a second
    and five hundredths to either side. Two widths allow a full display unit.
    """
    slack = 5 * width
    return (speed - slack) * (2 * seconds - width) > 7200 * (distance + slack) or (speed + slack) * (
        2 * seconds + width
    ) < 7200 * (distance - slack)


def route_labels(rows):
    reference = {}
    for sid, name, length, region, start, end in rows:
        key = positive(sid)
        require(
            key not in reference and all([name, region, start, end]) and start != end, "ambiguous route"
        )
        reference[key] = hundredths(length)
    return reference


def legacy(rows, reference):
    times, labels = {}, {}
    for sid, period, name, endpoints, length, am, pm in rows:
        site = positive(sid)
        key = site, month(period)
        label = name, endpoints
        require(
            key not in times
            and reference.get(site) == hundredths(length)
            and name
            and endpoints
            and labels.setdefault(site, label) == label,
            "legacy id or distance inconsistency",
        )
        times[key] = positive(am), positive(pm)
    return times


def diagnostics(rows, reference, window):
    times, indices = {}, set()
    counts = Counter()
    affected = Counter()
    for index, sid, year, m, *rest in rows:
        site, ordinal, number = positive(sid), positive(index), positive(m)
        stamp = month(f"{year}-{number:02d}")
        key = site, stamp
        require(
            site in reference and key not in times and ordinal not in indices,
            "duplicate or unlinked monthly row",
        )
        indices.add(ordinal)
        times[key] = positive(rest[3]), positive(rest[4])
        for seconds, kmh in zip(times[key], rest[5:], strict=True):
            speed = hundredths(kmh)
            stage = "before" if stamp < BOUNDARY else "after" if stamp > BOUNDARY else "january"
            within = window[0] <= stamp <= window[1]
            counts[stage + "_cells"] += 1
            counts["within_route_metadata_cells"] += within
            counts["disjoint_half_unit"] += disjoint(reference[site], seconds, speed, 1)
            bad = disjoint(reference[site], seconds, speed, 2)
            counts["disjoint_full_unit"] += bad
            counts[stage + "_disjoint_full_unit"] += bad
            counts["within_route_metadata_disjoint_full_unit"] += bad and within
            if bad:
                affected[site] += 1
    return times, dict(counts), sorted(affected.values())


def assess(data):
    docs, rows = release(data)
    reference = route_labels(rows["crosswalk"])
    prior = legacy(rows["older"], reference)
    current, checks, affected = diagnostics(rows["newer"], reference, bounds(docs["crosswalk"], whole=True))
    grid(prior, reference, *bounds(docs["older"]))
    grid(current, reference, *bounds(docs["newer"]))
    return {
        "scope": "Brisbane numeric site-month peak summaries only",
        "edition_manifest_sha256": LOCK,
        "sites": len(reference),
        "legacy_rows": len(prior),
        "current_rows": len(current),
        "overlap": overlap(prior, current),
        "numeric_keys_union": len(prior.keys() | current.keys()),
        "speed_time_length_check": checks,
        "disjoint_full_unit_counts_per_affected_site": affected,
        "timing_dictionary_boundary": "January 2024 isolated",
        "volume_dictionary_disagreement": "PM volume conflict, all volume fields unused",
        "physical_route_continuity": None,
        "independent_trip_count": None,
        "fnq_reference_support": False,
        "fit_authorised": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(assess(inputs(args.sources)), sort_keys=True, indent=2))
    except (ValueError, TypeError, KeyError, OSError, IndexError, csv.Error) as exc:
        parser.error(str(exc))
