#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check a prospective calibration packet offline. Never fit or release scores."""

import argparse
from dataclasses import dataclass
import hashlib
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import re
import sys

if __package__:
    from .source_readiness import strict_json, verify_sources
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from source_readiness import strict_json, verify_sources


VERSION = "0.1.0-draft"
COMMON = {"id", "block", "cluster", "instrument_token", "instrument_class", "method"}
CONTEXT = {"block", "cluster", "instrument_token", "instrument_class", "site",
           "host", "operator", "technology", "endpoint"}
MOBILE = COMMON | CONTEXT | {"pair", "position", "at", "upload_mbps",
                              "upload_bytes", "upload_duration_us", "episode_seconds",
                              "probe_start_us", "probe_end_us", "rtt_us"}
TRAVEL = COMMON | {"route", "mode", "conditions", "depart", "arrive", "observed_seconds"}


class Refusal(ValueError):
    """Only static, non-identifying messages may reach the CLI."""


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def fields(record, names):
    require(isinstance(record, dict) and set(record) == names, "unexpected or missing fields")


def token(value):
    return (isinstance(value, str)
            and value.casefold() not in ("unknown", "missing", "suppressed", "null")
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", value))


def timestamp(value):
    require(isinstance(value, str)
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
            "expected UTC window timestamp")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise Refusal("invalid window timestamp") from None


@dataclass(frozen=True)
class JsonSnapshot:
    """Supply the shared strict reader with the exact bytes that were hashed."""

    raw: bytes

    def read_text(self):
        return self.raw.decode("utf-8")


def read_verified(path, digest, reason):
    require(path.is_file() and not path.is_symlink(), reason)
    snapshot = JsonSnapshot(path.read_bytes())
    require(hashlib.sha256(snapshot.raw).hexdigest() == digest, reason)
    return strict_json(snapshot)


def read_packet(lock_path, root, digest, prior_plan_digest=None):
    lock = read_verified(lock_path, digest, "untrusted source lock")
    try:
        verify_sources(lock, root)
    except (OSError, ValueError):
        raise Refusal("invalid source bytes or rights") from None
    entries = {item["id"]: item for item in lock["sources"]}
    require(set(entries) == {"terms", "plan", "data", "governance"}
            and all(item["rights"]["terms_source_id"] == "terms" for item in entries.values()),
            "expected plan, data, governance and separate terms evidence")
    require(len({entry["sha256"] for entry in entries.values()}) == 4,
            "terms and source bytes must be distinct")

    if prior_plan_digest is not None:
        require(entries["plan"]["sha256"] == prior_plan_digest, "prior plan digest differs")

    def load(name):
        entry = entries[name]
        return read_verified(root / entry["path"], entry["sha256"], "changed source bytes")

    plan = load("plan")
    review = load("governance")
    fields(review, {"study", "family", "decision", "access", "consent_basis", "review_ref",
                    "terms_sha256", "plan_sha256", "data_sha256"})
    require(review["decision"] == "local_research" and review["access"] == "public"
            and review["consent_basis"] in ("consented", "documented_waiver")
            and token(review["review_ref"])
            and all(review[key] == plan.get(key) for key in ("study", "family"))
            and all(review[key + "_sha256"] == entries[key]["sha256"]
                    for key in ("terms", "plan", "data")), "unresolved governance")
    return plan, load("data")


def partitions(plan):
    names = {"schema_version", "study", "family", "geography_type", "geography_vintage",
             "training_blocks", "holdout_blocks", "frozen_at", "training_start",
             "holdout_start", "holdout_end"}
    if plan.get("family") == "mobile":
        names.add("max_pair_seconds")
    fields(plan, names)
    require(plan["schema_version"] == VERSION and plan["family"] in ("travel", "mobile")
            and all(token(plan[k]) for k in ("study", "geography_type", "geography_vintage")),
            "unknown plan or geography")
    if plan["family"] == "mobile":
        require(type(plan["max_pair_seconds"]) is int and plan["max_pair_seconds"] > 0,
                "invalid pair timing constraint")
    frozen, first, cut, last = (timestamp(plan[k]) for k in
                               ("frozen_at", "training_start", "holdout_start", "holdout_end"))
    require(frozen <= first < cut < last, "plan frozen late or invalid window")
    windows = {}
    for group, start, end in (("training", first, cut), ("holdout", cut, last)):
        blocks = plan[group + "_blocks"]
        require(isinstance(blocks, list) and blocks and all(map(token, blocks)), "invalid blocks")
        for block in blocks:
            require(block.casefold() not in windows, "spatial overlap")
            windows[block.casefold()] = (group, start, end)
    return windows


def mobile_episode(row):
    upload = row["upload_mbps"]
    require(row["method"] == "direct_upload_and_round_trip"
            and row["position"] in ("outdoor", "indoor")
            and all(token(row[k]) for k in CONTEXT | {"pair"})
            and type(upload) in (int, float) and math.isfinite(upload) and upload >= 0,
            "invalid mobile context or upload")
    size, duration, seconds = (row[k] for k in ("upload_bytes", "upload_duration_us",
                                                "episode_seconds"))
    require(all(type(n) is int for n in (size, duration, seconds)) and size >= 0
            and 0 < duration <= seconds * 1_000_000 and upload == 8 * size / duration,
            "inconsistent mobile transfer counters")
    start, end, rtt = (row[k] for k in ("probe_start_us", "probe_end_us", "rtt_us"))
    require(all(type(n) is int for n in (start, end, rtt))
            and 0 <= start < end <= seconds * 1_000_000 and end - start == rtt,
            "unverified mobile round trip")
    at = timestamp(row["at"])
    return at, at + timedelta(seconds=seconds)


def journey(row):
    start, end = timestamp(row["depart"]), timestamp(row["arrive"])
    seconds = row["observed_seconds"]
    require(row["method"] == "observed_trip"
            and all(token(row[k]) for k in ("route", "mode", "conditions"))
            and type(seconds) is int and seconds > 0 and (end - start).total_seconds() == seconds,
            "invalid travel reference")
    return start, end


def check_pairs(pairs, tolerance, counts):
    for pair in pairs.values():
        require(len(pair) == 2, "incomplete pair")
        (a, ta, group), (b, tb, other) = pair
        require(a["position"] != b["position"], "duplicate pair position")
        require(group == other and all(a[k] == b[k] for k in CONTEXT), "unmatched context")
        require(0 < abs((ta - tb).total_seconds()) <= tolerance, "pair timing outside tolerance")
        counts[group] += 1


def repeat_support(rows, windows, location):
    """Check stable identities. A count of distinct labels never proves independence."""
    fields = {"observed_blocks": "block", "clusters": "cluster",
              "instruments": "instrument_token", "sites_or_routes": location}
    distinct = {group: {name: set() for name in fields} for group in ("training", "holdout")}
    instruments, locations = {}, {}
    for row in rows:
        device = row["instrument_token"].casefold()
        instrument_class = row["instrument_class"].casefold()
        require(instruments.setdefault(device, instrument_class) == instrument_class,
                "inconsistent repeated instrument class")
        block = row["block"].casefold()
        context = (block, row["cluster"].casefold())
        require(locations.setdefault(row[location].casefold(), context) == context,
                "inconsistent repeated site or route assignment")
        group = windows[block][0]
        for name, key in fields.items():
            distinct[group][name].add(row[key].casefold())
    return {
        group: {"allocated_blocks": sum(assignment[0] == group for assignment in windows.values()),
                **{name: len(values) for name, values in sections.items()}}
        for group, sections in distinct.items()
    }


def check_rows(plan, data):
    windows = partitions(plan)
    fields(data, {"study", "family", "kind", "rows"})
    require(all(data[key] == plan[key] for key in ("study", "family"))
            and data["kind"] in ("synthetic", "observed") and isinstance(data["rows"], list),
            "mismatched study or data kind")
    mobile = plan["family"] == "mobile"
    counts = {"training": 0, "holdout": 0}
    seen, episodes = set(), set()
    owners, pairs, by_device = {}, {}, {}
    for row in data["rows"]:
        fields(row, MOBILE if mobile else TRAVEL)
        require(all(token(row[k]) for k in COMMON), "invalid context token")
        identity = row["id"].casefold()
        require(identity not in seen, "duplicate observation")
        seen.add(identity)
        block = row["block"].casefold()
        require(block in windows, "unknown spatial block")
        group, lower, upper = windows[block]
        start, end = mobile_episode(row) if mobile else journey(row)
        require(lower <= start <= end < upper, "outside frozen window")
        device = row["instrument_token"].casefold()
        require((device, start) not in episodes, "duplicate episode")
        episodes.add((device, start))
        by_device.setdefault(device, []).append((start, end))
        for key in ("cluster", "instrument_token", "site" if mobile else "route"):
            item = (key, row[key].casefold())
            require(owners.setdefault(item, group) == group, "holdout leakage")
        if mobile:
            pairs.setdefault(row["pair"].casefold(), []).append((row, start, group))
        else:
            counts[group] += 1
    if mobile:
        check_pairs(pairs, plan["max_pair_seconds"], counts)
    for intervals in by_device.values():
        intervals.sort()
        for previous, current in zip(intervals, intervals[1:]):
            require(previous[1] <= current[0],
                    "overlapping mobile episodes" if mobile else "overlapping travel observations")
    return counts, repeat_support(data["rows"], windows, "site" if mobile else "route")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--source-lock", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--expected-sha256")
    parser.add_argument("--expected-plan-sha256",
                        help="expected plan digest retained before collection")
    args = parser.parse_args()
    output = {"schema_version": VERSION, "evidence_status": "missing",
              "assessment_status": "scenario_only", "fit_authorised": False,
              "calibrated_score": None, "validated_travel_seconds": None,
              "heldout_accuracy": None, "baseline_comparison": None,
              "prior_plan_digest_matched": False,
              "null_reason": "no_independent_empirical_validation"}
    inputs = (args.source_lock, args.source_root, args.expected_sha256)
    if args.expected_plan_sha256 is not None or any(item is not None for item in inputs):
        if not all(inputs):
            parser.error("supply the lock, source root and expected digest together")
        try:
            plan, data = read_packet(*inputs, prior_plan_digest=args.expected_plan_sha256)
            counts, support = check_rows(plan, data)
        except Refusal as exc:
            parser.error(str(exc))
        except (OSError, ValueError, OverflowError, RecursionError):
            parser.error("unreadable input or invalid JSON fields")
        output["prior_plan_digest_matched"] = args.expected_plan_sha256 is not None
        status = "requires_review"
        if data["kind"] == "synthetic":
            output.update(units=counts, support=support)
            status = "synthetic_checked"
        output.update(family=plan["family"], source_lock_sha256=args.expected_sha256,
                      evidence_status=status if all(counts.values()) else "incomplete")
    print(json.dumps(output, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
