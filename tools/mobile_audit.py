"""Inventory the September 2026 public audit CSV offline without exporting rows."""
from __future__ import annotations

import argparse
import csv
from datetime import date
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re

MAX_BYTES = 5_000_000


def inventory(data: bytes) -> dict:
    """Check file structure before review. An inventory never confers usage rights."""
    if not 0 < len(data) <= MAX_BYTES or b"\x00" in data:
        raise ValueError("empty, binary or oversized CSV")
    table = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = next(table, [])
    if not 2 <= len(header) <= 100 or any(
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_ /.()%-]{0,99}", h) for h in header
    ) or len({h.strip().casefold() for h in header}) != len(header):
        raise ValueError("expected distinct column names")
    records = 0
    for row in table:
        if len(row) != len(header) or not any(cell.strip() for cell in row):
            raise ValueError(f"invalid row at line {table.line_num}")
        records += 1
    if not records:
        raise ValueError("no records")
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "columns": header,
        "records": records,
        "analytical_admission": False,
    }


# This pins one publisher object independently retrieved on 19 December.
# The generic inventory above remains useful for reviewing future releases.
SEPTEMBER_SHA256 = "783047919d10b87b01cd703fa976d094ab47aaeedf4ccf95f3da8973b70a589c"
SEPTEMBER_COLUMNS = (
    "WKT", "fid", "Tile Id", "MNO", "State", "LGA", "Audit Data",
    "MNO Predicted Coverage", "MNO Feedback on non-alignment", "Further Details",
    "Year", "Day", "Month", "Batch Item",
)
JURISDICTIONS = {
    "ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA", "New South Wales",
    "Northern Territory", "Queensland", "South Australia", "Victoria", "Western Australia",
}
PAIR = re.compile(r"(-?[0-9]{1,18}(?:\.[0-9]{1,24})?) +(-?[0-9]{1,18}(?:\.[0-9]{1,24})?)")


def _check_wkt(text: str) -> None:
    """Validate this release's 2D ring syntax only. No CRS or topology claim."""
    def ring(match):
        points = []
        for item in match[1].split(","):
            pair = PAIR.fullmatch(item.strip())
            if pair is None:
                raise ValueError("invalid coordinate pair")
            points.append((Decimal(pair[1]), Decimal(pair[2])))
        if len(points) < 4 or points[0] != points[-1] or len(set(points)) < 3:
            raise ValueError("expected a closed ring with three distinct points")
        return "R"

    body = text.removeprefix("MULTIPOLYGON ")
    if text == body or not re.fullmatch(r"[0-9., ()-]+", body):
        raise ValueError("expected 2D multipolygon notation")
    rings = re.sub(r"\(([^()]*)\)", ring, body).replace(" ", "")
    polygon = r"\(R(?:,R)*\)"
    if not re.fullmatch(rf"\({polygon}(?:,{polygon})*\)", rings):
        raise ValueError("invalid multipolygon grouping")


def check_structure(data: bytes) -> dict:
    """Inspect field consistency without granting rights or emitting observations."""
    result = inventory(data)
    if tuple(result["columns"]) != SEPTEMBER_COLUMNS:
        raise ValueError("unexpected September columns")
    table = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    next(table)
    identifiers, features, tiles, days = set(), set(), set(), set()
    conflict = False
    for row in table:
        (wkt, fid, tile, mno, state, lga, audit, predicted, feedback, _details,
         year, day, month, batch) = row
        if not all(re.fullmatch(r"0|[1-9][0-9]{0,8}", v)
                   for v in (fid, tile, year, month, day)):
            raise ValueError("invalid identifier or date component")
        if not re.fullmatch(r"[0-9]{6}-(?:y[0-9])?b[0-9]", batch):
            raise ValueError("invalid batch label")
        if (batch, fid) in identifiers:
            raise ValueError("duplicate batch and feature identifier")
        when = date(int(year), int(month), int(day))
        if not date(2024, 1, 1) <= when <= date(2026, 9, 18):
            raise ValueError("date outside the audit and publication period")
        if (mno not in {"Optus", "TPG", "Telstra"} or state not in JURISDICTIONS
                or not lga.strip() or audit != "No audit roads coverage"
                or predicted not in {"With MNO claimed coverage", "No MNO claimed coverage"}
                or feedback not in {"Coverage not found", "No feedback from MNO"}):
            raise ValueError("unrecognised September field")
        _check_wkt(wkt)
        # A publisher-defined failure to find predicted coverage presupposes
        # a positive prediction. Preserve the contradiction, never recode it.
        if feedback == "Coverage not found" and predicted == "No MNO claimed coverage":
            conflict = True
        identifiers.add((batch, fid))
        features.add(fid)
        tiles.add((tile, mno))
        days.add(when)
    return {
        **result,
        "field_date_range": [min(days).isoformat(), max(days).isoformat()],
        "batch_fid_unique": len(identifiers) == result["records"],
        "fid_unique": len(features) == result["records"],
        "tile_operator_unique": len(tiles) == result["records"],
        "feedback_prediction_conflict": conflict,
        "analysis_rows": None,
        "comparison_release": None,
        "survey_denominator": None,
        "raw_redistribution": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--expected-sha256", help="compare against an independently retained fingerprint")
    parser.add_argument("--september-2026", action="store_true",
                        help="check the pinned release and its field consistency")
    args = parser.parse_args()
    try:
        if args.csv.is_symlink() or not args.csv.is_file():
            raise ValueError("expected a regular local file")
        with args.csv.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if args.september_2026 and hashlib.sha256(data).hexdigest() != SEPTEMBER_SHA256:
            raise ValueError("CSV differs from the September release fingerprint")
        result = check_structure(data) if args.september_2026 else inventory(data)
        if args.expected_sha256 is not None and result["sha256"] != args.expected_sha256:
            raise ValueError("CSV differs from the separately retained SHA-256")
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
