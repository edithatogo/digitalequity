# SPDX-License-Identifier: Apache-2.0
"""Vary the attribution of June signals that predate administrative completion.

This diagnostic never updates the original ledger. Its subset counts are
combinatorial, not probability weights. Even an uncontested observation is
conditional on the signal having come from the intended transmitter.
"""

import argparse
from collections import Counter
from decimal import Decimal
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import carrier_site_editions as carrier
from tools import intervention_history as history
from tools import operating_observations as observations
from tools import round_calendar_support as calendar
from tools import verify_mbsp_inventory as inventory

ROOT = Path(__file__).resolve().parents[1] / "conductor/verification"
RECONCILIATION = "d9db189a255a81d9166cdfa5aa74e200b71536fd3d21576a3a952a2d87f43164"
CALENDAR = "9360982a9f6a70f907808268fd5e564b4f913a52410b1ca43eb566ecac078c6c"
ANNUAL = "30250eab83bab5b955b133161b86fdd65d78bf3f5699d2bdf60e376bfc39529a"


def require(condition):
    if not condition:
        raise ValueError("recheck the cohort, evidence editions and observation window")


def partition(rows):
    """Retain non-comparable observations in the source, never in a control arm."""
    fixed, disputed, negative = {}, {}, set()
    seen = set()
    require(len({(r["round_name"], r["location"]) for r in rows}) == len(rows))
    for row in rows:
        require(all(isinstance(row[k], str) and row[k].strip()
                    for k in ("round_name", "location", "carrier")))
        key = row["regional_site"]
        if row["identity"] != "regional":
            require(key is None and row["identity"] in (
                "no_same_round_location", "outside_region", "carrier_conflict", "ambiguous"
            ))
            continue
        require(isinstance(key, str) and key.strip() and key not in seen)
        seen.add(key)
        relation, status = row["completion_relation"], row["status"]
        require(relation in ("before", "after"))
        if status == "operational":
            require(row["operating_before"] == "2019-07-01")
            target = disputed if relation == "after" else fixed
            target[key] = row["round_name"]
        else:
            require(status in ("not operational", "not tested") and row["operating_before"] is None)
            if status == "not operational" and relation == "before":
                negative.add(key)
    return fixed, disputed, negative


def sensitivity(rows, first, years):
    fixed, disputed, negative = partition(rows)
    # Exhaustive for this small, fixed selection. Never silently sample
    # a larger release or invent an empty calendar for a vacuous cohort.
    require(fixed and years and len(disputed) <= 12)
    base = Counter(fixed.values())
    choices = sorted(disputed.values())
    profiles = Counter()
    for size in range(len(choices) + 1):
        for accepted in combinations(choices, size):
            # Equal round counts yield identical exclusions. Preserve multiplicity.
            counts = base + Counter(accepted)
            profiles[tuple(sorted(counts.items()))] += 1
    results = {}
    for name, periods in years.items():
        results[name] = []
        for profile, count in sorted(profiles.items()):
            group = dict(profile)
            result = calendar.screen(group, first, periods)
            tested = result["tested_site_years"]
            excluded = result["ruled_out_site_years"]
            results[name].append({
                "by_round": group,
                "combinations": count,
                "sites": result["distinct_sites"],
                "tested_site_years": tested,
                "excluded_site_years": excluded,
                "compatible_site_years": tested - excluded,
                "partial_only": result["partial_only_site_years"],
                "excluded_in_every_year": result["sites_ruled_out_for_all_years"],
            })
    return {
        "operational": len(fixed) + len(disputed),
        "positive_before_completion": len(disputed),
        "negative_after_completion": len(negative),
        "always_retained_by_round": dict(sorted(base.items())),
        "contested_by_round": dict(sorted(Counter(choices).items())),
        "combinations": profiles.total(),
        "calendars": results,
        "first_service_interval": None,
        "causal_effect": None,
        "new_controls": 0,
    }


