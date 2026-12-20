# SPDX-License-Identifier: Apache-2.0
"""Reproduce published PHIDU mortality measures without constructing an annual panel."""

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
from tools.edition_bytes import read_edition
from tools.intervention_history import _outside_repo as output_path, checked_read, digest, document
from tools.phidu_atlas import (
    AREA_HEADER, AU_AREAS, FNQ, LICENCE, MISSING_AREAS, QLD_AREAS,
    area, encode, match_regional, number_rows, require, text,
)
from tools.source_readiness import verify_sources

EVIDENCE = ROOT / "conductor/verification/track-09-20261220/mortality"
LOCK = "9e8f0b12021817655b4c381f72ab8e9268398cefbd1ca41b73e2d1c8cc4d7f66"
SHEET = "Avoidable_mortality_by_sex"
PERIOD = "2019 to 2023"
GROUPS = tuple(f"Deaths from all avoidable causes, {sex} 0 to 74 years"
               for sex in ("males", "females", "persons"))
HEADINGS = (
    "Number", "Average annual ASR per 100,000",
    "Average annual ASR per 100,000 - lower 95% C.I.",
    "Average annual ASR per 100,000 - upper 95% C.I.",
    "SDR", "SDR - lower 95% C.I.", "SDR - upper 95% C.I.", "Sig.",
)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def measures(cells):
    require(len(cells) == 8, "unexpected mortality measure block")
    count, rate, lower, upper, ratio, ratio_lower, ratio_upper, significance = cells
    if count == "#":
        require(tuple(cells[1:7]) == ("..",) * 6 and significance in ("..", ""),
                "linked mortality suppression changed")
        return {"number": None, "average_annual_indirect_asr_per_100000": None,
                "asr_95_ci": None, "sdr": None, "sdr_95_ci": None,
                "significance": None, "status": "source_suppressed",
                "number_is_whole": False,
                "source_disclosure": {"number": "#", "linked_measures": "..",
                                      "significance": significance}}
    require(all(number(v) for v in cells[:7]), "invalid or withheld mortality number")
    whole = count == int(count)
    require(not whole or count == 0 or count >= 5, "unwithheld small mortality count")
    require(lower <= rate <= upper and ratio_lower <= ratio <= ratio_upper,
            "invalid mortality uncertainty interval")
    require(significance in (None, "", "*", "**"), "unknown mortality significance marker")
    require(count != 0 or all(v == 0 for v in cells[1:7]), "nonzero measures beside zero deaths")
    # Source Number cells contain genuine fractions. Preserve them verbatim;
    # they have no qualified interpretation as individual death counts.
    return {"number": count, "average_annual_indirect_asr_per_100000": rate,
            "asr_95_ci": [lower, upper], "sdr": ratio,
            "sdr_95_ci": [ratio_lower, ratio_upper], "significance": significance,
            "status": "published_whole_number" if whole else "fractional_number_unresolved",
            "number_is_whole": whole, "source_disclosure": None}


def check_header(rows):
    require(len(rows) >= 5 and all(len(row) == 28 for row in rows[:5]),
            "mortality table width changed")
    require(text(rows[0][1]) == LICENCE and tuple(rows[4][:2]) == AREA_HEADER,
            "mortality licence or residence support changed")
    for start, label in zip((2, 11, 20), GROUPS, strict=True):
        require(text(rows[0][start]) == label and rows[3][start] == PERIOD,
                "mortality group, age range or observation window changed")
        require(tuple(map(text, rows[4][start:start + 8])) == HEADINGS,
                "mortality measure definition changed")


def row_measures(row, row_number):
    require(len(row) == 28 and row[10] is None and row[19] is None,
            "mortality table width or separator changed")
    return [{"sex": sex, "source_cell": f"{get_column_letter(start + 1)}{row_number}",
             **measures(row[start:start + 8])}
            for sex, start in zip(("males", "females", "persons"), (2, 11, 20), strict=True)]


