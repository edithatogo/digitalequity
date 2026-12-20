#!/usr/bin/env python3
"""Verify local source locks and report study evidence gates; no acquisition.

This preparation check complements, and does not replace, the native `dhe`
admission/estimation contracts. A passed checklist is eligibility for scientific
review, never evidence that a causal effect has been identified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


SHA256 = re.compile(r"[0-9a-f]{64}\Z")
CAUSAL_GATES = (
    "operational_timing", "comparison_support", "independent_clusters",
    "pre_intervention_outcomes", "outcome_comparability", "positivity",
    "spillovers_and_reversals", "reviewed_estimand", "reviewed_design",
)
ECONOMIC_GATES = (
    "identified_effects", "resource_quantities", "unit_costs_and_price_year",
    "perspective_and_horizon", "discounting", "outcome_utility_mapping",
    "joint_uncertainty", "reviewed_economic_protocol",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def strict_json(path: Path) -> dict:
    def pairs(items: list) -> dict:
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("duplicate JSON key: " + key)
            value[key] = item
        return value

    def nonfinite(value: str) -> None:
        raise ValueError("nonfinite JSON value: " + value)

    value = json.loads(path.read_text(), object_pairs_hook=pairs,
                       parse_constant=nonfinite)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object")
    return value


def verify_sources(lock: dict, source_root: Path) -> list[dict]:
    """Check exact local bytes, rights and native support without a network call."""
    if (not isinstance(lock, dict) or lock.get("schema_version") != "1.0.0"
            or not isinstance(lock.get("sources"), list) or not lock["sources"]):
        raise ValueError("unsupported or empty source lock")
    root = source_root.resolve(strict=True)
    verified = []
    identities = set()
    paths = set()
    for item in lock["sources"]:
        if not isinstance(item, dict):
            raise ValueError("source entry must be an object")
        identity = item.get("id")
        if not isinstance(identity, str) or not identity or identity in identities:
            raise ValueError("missing or duplicate source id")
        identities.add(identity)
        if not isinstance(item.get("path"), str):
            raise ValueError("source path must be a string")
        relative = Path(item["path"])
        if (relative.is_absolute() or not relative.parts
                or any(p in (".", "..") for p in relative.parts)):
            raise ValueError("source path must be a safe relative file")
        path = root / relative
        current = root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("source paths must not contain symlinks")
        if not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError("source file unavailable: " + identity)
        if str(relative) in paths:
            raise ValueError("duplicate source path")
        paths.add(str(relative))
        expected = item.get("sha256", "")
        size = item.get("bytes")
        if (not isinstance(expected, str) or not SHA256.fullmatch(expected)
                or type(size) is not int or size <= 0):
            raise ValueError("source requires SHA-256 and positive byte count")
        if path.stat().st_size != size or sha256(path) != expected:
            raise ValueError("source bytes differ from lock: " + identity)
        for name in ("url", "attribution", "reference_period", "native_support"):
            if not isinstance(item.get(name), str) or not item[name].strip():
                raise ValueError("source metadata missing: " + name)
        rights = item.get("rights", {})
        if not isinstance(rights, dict):
            raise ValueError("source rights must be an object")
        if rights.get("local_research_use") != "permitted":
            raise ValueError("source local use is not admitted: " + identity)
        if rights.get("redistribution") not in (
                "permitted_with_conditions", "not_assessed", "not_permitted"):
            raise ValueError("source redistribution decision missing")
        if any(not isinstance(rights.get(k), str) or not rights[k].strip()
               for k in ("license", "terms_source_id")):
            raise ValueError("source license or terms evidence missing")
        verified.append({"id": identity, "sha256": expected, "bytes": size,
                         "native_support": item["native_support"],
                         "redistribution": rights["redistribution"]})
    for item in lock["sources"]:
        if item["rights"]["terms_source_id"] not in identities:
            raise ValueError("terms evidence is not in the source lock")
    return verified


def study_readiness(protocol: dict, source_lock: dict | None = None,
                    source_root: Path | None = None) -> dict:
    """Bind passed gates to verified source IDs; semantic review stays separate."""
    if not isinstance(protocol, dict) or protocol.get("schema_version") != "1.0.0":
        raise ValueError("unsupported study-readiness protocol")
    if (source_lock is None) != (source_root is None):
        raise ValueError("study source lock and source root must be supplied together")
    verified = {item["id"]: item["sha256"] for item in
                verify_sources(source_lock, source_root)} if source_lock is not None else {}
    result = {"schema_version": "1.0.0", "study_id": protocol.get("study_id"),
              "descriptive_analysis_requires_causal_feasibility": False,
              "causal_effect": None, "icer": None, "qaly_gain": None}
    for family, names in (("causal", CAUSAL_GATES), ("economic", ECONOMIC_GATES)):
        supplied = protocol.get(family, {})
        if not isinstance(supplied, dict) or set(supplied) - set(names):
            raise ValueError("unknown " + family + " evidence gate")
        blockers = []
        for name in names:
            gate = supplied.get(name, {})
            if not isinstance(gate, dict):
                raise ValueError("evidence gate must be an object: " + name)
            status = gate.get("status", "missing")
            if status not in ("missing", "insufficient", "passed"):
                raise ValueError("invalid evidence status: " + name)
            evidence = gate.get("evidence", [])
            if not isinstance(evidence, list):
                raise ValueError("evidence must be a list")
            if status == "passed" and (not evidence or not all(
                    isinstance(e, dict) and isinstance(e.get("reference"), str)
                    and e["reference"].strip()
                    and isinstance(e.get("sha256"), str) and SHA256.fullmatch(e["sha256"])
                    for e in evidence)):
                raise ValueError("passed gate lacks immutable evidence: " + name)
            if status == "passed" and any(
                    verified.get(e["reference"]) != e["sha256"] for e in evidence):
                raise ValueError("passed gate lacks verified source evidence: " + name)
            if status != "passed":
                blockers.append({"gate": name, "status": status,
                                 "reason": gate.get("reason", "Evidence unavailable")})
        result[family] = {"status": "not_estimable" if blockers else
                         "eligible_for_independent_scientific_review",
                         "blockers": blockers}
    if result["causal"]["blockers"] and not any(
            b["gate"] == "identified_effects" for b in result["economic"]["blockers"]):
        result["economic"]["blockers"].insert(0, {
            "gate": "identified_effects", "status": "insufficient",
            "reason": "Causal readiness gates have not passed"})
        result["economic"]["status"] = "not_estimable"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-lock", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--study-protocol", type=Path,
                        help="passed evidence references must name IDs in the verified source lock")
    parser.add_argument("--offline", required=True, action="store_true")
    args = parser.parse_args()
    if bool(args.source_lock) != bool(args.source_root):
        parser.error("source-lock and source-root must be supplied together")
    if not args.source_lock and not args.study_protocol:
        parser.error("supply a source lock or study protocol")
    output = {"schema_version": "1.0.0", "mode": "offline_preparation_check"}
    try:
        lock = strict_json(args.source_lock) if args.source_lock else None
        if args.source_lock:
            output["sources"] = verify_sources(lock, args.source_root)
        if args.study_protocol:
            output["study"] = study_readiness(strict_json(args.study_protocol), lock, args.source_root)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
