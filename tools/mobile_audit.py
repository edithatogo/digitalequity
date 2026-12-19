"""Inventory the September 2026 public audit CSV offline without exporting rows."""
from __future__ import annotations

import argparse
import csv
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--expected-sha256", help="compare against an independently retained fingerprint")
    args = parser.parse_args()
    try:
        if args.csv.is_symlink() or not args.csv.is_file():
            raise ValueError("expected a regular local file")
        with args.csv.open("rb") as stream:
            result = inventory(stream.read(MAX_BYTES + 1))
        if args.expected_sha256 is not None and result["sha256"] != args.expected_sha256:
            raise ValueError("CSV differs from the separately retained SHA-256")
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