def read_profiles(book, scope):
    front = list(book["Front_page"].iter_rows(max_row=7, max_col=2, values_only=True))
    title = ["Social Health Atlas of Australia"] + (["Queensland"] if scope == "qld" else [])
    require([text(row[1]) for row in front[3:] if text(row[1])] == title + [
        "Data by Local Government Area (2021 ASGS)", "Published 2026: December 2026"],
        "wrong mortality workbook edition")
    key = list(book["Key"].iter_rows(min_row=8, max_row=9, max_col=2, values_only=True))
    require(key[0][0] == "#" and "replaces numbers from 1 to 4 for deaths indicators" in key[0][1]
            and key[1][0] == "..", "mortality disclosure key changed")
    rows = list(book[SHEET].values)
    check_header(rows)
    selected = list(number_rows(rows, scope))
    inventory = {str(row[0]): row[1] for _, row in selected}
    require(digest(encode(inventory)) == (QLD_AREAS if scope == "qld" else AU_AREAS),
            "mortality native-area code or name inventory changed")
    profiles = {}
    for row_number, row in selected:
        code = area(*row[:2], inventory, profiles)
        profiles[code] = {"name": row[1], "mortality": row_measures(row, row_number)}
    require(FNQ <= profiles.keys(), "mortality FNQ member missing")
    return profiles


def extract(source_root, scope):
    require(scope in ("qld", "aust"), "unsupported mortality scope")
    require(not source_root.resolve().is_relative_to(ROOT.resolve()), "source data must stay outside Git")
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK))
    lock["sources"] = [row for row in lock["sources"] if row["id"] in ("terms", "notes", "review", scope)]
    sources = verify_sources(lock, source_root)
    entries = {row["id"]: row for row in lock["sources"]}

    def raw(identity):
        row = entries[identity]
        return read_edition(source_root / row["path"], row["bytes"], row["sha256"])

    review = document(raw("review"))
    require(review["schema"] == "digitalequity.phidu-mortality-review.v1"
            and review["period"] == PERIOD and review["source_admitted"] is False,
            "unexpected mortality review scope")
    book = openpyxl.load_workbook(BytesIO(raw(scope)), read_only=True, data_only=True, keep_links=False)
    try:
        profiles = read_profiles(book, scope)
    finally:
        book.close()
    return {"schema": "digitalequity.phidu-mortality.v1", "scope": scope,
            "source_lock_sha256": LOCK, "workbook_sha256": entries[scope]["sha256"],
            "sources": sources, "review": review, "attribution": entries[scope]["attribution"],
            "rights": entries[scope]["rights"], "sheet": SHEET, "period": PERIOD,
            "geography": "ASGS 2021 LGA of usual residence, as published by PHIDU",
            "fnq_codes": sorted(FNQ), "abs_areas_absent": MISSING_AREAS if scope == "aust" else [],
            "profiles": profiles, "annual_observations": None, "regional_aggregate": None,
            "causal_effect": None, "source_admitted": False, "native_qualification": False,
            "release_authorised": False}


def same_region(qld, aust):
    require(qld.keys() == {code for code in aust if code.startswith("3")},
            "mortality Queensland membership differs")
    for code, left in qld.items():
        right = aust[code]
        def without_addresses(rows):
            return [{k: v for k, v in row.items() if k != "source_cell"} for row in rows]
        require(left["name"] == right["name"]
                and without_addresses(left["mortality"]) == without_addresses(right["mortality"]),
                "regional mortality value or disclosure decision differs")


def run(args):
    output = output_path(args.output)
    if args.scope == "aust":
        require(args.regional is not None, "national mortality replay requires a regional output")
        regional = extract(args.source_root, "qld")
        regional_hash = match_regional(args.regional, regional)
    else:
        require(args.regional is None, "regional argument is only for national execution")
    result = extract(args.source_root, args.scope)
    if args.scope == "aust":
        same_region(regional["profiles"], result["profiles"])
        result["regional_sha256"] = regional_hash
    raw = encode(result)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(raw)
    profiles = result["profiles"]
    return {"scope": args.scope, "native_areas": len(profiles), "fnq_areas": len(FNQ),
            "measure_groups": sum(len(row["mortality"]) for row in profiles.values()),
            "statuses": Counter(m["status"] for row in profiles.values() for m in row["mortality"]),
            "fnq_statuses": Counter(m["status"] for code in FNQ for m in profiles[code]["mortality"]),
            "output_sha256": digest(raw), "source_admitted": False, "release_authorised": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--scope", choices=("qld", "aust"), required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--regional", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    try:
        print(json.dumps(run(parser.parse_args()), indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        parser.error(str(error))