def annual_support(root, cohort, groups, feature_hash):
    """Keep the full state frame when checking one small disagreement group."""
    with inventory._directory(carrier.BASE) as fd:
        entries = inventory._parse_document(carrier.read(fd, "sources.json", carrier.LOCK))["sources"]
    require(entries["selection.json"]["sha256"] == feature_hash)
    with inventory._directory(root) as fd:
        data = {name: carrier.read(fd, name, entry["sha256"]) for name, entry in entries.items()}
    require(json.loads(data["selected.json"]) == sorted(cohort))
    require(all(len(data[k]) == entry["bytes"] for k, entry in entries.items()))
    group = carrier.projects(json.loads(data["selection.json"], parse_float=Decimal), cohort)
    editions = carrier.release(entries, data)
    previous = history.document(history.checked_read(carrier.BASE / "result.json", ANNUAL))
    require(previous["manifest_sha256"] == carrier.LOCK and previous["treatment_admitted"] is False)
    findings = {}
    for places, label in ((5, "five_places"), (4, "four_places_sensitivity_only")):
        all_sites = carrier.screen(group, cohort, editions, places)
        require(all_sites == previous[label])
        cells = {name: carrier.screen(group, keys, editions, places) for name, keys in groups.items()}
        for field in ("sites", "anchored", "earlier", "candidate_before_july_2019"):
            require(sum(row[field] for row in cells.values()) == all_sites[field])
        findings[label] = cells
    return findings


def replay(observation_path, calendar_path, inventories):
    def read(path, digest):
        return history.document(history.checked_read(path, digest))

    prior = read(ROOT / "track-08-20261219/reconciliation.json", RECONCILIATION)
    reviewed = read(ROOT / "track-11-20261219/round-calendar/verification.json", CALENDAR)
    frozen = read(observation_path, prior["observations_sha256"])
    timing = read(calendar_path, reviewed["external_artifact"]["sha256"])
    require(frozen["observation_month"] == "2019-06" and frozen["first_service_unknown"] is True)
    require(timing["assigned_cohort"] is None and timing["causal_status"] == "not_estimable")
    feature_hash = prior["source_sha256"]["features"]["fnq"]
    require(inventories.is_dir() and not inventories.is_symlink())
    features = read(inventories / "selection.json", feature_hash)
    rows = frozen["rows"]
    claims = [observations.Observation(r["round_name"], r["location"], r["carrier"], r["status"]) for r in rows]
    state = [r["attributes"] for r in features["features"]]
    summary, regenerated = observations.reconcile(claims, state)
    require(rows == regenerated and all(prior[key] == value for key, value in summary.items()))
    first = timing["national_first_activation"]
    counts = calendar.by_round(rows, state)
    require(counts == timing["positive_sites_by_round"])
    years = {}
    for name, screen in timing["candidate_activation_years"].items():
        years[name] = sorted(screen["by_year"])
        require(calendar.screen(counts, first, years[name]) == screen)
    fixed, disputed, negative = partition(rows)
    cohort = {row["regional_site"] for row in rows if row["identity"] == "regional"}
    strata = {
        "operational_after_completion": set(fixed),
        "operational_before_completion": set(disputed),
        "not_operational_after_completion": negative,
        "remaining": cohort - set(fixed) - set(disputed) - negative,
    }
    return {
        "scope": "conditional attribution of the June 2019 regional observations only",
        "inputs": {"observations": prior["observations_sha256"], "inventory": feature_hash,
                   "rounds": reviewed["external_artifact"]["sha256"], "annual_manifest": carrier.LOCK},
        "attribution": timing["attribution"] + ["ACCC Mobile Infrastructure Report site files, 2018–2026"],
        "assumptions": timing["assumptions"] + ["vary_only_positives_preceding_completion"],
        "sensitivity": sensitivity(rows, first, years),
        "annual_screen": annual_support(inventories, cohort, strata, feature_hash),
        "interpretation": "Subsets are unweighted. Calendar compatibility does not imply service. "
                          "A later inventory does not identify an earlier signal. No ledger rows changed.",
        "assigned_cohort": None,
        "release_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--calendar", type=Path, required=True)
    parser.add_argument("--inventories", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = replay(args.observations, args.calendar, args.inventories)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(history.json_bytes(result))


if __name__ == "__main__":
    main()
