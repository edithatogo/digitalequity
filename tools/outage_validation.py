# SPDX-License-Identifier: Apache-2.0
"""Offline consumer of Track 08 provider qualification and Track 12 evidence.

Produces conditional single-service person-time bounds on a reviewed, disjoint
support partition. Does not estimate empirical accessibility loss, population
outage prevalence, causal effects, engineering topology or reliability.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from html.parser import HTMLParser
import io
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys

if __package__:
    from .edition_bytes import read_edition
    from .source_readiness import verify_sources
else:
    from edition_bytes import read_edition
    from source_readiness import verify_sources

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
MAX_ROWS = 10_000
MAX_WINDOWS = 32
TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)\Z")
CAPTURE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)\Z")
MISSING = {"unknown", "suppressed", "not_applicable", "not_licensed"}
SERVICE_FIELD = "Types of services affected"
PROVIDER_FIELD = "Carrier or carriage service provider responsible for resolving outage"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    require(isinstance(value, str) and 0 < len(value) <= 2000 and value.strip() == value,
            "expected bounded nonempty text")
    return value


def rows(value, label, maximum=MAX_ROWS):
    require(isinstance(value, list) and len(value) <= maximum
            and all(isinstance(r, dict) for r in value), "invalid or oversized " + label)
    return value


def decode(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    def nonfinite(_):
        raise ValueError("nonfinite JSON value")

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)
    require(isinstance(result, dict), "expected JSON object")
    return result


def timestamp(value, utc=False):
    require(isinstance(value, str) and TIME.fullmatch(value) and not value.endswith("-00:00"),
            "explicit second-resolution offset required")
    value = dt.datetime.fromisoformat(value)
    require(value.utcoffset() is not None and abs(value.utcoffset()) <= dt.timedelta(hours=14)
            and (not utc or value.utcoffset() == dt.timedelta()),
            "UTC required for provider record")
    return value.astimezone(UTC)



def capture_timestamp(value):
    """Producer retrieval receipts may have microseconds; outage clocks may not."""
    require(isinstance(value, str) and CAPTURE_TIME.fullmatch(value),
            "provider retrieval time must be explicit UTC")
    return dt.datetime.fromisoformat(value).astimezone(UTC)


def interval(row, start="start", end="end", utc=False):
    a, b = timestamp(row[start], utc), timestamp(row[end], utc)
    require(a < b, "half-open interval must be positive")
    return a, b


def within(inner, outer):
    return outer[0] <= inner[0] < inner[1] <= outer[1]


def seconds(a, b):
    delta = b - a
    return delta.days * 86400 + delta.seconds


def evidence(ref, sources, forbidden):
    """Verify a reference, not the semantic truth or independence of its claim."""
    if ref is None:
        return False
    require(isinstance(ref, dict), "invalid evidence reference")
    identity = text(ref.get("source_id"))
    require(identity in sources and sources[identity]["sha256"] == ref.get("sha256"),
            "evidence does not bind to verified source")
    require(ref["sha256"] not in forbidden, "separate evidence required")
    text(ref.get("locator"))
    return True


# Narrow adapter for the reviewed NBN register edition family. A successful
# reconciliation is a source-quality diagnostic, never analytical admission.
NBN_COLUMNS = (
    "Outage title", "Reference", "Outage type", "Start date of outage", "Start time of outage",
    "End date of outage", "End time of outage", "Duration of outage", "Affected suburb(s)/towns",
    "Affected State(s)/Territories", "Affected postcode(s)", "Types of services affected",
    "Number of each type of service affected", "Number of premises affected",
    "Carrier or carriage service provider responsible for resolving outage", "Cause (high-level)",
    "Cause (related to a natural event or weather)", "Additional information",
    "Date entry first published", "Date entry last rectified (if relevant)",
)
NBN_URLS = {
    "csv": "https://www.nbnco.com.au/content/dam/nbnco/acma-content/nbn_outage_register.csv",
    "landing_page": "https://www.nbnco.com.au/utility/major-significant-local-outages-register",
    "terms_asset": "https://www.nbnco.com.au/utility/terms-and-conditions-of-use",
    "reporting_rules": "https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html",
}
NBN_FORMAT = "nbn_outage_local_review_v1"
NBN_REFERENCE = re.compile(r"ACM[0-9]{12}\Z")
NBN_MAX_BYTES = 8 * 1024 * 1024


def nbn_capture(root, role, capture):
    require(isinstance(capture, dict), "invalid NBN capture receipt")
    require(capture.get("url") == capture.get("final_url") == NBN_URLS[role]
            and type(capture.get("status")) is int and capture["status"] == 200,
            "unexpected NBN source identity or unsuccessful capture")
    name = text(capture.get("path"))
    require(Path(name).name == name and name not in {".", ".."}, "invalid NBN source path")
    size = capture.get("bytes")
    digest = capture.get("sha256")
    require(type(size) is int and 0 < size <= NBN_MAX_BYTES and isinstance(digest, str)
            and re.fullmatch(r"[0-9a-f]{64}", digest), "invalid bounded NBN source digest or size")
    retrieved = capture_timestamp(capture.get("retrieved_at_utc"))
    headers = capture.get("headers")
    require(isinstance(headers, dict) and all(isinstance(k, str) and isinstance(v, str)
            for k, v in headers.items()), "invalid NBN capture headers")
    lowered = {k.lower(): v for k, v in headers.items()}
    require(len(lowered) == len(headers), "duplicate NBN capture headers")
    mime = lowered.get("content-type", "").lower().replace(" ", "")
    if role == "csv":
        require(mime == "text/csv;charset=iso-8859-1", "unreviewed NBN CSV encoding")
    elif role == "landing_page":
        require(mime == "text/html;charset=utf-8", "unreviewed NBN HTML encoding")
    else:
        require(mime.split(";", 1)[0] == "text/html", "NBN context must be retained HTML")
    if lowered.get("content-encoding", "").strip().lower() in {"", "identity"} and "content-length" in lowered:
        require(lowered["content-length"] == str(size), "NBN HTTP length differs")
    raw = read_edition(root / name, size, digest)
    return raw, retrieved


def normalized_nbn_rows(raw_rows):
    indexed = {}
    for row in raw_rows:
        require(len(row) == len(NBN_COLUMNS), "NBN row width differs")
        row = tuple(" ".join(value.split()) for value in row)
        reference = row[1]
        require(NBN_REFERENCE.fullmatch(reference) and reference not in indexed,
                "invalid or duplicate NBN reference")
        require(row[14] == "NBN", "unexpected NBN provider")
        indexed[reference] = row
        require(len(indexed) <= MAX_ROWS, "NBN row count exceeds bound")
    require(bool(indexed), "empty NBN register is not evidence of availability")
    return indexed


class NbnTable(HTMLParser):
    """Read the identified displayed table only, including its column order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = False
        self.active = False
        self.section = None
        self.row = None
        self.cell = None
        self.header = None
        self.body_seen = False
        self.body = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if not self.active:
            if tag == "table" and "new-acma-table__table" in attributes.get("class", "").split():
                require(not self.found, "duplicate NBN register table")
                self.found = self.active = True
            return
        if self.section is None:
            if tag == "thead":
                require(self.header is None and not self.body_seen, "invalid NBN header order")
                self.section = tag
            elif tag == "tbody":
                require(self.header == NBN_COLUMNS and not self.body_seen
                        and attributes.get("id") == "new-acma-table-body", "invalid NBN columns or table body")
                self.section = tag
                self.body_seen = True
            else:
                require(tag == "caption", "unexpected NBN table structure")
            return
        if tag == "tr":
            require(self.row is None and self.cell is None, "nested NBN row")
            self.row = []
        elif tag == ("th" if self.section == "thead" else "td"):
            require(self.row is not None and self.cell is None, "invalid NBN table cell")
            self.cell = []
        else:
            raise ValueError("unexpected NBN table markup")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        elif self.active and self.section is not None:
            require(not data.strip(), "unexpected text outside NBN table cell")

    def handle_endtag(self, tag):
        if not self.active:
            return
        if tag == "table":
            require(self.section is None and self.row is None and self.cell is None
                    and self.body_seen, "incomplete NBN table")
            self.active = False
        elif self.section is None:
            require(tag == "caption", "invalid NBN table closing tag")
        elif tag == self.section:
            require(self.row is None and self.cell is None, "incomplete NBN table row")
            self.section = None
        elif tag == "tr":
            require(self.row is not None and self.cell is None, "incomplete NBN row")
            require(len(self.row) == len(NBN_COLUMNS), "NBN row width differs")
            if self.section == "thead":
                require(self.header is None, "duplicate NBN column header")
                self.header = tuple(self.row)
                require(self.header == NBN_COLUMNS, "NBN columns differ from reviewed schema")
            else:
                self.body.append(self.row)
                require(len(self.body) <= MAX_ROWS, "NBN row count exceeds bound")
            self.row = None
        else:
            require(tag == ("th" if self.section == "thead" else "td")
                    and self.cell is not None and self.row is not None, "invalid NBN cell closing tag")
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None


