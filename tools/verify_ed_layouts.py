# SPDX-License-Identifier: Apache-2.0
"""Recheck four fixed Queensland ED layouts in the trusted acquisition job."""
from __future__ import annotations

import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
import sys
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

    from openpyxl import load_workbook

    if not files.shape("XLSX", raw):
        return {**report, "error": "container"}
    with ZipFile(BytesIO(raw)) as archive:
        items = archive.infolist()
        if len(items) > 128 or sum(x.file_size for x in items) > 16 * 1024 * 1024:
            return {**report, "error": "workbook_limit"}
    try:
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        try:
            if len(book.sheetnames) != 1 or len(book.worksheets) != 1:
                return {**report, "error": "multiple_or_missing_sheets"}
            sheet = book.worksheets[0]
            if sheet.sheet_state != "visible":
                return {**report, "error": "hidden_sheet"}
            sheet.reset_dimensions()
            return columns(report, sheet.iter_rows(values_only=True), period)
        finally:
            book.close()
    except Exception:
        return {**report, "error": "workbook_structure"}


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
    if (rows != expected or set(bodies) != set(MONTHS)
            or any((len(bodies[row["id"]]), files.digest(bodies[row["id"]])) !=
                   (row["observed_bytes"], row["observed_sha256"]) for row in expected[3:])):
        save("different_or_missing_response")
        return 1
    # Reproduce the earlier combined format failures before a different check.
    report["all_seven_reproduced"] = True
    save("layout_pending")
    for period in MONTHS:
        report["layouts"][period] = describe(period, bodies.pop(period))
        save("layout_pending")
    if not all(item["structure_match"] for item in report["layouts"].values()):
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
