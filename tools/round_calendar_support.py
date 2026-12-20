# SPDX-License-Identifier: Apache-2.0
"""Which HPF50 financial years predate activation of a funded MBSP round?

The conditional event is activation under that round, including a funded upgrade.
A historical service observation selects the reviewed records only. It cannot
time the activation or prove that the observed service came from this asset.
"""

import argparse
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import intervention_history as history
from tools import source_readiness, study_calendar
from tools.health_descriptive import FNQ

VERIFICATION = ROOT / "conductor/verification"
LOCK = VERIFICATION / "track-11-20261219/round-calendar/source-lock.json"
LOCK_SHA = "39033c52e0e953dc2f0d5a284d15251f519e80311cf7e8cda3546768a00672d6"
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def require(condition):
    if not condition:
        raise ValueError("round or calendar evidence requires requalification")


def activations(budget, annual):
    """Read national first activations only, retaining partial dates as months."""

    def reported(text, subject):
        matches = re.findall(
            r"\bThe first " + subject + r" was activated (?:in |on (\d+) )([A-Z][a-z]+) (\d{4})\.", text
        )
        require(len(matches) == 1)
        day, name, year = matches[0]
        month = MONTHS.index(name) + 1
        return date(int(year), month, int(day)).isoformat() if day else f"{year}-{month:02}"

    result = {f"Round {n}": reported(budget, f"round {n} base station") for n in (1, 2)}
    result["Round 3"] = reported(annual, "base station under the Priority Locations round")
    return result


def chronology(root, lock):
    source_readiness.verify_sources(lock, root)
    docs = {item["id"]: item for item in lock["sources"]}

    def page(key):
        doc = docs[key]
        number = str(lock["physical_pages"][key])
        pdf = history.checked_read(root / doc["path"], doc["sha256"])
        run = subprocess.run(
            ["pdftotext", "-raw", "-f", number, "-l", number, "-", "-"],
            input=pdf,
            capture_output=True,
            check=True,
            timeout=20,
        )
        text = " ".join(run.stdout.decode().split())
        require(not run.stderr and "Mobile Black Spot Program" in text)
        return text

    first = activations(page("budget"), page("annual"))
    require(history.digest(history.json_bytes(first)) == lock["reviewed_activation_sha256"])
    return first


def by_round(rows, assets):
    """Condition on the same positive exact matches as the reviewed calendar."""
    regional = {a["MBSP_ID"]: a for a in assets if a["State"] == "QLD" and a["LGA"] in history.FNQ_LGAS}
    require(len({a["MBSP_ID"] for a in assets}) == len(assets))
    require(len({(r["round_name"], r["location"]) for r in rows}) == len(rows))
    counts = Counter()
    for row in rows:
        site = row["regional_site"]
        if row["identity"] != "regional":
            require(site is None)
            continue
        require(site in regional)
        asset = regional[site]
        require(
            (asset["Round"], asset["Location"], asset["Grantee"])
            == (row["round_name"], row["location"], row["carrier"])
        )
        if row["status"] == "operational":
            require(row["operating_before"] == "2019-07-01")
            counts[asset["Round"]] += 1
        else:
            require(row["status"] in ("not operational", "not tested") and row["operating_before"] is None)
    return dict(sorted(counts.items()))


def screen(counts, first, years):
    """Each site can recur in the candidate-year diagnostic, but only once per year."""
    require(counts and counts.keys() <= first.keys() and years and years == sorted(set(years)))
    for key, n in counts.items():
        require(type(n) is int and n > 0)
        when = first[key]
        require(
            isinstance(when, str) and re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])(?:-[0-9]{2})?", when)
        )
        if len(when) == 10:
            date.fromisoformat(when)
    total = sum(counts.values())
    by_year = {}
    always = set(counts)
    for year in years:
        start = int(year[:4])
        require(study_calendar.financial_year(start) == year)
        # July with unknown day might include July 1. Keep the full precision
        # for the within-year check without assigning any day to a monthly date.
        excluded = sorted(k for k in counts if first[k][:7] >= f"{start + 1}-07")
        partial = [k for k in counts if k not in excluded and first[k] > f"{start}-07-01"]
        always.intersection_update(excluded)
        ruled = sum(counts[k] for k in excluded)
        by_year[year] = {
            "ruled_out_rounds": excluded,
            "ruled_out": ruled,
            "not_ruled_out": total - ruled,
            "partial_year_only": sum(counts[k] for k in partial),
        }
    return {
        "by_year": by_year,
        "distinct_sites": total,
        "tested_site_years": total * len(years),
        "ruled_out_site_years": sum(r["ruled_out"] for r in by_year.values()),
        "partial_only_site_years": sum(r["partial_year_only"] for r in by_year.values()),
        "sites_ruled_out_for_all_years": sum(counts[k] for k in always),
    }


