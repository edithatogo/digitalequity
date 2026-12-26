# SPDX-License-Identifier: Apache-2.0
"""Read only the four reference files from the December dashboard attempts."""

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_adii_dashboard as dashboard

DECISION = ROOT / "conductor/verification/track22-source-rechecks-20261226/preflights.json"
DECISION_SHA256 = "c5728c7d88130560f513ac1d74be93781e8562dc62d603a4daa28b909d478524"
RUNS = [51998784988, 51999079536]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reviewed():
    data = DECISION.read_bytes()
    if digest(data) != DECISION_SHA256:
        raise ValueError("the dated reference decision changed")
    group, = [g for g in json.loads(data)["runs"] if g["screen"] == "fnq_dashboard"]
    prior = group["common_result"]
    if ([a["run"] for a in group["attempts"]] != RUNS or prior["lock_sha256"] != dashboard.LOCK_SHA256
            or prior["status"] != "support_or_terms_changed_or_unavailable"):
        raise ValueError("unexpected attempts")
    sources, _ = dashboard.reviewed()
    pairs = list(zip(sources[:4], prior["observations"], strict=True))
    for entry, reference in pairs:
        if ("request" in entry or entry["id"] != reference["id"]
                or entry["sha256"] != reference["expected_sha256"]
                or (reference["http_status"], reference["curl_exit"], reference["redirects"]) != ("200", 0, 0)):
            raise ValueError("expected direct reference requests only")
    return pairs


class Vocabulary(HTMLParser):
    """Inspect literal tokens. Never execute script or dereference an anchor."""

    def __init__(self):
        super().__init__()
        self.skip = []
        self.words = []
        self.link = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.skip.append(tag)
        if not self.skip and tag == "a":
            links = [value for name, value in attrs if name == "href"]
            if len(links) == 1 and links[0] in ("https://creativecommons.org/licenses/by-nc-sa/4.0/",
                                               "https://creativecommons.org/licenses/by-nc-sa/4.0"):
                self.link = True

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()

    def handle_data(self, data):
        if not self.skip:
            self.words.append(data)


def screen(data):
    reader = Vocabulary()
    reader.feed(data.decode("utf-8-sig"))
    reader.close()
    text = " ".join(" ".join(reader.words).casefold().split())
    if reader.skip or not text:
        raise ValueError("incomplete or empty reference")
    markers = {key: bool(re.search(r"\b" + pattern + r"\b", text)) for key, pattern in {
        "text": "text", "data": "data", "logo": "logos?", "wave_2024": "2024", "survey": "surveys?",
        "small_area": "small[ -]area", "sample_size": "sample[ -]sizes?", "export": "export(s|ing)?",
    }.items()}
    markers["by_nc_sa_4_link"] = reader.link
    return {"text_sha256": digest(text.encode()), "markers": markers}


def inspect(root, pairs, observations):
    summaries = {}
    for (source, reference), result in zip(pairs, observations, strict=True):
        if result != reference:
            raise ValueError("reference retrieval differs")
        path = root / source["path"]
        if not dashboard.single_file(path) or path.stat().st_size != reference["observed_bytes"]:
            raise ValueError("reference must be an independent file")
        data = path.read_bytes()
        if len(data) != reference["observed_bytes"] or digest(data) != reference["observed_sha256"]:
            raise ValueError("reference input changed")
        if source["id"] != "ADII_2024_UI_SCRIPT":
            summaries[source["id"]] = screen(data)
    if len(summaries) != 3:
        raise ValueError("expected exactly three pages")
    return summaries


def check(scratch, receipt, identity):
    pairs = reviewed()
    observations = []
    report = {**identity, "source": "adii-references", "observations": observations,
              "lock_sha256": dashboard.LOCK_SHA256, "decision_sha256": DECISION_SHA256,
              "compared_runs": RUNS, "chart_requests": 0, "source_arrays_executed": False,
              "terms_accepted": False, "method_equivalence": False, "analytical_admission": False,
              "redistribution_authorised": False, "care_approval": False, "publication_authorised": False,
              "hub_bytes_uploaded": 0, "screen": None}

    def save(status):
        report["status"] = status
        temporary = scratch / "reference-status.tmp"
        temporary.write_bytes(dashboard.adii._json_bytes(report))
        temporary.replace(receipt)

    save("reference_checks_pending")
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        root = Path(work)
        for source, _ in pairs:
            observations.append(dashboard.retrieve(source, root, direct_only=True))
            save("reference_checks_pending")
        try:
            result = inspect(root, pairs, observations)
            if result != inspect(root, pairs, observations):
                raise ValueError("inconsistent reference screen")
        except (OSError, ValueError):
            save("reference_edition_changed_or_unavailable")
            return 1
    report["screen"] = result
    save("reference_edition_screened_only")
    return 0


def main():
    scratch, receipt, identity = dashboard.intake.trusted_dispatch()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip() != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Reference check failed. Inspect the last completed stage.") from None