def nbn_date(value):
    require(re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", value), "invalid NBN calendar date")
    day, month, year = map(int, value.split("/"))
    return dt.date(year, month, day)


def nbn_time(day, clock):
    match = re.fullmatch(r"([0-9]{2}:[0-9]{2}(?::[0-9]{2})?) (AEST|AEDT)", clock)
    require(match is not None, "unreviewed or missing NBN timezone")
    value = nbn_date(day)
    local_clock = match[1] + (":00" if len(match[1]) == 5 else "")
    offset = "+10:00" if match[2] == "AEST" else "+11:00"
    return timestamp(value.isoformat() + "T" + local_clock + offset)


def nbn_issues(row, capture_time):
    issues = {"missing_native_context:" + NBN_COLUMNS[i] for i in (0, 2, 8, 9, 10, 11) if not row[i]}
    elapsed = None
    try:
        start, end = nbn_time(row[3], row[4]), nbn_time(row[5], row[6])
        elapsed = seconds(start, end)
        if elapsed <= 0:
            issues.add("nonpositive_elapsed_duration")
        if end > capture_time:
            issues.add("event_after_capture")
    except (ValueError, OverflowError):
        issues.add("invalid_or_unzoned_outage_timestamp")
    duration = re.fullmatch(r"([0-9]{1,6})\.([0-9]{2})", row[7])
    if not duration or int(duration[2]) >= 60:
        issues.add("ambiguous_duration_representation")
    elif elapsed is not None and (int(duration[1]) * 60 + int(duration[2])) * 60 != elapsed:
        issues.add("duration_disagreement")
    published = None
    try:
        published = nbn_date(row[18])
        latest_date = (capture_time + dt.timedelta(hours=14)).date()
        if published > latest_date:
            issues.add("publication_after_capture")
    except (ValueError, OverflowError):
        issues.add("invalid_first_publication_date")
    if published is not None:
        try:
            if published < nbn_date(row[3]):
                issues.add("publication_precedes_outage")
        except ValueError:
            pass  # Already refused as an invalid event timestamp above.
    if row[19]:
        try:
            rectified = nbn_date(row[19])
            if published is not None and rectified < published:
                issues.add("rectification_precedes_publication")
            if rectified > (capture_time + dt.timedelta(hours=14)).date():
                issues.add("rectification_after_capture")
        except (ValueError, OverflowError):
            issues.add("invalid_rectification_date")
    return sorted(issues)


def nbn_count_status(value):
    # Diagnostic source status only; never add services or premises as people.
    value = value.casefold()
    if value in {"", "unknown", "not available", "n/a"}:
        return "unknown"
    return {"0": "reported_zero", "not applicable": "not_applicable",
            "suppressed": "suppressed"}.get(value, "source_text")


def review_nbn_capture(manifest_path, expected_sha256, source_root):
    """Check original NBN CSV/HTML editions; never promote them into study inputs."""
    manifest_raw = read_edition(manifest_path, manifest_path.stat().st_size, expected_sha256)
    manifest = decode(manifest_raw)
    require(manifest.get("format") == "nbn_outage_capture_v1", "unsupported NBN capture manifest")
    rights = manifest.get("rights")
    require(isinstance(rights, dict) and rights.get("research_copy") in {"retained_for_source_review", "permitted"}
            and all(rights.get(k) in {"permitted", "unreviewed", "prohibited"} for k in ("analytical_use", "redistribution")),
            "retained source review permission required")
    captures = {role: manifest[role] for role in NBN_URLS}
    root = source_root.resolve(strict=True)
    assets = {role: nbn_capture(root, role, descriptor) for role, descriptor in captures.items()}
    require(len({capture["path"] for capture in captures.values()}) == len(captures), "duplicate NBN source path")
    # The source explicitly declares ISO-8859-1. Do not silently repair bytes or
    # guess an encoding. The separately captured HTML is declared UTF-8.
    reader = csv.reader(io.StringIO(assets["csv"][0].decode("iso-8859-1"), newline=""), strict=True)
    require(tuple(next(reader, ())) == NBN_COLUMNS, "NBN columns differ from reviewed CSV schema")
    csv_rows = normalized_nbn_rows(reader)
    parser = NbnTable()
    parser.feed(assets["landing_page"][0].decode("utf-8"))
    parser.close()
    require(parser.found and not parser.active and parser.header == NBN_COLUMNS, "missing or incomplete NBN displayed table")
    html_rows = normalized_nbn_rows(parser.body)
    require(csv_rows.keys() == html_rows.keys(), "NBN CSV/HTML membership differs")
    require(csv_rows == html_rows, "NBN CSV/HTML normalized row content differs")
    capture_time = min(assets[k][1] for k in ("csv", "landing_page"))
    events = []
    for reference, row in sorted(csv_rows.items()):
        events.append({"provider": "NBN", "provider_reference": reference,
                       "source_record_qualified": False, "issues": nbn_issues(row, capture_time),
                       "service_count_status": nbn_count_status(row[12]),
                       "premises_count_status": nbn_count_status(row[13]),
                       "unique_people_affected": None, "tower_assignment": None, "household_footprint": None})
    diagnostics = {"csv_rows": len(csv_rows), "html_rows": len(html_rows), "membership_equal": True,
                   "normalized_rows_equal": True, "rows_requiring_review": sum(bool(r["issues"]) for r in events),
                   "issue_counts": dict(sorted(Counter(i for r in events for i in r["issues"]).items()))}
    return {"format": NBN_FORMAT, "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
            "source_assets": {role: {"path": capture["path"], "url": capture["url"],
                               "sha256": capture["sha256"], "byte_count": capture["bytes"],
                               "retrieved_at_utc": capture["retrieved_at_utc"]} for role, capture in captures.items()},
            "rights": rights, "parsed_events": len(events), "events": events, "diagnostics": diagnostics,
            "qualified_records": 0, "analytical_admission": False, "complete_register_established": False,
            "compatible_asset_links_established": False, "observation_denominator_established": False,
            "publication_authorised": False}


def originals(receipt, sources):
    """Bind the existing producer receipt to retained exact original resources."""
    if receipt["format"] == "optus_outage_local_preview_v1":
        assets = [{"sha256": receipt["source_sha256"], "byte_count": receipt["source_bytes"],
                   "url": receipt["source_url"]}]
    elif receipt["format"] == NBN_FORMAT:
        source_assets = receipt.get("source_assets")
        require(isinstance(source_assets, dict) and set(source_assets) == set(NBN_URLS),
                "missing NBN original resource identities")
        require(all(source_assets[k].get("url") == v for k, v in NBN_URLS.items()),
                "unexpected NBN source identity")
        assets = list(source_assets.values())
    else:
        captures = rows(receipt.get("captures"), "provider captures", 2)
        require(len(captures) == 2 and captures[0]["path"] != captures[1]["path"],
                "provider capture identities must be distinct")
        require(capture_timestamp(captures[0]["retrieved_at"]) < capture_timestamp(captures[1]["retrieved_at"]),
                "provider capture chronology invalid")
        require(type(receipt.get("capture_bytes_stable")) is bool and
                receipt["capture_bytes_stable"] == (captures[0]["sha256"] == captures[1]["sha256"]),
                "provider stability declaration differs from originals")
        assets = captures + [receipt[k] for k in ("landing_page", "terms_asset", "reporting_rules")]
    available = {(s["sha256"], s["bytes"], s["url"]) for s in sources.values()}
    require(all(type(a["byte_count"]) is int and
                (a["sha256"], a["byte_count"], a["url"]) in available for a in assets),
            "provider original not in verified source lock")
    return {a["sha256"] for a in assets}


def qualify_records(receipt, scope, reviewed):
    """Keep the producer boundary: preview and held records never become events."""
    fmt = receipt.get("format")
    provider = {"vodafone_outage_qualification_v1": "Vodafone",
                "optus_outage_local_preview_v1": "Optus", NBN_FORMAT: "NBN"}.get(fmt)
    require(provider is not None and scope["provider"] == provider, "unsupported provider receipt/scope")
    require(receipt.get("analytical_admission") is False, "unexpected producer admission contract")
    records = rows(receipt.get("events"), "provider events")
    require(type(receipt.get("parsed_events")) is int and receipt["parsed_events"] == len(records),
            "provider record count differs")
    eligible, held, seen = {}, {}, set()
    if fmt == "vodafone_outage_qualification_v1":
        rights = receipt["rights"]
        require(all(rights.get(k) in {"permitted", "unreviewed", "prohibited"}
                    for k in ("research_copy", "analytical_use", "redistribution")),
                "invalid provider rights status")
        require(all(type(r.get("source_record_qualified")) is bool and isinstance(r.get("issues"), list)
                    for r in records), "invalid producer qualification fields")
        require(type(receipt.get("qualified_records")) is int and
                receipt["qualified_records"] == sum(r["source_record_qualified"] for r in records),
                "provider qualified count differs")
        permitted = (reviewed and rights["research_copy"] == rights["analytical_use"] == "permitted"
                     and receipt.get("capture_bytes_stable") is True
                     and receipt.get("complete_http_responses_retained") is True)
        first_capture = capture_timestamp(receipt["captures"][0]["retrieved_at"])
    for r in records:
        identity = text(r.get("provider_reference"))
        require(identity not in seen, "duplicate provider reference")
        seen.add(identity)
        require(r.get("provider") == provider, "provider identity differs")
        if fmt == "optus_outage_local_preview_v1":
            held[identity] = "preview_not_admitted"
            continue
        if fmt == NBN_FORMAT:
            require(r.get("source_record_qualified") is False and NBN_REFERENCE.fullmatch(identity),
                    "unexpected NBN review qualification")
            held[identity] = "nbn_review_not_admitted"
            continue
        if not permitted or r["source_record_qualified"] is not True or r["issues"]:
            held[identity] = "provider_record_not_qualified"
            continue
        try:
            span = interval(r, "start_utc", "end_utc", True)
            elapsed = seconds(*span)
            require(span[1] <= first_capture and type(r.get("duration_seconds")) is int
                    and type(r.get("reported_duration_seconds")) is int
                    and r["duration_seconds"] == r["reported_duration_seconds"] == elapsed,
                    "invalid elapsed duration or capture chronology")
        except (ValueError, KeyError, TypeError, OverflowError):
            held[identity] = "invalid_record_time_or_duration"
            continue
        source_fields = r.get("source_fields", {})
        if (not isinstance(source_fields, dict) or source_fields.get("Reference") != identity
                or source_fields.get(PROVIDER_FIELD) != provider
                or not isinstance(source_fields.get(SERVICE_FIELD), str)
                or scope["service"] not in {s.strip() for s in source_fields[SERVICE_FIELD].split(";")}):
            held[identity] = "native_scope_not_exact"
            continue
        eligible[identity] = span
    return eligible, {"source_qualified": len(eligible), "held": dict(sorted(held.items())),
                      "complete_register_established": False, "analytical_admission": False}


def prepare_units(unit_rows, sources, forbidden):
    units, assets = {}, {}
    for u in unit_rows:
        key = text(u.get("id"))
        require(key not in units, "duplicate unit")
        asset = u.get("asset")
        binding = None
        if asset is not None:
            asset_key = (text(asset.get("id")), text(asset.get("version")))
            span = interval(asset)
            if evidence(u.get("identity_evidence"), sources, forbidden):
                require(asset_key not in assets or assets[asset_key] == span, "inconsistent asset version validity")
                assets[asset_key] = span
                binding = asset_key
        else:
            require(u.get("identity_evidence") is None, "identity evidence without asset")
        p = u.get("population", {})
        status, count = p.get("status"), p.get("count")
        require(status == "observed" or status in MISSING, "unknown population status")
        if status == "observed":
            require(type(count) is int and count >= 0, "invalid population count")
            pspan = interval(p)
            if not evidence(p.get("evidence"), sources, forbidden):
                status, count, pspan = "population_evidence_missing", None, None
        else:
            require(count is None, "missing population must remain null")
            pspan = None
        units[key] = (binding, status, count, pspan)
    by_id = defaultdict(list)
    for (identity, _), span in assets.items():
        by_id[identity].append(span)
    for spans in by_id.values():
        spans.sort()
        require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "overlapping asset versions")
    return units, assets


