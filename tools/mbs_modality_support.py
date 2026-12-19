# SPDX-License-Identifier: Apache-2.0
"""Replay two public MBS items by processing month and State, never summing cells."""
import argparse
import csv
from html import unescape
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

EVIDENCE = ROOT / "conductor/verification/track-09-20261219/mbs-modality"
LOCK_SHA = "131ccc1e69772a88216f8cae448fb35704d2527e34da68538e647b6bb7d2f627"
MONTHS = ("2025-11", "2025-12", *(f"2026-{i:02}" for i in range(1, 11)))
HALF = MONTHS[2:8]
EDITIONS = ("2025-11", "2026-01", "2026-03", "2026-07", "2026-08")
STATES = ("ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA")
# Mode, subgroup and published item start. No inference of equivalent duration or eligibility.
ITEMS = {"91800": ("video", "1", "13.03.2020"), "91891": ("phone", "2", "01.07.2021")}
HEADER = ["Year", "Month of Processing", "Group", "Sub-Group", "Item Number", "State", "Services", "Benefit"]
HOLDS = ("allocation_basis", "denominator", "suppression")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def month_name(period):
    require(period in MONTHS, "unsupported processing month")
    names = ("January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December")
    return names[int(period[-2:]) - 1]


def preamble(period):
    title = "MBS Group data"
    if period == "2026-H1":
        title += " for Jan 2026 to June 2026"
    elif period == "2026-06":
        title += " - Report excluded items 61506 to 61649"
    elif period >= "2026-07":
        title += f" for {month_name(period)} 2026"
    rows = [[s] + [""] * 7 for s in ("Services Australia", title, "Program: MBS")]
    if period in ("2026-10", "2026-H1"):
        rows.append([""] * 8)
    return [*rows, HEADER]


def read_table(raw, period):
    months = HALF if period == "2026-H1" else (period,)
    by_label = {(m[:4], month_name(m)): m for m in months}
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    for expected in preamble(period):
        require(next(reader, None) == expected, "wrong report header or period")
    cells = {}
    for row in reader:
        require(len(row) == len(HEADER), "unexpected CSV shape")
        year, label, group, sub, item, state, count, _ = row
        # The June monthly file ends with an unkeyed footer. It is never an observation.
        if period == "2026-06" and row[:6] == [""] * 6:
            require(next(reader, None) is None, "unexpected footer position")
            break
        require((year, label) in by_label, "wrong processing month")
        require(re.fullmatch(r"[1-9][0-9]*", item), "noncanonical item")
        if item not in ITEMS:
            continue
        mode, number, _ = ITEMS[item]
        require(group == "A40 Telehealth attendance services"
                and sub == f"{number} General practice {mode} services", "item and modality disagree")
        require(state in STATES, "unknown or pooled State")
        key = by_label[year, label], item, state
        require(key not in cells, "duplicate item, State and processing month")
        require(re.fullmatch(r"0|[1-9][0-9]*|[1-9][0-9]{0,2}(,[0-9]{3})+", count),
                "missing, suppressed or invalid selected service count")
        cells[key] = (int(count.replace(",", "")), reader.line_num)
    require(set(cells) == {(m, item, state) for m in months for item in ITEMS for state in STATES},
            "incomplete item by State support")
    return cells


def schedule(raw, effective):
    """Check the original schedules in memory. Do not export descriptions or fees."""
    require(effective in EDITIONS, "unreviewed MBS edition")
    selected = {}
    parser = ET.iterparse(BytesIO(raw), events=("end",))
    for _, row in parser:
        if row.tag != "Data":
            continue
        code = row.findtext("ItemNum")
        if code in ITEMS:
            require(code not in selected, "duplicate scheduled item")
            mode, subgroup, start = ITEMS[code]
            expected = {"ItemNum": code, "SubItemNum": "", "ItemStartDate": start, "ItemEndDate": "",
                        "Category": "1", "Group": "A40", "SubGroup": subgroup,
                        "DescriptionStartDate": "01.11.2025",
                        "DescriptorChange": "Y" if effective == "2025-11" else "N"}
            require(all(len(row.findall(k)) == 1 and row.findtext(k) == v for k, v in expected.items()),
                    "schedule validity or item identity changed")
            description = row.findtext("Description") or ""
            require(len(row.findall("Description")) == 1 and description.startswith(mode.title() + " "),
                    "item description disagrees with modality")
            selected[code] = digest(description.encode())
        row.clear()
    require(parser.root.tag == "MBS_XML" and set(selected) == set(ITEMS), "incomplete schedule")
    return selected


def extract(read):
    # The effective schedule at processing time cannot identify the date of service.
    baseline = schedule(read("xml-" + EDITIONS[0]), EDITIONS[0])
    for effective in EDITIONS[1:]:
        require(schedule(read("xml-" + effective), effective) == baseline, "description changed between editions")
    other = read_table(read("2026-H1"), "2026-H1")
    rows = []
    for period in MONTHS:
        effective = max(start for start in EDITIONS if start <= period)
        cells = read_table(read(period), period)
        for key, (value, line) in sorted(cells.items()):
            month, item, state = key
            check_line = None
            if month in HALF:
                repeated, check_line = other.pop(key)
                require(repeated == value, "half-year service count disagrees with monthly publication")
            rows.append({"processing_month": month, "state": state, "item": item, "mode": ITEMS[item][0],
                         "services": value, "monthly_line": line, "edition": effective,
                         "comparison_line": check_line})
    require(not other and len(rows) == 192, "unexpected overlap or scope")
    return rows


