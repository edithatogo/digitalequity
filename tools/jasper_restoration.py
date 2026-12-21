# SPDX-License-Identifier: Apache-2.0
"""Verify admitted Jasper event summaries and healthcare observations offline."""

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from edition_bytes import read_edition
from source_readiness import strict_json, verify_sources

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "conductor/verification/track-12-20261219/restoration/restoration-lock.json"
LOCK_SHA = "63dcc013f7f37208c27ff035f265fe6d8a27d2d3f8cd4ff31a0797b03e231461"
NUMBER = r"(?<![\d.,+-])([1-9][0-9]{0,2},[0-9]{3}) "
DAY = r"\b([1-9]|[12][0-9]|3[01]) (May|December) ([0-9]{4})\b"


def plan():
    """Only the reviewed PDF, legal code and earlier Landsat comparison window are inputs."""
    lock = strict_json(JsonSnapshot(read_edition(LOCK_PATH, 3609, LOCK_SHA)))
    entry = lock["calendar"]
    prior = read_edition(ROOT / entry["path"], entry["bytes"], entry["sha256"])
    return lock, strict_json(JsonSnapshot(prior))


def block(page, bounds):
    """Sort one reviewed box by printed lines. Origins use points from the top left."""
    if (float(page.get("width")), float(page.get("height"))) != (595.276, 841.89):
        raise ValueError("unreviewed QRA page dimensions")
    left, top, right, bottom = bounds
    words = {}
    for word in page.findall(".//{*}word"):
        x, y = float(word.get("xMin")), float(word.get("yMin"))
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("nonfinite text origin")
        if left <= x < right and top <= y < bottom:
            if not word.text or (y, x) in words:
                raise ValueError("ambiguous text in QRA box")
            words[y, x] = word.text
    if not words:
        raise ValueError("missing QRA box")
    # Mixed bold and regular type can shift a word by a fraction of a point.
    # The selected lines are at least nine points apart.
    lines = []
    for y, x in sorted(words):
        if not lines or y - lines[-1][0] > 3:
            lines.append((y, []))
        lines[-1][1].append((x, words[y, x]))
    text = " ".join(t for _, row in lines for _, t in sorted(row))
    return " ".join(text.split())


def check_passages(parts, expected):
    if hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError("text, column or qualifier differs from the reviewed passages")


def decode(pdf, *options):
    # The same checked bytes go to the decoder. No filenames or external URLs are passed to it.
    result = subprocess.run(
        ["pdftotext", *options, "-", "-"],
        input=pdf,
        capture_output=True,
        timeout=40,
        check=True,
    )
    if set(result.stderr.splitlines()) - {b"Syntax Warning: Invalid Font Weight"}:
        raise ValueError("unexpected diagnostic from the PDF reader")
    return result.stdout


def extract(pdf, lock):
    contents = decode(pdf, "-bbox", "-f", "2", "-l", "62")
    pages = ET.fromstring(contents).findall(".//{*}page")
    if len(pages) != 61:
        raise ValueError("incomplete QRA page range")
    parts = {k: block(pages[p - 2], box) for k, (p, *box) in lock["boxes"].items()}
    check_passages(parts, lock["passages_sha256"])
    return parts


def one(pattern, text):
    hits = re.findall(pattern, text)
    if len(hits) != 1:
        raise ValueError("missing or ambiguous observation or scope")
    return hits[0]


def day(text, prefix=""):
    d, month, y = one(prefix + DAY, text)
    return date(int(y), {"May": 5, "December": 12}[month], int(d))


def count(text, unit, prefix=""):
    return int(one(prefix + NUMBER + unit + r"\b", text).replace(",", ""))


def landsat_comparison_window(protocol, landfall, by):
    event = protocol["event_local_inclusive"]
    base = protocol["comparison_local_inclusive"]
    start, stop = map(date.fromisoformat, event)
    earlier, end = map(date.fromisoformat, base)
    if (
        protocol["source_id"] != "DEA_WATER_LANDSAT"
        or protocol["timezone"] != "Australia/Brisbane"
        or not earlier <= end < start <= landfall <= stop
        or type(protocol["offset_days"]) is not int
        or (start - earlier).days != protocol["offset_days"]
        or stop - start != end - earlier
    ):
        raise ValueError("unexpected calendar or landfall outside the frozen event")
    return {
        "timezone": protocol["timezone"],
        "comparison_local_inclusive": base,
        "event_local_inclusive": event,
        "landfall_date": landfall.isoformat(),
        "supply_bound_after_event_window": by > stop,
        "comparison_outages": None,
    }


