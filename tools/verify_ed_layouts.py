# SPDX-License-Identifier: Apache-2.0
"""Recheck four fixed Queensland ED layouts in the trusted acquisition job."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import csv
from datetime import date, datetime, time
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
import warnings
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import ed_activity as ed, verify_archive_packet as intake, verify_ed_editions as files

DECISION = ROOT / "conductor/verification/track22-ed-files-20261226/decision.json"
LOCK = "de51e1c3bb15fb5405db1eef88926ea8a98a5bb4514afcd859bed64b21171728"
RUNS = [52020517832, 52021502162]
MONTHS = {"2022Q4": "Dec-22", "2023Q3": "Sep-23", "2023Q4": "Dec-23", "2024Q1": "Mar-24"}


def prior():
    raw = DECISION.read_bytes()
    if files.digest(raw) != LOCK:
        raise ValueError("unreviewed sources")
    packet = json.loads(raw)
    r = packet["common_result"]
    rows = r["observations"]
    if ([a["run"] for a in packet["attempts"]] != RUNS
            or any(a["conclusion"] != "failure" for a in packet["attempts"])
            or r["status"] != "file_identity_or_format_incomplete"
            or r["decision_sha256"] != files.DECISION_SHA256
            or r["reference_lock_sha256"] != intake.ED_LOCK or ed.LOCK != intake.ED_LOCK
            or [row["id"] for row in rows] != ["cc4", "dictionary", "catalogue", *MONTHS]
            or len({row["observed_sha256"] for row in rows}) != 7
            or [row["shape_checked"] for row in rows[3:]] != [True, False, False, False]):
        raise ValueError("unverified observations")
    return rows


def columns(report, rows, period):
    header = next(rows, ())
    width = len(header)
    if not 1 <= width <= 128:
        return {**report, "error": "missing_or_oversized_header"}
    named = all(isinstance(x, str) and x.strip() for x in header)
    distinct = named and len(set(header)) == width
    plain = (width >= 15 and all(isinstance(s, str) and s.strip()
                                 and not any(c in s for c in ",\r\n\0") for s in header[:15])
             and len(set(header[:15])) == 15)
    prefix = plain and files.digest(",".join(header[:15]).encode()) == ed.HEADER
    matched = prefix and width == 15
    padding = prefix and width > 15 and all(v in ("", None) for v in header[15:])
    report.update(fields=width, named=named, distinct=distinct, header_exact=matched,
                  empty_header_fields=sum(v in ("", None) for v in header))
    present = False
    same_width, same_period = True, True
    for i, row in enumerate(rows):
        if i >= 8192:
            return {**report, "error": "row_limit"}
        if len(row) > 128:
            return {**report, "error": "column_limit"}
        present = True
        same_width &= len(row) == width
        padding &= all(v in ("", None) for v in row[15:])
        same_period &= len(row) >= 3 and row[2] == MONTHS[period]
    report.update(data_present=present, consistent_width=present and same_width,
                  right_padding_only=present and same_width and padding,
                  period_column_matches=present and same_period,
                  structure_match=matched and present and same_width and same_period)
    return report


SHEET = "xl/worksheets/sheet1.xml"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def plain_text(node):
    if (len(node) != 1 or node[0].tag != NS + "t" or len(node[0])
            or (node.text or "").strip() or (node[0].tail or "").strip()):
        raise ValueError("ambiguous string")
    return node[0].text or ""


def shared_literals(archive):
    """Compare this table with the one the pinned reader actually resolved."""
    types = ET.fromstring(archive.read("[Content_Types].xml"))
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"
    parts = [child.get("PartName") for child in types if child.get("ContentType") == kind]
    path = "xl/sharedStrings.xml"
    if not parts and path not in archive.namelist():
        return []
    if parts != ["/" + path]:
        raise ValueError("unexpected string table")
    table = ET.fromstring(archive.read(path))
    if table.tag != NS + "sst" or any(item.tag != NS + "si" for item in table):
        raise ValueError("unexpected string table")
    return [plain_text(item) for item in table]


def literal_sheet(raw, shared):
    """Check the stored coordinates and values before a reader can collapse them."""
    from openpyxl.utils import get_column_letter

    root = ET.fromstring(raw)
    data, = root.findall(NS + "sheetData")
    if (root.tag != NS + "worksheet" or root.find(".//" + NS + "mergeCells") is not None
            or root.find(".//" + NS + "f") is not None or len(data) > 8193):
        raise ValueError("worksheet layout")
    positions = {get_column_letter(i): i for i in range(1, 129)}
    cells = 0
    literals = []
    for i, row in enumerate(data, 1):
        if row.tag != NS + "row" or row.get("r") != str(i):
            raise ValueError("row order")
        previous = 0
        literals.append((None, ""))
        for cell in row:
            cells += 1
            address = re.fullmatch(r"([A-Z]{1,2})([1-9][0-9]{0,3})", cell.get("r", ""))
            if (cell.tag != NS + "c" or not address or address[2] != str(i)
                    or positions.get(address[1], 0) <= previous):
                raise ValueError("cell order")
            previous = positions[address[1]]
            kind = cell.get("t", "n")
            if kind not in {"n", "s", "str", "inlineStr", "b", "d"} or len(cell) > 1:
                raise ValueError("literal cells only")
            if (cell.text or "").strip() or any((child.tail or "").strip() for child in cell):
                raise ValueError("mixed literal content")
            if len(cell) == 0:
                if kind not in {"n", "inlineStr"}:
                    raise ValueError("missing literal")
                continue
            value = cell[0]
            if previous == 3:
                literals[-1] = (kind, value.text or "")
            if kind == "inlineStr":
                if value.tag != NS + "is":
                    raise ValueError("inline text")
                plain_text(value)
            elif (value.tag != NS + "v" or len(value)
                  or (kind == "s" and (not re.fullmatch(r"0|[1-9][0-9]*", value.text or "")
                                       or int(value.text) >= len(shared)))
                  or (kind == "b" and value.text not in {"0", "1"})):
                raise ValueError("literal value")
    if (sum(1 for _ in root.iter(NS + "row")) != len(data)
            or sum(1 for _ in root.iter(NS + "c")) != cells):
        raise ValueError("out of place data")
    return literals


def stored_epoch(archive):
    """Use the calendar of the one ordinary workbook, without a parser default on malformed flags."""
    types = ET.fromstring(archive.read("[Content_Types].xml"))
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
    parts = [child.get("PartName") for child in types if child.get("ContentType") == kind]
    if parts != ["/xl/workbook.xml"]:
        raise ValueError("unverified workbook calendar")
    root = ET.fromstring(archive.read("xl/workbook.xml"))
    props = root.findall(NS + "workbookPr")
    if root.tag != NS + "workbook" or len(props) > 1:
        raise ValueError("ambiguous workbook calendar")
    flag = props[0].get("date1904", "0") if props else "0"
    if flag not in ("0", "1", "false", "true"):
        raise ValueError("unknown calendar")
    return date(1904, 1, 1) if flag in ("1", "true") else date(1899, 12, 30)


def exact_dates(rows, literals, epoch):
    """Prevent prefix parsing or millisecond rounding from creating a month match."""
    for row, (kind, raw) in zip(rows, literals, strict=True):
        value = row[2] if len(row) >= 3 else None
        if kind == "d":
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T00:00:00(?:\.0+)?)?", raw):
                raise ValueError("noncanonical date")
            stored = date.fromisoformat(raw) if "T" not in raw else datetime.fromisoformat(raw)
            if stored != value:
                raise ValueError("date changed during readback")
        elif isinstance(value, date):
            day = value.date() if isinstance(value, datetime) else value
            if (kind != "n" or not re.fullmatch(r"(?:0|[1-9][0-9]{0,6})(?:\.0+)?", raw)
                    or int(raw.split(".", 1)[0]) != (day - epoch).days):
                raise ValueError("not an exact calendar day")
        yield row


def workbook_layout(report, raw, period, *, dates_only=False):
    from openpyxl import load_workbook

    if not files.shape("XLSX", raw):
        return {**report, "error": "container"}
    with ZipFile(BytesIO(raw)) as archive:
        items = archive.infolist()
        if len(items) > 128 or sum(x.file_size for x in items) > 16 * 1024 * 1024:
            return {**report, "error": "workbook_limit"}
        shared = shared_literals(archive)
        literals = literal_sheet(archive.read(SHEET), shared)
        if dates_only:
            epoch = stored_epoch(archive)
    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        if len(book.sheetnames) != 1 or len(book.worksheets) != 1:
            return {**report, "error": "multiple_or_missing_sheets"}
        sheet = book.worksheets[0]
        if sheet.sheet_state != "visible" or sheet._worksheet_path != SHEET:
            return {**report, "error": "hidden_or_unchecked_sheet"}
        if sheet._shared_strings != shared:
            raise ValueError("changed shared text")
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True)
        if dates_only:
            if book.epoch.date() != epoch:
                raise ValueError("changed calendar")
            return workbook_dates(exact_dates(rows, literals, epoch))
        return columns(report.copy(), rows, period)
    finally:
        book.close()


def describe(period, raw):
    """Record only structural facts. A period string in column three is a diagnostic."""
    if period not in MONTHS:
        raise ValueError("unknown quarter")
    report = dict(structure_match=False, header_exact=False, period_column_matches=False)
    if not 0 < len(raw) <= files.LIMIT:
        return {**report, "error": "size"}
    if period != "2022Q4":
        first, sep, rest = raw.partition(b"\n")
        report.update(line_ending=("CRLF" if first.endswith(b"\r") else "LF") if sep else "none",
                      nul=b"\0" in raw, further_content=bool(rest.strip()),
                      utf8_bom=raw.startswith(b"\xef\xbb\xbf"))
        header = first.removesuffix(b"\r")
        if not sep or len(header) > 8192 or b"\r" in header or report["nul"]:
            return {**report, "error": "line_format"}
        try:
            decoded = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            return {**report, "error": "encoding"}
        try:
            # Require one complete physical line for the header.
            _, = csv.reader([header.decode("utf-8-sig")], strict=True)
            return columns(report, csv.reader(StringIO(decoded, newline=""), strict=True), period)
        except (csv.Error, ValueError):
            return {**report, "error": "csv_structure"}

    return read_workbook(report, raw, period)


def read_workbook(report, raw, period, *, dates_only=False):
    try:
        # Even a recoverable diagnostic may identify a cell or include its value.
        with (warnings.catch_warnings(), redirect_stderr(StringIO()) as err,
              redirect_stdout(StringIO()) as out):
            warnings.simplefilter("error")
            result = workbook_layout(report, raw, period, dates_only=dates_only)
            if err.tell() or out.tell():
                raise ValueError("unexpected reader output")
            return result
    except Exception:
        return {**report, "error": "workbook_structure"}


LAYOUT_DECISION = ROOT / "conductor/verification/track22-ed-layouts-20261227/decision.json"
LAYOUT_SHA = "94c2eb3adc13b75d2a5d1c10e84ae598da6947493ac0b8a828074c979cd24db2"


def compare_headers(headers):
    """Compare sequences only. No field is selected or removed from a table."""
    if (len(headers) != 3 or any(
            len(names) != 16 or not all(isinstance(x, str) and x.strip()
                                        and not any(c in x for c in ",\0\r\n") for x in names)
            or len(set(names)) != 16 for names in headers)):
        raise ValueError("unexpected earlier header")
    same = headers[0] == headers[1] == headers[2]
    candidates = []
    if same:
        for gap in range(16):
            subsequence = ",".join(name for pos, name in enumerate(headers[0]) if pos != gap)
            if files.digest(subsequence.encode()) == ed.HEADER:
                candidates.append(gap)
    unique = len(candidates) == 1
    return dict(same_order=same, one_insertion=unique, first_five_preserved=unique and candidates[0] >= 5)


def workbook_dates(rows):
    """Check the reader's decoded month only. Do not parse strings or date serials."""
    def in_month(row):
        if len(row) < 3:
            raise ValueError("missing column")
        cell = row[2]
        if isinstance(cell, datetime) and (cell.tzinfo is not None or cell.time() != time()):
            return False
        return isinstance(cell, date) and (cell.year, cell.month) == (2022, 12)

    first = in_month(next(rows, ()))
    later = [in_month(row) for row in rows]
    if not later:
        raise ValueError("missing rows")
    return dict(first_row_in_expected_month=first, later_rows_in_expected_month=all(later))