def load_lock():
    return document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))


def check_catalogue(raw, entries):
    package = document(raw)
    data = package["result"]
    # The explicit licence and the site's generic isopen flag differ. Retain both for review.
    require(data["state"] == "active" and all(data[k] is False for k in ("archived", "private", "unpublished"))
            and data["isopen"] is False and data["license_title"] == "Creative Commons Attribution 3.0 Australia",
            "catalogue status or rights changed, review again")
    require(package["success"] is True and data["organization"]["name"] == "servicesaustralia"
            and data["id"] == "c8cee0b0-7b3a-4555-9bbb-f2acc0e4182b"
            and data["license_url"] == "http://creativecommons.org/licenses/by/3.0/au/"
            and "61506 to 61649" in data["notes"], "publisher, exclusions or terms changed")
    for period in (*MONTHS, "2026-H1"):
        entry = entries[period]
        title = "Jan to Jun 2026" if period == "2026-H1" else f"{month_name(period)} {period[:4]}"
        matches = [r for r in data["resources"] if r["id"] == entry["resource_id"]]
        require(len(matches) == 1 and matches[0]["name"] == title + " - MBS Item Data"
                and matches[0]["state"] == "active" and matches[0]["package_id"] == data["id"]
                and matches[0]["url"] == entry["url"] and matches[0]["format"] == "CSV"
                and matches[0]["last_modified"] == entry["last_modified"]
                and matches[0]["size"] == entry["bytes"], "catalogue identity changed")


def check_release(raw, url, effective):
    """Match the exact XML link and effective date inside the same publisher row."""
    require(url.startswith("https://www.mbsonline.gov.au/"), "unexpected schedule publisher")
    href = 'href="' + url.removeprefix("https://www.mbsonline.gov.au") + '"'
    rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw.decode("iso-8859-1"), re.I | re.S)
    matches = [row for row in rows if href in row]
    require(len(matches) == 1, "missing or ambiguous schedule link")
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", matches[0])).split())
    require(f"effective 1 {month_name(effective)} {effective[:4]}" in text, "wrong effective date")


def dossier(lock):
    evidence = {
        "analytical_rights": ["sa_scope", "landing", "data_terms", "cc_au", "mbs_terms", "sa_terms"],
        "item_definition": ["xml-" + e for e in EDITIONS],
        "modality_definition": ["mbs_index", "xml-2025-11", "xml-2026-08"],
        "reference_period": ["mbs_index", *("release-" + e for e in EDITIONS)],
        "native_geography": ["2026-H1"],
        "joint_dimension_support": ["2026-H1", "2026-10"],
    }
    gates = {name: {"status": "passed", "evidence_ids": ["review", *proof]}
             for name, proof in evidence.items()}
    gates.update({name: {"status": "insufficient"} for name in HOLDS})
    return {"schema_version": "1.0.0", "family": "modality", "candidate_id": "SA-MBS-A40-202511-202610",
            "scope": lock["scope"], "source_lock": lock, "data_source_id": MONTHS[0], "gates": gates}


def run(root, output):
    require(root.is_dir() and not root.is_symlink() and not root.resolve().is_relative_to(ROOT),
            "use the external retained source root")
    lock = load_lock()
    # The shared checker verifies every original, release note, review and terms file.
    decision = evaluate(dossier(lock), root)
    require(decision["status"] == "blocked" and {b["gate"] for b in decision["blockers"]} == set(HOLDS),
            "unexpected admission boundary")
    entries = {e["id"]: e for e in lock["sources"]}

    def read(key):
        entry = entries[key]
        # The half-year CSV exceeds the shared 8 MiB limit. Recheck the exact bytes we parse.
        path = root / entry["path"]
        require(not path.is_symlink() and path.is_file(), "missing original or symlink")
        with path.open("rb") as f:
            raw = f.read(entry["bytes"] + 1)
        require(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "source changed after review")
        return raw

    review = document(read("review"))
    require(review["holds"] == list(HOLDS), "review disagrees with hold")
    check_catalogue(read("catalogue"), entries)
    require(review["ckan_isopen"] is False and
            b'href="http://creativecommons.org/licenses/by/3.0/au/" rel="dc:rights">'
            b'Creative Commons Attribution 3.0 Australia</a>' in read("landing"),
            "dataset rights need review")
    for edition in EDITIONS:
        check_release(read("release-" + edition), entries["xml-" + edition]["url"], edition)
    rows = extract(read)
    report = {"schema": "digitalequity.mbs-modality-support.v1", "source_lock_sha256": LOCK_SHA,
              "review": review, "decision": decision, "services_by_published_cell": rows,
              "comparison_is_independent": False, "national_total": None, "population_rate": None,
              "release_authorised": False}
    _write_output(output, report)
    return {"sha256": digest(json_bytes(report)), "distinct_cells": len(rows),
            "matched_republications": sum(r["comparison_line"] is not None for r in rows),
            "status": decision["status"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output)))
    except (OSError, ValueError, TypeError, KeyError, csv.Error, ET.ParseError) as exc:
        parser.error(str(exc))
