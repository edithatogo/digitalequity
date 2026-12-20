# SPDX-License-Identifier: Apache-2.0
"""Reconcile the missing-cell overlap in the frozen Track 10 public profiles.

Use --offline --aihw /path/to/aihw --abs /path/to/abs. The AIHW directory
contains pph.zip, medicare.zip and copyright.html. The ABS snapshot contains
seifa/{fnq,national}/seifa_profiles.csv. Keep both snapshots outside Git.

No new admission. Verify the same two reviewed archives and the separately
captured public copyright page. Reconstruct only the two CSVs needed per scope
and require exact agreement with both retained output hashes before counting.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import equity_join_audit as audit
import health_descriptive as health
import regional_equity as regional
from source_readiness import sha256

AUDIT = "920930f552c49fb34d616c74479e4c8c9484b9a1532cb72f0bac8e6eb3d07a54"
COMPATIBILITIES = {
    "source_readiness.py": (
        "description/source-helper-compatibility-20261220.json",
        "89d59b7e7308cfeed2a107b9cea03a79a4d9596ef158b8d31690b7277977e733",
    ),
    "track07_release.py": (
        "description/release-helper-compatibility-20261220.json",
        "72c16313293b3cb21951aa6fc225e8522926a3d30a4bea37fce19fb3caeef2f2",
    ),
}
# 18 Dec public copyright page. It is distinct from both original terms snapshots.
COPYRIGHT = "68ff75f44071ec5acd67aa1858c2976b872af6fdec07678ca6ae264bf2c080fd"
OUTCOMES = {"gp_attendances", "allied_health_attendances", "specialist_attendances", "total_pph"}


def check_file(path, size, digest):
    if (any(part.is_symlink() for part in (path.absolute(), *path.absolute().parents))
            or not path.is_file() or path.stat().st_size != size or sha256(path) != digest):
        raise ValueError("unverified public input " + path.name)


def evidence(scope, inputs):
    chain = audit.receipts(scope, inputs)
    path = f"health/{scope}-execution.json"
    source = audit.admitted(path, inputs[path], inputs)
    path = f"description/{scope}-execution.json"
    description = audit.admitted(path, inputs[path], inputs)
    if (source["script_sha256"] != sha256(Path(health.__file__))
            or description["tool_sha256"] != sha256(Path(regional.__file__))
            or source["offline"] is not True or set(source["sources"]) != set(health.SOURCES)):
        raise ValueError("health or join producer differs from accepted execution")
    for dataset, spec in health.SOURCES.items():
        recorded = source["sources"][dataset]
        if (recorded["sha256"] != spec["zip_sha256"] or recorded["bytes"] != spec["zip_bytes"]
                or recorded["source_url"] != spec["url"] or recorded["terms_sha256"] != spec["terms_sha256"]
                or recorded["terms_url"] != "https://www.aihw.gov.au/copyright"
                or recorded["license"] != "CC-BY-4.0 with AIHW exclusions"):
            raise ValueError("archive or prior rights evidence differs from reviewed inputs")
    seifa, = (r for r in description["outputs"] if r["path"] == "seifa_profiles.csv")
    joined, = (r for r in description["outputs"] if r["path"] == "health_seifa_profiles.csv")
    return chain, source, seifa, joined


class CSVFingerprint:
    """Hash the producer's UTF-8 CSV byte stream without retaining a row file."""
    def __init__(self):
        self.digest = hashlib.sha256()
        self.size = 0

    def write(self, text):
        raw = text.encode("utf-8")
        self.digest.update(raw)
        self.size += len(raw)
        return len(text)