def summarise(parts, protocol):
    """Keep distinct cohorts, units and cumulative milestones without creating a site history."""
    one(r"\bDraft\b", parts["edition"])
    one(r"CC BY\)? 4\.0 International", parts["rights"])
    one(r"\bpeak outage\b", parts["impact"])
    one(r"\bJasper\b", parts["panel_heading"])
    one(r"\bJasper\b", parts["stages"])
    one(r"\bfollowing week\b", parts["stages"])
    one(r"\ball customers via network or generation\b", parts["restoration"])
    landfall = day(parts["landfall"])
    by = day(parts["restoration"], r"\bby ")
    panel_date = day(parts["panel_date"])
    if not landfall <= by <= panel_date:
        raise ValueError("inconsistent impact and report dates")
    mobile = count(parts["mobile"], "mobile users", r"\bup to ")
    if mobile != count(parts["impact"], "mobile users"):
        raise ValueError("mobile user reports disagree")
    return {
        "scope": "Jasper event summary in a QRA consultation draft, no local allocation",
        "landsat_comparison_window": landsat_comparison_window(protocol, landfall, by),
        "mobile_users_offline_upper_bound": mobile,
        "electricity_customers_at_peak": count(parts["impact"], "customers"),
        "electricity_customers_during_cyclone": count(parts["stages"], "customers"),
        "additional_flood_customers_following_week": count(parts["stages"], "impacted", r"\bfurther "),
        "approx_households_without_power": count(parts["households"], "households", r"\bApproximately "),
        "infographic": {
            "as_of": panel_date.isoformat(),
            "homes_without_power": count(parts["homes"], "homes"),
            "people_losing_mobile_access": count(parts["people"], "people"),
        },
        "power_supply": {
            "reported_within_days": int(one(r"\bwithin ([1-9][0-9]*) days\b", parts["restoration"])),
            "reported_by": by.isoformat(),
            "method": "network_or_generation",
            "cohort": "all affected electricity customers as reported",
            "reported_interval_start": None,
            "duration_hours": None,
            "grid_restored_at": None,
        },
        "unique_electricity_customers": None,
        "population_denominator": None,
        "site_link": None,
        "provider_outage": None,
        "telecom_restored_at": None,
        "power_or_backhaul_dependency": None,
        "scenario_validation_eligible": False,
        "validation_gaps": [
            "Provider interval, time zone and network scope",
            "Verified asset identity and observation coverage",
            "Supported population and restoration history",
        ],
        "person_hours": None,
        "reliability": None,
        "causal_effect": None,
    }


def replay(root):
    lock, protocol = plan()
    verify_sources(lock, root)
    qra = next(s for s in lock["sources"] if s["id"] == "qra")
    pdf = read_edition(root / qra["path"], qra["bytes"], qra["sha256"])
    facts = summarise(extract(pdf, lock), protocol)
    return {
        "lock_sha256": LOCK_SHA,
        "pdf_sha256": qra["sha256"],
        "calendar_sha256": lock["calendar"]["sha256"],
        "attribution": qra["attribution"],
        "licence": "CC BY 4.0 International. Selected and summarised by this project.",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "evidence": facts,
    }


HEALTH_LOCK_PATH = ROOT / "conductor/verification/track-12-20261220/health-source-lock.json"
HEALTH_LOCK_SHA = "2e457a29419bce9b13b089aabc730325c779d34315903891b140107df6521d62"


def healthcare_source_lock():
    """Read the reviewed source lock for the public TCHHS annual report."""
    return strict_json(JsonSnapshot(read_edition(
        HEALTH_LOCK_PATH, 2957, HEALTH_LOCK_SHA
    )))


