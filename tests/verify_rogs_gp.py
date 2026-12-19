# SPDX-License-Identifier: Apache-2.0
"""Recheck external GP audit decisions from raw XML with integer arithmetic."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

# Frozen full outputs from the 19 December 2026 qualification, including refusal decisions.
REPORT = (17290, "aa72ca346b7ead4f9d7647cabfda2e2b841740b84768fed85e235e112467c449")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sheets(path, sha, numbers):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == sha, "unexpected release")
    with ZipFile(BytesIO(raw)) as book:
        strings = ["".join(item.itertext()) for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        for n in numbers:
            sheet = {}
            for cell in ET.fromstring(book.read(f"xl/worksheets/sheet{n}.xml")).iterfind(".//{*}c"):
                val = cell.findtext("{*}v")
                if val:
                    sheet[cell.get("r")] = strings[int(val)] if cell.get("t") == "s" else Decimal(val)
            yield sheet


def compatible(fte, rate, erp, tenth=None):
    # Strict pairwise overlap of display intervals in twentieths of FTE.
    # For one-dimensional intervals, this also implies joint overlap.
    check(all(isinstance(x, Decimal) for x in (fte, rate, erp)), "unexpected missing value")
    # Use the workbook's one-decimal display, not truncation of XML
    # serialisations such as 76.099999999999994 in Table 10A.19 N43.
    counts = [(int(fte * 20), 10)]
    if tenth is not None:
        counts.append((2 * round(tenth * 10), 1))
        check(abs(counts[0][0] - counts[1][0]) < 11, "FTE sources disagree")
    for value, half in counts:
        check(abs(2 * round(rate * 10) * int(erp) - value * 100000) < half * 100000 + int(erp),
              "incompatible rate")


def verify(root, path):
    report = json.loads(read_edition(path, *REPORT))
    state, ra, precise = sheets(root / "rogs.xlsx",
        "99c6ff08e0a48026b780370aa4d02a8edb36b1b11049dd6ce92087005481a36c", [9, 20, 63])
    pops, ra_pops = sheets(root / "rogs-erp.xlsx",
        "d3c61479c646d7510a6dcfe2aa36ad17e3bf0771967fd3d5a8acc4be85fe4b36", [2, 4])
    check(report["estimates_exported"] is False and report["release_authorised"] is False
          and report["decision"]["status"] == "blocked", "unsupported GP release")
    years = report["years"]
    check(set(years) == {"2020", "2021", "2022", "2023", "2024"}, "years")
    counts = Counter()
    for i, (gp, erp, rate, pop, fine) in enumerate([
            (5, 5, 12, 67, 11), (19, 23, 26, 136, 56), (33, 41, 40, 203, 101),
            (47, 59, 54, 270, 146), (61, 77, 68, 337, 191)]):
        year = years[str(2024-i)]
        check(set(year["fte_rate_checks"]) == {state[c+"2"].split()[0] for c in "MNOPQRSTU"},
              "unexpected GP jurisdiction")
        delta = sum(state[c+str(i+5)] for c in "MNOPQRST") - state["U"+str(i+5)]
        check(delta == (-1 if i == 0 else 0), "headcount residual changed")
        check(year["headcount"] == ("hold_unreconciled" if delta else "reconciled"), "headcount decision")
        for c in "MNOPQRSTU":
            place = state[c+"2"].split()[0]
            expected = {"total": "compatible"}
            compatible(state[c+str(17+i)], state[c+str(29+i)], pops[c+str(pop)], precise[c+str(fine)])
            for a, b in [(0, 0), (1, 1), (2, 2), (3, 4), (4, 5)]:
                group = ra["C"+str(gp+a)]
                check(ra["D"+str(rate+a)] == group == ra_pops["C"+str(erp+b)], "wrong region")
                values = (ra[c+str(gp+a)], ra[c+str(rate+a)], ra_pops[c+str(erp+b)])
                if values == ("..", "..", ".."):
                    expected[group] = "not_applicable"
                else:
                    compatible(*values)
                    expected[group] = "compatible"
            check(year["fte_rate_checks"][place] == expected, "workload decision")
            counts.update(expected.values())
    return {"years": len(years), "independent_display_checks": counts, "headcount_held": [2024]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.source_root, args.report), indent=2))
