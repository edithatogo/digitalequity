# SPDX-License-Identifier: Apache-2.0
"""Independent, bounded OOXML oracle for the captured PHIDU mortality sheets.

This external verification helper imports only the Python standard library. It
does not import repository code or openpyxl, and it does not qualify the source
or authorise publication. Numeric XML text and disclosure markers are preserved.
"""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO
import json
from pathlib import Path
import platform
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile


S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EXPECTED_SHA256 = {
    "qld": "01df081d4362eb82c838b6d1b2ca4c42a4396bfe5b8eeb187a04738fdd07a731",
    "aust": "4f709689b1f1d44e65dbc81c7397d69629fbfb2cab26946a454ea3ede334f1ff",
}
SHEET = "Avoidable_mortality_by_sex"
GROUPS = (("male", 3, "males"), ("female", 12, "females"), ("persons", 21, "persons"))
FIELDS = (
    "number", "annual_indirect_asr", "asr_lower_95_ci", "asr_upper_95_ci",
    "standardised_death_ratio", "ratio_lower_95_ci", "ratio_upper_95_ci",
    "significance",
)
HEADERS = (
    "Number", "Average annual ASR per 100,000",
    "Average annual ASR per 100,000\n- lower 95% C.I.",
    "Average annual ASR per 100,000\n- upper 95% C.I.",
    "SDR", "SDR\n- lower 95% C.I.", "SDR\n- upper 95% C.I.", "Sig.",
)


def column(number: int) -> str:
    result = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(65 + remainder) + result
    return result


def extract(workbook: Path, scope: str = "qld") -> dict:
    content = workbook.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if digest != EXPECTED_SHA256[scope]:
        raise ValueError("Workbook bytes differ from the reviewed capture")
    with ZipFile(BytesIO(content)) as archive:
        strings = [
            "".join(t.text or "" for t in item.iter(S + "t"))
            for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))
        ]
        relationships = {
            item.attrib["Id"]: item.attrib["Target"]
            for item in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        }
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        sheet = next(item for item in book.find(S + "sheets") if item.attrib["name"] == SHEET)
        target = relationships[sheet.attrib[R + "id"]]
        part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
        root = ET.fromstring(archive.read(part))

    cells = {}
    for cell in root.iter(S + "c"):
        if cell.find(S + "f") is not None:
            raise ValueError("Unexpected formula: independent oracle requires published cell values")
        xml_type = cell.attrib.get("t", "n")
        value_node = cell.find(S + "v")
        value = None if value_node is None else value_node.text
        if xml_type == "s" and value is not None:
            value = strings[int(value)]
        elif xml_type == "inlineStr":
            value = "".join(t.text or "" for t in cell.iter(S + "t"))
        kind = "blank" if value is None else "numeric" if xml_type == "n" else "text"
        if kind == "numeric":
            try:
                if not Decimal(value).is_finite():
                    raise ValueError("Non-finite numeric cell")
            except InvalidOperation as error:
                raise ValueError("Malformed numeric cell") from error
        cells[cell.attrib["r"]] = {"cell": cell.attrib["r"], "kind": kind, "value": value}

    def cell_at(ref):
        return cells.get(ref, {"cell": ref, "kind": "absent", "value": None})

    def text_at(ref):
        return cell_at(ref)["value"]

    if text_at("A5") != "Code" or text_at("B5") != "Name of Local Government Area of residence":
        raise ValueError("Unexpected geography headers")
    for _, start, title in GROUPS:
        first = column(start)
        if text_at(first + "1") != f"Deaths from all avoidable causes, {title} 0 to 74 years":
            raise ValueError("Unexpected outcome title")
        if text_at(first + "4") != "2019 to 2023":
            raise ValueError("Unexpected published period")
        if tuple(text_at(column(start + offset) + "5") for offset in range(8)) != HEADERS:
            raise ValueError("Unexpected mortality measure columns")

    records = []
    code_inventory = []
    for row in root.find(S + "sheetData"):
        row_number = int(row.attrib["r"])
        raw_code = text_at("A" + str(row_number))
        if not isinstance(raw_code, str) or not re.fullmatch(r"[0-9]{5}", raw_code):
            continue
        if scope == "qld" and not raw_code.startswith("3"):
            raise ValueError("Unexpected non-Queensland coded area")
        name = text_at("B" + str(row_number))
        if not isinstance(name, str) or not name:
            raise ValueError("Missing coded area name")
        code_inventory.append({"code": raw_code, "name": name, "row": row_number})
        for sex, start, _ in GROUPS:
            records.append({
                "code": raw_code,
                "name": name,
                "row": row_number,
                "sex": sex,
                "unknown_geography": bool(re.fullmatch(r"[1-8]9999", raw_code)),
                "source_title": text_at(column(start) + "1"),
                "period": text_at(column(start) + "4"),
                "measures": {
                    field: cell_at(column(start + offset) + str(row_number))
                    for offset, field in enumerate(FIELDS)
                },
            })

    if len({entry["code"] for entry in code_inventory}) != len(code_inventory):
        raise ValueError("Duplicate coded area")
    summary = Counter()
    for record in records:
        prefix = "unknown" if record["unknown_geography"] else "named"
        summary[prefix + "_observations"] += 1
        number = record["measures"]["number"]
        if number["value"] == "#":
            summary[prefix + "_suppressed_number_cells"] += 1
        elif number["kind"] == "numeric":
            value = Decimal(number["value"])
            summary[prefix + "_numeric_number_cells"] += 1
            if value != value.to_integral_value():
                summary[prefix + "_fractional_number_cells"] += 1
            if value in (0, 5):
                summary[prefix + "_number_exactly_" + str(int(value))] += 1
            if 1 <= value <= 4:
                summary[prefix + "_number_between_one_and_four"] += 1
        else:
            summary[prefix + "_other_number_cells"] += 1
    return {
        "purpose": "Independent source-cell oracle only; not source qualification or publication",
        "implementation": "Python standard-library ZIP/XML; no repository modules or openpyxl",
        "python_version": platform.python_version(),
        "scope": scope,
        "input": {"name": workbook.name, "sha256": digest, "size_bytes": len(content)},
        "sheet": SHEET,
        "xml_part": part,
        "dimension": root.find(S + "dimension").attrib["ref"],
        "code_inventory": code_inventory,
        "summary": dict(sorted(summary.items())),
        "records": records,
    }