def compare_editions(bodies):
    names = []
    for period in ("2023Q3", "2023Q4", "2024Q1"):
        header = bodies[period].split(b"\r\n", 1)[0].decode("utf-8")
        fields, = csv.reader([header], strict=True)
        names.append(fields)
    dates = read_workbook({}, bodies["2022Q4"], "2022Q4", dates_only=True)
    if "error" in dates:
        raise ValueError("workbook date check failed")
    return dict(csv_headers=compare_headers(names), workbook_dates=dates)


def buffers_match(records, bodies):
    return (set(bodies) == set(MONTHS)
            and all((len(bodies[row["id"]]), files.digest(bodies[row["id"]])) ==
                    (row["observed_bytes"], row["observed_sha256"]) for row in records[3:]))


def follow_up(report, bodies):
    raw = LAYOUT_DECISION.read_bytes()
    if files.digest(raw) != LAYOUT_SHA:
        raise ValueError("changed decision")
    previous = json.loads(raw)
    observed = {k: v for k, v in report.items()
                if k not in {"schema_version", "run_id", "run_attempt", "event", "git_revision"}}
    if ([a["run"] for a in previous["attempts"]] != [52035686395, 52035767860]
            or any(a["conclusion"] != "failure" for a in previous["attempts"])
            or json.dumps(observed, sort_keys=True) != json.dumps(previous["common_result"], sort_keys=True)):
        raise ValueError("layout result changed")
    if not buffers_match(observed["observations"], bodies):
        raise ValueError("comparison input changed")
    return compare_editions(bodies)


