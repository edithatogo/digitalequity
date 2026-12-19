#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproduce bounded PHIDU LGA profiles from a separately acquired release."""

import argparse
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path
import sys

import openpyxl
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.health_atlas_readiness import GATES, evaluate
from tools.intervention_history import _outside_repo as output_path, checked_read, digest, document

EVIDENCE = ROOT / "conductor/verification/track-09-20261219"
LOCK = "9d7dbafe7beafa5e9e254f3499e0bb4f148115c3519a6447aa8842674ec2b83f"
# Independent ABS allocation-file check. Excludes no-usual-address and offshore codes.
QLD_AREAS = "eeaca4f240407985090bef4f028781ff75352320600c6a7827e7a29076ec96cf"
AU_AREAS = "ed40da2fabed134c72611a0cb258907a8dbbf12c937d1d295410e33efdb5713b"
# Preserve publisher-native support. No estimates for absent areas or unknown rows.
MISSING_AREAS = ["51710", "51860", "99399"]
ED_GROUPS = ("Resuscitation", "Emergency", "Urgent", "Semi-urgent", "Non-urgent", "Total")
FNQ = frozenset("32080 32260 32500 32810 33830 34880 35670 35780 36820 36950 36960 37300 37570 37600".split())
GROUPS = (
    "General Medical Practitioners", "Hospital Practitioners non-specialist",
    "Specialist Practitioners", "Specialist Practitioners in training",
    "Total Medical Practitioners", "Registered Nurses only", "Registered Nurses who are also Midwives",
    "Total Registered Nurses", "Enrolled Nurses", "Midwives (may also be a Registered Nurse or Enrolled Nurse)",
    "Total Nurses (Registered Nurses, Enrolled Nurses or Midwives, each person only counted once)",
    "Dentists", "Total Dental Practitioners (includes Dentists, Oral health therapists, Dental hygienists, "
    "Dental therapists and Dental prosthetists)", "Total Psychologists", "Total Psychiatrists",
)
LICENCE = "This content is licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Australia licence."
AREA_HEADER = ("Code", "Name of Local Government Area of residence")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def text(cell):
    return " ".join(cell.split()) if isinstance(cell, str) else ""


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def profession(count, erp, rate, code=None):
    nulls = {"registered_count": None, "erp": None, "rate_per_100000": None}
    if code in ("44000", "57630"):
        require((count, erp, rate) == ("#", "..", ".."), "unexpected suppression pattern")
        return {"status": "source_suppressed", **nulls}
    require(all(map(number, (count, erp, rate))) and erp > 0 and rate == count / erp * 100000,
            "invalid workforce triplet or rate disagrees with numerator and population")
    # Even apparently integral values on these two rows share a fractional
    # denominator. Exclude the entire triplet instead of rounding the numerator.
    if code in ("72800", "79399"):
        require(type(erp) is float, "unexpected fractional area basis")
        return {"status": "fractional_input_unresolved", **nulls}
    require(type(count) is int and type(erp) is int, "expected integer counts")
    return {"status": "published", "registered_count": count, "erp": erp, "rate_per_100000": rate}


def workforce(row, number):
    require(len(row) == 61 and all(x is None for x in row[5::4]), "workforce table layout changed")
    require(all(row[i] == row[3] for i in range(3, 60, 4)), "inconsistent population across professions")
    return [{"group": name, "source_cell": f"{get_column_letter(col + 1)}{number}",
             **profession(*row[col:col+3], str(row[0]))}
            for name, col in zip(GROUPS, range(2, 59, 4), strict=True)]


def presentation(cells, code):
    count, rate, ratio, significance = cells
    missing = {"estimated_count": None, "indirect_asr_per_100000": None}
    if code == "71150":
        require(cells == (None,) * 4, "blank ED support changed")
        return {"status": "source_blank", **missing}
    if count == "#":
        require(cells[1:] == ("..", "..", ".."), "linked values beside withheld count")
        return {"status": "source_suppressed", **missing}
    require(all(map(number, (count, rate, ratio))) and count >= 6 and significance in ("", "*", "**"),
            "invalid presentation estimate or disclosure pattern")
    # We retain original fractional estimates and indirect rates. SR and
    # significance columns are checked for suppression but are not exported.
    return {"status": "published_estimate", "estimated_count": count, "indirect_asr_per_100000": rate}


