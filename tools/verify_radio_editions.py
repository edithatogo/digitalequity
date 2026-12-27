# SPDX-License-Identifier: Apache-2.0
"""Compare ACMA reference documents and look for dated links without requesting ZIPs."""

from datetime import date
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

PRIOR = ROOT / "conductor/verification/track22-telecom-20261226/registration.json"
PRIOR_SHA256 = "2ae99a3f632ceee9fc325601d52e6f2d14e491aa8586381a0d6f01d034fb23d2"
PAGE = "https://www.acma.gov.au/radiocomms-licence-data"
LIMIT = 1 << 20
PERIODS = ("2024-09", "2024-10", "2024-11")


def reviewed():
    raw = PRIOR.read_bytes()
    if sha256(raw).hexdigest() != PRIOR_SHA256:
        raise ValueError("radio documentation decision changed")
    prior = json.loads(raw)["acma"]
    record = prior["receipt"]
    docs = intake.foundation("acma-rrl-docs")
    observations = record["observations"]
    if (record["status"] != "reference_documents_matched_no_technical_archive"
            or record["run_id"] != "51962135859" or record["foundation_sha256"] != intake.FOUNDATION_SHA
            or record["source_exact"] or prior["client_downloaded"] or prior["technical_archive_checked"]
            or len(docs) != 2 or [row.kind for row in docs] != ["terms", "support"]
            or {a.name: a.url for a in docs} != prior["urls"]):
        raise ValueError("unverified radio documentation")
    for row, ref in zip(docs, observations, strict=True):
        if (row.name, row.size, row.digest, True) != (
                ref["id"], ref["observed_bytes"], ref["observed_sha256"], ref["exact"]):
            raise ValueError("reference mismatch")
    return docs, observations


class RadioPage(HTMLParser):
    """Collect only direct ZIP anchors in the public RRL directory."""

    excluded = frozenset(("script", "style", "xmp", "iframe", "noembed", "noframes",
                          "textarea", "title", "template", "noscript"))

    def __init__(self):
        super().__init__()
        self.skip = []
        self.words = []
        self.paths = set()

    def handle_startendtag(self, tag, attrs):
        # HTML ignores the slash on non-void tags. Do not let the default
        # start/end callback pair expose a label or links inside a raw block.
        if tag in self.excluded or tag == "a":
            raise ValueError("ambiguous self-closing element")
        super().handle_startendtag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        if tag == "plaintext":
            raise ValueError("unbounded raw text")
        if tag in self.excluded:
            self.skip.append(tag)
        if tag != "a" or self.skip:
            return
        links = [value for key, value in attrs if key == "href"]
        if len(links) != 1 or not links[0]:
            return
        link = links[0]
        if re.fullmatch(r"https://cdn\.acma\.gov\.au/offline-rrl/(?:[a-zA-Z0-9_-]+/)*"
                        r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.(?ai:zip)", link):
            self.paths.add(link)

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()

    def handle_data(self, data):
        if not self.skip:
            self.words.append(data)


def screen(raw):
    reader = RadioPage()
    reader.feed(raw.decode("utf-8-sig"))
    reader.close()
    text = " ".join(" ".join(reader.words).split())
    label = r"\b(?ai:radiocommunications licence data|register of radiocommunications licences)\b"
    if reader.skip or not re.search(label, text):
        raise ValueError("unrecognised register page")
    by_month = dict.fromkeys(PERIODS, 0)
    for link in reader.paths:
        leaf = link.rsplit("/", 1)[1]
        tokens = re.findall(r"(?<![0-9])([0-9]{4})([-_]?)([0-9]{2})\2([0-9]{2})(?![0-9])", leaf)
        if len(tokens) != 1:
            continue
        year, _, month, day = tokens[0]
        try:
            period = date(int(year), int(month), int(day)).isoformat()[:7]
        except ValueError:
            continue
        if period in by_month:
            by_month[period] += 1
    return {"zip_paths": len(reader.paths), "dated_paths": by_month,
            "paths_sha256": sha256("\n".join(sorted(reader.paths)).encode()).hexdigest(),
            "three_months_present": all(by_month.values())}


def page_command(path):
    return ["curl", "-q", "--proto", "=https", "--http1.1", "--fail", "--silent",
            "--connect-timeout", "8", "--max-time", "38", "--max-filesize", str(LIMIT),
            "--output", str(path), "--write-out", "%{http_code}", "--", PAGE]


def fetch_page(path):
    intake.require_manual_main()
    return subprocess.run(page_command(path), capture_output=True, timeout=45, check=False)


def observe_page(scratch):
    with TemporaryDirectory(dir=scratch) as work:
        path = Path(work) / "page"
        try:
            response = fetch_page(path)
        except subprocess.TimeoutExpired:
            return {"error": "deadline"}
        if not re.fullmatch(rb"[0-9]{3}", response.stdout):
            return {"error": "invalid_response_summary"}
        observation = {"http_status": response.stdout.decode("ascii"), "curl_exit": response.returncode}
        if response.returncode or response.stdout != b"200":
            return observation
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            return {**observation, "error": "missing_or_invalid_page"}
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if not 0 < len(raw) <= LIMIT:
            return {**observation, "error": "invalid_size"}
        observation.update(observed_bytes=len(raw), observed_sha256=sha256(raw).hexdigest())
        try:
            observation["screen"] = screen(raw)
        except ValueError:
            observation["error"] = "unrecognised_page"
        return observation


def check(scratch, receipt, identity):
    docs, refs = reviewed()
    report = {**identity, "source": "acma-rrl-editions", "page_url": PAGE, "prior_sha256": PRIOR_SHA256,
              "observations": [], "page": None, "archive_requests": 0, "technical_archive_checked": False,
              "source_exact": False, "client_downloaded": False, "decommissioning_verified": False,
              "analytical_admission": False, "redistribution_authorised": False, "publication_authorised": False,
              "care_approval": False, "hub_bytes_uploaded": 0}

    def save(status):
        report["status"] = status
        temporary = scratch / "radio-editions.tmp"
        temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        temporary.replace(receipt)

    save("radio_references_pending")
    for row, ref in zip(docs, refs, strict=True):
        observation = intake.observe(row, scratch)
        report["observations"].append(observation)
        if observation != ref:
            save("reference_changed_or_unavailable")
            return 1
        save("radio_references_pending")
    report["page"] = observe_page(scratch)
    if not report["page"].get("screen", {}).get("three_months_present"):
        save("dated_links_unverified")
        return 1
    save("dated_links_only")
    return 0


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    raise SystemExit(main())
