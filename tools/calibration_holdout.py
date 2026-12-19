# SPDX-License-Identifier: Apache-2.0
"""Exercise frozen, training-only travel calibration. No empirical fit or score."""
import argparse
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.calibration_protocol import (
    Refusal,
    check_rows,
    read_packet,
    read_verified,
    require,
    timestamp,
)
from tools.intervention_history import _write_output, digest, json_bytes

# Public aggregate and schema-only qualification outputs, never individual observations.
BITRE = "d28d4d6182221ad549bb6f0a5b2e52f04ebe8ed18ad58307eb97f8edcde6d316"
CAIRNS = "b602d42927e70fd9e9d88b7ef23ef3cc4a1e2bd047b905eb62e329c08a9313d2"

# Fixed software benchmark only. Each block has one distinct directed route, one
# cluster and one clock. The baseline is synthetic free-flow distance at 10 m/s.
# Entries are partition, stratum, metres and planned reference journeys.
ROUTES = {
    "A": ("training", "urban", 1000, 2), "B": ("training", "urban", 2000, 1),
    "C": ("training", "remote", 3000, 1), "D": ("training", "remote", 4000, 1),
    "E": ("holdout", "urban", 1500, 2), "F": ("holdout", "urban", 2500, 1),
    "G": ("holdout", "remote", 3500, 1), "H": ("holdout", "remote", 4500, 1),
}
POLICY = {
    "design": "fictional-travel-v1", "routes": ROUTES, "baseline_metres_per_second": 10,
    "context": "scenario-1 directed origin to clinic, car, dry, departure hour 08 UTC",
    "timing": "whole elapsed journey seconds, no extra access or service delay",
    "minimum_fixture_support": "all scheduled trips and two distinct clusters per stratum per partition",
    "coverage": "observed and planned trips by stratum, any missing visit stops analysis",
    "scale": "median of within-cluster median observed to baseline ratios",
    "residual": "observed minus prediction in seconds",
    "error": "mean of cluster mean absolute residuals, equal weight per cluster",
    "uncertainty": "range of leave-one-cluster-out candidate minus baseline errors at fixed scale",
    "diagnostic": "lower error in each stratum, no tuning or empirical pass",
}


def status(evidence):
    return {"assessment_status": "scenario_only", "evidence_status": evidence,
            "fit_authorised": False, "release_authorised": False, "calibrated_score": None,
            "validated_travel_seconds": None, "heldout_accuracy": None, "baseline_comparison": None,
            "exercise": None, "null_reason": "no_independent_empirical_validation"}


def screen(bitre, cairns):
    if bitre is None and cairns is None:
        return status("missing")
    require(bitre is not None and cairns is not None, "provide both frozen public summaries")
    speed = read_verified(bitre, BITRE, "untrusted BITRE summary")["speed_support"]
    diaries = read_verified(cairns, CAIRNS, "untrusted diary summary")["editions"]
    require(speed["eligible_for_calibration"] is False and speed["observed_trip_seconds"] is None
            and speed["holdout_assignment"] is None and speed["validated_score"] is None,
            "unexpected speed evidence")
    require([x["period"] for x in diaries] == ["2014", "2022-23"]
            and all(x["scope"] == "schema_metadata_only" and x["fit_authorised"] is False
                    and x["validated_travel_seconds"] is None for x in diaries), "unexpected diary evidence")
    return dict(status("not_admitted"), bitre="shared_year_aggregate_speeds",
                cairns="diary_schema_only", independent_holdout=False)


def packet(source, prior):
    path, expected = source
    require(prior and not path.resolve().is_relative_to(ROOT), "external packet and prior plan required")
    plan, data = read_packet(path, path.parent, expected, prior_plan_digest=prior)
    require(plan["family"] == "travel", "reference travel only")
    counts, support = check_rows(plan, data)
    lock = read_verified(path, expected, "untrusted source lock")
    terms = next(item["sha256"] for item in lock["sources"] if item["id"] == "terms")
    return plan, data, counts, support, terms


def check_design(plan, data, partition):
    require(data["kind"] == "synthetic" and plan["study"] == "fictional-travel"
            and plan["geography_type"] == "fictional-block" and plan["geography_vintage"] == "scenario-1",
            "only the fictional travel design is supported")
    for name in ("training", "holdout"):
        expected = {k for k, definition in ROUTES.items() if definition[0] == name}
        require(set(plan[name + "_blocks"]) == expected, "fixture partition changed")
    observed = Counter()
    for row in data["rows"]:
        block = row["block"]
        require(block in ROUTES and ROUTES[block][0] == partition, "mixed or unexpected partition")
        require(row["route"] == block + "-origin-to-clinic" and row["cluster"] == "cluster-" + block
                and row["instrument_token"] == "kit-" + block and row["instrument_class"] == "clock"
                and row["mode"] == "car" and row["conditions"] == "dry"
                and timestamp(row["depart"]).hour == 8, "mismatched route or operating context")
        observed[block] += 1
        require(observed[block] <= ROUTES[block][3], "unexpected extra reference trip")
    return all(observed[block] == n for block, (group, _, _, n) in ROUTES.items() if group == partition)


def coverage(data, partition):
    observed = Counter(ROUTES[row["block"]][1] for row in data["rows"])
    scheduled = Counter()
    for group, stratum, _, n in ROUTES.values():
        if group == partition:
            scheduled[stratum] += n
    return {key: [observed[key], count] for key, count in scheduled.items()}


def incomplete(data, support, partition):
    visits = coverage(data, partition)
    return dict(status("incomplete"), support=support, incomplete_partition=partition,
                coverage=visits, shortfall=sum(n - seen for seen, n in visits.values()),
                failure_counts={"cancelled": None, "interrupted": None, "unreachable": None})