def summarise_health(parts):
    """Keep facility damage, temporary care and an unanchored programme claim separate."""
    if set(parts) != {"rights", "service", "delivery", "asset"}:
        raise ValueError("incomplete or unreviewed healthcare passages")
    one(r"CC BY\)? 4\.0 International", parts["rights"])
    for pattern in (
        r"\bJasper\b", r"\bWujal Wujal Primary Health Care Centre \(PHCC\)",
        r"\buninhabitable\b", r"\btemporary modular clinic\b",
    ):
        one(pattern, parts["service"])
    one(r"\byear ending 30 June 2024\b", parts["delivery"])
    one(r"\bDecember 2023\b", parts["delivery"])
    reported_days = int(one(
        r"\bopening a temporary health facility within ([1-9][0-9]*) days\b",
        parts["delivery"],
    ))
    assessment_day, assessment_year = one(
        r"\bQBuild report dated ([0-9]{1,2}) February ([0-9]{4})\b", parts["asset"]
    )
    assessment = date(int(assessment_year), 2, int(assessment_day))
    if not date(2023, 12, 1) <= assessment <= date(2024, 6, 30):
        raise ValueError("assessment document outside reviewed reporting period")
    one(r"\bhealth care asset is currently suitable for use as a storage facility\b",
        parts["asset"])
    return {
        "scope": "Named Wujal Wujal healthcare service; original and temporary assets differ",
        "provider": "Torres and Cape Hospital and Health Service",
        "evidence_class": "reported_observations",
        "timezone": None,
        "calendar_context": "Queensland local dates; source timezone unstated",
        "asset_ids": None,
        "original_asset": {
            "clinical_use": "reported_uninhabitable",
            "event_context_month": "2023-12",
            "reported_suitability": "storage",
            "suitability_observed_at": None,
            "clinical_restoration_at": None,
        },
        "referenced_assessment": {
            "document_date": assessment.isoformat(),
            "original_bytes_admitted": False,
        },
        "temporary_service": {
            "care_delivery_reported": True,
            "reporting_period_end": "2024-06-30",
            "time_basis": "annual_report_period_not_first_service_timestamp",
            "first_service_at": None,
            "permanent_restoration_at": None,
            "service_specific_capacity": None,
        },
        "programme_claim": {
            "reported_within_days": reported_days,
            "clock_origin": None,
        },
        "population_support": None,
        "travel_support": None,
        "empirical_validation_eligible": False,
        "unsupported_metrics": dict.fromkeys((
            "interruption_hours", "healthcare_accessibility_loss", "person_hours",
            "recovery_rate", "redundancy", "regional_resilience",
            "telecom_restoration_at", "network_reliability",
        )),
    }


def replay_health(root):
    """Reuse checked editions and the existing PDF reader, without QRA inputs."""
    lock = healthcare_source_lock()
    verified = verify_sources(lock, root)
    source = next(item for item in lock["sources"] if item["id"] == "tchhs")
    raw = read_edition(root / source["path"], source["bytes"], source["sha256"])
    parts = {}
    for name, page in lock["pages"].items():
        content = decode(raw, "-layout", "-f", str(page), "-l", str(page))
        if content.count(b"\f") != 1:
            raise ValueError("incomplete healthcare PDF page")
        parts[name] = " ".join(content.decode("utf-8").split())
    return {
        "mode": "jasper_healthcare_source_check",
        "lock_sha256": HEALTH_LOCK_SHA,
        "sources": verified,
        "attribution": source["attribution"],
        "licence": source["rights"]["license"],
        "evidence": summarise_health(parts),
    }


DISPOSITION_LOCK_PATH = ROOT / "conductor/verification/track-12-20261221/asset-disposition-lock.json"
DISPOSITION_LOCK_SHA = "b6d8fa306015efe0ea94d01f0e5cc582e56045fc7644570cabd64cd4b82240fd"


def disposition_plan():
    """Keep the later asset edition separate from the earlier care report."""
    return strict_json(JsonSnapshot(read_edition(
        DISPOSITION_LOCK_PATH, 2326, DISPOSITION_LOCK_SHA
    )))


