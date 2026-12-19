# SPDX-License-Identifier: Apache-2.0
"""Keep Palmerston Highway closure, construction, reopening and completion reports separate."""

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jasper_road_window import Text
from qld_snapshots import HERE, JsonSnapshot, inventory, snapshot, strict_json

LOCK = "ce7d3f8b31df39dff57f7c950b928c10818e7f70635a91f1fc308b437ed51f2a"
PUBLISHED = {
    "99398": "2023-12-22",
    "99437": "2024-01-03",
    "99463": "2024-01-10",
    "99525": "2024-01-20",
    "99681": "2024-02-09",
    "qra-case": "2024-02-12",
    "105163": "2026-05-27",
}
AEST = timezone(timedelta(hours=10))
ROAD = "Palmerston Highway"
LIMITS = r"Crawford’?s Lookout and Junction Road"


def statement(raw, identity):
    parts = re.findall(rb'<script type="application/ld\+json">(.*?)</script>', raw, re.DOTALL)
    if len(parts) != 1:
        raise ValueError("one State statement required")
    article = strict_json(JsonSnapshot(parts[0]))
    issued = datetime.fromisoformat(article["datePublished"])
    if (article["@type"] != "NewsArticle" or article["mainEntityOfPage"] != "/statements/" + identity
            or any(article[k]["name"] != "The State of Queensland" for k in ("author", "publisher"))
            or issued.utcoffset() != timedelta(0)
            or issued.astimezone(AEST).date().isoformat() != PUBLISHED[identity]):
        raise ValueError("wrong publisher, statement or local date")
    return Text(article["articleBody"].encode()).body()


def case_text(raw):
    # QRA also uses body fields for its footer and general navigation.
    main = re.findall(rb'<main role="main">(.*?)</main>', raw, re.DOTALL)
    if len(main) != 1:
        raise ValueError("one QRA main element required")

    def field(name):
        selector = rb'<div class="[^"]*\bfield--name-' + name + rb'\b[^"]*">(.*?)</div>'
        matches = re.findall(selector, main[0], re.DOTALL)
        if len(matches) != 1:
            raise ValueError("ambiguous QRA case")
        return Text(matches[0]).body()

    if field(b"node-post-date") != "12 February 2024":
        raise ValueError("wrong case date")
    return field(b"body")


def screen(text):
    """These phrases are guards for individually reviewed, byte-locked editions only."""
    patterns = {
        "99398": [r"19 kms of road remain closed on the " + ROAD],
        "99437": [r"reopening 19kms along the " + ROAD, ROAD + r" remains closed"],
        "99463": [r"temporary single lane on the " + ROAD + r" began this week, between " + LIMITS,
                  r"open to traffic in mid-February"],
        "99525": [ROAD + r" single-lane construction.{0,65}reopening expected mid-February",
                  ROAD + r" between " + LIMITS],
        "99681": [ROAD + r".{0,115}will reopen tomorrow Saturday 10 February", r"temporary track single lane between " + LIMITS,
                  r"Construction of the single lane section began on 8 January 2024"],
        "qra-case": [r"inside five weeks after a 16-kilometre section.{0,26}was buried",
                     r"Jasper, the section of " + ROAD + r" between " + LIMITS
                     + r" became impassable", r"single lane section on the " + ROAD
                     + r" reopened Saturday 10 February 2024", r"single lane is open to all traffic, including "
                     + r"heavy vehicles, it remains a temporary fix"],
        "105163": [r"Reconstruction works have been completed on the " + ROAD,
                   r"restored the route to full pre-disaster function.{0,60}ex-Tropical Cyclone Jasper"],
    }
    if set(text) != set(patterns):
        raise ValueError("incomplete or unexpected Palmerston reports")
    for key, checks in patterns.items():
        if not all(re.search(pattern, text[key]) for pattern in checks):
            raise ValueError("reviewed report scope changed at " + key)
    closure = [PUBLISHED[k] for k in ("99398", "99437")]
    works = date(2024, 1, 8)
    opening = date(2024, 2, 10)
    return {
        "incident": "ex-Tropical Cyclone Jasper",
        "corridor": ROAD,
        "closed_publications": closure,
        "sections_km": {"reported_closed": 19, "described_as_buried": 16},
        "temporary_limits": "Crawford’s Lookout to Junction Road",
        "construction_start": works.isoformat(),
        "construction_to_open_days": (opening - works).days,
        "forecast_publications": [PUBLISHED[k] for k in ("99463", "99525", "99681")],
        "temporary_open": opening.isoformat(),
        "temporary_status": "Single lane open to all traffic including heavy vehicles",
        "observed_opening_report": PUBLISHED["qra-case"],
        "publication_to_open_days": [(opening - date.fromisoformat(day)).days for day in closure],
        "route_function_report": PUBLISHED["105163"],
        "evidence_groups": 1,
        "unresolved": dict.fromkeys((
            "stable_event_id", "common_chainages", "closure_onset", "uninterrupted_closure",
            "qra_five_week_clock_start",
            "first_access", "full_restoration_date", "duration_hours", "lost_person_hours",
            "lost_vehicle_km", "network_reliability",
        )),
    }


def audit(root):
    _, by_id = inventory(root, "palmerston", LOCK, HERE / "palmerston")
    reports = {}
    for key in PUBLISHED:
        raw = snapshot(root, by_id[key])
        reports[key] = case_text(raw) if key == "qra-case" else statement(raw, key)
    return {"inventory_sha256": LOCK, **screen(reports)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(args.source_root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