def check(scratch, receipt, identity):
    expected = prior()
    rows, bodies = [], {}
    report = dict(**identity, source="qld-ed-layouts", compared_runs=RUNS, observations=rows,
                  decision_sha256=LOCK, earlier_status="file_identity_or_format_incomplete",
                  source_exact=False, terms_exact=False, support_exact=False, catalogue_exact=False,
                  all_seven_reproduced=False, reference_period_verified=False, layouts={},
                  care_approval=False, analytical_admission=False, calibration_authorised=False,
                  publication_authorised=False, redistribution_authorised=False, hub_bytes_uploaded=0)

    def save(status):
        report["status"] = status
        tmp = scratch / "ed-layouts.tmp"
        tmp.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        tmp.replace(receipt)

    save("references_pending")
    terms, dictionary, catalogue = intake.ed_references()
    for asset in (terms, dictionary):
        rows.append(intake.observe(asset, scratch))
        report[asset.kind + "_exact"] = rows[-1]["exact"]
        save("references_pending")
    record, links = files.catalogue(catalogue, scratch)
    report["catalogue_exact"] = record["exact"]
    rows.append(record)
    if rows != expected[:3] or not links or list(links) != list(MONTHS):
        save("reference_unavailable_or_changed")
        return 1
    save("files_pending")
    for period, link in links.items():
        rows.append(files.observe(period, link, scratch, buffers=bodies))
        save("files_pending")
    if rows != expected or not buffers_match(expected, bodies):
        save("different_or_missing_response")
        return 1
    # Reproduce the earlier combined format failures before a different check.
    report["all_seven_reproduced"] = True
    save("layout_pending")
    for period in MONTHS:
        report["layouts"][period] = describe(period, bodies[period])
        save("layout_pending")
    if not all(item["structure_match"] for item in report["layouts"].values()):
        save("layout_or_period_unverified")
        try:
            comparison = follow_up(report, bodies)
        except (csv.Error, ValueError):
            comparison = {"error": "comparison_unverified"}
        report.update(layout_decision_sha256=LAYOUT_SHA, comparison=comparison)
        save("layout_or_period_unverified")
        return 1
    save("structure_and_literal_period_only")
    return 0


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip() != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Layout check failed. Inspect the last completed stage.") from None