def observations(data, scope, receipt_id, eligible, assets, sources, forbidden):
    seen, held, admitted = set(), {}, defaultdict(list)
    for row in data:
        identity = text(row.get("id"))
        require(identity not in seen, "duplicate observation id")
        seen.add(identity)
        span = interval(row)
        key = text(row.get("asset_id")), text(row.get("asset_version"))
        state = row.get("state")
        require(state in {"outage", "available"}, "unknown observation state")
        event = row.get("event")
        reason = None
        if row.get("provider") != scope["provider"] or row.get("service") != scope["service"]:
            reason = "scope_mismatch"
        elif key not in assets:
            reason = "unlinked_asset_version"
        elif not within(span, assets[key]):
            reason = "outside_asset_validity"
        elif row.get("basis") != "continuous_observation":
            reason = "not_continuous_observation"
        elif not evidence(row.get("evidence"), sources, forbidden):
            reason = "observation_evidence_missing"
        elif state == "outage":
            if not isinstance(event, dict) or event.get("receipt_id") != receipt_id or event.get("reference") not in eligible:
                reason = "provider_record_not_qualified"
            elif not within(span, eligible[event["reference"]]):
                reason = "outside_provider_event"
            elif not evidence(event.get("link_evidence"), sources, forbidden | {row["evidence"]["sha256"]}):
                reason = "missing_event_link_evidence"
        else:
            require(event is None, "available observation must not inherit provider event")
        if reason:
            held[identity] = reason
        else:
            admitted[key].append((*span, state))
    return admitted, {"admitted": len(seen) - len(held), "held": dict(sorted(held.items()))}


