# SPDX-License-Identifier: Apache-2.0
"""Read only the registered near real-time guide after matching the CC BY legal code."""
from hashlib import sha256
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

REGISTER = "e4185e7729c7161a8120e92113812e44a6cbd6251f77c68c1430954095d6dc93"
PRODUCT = "DEA_WATER_SENTINEL_NRT"
LIMIT = 2 * 1024 * 1024
LICENCE = "https://creativecommons.org/licenses/by/4.0/"
TITLE = r"dea water observations sentinel 2 (?:near real time|nrt)"
MARKERS = dict(daily=r"\bdaily\b", start_date=r"\b14 (?:mar|march) 2023\b",
               ten_metres=r"(?<![\w.])10 ?m(?:etres?)?\b", provisional=r"\bprovisional\b",
               unvalidated=r"\bunvalidated\b", unknown_accuracy=r"\bunknown accuracy\b")


def reference():
    raw = (ROOT / "conductor/sources.json").read_bytes()
    if sha256(raw).hexdigest() != REGISTER:
        raise ValueError("changed source register")
    row, = [s for s in json.loads(raw)["sources"] if s["id"] == PRODUCT]
    if (row["url"] != "https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-sentinel-2-nrt/"
            or row["license"] != "CC-BY-4.0"):
        raise ValueError("unexpected product guide")
    return row["url"]


class Guide(HTMLParser):
    """Screen literal body text only. Do not interpret or follow the links."""
    inert = {"script", "style", "template", "iframe", "noscript", "nav", "footer", "aside",
             "textarea", "noembed", "noframes", "xmp", "title"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.skip = []
        self.headings = []
        self.text = []
        self.licence = False
        self.complete = False
        self.body_closed = False

    def handle_starttag(self, tag, attrs):
        if tag in self.inert:
            self.skip.append(tag)
        if self.skip:
            return
        if tag in ("html", "body", "h1"):
            parent = {"html": [], "body": ["html"], "h1": ["html", "body"]}[tag]
            if self.stack != parent or self.complete or self.body_closed:
                raise ValueError("ambiguous guide structure")
            self.stack.append(tag)
            if tag == "h1":
                self.headings.append([])
        if tag == "a" and self.stack == ["html", "body"]:
            links = [v for k, v in attrs if k == "href"]
            if len(links) == 1 and links[0] in (LICENCE, LICENCE+"deed.en", LICENCE+"legalcode.en"):
                self.licence = True

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if tag in ("html", "body", "h1"):
            if not self.stack or self.stack.pop() != tag:
                raise ValueError("incomplete guide")
            if tag == "body":
                self.body_closed = True
            if tag == "html":
                self.complete = True

    def handle_data(self, data):
        if self.skip:
            return
        if self.stack == ["html", "body"]:
            self.text.append(data)
        elif self.stack == ["html", "body", "h1"]:
            self.headings[-1].append(data)


def screen(raw):
    page = Guide()
    page.feed(raw.decode("utf-8-sig"))
    page.close()
    if not page.complete or page.skip or len(page.headings) != 1:
        raise ValueError("expected a complete guide with one heading")
    label = re.sub(r"\W+", " ", " ".join(page.headings[0]).casefold()).strip()
    if not re.fullmatch(TITLE, label):
        raise ValueError("different product heading")
    text = " ".join(" ".join(page.text).casefold().split())
    return dict(licence_link=page.licence, **{k: bool(re.search(v, text)) for k, v in MARKERS.items()})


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
        except (ValueError, AssertionError, RecursionError):
            return {**row, "error": "unrecognised_page"}, None


def check(scratch, receipt, identity):
    legal = intake.jasper_references()[0]
    if legal.name != "CC_BY_4_TERMS" or legal.url != LICENCE + "legalcode.en":
        raise ValueError("wrong legal reference")
    guide = dict(id=PRODUCT, url_sha256=sha256(reference().encode()).hexdigest(), requested=False)
    report = dict(identity, source="dea-sentinel-guide", register_sha256=REGISTER, screen=None,
                  observations=[{"id": legal.name}, guide], terms_exact=False, source_exact=False,
                  catalogue_requests=0, raster_requests=0, calibration_authorised=False,
                  analytical_admission=False, redistribution_authorised=False,
                  publication_authorised=False, care_approval=False, hub_bytes_uploaded=0)

    def save(status):
        report["status"] = status
        tmp = scratch / "sentinel-guide.tmp"
        tmp.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        tmp.replace(receipt)

    save("legal_code_pending")
    outcome = intake.observe(legal, scratch)
    report["observations"][0] = outcome
    if outcome["exact"] is not True:
        save("legal_code_unverified")
        return 1
    report["terms_exact"] = True
    guide["requested"] = True
    save("product_guide_pending")
    report["observations"][1], report["screen"] = observe(guide, scratch)
    if not report["screen"] or not report["screen"]["licence_link"]:
        save("product_guide_unverified")
        return 1
    save("product_guide_reference_only")
    return 0


def main():
    root, receipt, identity = intake.trusted_dispatch()
    return check(root, receipt, identity)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(main())
