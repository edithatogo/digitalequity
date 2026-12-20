# SPDX-License-Identifier: Apache-2.0
"""Qualify one pinned indoor 5G source offline; never fit or validate a model."""

import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal, InvalidOperation
from io import StringIO
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.calibration_protocol import read_verified, require
from tools.edition_bytes import read_edition

REVISION = "3d9a7854ab1c161081b4a19e3b50072df3179cd0"
LOCK = ROOT / "conductor/verification/track-13-20261220/cci-source-lock.json"
LOCK_SHA = "acca4ddf2489d5890c9e66837d79e1ed7c01a44586d167e5800dffca1a5dd493"
TRIAL = re.compile(
    r"(b210|n310|x310)_([1-4])_([1-5])_(20|60|100)ft_(ul|dl)\.csv", re.I
)


def number(value):
    try:
        result = Decimal(value)
    except (InvalidOperation, ValueError):
        raise ValueError("invalid numeric measurement") from None
    require(result.is_finite(), "nonfinite numeric measurement")
    return result


def table(raw):
    return list(csv.reader(StringIO(raw.decode("utf-8"), newline=""), strict=True))


def inventory(document):
    require(document.get("truncated") is False and isinstance(document.get("tree"), list),
            "complete original tree required")
    paths, blobs = set(), defaultdict(list)
    conflicts = 0
    for item in document["tree"]:
        path = item["path"]
        require(isinstance(path, str) and path not in paths, "duplicate or invalid tree path")
        paths.add(path)
        parts = path.split("/")
        if item["type"] != "blob" or not path.lower().endswith(".csv") or len(parts) == 1:
            continue
        require(len(parts) == 4 and item["mode"] == "100644"
                and re.fullmatch(r"[0-9a-f]{40}", item["sha"]) is not None
                and type(item["size"]) is int and item["size"] > 0,
                "unexpected trial tree entry")
        radio, direction, scenario, filename = parts
        match = TRIAL.fullmatch(filename)
        require(match is not None, "unrecognised original trial filename")
        device, setting, iteration, distance, named_direction = (v.lower() for v in match.groups())
        conflicts += (radio.lower(), scenario.lower(), direction.lower()) != (
            device, "s" + setting, named_direction)
        # Labels describe the original claims, never an adjudicated configuration.
        blobs[item["sha"]].append((device, setting, distance, named_direction, iteration))
    require(bool(blobs), "no trial files")
    groups = [group for group in blobs.values() if len(group) > 1]
    return {
        "trial_paths": sum(map(len, blobs.values())),
        "distinct_blob_identities": len(blobs),
        "duplicate_groups": len(groups),
        "duplicate_group_sizes": dict(sorted(Counter(map(len, groups)).items())),
        "conflicting_context_groups": sum(len({row[:4] for row in group}) > 1 for group in groups),
        "path_context_conflicts": conflicts,
        "independent_trials": None,
        "scope": "complete original file inventory; distinct bytes do not establish independence",
    }


def rssi_sheet(raw):
    rows = table(raw)
    require(len(rows) == 37 and all(len(row) == 50 for row in rows),
            "unexpected RSSI worksheet dimensions")
    total, count, extras, mean_matches = Decimal(0), 0, 0, 0
    for block, radio in zip((0, 13, 26), ("X310", "B210", "N310"), strict=True):
        require(rows[block] == ["USRP " + radio] + [""] * 49,
                "unexpected hardware heading")
        expected = [""] * 50
        for j in range(4):
            expected[j * 13] = "Scenario " + str(j + 1)
        require(rows[block + 1] == expected, "unexpected scenario headings")
        for d, distance in enumerate((20, 60, 100)):
            context, labels, values = rows[block + 2 + d * 3:block + 5 + d * 3]
            expected_context, expected_labels = [""] * 50, [""] * 50
            used = set()
            means = {}
            for j in range(4):
                start = j * 13
                expected_context[start] = f"{distance} Feet"
                expected_labels[start:start + 11] = (
                    ["DL/UL"] + [f"Trial {n}" for n in range(1, 6)] * 2)
                require(values[start] == "RSSI", "missing signal label")
                observations = [number(value) for value in values[start + 1:start + 11]]
                total += sum(observations)
                count += len(observations)
                used.update(range(start, start + 11))
                means[start + 11] = sum(observations) / 10
            require(context == expected_context and labels == expected_labels,
                    "unresolved distance units or trial labels")
            for column, value in enumerate(values):
                if column not in used and value:
                    observed = number(value)
                    extras += 1
                    mean_matches += column in means and observed == means[column]
        if block != 26:
            require(not any(rows[block + 11]) and not any(rows[block + 12]),
                    "unexpected unlabelled worksheet row")
    return {
        "groups": 36, "labelled_values": count, "labelled_numeric_total": str(total),
        "unlabelled_numeric_cells": extras,
        "unlabelled_cells_equal_neighbour_mean": mean_matches,
        "unlabelled_cell_role": "unresolved; excluded from the observation denominator",
        "distance_labels": "Feet; README filename description says meters",
        "independent_sites": None,
    }


