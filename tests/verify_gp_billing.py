# SPDX-License-Identifier: Apache-2.0
"""Compare the frozen HWE 97 report with physical OOXML cells and ABS geography."""

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.verify_phidu_atlas import FNQ, areas, check
from tools.edition_bytes import read_edition

REPORT = (3497818, "bfbf4d6445d2f9190584ad9dc78bccad1e4e4b95a2860b6cda8329e92e475469")
HWE97 = (61118173, "912f18d7ec00630b2220ed99a5051d514d3353acfc49e4e1650d624fb0fd71ae")
MONTHS = ["2025-11", "2025-12", *(f"2026-{n:02}" for n in range(1, 11))]
# Physical columns in the reviewed edition, independent of the adapter's width calculation.
COLUMNS = ("KLMNOPQRSTUV", "LMNOPQRSTUVW", "NOPQRSTUVWXY")
TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def compare_table(stream, number, data):
    profiles = iter(data["profiles"])
    columns = ["S" + suffix for suffix in COLUMNS[number - 1]]
    count = Counter()
    for _, row in ET.iterparse(stream):
        if row.tag != TAG + "row":
            continue
        n = row.get("r")
        cells = {cell.get("r"): cell for cell in row}
        if n == "2":
            dates = [date(1899, 12, 30) + timedelta(days=int(cells[c + n].findtext(TAG + "v")))
                     for c in columns]
            check([d.isoformat() for d in dates] == [m + "-01" for m in MONTHS], "wrong service months")
        elif n != "1":
            fields = ("ABC", "ABCD", "ABCDEF")[number - 1]
            values = [cells[c + n].findtext(f"{TAG}is/{TAG}t") for c in fields]
            if values[-1] == "Bulk-billing rate":
                item = next(profiles)
                check(item["labels"] == values[:-1], "row identity mismatch")
                check(item["source_cells"] == f"{columns[0]}{n}:{columns[-1]}{n}", "locator mismatch")
                for c, supplied in zip(columns, item["monthly"], strict=True):
                    cell = cells[c + n]
                    if cell.get("t") == "n":
                        expected = {"status": "published", "fraction": float(cell.findtext(TAG + "v"))}
                    else:
                        check(cell.findtext(f"{TAG}is/{TAG}t") == "n.p.", "unexpected absence marker")
                        expected = {"status": "n.p.", "fraction": None}
                    check(supplied == expected, "changed rate or withheld cell")
                    count[expected["status"]] += 1
        row.clear()
    check(next(profiles, None) is None, "unexpected additional report rows")
    return count


def check_inventory(root, report):
    inventory = areas(root)
    native = {code: (name, state) for state, code, name, _, _ in
              (p["labels"] for p in report["tables"]["Table 3"]["profiles"])}
    states = dict(zip("123456789", ("NSW", "Vic", "Qld", "SA", "WA", "Tas", "NT", "ACT", "OT"), strict=True))
    check(set(native) == set(inventory) - {"99399"} and report["absent_abs_lgas"] == ["99399"],
          "wrong omitted LGA")
    different = sorted(code for code, (_, state) in native.items() if state != states[inventory[code][1]])
    check(different == report["different_abs_jurisdiction"] == ["51710", "51860"], "state allocation changed")
    selection = sorted(code for code, (name, state) in inventory.items() if state == "3" and name in FNQ)
    check(len(selection) == 14 and selection == report["fnq_lga_selection"], "FNQ selection differs")
    names = Counter()
    for code, (name, _) in native.items():
        official = inventory[code][0]
        if name == official:
            names["exact"] += 1
        elif name == official.strip():
            names["space"] += 1
        elif official in (name + " Regional", name + " Shire"):
            names["suffix"] += 1
        else:
            check(code == "40250" and official.startswith(name), "unexpected name change")
            names["truncated"] += 1
    return names


def verify(root, path):
    # Bind every field including rights, missingness, release status and analytical holds.
    report = json.loads(read_edition(path, *REPORT))
    lock = ROOT / "conductor/verification/track-09-20261219/gp-billing/source-lock.json"
    raw = lock.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == report["source_lock_sha256"], "lock differs from output")
    entries = {s["id"]: s for s in json.loads(raw)["sources"]}
    for entry in entries.values():
        read_edition(root / entry["path"], entry["bytes"], entry["sha256"])
    check(report["months"] == [{"service_month": m, "preliminary": m >= "2026-08"} for m in MONTHS],
          "preliminary period mismatch")
    check(not report["release_authorised"] and not report["decision"]["source_admitted"]
          and report["decision"]["status"] == "eligible_for_adapter_review", "scope overstated")
    checked = {}
    with ZipFile(BytesIO(read_edition(root / "bulk.xlsx", *HWE97))) as book:
        for i in (1, 2, 3):
            with book.open(f"xl/worksheets/sheet{i + 1}.xml") as stream:
                name = f"Table {i}"
                checked[name] = compare_table(stream, i, report["tables"][name])
    check(sum(sum(c.values()) for c in checked.values()) == 27156, "wrong cell count")
    entry = entries["about"]
    about = read_edition(root / entry["path"], entry["bytes"], entry["sha256"])
    anchor = re.search(rb"rate of bulk billed GP attendances was (\d+)% in June\s*<span>\s*2026", about)
    overall, = [p for p in report["tables"]["Table 1"]["profiles"] if p["labels"] == ["Total", "Total"]]
    june = overall["monthly"][MONTHS.index("2026-06")]["fraction"]
    check(anchor and round(100 * june) == int(anchor[1]), "same-release rounded headline disagrees")
    return {"matched": checked, "abs_labels": check_inventory(root, report), "rounded_headline": "same_release_match"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source_root, args.report), sort_keys=True))
