# SPDX-License-Identifier: Apache-2.0
"""Observe four public Queensland ED file identities. Never extract attendance data."""
from __future__ import annotations

import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_archive_packet as intake
from tools.intervention_history import document

DECISION = ROOT / "conductor/verification/track22-ed-labels-20261226/decision.json"
DECISION_SHA256 = "764f87b0e8883d4d6976a902565291e6d2791131c3a26a7570b86565c8e0e4ea"
RUNS = [52014703123, 52014791805]
LIMIT = 4 * 1024 * 1024


def digest(raw):
    return sha256(raw).hexdigest()


def prior():
    raw = DECISION.read_bytes()
    if digest(raw) != DECISION_SHA256:
        raise ValueError("unreviewed edition decision")
    decision = json.loads(raw)
    if [a["run"] for a in decision["attempts"]] != RUNS:
        raise ValueError("unexpected label evidence")
    result = decision["common_result"]
    if (result["status"] != "quarter_references_incomplete"
            or result["source"] != "qld-ed-quarters"
            or any(result["quarter_resources"].values())):
        raise ValueError("not the reviewed failed catalogue check")
    return result["quarter_label_check"]


def reviewed():
    periods = prior()["periods"]
    refs = {k: v["unique"] for k, v in periods.items() if v["count"] == 1 and v["unique"]}
    if (list(refs) != ["2022Q4", "2023Q3", "2023Q4", "2024Q1"]
            or [r["format"] for r in refs.values()] != ["XLSX", "CSV", "CSV", "CSV"]
            or len({r["id"] for r in refs.values()}) != 4
            or len({r["url_sha256"] for r in refs.values()}) != 4):
        raise ValueError("incomplete set of reviewed links")
    return refs


def identify(raw):
    links, labels = intake.ed_listing(raw)
    if any(links.values()) or labels != prior():
        raise ValueError("the catalogue does not reproduce the original decision")
    urls = {row["id"]: row["url"] for row in document(raw)["result"]["resources"]}
    return {period: checked_link(period, urls.get(row["id"])) for period, row in reviewed().items()}


def checked_link(period, url):
    entry = reviewed().get(period)
    if not entry or not isinstance(url, str) or digest(url.encode()) != entry["url_sha256"]:
        raise ValueError("unreviewed download identity")
    return url


def shape(fmt, raw):
    """Shallow container checks. Do not read worksheet cells or parse data rows."""
    if fmt == "CSV":
        header, sep, rest = raw.partition(b"\n")
        header = header.removesuffix(b"\r")
        if not sep or not rest.strip() or len(header) > 8192 or b"\r" in header or b"\x00" in raw:
            return False
        try:
            fields, = csv.reader([header.decode("utf-8-sig")], strict=True)
        except (csv.Error, ValueError):
            return False
        return len(fields) == 15 and all(f.strip() for f in fields) and len(set(fields)) == 15
    if fmt != "XLSX" or not raw.startswith(b"PK\x03\x04"):
        return False
    try:
        with ZipFile(BytesIO(raw)) as book:
            names = book.namelist()
            return (len(names) == len(set(names)) and "[Content_Types].xml" in names
                    and "xl/workbook.xml" in names and "xl/worksheets/sheet1.xml" in names)
    except (BadZipFile, ValueError, NotImplementedError):
        return False


def command(period, url, output):
    checked_link(period, url)
    return [
         "curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
         "--location", "--max-redirs", "1", "--silent", "--fail", "--connect-timeout", "8",
         "--max-time", "38", "--retry", "2", "--retry-max-time", "42", "--max-filesize", str(LIMIT),
         "--output", str(output), "--write-out", "%{http_code}:%{num_redirects}", "--", url,
    ]


def download(period, url, output):
    intake.require_manual_main()
    return subprocess.run(command(period, url, output), capture_output=True, timeout=53, check=False)