def duration_partition(window, observations):
    """Sweep half-open intervals: repeated reports union; contradictory time is unknown."""
    changes = defaultdict(lambda: [0, 0])
    changes[window[0]]
    changes[window[1]]
    for a, b, state in observations:
        a, b = max(a, window[0]), min(b, window[1])
        if a < b:
            i = 0 if state == "outage" else 1
            changes[a][i] += 1
            changes[b][i] -= 1
    totals = dict(outage=0, available=0, unknown=0, conflict=0)
    down = up = 0
    last = window[0]
    for point, (d, u) in sorted(changes.items()):
        label = "conflict" if down and up else "outage" if down else "available" if up else "unknown"
        totals[label] += seconds(last, point)
        down, up = down + d, up + u
        last = point
    require(down == up == 0 and sum(totals.values()) == seconds(*window), "nonconserved time partition")
    return totals


def partition_review(partition, units, sources, forbidden):
    if partition is None:
        return None
    ids = partition.get("unit_ids")
    require(isinstance(ids, list) and all(isinstance(i, str) for i in ids) and len(ids) == len(set(ids))
            and set(ids) == set(units), "population partition does not match complete unit roster")
    total = partition.get("total_population")
    require(total is None or (type(total) is int and total >= 0), "invalid population total")
    counts = [u[2] for u in units.values()]
    if total is not None:
        require(sum(n for n in counts if n is not None) <= total and
                (None in counts or sum(counts) == total), "population total differs from partition")
    span = interval(partition)
    reviewed = evidence(partition.get("evidence"), sources, forbidden)
    return span if reviewed and total is not None else None