def emergency(row, number):
    require(len(row) == 32 and all(v is None for v in row[7::5]), "unexpected ED table layout")
    require(row[2] in ("Good", "Acceptable", "Poor"), "unknown allocation quality")
    estimates = [{"group": group, "source_cell": f"{get_column_letter(i + 1)}{number}",
                  **presentation(tuple(row[i:i+4]), str(row[0]))}
                 for group, i in zip(ED_GROUPS, range(3, 29, 5), strict=True)]
    return {"allocation_quality": row[2], "estimates": estimates}


def area(code, name, inventory, seen):
    key = str(code)
    require(type(code) is int and key in inventory and key not in seen and inventory[key] == name,
            "duplicate, absent or mismatched area")
    return key


def check_header(rows):
    title, _, _, year, head = rows[:5]
    require(text(title[1]) == LICENCE and head[:2] == AREA_HEADER, "licence or area basis changed")
    require(tuple(map(text, title[2::4])) == GROUPS, "unreviewed professional groups")
    for i in range(2, 59, 4):
        require(year[i] == 2023 and head[i:i+3] == ("Number", "Population (ERP)", "Rate per 100,000 people"),
                "workforce year or measures changed")


def check_ed_header(rows):
    title, _, _, year, head = rows[:5]
    require(text(title[1]) == LICENCE and head[:3] == AREA_HEADER + ("Quality indicator*",),
            "ED licence or geography changed")
    require("estimated from Population Health Areas" in text(rows[-2][1]), "missing allocation caveat")
    for group, i in zip(ED_GROUPS, range(3, 29, 5), strict=True):
        require(text(title[i]) == f"Emergency department presentations: {group} presentations"
                and year[i] == "2022/23" and head[i:i+4] == ("Number", "ASR per 100,000", "SR", "Sig."),
                "ED year, group or units changed")


def number_rows(rows, scope):
    # National rows are separated by state headers. Drop official composites
    # and unknown addresses rather than interpreting either as an LGA.
    unknown = set()
    for number, row in enumerate(rows[5:], 6):
        code, name = row[:2]
        if code is None or (type(code) is str and name is None and code.isupper()):
            continue
        require(type(code) is int, "invalid area code")
        if code % 10000 == 9999:
            require(text(name).startswith("Unknown ") and code not in unknown, "invalid unknown area")
            unknown.add(code)
        else:
            yield number, row
    expected = {39999} if scope == "qld" else {i * 10000 + 9999 for i in range(1, 9)}
    require(unknown == expected, "unknown area inventory changed")


def read_profiles(book, scope):
    front = list(book["Front_page"].iter_rows(max_row=7, max_col=2, values_only=True))
    edition = ["Data by Local Government Area (2021 ASGS)", "Published 2026: December 2026"]
    title = ["Social Health Atlas of Australia"] + (["Queensland"] if scope == "qld" else [])
    require([text(row[1]) for row in front[3:] if text(row[1])] == title + edition,
            "wrong PHIDU workbook edition")
    key = list(book["Key"].iter_rows(min_row=8, max_row=9, max_col=2, values_only=True))
    require(key[0][0] == "#" and "less than 6" in key[0][1] and key[1][0] == "..",
            "suppression key changed")
    rows = list(book["Health_workforce"].values)
    check_header(rows)
    inventory = {str(row[0]): row[1] for _, row in number_rows(rows, scope)}
    expected = QLD_AREAS if scope == "qld" else AU_AREAS
    require(digest(encode(inventory)) == expected, "unexpected area codes or names")
    profiles = {}
    for number, row in number_rows(rows, scope):
        key = area(*row[:2], inventory, profiles)
        profiles[key] = {"name": row[1], "workforce": workforce(row, number)}
    require(FNQ <= profiles.keys(), "missing FNQ member")
    ed = list(book["ED_total_triage_category"].values)
    check_ed_header(ed)
    seen = set()
    for number, row in number_rows(ed, scope):
        key = area(*row[:2], inventory, seen)
        profiles[key]["ed"] = emergency(row, number)
        seen.add(key)
    require(seen == profiles.keys(), "ED coverage differs from workforce coverage")
    return profiles


def gate(lock, source_root, scope, family):
    # Restrict each affirmative decision to the scope of the pinned review.
    # Additional requirements in a future atlas version must stop this replay.
    common = {"analytical_rights", "denominator", "reference_period", "native_geography", "suppression"}
    outcome = common | {"indicator_definition", "allocation_basis"}
    reviewed = {"phidu": outcome, "further_outcomes": outcome | {"rate_standardisation"},
                "workforce": common}[family]
    gates = {k: {"status": "passed", "evidence_ids": ["review", "notes"]} if k in reviewed
             else {"status": "insufficient"} for k in GATES[family]}
    dossier = {"schema_version": "1.0.0", "candidate_id": "PHIDU-202612-" + scope, "family": family,
               "scope": scope + " published resident LGA profiles only", "gates": gates,
               "source_lock": lock, "data_source_id": scope}
    return evaluate(dossier, source_root)


