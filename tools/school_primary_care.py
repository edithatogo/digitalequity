# SPDX-License-Identifier: Apache-2.0
"""Check Queensland school programme membership and centre identities offline."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.health_atlas_readiness import evaluate
from tools.intervention_history import _write_output, checked_read, digest, document, json_bytes

LOCK = ROOT / "conductor/verification/track-09-20261219/schools/source-lock.json"
LOCK_SHA = "81ad8d8ee3472294bcb865b1d73c804169e510fa536985e90406e05dd0e7013c"
REVIEW = LOCK.with_name("rights-review.json")
REVIEW_SHA = "7a88c2ae57d5af9158e32f1aeafdd6d4892181d160682011833e7fff9d3a05b5"
# Independently extracted programme, region, school, annotation and candidate centre tuples.
REVIEWED_SHA = "c7227ab48347e0699b197a300dfdf5881968ece911fe05b924a9114330b7a594"
CAMPUS_SHA = "f6bf82b9574d763705a410c4926d455f0f3aae0285d5142f773544fccae9f3bc"
DISPOSITIONS_SHA = "f4b12ecb37b1824c8be3180ec5312278d70091ff1ad579e100cdcadffbb845b4"
LAYERS = {"primary": 1033, "junior": 276, "senior": 229, "miscellaneous": 8, "special": 47}
PROGRAMMES = {"GPs in State Schools Program": "secondary",
              "Health Practitioners in Primary Schools Program": "primary"}
NOTE = " (service being provided by a nurse practitioner)"
FNQ = "Far North Queensland"


@dataclass(frozen=True)
class School:
    programme: str
    region: str
    name: str
    nurse_note: bool


@dataclass(frozen=True)
class Site:
    layer: str
    code: str
    name: str
    xy: tuple[float, float]


def key(name):
    """Use only the printed school-type abbreviations and punctuation equivalents."""
    name = name.casefold().replace("–", "-").replace("’", "'")
    for full, short in ((" state high school", " shs"), (" state school", " ss"),
                        (" special school (p-12)", " special school")):
        if name.endswith(full):
            return name.removesuffix(full) + short
    return name


class Roster(HTMLParser):
    """Read the two programme sections and only the participating-school panels."""
    def __init__(self):
        super().__init__()
        self.programme = self.region = self.tag = None
        self.depth = 0
        self.rows = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "div" and (self.depth or (
                attributes.get("role") == "region" and
                attributes.get("aria-labelledby", "").startswith("accordion-link-"))):
            self.depth += 1
        if tag in ("h2", "h5") or (tag == "p" and self.depth):
            self.tag, self.text = tag, []

    def handle_data(self, text):
        if self.tag:
            self.text.append(text)

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            self.depth -= 1
            if not self.depth:
                self.region = None
        if self.tag != tag:
            return
        self.tag = None
        text = " ".join("".join(self.text).replace("\u200b", "").split())
        if tag == "h2":
            self.programme, self.region = PROGRAMMES.get(text), None
        elif tag == "h5":
            self.region = text
        else:
            name = text.removesuffix(NOTE)
            if (not self.programme or not self.region or not name or "(" in key(name)
                    or ")" in key(name)):
                raise ValueError("unknown school, programme, region or provider annotation")
            self.rows.append(School(self.programme, self.region, name, name != text))


def parse_roster(raw):
    parser = Roster()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    rows = parser.rows
    if (not rows or parser.depth or parser.tag
            or len({(r.programme, key(r.name)) for r in rows}) != len(rows)):
        raise ValueError("empty, incomplete or duplicate school membership")
    return rows


def parse_sites(layer, raw):
    root = ET.fromstring(raw)
    ns = "{http://earth.google.com/kml/2.1}"
    if root.tag != ns + "kml":
        raise ValueError("unexpected school KML edition")
    sites = []
    for item in root.iter(ns + "Placemark"):
        name = item.findtext(ns + "name")
        details = item.findtext(ns + "description", "")
        cells = re.findall(r"<tr><td>([^<>]+)</td><td>([^<>]+)</td></tr>", details)
        if not name or not name.strip() or len(cells) != 2 or dict(cells).get("Centre_name") != name:
            raise ValueError("conflicting KML school labels")
        code = dict(cells).get("Centre_code", "")
        # Centre codes include leading zeros and letters. The state system also
        # includes Norfolk Island, outside a mainland Queensland bounding box.
        coordinates, = item.findall(ns + "Point/" + ns + "coordinates")
        lon, lat, height = map(float, (coordinates.text or "").split(","))
        if (not re.fullmatch(r"[A-B0-9][0-9]{3}", code)
                or not (137 < lon < 168 and -30 < lat < -9 and height == 0)):
            raise ValueError("invalid education centre code or KML point")
        sites.append(Site(layer, code, name, (lon, lat)))
    return sites


def campus_family(label):
    # Only a veto. A shared name prefix must never establish a match.
    return re.sub(" p-12 ss$", " ss", label.split(" - ", 1)[0])


def counts(rows):
    return {
        "memberships": len(rows),
        "matched_memberships": sum(code is not None for _, code, _ in rows),
        "matched_centres": len({code for _, code, _ in rows if code is not None}),
        "multiple_candidates": sum(multiple for _, _, multiple in rows),
        "unmatched": sum(code is None and not multiple for _, code, multiple in rows),
        "explicit_nurse_practitioner": sum(r.nurse_note for r, _, _ in rows),
        "provider_unspecified": sum(not r.nurse_note for r, _, _ in rows),
    }


def reconcile(schools, sites):
    by_code = defaultdict(dict)
    families = defaultdict(set)
    exact = defaultdict(set)
    for site in sites:
        layers = by_code[site.code]
        if site.layer in layers or any(s.name != site.name for s in layers.values()):
            raise ValueError("duplicate or inconsistent school centre across layers")
        layers[site.layer] = site
        label = key(site.name)
        exact[label].add(site.code)
        families[campus_family(label)].add(site.code)
    rows, name_only, dispositions = [], [], []
    for school in schools:
        label = key(school.name)
        candidates = sorted(families[campus_family(label)])
        multiple = len(candidates) > 1
        candidate = next(iter(exact[label])) if len(exact[label]) == 1 else None
        identity = [school.programme, school.region, school.name, school.nurse_note]
        name_only.append([*identity, candidate])
        code = None if multiple else candidate
        # Both a disputed campus and an absent match used to hash as null.
        status = "single_centre" if code is not None else "unmatched"
        if multiple:
            status = "multiple_candidates"
        dispositions.append([*identity, status, candidates])
        if code is not None:
            # For repeated candidates, require agreement at the reviewed
            # precision. Never select a point, average sites or infer a clinic.
            axes = zip(*(site.xy for site in by_code[code].values()))
            if any(max(values) - min(values) >= 2e-8 for values in axes):
                raise ValueError("matched education points disagree across layers")
        rows.append((school, code, multiple))
    facts = sorted([r.programme, r.region, r.name, r.nurse_note, code] for r, code, _ in rows)
    return {
        "unique_name_candidates": sum(row[-1] is not None for row in name_only),
        "name_only_sha256": digest(json_bytes(sorted(name_only))),
        "assignments_sha256": digest(json_bytes(facts)),
        "dispositions_sha256": digest(json_bytes(sorted(dispositions))),
        "site_points": sum(map(len, by_code.values())), "reference_centres": len(by_code),
        "all": counts(rows),
        "by_programme": {k: counts([v for v in rows if v[0].programme == k])
                         for k in PROGRAMMES.values()},
        "far_north_queensland_education_region": counts([v for v in rows if v[0].region == FNQ]),
        "gp_count": None, "appointments": None, "clinic_locations_assigned": False,
    }


def verify_matches(result):
    # A clean name match can still have a second campus with its own centre code.
    if (result["name_only_sha256"] != REVIEWED_SHA or result["assignments_sha256"] != CAMPUS_SHA
            or result["dispositions_sha256"] != DISPOSITIONS_SHA):
        raise ValueError("published memberships, candidate identities or campus decisions differ")


def check_release(raw, entries):
    # Funding descriptions corroborate the denominators. Their later update
    # dates cannot refresh the earlier list of participating schools.
    if (b"Last updated 01 April 2026" not in raw["roster"]
            or b"50 Queensland state schools with secondary students" not in raw["secondary_grant"]
            or b"20 state primary schools selected to participate" not in raw["primary_grant"]
            or b"Creative Commons Attribution 4.0 International licence" not in raw["terms"]):
        raise ValueError("unexpected programme date, funding scope or terms")
    data = document(raw["geography"])["result"]
    if any(b"https://qed.qld.gov.au/copyright-statement" not in raw[k]
           for k in ("roster", "primary_grant", "secondary_grant")):
        raise ValueError("programme page lacks the reviewed terms reference")
    urls = [item["url"] for item in data["resources"] if "sites" in item["name"].lower()]
    if (data["license_title"] != "Creative Commons Attribution 4.0"
            or sorted(urls) != sorted(entries[k]["url"] for k in LAYERS)):
        raise ValueError("school geography catalogue differs")
    schools = parse_roster(raw["roster"])
    if (Counter(r.programme for r in schools) != {"secondary": 50, "primary": 20}
            or len({(r.programme, r.region) for r in schools}) != 16):
        raise ValueError("unexpected programme or education region coverage")
    sites = [site for layer in LAYERS for site in parse_sites(layer, raw[layer])]
    if Counter(site.layer for site in sites) != LAYERS:
        raise ValueError("school geography layer count differs")
    result = reconcile(schools, sites)
    verify_matches(result)
    return result


def dossier(lock, review):
    """Require a separate assessment of all ten original editions and their terms."""
    if digest(review) != REVIEW_SHA or digest(json_bytes(lock)) != LOCK_SHA:
        raise ValueError("expected the reviewed rights note and source lock")
    note = document(review)
    sources = lock["sources"]
    if (note["source_lock_sha256"] != LOCK_SHA
            or note["source_sha256"] != {item["id"]: item["sha256"] for item in sources}
            or note["analytical_rights"] != "permitted_for_specified_local_checks"):
        raise ValueError("rights assessment does not cover these sources")
    assessment = {
        "id": "review", "path": REVIEW.name, "url": "local:" + REVIEW.name,
        "bytes": len(review), "sha256": REVIEW_SHA, "reference_period": note["reviewed_utc"],
        "native_support": note["scope"], "attribution": "Local school programme review",
        "rights": {"license": "internal assessment", "local_research_use": "permitted",
                   "terms_source_id": "review", "redistribution": "not_assessed"},
    }
    gates = {k: {"status": "insufficient"} for k in (
        "identity", "currency", "capability", "completeness", "native_geography")}
    gates["analytical_rights"] = {"status": "passed", "evidence_ids": ["review"]}
    return {
        "schema_version": "1.0.0", "candidate_id": "QLD_SCHOOL_PROGRAMMES_2026", "family": "gp",
        "scope": "School programme membership only. GP availability remains unverified.",
        "gates": gates, "source_lock": dict(lock, sources=[*sources, assessment]),
        "data_source_id": "roster",
    }


def inspect(root):
    lock = document(checked_read(LOCK, LOCK_SHA))
    review = checked_read(REVIEW, REVIEW_SHA)
    packet = dossier(lock, review)
    entries = {item["id"]: item for item in lock["sources"]}
    # The atlas verifier requires one root. Stage only the checked bytes and
    # local review in private temporary storage. Keep publisher files untouched.
    with tempfile.TemporaryDirectory() as folder:
        snapshot = Path(folder)
        for source in entries.values():
            original = checked_read(root / source["path"], source["sha256"])
            (snapshot / source["path"]).write_bytes(original)
        (snapshot / REVIEW.name).write_bytes(review)
        decision = evaluate(packet, snapshot)
    if decision["status"] != "blocked" or decision["source_admitted"]:
        raise ValueError("programme membership cannot admit GP facilities")
    # Refuse a source replaced during the dossier check. Parse only these bytes.
    raw = {k: checked_read(root / v["path"], v["sha256"]) for k, v in entries.items()}
    return {
        "schema": "digitalequity.school-programmes.v2", "source_lock_sha256": LOCK_SHA,
        "rights_review_sha256": REVIEW_SHA, "dossier_sha256": digest(json_bytes(packet)),
        "attribution": entries["roster"]["attribution"], "decision": decision,
        "roster_updated": "2026-04-01", "education_site_vintage": 2026,
        "eligible_population": "students at participating schools",
        "release_authorised": False, **check_release(raw, entries),
    }


def run(root, output):
    result = inspect(root)
    _write_output(output, result)
    return {"sha256": digest(json_bytes(result)), "status": result["decision"]["status"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.source_root, args.output), sort_keys=True))
    except (ValueError, OSError, ET.ParseError, KeyError, TypeError) as error:
        parser.error(f"school qualification failed ({type(error).__name__}), check sources and fresh output")