OUTPUT_SHA256 = {
    "qld": "bb1bbeebeea0d06779f89d1629dd0b2ca534575522228897f268f911d7fdcaf5",
    "aust": "85d2a2ed5bf3d22abd6c42eefef3a1200ffb8824f7ca22c96d89323e3a15c9a5",
}
SOURCE_LOCK_SHA256 = "9e8f0b12021817655b4c381f72ab8e9268398cefbd1ca41b73e2d1c8cc4d7f66"
FNQ = set("32080 32260 32500 32810 33830 34880 35670 35780 36820 36950 36960 37300 37570 37600".split())
SEX = {"male": "males", "female": "females", "persons": "persons"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bound_output(raw, scope):
    if digest(raw) != OUTPUT_SHA256[scope]:
        raise ValueError("Output bytes differ from the independently reviewed result")


def read_sources(source_root, lock_path, scope):
    lock_bytes = lock_path.read_bytes()
    if digest(lock_bytes) != SOURCE_LOCK_SHA256:
        raise ValueError("Source lock differs from the reviewed supplement")
    lock = json.loads(lock_bytes)
    selected = [entry for entry in lock["sources"] if entry["id"] in {"terms", "notes", "review", scope}]
    if {entry["id"] for entry in selected} != {"terms", "notes", "review", scope}:
        raise ValueError("Incomplete source identity set")
    checks = []
    review = None
    workbook = None
    for entry in selected:
        path = source_root / entry["path"]
        with path.open("rb") as stream:
            raw = stream.read(entry["bytes"] + 1)
        if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
            raise ValueError("Source bytes differ: " + entry["id"])
        checks.append({
            "id": entry["id"], "bytes": len(raw), "sha256": digest(raw),
            "native_support": entry["native_support"],
            "redistribution": entry["rights"]["redistribution"],
        })
        if entry["id"] == "review":
            review = json.loads(raw)
        if entry["id"] == scope:
            workbook = path
            workbook_entry = entry
    for field in ("source_admitted", "native_qualification", "annual_panel", "causal_identification", "release_authorised"):
        if review[field] is not False:
            raise ValueError("Unsupported scientific or release claim")
    return workbook, checks, review, workbook_entry


def source_number(cell):
    if cell["kind"] != "numeric":
        raise AssertionError("Expected numeric XML cell")
    raw = cell["value"]
    # Standard numeric decoding, independent of openpyxl. No tolerance or rounding.
    return float(raw) if any(c in raw for c in ".Ee") else int(raw)


def same_value(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return actual is expected
    if type(expected) in (int, float):
        return type(actual) in (int, float) and actual == expected
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            same_value(a, b) for a, b in zip(actual, expected, strict=True))
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            same_value(actual[key], value) for key, value in expected.items())
    return type(actual) is type(expected) and actual == expected


