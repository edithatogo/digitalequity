# SPDX-License-Identifier: Apache-2.0
"""Check the two external PHIDU outputs against original OOXML and ABS geography.

A separate offline verification command, not a network or CI fixture.
"""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

# Frozen full outputs from the 19 December 2026 qualification, including refusal decisions.
REPORTS = {
    "qld": (268737, "5a18ac895cc09cae7c28642d3627577a70e58836419358535c75c207fcf2444b"),
    "aust": (1845840, "2623c61ae3d5e57509c3e1dd9fb2f304199abac57f82f51ae29484c54e653daa"),
}

SOURCE = {
    "phidu-qld.xlsx": "01df081d4362eb82c838b6d1b2ca4c42a4396bfe5b8eeb187a04738fdd07a731",
    "phidu-aust.xlsx": "4f709689b1f1d44e65dbc81c7397d69629fbfb2cab26946a454ea3ede334f1ff",
    "lga-2021.xlsx": "a6da592da9ec042fb50c3246b3f9e20d49af1b82846a31b2e60f52808d23b37a",
}
FNQ = ("Cairns", "Cassowary Coast", "Cook", "Douglas", "Hope Vale", "Mareeba", "Napranum",
       "Northern Peninsula Area", "Tablelands", "Torres", "Torres Strait Island", "Weipa",
       "Wujal Wujal", "Yarrabah")


def check(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)


def original(root, name):
    raw = (root / name).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == SOURCE[name], "wrong publisher workbook")
    return BytesIO(raw)


def areas(root):
    book = openpyxl.load_workbook(original(root, "lga-2021.xlsx"), read_only=True, data_only=True)
    try:
        rows = book["LGA_2021_AUST"].iter_rows(max_col=4, values_only=True)
        check(next(rows) == ("MB_CODE_2021", "LGA_CODE_2021", "LGA_NAME_2021", "STATE_CODE_2021"),
              "unexpected ABS geography")
        result = {}
        count = 0
        for _, code, name, state in rows:
            count += 1
            if code == "ZZZZZ" or code.endswith(("9499", "9799")):
                continue
            # Christmas Island and Cocos Islands have 5-prefixed LGA codes
            # but belong to Other Territories (state 9). Use the actual field.
            check(result.setdefault(code, (name, state)) == (name, state), "ambiguous ABS area")
        check(count == 368286 and len(result) == 547, "incomplete ABS inventory")
        return result
    finally:
        book.close()


def worksheet(book, sheet, strings):
    # Physical row and column addresses, independent of openpyxl and the adapter.
    table = {}
    for cell in ET.fromstring(book.read(f"xl/worksheets/sheet{sheet}.xml")).iterfind(".//{*}c"):
        value = cell.findtext("{*}v")
        if cell.get("t") == "s":
            value = strings[int(value)]
        elif value and cell.get("t") not in ("str", "e"):
            value = float(value)
        table[cell.get("r")] = value
    return table


def compare(book, profile, field, sheet, columns):
    strings = ["".join(item.itertext()) for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
    table = worksheet(book, sheet, strings)
    rows = {}
    for cell, code in table.items():
        if cell[0] == "A" and cell[1:].isdigit() and isinstance(code, float) and code % 10000 != 9999:
            check(code.is_integer() and str(int(code)) not in rows, "duplicate area code")
            rows[str(int(code))] = cell[1:]
    check(rows.keys() == profile.keys(), "area coverage")
    n = 0
    for code, row in rows.items():
        data = profile[code]
        check(data["name"] == table["B" + row], "wrong name")
        items = data[field]
        if field == "ed":
            check(items["allocation_quality"] == table["C" + row], "wrong allocation quality")
            items = items["estimates"]
        for item, block in zip(items, columns.split(), strict=True):
            cols = block.split("/")
            check(item["source_cell"] == cols[0] + row, "incorrect source address")
            label = " ".join(table[cols[0] + "1"].split())
            values = [table.get(col + row) for col in cols]
            if field == "workforce":
                actual = [item["registered_count"], item["erp"], item["rate_per_100000"]]
                if values == ["#", "..", ".."]:
                    status = "source_suppressed"
                elif not values[1].is_integer():
                    status = "fractional_input_unresolved"
                else:
                    status = "published"
            else:
                label = label.removeprefix("Emergency department presentations: ").removesuffix(" presentations")
                actual = [item["estimated_count"], item["indirect_asr_per_100000"]]
                status = {("#", ".."): "source_suppressed", (None, None): "source_blank"}.get(
                    tuple(values), "published_estimate")
            expected = values if status.startswith("published") else [None] * len(values)
            check(item["group"] == label and item["status"] == status, "group or status differs")
            check(actual == expected and not any(isinstance(v, bool) for v in actual), "value differs")
            n += 1
    return n


def verify(root, scope, path, inventory):
    raw = read_edition(path, *REPORTS[scope])
    result = json.loads(raw)
    profile = result["profiles"]
    name = f"phidu-{scope}.xlsx"
    check(result["scope"] == scope and result["workbook_sha256"] == SOURCE[name], "scope or hash")
    # The qualified Queensland output must be both present and the exact
    # regional input bound by the national replay.
    if scope == "aust":
        check(result["regional_sha256"] == REPORTS["qld"][1], "national regional receipt differs")
    check(result["gates"]["workforce"]["status"] == "blocked", "unsupported workforce admission")
    check(result["release_authorised"] is False and result["facility_capacity"] is None
          and result["fte"] is None, "unsupported claim")
    check(tuple(profile[c]["name"] for c in result["fnq_codes"]) == FNQ, "FNQ membership")
    supported = {k for k, (_, state) in inventory.items() if scope == "aust" or state == "3"}
    missing = ["51710", "51860", "99399"] if scope == "aust" else []
    check(profile.keys() == supported - set(missing) and result["abs_areas_absent"] == missing,
          "ABS coverage")
    differences = [k for k in profile if profile[k]["name"] != inventory[k][0]]
    check(differences == (["40250"] if scope == "aust" else []), "ABS name discrepancy")
    with ZipFile(original(root, name)) as book:
        workforce = compare(book, profile, "workforce", 64, (
            "C/D/E G/H/I K/L/M O/P/Q S/T/U W/X/Y AA/AB/AC AE/AF/AG AI/AJ/AK AM/AN/AO "
            "AQ/AR/AS AU/AV/AW AY/AZ/BA BC/BD/BE BG/BH/BI"))
        ed = compare(book, profile, "ed", 85, "D/E I/J N/O S/T X/Y AC/AD")
    fnq = [profile[c] for c in result["fnq_codes"]]
    return {"output_sha256": hashlib.sha256(raw).hexdigest(), "abs_areas": len(supported),
            "abs_missing": missing, "abs_name_differences": differences, "verified_workforce": workforce,
            "verified_ed": ed, "fnq_ed": Counter(e["status"] for p in fnq for e in p["ed"]["estimates"]),
            "fnq_workforce": Counter(r["status"] for p in fnq for r in p["workforce"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    for arg in ("source-root", "qld", "aust"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    geography = areas(args.source_root)
    print(json.dumps({k: verify(args.source_root, k, getattr(args, k), geography)
                      for k in ("qld", "aust")}, indent=2))
