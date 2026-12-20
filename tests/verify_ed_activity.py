# SPDX-License-Identifier: Apache-2.0
"""Read alphabetical facility lists and original physical ED lines independently."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition

REPORT = (9498, "f39a1af7ff34d205f8ed63740c67b673c955acb1a8392e372f34b2596897498e")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(root, path):
    report = json.loads(read_edition(path, *REPORT))
    raw = (ROOT / "conductor/verification/track-09-20261219/ed-activity/source-lock.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == report["source_lock_sha256"], "wrong lock")
    files = {s["id"]: read_edition(root / s["path"], s["bytes"], s["sha256"])
             for s in json.loads(raw)["sources"]}
    with TemporaryDirectory(dir=root) as scratch:
        pdf = Path(scratch) / "list.pdf"
        pdf.write_bytes(files["appendix"])
        text = subprocess.run(["mutool", "draw", "-q", "-F", "txt", "-o", "-", str(pdf), "4-8,64-65,81"],
                              timeout=30, check=True, capture_output=True).stdout.decode()
    pages = text.split("\f")
    declared, regional = " ".join(pages[:5]), " ".join(pages[5:])
    names, absent = report["native_labels"], report["not_listed"]
    check(names["99999"] == "Queensland" and len(names) == 12 and len(absent) == 2, "wrong scope")
    for code, name in (names | absent).items():
        if code == "99999":
            continue
        pattern = rf"\b{int(code):05d}\s+{re.escape(name.upper())} HOSPITAL\b"
        for listing in (declared, regional):
            check(len(re.findall(pattern, listing)) == 1, "ambiguous alphabetical listing")
    positives = 0
    for quarter in ("Sep-25", "Dec-25", "Mar-26", "Jun-26"):
        check(b'"' not in files[quarter], "unexpected quoted field")
        observed = {}
        for line, raw_line in enumerate(files[quarter].splitlines()[1:], 2):
            code, label, period, category, value, _ = raw_line.decode().split(",", 5)
            check(code not in absent, "missing-unit classification changed")
            if code in names and category == "ALL":
                check(code not in observed and label == names[code] and period == quarter, "ambiguous row")
                observed[code] = {"line": line, "attendances": int(value)}
                positives += int(code != "99999" and int(value) > 0)
        check(observed.keys() == names.keys() and observed == report["all_triage_totals"][quarter],
              "incorrect source address or attendance count")
    check(not report["source_admitted"] and not report["release_authorised"]
          and report["current_operation"] is None and report["resident_rate"] is None, "overstated evidence")
    return {"public_hospital_identities": len(names) + len(absent) - 1,
            "positive_hospital_quarters": positives, "checked_total_cells": 4 * len(names)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source_root, args.report)))
