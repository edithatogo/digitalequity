# SPDX-License-Identifier: Apache-2.0
"""Separate check of the second observed TCHHS catalogue, keeping the original lock intact."""
from hashlib import sha256
from html.parser import HTMLParser
from itertools import permutations
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_jasper_reports as annual
from tools.verify_sentinel_guide import Guide, error_page

DECISION = annual.ROOT / "conductor/verification/track12-annual-checks-20261227/decision.json"
DECISION_SHA256 = "f4f0acf222341e69ac900e218c6af5cfce45834c9d2b9ae9664c0c24c5c22d35"
CONTROL = "8b9c425b16e6899265fcd262838386fbfba11271da40b8ee2c4a61622d2ee51f"


def inputs():
    raw = DECISION.read_bytes()
    if sha256(raw).hexdigest() != DECISION_SHA256:
        raise ValueError("changed prior evidence")
    prior = json.loads(raw)
    source, catalogue = annual.editions()[0].sources
    original, observed, _ = prior["common_result"]["observations"]
    if (source["id"] != "tchhs" or catalogue["id"] != "catalogue"
            or original["observed_sha256"] != source["sha256"]
            or observed["expected_sha256"] != catalogue["sha256"]
            or observed["observed_sha256"] == catalogue["sha256"]
            or observed["observed_bytes"] != catalogue["bytes"]
            or [a["conclusion"] for a in prior["attempts"]] != ["failure", "failure"]):
        raise ValueError("previous edition check did not match")
    return source, catalogue, dict(bytes=observed["observed_bytes"], sha256=observed["observed_sha256"])


class Catalogue(HTMLParser):
    """Collect complete titles, primary headings and direct body anchors only."""
    excluded = {"template", "textarea", "iframe", "noscript", "script", "style", "svg", "canvas", "math",
                "xmp", "plaintext", "noembed", "noframes"}

    def __init__(self):
        super().__init__()
        self.heading = self.anchor = None
        self.exclusions = []
        self.content, self.fragments, self.inline = [], [], []
        self.blocks = []
        self.seen_title = False
        self.words = []
        self.titles = []
        self.links = []
        self.invalid = self.body = self.finished = False

    def boundary(self, tag):
        if self.fragments and tag not in Guide.inline:
            self.blocks.append("".join(self.fragments))
            self.fragments.clear()

    def handle_startendtag(self, tag, attrs):
        self.boundary(tag)
        if self.heading or tag in self.excluded | {"base", "a", "body", "h1", "title"}:
            self.invalid = True

    def handle_starttag(self, tag, attrs):
        self.boundary(tag)
        if self.heading:
            if self.heading == "title" or tag not in Guide.inline:
                self.invalid = True
            else:
                self.inline.append(tag)
        if tag in self.excluded:
            self.exclusions.append(tag)
        if self.exclusions:
            return
        if tag == "base" or self.finished and tag not in {"html"}:
            self.invalid = True
        elif tag == "body":
            self.invalid |= self.body or self.heading is not None
            self.body = True
        elif tag in ("title", "h1"):
            if tag == "title":
                self.invalid |= self.seen_title
                self.seen_title = True
            self.invalid |= self.heading is not None or (tag == "h1") != self.body
            self.heading = tag
            self.words.clear()
        elif tag == "a" and self.body:
            targets = [v for k, v in attrs if k == "href"]
            self.invalid |= self.anchor is not None or len(targets)>1
            self.anchor = targets[0] if targets and targets[0] else ""

    def handle_data(self, data):
        if not self.exclusions and not self.body and self.heading != "title" and data.strip():
            self.invalid = True
        if not self.exclusions and self.body:
            self.content.append(data)
            self.fragments.append(data)
        if not self.exclusions and self.heading:
            self.words.append(data)

    def handle_endtag(self, tag):
        self.boundary(tag)
        if self.exclusions:
            if tag == self.exclusions[-1]:
                self.exclusions.pop()
            return
        if self.heading and tag != self.heading:
            if not self.inline or tag != self.inline.pop():
                self.invalid = True
        if tag in ("title", "h1"):
            self.invalid |= self.heading != tag or bool(self.inline)
            self.titles.append("".join(self.words))
            self.heading = None
        elif tag == "body":
            self.invalid |= not self.body or self.heading is not None or self.anchor is not None
            self.finished, self.body = True, False
        elif tag == "a" and self.body:
            self.invalid |= self.anchor is None
            self.links.append(self.anchor)
            self.anchor = None


