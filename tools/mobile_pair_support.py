#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check RTR aggregate support for Track 13 offline. Never construct mobile pairs."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.calibration_protocol import fields, read_verified, require
from tools.source_readiness import verify_sources

LOCK = ROOT / "conductor/verification/track-13-20261219/mobile-pair/source-lock.json"
LOCK_SHA = "186d91c5b15ae854e31d057b0fd54a63495d118d8ea5bd02f007df63846e2787"
TECHNOLOGIES = ("4G", "5G")
FLOORS_KBIT_S = (1, 3000, 5000, 10000)
VIEWS = {(tech, floor) for tech in TECHNOLOGIES for floor in FLOORS_KBIT_S}
UNUSED = {"upload_kbit", "upload_kbit_fine", "download_kbit", "download_kbit_fine"}


def buckets(rows, step):
    """The final optional row is one open interval, never a point at 300 ms."""
    regular = 300 // step
    require(isinstance(rows, list) and len(rows) in (regular, regular + 1),
            "unexpected histogram length")
    result = []
    for i, row in enumerate(rows):
        fields(row, {"lower_bound", "upper_bound", "results"})
        lo, hi, n = row["lower_bound"], row["upper_bound"], row["results"]
        require(type(lo) in (int, float) and lo == i * step, "unexpected lower bound")
        if i == regular:
            require(hi is None and type(n) is int and n > 0, "invalid overflow")
        else:
            require(type(hi) in (int, float) and hi == (i + 1) * step, "unexpected upper bound")
        require(type(n) is int and n >= 0, "invalid histogram count")
        result.append(n)
    if len(result) == regular:
        result.append(0)
    return tuple(result)


def histogram(document):
    """Retain the fine view once. Check low resolution as a checksum only."""
    fields(document, UNUSED | {"ping_ms", "ping_ms_fine"})
    require(all(document[field] is None for field in UNUSED), "unexpected marginal series")
    fine = buckets(document["ping_ms_fine"], 3)
    coarse = buckets(document["ping_ms"], 30)
    require(coarse == tuple(sum(fine[i:i + 10]) for i in range(0, 101, 10)),
            "inconsistent histogram resolutions")
    return fine


def reconcile(views):
    require(views.keys() == VIEWS, "incomplete or unexpected scope")
    supported = []
    for tech in TECHNOLOGIES:
        # A stricter upload predicate cannot add records in any one ping interval.
        subset = [views[tech, floor] for floor in FLOORS_KBIT_S]
        for wider, narrower in zip(subset, subset[1:]):
            require(all(a >= b for a, b in zip(wider, narrower, strict=True)),
                    "non-nested conditional histograms")
        if any(subset[0]):
            supported.append(tech)
    return {
        "schema": "digitalequity.mobile-pair-support.v1",
        "evidence_status": "aggregate_only",
        "views": len(views),
        "distinct_histograms": len(set(views.values())),
        "technology_with_support": supported,
        "open_tail_observed": any(values[-1] for values in views.values()),
        "metric": "positive_server_median_ping_ms_by_upload_floor_kbit_s",
        "upload_floors_kbit_s": list(FLOORS_KBIT_S),
        "attempt_denominator": None,
        "independent_instruments": None,
        "pairs": None,
        "independent_holdout_verified": False,
        "assessment_status": "scenario_only",
        "fit_authorised": False,
        "calibrated_score": None,
        "heldout_accuracy": None,
        "baseline_comparison": None,
        "release_authorised": False,
        "blockers": [
            "no_building_position_or_pair_ids",
            "no_matched_instrument_operator_host_or_endpoint",
            "no_episode_counters_or_probe_clock",
            "no_study_governance_or_frozen_spatial_temporal_split",
        ],
    }


def replay(root):
    lock = read_verified(LOCK, LOCK_SHA, "unreviewed source lock")
    require(not root.is_symlink() and root.is_dir(), "invalid root")
    verify_sources(lock, root)
    entries = {entry["id"]: entry for entry in lock["sources"]}
    views = {}
    for tech, floor in sorted(VIEWS):
        entry = entries[f"t{tech.lower()}-{floor}"]
        data = read_verified(root / entry["path"], entry["sha256"], "aggregate changed")
        views[tech, floor] = histogram(data)
    return {
        "source_lock_sha256": LOCK_SHA,
        "attribution": entries["t4g-1"]["attribution"],
        "reference_period": entries["t4g-1"]["reference_period"],
        "selection": "RTR client coordinate filter 138–147 E, 11–18 S. No boundary assignment.",
        "scope": "Filtered aggregates only. No attempt, device or population denominator.",
        **reconcile(views),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError):
        parser.error("invalid or incomplete frozen RTR aggregate evidence")