def validate_result(oracle, actual, metadata):
    checks = 0

    def check(condition, label):
        nonlocal checks
        checks += 1
        if not condition:
            raise AssertionError(label)

    check(set(actual) == set(metadata) | {"profiles"}, "Complete metadata and claim inventory")
    for key, value in metadata.items():
        check(same_value(actual[key], value), "Metadata or claim differs: " + key)
    expected_inventory = {r["code"]: r["name"] for r in oracle["records"] if not r["unknown_geography"]}
    check(set(actual["profiles"]) == set(expected_inventory), "Complete named native-area inventory")
    check(FNQ <= set(expected_inventory), "FNQ source membership")
    for code, name in expected_inventory.items():
        profile = actual["profiles"][code]
        check(set(profile) == {"name", "mortality"}, "Native profile field inventory")
        check(profile["name"] == name, "Native area name")
        check(len(profile["mortality"]) == 3, "Three separate sexes")
        check([r["sex"] for r in profile["mortality"]] == ["males", "females", "persons"], "Sex order")

    status_counts = Counter()
    fnq_status_counts = Counter()
    fractional_areas = set()
    suppressed_significance = Counter()
    compared_groups = 0
    for record in oracle["records"]:
        if record["unknown_geography"]:
            continue
        code = record["code"]
        sex = SEX[record["sex"]]
        group = next(r for r in actual["profiles"][code]["mortality"] if r["sex"] == sex)
        cells = record["measures"]
        check(group["source_cell"] == cells["number"]["cell"], "Source cell address")
        if cells["number"]["value"] == "#":
            expected = {
                "number": None, "average_annual_indirect_asr_per_100000": None,
                "asr_95_ci": None, "sdr": None, "sdr_95_ci": None,
                "significance": None, "status": "source_suppressed",
                "number_is_whole": False,
                "source_disclosure": {"number": "#", "linked_measures": "..", "significance": cells["significance"]["value"]},
            }
            linked = ("annual_indirect_asr", "asr_lower_95_ci", "asr_upper_95_ci", "standardised_death_ratio", "ratio_lower_95_ci", "ratio_upper_95_ci")
            check(all(cells[k]["value"] == ".." for k in linked), "Six linked source measures withheld")
            check(cells["significance"]["value"] in ("..", ""), "Source significance disclosure")
            suppressed_significance[repr(cells["significance"]["value"])] += 1
        else:
            exact = Decimal(cells["number"]["value"])
            whole = exact == exact.to_integral_value()
            expected = {
                "number": source_number(cells["number"]),
                "average_annual_indirect_asr_per_100000": source_number(cells["annual_indirect_asr"]),
                "asr_95_ci": [source_number(cells["asr_lower_95_ci"]), source_number(cells["asr_upper_95_ci"])],
                "sdr": source_number(cells["standardised_death_ratio"]),
                "sdr_95_ci": [source_number(cells["ratio_lower_95_ci"]), source_number(cells["ratio_upper_95_ci"])],
                "significance": cells["significance"]["value"],
                "status": "published_whole_number" if whole else "fractional_number_unresolved",
                "number_is_whole": whole, "source_disclosure": None,
            }
            if not whole:
                fractional_areas.add(code)
        check(set(group) == set(expected) | {"sex", "source_cell"}, "Mortality field inventory")
        for key, value in expected.items():
            check(same_value(group[key], value), "Source measure or disclosure differs: " + key)
        status_counts[expected["status"]] += 1
        if code in FNQ:
            fnq_status_counts[expected["status"]] += 1
        compared_groups += 1

    return {
        "assertions": checks, "native_areas": len(expected_inventory), "fnq_areas": len(FNQ),
        "compared_groups": compared_groups, "source_measure_cells": compared_groups * 8,
        "statuses": dict(sorted(status_counts.items())),
        "fnq_statuses": dict(sorted(fnq_status_counts.items())),
        "fractional_native_areas": len(fractional_areas),
        "suppressed_significance_markers": dict(sorted(suppressed_significance.items())),
    }