def verify_csv(rows, fields, descriptor):
    sink = CSVFingerprint()
    writer = csv.DictWriter(sink, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    if sink.size != descriptor["bytes"] or sink.digest.hexdigest() != descriptor["sha256"]:
        raise ValueError("replayed CSV differs from retained output")


def support(rows, codes):
    expected = {(code, outcome) for code in codes for outcome in OUTCOMES}
    if not codes or len(set(codes)) != len(codes):
        raise ValueError("missing or duplicate health geography")
    missing_health = missing_irsd = missing_both = available = 0
    areas = {}
    for row in rows:
        key = (row["geography_code"], row["outcome"])
        if key not in expected or row["geography_vintage"] != "ASGS2021":
            raise ValueError("unexpected native health profile key")
        expected.remove(key)
        value, status = row["health_value"], row["health_status"]
        if value is None:
            if status not in {"suppressed", "not_applicable", "nil_or_rounded_to_zero"}:
                raise ValueError("missing health value lacks source status")
        elif (status not in health.AVAILABLE or type(value) not in (int, float)
              or not math.isfinite(value) or value < 0):
            raise ValueError("invalid or withheld numerical health value")
        share = row["irsd_below_900_share"]
        scored = row["seifa_scored_population"]
        if (not isinstance(scored, str) or not scored.isascii() or not scored.isdecimal()
                or areas.setdefault(key[0], (scored, share)) != (scored, share)):
            raise ValueError("invalid or inconsistent area denominator")
        no_share = share in ("", None)
        if no_share != (int(scored) == 0) or (not no_share and not 0 <= float(share) <= 1):
            raise ValueError("invalid IRSD support")
        missing_health += value is None
        missing_irsd += no_share
        missing_both += value is None and no_share
        available += value is not None and not no_share
    if expected:
        raise ValueError("incomplete native profile")
    return {"health_missing": missing_health, "irsd_missing": missing_irsd,
            "both_missing": missing_both, "both_available": available}


def replay(scope, aihw, abs_root, inputs, prior):
    chain, source, seifa, output = evidence(scope, inputs)
    profiles_file = abs_root / "seifa" / scope / "seifa_profiles.csv"
    check_file(profiles_file, seifa["bytes"], seifa["sha256"])
    with profiles_file.open(encoding="utf-8", newline="") as stream:
        profiles = list(csv.DictReader(stream, strict=True))
    check_file(profiles_file, seifa["bytes"], seifa["sha256"])
    if sorted(row["geography_code"] for row in profiles) != sorted(chain["codes"]):
        raise ValueError("native profile coverage differs from health support")
    for row in profiles:
        audit.check_area(row)

    rows = []
    for name, desc in source["sources"].items():
        path = aihw / (name + ".zip")
        check_file(path, desc["bytes"], desc["sha256"])
        selected, _ = health.read_source(name, path, scope)
        check_file(path, desc["bytes"], desc["sha256"])
        rows.extend(selected)
    rows.sort(key=lambda row: tuple(row[k] for k in health.KEY_FIELDS))
    observations = source["outputs"]["observations.csv"]
    verify_csv(rows, health.OBS_FIELDS, observations)

    # Mirror the CSV null representation expected by the accepted profile join.
    for row in rows:
        if row["value"] is None:
            row["value"] = ""
    joined, exclusions = regional.join_health(rows, profiles)
    if exclusions or len(joined) != prior["health_profile_cells"]:
        raise ValueError("unresolved native health profile exclusions")
    verify_csv(joined, list(joined[0]), output)
    counts = support(joined, chain["codes"])
    if (counts["health_missing"] != chain["missing"]
            or counts["irsd_missing"] != len(OUTCOMES) * prior["sa3_without_scored_support"]
            or audit.bounds(len(joined), counts["irsd_missing"], counts["health_missing"])
            != prior["health_irsd_pair_bounds"]):
        raise ValueError("replayed margins differ from retained support audit")
    return {**counts, "profile_cells": len(joined), "native_sa3s": len(profiles),
            "prior_bounds": prior["health_irsd_pair_bounds"], "health_observations": len(rows),
            "observations_sha256": observations["sha256"], "seifa_sha256": chain["seifa"],
            "health_seifa_sha256": output["sha256"]}


def implementation(prior, inputs):
    """Admit only the two pinned helper transitions; retain the frozen audit."""
    expected = prior["dependencies_sha256"]
    actual = {name: sha256(Path(__file__).with_name(name)) for name in expected}
    if prior["tool_sha256"] != sha256(Path(audit.__file__)):
        raise ValueError("support audit implementation changed")
    for name, digest in expected.items():
        if actual[name] == digest:
            continue
        if name not in COMPATIBILITIES:
            raise ValueError("support audit implementation changed")
        receipt, receipt_sha256 = COMPATIBILITIES[name]
        compatibility = audit.admitted(receipt, receipt_sha256, inputs)
        if (compatibility["dependency"] != name
                or compatibility["audit"] != {
                    "path": "description/join-audit-20261219.json", "sha256": AUDIT}
                or compatibility["historical"]["sha256"] != digest
                or compatibility["compatible"]["sha256"] != actual[name]):
            raise ValueError("support audit implementation changed")
    return actual


def run(aihw, abs_root):
    inputs = {}
    prior = audit.admitted("description/join-audit-20261219.json", AUDIT, inputs)
    dependencies = implementation(prior, inputs)
    check_file(aihw / "copyright.html", 111569, COPYRIGHT)
    scopes = {}
    for scope in ("fnq", "national"):
        scopes[scope] = replay(scope, aihw, abs_root, inputs, prior["scopes"][scope])
    check_file(aihw / "copyright.html", 111569, COPYRIGHT)
    return {
        "schema_version": "0.1.1", "status": "exact_observation_and_profile_hashes_matched",
        "command": ".venv/bin/python -I -B tools/health_irsd_overlap.py --offline --aihw <aihw> --abs <abs>",
        "python": platform.python_version(), "tool_sha256": sha256(Path(__file__)),
        "receipt_sha256": inputs, "dependencies_sha256": dependencies, "scopes": scopes,
        "inputs": {k: {"archive_sha256": v["zip_sha256"], "archive_url": v["url"],
                       "prior_terms_sha256": v["terms_sha256"]} for k, v in health.SOURCES.items()},
        "attribution": "Based on Australian Institute of Health and Welfare material. "
                       "Australian Bureau of Statistics, SEIFA 2021.",
        "copyright_url": "https://www.aihw.gov.au/copyright",
        "copyright_page_accessed": "2026-12-18", "copyright_sha256": COPYRIGHT,
        "archived_terms_bytes_reproduced": False, "new_source_admission": False,
        "scope": "Missingness cross-check of the accepted ASGS2021 profiles. "
                 "Counts are outcome-area pairs. No rates reconstructed or digital exposures assigned.",
        "digital_health_association": None, "causal_effect": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--aihw", required=True, type=Path)
    parser.add_argument("--abs", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.aihw, args.abs), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, KeyError, OSError, csv.Error) as error:
        parser.error(str(error))
