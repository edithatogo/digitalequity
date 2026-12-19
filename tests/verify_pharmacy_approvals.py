# SPDX-License-Identifier: Apache-2.0
"""Verify an exact offline pharmacy check from the underlying workbook XML."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from source_readiness import verify_sources
from verify_rogs_gp import check, sheets

LOCK = ROOT / "conductor/verification/track-09-20261219/pharmacy/source-lock.json"
LOCK_SHA = "a036a2814276ac40246fb067bd27d2080ddaf05a7d10fbbd9291ad3750690b70"
REPORT_SHA = "551d57678777043efdddd02ae2c44976eaaa25343ba5b31f140a68ea4597b369"


def verify(root, report):
    check(not LOCK.is_symlink() and LOCK.is_file(), "source lock must be a regular file")
    raw = LOCK.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == LOCK_SHA, "unknown source edition")
    lock = json.loads(raw)
    verify_sources(lock, root)
    for item in lock["personal_reference_only"]:
        path = root / item["path"]
        check(not path.is_symlink() and path.is_file() and path.stat().st_size == item["bytes"]
              and hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"], "reference changed")
    check(not report.is_symlink() and report.is_file() and report.stat().st_size == 3477,
          "report length or file type changed")
    raw = report.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == REPORT_SHA, "unreviewed report")
    result = json.loads(raw)
    check(result["decision"]["status"] == "blocked" and not result["independent_inventory"]
          and not result["release_authorised"] and result["source_lock_sha256"] == LOCK_SHA, "bad scope")
    files = {item["path"]: item["sha256"] for item in lock["sources"] + lock["personal_reference_only"]}
    archive = "pharmacy/2018-chapter10-attachment.xlsx"
    detail, summary = sheets(root / "rogs.xlsx", files["rogs.xlsx"], (18, 19))
    old, = sheets(root / archive, files[archive], (19,))
    pbs, = sheets(root / "pbs.xlsx", files["pbs.xlsx"], (37,))
    check(detail["B23"] == summary["A45"] == old["A23"] == "Number of pharmacies"
          and "Community Pharmacies" in pbs["B4"] and "30 June 2025" in pbs["A2"], "wrong class or date")
    check("PhARIA" in old["E1"] and "2017" in old["E1"] and "no metropolitan areas" in detail["C377"]
          and detail["R359"] > 0, "2017 geography conflict changed")
    observed_2017, observed_2025 = [], []
    for col, prior, pbs_row in zip("MNOPQRSTU", "FGHIJKLMN", [5, 6, 7, 9, 8, 10, 12, 11, 13], strict=True):
        place = detail[col+"2"].split()[0]
        check(place == old[prior+"2"].split()[0] == summary[col+"2"].split()[0]
              and ("Total" if col == "U" else place.upper()) == pbs[f"A{pbs_row}"], "place mismatch")
        for i, line in enumerate((359, 337, 315, 293, 271, 219, 154, 89, 24)):
            year = 2017 + i
            end = line + (1 if year < 2022 else 7)
            # Table 10A.18 reports latest first. Rows 55 and 65 end with 2017.
            check(summary[f"C{55-i}"] == summary[f"C{65-i}"] == str(year)
                  and detail[f"{col}{line}"] == summary[f"{col}{55-i}"]
                  and detail[f"{col}{end}"] == summary[f"{col}{65-i}"], "time series mismatch")
            if year >= 2022:
                fine = [detail[f"{col}{r}"] for r in range(line+1, end)]
                check(sum(n for n in fine if n != "..") == detail[f"{col}{end}"], "fine area mismatch")
        # Verify the two dated comparisons using components, not either printed subtotal.
        historical = sum(old[f"{prior}{i}"] for i in range(24, 30))
        latest = sum(detail[f"{col}{i}"] for i in range(24, 31) if detail[f"{col}{i}"] != "..")
        if historical != sum(summary[f"{col}{i}"] for i in (55, 65) if summary[f"{col}{i}"] != ".."):
            observed_2017.append(place)
        if latest != pbs[f"B{pbs_row}"]:
            observed_2025.append(place)
    check(observed_2017 == result["rogs_2017_total_disagreements"] == ["NSW", "Vic"]
          and observed_2025 == result["table_13_2025_total_disagreements"] == [], "comparison changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify(args.source_root, args.report)
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
    print('{"status":"verified","scope":"same releases, separate XML parser"}')
