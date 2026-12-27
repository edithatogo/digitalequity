# SPDX-License-Identifier: Apache-2.0
"""Check one public data.gov.au catalogue query. Never follow a returned URL."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_archive_packet as intake
from tools.intervention_history import document

QUERY = ("https://data.gov.au/data/api/3/action/package_search?"
         "q=title%3A%22Measuring%20Broadband%20Australia%22&rows=20&start=0")
LIMIT = 2 * 1024 * 1024
AGENCY = "australian competition and consumer commission"


def notice():
    item, = [r for r in intake.medicare_references() if r.name == "data_terms"]
    if item.url != "https://data.gov.au/about":
        raise ValueError("unexpected portal notice")
    return item


def valid(obj):
    # CKAN metadata outside the two search envelopes can have custom fields.
    flags = ("exceededTransferLimit", "partial", "truncated", "count_is_estimate",
             "incomplete", "has_more", "has_next", "more")
    forbidden = {
        "error", "errors", "links", "_links", "next", "previous", "next_page", "next_token",
        "pagination", "page", "pages", "total_pages", "offset", "limit", "total", "start",
        "count", "previous_page", "prev", "prev_page", "has_previous", "has_prev", "has_next_page",
        "has_previous_page", "has_prev_page", "next_page_token", "previous_page_token",
        "page_token", "continuation_token", "cursor", "next_cursor", "previous_cursor",
    }
    return (isinstance(obj, dict) and forbidden.isdisjoint(obj)
            and all(obj.get(k, False) is False for k in flags) and obj.get("success", True) is True)


def label(value):
    return (isinstance(value, str) and bool(value.strip())
            and all(c.isprintable() or c.isspace() for c in value))


def identifier(row, seen):
    key = row.get("id")
    if not isinstance(key, str) or str(UUID(key)) != key or key in seen:
        raise ValueError("missing, duplicate or malformed identifier")
    seen.add(key)
    return key


def screen(raw):
    """Count leads in one complete, bounded CKAN response. Never return labels or links."""
    if not 0 < len(raw) <= LIMIT or b"\x00" in raw:
        raise ValueError("unexpected search response size")
    raw.decode("utf-8")
    obj = document(raw)
    json.dumps(obj, allow_nan=False, ensure_ascii=False).encode("utf-8")
    result = obj.get("result")
    if obj.get("success") is not True or not isinstance(result, dict):
        raise ValueError("unsuccessful catalogue response")
    # Refuse an unfamiliar page layout. Only result.count is authoritative.
    if (obj.keys() - {"success", "help", "result"} or result.keys() -
            {"count", "results", "sort", "facets", "search_facets", "start"}):
        raise ValueError("unsupported search envelope")
    start = result.get("start", 0)
    if type(start) is not int or start != 0:
        raise ValueError("not the first page")
    rows, count = result.get("results"), result.get("count")
    if not isinstance(rows, list) or type(count) is not int or not len(rows) == count <= 20:
        raise ValueError("incomplete catalogue search")

    seen, leads = set(), []
    for row in rows:
        if (not valid(row) or row.get("private") is not False or row.get("state") != "active"
                or row.get("type") != "dataset"):
            raise ValueError("expected a public active dataset")
        key = identifier(row, seen)
        agency, title = row.get("organization"), row.get("title")
        if (not valid(agency) or agency.get("state") != "active"
                or not label(agency.get("title")) or not label(title)):
            raise ValueError("missing catalogue title or publisher")
        licence = row.get("license_id")
        if licence is not None and (not isinstance(licence, str) or not licence.isprintable()):
            raise ValueError("unexpected licence field")
        items, n = row.get("resources"), row.get("num_resources")
        if not isinstance(items, list) or type(n) is not int or n != len(items):
            raise ValueError("incomplete resource list")
        for item in items:
            if (not valid(item) or item.get("package_id") != key or item.get("state") != "active"
                    or not label(item.get("url")) or any(c.isspace() for c in item["url"])):
                raise ValueError("inconsistent resource")
            identifier(item, seen)
        issuer = " ".join(agency["title"].casefold().split())
        words = " ".join(title.casefold().split())
        if (issuer in (AGENCY, AGENCY+" (accc)") and n
                and re.match(r"measuring broadband australia\b", words)):
            leads.append((sha256(key.encode()).hexdigest(), n, bool(licence and licence.strip())))
    digest, n, present = leads[0] if len(leads) == 1 else (None, None, None)
    return dict(results=count, candidates=len(leads), resources=n,
                licence_identifier_present=present, package_id_sha256=digest)


def command(path):
    return ["curl", "-q", "--proto", "=https", "--http1.1", "--silent", "--fail", "--max-redirs", "0",
            "--connect-timeout", "8", "--max-time", "38", "--max-filesize", str(LIMIT),
            "--output", str(path), "--write-out", "%{http_code}", "--", QUERY]


def fetch(path):
    intake.require_manual_main()
    return subprocess.run(command(path), timeout=45, capture_output=True, check=False)


def observe(row, scratch):
    with TemporaryDirectory(dir=scratch) as folder:
        path = Path(folder)/"catalogue"
        try:
            job = fetch(path)
        except subprocess.TimeoutExpired:
            return {**row, "error": "deadline"}, None
        row = dict(row, curl_exit=job.returncode)
        if not re.fullmatch(rb"[0-9]{3}", job.stdout):
            return {**row, "error": "invalid_http_summary"}, None
        row["http_status"] = job.stdout.decode()
        if job.returncode or job.stdout != b"200":
            return row, None
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            return {**row, "error": "missing_response"}, None
        with path.open("rb") as stream:
            raw = stream.read(LIMIT+1)
        if not 0 < len(raw) <= LIMIT:
            return {**row, "error": "unexpected_size"}, None
        row.update(observed_sha256=sha256(raw).hexdigest(), observed_bytes=len(raw))
        try:
            return row, screen(raw)
        except (ValueError, RecursionError):
            return {**row, "error": "incomplete_catalogue"}, None


def check(scratch, receipt, identity):
    page = notice()
    query = dict(id="accc_mba", url_sha256=sha256(QUERY.encode()).hexdigest(), requested=False)
    record = dict(identity, source="accc-mba-reference", portal_lock_sha256=intake.MBS_LOCK,
                  observations=[{"id": page.name}, query], portal_notice_exact=False, screen=None,
                  source_exact=False, terms_exact=False, resource_requests=0, hub_bytes_uploaded=0,
                  analytical_admission=False, publication_authorised=False, care_approval=False,
                  redistribution_authorised=False)

    def save(status):
        record["status"] = status
        tmp = scratch / "broadband-reference.tmp"
        tmp.write_text(json.dumps(record, sort_keys=True, indent=2)+"\n", encoding="utf-8")
        tmp.replace(receipt)

    save("portal_notice_pending")
    record["observations"][0] = intake.observe(page, scratch)
    if record["observations"][0]["exact"] is not True:
        save("portal_notice_unverified")
        return 1
    record["portal_notice_exact"] = True
    query["requested"] = True
    save("catalogue_pending")
    record["observations"][1], record["screen"] = observe(query, scratch)
    if record["screen"] is None or record["screen"]["candidates"] != 1:
        save("catalogue_lead_unverified")
        return 1
    save("catalogue_lead_only")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(check(*intake.trusted_dispatch()))
