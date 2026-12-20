# SPDX-License-Identifier: Apache-2.0
"""Reconcile the two Jasper closure reports with the controlled reopening, offline."""

import argparse
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fnq_traffic import notice_date
from qld_snapshots import HERE, inventory, snapshot

LOCK = "1cc563945c4045a729f0bfff1b6e116178db484f6751fb095a00cf1ee465affb"
PUBLISHED = {
    "99398": "2023-12-22", "99437": "2024-01-03",
    "99463": "2024-01-10", "99525": "2024-01-20",
}
LIMITS = r"\bBuchans? Point and Oak Beach\b"


class Text(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.parts = []
        self.feed(raw.decode("utf-8"))
        self.close()

    def handle_data(self, data):
        # Keep embedded article metadata out of the body checks.
        if self.cdata_elem is None:
            self.parts.append(data)

    def body(self):
        return " ".join(" ".join(self.parts).split())


def screen(reports):
    """Edition-specific checks, only for these reviewed positive statements."""
    patterns = {
        "99398": [r"\b27 kms of road remain closed\b.{0,60}" + LIMITS],
        "99437": [LIMITS + r" remains closed\b"],
        "99463": [r"\bwill reopen between Ellis Beach and Port Douglas\b.{0,28}"
                  r"\b20 January 2024 at 8 am\b"],
        "99525": [LIMITS + r" has reopened\b", r"\bsingle-lane\b.{0,70}\btraffic control\b"],
        "case": [r"\b19 March 2024\b", r"\b27-kilometre section\b.{0,46}" + LIMITS,
                 LIMITS + r" reopened\b.{0,36}\bon 20 January 2024\b",
                 r"\bsingle-lane\b.{0,70}\btraffic control\b"],
    }
    if reports.keys() != patterns.keys():
        raise ValueError("incomplete or unreviewed road evidence")
    for key, required in patterns.items():
        if not all(re.search(pattern, reports[key], re.IGNORECASE) for pattern in required):
            raise ValueError(f"changed road evidence for {key}")

    # The retrospective explicitly dates the event. The other dates are the
    # release dates of status reports, never an onset or duration observation.
    closed = [PUBLISHED["99398"], PUBLISHED["99437"]]
    reopened = date.fromisoformat(PUBLISHED["99525"])
    return {
        "named_limits": "Captain Cook Highway, Buchan Point to Oak Beach",
        "reported_closed_km": 27,
        "closed_reports_aest": closed,
        "forecast_not_observation": "99463",
        "reopened_under_controls_aest": reopened.isoformat(),
        "report_date_gaps_days": [(reopened - date.fromisoformat(d)).days for d in closed],
        "official_evidence_groups": 1,
        "unknown": dict.fromkeys((
            "onset", "continuous_closure", "reopening_minute", "full_restoration",
            "duration_hours", "event_id", "road_chainage", "traffic_segment_ids",
            "lost_vehicle_km", "site_outages", "people_affected",
        )),
    }


def replay(root):
    # The plan is separately inspected on page 14. Its identity and the rights
    # documents are verified here, without counting another event or series.
    _, entries = inventory(root, "source", LOCK, folder=HERE / "road-window")
    records = {key: snapshot(root, entries[key]) for key in (*PUBLISHED, "case")}
    if {key: notice_date(records[key], key) for key in PUBLISHED} != PUBLISHED:
        raise ValueError("unreviewed notice date")
    return screen({key: Text(data).body() for key, data in records.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), indent=2, sort_keys=True))
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))
