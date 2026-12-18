#!/usr/bin/env python3
"""Check evidence for a health-atlas candidate; never admit or analyse rows."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import sha256, strict_json, verify_sources  # noqa: E402

FACILITY = ("analytical_rights", "identity", "currency", "capability", "completeness",
            "native_geography")
GATES = {
    "gp": FACILITY, "pharmacy": FACILITY, "urgent_care": FACILITY,
    "workforce": ("analytical_rights", "employment_basis", "headcount_fte", "denominator",
                  "reference_period", "native_geography", "suppression", "completeness"),
    "modality": ("analytical_rights", "item_definition", "modality_definition", "denominator",
                 "reference_period", "native_geography", "allocation_basis", "suppression",
                 "joint_dimension_support"),
    "phidu": ("analytical_rights", "indicator_definition", "denominator", "reference_period",
              "native_geography", "allocation_basis", "suppression"),
    "further_outcomes": ("analytical_rights", "indicator_definition", "denominator",
                         "reference_period", "native_geography", "allocation_basis",
                         "suppression", "rate_standardisation"),
}


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def evaluate(dossier: dict, source_root: Path | None) -> dict:
    """Verify byte-bound evidence; semantic review is a separate obligation."""
    if not isinstance(dossier, dict) or dossier.get("schema_version") != "1.0.0":
        raise ValueError("unsupported atlas dossier")
    family = dossier.get("family")
    if not isinstance(family, str) or family not in GATES:
        raise ValueError("unknown atlas family")
    for name in ("candidate_id", "scope"):
        if not nonblank(dossier.get(name)):
            raise ValueError("missing dossier " + name)
    supplied = dossier.get("gates", {})
    if not isinstance(supplied, dict) or set(supplied) - set(GATES[family]):
        raise ValueError("unknown or malformed atlas gates")
    lock = dossier.get("source_lock")
    data_id = dossier.get("data_source_id")
    blockers = []
    reviews = set()
    verified = []
    if lock is None:
        if data_id is not None:
            raise ValueError("data source requires a source lock")
        blockers.append({"gate": "source_release", "status": "missing"})
    else:
        if source_root is None:
            raise ValueError("source lock requires a local source root")
        verified = verify_sources(lock, source_root)
        entries = {item["id"]: item for item in lock["sources"]}
        if not nonblank(data_id) or data_id not in entries:
            raise ValueError("missing data source identity")
        terms_id = entries[data_id]["rights"]["terms_source_id"]
        if terms_id == data_id or entries[terms_id]["sha256"] == entries[data_id]["sha256"]:
            raise ValueError("data requires distinct terms evidence")
        # A renamed byte-identical copy is not a review artifact.
        excluded_hashes = {entries[i]["sha256"] for i in (data_id, terms_id)}
        reviews = {i for i, item in entries.items() if item["sha256"] not in excluded_hashes}
    for name in GATES[family]:
        gate = supplied.get(name, {})
        if not isinstance(gate, dict):
            raise ValueError("malformed gate: " + name)
        status = gate.get("status", "missing")
        if status not in ("missing", "insufficient", "passed"):
            raise ValueError("unknown gate status: " + name)
        ids = gate.get("evidence_ids", [])
        if (not isinstance(ids, list) or not all(nonblank(i) for i in ids)
                or len(ids) != len(set(ids))):
            raise ValueError("malformed gate evidence: " + name)
        if status == "passed" and (not ids or not set(ids) <= reviews):
            raise ValueError("passed gate lacks separate verified review evidence: " + name)
        if status != "passed":
            blockers.append({"gate": name, "status": status})
    return {"schema_version": "1.0.0", "family": family, "candidate_id": dossier["candidate_id"],
            "scope": dossier["scope"], "status": "blocked" if blockers else "eligible_for_adapter_review",
            "blockers": blockers, "verified_sources": verified, "source_admitted": False,
            "native_qualification": False, "numeric_result": None,
            "existing_outcomes_independent": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dossier", type=Path, required=True)
    parser.add_argument("--dossier-sha256", required=True,
                        help="independently retained SHA-256 of the reviewed dossier")
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--offline", required=True, action="store_true")
    args = parser.parse_args()
    try:
        if sha256(args.dossier) != args.dossier_sha256:
            raise ValueError("dossier hash differs from trusted hash")
        dossier = strict_json(args.dossier)
        if sha256(args.dossier) != args.dossier_sha256:
            raise ValueError("dossier changed during read")
        result = evaluate(dossier, args.source_root)
        result["dossier_sha256"] = args.dossier_sha256
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
