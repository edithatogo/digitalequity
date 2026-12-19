# SPDX-License-Identifier: Apache-2.0
"""Optional raw-cell check of the retained public overlap. No producer imports."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

RECEIPT = (Path(__file__).resolve().parents[1] /
           "conductor/verification/continuation-20261218/description/health-irsd-overlap-20261219.json")


def checked(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid input path")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("input differs from frozen bytes")
    return raw


def selected(row, family):
    if row["GeographicUnit"] != "SA3" or row["DemographicGroup"] != "All persons":
        return None
    year = row["Year"].replace("–", "-")
    if family == "pph":
        if (row["Worksheet"] == "Table4" and year == "2023-24"
                and row["PPHGroup"] == row["PPHCondition"] == "Total PPH"
                and row["MeasureName"] == "Hospitalisations per 100,000 people (age-standardised)"):
            return "PPH"
    elif (row["Worksheet"] == "Table 3" and year == "2024-25" and row["ServiceLevel"] == "Level 1"
          and row["MeasureName"] == "Services per 100 people"
          and row["Service"] in ("GP attendances (total)", "Allied Health attendances (total)",
                                 "Specialist attendances (total)")):
        return row["Service"]
    return None


def verify(aihw, abs_root):
    receipt = json.loads(checked(RECEIPT, "513769a73725ae6e6cceb6f4b74fc14260c4837e99b4e61eb252fd0596d088b9"))
    checked(aihw / "copyright.html", receipt["copyright_sha256"])
    for scope in ("fnq", "national"):
        expected = receipt["scopes"][scope]
        seifa = checked(abs_root / "seifa" / scope / "seifa_profiles.csv", expected["seifa_sha256"])
        scored = {row["geography_code"]: row["status"] == "observed"
                  for row in csv.DictReader(io.StringIO(seifa.decode("utf-8"), newline=""))}
        counts, seen = Counter(), set()
        for family, source in receipt["inputs"].items():
            raw = checked(aihw / (family + ".zip"), source["archive_sha256"])
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                for name in archive.namelist():
                    if not name.endswith(".csv"):
                        continue
                    with archive.open(name) as stream:
                        rows = csv.DictReader(io.TextIOWrapper(stream, encoding="cp1252", newline=""))
                        for row in rows:
                            code = row["GeographicCode"]
                            if code not in scored:
                                continue
                            outcome = selected(row, family)
                            if outcome is None:
                                continue
                            present = bool(row["MeasureValue"])
                            if (code, outcome) in seen or present == bool(row["Flag"]):
                                raise ValueError("duplicate native key or inconsistent source flag")
                            seen.add((code, outcome))
                            counts[scored[code], present] += 1
        if (len(scored) != expected["native_sa3s"] or len(seen) != 4 * len(scored)
                or counts[True, True] != expected["both_available"]
                or counts[False, False] != expected["both_missing"]
                or counts[True, False] + counts[False, False] != expected["health_missing"]
                or counts[False, True] + counts[False, False] != expected["irsd_missing"]):
            raise ValueError("direct missingness counts differ from retained receipt")
        print(scope, "verified comparable cells", counts[True, True], "of", len(seen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--aihw", required=True, type=Path)
    parser.add_argument("--abs", required=True, type=Path)
    args = parser.parse_args()
    verify(args.aihw, args.abs)
