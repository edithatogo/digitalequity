# SPDX-License-Identifier: Apache-2.0
"""Check the registered service page for summary references. Never follow its links."""

from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_archive_packet as intake

LOCK = "e4185e7729c7161a8120e92113812e44a6cbd6251f77c68c1430954095d6dc93"
SITE = "https://www.flyingdoctor.org.au"
LIMIT = 4 * 1024 * 1024
PERIODS = {
    "december_2023": r"\b(?:december|dec)\s+2023\b",
    "jasper": r"\bcyclone\s+jasper\b",
    "year_2023_24": r"\b2023\s*[-–/]\s*(?:2024|24)\b",
}


def reference():
    raw = (ROOT / "conductor/sources.json").read_bytes()
    if sha256(raw).hexdigest() != LOCK:
        raise ValueError("unexpected source register")
    item, = [s for s in json.loads(raw)["sources"] if s["id"] == "RFDS_RETRIEVAL"]
    if item["url"] != SITE + "/qld/what-we-do/aeromedical-retrieval/":
        raise ValueError("wrong service reference")
    return item["url"]


class ServicePage(HTMLParser):
    """Literal heading and same-origin anchor indicators, not rendered content."""

    inert = {"style", "script", "noscript", "title", "textarea", "template", "iframe",
             "noembed", "noframes", "xmp"}

    heading_tags = {"h1", "h2", "h3", "h4", "h5", "h6"}
    scope_tags = heading_tags | {"a"}
    inline = {"b", "i", "em", "strong", "span", "small", "mark", "u", "abbr", "cite", "s"}

    def __init__(self):
        super().__init__()
        self.skip = []
        self.scopes = []
        self.text = []
        self.heading = None
        self.headings = []
        self.anchor = None
        self.links = set()
        self.hits = {k: set() for k in PERIODS}

    def handle_startendtag(self, tag, attrs):
        if tag in self.inert or tag in self.scope_tags:
            raise ValueError("ambiguous self-closing tag")
        super().handle_startendtag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        if tag in {"base", "plaintext"}:
            raise ValueError("unqualified page structure")
        if not self.skip and tag not in self.inline:
            self.handle_data(" ")
        if tag in self.inert:
            self.skip.append(tag)
        if self.skip:
            return
        if tag in self.heading_tags and self.heading_tags.intersection(self.scopes):
            raise ValueError("nested heading")
        if tag in self.scope_tags:
            self.scopes.append(tag)
        if tag == "h1":
            self.heading = []
        if tag == "a":
            refs = [value for key, value in attrs if key == "href"]
            if len(refs) > 1 or self.anchor is not None:
                raise ValueError("ambiguous anchor")
            self.anchor = (refs[0] if refs else None, [])

    def handle_data(self, data):
        if not self.skip or self.skip == ["title"]:
            self.text.append(data)
        if self.skip:
            return
        if self.heading is not None:
            self.heading.append(data)
        if self.anchor is not None:
            self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag in self.scope_tags and (not self.scopes or self.scopes.pop() != tag):
            raise ValueError("unmatched heading or anchor")
        if tag not in self.inline:
            self.handle_data(" ")
        if tag == "h1" and self.heading is not None:
            self.headings.append(" ".join("".join(self.heading).lower().split()))
            self.heading = None
        if tag == "a" and self.anchor is not None:
            target, parts = self.anchor
            self.anchor = None
            path = (target or "").removeprefix(SITE)
            if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?ai:pdf)", path):
                return
            self.links.add(SITE + path)
            label = "".join(parts).lower()
            if re.search(r"\b(?:qld|queensland)\b", label) and re.search(r"\bretrievals?\b", label):
                for key, pattern in PERIODS.items():
                    if re.search(pattern, label):
                        self.hits[key].add(SITE + path)


def screen(raw):
    page = ServicePage()
    text = raw.decode("utf-8-sig")
    page.feed(text)
    page.close()
    # Common error pages can repeat the service heading and navigation.
    # Preserve the raw check and catch entities and words split by markup.
    lower = text.lower()
    compact = re.sub(r"[\s\u00ad\u200b-\u200f\ufeff]+", "",
                     unescape("".join(page.text)).casefold().replace("…", "..."))
    if any(error in lower or error.replace(" ", "") in compact
           for error in ("access denied", "just a moment...", "page not found",
                         "verify you are human", "service unavailable")):
        raise ValueError("possible error page")
    if (page.skip or page.scopes or page.heading is not None or page.anchor is not None or
            page.headings not in (["aeromedical retrieval"], ["aeromedical retrievals"])):
        raise ValueError("unrecognised service heading or incomplete page")
    hits = set().union(*page.hits.values())
    return dict(pdf_targets=len(page.links), candidates=len(hits),
                indicators={key: len(values) for key, values in page.hits.items()},
                candidate_set_sha256=sha256("\n".join(sorted(hits)).encode()).hexdigest())


def command(path):
    return ["curl", "-q", "--proto", "=https", "--http1.1", "--silent", "--fail", "--max-redirs", "0",
            "--connect-timeout", "8", "--max-time", "38", "--max-filesize", str(LIMIT),
            "--output", str(path), "--write-out", "%{http_code}", "--", reference()]


def fetch(path):
    intake.require_manual_main()
    return subprocess.run(command(path), timeout=45, capture_output=True, check=False)


def observe(base, scratch):
    with TemporaryDirectory(dir=scratch) as d:
        path = Path(d) / "response"
        try:
            job = fetch(path)
        except subprocess.TimeoutExpired:
            return {**base, "error": "deadline"}, None
        row = dict(base, curl_exit=job.returncode)
        if not re.fullmatch(rb"[0-9]{3}", job.stdout):
            return {**row, "error": "invalid_http_summary"}, None
        row["http_status"] = job.stdout.decode()
        if job.returncode or job.stdout != b"200":
            return row, None
        if path.is_symlink() or not path.is_file():
            return {**row, "error": "missing_response"}, None
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if not 0 < len(raw) <= LIMIT:
            return {**row, "error": "unexpected_size"}, None
        row.update(observed_sha256=sha256(raw).hexdigest(), observed_bytes=len(raw))
        try:
            return row, screen(raw)
        except (ValueError, AssertionError):
            return {**row, "error": "unrecognised_page"}, None


def check(scratch, receipt, identity):
    row = dict(id="RFDS_RETRIEVAL", url_sha256=sha256(reference().encode()).hexdigest(), exact=False)
    report = dict(identity, source="rfds-qld-references", register_sha256=LOCK, screen=None,
                  observations=[row], linked_requests=0, terms_exact=False, source_exact=False,
                  dispatch_verified=False, calibration_authorised=False, period_verified=False,
                  analytical_admission=False, redistribution_authorised=False, publication_authorised=False,
                  care_approval=False, hub_bytes_uploaded=0)

    def save(status):
        report["status"] = status
        tmp = scratch / "rfds-references.tmp"
        tmp.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        tmp.replace(receipt)

    save("summary_reference_pending")
    report["observations"][0], report["screen"] = observe(row, scratch)
    if not report["screen"] or not report["screen"]["candidates"]:
        save("summary_reference_unverified")
        return 1
    save("summary_reference_only")
    return 0


def main():
    root, receipt, identity = intake.trusted_dispatch()
    return check(root, receipt, identity)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(main())