def calendars(study, rows):
    """Recheck the six SA3 count calendars separately from the site population."""
    summary = study["count_calendar_by_release"]["HPF50"]
    years = summary["years"]
    require(summary["asgs"] == "2016" and summary["assigned_cohort"] is None)
    require(
        (study["required_pre"], study["required_post_including_onset"])
        == (study_calendar.MIN_PRE, study_calendar.MIN_POST)
    )
    require(len(rows) == summary["area_years"] == summary["observed_counts"] == len(FNQ) * len(years) == 36)
    require({(r["code"], r["year"]) for r in rows} == set(product(FNQ, years)))
    require(
        all(
            r["asgs"] == "2016" and r["edition"] == "HPF50" and type(r["count"]) is int and r["count"] >= 0
            for r in rows
        )
    )
    supported = {}
    # The entire release ends before June 2019. Re-enumerate without any
    # service-observation bound on the alternative deployment question.
    end = date(int(years[-1][:4]) + 1, 7, 1)
    for n, key in enumerate(("zero_anticipation", "one_year_anticipation")):
        values = study_calendar.calendar(years, end, n)["with_production_period_support"]
        require(values == summary[key])
        supported[key] = values
    return supported


def replay(timing, chronology_root, verification):
    require(
        all(
            p.is_dir() and not p.is_symlink()
            for p in (timing, timing / "fnq", chronology_root, verification)
        )
    )

    def read(path, sha):
        return history.document(history.checked_read(path, sha))

    lock = read(LOCK, LOCK_SHA)

    def prior(name):
        require(not (verification / name).parent.is_symlink())
        return read(verification / name, lock["prior_receipts"][name])

    review = prior("track-08-20261219/reconciliation.json")
    study = prior("track-11-20261219/feasibility.json")
    require(review["first_service_intervals"] == review["eligible_controls"] == 0)
    require(study["exposure_assigned"] is False and study["historical_series_pooled"] is False)
    require(
        study["study"]["causal"]["status"] == "not_estimable" and study["study"]["causal_effect"] is None
    )
    observations = read(timing / "obs-final.json", review["observations_sha256"])
    require(
        observations["first_service_unknown"] is True and observations["observation_month"] == "2019-06"
    )
    features = read(timing / "fnq/features_before.json", review["source_sha256"]["features"]["fnq"])
    counts = by_round(observations["rows"], [r["attributes"] for r in features["features"]])
    require(sum(counts.values()) == review["regional_upper_bounds"] == study["upper_bound_only_sites"])
    panels = read(timing / "panels-final.json", study["rows_sha256"])
    years = calendars(study, panels["sa3_total_pph_by_release"]["HPF50"])
    first = chronology(chronology_root, lock)
    return {
        "format": "mbsp_round_calendar_support_v1",
        "source_lock_sha256": LOCK_SHA,
        "attribution": [
            *[s["attribution"] for s in lock["sources"] if s["id"] in lock["physical_pages"]],
            lock["prior_scope"]["timing"],
            lock["prior_scope"]["counts"],
        ],
        "event": "conditional_activation_of_funded_build_or_upgrade",
        "assumptions": [
            "correct_funded_round_identity",
            "reported_national_first_includes_all_round_activations",
            "same_activation_definition_across_round_and_candidate",
        ],
        "records": "positive_exact_regional_matches_only",
        "calendar": "HPF50 total potentially preventable hospitalisation counts, six ASGS 2016 SA3s",
        "pre_years": study_calendar.MIN_PRE,
        "post_years_including_candidate": study_calendar.MIN_POST,
        "positive_sites_by_round": counts,
        "national_first_activation": first,
        "candidate_activation_years": {k: screen(counts, first, v) for k, v in years.items()},
        "partial_year_only": "Records within not_ruled_out where national activation began after 1 July of that year.",
        "not_ruled_out": "Calendar compatibility only. The observed signal may come from a different asset.",
        "first_service_bounds_added": 0,
        "controls_added": 0,
        "assigned_cohort": None,
        "area_join": False,
        "causal_status": "not_estimable",
        "effect": None,
        "release_authorised": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--timing", type=Path, required=True)
    parser.add_argument("--chronology", type=Path, required=True)
    parser.add_argument("--verification", type=Path, default=VERIFICATION)
    args = parser.parse_args()
    try:
        result = replay(args.timing, args.chronology, args.verification)
        sys.stdout.buffer.write(history.json_bytes(result))
    except (ValueError, TypeError, KeyError, IndexError, OSError, subprocess.SubprocessError):
        parser.error(
            "recheck the pinned round sources, qualified timing records, HPF50 panel and prior receipts"
        )
