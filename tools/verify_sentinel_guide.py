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
    """Read literal text runs without borrowing words from adjacent cells."""
    inert = {"script", "style", "template", "iframe", "noscript", "nav", "footer", "aside",
             "textarea", "noembed", "noframes", "xmp", "svg", "canvas"}
    void = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
            "param", "source", "track", "wbr"}
    inline = {"a", "b", "i", "strong", "u", "s", "span", "small", "mark", "em", "code",
              "abbr", "bdi", "bdo", "cite", "del", "ins", "kbd", "q", "sub", "sup",
              "time", "var", "wbr"}
    titles = {"h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.seen = set()
        self.headings = []
        self.fragments = []
        self.runs = []
        self.title = []
        self.licence = False

    def flush(self):
        if self.fragments:
            self.runs.append("".join(self.fragments))
            self.fragments.clear()

    def handle_startendtag(self, tag, attrs):
        if tag not in self.void and not (tag == "svg" or "svg" in self.stack):
            raise ValueError("ambiguous self-closing element")
        if tag not in self.inline:
            self.flush()

    def handle_starttag(self, tag, attrs):
        if len(self.stack) > 128:
            raise ValueError("excessive nesting")
        if tag not in self.inline:
            self.flush()
        if tag in ("html", "head", "body"):
            parent = [] if tag == "html" else ["html"]
            if self.stack != parent or tag in self.seen or ("body" in self.seen and tag == "head"):
                raise ValueError("ambiguous guide structure")
            self.seen.add(tag)
        if self.titles.intersection(self.stack) and tag not in self.inline | self.void:
            raise ValueError("nested heading or block in a heading")
        if tag == "a" and "a" in self.stack:
            raise ValueError("nested link")
        if "body" in self.stack and not self.inert.intersection(self.stack):
            if tag == "h1":
                self.headings.append([])
            if tag == "a" and not self.titles.intersection(self.stack) and "title" not in self.stack:
                links = [v for k, v in attrs if k == "href"]
                if len(links) > 1:
                    raise ValueError("ambiguous link")
                if links and links[0] in (LICENCE, LICENCE+"deed.en", LICENCE+"legalcode.en"):
                    self.licence = True
        if tag not in self.void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError("unbalanced guide")
        if tag not in self.inline:
            self.flush()

    def handle_data(self, data):
        if self.inert.intersection(self.stack):
            return
        if "title" in self.stack:
            self.title.append(data)
        elif "body" in self.stack:
            if "h1" in self.stack:
                self.headings[-1].append(data)
            else:
                self.fragments.append(data)


ERROR = re.compile(
    r"\b(?:access (?:denied|blocked|restricted)|permission denied|request (?:blocked|denied|rejected)|"
    r"page (?:not found|unavailable)|forbidden|attention required|are you a robot|"
    r"(?:verify|confirm) (?:that )?you (?:are|re) (?:a )?human|just a moment|"
    r"checking your browser|security check|captcha|bad gateway|service (?:temporarily )?unavailable|"
    r"too many requests|gateway time.?out|internal server error|enable javascript|javascript is required|"
    r"(?:error |http )?(?:401|403|404|429|500|502|503|504) (?:error|forbidden|not found))\b")


def screen(raw):
    page = Guide()
    page.feed(raw.decode("utf-8-sig"))
    page.close()
    if page.stack or "body" not in page.seen or len(page.headings) != 1:
        raise ValueError("expected a complete guide with one heading")
    label = re.sub(r"\W+", " ", "".join(page.headings[0]).casefold()).strip()
    if not re.fullmatch(TITLE, label):
        raise ValueError("different product heading")
    text = [" ".join(s.casefold().split()) for s in page.runs]
    label_text = " ".join("".join(page.title).casefold().split())
    if (ERROR.search(" ".join([label_text, *text]))
            or any(re.fullmatch(r"(?:(?:error|http) )?(?:401|403|404|429|500|502|503|504)", s)
                   for s in [label_text, *text])):
        raise ValueError("error page or challenge")
    return dict(licence_link=page.licence, **{k: any(re.search(v, s) for s in text)
                                           for k, v in MARKERS.items()})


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
    result = report["screen"]
    if not result or not result["licence_link"] or not any(result[k] for k in MARKERS):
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
