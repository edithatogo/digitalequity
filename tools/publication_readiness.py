"""Replay the frozen, public, aggregate-only TRACK-14 disclosure worklist."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import sha256, strict_json, study_readiness


ROOT = Path(__file__).resolve().parents[1]
LOCK = "conductor/protocols/publication-review-20261218.json"
REVIEWED_LOCK = "5b26a51b653bc60a90f256263331f77918a71c072935554f584e8327f010c615"
V = "conductor/verification/"
C = V + "continuation-20261218/"
INPUTS = {
    "mobile": C + "sources/track07-remaining-source-gates.json",
    "timing": V + "track-08-20261218/timing-execution.json",
    "outage": V + "track-08-20261218/outage-execution.json",
    "regional_health": C + "health/fnq-execution.json",
    "health": C + "health/national-execution.json",
    "regional": C + "description/fnq-execution.json",
    "national": C + "description/national-execution.json",
    "protocol": "conductor/protocols/continuation-20261218-study-readiness.json",
    "study": C + "readiness/execution.json",
    "overlap": C + "description/health-irsd-overlap.json",
    "join": C + "description/join-audit.json",
    "package": C + "reporting/evidence-package.json",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def read(root, rel):
    file = root / rel
    require(file.resolve() == file and file.is_file(), "missing or indirect input " + rel)
    return strict_json(file)


def require_values(record, **expected):
    for key, value in expected.items():
        require(key in record and type(record[key]) is type(value) and record[key] == value,
                "review required for " + key)


def assess(root):
    root = root.resolve()
    pins = read(root, LOCK)
    require(pins.keys() == INPUTS.keys(), "unexpected evidence inventory")
    data = {}
    for role, rel in INPUTS.items():
        data[role] = read(root, rel)
        require(pins[role] == {"path": rel, "sha256": sha256(root / rel)},
                "input path or digest changed for " + role)

    # Follow both regional prerequisites and the cross-track health inputs.
    for scope, h, d in (("fnq", "regional_health", "regional"), ("national", "health", "national")):
        require_values(data[h], scope=scope, status="executed", validation_status="passed",
                       causal_estimation="not_attempted_not_identified")
        require_values(data[d], scope=scope, status="passed", geography_vintage="ASGS2021")
        require_values(data[d]["health_source"], receipt_sha256=pins[h]["sha256"])
        require_values(data[d]["summary"], fnq_digital_inclusion_estimate=None)
    require_values(data["health"]["regional_prerequisite"], sha256=pins["regional_health"]["sha256"])
    require_values(data["national"], regional_prerequisite_sha256=pins["regional"]["sha256"])
    summary = data["national"]["summary"]
    require_values(summary, native_sa3_count=340, health_seifa_observations=1360,
                   national_causal_estimate=None, national_population_reconciliation_difference=-52913)
    selected, scored, unscored, published = counts = [
        summary[k] for k in ("census_population_in_selected_areas", "population_with_scored_sa1_support",
                             "population_without_scored_sa1_support", "published_national_population")]
    require(all(type(n) is int and n > 0 for n in counts)
            and scored + unscored == selected
            and selected - published == summary["national_population_reconciliation_difference"],
            "inconsistent population support")

    require_values(data["mobile"], acceptance_status="source_gates_open", no_substitute_admitted=True,
                   source_ids=["AUDIT_NONALIGNMENT_CSV", "CARRIER_TIER_MAPS"])
    require_values(data["timing"], passed=True)
    timing = data["timing"]["counts"]
    require_values(timing, adjudicated_operational_upper_bounds=12, adjudicated_commissioning_intervals=0,
                   control_areas_established=0, causal_readiness="not_estimable")
    require_values(data["outage"], status="passed", assertions_failed=0)
    events = data["outage"]["qualification"]
    require_values(events, analytical_admission=False, qualified_records=0, parsed_events=7,
                   scenario_validation="not_estimable")
    require_values(data["package"], status="passed", zip_crc_verification="passed",
                   scope="private evidence-package integrity; no public dataset release")
    study = study_readiness(data["protocol"])
    require(study == data["study"]["study"], "study does not match protocol")
    require_values(study, causal_effect=None, qaly_gain=None, icer=None)

    join = data["join"]
    require_values(join, status="support_audited", causal_effect=None, health_rows_replayed=False)
    for role in ("national", "regional", "health", "regional_health"):
        require(join["input_sha256"][INPUTS[role].removeprefix(C)] == pins[role]["sha256"],
                "join audit receipt mismatch")
    national = join["scopes"]["national"]
    require_values(national, digital_health_pairs=0, health_profile_cells=summary["health_seifa_observations"],
                   scored_residents=scored, unscored_residents=unscored, digital_health_association=None)
    cells = national["health_profile_cells"]
    missing = national["source_missing_health_cells"]
    unsupported = national["sa3_without_scored_support"] * join["health_cells_per_sa3"]
    bounds = [max(0, cells - missing - unsupported), cells - max(missing, unsupported)]
    require(national["health_irsd_pair_bounds"] == bounds, "invalid pair bounds")
    overlap = data["overlap"]
    require_values(overlap, status="exact_observation_and_profile_hashes_matched",
                   causal_effect=None, digital_health_association=None)
    for role in ("join", "regional", "national", "regional_health", "health"):
        require(overlap["receipt_sha256"][INPUTS[role].removeprefix(C)] == pins[role]["sha256"],
                "overlap receipt mismatch")
    for region, profile, health in (("fnq", "regional", "regional_health"),
                                    ("national", "national", "health")):
        scope = overlap["scopes"][region]
        profiles = {entry["path"]: entry["sha256"] for entry in data[profile]["outputs"]}
        require_values(scope, observations_sha256=data[health]["outputs"]["observations.csv"]["sha256"],
                       health_seifa_sha256=profiles["health_seifa_profiles.csv"],
                       seifa_sha256=profiles["seifa_profiles.csv"])
    local = overlap["scopes"]["fnq"]
    require_values(local, profile_cells=24, health_missing=0, irsd_missing=0, both_missing=0,
                   both_available=24, native_sa3s=6)
    exact = overlap["scopes"]["national"]
    require_values(exact, profile_cells=cells, health_missing=missing, irsd_missing=unsupported,
                   prior_bounds=bounds, native_sa3s=summary["native_sa3_count"])
    shared = exact["both_missing"]
    require(type(shared) is int and 0 <= shared <= min(missing, unsupported),
            "invalid overlap of missing cells")
    pairs = cells - missing - unsupported + shared
    require(bounds[0] <= pairs <= bounds[1], "overlap outside reviewed bounds")
    require_values(exact, both_available=pairs)
    # Candidate files and their candidate manifest cannot vouch for one another.
    require(sha256(root / LOCK) == REVIEWED_LOCK, "unreviewed inventory digest")

    claims = {
        "mobile": {"status": "blocked", "missing": data["mobile"]["source_ids"]},
        "timing": {"status": "blocked", "upper_bounds": timing["adjudicated_operational_upper_bounds"],
                   "reason": "An operational upper bound cannot establish commissioning or control areas."},
        "outages": {"status": "blocked", "accepted": events["qualified_records"],
                    "parsed": events["parsed_events"]},
        "description": {"status": "review_only", "sa3_count": summary["native_sa3_count"],
                        "profile_cells": summary["health_seifa_observations"], "selected": selected,
                        "scored": scored, "unscored": unscored, "published": published,
                        "population_gap": published - selected,
                        "health_irsd_pairs": pairs, "both_missing": shared,
                        "fnq_health_irsd_pairs": local["both_available"],
                        "health_irsd_pair_bounds": bounds, "missing_health_cells": missing,
                        "digital_health_pairs": national["digital_health_pairs"],
                        "rejected_same_labels": national["same_label_different_support_sa3s"],
                        "limit": "Profile cells may be missing. Report digital context at published geography only."},
    }
    for family in ("causal", "economic"):
        require_values(study[family], status="not_estimable")
        claims[family] = study[family]

    reviews = [
        ("disclosure", "Check small cells, linked profiles, differencing and suppression against each source."),
        ("rights", "Verify each source licence, attribution and redistribution permission for the exact edition."),
        ("community", "Seek relevant community interpretation of missing support, geography and potential harms."),
        ("scientific", "Review the denominator gap, timing, comparators, unmeasured costs and identification."),
        ("release", "Obtain explicit approval for any upload, submission or DOI after the preceding reviews."),
    ]
    return {"schema": "digitalequity.publication-review.v2", "inputs": pins, "claims": claims,
            "reviews": [{"role": role, "task": task, "status": "pending"} for role, task in reviews],
            "release_authorised": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        print(json.dumps(assess(args.root), indent=2, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