def summarise_health_disposition(parts):
    """A reported notice and accounting disposition do not date service recovery."""
    if set(parts) != {"rights", "submission", "period", "asset"}:
        raise ValueError("incomplete or unreviewed asset-disposition passages")
    one(r"CC BY\)? 4\.0 International", parts["rights"])
    one(r"\b2 September 2025\b", parts["submission"])
    one(r"\bFor the year ending 30 June 2025\b", parts["period"])
    asset = parts["asset"]
    one(r"\bIn December 2023, Tropical Cyclone Jasper and subsequent flooding "
        r"caused significant damage to all nine built assets located in Wujal Wujal\b", asset)
    day_number, year = one(
        r"\bOn the ([0-9]{1,2}) May ([0-9]{4}) Wujal Wujal Aboriginal Shire Council "
        r"\(WWASC\) formally advised TCHHS\b", asset,
    )
    notice = date(int(year), 5, int(day_number))
    if not date(2024, 7, 1) <= notice <= date(2025, 6, 30):
        raise ValueError("notice outside the reviewed reporting period")
    reference = one(r"\bit had re-zoned the PHCC and housing land lot (SP[0-9]{6}) "
                    r"as an Environmental Management Area\b", asset)
    one(r"\bTCHHS is no longer permitted to rebuild on this site\b", asset)
    one(r"\bthe remaining carrying values of the associated assets were written-off in full\b", asset)
    helipad_reference = one(r"\bThe Helipad located on lot (SP[0-9]{6}) remains in operational use\b", asset)
    if reference != helipad_reference:
        raise ValueError("reported site references disagree; no spatial match is inferred")
    return {
        "scope": "Reported Wujal Wujal PHCC and housing site disposition; separate helipad exception",
        "evidence_class": "reported_asset_disposition",
        "document_submission_date": "2025-09-02",
        "reporting_period_end": "2025-06-30",
        "timezone": None,
        "damaged_built_assets_reported": 9,
        "damage_context_month": "2023-12",
        "site_reference_as_printed": reference,
        "resolved_cadastral_identity": None,
        "asset_ids": None,
        "council_notice": {
            "reported_communication_date": notice.isoformat(),
            "rezoning_effective_date": None,
            "original_instrument_admitted": False,
        },
        "rebuilding_reported_not_permitted": True,
        "accounting": {
            "associated_remaining_carrying_values_written_off": True,
            "written_off_asset_count": None,
            "write_off_date": None,
        },
        "helipad": {
            "reported_in_operational_use": True,
            "observed_at": None,
            "continuous_availability": None,
            "clinical_capacity": None,
        },
        "clinical_restoration_at": None,
        "population_support": None,
        "travel_support": None,
        "empirical_validation_eligible": False,
        "unsupported_metrics": dict.fromkeys((
            "interruption_hours", "healthcare_accessibility_loss", "person_hours",
            "recovery_rate", "redundancy", "regional_resilience",
            "telecom_restoration_at", "network_reliability",
        )),
    }


def replay_health_disposition(root):
    """Read the locked later report through the existing offline source checks."""
    lock = disposition_plan()
    verified = verify_sources(lock, root)
    source = next(item for item in lock["sources"] if item["id"] == "tchhs2025")
    raw = read_edition(root / source["path"], source["bytes"], source["sha256"])
    parts = {}
    for name, page in lock["pages"].items():
        content = decode(raw, "-layout", "-f", str(page), "-l", str(page))
        if content.count(b"\f") != 1:
            raise ValueError("incomplete asset-disposition PDF page")
        parts[name] = " ".join(content.decode("utf-8").split())
    check_passages(parts, lock["passages_sha256"])
    return {
        "mode": "jasper_healthcare_asset_disposition_check",
        "lock_sha256": DISPOSITION_LOCK_SHA,
        "sources": verified,
        "attribution": source["attribution"],
        "licence": source["rights"]["license"],
        "evidence": summarise_health_disposition(parts),
    }



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--health-recovery", action="store_true",
                      help="Check the admitted healthcare report; no outage-duration inference")
    mode.add_argument("--health-disposition", action="store_true",
                      help="Check the later asset report; no clinical-restoration inference")
    args = parser.parse_args()
    try:
        replay_mode = (replay_health_disposition if args.health_disposition else
                       replay_health if args.health_recovery else replay)
        print(json.dumps(replay_mode(args.source_root), indent=2, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