def snapshot(source_root, entry):
    # Parse exactly the verified snapshot, never a subsequent path read.
    path = source_root / entry["path"]
    require(path.is_file() and not path.is_symlink(), "expected regular workbook")
    with path.open("rb") as stream:
        raw = stream.read(entry["bytes"] + 1)
    require(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "workbook changed during read")
    return raw


def extract(source_root, scope):
    lock = document(checked_read(EVIDENCE / "phidu-lock.json", LOCK))
    lock["sources"] = [entry for entry in lock["sources"] if entry["id"] in {"notes", "terms", "review", scope}]
    sources = {entry["id"]: entry for entry in lock["sources"]}
    gates = {
        "phidu": gate(lock, source_root, scope, "phidu"),
        "further_outcomes": gate(lock, source_root, scope, "further_outcomes"),
        "workforce": gate(lock, source_root, scope, "workforce"),
    }
    require(all(gates[k]["status"] == "eligible_for_adapter_review" for k in ("phidu", "further_outcomes"))
            and gates["workforce"]["status"] == "blocked", "unexpected source eligibility")
    raw = snapshot(source_root, sources[scope])
    review = document(snapshot(source_root, sources["review"]))
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        profiles = read_profiles(book, scope)
    finally:
        book.close()
    return {"schema": "digitalequity.phidu-lga.v1", "scope": scope, "source_lock_sha256": LOCK,
            "workbook_sha256": sources[scope]["sha256"], "attribution": sources[scope]["attribution"],
            "rights": sources[scope]["rights"], "source_review": review, "gates": gates,
            "sheets": {"workforce": "Health_workforce", "ed": "ED_total_triage_category"},
            "geography": "ASGS 2021 LGA of residence, as labelled by PHIDU",
            "abs_areas_absent": MISSING_AREAS if scope == "aust" else [],
            "fnq_codes": sorted(FNQ), "profiles": profiles,
            "facility_capacity": None, "fte": None, "release_authorised": False}


def match_regional(receipt, expected):
    require(receipt and receipt.is_file() and not receipt.is_symlink(), "expected regional result")
    regional = encode(expected)
    with receipt.open("rb") as stream:
        require(stream.read(len(regional) + 1) == regional, "regional output differs from verified replay")
    return digest(regional)


def same_region(qld, aust):
    require(set(qld) == {code for code in aust if code.startswith("3")}, "Queensland membership differs")
    # Source rows move in the national sheet. Only cell addresses may differ.
    def without_addresses(items):
        return [{k: v for k, v in row.items() if k != "source_cell"} for row in items]

    for code, left in qld.items():
        right = aust[code]
        require(left["name"] == right["name"]
                and left["ed"]["allocation_quality"] == right["ed"]["allocation_quality"]
                and without_addresses(left["workforce"]) == without_addresses(right["workforce"])
                and without_addresses(left["ed"]["estimates"]) == without_addresses(right["ed"]["estimates"]),
                "inconsistent regional measures")


def run(args):
    output = output_path(args.output)
    if args.scope == "aust":
        require(args.regional is not None, "national replay requires a regional receipt")
        regional = extract(args.source_root, "qld")
        checksum = match_regional(args.regional, regional)
    else:
        require(args.regional is None, "regional argument is only for national execution")
    result = extract(args.source_root, args.scope)
    profiles = result["profiles"]
    if args.scope == "aust":
        same_region(regional["profiles"], profiles)
        result["regional_sha256"] = checksum
    data = encode(result)
    summary = {"scope": args.scope, "areas": len(profiles), "fnq_areas": len(FNQ),
               "workforce": Counter(r["status"] for p in profiles.values() for r in p["workforce"]),
               "ed": Counter(r["status"] for p in profiles.values() for r in p["ed"]["estimates"]),
               "ed_allocation": Counter(p["ed"]["allocation_quality"] for p in profiles.values()),
               "profile_sha256": digest(data)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as file:
        file.write(data)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--scope", choices=["qld", "aust"], required=True)
    parser.add_argument("--regional", type=Path)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    try:
        print(json.dumps(run(parser.parse_args()), indent=2))
    except (ValueError, OSError, KeyError, IndexError, TypeError) as error:
        parser.error(str(error))