def baseline(row):
    return Fraction(ROUTES[row["block"]][2], POLICY["baseline_metres_per_second"])


def fit(training):
    """A simple multiplicative candidate. Only the training packet enters this function."""
    require(training["kind"] == "synthetic", "observations cannot enter the fixture fit")
    ratios = defaultdict(list)
    for row in training["rows"]:
        require(ROUTES[row["block"]][0] == "training", "holdout in training")
        ratios[row["cluster"]].append(row["observed_seconds"] / baseline(row))
    require(len(ratios) == 4, "incomplete training clusters")
    return median(median(group) for group in ratios.values())


def candidate(training, prior):
    plan, data, counts, support, terms = packet(training, prior)
    if data["kind"] != "synthetic":
        return None, status("requires_review")
    if not check_design(plan, data, "training"):
        return None, incomplete(data, support, "training")
    scale = fit(data)
    frozen = {"policy": POLICY, "code_sha256": digest(Path(__file__).read_bytes()),
              "protocol_sha256": digest((ROOT / "tools/calibration_protocol.py").read_bytes()),
              "plan_sha256": prior, "training_sha256": training[1], "terms_sha256": terms,
              "training_units": counts["training"], "training_support": support["training"],
              "training_coverage": coverage(data, "training"),
              "scale": [scale.numerator, scale.denominator], "fit_authorised": False}
    return (data, frozen), None


def train(training, prior, destination):
    ready, refusal = candidate(training, prior)
    if refusal:
        return refusal
    _, frozen = ready
    _write_output(destination, frozen)
    return dict(status("synthetic_training_frozen"), precommit_sha256=digest(json_bytes(frozen)))


def errors(rows, scale):
    residuals = []
    by_cluster = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["block"], r["depart"])):
        value = row["observed_seconds"] - baseline(row) * scale
        residuals.append(float(value))
        by_cluster[row["cluster"]].append(abs(value))
    return residuals, {key: mean(values) for key, values in by_cluster.items()}


def compare(rows, scale):
    """Cluster-balanced paired errors. No confidence interval from fictional labels."""
    original, unscaled = errors(rows, Fraction(1))
    adjusted, scaled = errors(rows, scale)
    require(len(scaled) >= 2 and scaled.keys() == unscaled.keys(), "insufficient comparison support")
    delta = {k: scaled[k] - unscaled[k] for k in scaled}
    omitted = [mean(v for k, v in delta.items() if k != excluded) for excluded in delta]
    return {"clusters": len(delta), "baseline_residuals_seconds": original,
            "candidate_residuals_seconds": adjusted, "baseline_mae_seconds": float(mean(unscaled.values())),
            "candidate_mae_seconds": float(mean(scaled.values())),
            "lower_error": mean(delta.values()) < 0,
            "leave_one_cluster_out_delta_range": [float(min(omitted)), float(max(omitted))],
            "confidence_interval": None, "uncertainty_limit": "fictional_cluster_sensitivity_only"}


def validate(training, prior, frozen_path, expected, holdout):
    frozen = read_verified(frozen_path, expected, "untrusted precommit")
    ready, refusal = candidate(training, prior)
    if refusal:
        return refusal
    data, replay = ready
    require(digest(json_bytes(replay)) == expected, "precommit disagrees with frozen training replay")
    # Only now open the separate holdout. No refit or model selection follows.
    plan, held, _, _, terms = packet(holdout, prior)
    require(terms == frozen["terms_sha256"], "different packet terms")
    if held["kind"] != "synthetic":
        return status("requires_review")
    counts, support = check_rows(plan, dict(data, rows=data["rows"] + held["rows"]))
    if not check_design(plan, held, "holdout"):
        return incomplete(held, support, "holdout")
    scale = Fraction(*frozen["scale"])
    groups = {"all": held["rows"]}
    visits = coverage(held, "holdout")
    for name in visits:
        groups[name] = [r for r in held["rows"] if ROUTES[r["block"]][1] == name]
    strata = {key: compare(rows, scale) for key, rows in groups.items()}
    exercise = {"holdout_units": counts["holdout"], "holdout_coverage": visits, "support": support,
                "strata": strata, "independence": "unverified",
                "lower_error_in_every_stratum": all(strata[k]["lower_error"] for k in visits)}
    return dict(status("synthetic_checked"), precommit_sha256=expected,
                holdout_sha256=holdout[1], exercise=exercise)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    modes = parser.add_subparsers(dest="phase", required=True)
    public = modes.add_parser("screen", allow_abbrev=False)
    public.add_argument("--bitre", type=Path)
    public.add_argument("--cairns", type=Path)
    for phase in ("train", "validate"):
        mode = modes.add_parser(phase, allow_abbrev=False)
        mode.add_argument("--training-lock", required=True, type=Path)
        mode.add_argument("--expected-training-sha256", required=True)
        mode.add_argument("--expected-plan-sha256", required=True)
        mode.add_argument("--precommit", required=True, type=Path)
        if phase == "validate":
            mode.add_argument("--expected-precommit-sha256", required=True)
            mode.add_argument("--holdout-lock", required=True, type=Path)
            mode.add_argument("--expected-holdout-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.phase == "screen":
            result = screen(args.bitre, args.cairns)
        else:
            source = args.training_lock, args.expected_training_sha256
            if args.phase == "train":
                result = train(source, args.expected_plan_sha256, args.precommit)
            else:
                result = validate(source, args.expected_plan_sha256, args.precommit,
                                  args.expected_precommit_sha256, (args.holdout_lock, args.expected_holdout_sha256))
    except Refusal as exc:
        parser.error(str(exc))
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        parser.error("unreadable input, invalid packet or unsafe precommit destination")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