def negative_checks(oracle, actual, metadata, raw, scope):
    # Mutations exist only in memory. No changed or source rows are published.
    cases = []
    altered = deepcopy(actual)
    altered["review"]["release_authorised"] = True
    cases.append(("changed_release_claim", altered))
    altered = deepcopy(actual)
    suppressed = next(m for p in altered["profiles"].values() for m in p["mortality"] if m["status"] == "source_suppressed")
    suppressed["sdr"] = 0
    cases.append(("disclosed_suppressed_measure", altered))
    altered = deepcopy(actual)
    fractional = next(m for p in altered["profiles"].values() for m in p["mortality"] if m["status"] == "fractional_number_unresolved")
    fractional["number"] = int(fractional["number"])
    cases.append(("rounded_fractional_number", altered))
    altered = deepcopy(actual)
    altered["profiles"].pop(next(iter(altered["profiles"])))
    cases.append(("missing_native_area", altered))
    for name, altered in cases:
        try:
            validate_result(oracle, altered, metadata)
        except AssertionError:
            pass
        else:
            raise AssertionError("Negative semantic check accepted: " + name)
        try:
            bound_output(json.dumps(altered, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(), scope)
        except ValueError:
            pass
        else:
            raise AssertionError("Negative byte binding accepted: " + name)
    try:
        bound_output(raw + b"\n", scope)
    except ValueError:
        pass
    else:
        raise AssertionError("Byte binding accepted changed whitespace")
    return {"semantic_refusals": len(cases), "changed_byte_refusals": len(cases) + 1,
            "cases": [name for name, _ in cases] + ["changed_output_whitespace"], "all_passed": True}


def verify(source_root, lock_path, output, scope):
    workbook, sources, review, entry = read_sources(source_root, lock_path, scope)
    oracle = extract(workbook, scope)
    raw = output.read_bytes()
    bound_output(raw, scope)
    actual = json.loads(raw)
    metadata = {
        "schema": "digitalequity.phidu-mortality.v1", "scope": scope,
        "source_lock_sha256": SOURCE_LOCK_SHA256,
        "workbook_sha256": oracle["input"]["sha256"], "sources": sources, "review": review,
        "attribution": entry["attribution"], "rights": entry["rights"],
        "sheet": SHEET, "period": "2019 to 2023",
        "geography": "ASGS 2021 LGA of usual residence, as published by PHIDU",
        "fnq_codes": sorted(FNQ), "abs_areas_absent": ["51710", "51860", "99399"] if scope == "aust" else [],
        "annual_observations": None, "regional_aggregate": None, "causal_effect": None,
        "source_admitted": False, "native_qualification": False, "release_authorised": False,
    }
    if scope == "aust":
        metadata["regional_sha256"] = OUTPUT_SHA256["qld"]
    result = validate_result(oracle, actual, metadata)
    refused = negative_checks(oracle, actual, metadata, raw, scope)
    return {
        "result": "pass", "scope": scope,
        "verification": "Independent ZIP/XML against every native named-area/sex field and all output metadata; complete frozen output bytes bound",
        "production_modules_imported": False, "openpyxl_imported": False,
        "python_version": platform.python_version(), "source_lock_sha256": SOURCE_LOCK_SHA256,
        "verified_source_count": len(sources), "workbook": oracle["input"],
        "output_sha256": digest(raw), "output_bytes": len(raw),
        "verifier_sha256": digest(Path(__file__).read_bytes()),
        **result, "negative_checks": refused,
        "source_admitted": False, "native_qualification": False,
        "annual_panel": False, "causal_identification": False, "release_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--scope", choices=("qld", "aust"), required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.source_root, args.source_lock, args.output, args.scope)
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