def observe(period, url, scratch, *, buffers=None):
    ref = reviewed()[period]
    result = dict(id=period, kind="candidate", resource_id=ref["id"], format=ref["format"],
                  url_sha256=ref["url_sha256"], exact=False, shape_checked=False)
    with TemporaryDirectory(dir=scratch) as directory:
        path = Path(directory) / "response"
        try:
            response = download(period, url, path)
        except subprocess.TimeoutExpired:
            return {**result, "error": "deadline"}
        status = re.fullmatch(rb"([0-9]{3}):([01])", response.stdout)
        if not status:
            return {**result, "curl_exit": response.returncode, "error": "invalid_transport_summary"}
        result.update(http_status=status[1].decode(), redirects=int(status[2]), curl_exit=response.returncode)
        if response.returncode or status[1] != b"200":
            return result
        if not path.is_file():
            return {**result, "error": "missing_response"}
        with path.open("rb") as source:
            raw = source.read(LIMIT + 1)
        if not 0 < len(raw) <= LIMIT:
            return {**result, "error": "unexpected_size"}
        result.update(observed_bytes=len(raw), observed_sha256=digest(raw),
                      shape_checked=shape(ref["format"], raw))
        if buffers is not None:
            buffers[period] = raw
        return result


def catalogue(row, scratch):
    result = dict(id=row.name, kind=row.kind, expected_bytes=row.size,
                  expected_sha256=row.digest, exact=False)
    with TemporaryDirectory(dir=scratch) as directory:
        path = Path(directory) / "catalogue"
        try:
            response = intake.fetch(row, path)
        except subprocess.TimeoutExpired:
            return {**result, "error": "deadline"}, None
        result["curl_exit"] = response.returncode
        if not re.fullmatch(rb"[0-9]{3}", response.stdout):
            return {**result, "error": "invalid_transport_summary"}, None
        result["http_status"] = response.stdout.decode()
        if response.returncode or response.stdout != b"200":
            return result, None
        if not path.is_file():
            return {**result, "error": "missing_response"}, None
        raw = path.read_bytes()
        result.update(observed_bytes=len(raw), observed_sha256=digest(raw))
        if (len(raw), digest(raw)) != (row.size, row.digest):
            return result, None
        result["exact"] = True
        try:
            return result, identify(raw)
        except (ValueError, RecursionError):
            return {**result, "error": "unverified_catalogue"}, None


def check(scratch, receipt, identity):
    reviewed()
    rows = []
    report = {**identity, "source": "qld-ed-editions", "compared_runs": RUNS,
              "decision_sha256": DECISION_SHA256, "reference_lock_sha256": intake.ED_LOCK,
              "source_exact": False, "terms_exact": False, "support_exact": False,
              "catalogue_exact": False, "reference_period_verified": False,
              "analytical_admission": False, "care_approval": False,
              "redistribution_authorised": False, "publication_authorised": False,
              "hub_bytes_uploaded": 0, "observations": rows}

    def save(status):
        report["status"] = status
        tmp = scratch / "ed-editions.tmp"
        tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(receipt)

    save("references_pending")
    terms, fields, listing = intake.ed_references()
    for row in (terms, fields):
        rows.append(intake.observe(row, scratch))
        report[row.kind + "_exact"] = rows[-1]["exact"]
        save("references_pending")
    record, links = catalogue(listing, scratch)
    rows.append(record)
    report["catalogue_exact"] = record["exact"]
    if links is None or not all(row["exact"] for row in rows):
        save("reference_unavailable_or_changed")
        return 1
    save("files_pending")
    for period, url in links.items():
        rows.append(observe(period, url, scratch))
        save("files_pending")
    files = rows[3:]
    identities = {r["observed_sha256"] for r in files if r["shape_checked"]}
    if (len(files) != 4 or not all(r["shape_checked"] for r in files)
            or len(identities) != 4 or identities.intersection(r["observed_sha256"] for r in rows[:3])):
        save("file_identity_or_format_incomplete")
        return 1
    save("four_file_identities_observed_only")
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
        raise SystemExit("Edition check failed. Inspect the last completed stage.") from None
