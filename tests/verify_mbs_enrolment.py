# SPDX-License-Identifier: Apache-2.0
"""Reconcile the held enrolment report to labelled rows and annual Table 3 offline."""
import argparse
import csv
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.edition_bytes import read_edition
from tools.intervention_history import checked_read

BASE = ROOT / "conductor/verification/track-09-20261219/enrolment"
MAIN = "2610163aca9ac4370cd77551c5b2ef3b55ef4e73e221762860d682a8645e0e4b"
AUX = "c4fd27acbdf444f1ab91ab1a0954acf9a811e384144c766737ee5a3599ebde25"
REPORT = "aafa61f00a7f22855e7eafc5f1ab427257b599ce3488fb428a050cb9237ef30e"


def check(value, error):
    if not value:
        raise ValueError(error)


def compare_totals(page, observations):
    check(page.count("Table 3: Medicare enrolments") == 1, "unrecognised table")
    table = page.split("Table 3: Medicare enrolments")[1]
    for position, unit in enumerate(("Active cards", "People enrolled")):
        matches = re.findall(r"^\s*" + unit + r" at 30 June\s+(.+?)\s*$", table, re.MULTILINE)
        check(len(matches) == 1, "missing or repeated annual count")
        numbers = re.fullmatch(r"(\d+\.\d) million\s+(\d+\.\d) million\s+(\d+\.\d) million", matches[0])
        check(numbers is not None, "unexpected units or precision")
        for y, token in zip(("2024-06", "2025-06", "2026-06"), numbers.groups(), strict=True):
            check(abs(observations[y][position] - Decimal(token) * 1_000_000) < 50_000,
                  "outside the published rounding interval or on its boundary")
    return 6


def pdf(raw, number):
    result = subprocess.run(["pdftotext", "-layout", "-f", str(number), "-l", str(number), "-", "-"],
                            input=raw, capture_output=True, timeout=30, check=True)
    check(not result.stderr, "PDF extraction needs review")
    return result.stdout.decode("utf-8")


def verify(root, path):
    check(root.is_dir() and not root.is_symlink() and not root.resolve().is_relative_to(ROOT)
          and not path.resolve().is_relative_to(ROOT), "require external originals and report")
    primary = json.loads(checked_read(BASE / "source-lock.json", MAIN))
    aux = json.loads(checked_read(BASE / "comparison-lock.json", AUX))
    report = json.loads(checked_read(path, REPORT))
    snapshots = {}
    years = {}
    different = 0
    for p, source in (primary["resources"] | aux["resources"]).items():
        raw = read_edition(root / f"enrolment-{p}.csv", source.get("size", source.get("bytes")), source["sha256"])
        entries = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()[2:]))
        fields = {row.pop("Number of cards with"): row for row in entries}
        check(len(fields) == len(entries) == 17, "duplicate row or different number of categories")

        def value(field, state, by_label=fields):
            return int(by_label[field][state].replace(",", ""))

        if p.endswith("-06"):
            years[p] = value("Total number of cards", "Australia"), value("Total eligible persons", "Australia")
        if p not in primary["resources"]:
            continue
        for s in set(fields["Total eligible persons"]) - {"Australia"}:
            snapshots[p, s] = value("Total eligible persons", s)
            shortcut = value("Total persons on cards", s) - value("Persons on two or more cards", s)
            different += int(snapshots[p, s] != shortcut)
    actual = {(s["period"], s["state"]): s["eligible"] for s in report["snapshots"]}
    check(snapshots == actual and len(actual) == len(report["snapshots"]) == 96, "eligible totals disagree")

    def page(key, n):
        data = aux[key]
        return pdf(read_edition(root / data["file"], data["bytes"], data["sha256"]), n)

    total_checks = compare_totals(page("annual", 79), years)
    legacy = " ".join(page("previous_method", 5).split())
    check(all(term in legacy for term in ("Notes from Services Australia", "at the time of claiming",
                                           "the date the service was processed", "enrolled in Medicare at the end")),
          "historical method could not be checked")
    return {"matching_state_months": len(actual), "rounded_national_comparisons": total_checks,
            "multiple_card_shortcut_disagreements": different, "release_specific_linkage": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.source_root, args.report)))
    except (OSError, ValueError, KeyError, csv.Error, subprocess.SubprocessError) as ex:
        parser.error(str(ex))