def uplink(raw):
    intervals, aggregates = [], []
    for row in table(raw):
        if len(row) < 3 or re.fullmatch(r"\d+\.\d+-\d+\.\d+", row[2]) is None:
            continue
        require(len(row) in (8, 9) and row[3] == "sec"
                and row[5] in ("MBytes", "KBytes") and row[7] == "Mbits/sec",
                "unexpected original uplink columns")
        start, end = (number(v) for v in row[2].split("-"))
        require(0 <= start < end and number(row[4]) >= 0 and number(row[6]) >= 0,
                "invalid uplink interval or displayed measurement")
        if len(row) == 9:
            require(row[8] == "receiver", "unknown aggregate role")
            aggregates.append((start, end))
        else:
            intervals.append((start, end))
    require(intervals and len(aggregates) == 1, "missing intervals or ambiguous aggregate")
    require(intervals[0][0] == 0 and all(a[1] == b[0] for a, b in zip(intervals, intervals[1:]))
            and aggregates[0] == (intervals[0][0], intervals[-1][1]),
            "incomplete, repeated or overlapping uplink intervals")
    return {
        "intervals": len(intervals), "aggregate_rows": len(aggregates),
        "elapsed_span_seconds": str(intervals[-1][1]),
        "exact_payload_counters": False, "absolute_collection_timestamps": False,
        "round_trip_observations": None,
        "scope": "one elapsed-clock capture; receiver aggregate is the same run",
    }


def downlink(raw):
    rows = table(raw)
    require(len(rows) > 3 and rows[0] == ["Interval", "Transfer", "Bitrate", "Retr", "Cwnd"]
            and len(rows[1]) == 5 and rows[1][1:3] == ["connected", "to"],
            "unrecognised downlink export")
    summaries = []
    for row in rows[2:]:
        require(len(row) == 5 and row[0] in ("MBytes", "KBytes") and row[2] == "Mbits/sec"
                and number(row[1]) >= 0, "unexpected shifted downlink columns")
        summaries.extend(value for value in row[3:] if value in ("sender", "receiver"))
    require(Counter(summaries) == {"sender": 1, "receiver": 1}, "ambiguous downlink summaries")
    return {
        "rows_without_original_intervals": len(rows) - 2 - len(summaries),
        "aggregate_rows": len(summaries), "elapsed_span_seconds": None,
        "exact_payload_counters": False,
        "scope": "lossy shifted export; intervals and transfer amounts cannot be recovered",
    }


def replay(source_root):
    require(source_root.is_dir() and not source_root.is_symlink()
            and not source_root.resolve().is_relative_to(ROOT), "external source directory required")
    lock = read_verified(LOCK, LOCK_SHA, "unreviewed CCI source lock")
    require(lock["revision"] == REVISION, "wrong source revision")
    assets = {item["name"]: read_edition(source_root / item["name"], item["bytes"], item["sha256"])
              for item in lock["files"]}
    entry = lock["tree"]
    tree = json.loads(read_edition(source_root / entry["name"], entry["bytes"], entry["sha256"]))
    tree_files = {item["path"]: item for item in tree["tree"] if item["type"] == "blob"}
    require(all(tree_files[item["source_path"]]["sha"] == item["git_sha"]
                and tree_files[item["source_path"]]["size"] == item["bytes"] for item in lock["files"]),
            "source files differ from original inventory")
    first = assets["cci_B210_1_2_20ft_UL.csv"]
    second = assets["cci_N310_4_3_60ft_UL.csv"]
    require(first == second, "previously identical conflicting logs changed")
    require(b"(in meters)" in assets["cci_README.md"]
            and b"GNU GENERAL PUBLIC LICENSE" in assets["cci_LICENSE"],
            "source methodology or repository licence changed")
    return {
        "source_revision": REVISION, "source_lock_sha256": LOCK_SHA,
        "source_status": "acquired_measurements_held",
        "inventory": inventory(tree),
        "rssi": rssi_sheet(assets["cci_usrp_rssi_data_organized.csv"]),
        "uplink": uplink(assets["cci_B210_1_1_20ft_UL.csv"]),
        "downlink": downlink(assets["cci_B210_1_1_20ft_DL.csv"]),
        "separately_acquired_conflicting_logs_equal": True,
        "measurement_rights": "repository GPL-3.0; separate dataset scope unresolved",
        "analytical_admission": False, "fit_authorised": False, "release_authorised": False,
        "assessment_status": "scenario_only", "calibrated_score": None,
        "heldout_accuracy": None, "baseline_comparison": None,
        "prediction_error": None, "independent_holdout_verified": False,
        "blockers": [
            "conflicting_identity_for_identical_logs", "unresolved_distance_metadata",
            "no_matched_outdoor_reference_or_verified_building_class",
            "no_absolute_dates_verified_RTT_or_exact_payload_counters",
            "no_geodetic_accuracy_or_FNQ_support", "no_frozen_disjoint_spatial_temporal_holdout",
            "dataset_rights_scope_unresolved",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, csv.Error):
        parser.error("invalid or incomplete frozen CCI measurement evidence")

