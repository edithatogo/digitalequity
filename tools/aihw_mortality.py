# SPDX-License-Identifier: Apache-2.0
"""Replay AIHW Table S6.3 national mortality by registration year offline."""

import argparse
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

EVIDENCE = ROOT / "conductor/verification/track-09-20261220/aihw-mortality"
LOCK_SHA = "355fd1de92a6f69a5bed97384ffd70d3d5ea8ae0bccf02d9418a1ea24869c4cc"
TABLE = "Table S6.3"
TITLE = ("Table S6.3: Potentially avoidable deaths (among people aged under 75), "
         "numbers, per cent and rates, by sex, 1997–2024")
HEADERS = ("Number", "Per cent", "Crude rate (deaths per 100,000)", "ASR (deaths per 100,000)")
FIELDS = ("death_count", "percent_of_under75_deaths", "crude_rate_per_100000", "direct_asr_per_100000")
GROUPS = ((2, "Males"), (7, "Females"), (12, "Persons"))
METHOD_MARKERS = {
    36: ("Year refers to year of registration of death.",
         "2021 and earlier are based on the final version",
         "2022 are based on the revised version",
         "2023 and 2024 are based on the preliminary version",
         "subject to further revision"),
    37: ("2022, 2023, 2024", "should be interpreted with caution"),
    38: ("Prior to the 2022 data release", "reference year", "may not equal previously published data"),
    39: ("people aged less than 75", "740864"),
    40: ("Per cent of all deaths of people aged under 75 years.",),
    41: ("Crude rates are calculated using the estimated resident population at 30 June for each year.",
         "Age-standardised rates are directly standardised to the Australian estimated resident population "
         "at 30 June 2001."),
    42: ("Source: AIHW National Mortality Database.",),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_table(book):
    """Read the reviewed rectangle without calculating or completing values."""
    check("Contents" in book.sheetnames and TABLE in book.sheetnames, "required mortality table absent")
    check(book["Contents"]["B6"].value == "Released 18 June 2026", "mortality release changed")
    rows = {n: row for n, row in enumerate(
        book[TABLE].iter_rows(max_row=58, max_col=20, values_only=True), 1)}
    check(rows[1] == (TITLE,) + (None,) * 19, "mortality table identity or population changed")
    labels, headers = [None] * 20, ["Year"] + [None] * 19
    for col, label in GROUPS:
        labels[col - 1] = label
        headers[col - 1:col + 3] = HEADERS
    check(rows[4] == tuple(labels) and rows[5] == tuple(headers), "mortality labels or units changed")
    check(rows[34][:2] == ("ASR", "age-standardised rate") and rows[35][0] == "Notes",
          "mortality year support or footer changed")
    for number, markers in METHOD_MARKERS.items():
        note = rows[number][0]
        check(isinstance(note, str) and all(marker in note for marker in markers),
              f"mortality methodology changed at A{number}")
    observations = []
    for row, year in enumerate(range(1997, 2025), 6):
        values = rows[row]
        check(type(values[0]) is int and values[0] == year, "missing, duplicate or changed registration year")
        check(all(values[col - 1] is None for col in (6, 11, 16, 17, 18, 19, 20)),
              "unexpected value outside selected sex blocks")
        revision = "final" if year <= 2021 else "revised" if year == 2022 else "preliminary"
        for col, sex in GROUPS:
            measures = values[col - 1:col + 3]
            check(type(measures[0]) is int and measures[0] >= 0, "invalid or unavailable death count")
            check(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in measures[1:])
                  and measures[1] <= 100, "invalid or unavailable percentage or rate")
            observations.append({
                "registration_year": year, "sex": sex, "revision_status": revision, "status": "published",
                **dict(zip(FIELDS, measures, strict=True)), "year_cell": f"A{row}",
                "source_cells": {field: f"{get_column_letter(col + offset)}{row}"
                                 for offset, field in enumerate(FIELDS)},
            })
    return observations


def assess(dossier, root):
    decision = evaluate(dossier, root)
    check(decision["status"] == "eligible_for_adapter_review", "mortality source evidence incomplete")
    return decision


def extract(source_root):
    lock = document(checked_read(EVIDENCE / "source-lock.json", LOCK_SHA))
    sources = {entry["id"]: entry for entry in lock["sources"]}
    review = document(checked_read(EVIDENCE / "review.json", sources["review"]["sha256"]))
    decision = assess({
        "schema_version": "1.0.0", "family": "further_outcomes", "candidate_id": review["candidate_id"],
        "scope": review["scope"], "gates": review["gates"], "source_lock": lock, "data_source_id": "book",
    }, source_root)

    def raw(identity):
        entry = sources[identity]
        return read_edition(source_root / entry["path"], entry["bytes"], entry["sha256"])

    resources = document(raw("metadata"))["results"]
    matches = [entry for entry in resources if entry.get("resultTitle") == "Data tables: Deaths in Australia"]
    check(len(matches) == 1 and matches[0]["catNum"] == "PHE 229"
          and matches[0]["resultDate"] == "2026-06-18T00:00:00" and matches[0]["resultFileType"] == "XLSX"
          and matches[0]["baseUrl"] + matches[0]["resultUrl"] == sources["book"]["url"],
          "mortality workbook provenance is ambiguous")
    book = openpyxl.load_workbook(BytesIO(raw("book")), read_only=True, data_only=False, keep_links=False)
    try:
        observations = read_table(book)
    finally:
        book.close()
    return {
        "schema": "digitalequity.aihw-mortality.v1", "source_lock_sha256": LOCK_SHA,
        "workbook": sources["book"], "source_review": review, "decision": decision,
        "table": TABLE, "geography": {"type": "national", "name": "Australia"},
        "time_basis": "year_of_registration",
        "measure_units": {"death_count": "deaths", "percent_of_under75_deaths": "percent",
                          "crude_rate_per_100000": "deaths per 100000 population",
                          "direct_asr_per_100000": "deaths per 100000 population; direct standardisation"},
        "age_standard_population": "Australian estimated resident population at 30 June 2001",
        "observations": observations, "denominator_counts": None, "confidence_intervals": None,
        "local_panel": None, "causal_effect": None, "scientific_acceptance": False, "release_authorised": False,
    }


def run(source_root, output):
    report = extract(source_root)
    _write_output(output, report)
    observations = report["observations"]
    return {"sha256": digest(json_bytes(report)), "observations": len(observations),
            "measure_cells": 4 * len(observations),
            "revision_statuses": dict(Counter(r["revision_status"] for r in observations))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output), indent=2))
    except (ValueError, OSError, KeyError, TypeError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