def reporting_heading(text):
    """Allow one complete report name, optionally followed by portal branding."""
    issuer = r"torres and cape (?:hhs|hospital and health service)"
    period = r"2023 *[-–—/] *(?:20)?24"
    portal = r"(?:dataset|resource|publications|queensland government)"
    gap = r"[ |–—:-]+"
    words = " ".join(text.lower().split())
    if re.fullmatch(portal + "(?:" + gap + portal + ")*", words):
        return "portal"
    for parts in permutations((issuer, "annual report", period)):
        if re.fullmatch(gap.join(parts) + "(?:" + gap + portal + ")*", words):
            return "report"
    return "unknown"


def references(raw, url):
    doc = Catalogue()
    doc.feed(raw.decode("utf-8-sig"))
    doc.close()
    labels = [reporting_heading(text) for text in doc.titles]
    heading = "report" in labels and "unknown" not in labels
    target = any(link in (url, urlsplit(url).path) for link in doc.links)
    complete = doc.finished and not doc.invalid and not doc.exclusions
    titles = " ".join(doc.titles)
    challenge = bool(error_page(titles, doc.content) or error_page(titles, doc.blocks))
    return dict(heading=heading, direct_reference=target, complete=complete, challenge_signal=challenge,
                qualifies=bool(complete and heading and target and not challenge))


def report_result(raw):
    parts = {}
    for name, number in annual.prior.healthcare_source_lock()["pages"].items():
        page = annual.prior.decode(raw, "-layout", "-f", str(number), "-l", str(number))
        if page.count(b"\f") != 1:
            raise ValueError("incomplete annual report page")
        parts[name] = " ".join(page.decode("utf-8").split())
    facts = annual.prior.summarise_health(parts)
    value = sha256(json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if value != CONTROL:
        raise ValueError("different evidence or unsupported fields")
    return value



def check(scratch, receipt, identity):
    source, catalogue, alt = inputs()
    record = dict(identity, source="jasper-catalogue-review", decision_sha256=DECISION_SHA256,
                  earlier_lock_sha256=annual.prior.HEALTH_LOCK_SHA, alternative=alt, observations=[],
                  alternative_matched=False, reference=None, report_requested=False, evidence_sha256=None,
                  terms_exact=False, source_exact=False, historical_replay=False, care_approval=False,
                  clinical_restoration_identified=False, empirical_validation=False, analytical_admission=False,
                  publication_authorised=False, redistribution_authorised=False, hub_bytes_uploaded=0)

    def save(status):
        record["status"] = status
        tmp = scratch / "catalogue-review.tmp"
        tmp.write_text(json.dumps(record, sort_keys=True, indent=2)+"\n", encoding="utf-8")
        tmp.replace(receipt)
        return int(status != "separate_edition_only")

    save("catalogue_pending")
    with TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        row = annual.identify(catalogue, folder, direct=True)
        record["observations"].append(row)
        if (row["exact"] is not False or row.get("http_status") != "200" or row.get("curl_exit") != 0
                or row.get("redirects") != 0 or row.get("observed_bytes") != alt["bytes"]
                or row.get("observed_sha256") != alt["sha256"]):
            return save("alternative_not_matched")
        record["alternative_matched"] = True
        try:
            raw = annual.prior.read_edition(folder/catalogue["path"], alt["bytes"], alt["sha256"])
            record["reference"] = references(raw, source["url"])
            if not record["reference"]["qualifies"]:
                return save("catalogue_reference_unverified")
            record["report_requested"] = True
            save("report_pending")
            result = annual.identify(source, folder)
            record["observations"].append(result)
            if result["exact"] is not True:
                return save("report_not_matched")
            pdf = annual.prior.read_edition(folder/source["path"], source["bytes"], source["sha256"])
            record["evidence_sha256"] = report_result(pdf)
        except (ValueError, OSError, RuntimeError, LookupError, AssertionError, subprocess.SubprocessError):
            return save("reader_incomplete")
        record["terms_exact"] = True
        return save("separate_edition_only")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(check(*annual.intake.trusted_dispatch()))
