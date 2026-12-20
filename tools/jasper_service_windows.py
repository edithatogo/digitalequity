# SPDX-License-Identifier: Apache-2.0
"""Check reported Jasper fixed and mobile milestones without estimating downtime."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from source_readiness import strict_json, verify_sources

LOCK = (
    Path(__file__).resolve().parents[1]
    / "conductor/verification/track-12-20261219/service-windows/source-lock.json"
)
LOCK_SHA = "d94123053b666cd1f53441fbbd1385fa6ba71a2f9cbe89445da2a183cbca41eb"
MONTHS = {"December": 12, "March": 3, "May": 5}


def require(condition):
    if not condition:
        raise ValueError("unmatched Jasper service evidence")


def checked(path, size, digest):
    require(not path.is_symlink() and path.is_file() and 0 < size <= 64 * 1024 * 1024)
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest)
    return raw


def select(raw, spans):
    pages = raw.decode().split("\f")
    require(pages.pop() == "" and len(pages) == max(item[0] for item in spans.values()))
    parts = {}
    for role, (number, first, stop) in spans.items():
        require(1 <= number <= len(pages))
        words = unicodedata.normalize("NFKC", pages[number - 1]).split()
        require(0 <= first < stop <= len(words))
        parts[role] = " ".join(words[first:stop])
    return parts


def check_parts(parts, expected):
    # Keep the surrounding qualifications bound to each role, without copying prose into Git.
    require(hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest() == expected)


def extract(root, lock):
    require(root.is_dir() and not root.is_symlink())
    verify_sources(lock, root)
    sources = {row["id"]: row for row in lock["sources"]}
    parts = {}
    for key, spans in lock["spans"].items():
        row = sources[key]
        pdf = checked(root / row["path"], row["bytes"], row["sha256"])
        last = str(max(x[0] for x in spans.values()))
        result = subprocess.run(
            ["pdftotext", "-raw", "-l", last, "-", "-"],
            input=pdf,
            capture_output=True,
            timeout=40,
            check=True,
        )
        require(not result.stderr and not parts.keys() & spans.keys())
        parts.update(select(result.stdout, spans))
    check_parts(parts, lock["passages_sha256"])
    return parts


def one(pattern, text):
    found = re.findall(pattern, text)
    require(len(found) == 1)
    return found[0]


def month(text):
    name, year = one(r"\b(December|March|May) *(\d{4})\b", text)
    return f"{year}-{MONTHS[name]:02}"


def same_service(parts):
    """Compare names inside the reviewed excerpts. Do not assign external asset IDs."""
    operator = parts["provider"].split()[0]
    require(one(r"\bfrom (\w+) and\b", parts["support"]) == operator)
    for key in ("alternate_cell", "other_cell", "switch"):
        require(operator in parts[key].split())
    labels = ("prior_radio", "service", "radio", "backup", "generator", "mobile_loss", "mobile_return")
    require(len({one(r"\b(?:Mt|Mount) ([A-Z][a-z]+)\b", parts[key]) for key in labels}) == 1)
    # Compare the named cable-break locality and the service area separately.
    vicinity = parts["fixed_loss"].split()[0]
    for key in ("cable", "inspection"):
        require(one(r"\bnear ([A-Z][a-z]+)\b", parts[key]) == vicinity)
    require(
        len({tuple(parts[k].rstrip(".").split()[-2:]) for k in ("provider", "fixed_loss", "cable")}) == 1
    )
    return operator


def adjudicate(parts):
    """Interpret only the pinned source edition, at the precision the study supplies."""
    operator = same_service(parts)
    event_month = month(parts["flood"])
    day = int(one(r"\b(\d{1,2})th\b", parts["flood"]))
    flood = date.fromisoformat(f"{event_month}-{day:02}")
    repair, visit, issue = map(month, (parts["temporary_repair"], parts["fieldwork"], parts["issue"]))
    require(month(parts["prior_issue"]) == event_month < repair < visit < issue)
    require(month(parts["repair_check"]) == repair and "temporarily" in parts["temporary_repair"].split())
    require(one(r"\b(\d{4})\b", parts["inspection"]) == visit[:4] and "ADSL" in parts["inspection"])
    require(month(parts["mobile_return"]) == visit and "3G/4G" in parts["mobile_return"])
    switch = parts["switch"]
    switch_day = int(one(r"\b(\d+)th\b", switch))
    require(switch_day == day and {"ABC", "4G", "3G"} <= set(switch.split()))
    basis = {
        "prior_licence": "CC BY 4.0",
        "licence": "CC BY 4.0",
        "breach": "fibre",
        "intermittent": "outages",
        "satellite": "Starlink",
        "withdrawal": "re-activated",
        "relay": "microwave",
        "support": "Australian Research Council",
        "generator": "generator",
        "alternate_cell": "temporary",
        "other_cell": "destroyed",
        "mobile_loss": "dropped",
    }
    require(all(term in parts[role] for role, term in basis.items()))
    require({"small", "cell"} <= set(parts["other_cell"].split()))
    require(one(r"\bafter (\w+) days\b", parts["mobile_loss"]) == "two")
    for role in ("fixed_loss", "battery"):
        require(one(r"\babout (\w+) days\b", parts[role]) == "two")

    # A shared flood reference does not establish a shared outage clock.
    unknown = {
        "outage_start": None,
        "first_return": None,
        "permanent_restoration": None,
        "duration_hours": None,
        "continuous_service": None,
        "provider_asset_id": None,
    }
    return {
        "published_month": issue,
        "fieldwork_month": visit,
        "reported_flood_date": flood.isoformat(),
        "reported_operator_and_study_funder": operator,
        "arc_centre_grant": one(r"\bCE\d{9}\b", parts["support"]),
        "prior_report_use": "radio_context_only",
        "fixed": {
            "approx_days_after_flood": 2,
            "approximation_basis": "fibre_break",
            "temporary_fibre_repair_month": repair,
            "rejoined_cable_seen_month": visit,
            "phone_and_adsl_reported_month": visit,
            **unknown,
        },
        "mobile": {
            "four_g_notice_basis": "press_cited_by_update",
            "four_g_reported_day_of_month": switch_day,
            "four_g_reported_clock": one(r"\b((?:[1-9]|1[012])pm)\b", switch),
            "four_g_switch_at": None,
            "timezone": None,
            "three_g_fallback_reported": True,
            "approx_days_after_flood": 2,
            "approximation_basis": "battery_depletion",
            "function_reported_month": month(parts["mobile_return"]),
            "intermittent_loss_reported": True,
            "separate_small_cell_loss": True,
            **unknown,
        },
        "excluded_as_restoration_times": [
            "generator_refuelling",
            "satellite_wifi",
            "temporary_cell_withdrawal",
            "relay_repair",
        ],
        "independent_press_confirmation": False,
        "independent_provider_verification": False,
        "scenario_validation_eligible": False,
        "dependency": None,
        "exposure": None,
        "person_hours": None,
        "reliability": None,
        "causal_effect": None,
        "release_authorised": False,
    }


def plan():
    return strict_json(JsonSnapshot(checked(LOCK, 3834, LOCK_SHA)))


def replay(root):
    lock = plan()
    return {
        "schema": "digitalequity.jasper-service-windows.v1",
        "source_lock_sha256": LOCK_SHA,
        "source_credits": [s["attribution"] for s in lock["sources"] if s["id"] in lock["spans"]],
        "licence": "https://creativecommons.org/licenses/by/4.0/",
        "scope": "Local technical summary of one study series. No provider incident log.",
        "evidence": adjudicate(extract(root, lock)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, TypeError, KeyError, IndexError, subprocess.SubprocessError):
        parser.error("check the locked service reports, terms and qualified Poppler version")
