#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound cumulative first service on reviewed AIHW financial-year calendars.

Only dated compatibility is evaluated. No site identifiers, geographic joins,
current service inference, comparison assignments or effect estimates.
"""

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import sys

if __package__:
    from .health_descriptive import SOURCES
    from .intervention_history import checked_read, document
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools.health_descriptive import SOURCES
    from tools.intervention_history import checked_read, document


EVIDENCE = Path(__file__).resolve().parents[1] / "conductor" / "verification"
HISTORY = "continuation-20261218/interventions/execution.json"
TIMING = "track-08-20261218/timing-execution.json"
PINS = {
    HISTORY: "e179b0d9619a5393f2d86ffaef569c5deda62583bddb8ee7cef1a339e686d013",
    TIMING: "d225f7079adc71ba946d8c6265b6d37cf844ae8cb16e9848266ff22a6b4419e6",
}


def receipts():
    return tuple(document(checked_read(EVIDENCE / name, PINS[name])) for name in (HISTORY, TIMING))


def check_counts(*values):
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError("expected nonnegative integer counts")


def check_support(previous, reviewed):
    """The archive and review describe different denominators. Never add them."""
    past = previous["history_qualification"]
    counts = reviewed["counts"]
    sites = counts["unique_adjudicated_sites"]
    statuses = counts["adjudication_status_counts"]
    inventory = previous["inventory_qualification"]["fnq"]
    kinds = past["counts_by_kind"]
    reviewed_kinds = counts["counts_by_kind"]
    upper = past["operational_upper_bounds"]
    bounded = counts["adjudicated_operational_upper_bounds"]
    unresolved = counts["unresolved_identity_claims"]
    check_counts(sites, bounded, unresolved, upper, past["claim_count"], counts["claim_count"],
                 past["commissioning_intervals"], past["control_areas_established"],
                 past["funded_site_identity_assignments"], counts["source_count"],
                 counts["adjudicated_commissioning_intervals"], counts["control_areas_established"],
                 inventory["record_count"], *statuses.values(), *kinds.values(), *reviewed_kinds.values())
    # The only new claim is the permission-blocked interval at an existing
    # site. It must not add a site or enter the historical set of bounds.
    if (set(kinds) != {"operational_by", "observed_not_operational", "untested"}
            or sum(kinds.values()) != past["claim_count"]
            or reviewed_kinds != {**kinds, "operational_interval": 1}
            or sum(reviewed_kinds.values()) != counts["claim_count"] or counts["source_count"] != 2
            or past["complete_network_history"] is not False or past["control_areas_established"]
            or past["commissioning_intervals"] or past["funded_site_identity_assignments"]
            or inventory["offline_verified"] is not True or inventory["scope"] != "fnq"
            or sites > inventory["record_count"] or not 0 <= upper - bounded <= unresolved):
        raise ValueError("inconsistent historical or adjudicated counts")
    checks = {item["check"] for item in reviewed["verification_checks"] if item["passed"] is True}
    required = {"all_upper_bounds_retain_unknown_lower", "every_control_remains_ineligible",
                "admitted_fnqroc_claims", "telstra_candidate_excluded_from_adjudication",
                "complete_network_history_remains_false", "effect_remains_null"}
    if (reviewed["passed"] is not True or not required <= checks
            or len(checks) != len(reviewed["verification_checks"])
            or reviewed["inventory_receipt_sha256"] != inventory["receipt_sha256"]
            or past["claim_count"] != sites + unresolved or upper != kinds["operational_by"]
            or set(statuses) != {"upper_bound_only", "unknown"} or sum(statuses.values()) != sites
            or statuses["upper_bound_only"] != counts["adjudicated_operational_upper_bounds"]
            or past["all_operational_lower_bounds"] is not None
            or counts["adjudicated_commissioning_intervals"] != 0
            or counts["control_areas_established"] != 0 or counts["causal_readiness"] != "not_estimable"):
        raise ValueError("conflicting support or changed adjudication scope")


def group_key(row):
    key = tuple(row.get(field) for field in ("funded_site_id", "operator", "service_scope"))
    if not all(isinstance(value, str) and value.strip() for value in key):
        raise ValueError("incomplete adjudication identity")
    return key


def same_ids(actual, expected):
    return (isinstance(actual, list) and len(actual) == len(expected)
            and all(isinstance(value, str) and value.strip() for value in actual)
            and set(actual) == expected)


def check_group(group, claims, source_digest, upper):
    """Reconcile one existing adjudication without reinterpreting its claims."""
    if (group["conflict_reasons"] or group["conflicting_claim_ids"]
            or group["commissioning_lower"] is not None
            or group["continuous_service_established"] is not False
            or group["area_exposure_established"] is not False
            or group["untreated_control_eligible"] is not False):
        raise ValueError("conflicting evidence or unsupported inference")
    # Match the producer's complete site/operator/service partition, including
    # claims retained for audit but excluded from the timing decision.
    identity = group_key(group)
    members = {key for key, claim in claims.items()
               if claim["funded_site_id"] is not None and group_key(claim) == identity}
    if not members or not same_ids(group["claim_ids"], members):
        raise ValueError("group does not contain exactly its source claims")
    expected = set()
    for key in members:
        claim = claims[key]
        admitted = claim["admitted_for_site_adjudication"]
        if claim["claim_id"] != key or type(admitted) is not bool:
            raise ValueError("invalid claim identity or admission")
        if admitted and claim["evidence_kind"] in {"operational_by", "operational_interval"}:
            expected.add(key)
    ids = group["timing_claim_ids"]
    if not same_ids(ids, expected):
        raise ValueError("eligible timing claims differ from adjudication")
    if group["status"] == "unknown" and not ids and group["commissioning_upper_exclusive"] is None:
        return
    if (group["status"] != "upper_bound_only"
            or group["commissioning_upper_exclusive"] != upper or not ids):
        raise ValueError("changed timing status")
    for key in ids:
        claim = claims[key]
        if (claim["admitted_for_site_adjudication"] is not True
                or claim["source_sha256"] != source_digest or claim["evidence_kind"] != "operational_by"
                or claim["funded_site_id"] != group["funded_site_id"]
                or claim["asserted_period_end_exclusive"] != upper):
            raise ValueError("timing evidence does not match the reviewed source")


def crosscheck(path, previous, reviewed):
    """Optional readback of the exact off-repository v2 output. Never emit rows."""
    output = reviewed["output"]
    raw = checked_read(path, output["sha256"])
    record = document(raw)
    groups = record["adjudications"]
    claims = {c["claim_id"]: c for c in record["claims"]}
    counts = reviewed["counts"]
    assigned = {group_key(c) for c in claims.values() if c["funded_site_id"] is not None}
    unresolved = sum(c["funded_site_id"] is None for c in claims.values())
    if (len(raw) != output["byte_count"] or record["format"] != "intervention_history_adjudication_v2"
            or record["inventory_binding"]["receipt_sha256"] != reviewed["inventory_receipt_sha256"]
            or len(claims) != len(record["claims"]) or len(claims) != counts["claim_count"]
            or {group_key(g) for g in groups} != assigned or len(groups) != len(assigned)
            or unresolved != counts["unresolved_identity_claims"]
            or Counter(c["evidence_kind"] for c in claims.values()) != counts["counts_by_kind"]
            or record["conflicting_sites"] or record["complete_network_history"] is not False
            or record["effect"] is not None or record["control_areas_established"] != 0
            or len({g["funded_site_id"] for g in groups}) != counts["unique_adjudicated_sites"]
            or Counter(g["status"] for g in groups) != counts["adjudication_status_counts"]):
        raise ValueError("site adjudications do not match aggregate evidence")
    history = previous["history_qualification"]
    for group in groups:
        check_group(group, claims, history["original_asset"]["sha256"],
                    history["operational_upper_bound_exclusive"])


def period_states(start, end, upper, bounded, unknown):
    """An exclusive upper bound u certifies onset < t iff u <= t.

    Every matched site could already have started. Without a lower bound
    none can be placed within one year, even the year ending at u.
    """
    check_counts(bounded, unknown)
    if end <= start:
        raise ValueError("invalid financial year")
    total = bounded + unknown
    prior = bounded if upper <= start else 0
    by_end = bounded if upper <= end else 0
    return {
        "start": start.isoformat(), "end_exclusive": end.isoformat(),
        "first_service_before_start": [prior, total],
        "first_service_before_end": [by_end, total],
        "first_service_during_period": [0, total - prior],
        "before_start_established": prior,
        "before_end_only_established": by_end - prior,
        "not_resolved_by_end": total - by_end,
    }


def diagnostic(adjudication=None):
    previous, reviewed = receipts()
    check_support(previous, reviewed)
    if adjudication is not None:
        crosscheck(adjudication, previous, reviewed)
    counts = reviewed["counts"]
    sites = counts["unique_adjudicated_sites"]
    bounded = counts["adjudicated_operational_upper_bounds"]
    unknown = counts["adjudication_status_counts"]["unknown"]
    upper = date.fromisoformat(previous["history_qualification"]["operational_upper_bound_exclusive"])
    calendars = defaultdict(list)
    for panel in ("medicare", "pph"):
        for label in SOURCES[panel]["years"]:
            year = int(label[:4])
            if label != f"{year}-{(year + 1) % 100:02d}" or panel in calendars[label]:
                raise ValueError("unexpected financial year")
            calendars[label].append(panel)
    periods = {}
    for label, panels in sorted(calendars.items()):
        year = int(label[:4])
        start, end = date(year, 7, 1), date(year + 1, 7, 1)
        periods[label] = {"panels": panels, **period_states(start, end, upper, bounded, unknown)}
    return {
        "format": "fnqroc_intervention_windows_v1",
        "support": "aggregate_receipts" if adjudication is None else "adjudication_crosschecked",
        "adjudication_sha256_in_receipt": reviewed["output"]["sha256"],
        "unmatched_historical_claims": counts["unresolved_identity_claims"],
        "unmatched_upper_bounds": previous["history_qualification"]["operational_upper_bounds"] - bounded,
        "site_period_states": {key: sum(p[key] for p in periods.values()) for key in
                               ("before_start_established", "before_end_only_established",
                                "not_resolved_by_end")},
        "comparison_status": "unknown",
        "interval_semantics": (
            "Marginal minimum and maximum site counts. Periods share sites and cannot be "
            "added as independent events."
        ),
        "limits": [
            "Only cumulative first service is bounded. No continuity, reversal history or exact onset.",
            "The financial-year calendars confer no SA3 linkage, area exposure or comparison eligibility.",
            "Excluded candidates and unresolved identities cannot supply missing lower bounds."
        ],
        "receipts_sha256": PINS, "sites": sites, "upper_bound_only": bounded,
        "upper_exclusive": upper.isoformat(), "no_usable_bound": unknown,
        "unique_site_periods": sites * len(periods), "periods": periods,
        "unknown_exposure_site_periods": sites * len(periods),
        "first_service_assigned_site_periods": 0,
        "eligible_control_areas": counts["control_areas_established"],
        "causal_readiness": counts["causal_readiness"], "effect": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--adjudication", type=Path,
                        help="Optional local v2 output matching the exact historical review digest")
    args = parser.parse_args()
    try:
        result = diagnostic(args.adjudication)
    except (ValueError, OSError, KeyError, TypeError):
        parser.error("incompatible timing evidence")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
