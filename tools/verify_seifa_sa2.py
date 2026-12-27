# SPDX-License-Identifier: Apache-2.0
"""Recheck the single SA2 IRSD comparison from the original Track 00 receipt."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import warnings
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_archive_packet as intake


@dataclass(frozen=True)
class Reference:
    area: str
    score: Decimal
    national: int
    state: int


REFERENCE = Reference("306011138", Decimal("1059.603666"), 8, 9)


def reviewed():
    raw = (ROOT / "conductor/verification/track-00-source-availability.json").read_bytes()
    if sha256(raw).hexdigest() != intake.FOUNDATION_SHA:
        raise ValueError("changed Track 00 receipt")
    prior = json.loads(raw)["source_updates"]["ABS_SEIFA2021"]
    book, = prior["qualified_assets"]
    ref = REFERENCE
    if (prior["assets"] != [book] or prior["status"] != "bounded_public_asset_qualified"
            or book["source_id"] != "ABS_SEIFA2021_SA2" or book["receipt_status"] != "verified_asset"
            or book["reference_period"] != "2021" or book["native_geography"] != "SA2:ASGS2021"
            or book["reuse_status"] != "permitted" or book["redistribution_status"] != "conditional"
            or book["bounded_parameters"] != {"dataset": "seifa", "area_type": "SA2",
                "area_codes": [ref.area], "geography_version": "ASGS2021", "reference": "2021"}
            or f"IRSD score {ref.score}, national decile {ref.national} and state decile {ref.state} "
               "reproduced from Table 2." not in prior["verification_scope"]):
        raise ValueError("unreviewed area, support or edition")
    return (
        intake.Asset("terms", "terms", book["licence_url"], book["terms_bytes"], book["terms_sha256"]),
        intake.Asset(book["source_id"], "original", book["asset_url"], book["asset_bytes"], book["asset_sha256"]),
    )


def command(row, path):
    if row not in reviewed():
        raise ValueError("unreviewed ABS request")
    return ["curl", "-q", "--proto", "=https", "--http1.1", "--fail", "--silent",
            "--connect-timeout", "8", "--max-time", "38", "--retry", "2", "--retry-max-time", "42",
            "--max-filesize", str(row.size), "--output", str(path), "--write-out", "%{http_code}", "--", row.url]


def fetch(row, path):
    intake.require_manual_main()
    return subprocess.run(command(row, path), capture_output=True, check=False, timeout=53)


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def check_container(node):
    if (node.text or "").strip() or any((child.tail or "").strip() for child in node):
        raise ValueError("mixed content")


def stored_rows(book, sheet):
    """Reject hidden duplicates and out-of-place cells before using parsed values."""
    from openpyxl.utils import column_index_from_string

    root = ET.fromstring(book._archive.read(sheet._worksheet_path))
    data, = root.findall(NS + "sheetData")
    if root.tag != NS + "worksheet" or len(list(root.iter(NS + "sheetData"))) != 1:
        raise ValueError("unexpected worksheet")
    check_container(data)
    previous_row = count = 0
    for row in data:
        index = int(row.get("r", "0"))
        if (row.tag != NS + "row" or not previous_row < index <= 1048576
                or row.get("r") != str(index)):
            raise ValueError("ambiguous row")
        check_container(row)
        previous_row = index
        previous_column = 0
        cells = {}
        for cell in row:
            address = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", cell.get("r", ""))
            if cell.tag != NS + "c" or not address or address[2] != str(index):
                raise ValueError("invalid cell address")
            column = column_index_from_string(address[1])
            if not previous_column < column <= 16384:
                raise ValueError("ambiguous column")
            previous_column = column
            cells[column] = cell
            count += 1
        yield index, cells
    if sum(1 for _ in root.iter(NS + "row")) != len(data) or sum(1 for _ in root.iter(NS + "c")) != count:
        raise ValueError("unexpected row or cell")


def literal(cell):
    kind = cell.get("t", "n")
    check_container(cell)
    if len(cell) == 0 and kind in ("n", "inlineStr"):
        return None
    value, = cell
    if kind == "inlineStr" and value.tag == NS + "is":
        return kind, value
    if kind not in ("n", "s", "str") or value.tag != NS + "v" or len(value):
        raise ValueError("expected a literal")
    return kind, value


NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[Ee][+-]?[0-9]+)?")


def number(cell, parsed):
    kind, value = literal(cell)
    if kind != "n" or type(parsed) not in (int, float) or not NUMBER.fullmatch(value.text or ""):
        raise ValueError("expected a numeric literal")
    return Decimal(value.text)


def stored_text(node):
    """Accept one literal or ordered rich-text runs, never a mix of the two."""
    check_container(node)
    if len(node) == 1 and node[0].tag == NS + "t" and not len(node[0]):
        return node[0].text or ""
    parts = []
    for run in node:
        check_container(run)
        tags = [child.tag for child in run]
        if run.tag != NS + "r" or tags not in ([NS + "t"], [NS + "rPr", NS + "t"]):
            raise ValueError("ambiguous text")
        if len(run) == 2:
            props = run[0]
            check_container(props)
            allowed = {"rFont", "charset", "family", "b", "i", "strike", "outline", "shadow",
                       "condense", "extend", "color", "sz", "u", "vertAlign", "scheme"}
            tags = {NS + k for k in allowed}
            if any(child.tag not in tags or len(child)
                   or (child.text or "").strip() for child in props):
                raise ValueError("unexpected text properties")
        text = run[-1]
        if len(text):
            raise ValueError("nested identifier")
        parts.append(text.text or "")
    return "".join(parts)


def matches_area(cell, parsed, area, shared):
    entry = literal(cell) if cell is not None else None
    if entry is None:
        if parsed is not None:
            raise ValueError("unexpected identifier")
        return False
    kind, value = entry
    if kind == "n":
        code = number(cell, parsed)
        if code != parsed:
            raise ValueError("lossy identifier")
        return code == int(area)
    if kind == "s":
        if not re.fullmatch("0|[1-9][0-9]*", value.text or ""):
            raise ValueError("invalid string index")
        text = stored_text(shared[int(value.text)])
    elif kind == "inlineStr":
        text = stored_text(value)
    else:
        text = value.text or ""
    if parsed != text:
        raise ValueError("ambiguous string")
    if text == area:
        return True
    if NUMBER.fullmatch(text.strip()) and Decimal(text.strip()) == int(area):
        raise ValueError("ambiguous area code")
    return False


def matches(book, name, expected, shared):
    sheet = book[name]
    sheet.reset_dimensions()
    rows = iter(sheet.iter_rows(values_only=True, max_col=12 if name == "Table 2" else 1))
    position = found = 0
    for index, cells in stored_rows(book, sheet):
        while position < index:
            parsed = next(rows)
            position += 1
        if not matches_area(cells.get(1), parsed[0], expected.area, shared):
            continue
        if name == "Table 6" or found:
            return False
        score, national, state = (number(cells[k], parsed[k - 1]) for k in (4, 7, 12))
        half = Decimal("0.0000005")
        if (not expected.score - half < score < expected.score + half
                or (national, state) != (expected.national, expected.state)):
            return False
        found += 1
    return found == (1 if name == "Table 2" else 0)


def compare(data, expected):
    """Return only agreement. Even recoverable reader warnings can reveal values."""
    from openpyxl import load_workbook

    try:
        with warnings.catch_warnings(), redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            warnings.simplefilter("error")
            book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
            try:
                paths = book._archive.namelist()
                names = ("Table 2", "Table 6")
                if (len(set(paths)) != len(paths) or any(book.sheetnames.count(n) != 1 for n in names)
                        or book[names[0]]._worksheet_path == book[names[1]]._worksheet_path):
                    return False
                shared = []
                if "xl/sharedStrings.xml" in paths:
                    shared = ET.fromstring(book._archive.read("xl/sharedStrings.xml"))
                    check_container(shared)
                    if shared.tag != NS + "sst" or any(row.tag != NS + "si" for row in shared):
                        return False
                result = all(matches(book, name, expected, shared) for name in names)
            finally:
                book.close()
            return result and not err.tell() and not out.tell()
    except Exception:
        return False


def observe(row, work):
    result = {"id": row.name, "kind": row.kind, "expected_bytes": row.size,
              "expected_sha256": row.digest, "exact": False}
    path = work / row.kind
    try:
        response = fetch(row, path)
    except subprocess.TimeoutExpired:
        return {**result, "error": "deadline"}, None
    if not re.fullmatch(rb"[0-9]{3}", response.stdout):
        return {**result, "error": "response_summary"}, None
    result.update(http_status=response.stdout.decode("ascii"), curl_exit=response.returncode)
    if response.returncode or response.stdout != b"200":
        return result, None
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        return {**result, "error": "invalid_file"}, None
    with path.open("rb") as stream:
        raw = stream.read(row.size + 1)
    if len(raw) > row.size:
        return {**result, "error": "oversize"}, None
    digest = sha256(raw).hexdigest()
    result.update(observed_bytes=len(raw), observed_sha256=digest, exact=(len(raw), digest) == (row.size, row.digest))
    return result, raw if result["exact"] else None


def check(scratch, receipt, identity):
    terms, workbook = reviewed()
    result = {**identity, "source": "abs-seifa-sa2", "foundation_sha256": intake.FOUNDATION_SHA,
              "observations": [], "terms_exact": False, "source_exact": False,
              "attempted": False, "matched": False, "additional_indices_admitted": False,
              "analytical_admission": False, "publication_authorised": False, "hub_bytes_uploaded": 0,
              "individual_inference": False, "redistribution_authorised": False, "care_approval": False}

    def save(status):
        result["status"] = status
        temp = scratch / "seifa-check.tmp"
        temp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        temp.replace(receipt)

    save("comparison_pending")
    with TemporaryDirectory(dir=scratch) as folder:
        for row, key in ((terms, "terms_exact"), (workbook, "source_exact")):
            observed, data = observe(row, Path(folder))
            result["observations"].append(observed)
            result[key] = observed["exact"]
            if data is None:
                save("sa2_input_changed_or_unavailable")
                return 1
        result["attempted"] = True
        save("reader_pending")
        result["matched"] = compare(data, REFERENCE)
    save("single_sa2_irsd_reproduced" if result["matched"] else "single_sa2_irsd_unconfirmed")
    return 0 if result["matched"] else 1


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    raise SystemExit(main())