def summarize_window(window, units, admitted, partition):
    result = {}
    lo = hi = 0
    all_counts = True
    partition_bound = partition is not None and within(window, partition)
    by_asset = {}
    for key, (binding, status, count, validity) in sorted(units.items()):
        if status == "observed" and not within(window, validity):
            status, count = "outside_population_validity", None
        if binding not in by_asset:
            by_asset[binding] = duration_partition(window, admitted.get(binding, []))
        times = by_asset[binding].copy()
        bounds = None
        if count is None:
            all_counts = False
        else:
            bounds = [count * times["outage"], count * (times["outage"] + times["unknown"] + times["conflict"])]
            lo, hi = lo + bounds[0], hi + bounds[1]
        result[key] = {"seconds": times, "population_status": status, "population": count,
                       "conditional_service_person_seconds": bounds, "asset_linked": binding is not None}
    return {"units": result, "conditional_service_person_seconds": [lo, hi] if partition_bound and all_counts else None,
            "population_partition_review_bound": partition_bound, "all_population_counts_available": all_counts}


def replay(plan_path, expected_sha256, source_root):
    raw = read_edition(plan_path, plan_path.stat().st_size, expected_sha256)
    plan = decode(raw)
    require(plan.get("format") == "outage_validation_v1", "unsupported validation plan")
    lock = plan["source_lock"]
    entries = rows(lock.get("sources"), "source lock entries", 1000)
    require(all(type(s.get("bytes")) is int and 0 < s["bytes"] <= 64 * 1024 * 1024 for s in entries)
            and sum(s["bytes"] for s in entries) <= 512 * 1024 * 1024, "source lock exceeds byte limits")
    verified = {s["id"]: s for s in verify_sources(lock, source_root)}
    sources = {s["id"]: {**verified[s["id"]], "url": s["url"], "path": s["path"]} for s in lock["sources"]}
    receipt_id = text(plan.get("provider_receipt_id"))
    receipt_source = sources[receipt_id]
    receipt = decode(read_edition(source_root / receipt_source["path"], receipt_source["bytes"], receipt_source["sha256"]))
    require(receipt.get("format") in {"vodafone_outage_qualification_v1", "optus_outage_local_preview_v1", NBN_FORMAT},
            "unsupported provider receipt")
    forbidden = originals(receipt, sources) | {receipt_source["sha256"]}
    # The provider's own report or copied bytes cannot serve as independent
    # linkage, observation, population or review evidence in this supplement.
    scope = {k: text(plan["scope"].get(k)) for k in ("provider", "service", "geography_version", "population_concept")}
    eligible, record_report = qualify_records(receipt, scope, evidence(plan.get("record_review"), sources, forbidden))
    units, assets = prepare_units(rows(plan.get("units"), "units"), sources, forbidden)
    require(bool(units), "nonempty declared population support required")
    partition = partition_review(plan.get("partition"), units, sources, forbidden)
    admitted, observed = observations(rows(plan.get("observations"), "observations"), scope, receipt_id,
                                      eligible, assets, sources, forbidden)
    windows = {}
    primary = None
    for w in rows(plan.get("windows"), "sensitivity windows", MAX_WINDOWS):
        key = text(w.get("id"))
        span = interval(w)
        require(key not in windows, "duplicate window")
        if primary is None:
            require(key == "primary", "first window must be primary")
            primary = span
        require(within(span, primary), "sensitivity window outside primary")
        windows[key] = {"start": span[0].isoformat(), "end_exclusive": span[1].isoformat(),
                        **summarize_window(span, units, admitted, partition)}
    require(bool(windows), "at least one window required")
    return {"format": "outage_validation_diagnostic_v1", "plan_sha256": hashlib.sha256(raw).hexdigest(),
            "scope": scope, "records": record_report, "observations": observed, "windows": windows,
            "status": "conditional_diagnostic_requires_independent_scientific_review",
            "empirical_person_hours_lost": None, "regional_resilience": None,
            "network_reliability": None, "causal_effect": None, "publication_authorised": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path)
    mode.add_argument("--nbn-manifest", type=Path)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.plan is not None:
        require_digest = args.plan_sha256 is not None and args.manifest_sha256 is None
    else:
        require_digest = args.manifest_sha256 is not None and args.plan_sha256 is None
    if not require_digest:
        parser.error("provide exactly the digest argument for the selected mode")
    try:
        output = args.output.resolve()
        require(output != ROOT and ROOT not in output.parents and not args.output.is_symlink()
                and not args.output.exists(), "output must be new and outside Git")
        result = (replay(args.plan, args.plan_sha256, args.source_root) if args.plan is not None else
                  review_nbn_capture(args.nbn_manifest, args.manifest_sha256, args.source_root))
        encoded = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(encoded)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError, csv.Error):
        # Do not print provider evidence, identifiers or raw malformed fields.
        print("Outage validation refused; inspect local inputs and contract.", file=sys.stderr)
        return 2
    if args.plan is not None:
        print(json.dumps({"status": result["status"], "windows": len(result["windows"])}))
    else:
        print(json.dumps({"status": "nbn_source_review_only", "records": result["parsed_events"],
                          "analytical_admission": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
