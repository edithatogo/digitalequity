# SPDX-License-Identifier: Apache-2.0
"""Observe four public hospital workforce candidates on trusted main. No cell access."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_archive_packet as intake
from tools.verify_ed_editions import shape

LOCK = intake.WORKFORCE_SHA
RESEARCH = ROOT / "conductor/verification/track-09-source-followup-20261220/workforce-research.json"
MIB = 1024 * 1024
LIMITS = {"copyright": 4*MIB, "workforce": 4*MIB, "appendix": 16*MIB, "workbook": 32*MIB}


def references():
    raw = RESEARCH.read_bytes()
    if sha256(raw).hexdigest() != LOCK:
        raise ValueError("unexpected workforce research record")
    row, = [s for s in json.loads(raw)["sources"] if s["id"] == "AIHW_NPHED_2024_25"]
    page, appendix, copyright_url = row["documentation"]
    return {"copyright": copyright_url, "workforce": page, "appendix": appendix, "workbook": row["url"]}


def command(name, target):
    if name not in LIMITS:
        raise ValueError("unknown hospital workforce reference")
    return ["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
            "--max-redirs", "0", "--silent", "--fail", "--connect-timeout", "8", "--max-time", "38",
            "--retry", "2", "--retry-max-time", "42", "--max-filesize", str(LIMITS[name]),
            "--output", str(target), "--write-out", "%{http_code}", "--", references()[name]]


def fetch(name, target):
    intake.require_manual_main()
    return subprocess.run(command(name, target), capture_output=True, timeout=53, check=False)


def indicator(name, raw):
    """Format indicators only. Do not open a worksheet or interpret the notice."""
    if name == "workbook":
        return shape("XLSX", raw)
    if name == "appendix":
        return raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF")
    page = raw.lower()
    if any(error in page for error in (b"access denied", b"just a moment...", b"page not found",
                                       b"verify you are human", b"service unavailable")):
        return False
    return (b"<html" in page and b"aihw" in page and name.encode() in page
            and (name != "workforce" or b"hospital" in page))


def observe(name, scratch):
    entry = dict(id=name, url_sha256=sha256(references()[name].encode()).hexdigest(),
                 exact=False, format_indicator=False)
    with TemporaryDirectory(dir=scratch) as folder:
        path = Path(folder) / "response"
        try:
            response = fetch(name, path)
        except subprocess.TimeoutExpired:
            return {**entry, "error": "deadline"}
        entry["curl_exit"] = response.returncode
        if not re.fullmatch(rb"[0-9]{3}", response.stdout):
            return {**entry, "error": "invalid_http_summary"}
        entry["http_status"] = response.stdout.decode("ascii")
        if response.returncode or response.stdout != b"200":
            return entry
        if path.is_symlink() or not path.is_file():
            return {**entry, "error": "missing_response"}
        with path.open("rb") as stream:
            raw = stream.read(LIMITS[name] + 1)
        if not 0 < len(raw) <= LIMITS[name]:
            return {**entry, "error": "unexpected_size"}
        return dict(entry, observed_bytes=len(raw), observed_sha256=sha256(raw).hexdigest(),
                    format_indicator=indicator(name, raw))


def check(scratch, receipt, identity):
    rows = []
    report = dict(identity, source="aihw-hospital-resources", research_sha256=LOCK, observations=rows,
                  terms_exact=False, source_exact=False, workbook_terms_verified=False,
                  conflict_resolved=False, cell_values_extracted=False, analytical_admission=False,
                  publication_authorised=False, redistribution_authorised=False, care_approval=False,
                  hub_bytes_uploaded=0)

    def save(status):
        report["status"] = status
        temp = scratch / "hospital-references.tmp"
        temp.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        temp.replace(receipt)

    save("hospital_references_pending")
    for name in references():
        rows.append(observe(name, scratch))
        save("hospital_references_pending")
    identities = {row["observed_sha256"] for row in rows if row["format_indicator"]}
    if len(identities) != 4:
        save("hospital_references_incomplete")
        return 1
    save("four_candidate_fingerprints_only")
    return 0


def main():
    root, receipt, identity = intake.trusted_dispatch()
    return check(root, receipt, identity)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(main())
