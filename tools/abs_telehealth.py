#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify ABS survey telehealth margins without creating joint or claims data."""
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
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

EVIDENCE = ROOT / "conductor/verification/track-09-20261219"
LOCK = "cd748d74d19a824f6db6c5e2a34bf26bcb14f4831eae48499224354a6cf3a0f9"
GROUPS = ("GP", "Medical specialist", "Nurse", "Mental health professional", "Other health provider",
          "Total had a telehealth consultation for own health in the last 12 months")
COLUMNS = ("Most disadvantage", "2nd quintile", "3rd quintile", "4th quintile", "Least disadvantage",
           "Major Cities of Australia", "Inner Regional Australia", "Outer Regional/ Remote Australia", "Total")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def observation(count, rse, proportion, margin, fmt):
    require(all(map(number, (count, rse, proportion, margin))) and rse <= 50 and proportion <= 100,
            "missing or unusable survey value")
    caution = rse >= 25
    require(fmt == ('"*"#,##0.0' if caution else '#,##0.0'), "RSE and display caution disagree")
    return {"persons_thousands": count, "estimate_rse_percent": rse, "proportion_percent": proportion,
            "margin_95_percentage_points": margin, "rounded_zero_error": not rse or not margin,
            "estimate_quality": "use_with_caution" if caution else "published"}


def dimension(column):
    require(type(column) is int and 6 <= column <= 14, "outside selected survey columns")
    if column <= 10:
        return "irsd_2016"
    return "remoteness_2016" if column <= 13 else "australia"


def check_items(book):
    rows = list(book["Telehealth"].iter_rows(max_col=4, max_row=16, values_only=True))
    require(rows[5][3] == "TELEHTH" and rows[10][3] == "TELETYP"
            and "multiple response" in rows[10][0] and tuple(r[1] for r in rows[11:16]) == GROUPS[:5],
            "survey items changed")
    geo = list(book["Geography"].iter_rows(max_col=4, max_row=68, values_only=True))
    require(geo[19][3] == "RA16O" and "Disadvantage - 2016" in geo[55][0]
            and "Disadvantage - 2016" in geo[67][0], "geographical edition changed")


def sheet(book, name, unit, uncertainty):
    data = {i: row for i, row in enumerate(book[name].iter_rows(max_row=45, max_col=14), 1)}
    require(data[3][0].value.startswith(name + " Persons 15 years and over")
            and data[4][0].value == "Patient Experiences, 2024–25"
            and data[5][5].value == "Index of relative socio-economic disadvantage"
            and data[5][10].value == "Remoteness"
            and tuple(" ".join(c.value.split()) for c in data[6][5:]) == COLUMNS,
            "wrong survey year, population or column labels")
    require(data[7][1].value == unit and data[36][1].value == uncertainty,
            "estimate and uncertainty units differ")
    for i, group in enumerate(GROUPS, 9):
        label = group + ("(c)" if i == 14 else "")
        require(data[i][0].value == label and data[i+29][0].value == group, "mismatched uncertainty row")
    require(data[16][0].value == data[45][0].value == "Total persons", "wrong population base")
    return data


def extract(book):
    counts = sheet(book, "Table 26.1", "Estimate ('000)", "Relative standard error of estimate (%)")
    proportions = sheet(book, "Table 26.2", "Proportion of persons (%)", "95% Margin of error of proportion (±)")
    margins = []
    for column, label in enumerate(COLUMNS, 6):
        c = column - 1
        people, error = counts[16][c].value, counts[45][c].value
        require(number(people) and people > 0 and number(error) and error < 25
                and proportions[16][c].value == 100, "incomplete or unreliable population base")
        items = []
        for row, group in enumerate(GROUPS, 9):
            cell = counts[row][c]
            # ABS perturbs cells independently. Never recompute proportions,
            # margins, totals, joint distributions or unreported denominators.
            item = observation(cell.value, counts[row+29][c].value, proportions[row][c].value,
                               proportions[row+29][c].value, cell.number_format)
            items.append({"group": group, "estimate_row": row, "uncertainty_row": row+29, **item})
        margins.append({"dimension": dimension(column), "stratum": label, "column": get_column_letter(column),
                        "total_persons_thousands": people, "total_rse_percent": error,
                        "rounded_zero_population_error": error == 0, "observations": items})
    return margins


def decisions(root, lock):
    common = ("analytical_rights", "reference_period", "native_geography", "denominator",
              "allocation_basis", "suppression")
    held = ("item_definition", "joint_dimension_support")
    checks = {}
    for family, specific in (("further_outcomes", ("indicator_definition", "rate_standardisation")),
                             ("modality", ("modality_definition",))):
        gates = {k: {"status": "passed", "evidence_ids": ["review", "notes", "items"]} for k in common+specific}
        if family == "modality":
            gates.update({k: {"status": "insufficient"} for k in held})
        dossier = {"schema_version": "1.0.0", "candidate_id": "ABS-PEX-202425-26", "family": family,
                   "scope": "Published Australian survey margins only", "gates": gates,
                   "source_lock": lock, "data_source_id": "tele"}
        checks[family] = evaluate(dossier, root)
    require(checks["further_outcomes"]["status"] == "eligible_for_adapter_review"
            and checks["modality"]["status"] == "blocked", "unexpected scope for survey release")
    return checks


def run(root, output):
    lock = document(checked_read(EVIDENCE / "telehealth-lock.json", LOCK))
    checks = decisions(root, lock)
    sources = {s["id"]: s for s in lock["sources"]}

    def source(key):
        entry = sources[key]
        return checked_read(root / entry["path"], entry["sha256"])

    for key, reader in (("items", check_items), ("tele", extract)):
        book = openpyxl.load_workbook(BytesIO(source(key)), read_only=True, data_only=True, keep_links=False)
        try:
            result = reader(book)
        finally:
            book.close()
    report = {"schema": "digitalequity.abs-telehealth.v1", "source_lock_sha256": LOCK,
              "review": document(source("review")), "attribution": sources["tele"]["attribution"],
              "rights": sources["tele"]["rights"], "decisions": checks,
              "source_tables": {"persons_and_rse": "Table 26.1", "proportion_and_margin": "Table 26.2",
                                "population_row": 16, "population_rse_row": 45},
              "margins": result, "joint_estimate": None, "claims": None, "release_authorised": False}
    _write_output(output, report)
    return {"sha256": digest(json_bytes(report)), "strata": Counter(m["dimension"] for m in result),
            "quality": Counter(i["estimate_quality"] for m in result for i in m["observations"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output), indent=2))
    except (ValueError, OSError, TypeError, IndexError, KeyError, AttributeError) as error:
        parser.error(str(error))
